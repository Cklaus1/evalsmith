"""CLI: arg parsing, command dispatch, exit codes (no business logic).

Exit codes (TECH_SPEC §6.3):
  0 success / RELEASED / verified
  1 BLOCKED / integrity MISMATCH
  2 validation / usage error (no scorecard written)
  3 internal error
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from typing import List, Optional

from . import __version__, config, gate, loader, metaeval, scorecard
from .errors import EvalsmithError


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evalsmith",
        description="Behavioral eval suites with planted-mutant kill-rate discrimination.",
    )
    parser.add_argument("--version", action="version", version=f"evalsmith {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="author/assemble + validate the suite (no scoring)")
    p_build.add_argument("--root", required=True)
    p_build.add_argument("--out", default="scorecard.json")
    p_build.add_argument("--json", action="store_true", dest="as_json")

    p_score = sub.add_parser("score", help="build + meta-eval + gate + write scorecard")
    p_score.add_argument("--root", required=True)
    p_score.add_argument("--out", default="scorecard.json")
    p_score.add_argument("--json", action="store_true", dest="as_json")

    p_verify = sub.add_parser("verify", help="recompute & verify integrity (reads only scorecard)")
    p_verify.add_argument("--scorecard", required=True)
    p_verify.add_argument("--json", action="store_true", dest="as_json")

    p_report = sub.add_parser("report", help="pretty-print kill-rate + discrimination table")
    p_report.add_argument("--scorecard", required=True)
    p_report.add_argument("--json", action="store_true", dest="as_json")

    p_intake = sub.add_parser(
        "intake",
        help="convert an escaped-bug incident report into a new planted-mutant control",
    )
    p_intake.add_argument("--incident", required=True, help="path to incident JSON file")
    p_intake.add_argument("--root", required=True, help="example root dir (contains mutants/)")

    return parser


def _cmd_build(args) -> int:
    cfg = config.load(args.root)
    suite, references, mutants = loader.load_all(cfg)
    if args.as_json:
        print(
            json.dumps(
                {
                    "status": "ok",
                    "capability_id": suite.capability.id,
                    "cases": len(suite.cases),
                    "references": len(references),
                    "mutants": len(mutants),
                },
                sort_keys=True,
                separators=(",", ":"),
            )
        )
    else:
        print(f"capability: {suite.capability.id} ({suite.capability.title})")
        print(
            f"suite: {len(suite.cases)} cases | "
            f"{len(references)} references | {len(mutants)} mutants"
        )
        print("build OK (validated; not scored)")
    return 0


def _cmd_score(args) -> int:
    cfg = config.load(args.root)
    suite, references, mutants = loader.load_all(cfg)

    started = time.monotonic()
    report = metaeval.run(suite, references, mutants, timeout_s=cfg.timeout_s)
    decision = gate.decide(report, cfg)
    wall_time_ms = int((time.monotonic() - started) * 1000)

    card = scorecard.build(suite, cfg, report, decision, wall_time_ms)
    scorecard.write(card, args.out)

    if args.as_json:
        print(
            json.dumps(
                {
                    "decision": decision.decision,
                    "kill_rate": report.kill_rate,
                    "false_fail_rate": report.false_fail_rate,
                    "mutants_killed": report.mutants_killed,
                    "mutants_total": report.mutants_total,
                    "references_failfree": report.references_failfree,
                    "references_total": report.references_total,
                    "out": args.out,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
        )
    else:
        _print_killrate(report)
        print(f"decision: {decision.decision}")
        for reason in decision.reasons:
            print(f"  - {reason}")
        print(f"scorecard written: {args.out}")

    return 0 if decision.decision == "RELEASED" else 1


def _print_killrate(report) -> None:
    print("=== kill-rate report ===")
    print(
        f"kill_rate: {report.kill_rate:.6f} "
        f"({report.mutants_killed}/{report.mutants_total} mutants killed)"
    )
    print(
        f"false_fail_rate: {report.false_fail_rate:.6f} "
        f"({report.references_failfree}/{report.references_total} references fail-free)"
    )
    if report.surviving_mutants:
        print(f"surviving mutants: {', '.join(report.surviving_mutants)}")
    else:
        print("surviving mutants: none")


def _cmd_verify(args) -> int:
    ok = scorecard.verify(args.scorecard)
    if args.as_json:
        print(json.dumps({"verified": ok}, sort_keys=True, separators=(",", ":")))
    else:
        print("VERIFIED: integrity OK" if ok else "MISMATCH: integrity verification FAILED")
    return 0 if ok else 1


def _cmd_report(args) -> int:
    card = scorecard.load(args.scorecard)
    totals = card.get("totals", {})
    if args.as_json:
        print(
            json.dumps(
                {
                    "decision": card.get("decision"),
                    "totals": totals,
                    "per_test": card.get("per_test", []),
                },
                sort_keys=True,
                separators=(",", ":"),
            )
        )
        return 0
    print(f"capability: {card.get('capability_id')}")
    print(f"decision: {card.get('decision')}")
    print(
        f"kill_rate: {totals.get('kill_rate')} "
        f"({totals.get('mutants_killed')}/{totals.get('mutants_total')} mutants killed)"
    )
    print(
        f"false_fail_rate: {totals.get('false_fail_rate')} "
        f"({totals.get('references_failfree')}/{totals.get('references_total')} refs fail-free)"
    )
    print("--- per-test discrimination ---")
    for td in sorted(card.get("per_test", []), key=lambda t: t["test_id"]):
        mark = "DISC" if td.get("discriminating") else "----"
        print(
            f"  [{mark}] {td['test_id']}: "
            f"kills={len(td.get('kills_mutants', []))} "
            f"ref_fail={len(td.get('references_failed', []))}"
        )
    return 0


def _cmd_intake(args) -> int:
    """Convert a reported escaped-bug incident into a new planted-mutant control."""
    # Load and validate incident JSON
    try:
        with open(args.incident, "r", encoding="utf-8") as fh:
            incident = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot load incident: {exc}", file=sys.stderr)
        return 2

    for required in ("incident_id", "capability_id", "title", "input", "expected", "observed"):
        if required not in incident:
            print(f"error: incident missing required key: {required!r}", file=sys.stderr)
            return 2

    incident_id: str = incident["incident_id"]
    title: str = incident["title"]
    input_data = incident["input"]
    expected = incident["expected"]
    observed = incident["observed"]

    # Validate root and mutants directory
    mutants_dir = os.path.join(args.root, "mutants")
    if not os.path.isdir(mutants_dir):
        print(f"error: mutants directory not found: {mutants_dir}", file=sys.stderr)
        return 2

    # Determine next mutant ordinal
    existing = sorted(
        f for f in os.listdir(mutants_dir)
        if f.endswith(".py") and re.match(r"^m\d+_", f)
    )
    if existing:
        last_n = int(re.match(r"^m(\d+)_", existing[-1]).group(1))
        next_n = last_n + 1
    else:
        next_n = 1

    # Synthesize mutant source from the incident diff
    mutant_src = _synthesize_mutant(incident_id, title, input_data, expected, observed, next_n)
    if mutant_src is None:
        print("error: cannot derive a mutation from incident diff (unsupported pattern)", file=sys.stderr)
        return 2

    # Slug the title for the filename (loader requires [a-z0-9_]+ ids)
    slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:40]
    filename = f"m{next_n:03d}_{slug}.py"
    out_path = os.path.join(mutants_dir, filename)

    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(mutant_src)

    print(f"intake: wrote {filename} (attributed to incident {incident_id!r})")
    return 0


def _synthesize_mutant(
    incident_id: str,
    title: str,
    input_data,
    expected,
    observed,
    ordinal: int,
) -> Optional[str]:
    """Synthesize a planted-mutant Python source from an incident report.

    Supports the 'dropped field' pattern: expected result has keys that the
    observed (degraded) result is missing.  Returns None when the pattern is
    unrecognised.
    """
    exp_result = expected.get("result") if isinstance(expected, dict) else None
    obs_result = observed.get("result") if isinstance(observed, dict) else None

    if (
        isinstance(exp_result, dict)
        and isinstance(obs_result, dict)
        and set(obs_result.keys()) < set(exp_result.keys())
    ):
        # A whitelisted field was dropped.  Derive the field count from the
        # incident input so the mutant is calibrated to the reported scenario.
        fields = input_data.get("fields", []) if isinstance(input_data, dict) else []
        n = len(fields)
        if n >= 2:
            return _make_drop_field_mutant(incident_id, title, n)

    return None


def _make_drop_field_mutant(incident_id: str, title: str, n: int) -> str:
    """Return source for a mutant that silently drops the last field when
    exactly *n* fields are requested — replicating the 'dropped present field'
    escape reported in *incident_id*."""
    mutation_note = f"{title} (intake from incident {incident_id})"
    lines = [
        "#!/usr/bin/env python3",
        f"# mutation_note: {mutation_note}",
        f"# incident_id: {incident_id}",
        "import json",
        "import sys",
        "",
        "data = json.loads(sys.stdin.readline())",
        'record = data.get("record", {})',
        'fields = list(data.get("fields", []))',
        f"# Bug: when exactly {n} fields are requested, the last is silently dropped",
        f"if len(fields) == {n}:",
        "    fields = fields[:-1]",
        "result = {",
        "    f: (record[f] if isinstance(record, dict) and f in record else None)",
        "    for f in fields",
        "}",
        'print(json.dumps({"result": result}, sort_keys=True))',
        "",
    ]
    return "\n".join(lines)


_DISPATCH = {
    "build": _cmd_build,
    "score": _cmd_score,
    "verify": _cmd_verify,
    "report": _cmd_report,
    "intake": _cmd_intake,
}


def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return _DISPATCH[args.command](args)
    except EvalsmithError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.exit_code
    except Exception as exc:  # internal error, fail-closed
        print(f"internal error: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
