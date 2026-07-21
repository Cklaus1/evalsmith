import json
import os

from evalsmith import config, gate, hashing, loader, metaeval, scorecard


def _score(example_root, out):
    cfg = config.load(example_root)
    suite, refs, muts = loader.load_all(cfg)
    report = metaeval.run(suite, refs, muts, timeout_s=cfg.timeout_s)
    decision = gate.decide(report, cfg)
    card = scorecard.build(suite, cfg, report, decision, wall_time_ms=1)
    scorecard.write(card, out)
    return card


def test_tamper_fails(tmp_path, example_root):
    out = str(tmp_path / "sc.json")
    _score(example_root, out)
    assert scorecard.verify(out) is True
    # Flip a scored field (mutants_killed) WITHOUT recomputing hashes.
    card = json.loads(open(out).read())
    card["totals"]["mutants_killed"] = card["totals"]["mutants_killed"] - 1
    open(out, "w").write(json.dumps(card, sort_keys=True, separators=(",", ":")))
    assert scorecard.verify(out) is False


def test_tamper_per_subject_boolean(tmp_path, example_root):
    out = str(tmp_path / "sc.json")
    _score(example_root, out)
    card = json.loads(open(out).read())
    # flip a per_test_pass boolean inside a reference leaf
    ref = card["references"][0]
    some_key = sorted(ref["per_test_pass"].keys())[0]
    ref["per_test_pass"][some_key] = not ref["per_test_pass"][some_key]
    open(out, "w").write(json.dumps(card, sort_keys=True, separators=(",", ":")))
    assert scorecard.verify(out) is False


def test_tamper_decision(tmp_path, example_root):
    out = str(tmp_path / "sc.json")
    _score(example_root, out)
    card = json.loads(open(out).read())
    card["decision"] = "BLOCKED"  # claim BLOCKED but totals say RELEASED
    open(out, "w").write(json.dumps(card, sort_keys=True, separators=(",", ":")))
    assert scorecard.verify(out) is False


def test_tamper_coverage_bank_size(tmp_path, example_root):
    """Forging bank_size (without rehashing) fails verification."""
    out = str(tmp_path / "sc.json")
    _score(example_root, out)
    assert scorecard.verify(out) is True
    card = json.loads(open(out).read())
    card["coverage"]["bank_size"] = card["coverage"]["bank_size"] + 7
    open(out, "w").write(json.dumps(card, sort_keys=True, separators=(",", ":")))
    assert scorecard.verify(out) is False


def test_tamper_coverage_granularity(tmp_path, example_root):
    """Forging granularity (without rehashing) fails verification."""
    out = str(tmp_path / "sc.json")
    _score(example_root, out)
    card = json.loads(open(out).read())
    card["coverage"]["granularity"] = 0.000001  # a finer, dishonest resolution
    open(out, "w").write(json.dumps(card, sort_keys=True, separators=(",", ":")))
    assert scorecard.verify(out) is False


def test_coverage_inconsistency_rejected_even_if_rehashed(tmp_path, example_root):
    """A consumer cannot present a coverage block whose granularity != 1/N.

    Even after fully recomputing payload_hash + merkle_root over the forged
    body, the coverage block must stay self-consistent with totals (mirrors the
    decision re-derivation guard) — so an inflated-precision claim is rejected.
    """
    out = str(tmp_path / "sc.json")
    card = _score(example_root, out)
    # Forge a finer granularity than 1/N, then RE-SIGN the whole body.
    card["coverage"]["granularity"] = card["coverage"]["granularity"] / 10.0
    body = {k: v for k, v in card.items() if k not in ("integrity", "meta")}
    card["integrity"]["payload_hash"] = hashing.content_hash(body)
    card["integrity"]["merkle_root"] = scorecard.merkle_root(
        scorecard._merkle_leaves(body)
    )
    open(out, "w").write(json.dumps(card, sort_keys=True, separators=(",", ":")))
    assert scorecard.verify(out) is False


def _write_signed(path, body):
    """Write *body* with a CORRECT payload_hash so verification gets past the
    payload-hash check and into the structural/self-consistency logic."""
    card = dict(body)
    card["integrity"] = {
        "payload_hash": hashing.content_hash(body),
        "merkle_root": "b" * 64,
        "algo": "sha256",
    }
    open(path, "w").write(json.dumps(card, sort_keys=True, separators=(",", ":")))


def test_verify_malformed_meta_scorecard_fails_closed_not_crash(tmp_path):
    """A crafted, correctly-signed but structurally-malformed meta scorecard must
    verify to False, never raise (which the CLI would surface as exit 3 internal
    error instead of exit 1 integrity mismatch). verify reads UNTRUSTED input.
    """
    out = str(tmp_path / "sc.json")
    cases = [
        # references holding a bare string instead of a subject dict
        {"schema_version": "evalsmith/1", "references": ["x"], "mutants": [],
         "per_test": [], "totals": {}, "coverage": {}, "decision": "BLOCKED",
         "decision_reasons": []},
        # a per_test entry missing its test_id (breaks merkle leaf ordering)
        {"schema_version": "evalsmith/1", "references": [], "mutants": [],
         "per_test": [{"kills_mutants": []}], "totals": {}, "coverage": {},
         "decision": "BLOCKED", "decision_reasons": []},
        # references not even a list
        {"schema_version": "evalsmith/1", "references": {"nope": 1}, "mutants": [],
         "per_test": [], "totals": {}, "coverage": {}, "decision": "BLOCKED",
         "decision_reasons": []},
    ]
    for body in cases:
        _write_signed(out, body)
        assert scorecard.verify(out) is False  # must not raise


def test_verify_malformed_run_scorecard_fails_closed_not_crash(tmp_path):
    """Same fail-closed guarantee for the model-agnostic run scorecard: a
    per_test entry missing test_id must not crash verify."""
    out = str(tmp_path / "run.json")
    leaf = hashing.content_hash({"passed": True})
    body = {
        "schema_version": "evalsmith/run/1",
        "per_test": [{"passed": True, "leaf_hash": leaf}],  # no test_id
        "totals": {"total": 1, "passed": 1},
        "decision": "PASSED",
    }
    _write_signed(out, body)
    assert scorecard.verify(out) is False  # must not raise


def test_fail_closed_no_scorecard(tmp_path):
    """A4/A5: malformed inputs exit non-zero and write NO scorecard."""
    from evalsmith.cli import main

    bad_root = tmp_path / "bad"
    bad_root.mkdir()
    # no evalsmith.toml at all
    out = str(tmp_path / "should_not_exist.json")
    code = main(["score", "--root", str(bad_root), "--out", out])
    assert code == 2
    assert not os.path.exists(out)
