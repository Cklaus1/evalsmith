"""Build + serialize + integrity-tag + verify the scorecard (M2 core).

The scorecard is a self-contained, content-addressed claim. ``verify`` reads
ONLY the scorecard file (INV-11) — never the suite/test source.
"""

from __future__ import annotations

import json
import os
import tempfile
from typing import Any, Dict, List, Optional

from . import __version__
from .config import Config
from .errors import IntegrityError
from .gate import FALSE_FAIL_MAX, KILL_RATE_MIN
from .hashing import canonical_json, content_hash, leaf_hash, merkle_root
from .model import (
    SCHEMA_VERSION,
    DiscriminationReport,
    ReleaseDecision,
    Suite,
)


def _totals(report: DiscriminationReport) -> Dict[str, Any]:
    return {
        "references_total": report.references_total,
        "references_failfree": report.references_failfree,
        "mutants_total": report.mutants_total,
        "mutants_killed": report.mutants_killed,
        "kill_rate": report.kill_rate,
        "false_fail_rate": report.false_fail_rate,
    }


def _coverage(report: DiscriminationReport) -> Dict[str, Any]:
    """Statistical-honesty block: bound the kill-rate as a POINT ESTIMATE.

    The kill-rate is computed over a FIXED finite mutant bank, so ">=95%" is a
    point estimate at resolution ``1/N`` — not a confidence interval, and not a
    claim about failure modes outside the planted bank. We surface ``bank_size``
    (N) and ``granularity`` (1/N, the smallest kill-rate step one mutant moves)
    so a consumer reads the number with its true precision. These fields live in
    the hashed body (see ``build``) so they are bound by ``payload_hash`` /
    ``merkle_root`` and cannot be stripped or forged (INV-1).
    """
    n = report.mutants_total
    granularity = round(1.0 / n, 6) if n > 0 else 0.0
    return {
        "bank_size": n,
        "granularity": granularity,
        "basis": (
            f"kill_rate is a POINT ESTIMATE over a fixed planted-mutant bank of "
            f"size N={n} (resolution 1/N={granularity:.6f}), NOT a statistical "
            f"confidence interval; failure-mode coverage is bounded by the "
            f"planted mutants and says nothing about unplanted failure modes."
        ),
    }


def _merkle_leaves(body: Dict[str, Any]) -> List[str]:
    """Leaf hex digests: SubjectResults (refs then mutants) by id, then per_test.

    References are sorted by id, mutants sorted by id, then TestDiscrimination
    leaves sorted by test_id (TECH_SPEC §3.5).
    """
    leaves: List[str] = []
    for sub in sorted(body["references"], key=lambda s: s["id"]):
        leaves.append(sub["leaf_hash"])
    for sub in sorted(body["mutants"], key=lambda s: s["id"]):
        leaves.append(sub["leaf_hash"])
    for td in sorted(body["per_test"], key=lambda t: t["test_id"]):
        leaves.append(leaf_hash(td))
    return leaves


def build(
    suite: Suite,
    config: Config,
    report: DiscriminationReport,
    decision: ReleaseDecision,
    wall_time_ms: int,
) -> Dict[str, Any]:
    """Assemble the full scorecard dict, including integrity + meta."""
    suite_hash = content_hash(suite.to_dict())
    config_hash = content_hash(config.to_dict())

    references = [r.to_dict() for r in sorted(report.references, key=lambda s: s.id)]
    mutants = [m.to_dict() for m in sorted(report.mutants, key=lambda s: s.id)]
    per_test = [t.to_dict() for t in sorted(report.per_test, key=lambda t: t.test_id)]

    body: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "capability_id": suite.capability.id,
        "suite_hash": suite_hash,
        "config_hash": config_hash,
        "references": references,
        "mutants": mutants,
        "per_test": per_test,
        "totals": _totals(report),
        "coverage": _coverage(report),
        "decision": decision.decision,
        "decision_reasons": list(decision.reasons),
    }

    payload_hash = content_hash(body)
    root = merkle_root(_merkle_leaves(body))

    scorecard = dict(body)
    scorecard["integrity"] = {
        "payload_hash": payload_hash,
        "merkle_root": root,
        "algo": "sha256",
    }
    scorecard["meta"] = {
        "wall_time_ms": wall_time_ms,
        "evalsmith_version": __version__,
    }
    return scorecard


def _body_without_integrity_and_meta(scorecard: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in scorecard.items() if k not in ("integrity", "meta")}


def serialize(scorecard: Dict[str, Any]) -> str:
    """Canonical JSON serialization of the full scorecard."""
    return canonical_json(scorecard)


def write(scorecard: Dict[str, Any], out_path: str) -> None:
    """Atomically write the scorecard (write tmp, fsync, rename)."""
    text = serialize(scorecard)
    out_dir = os.path.dirname(os.path.abspath(out_path)) or "."
    os.makedirs(out_dir, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".scorecard_", dir=out_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, out_path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _recompute_decision(body: Dict[str, Any]) -> str:
    """Re-derive RELEASED/BLOCKED from totals alone (no suite source)."""
    totals = body["totals"]
    kr = totals["kill_rate"]
    ff = totals["false_fail_rate"]
    refs = totals["references_total"]
    muts = totals["mutants_total"]
    released = (
        kr >= KILL_RATE_MIN and ff <= FALSE_FAIL_MAX and muts > 0 and refs > 0
    )
    return "RELEASED" if released else "BLOCKED"


def _round6(x: float) -> float:
    return round(x, 6)


def _subject_leaves_self_consistent(body: Dict[str, Any]) -> bool:
    """Each subject leaf's ``observed``/``killed`` must follow from its own
    ``per_test_pass`` map.

    Binds the derived fields to the raw per-test evidence so an ``observed`` or
    ``killed`` flag cannot be flipped independently of the booleans the merkle
    tree also covers (mirrors metaeval/runner semantics, TECH_SPEC §4.1/§4.2).
    """
    for sub in body.get("references", []) + body.get("mutants", []):
        if not isinstance(sub, dict):
            return False
        ptp = sub.get("per_test_pass")
        if not isinstance(ptp, dict) or not all(
            isinstance(v, bool) for v in ptp.values()
        ):
            return False
        observed = "pass_all" if all(ptp.values()) else "fail_some"
        if sub.get("observed") != observed:
            return False
        if sub.get("kind") == "mutant":
            if sub.get("killed") != (observed == "fail_some"):
                return False
        elif sub.get("kind") == "reference":
            if sub.get("killed") is not None:
                return False
        else:
            return False
    return True


def _totals_consistent(body: Dict[str, Any]) -> bool:
    """Re-derive ``totals`` from the per-subject leaves and compare (no suite
    source).

    Without this, the per-mutant / per-reference discrimination evidence bound
    by the merkle root is decorative: a scorecard could claim ``kill_rate=1.0``
    / RELEASED in ``totals`` while its own (merkle-bound) mutant leaves show a
    surviving mutant, and verification would still pass. Re-deriving totals from
    the leaves closes the loop leaves -> totals -> decision (B2 / INV-11).
    """
    totals = body.get("totals")
    if not isinstance(totals, dict):
        return False
    refs = body.get("references", [])
    muts = body.get("mutants", [])
    references_total = len(refs)
    mutants_total = len(muts)
    references_failfree = sum(1 for r in refs if r.get("observed") == "pass_all")
    mutants_killed = sum(1 for m in muts if m.get("observed") == "fail_some")
    # Mirror metaeval's exact edge/rounding semantics so a legitimate scorecard
    # re-derives byte-identically.
    kill_rate = 0.0 if mutants_total == 0 else _round6(mutants_killed / mutants_total)
    false_fail_rate = (
        1.0
        if references_total == 0
        else _round6((references_total - references_failfree) / references_total)
    )
    expected = {
        "references_total": references_total,
        "references_failfree": references_failfree,
        "mutants_total": mutants_total,
        "mutants_killed": mutants_killed,
        "kill_rate": kill_rate,
        "false_fail_rate": false_fail_rate,
    }
    for key, want in expected.items():
        if totals.get(key) != want:
            return False
    return True


def _per_test_consistent(body: Dict[str, Any]) -> bool:
    """Re-derive per-test discrimination from the subject leaves and compare.

    Binds the ``per_test`` table (kills_mutants / references_failed /
    discriminating) to the same per-subject evidence, so the discrimination
    table cannot be forged independently of the leaves (TECH_SPEC §3.4 B2).
    """
    stored = body.get("per_test")
    if not isinstance(stored, list):
        return False
    refs = body.get("references", [])
    muts = body.get("mutants", [])
    # Test ids are exactly the keys present on every subject's per_test_pass.
    test_ids = set()
    for sub in refs + muts:
        ptp = sub.get("per_test_pass", {})
        if not isinstance(ptp, dict):
            return False
        test_ids.update(ptp.keys())

    derived: Dict[str, Dict[str, Any]] = {}
    for tid in test_ids:
        kills = sorted(
            m["id"] for m in muts if not m.get("per_test_pass", {}).get(tid, True)
        )
        ref_failed = sorted(
            r["id"] for r in refs if not r.get("per_test_pass", {}).get(tid, True)
        )
        derived[tid] = {
            "test_id": tid,
            "kills_mutants": kills,
            "references_failed": ref_failed,
            "discriminating": len(kills) > 0 and len(ref_failed) == 0,
        }

    if len(stored) != len(derived):
        return False
    for entry in stored:
        if not isinstance(entry, dict):
            return False
        tid = entry.get("test_id")
        want = derived.get(tid)
        if want is None:
            return False
        if (
            sorted(entry.get("kills_mutants", [])) != want["kills_mutants"]
            or sorted(entry.get("references_failed", [])) != want["references_failed"]
            or entry.get("discriminating") != want["discriminating"]
        ):
            return False
    return True


def _coverage_consistent(body: Dict[str, Any]) -> bool:
    """Re-derive the coverage block from totals (no suite source).

    ``bank_size`` MUST equal ``mutants_total`` and ``granularity`` MUST equal
    ``1/bank_size`` (6-dp). This catches a coverage block recomputed against
    forged totals — the same self-consistency guard the decision gets.
    """
    coverage = body.get("coverage")
    if not isinstance(coverage, dict):
        return False
    n = body.get("totals", {}).get("mutants_total")
    if coverage.get("bank_size") != n or not isinstance(n, int):
        return False
    expected_gran = round(1.0 / n, 6) if n > 0 else 0.0
    return coverage.get("granularity") == expected_gran


def _verify_run(body: Dict[str, Any], integrity: Dict[str, Any]) -> bool:
    """Verify a model-agnostic *run* scorecard (schema ``evalsmith/run/*``).

    Run scorecards have no references/mutants — only ``per_test`` leaves and a
    PASSED/FAILED decision derivable from ``totals``. This is the trust mechanism
    two independent parties use to agree on a re-run (TECH_SPEC M5): it reads ONLY
    the scorecard (INV-11) and fails closed on any tamper.
    """
    # 1. payload hash over the body
    if content_hash(body) != integrity["payload_hash"]:
        return False

    # 2. each per_test leaf hash recomputed from its own payload
    per_test = body.get("per_test")
    if not isinstance(per_test, list):
        return False
    for entry in per_test:
        if not isinstance(entry, dict) or "leaf_hash" not in entry:
            return False
        recomputed = leaf_hash({k: v for k, v in entry.items() if k != "leaf_hash"})
        if recomputed != entry.get("leaf_hash"):
            return False

    # 3. merkle root over per_test leaves, ordered by test_id
    leaves = [e["leaf_hash"] for e in sorted(per_test, key=lambda t: t["test_id"])]
    if merkle_root(leaves) != integrity["merkle_root"]:
        return False

    # 4. decision re-derived from totals (PASSED iff every test passed)
    totals = body.get("totals")
    if not isinstance(totals, dict):
        return False
    total = totals.get("total")
    passed = totals.get("passed")
    if not isinstance(total, int) or not isinstance(passed, int):
        return False
    # ``total`` MUST equal the number of merkle-bound per-test leaves; otherwise a
    # FAILED run (e.g. 2/30) could be forged as PASSED (total=passed=2) with the
    # real leaves left intact, and verification would still pass — making the
    # per-test evidence decorative (mirrors the meta-eval totals binding).
    if total != len(per_test):
        return False
    if passed != sum(1 for e in per_test if e.get("passed") is True):
        return False
    expected_decision = "PASSED" if (total > 0 and passed == total) else "FAILED"
    if expected_decision != body.get("decision"):
        return False

    return True


def verify(path: str) -> bool:
    """Recompute & verify the scorecard. Reads ONLY ``path`` (INV-11).

    Returns True iff payload_hash, merkle_root, every leaf_hash, and the
    re-derived decision all match the stored values. Handles both the meta-eval
    scorecard (``evalsmith/1``) and the model-agnostic *run* scorecard
    (``evalsmith/run/*``, milestone 5).
    """
    if not os.path.isfile(path):
        raise IntegrityError(f"verify: scorecard not found: {path}")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            scorecard = json.load(fh)
    except Exception as exc:
        raise IntegrityError(f"verify: cannot parse scorecard: {exc}") from exc

    if not isinstance(scorecard, dict):
        return False
    if "integrity" not in scorecard or not isinstance(scorecard["integrity"], dict):
        return False
    integrity = scorecard["integrity"]
    for key in ("payload_hash", "merkle_root", "algo"):
        if key not in integrity:
            return False
    if integrity["algo"] != "sha256":
        return False

    body = _body_without_integrity_and_meta(scorecard)

    # The scorecard is UNTRUSTED input (verify reads only this file). A crafted
    # but structurally-malformed body — e.g. ``references`` holding strings, or a
    # ``per_test`` entry missing ``test_id`` — must fail closed as "not verified"
    # (return False), never crash out of verify with an uncaught KeyError/
    # AttributeError (which the CLI would report as an internal error, exit 3,
    # instead of an integrity mismatch, exit 1). Any structural exception below
    # therefore means "this is not a valid, verifiable scorecard" -> False.
    try:
        # Route on schema: run scorecards have a distinct, simpler structure.
        schema = body.get("schema_version", "")
        if isinstance(schema, str) and schema.startswith("evalsmith/run/"):
            return _verify_run(body, integrity)
        return _verify_meta(body, integrity)
    except (KeyError, TypeError, AttributeError, ValueError, IndexError):
        return False


def _verify_meta(body: Dict[str, Any], integrity: Dict[str, Any]) -> bool:
    """Verify a meta-eval scorecard (schema ``evalsmith/1``). Reads only ``body``.

    Assumes callers guard structural exceptions (see ``verify``); every guard
    below is a *semantic* rejection (the scorecard is well-formed but its claims
    do not re-derive), not a defense against malformed JSON.
    """
    refs = body.get("references")
    muts = body.get("mutants")
    per_test = body.get("per_test")
    if not isinstance(refs, list) or not isinstance(muts, list) or not isinstance(
        per_test, list
    ):
        return False
    for sub in refs + muts:
        if not isinstance(sub, dict):
            return False

    # 1. payload hash
    if content_hash(body) != integrity["payload_hash"]:
        return False

    # 2. each subject leaf hash recomputed from its own payload
    for sub in refs + muts:
        recomputed = leaf_hash(
            {k: v for k, v in sub.items() if k != "leaf_hash"}
        )
        if recomputed != sub.get("leaf_hash"):
            return False

    # 3. merkle root
    if merkle_root(_merkle_leaves(body)) != integrity["merkle_root"]:
        return False

    # 4. each subject leaf's observed/killed follow from its own per_test_pass
    if not _subject_leaves_self_consistent(body):
        return False

    # 5. totals re-derived from the (merkle-bound) subject leaves match stored
    #    totals — otherwise the per-subject discrimination evidence is decorative
    #    and totals/decision could lie relative to the leaves (B2 / INV-11).
    if not _totals_consistent(body):
        return False

    # 6. per-test discrimination re-derived from the subject leaves matches
    if not _per_test_consistent(body):
        return False

    # 7. decision re-derived from totals matches stored decision
    if _recompute_decision(body) != body.get("decision"):
        return False

    # 8. coverage block self-consistent with totals (bank_size, granularity)
    if not _coverage_consistent(body):
        return False

    return True


def load(path: str) -> Dict[str, Any]:
    """Load a scorecard JSON for reporting (no verification)."""
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)
