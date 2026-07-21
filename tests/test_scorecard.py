import json
import os
import shutil

from evalsmith import config, gate, hashing, loader, metaeval, scorecard


def _score(example_root, out):
    cfg = config.load(example_root)
    suite, refs, muts = loader.load_all(cfg)
    report = metaeval.run(suite, refs, muts, timeout_s=cfg.timeout_s)
    decision = gate.decide(report, cfg)
    card = scorecard.build(suite, cfg, report, decision, wall_time_ms=1)
    scorecard.write(card, out)
    return card


def test_canonical_and_merkle():
    # canonical_json is order-independent for dict keys
    a = {"b": 1, "a": [3, 2, 1]}
    b = {"a": [3, 2, 1], "b": 1}
    assert hashing.canonical_json(a) == hashing.canonical_json(b)
    assert hashing.content_hash(a) == hashing.content_hash(b)
    # merkle root: known structural properties
    leaves = [hashing.leaf_hash(i) for i in range(4)]
    root = hashing.merkle_root(leaves)
    assert len(root) == 64
    # odd leaf duplicated => deterministic
    odd = [hashing.leaf_hash(i) for i in range(3)]
    assert hashing.merkle_root(odd) == hashing.merkle_root(odd)
    # changing one leaf changes the root
    leaves2 = list(leaves)
    leaves2[0] = hashing.leaf_hash(99)
    assert hashing.merkle_root(leaves2) != root


def test_build_has_integrity_fields(tmp_path, example_root):
    out = str(tmp_path / "sc.json")
    card = _score(example_root, out)
    assert card["integrity"]["algo"] == "sha256"
    assert len(card["integrity"]["payload_hash"]) == 64
    assert len(card["integrity"]["merkle_root"]) == 64
    assert "wall_time_ms" in card["meta"]
    assert card["decision"] == "RELEASED"


def test_payload_hash_excludes_integrity_and_meta(tmp_path, example_root):
    out = str(tmp_path / "sc.json")
    card = _score(example_root, out)
    body = {k: v for k, v in card.items() if k not in ("integrity", "meta")}
    assert hashing.content_hash(body) == card["integrity"]["payload_hash"]


def test_consumer_verify_no_test_source(tmp_path, example_root):
    """INV-11 / B2: verify reads only the scorecard, not the suite source."""
    out = str(tmp_path / "isolated" / "sc.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    _score(example_root, out)
    # Copy ONLY the scorecard to a fresh dir with no suite files present.
    consumer_dir = tmp_path / "consumer"
    consumer_dir.mkdir()
    consumer_sc = consumer_dir / "sc.json"
    shutil.copyfile(out, consumer_sc)
    assert os.listdir(consumer_dir) == ["sc.json"]
    assert scorecard.verify(str(consumer_sc)) is True


def test_verify_round_trip(tmp_path, example_root):
    out = str(tmp_path / "sc.json")
    _score(example_root, out)
    assert scorecard.verify(out) is True


def test_totals_must_match_leaves_even_if_rehashed(tmp_path, example_root):
    """B2/INV-11: the per-subject discrimination leaves are not decorative.

    Forge a RELEASED scorecard whose merkle-bound mutant leaf says the mutant
    SURVIVED (observed=pass_all, killed=False) while leaving totals claiming
    kill_rate=1.0 / all killed, then FULLY re-sign (payload_hash + merkle_root).
    The leaves now contradict the totals; verify must reject it because it
    re-derives totals from the leaves — otherwise a consumer trusting 'verified'
    would inherit a false discrimination guarantee.
    """
    out = str(tmp_path / "sc.json")
    card = _score(example_root, out)
    assert scorecard.verify(out) is True

    m = card["mutants"][0]
    assert m["observed"] == "fail_some"  # this mutant really was killed
    for k in m["per_test_pass"]:
        m["per_test_pass"][k] = True
    m["observed"] = "pass_all"
    m["killed"] = False
    m["leaf_hash"] = hashing.leaf_hash({k: v for k, v in m.items() if k != "leaf_hash"})
    # totals still claim kill_rate 1.0 / all killed; re-sign the whole body.
    body = {k: v for k, v in card.items() if k not in ("integrity", "meta")}
    card["integrity"]["payload_hash"] = hashing.content_hash(body)
    card["integrity"]["merkle_root"] = scorecard.merkle_root(
        scorecard._merkle_leaves(body)
    )
    open(out, "w").write(json.dumps(card, sort_keys=True, separators=(",", ":")))
    assert scorecard.verify(out) is False


def test_per_test_discrimination_must_match_leaves(tmp_path, example_root):
    """A forged per-test discrimination table (inconsistent with the subject
    leaves) is rejected even after a full re-sign."""
    out = str(tmp_path / "sc.json")
    card = _score(example_root, out)
    # Invent a discriminating claim for a test that in truth kills nothing extra:
    # append a fake mutant id to some per_test entry's kills list.
    target = next(t for t in card["per_test"] if t["kills_mutants"])
    target["kills_mutants"] = sorted(target["kills_mutants"] + ["m999_forged"])
    body = {k: v for k, v in card.items() if k not in ("integrity", "meta")}
    card["integrity"]["payload_hash"] = hashing.content_hash(body)
    card["integrity"]["merkle_root"] = scorecard.merkle_root(
        scorecard._merkle_leaves(body)
    )
    open(out, "w").write(json.dumps(card, sort_keys=True, separators=(",", ":")))
    assert scorecard.verify(out) is False


def test_observed_flag_bound_to_per_test_pass(tmp_path, example_root):
    """A reference leaf whose observed=pass_all but per_test_pass contains a
    False is self-inconsistent and rejected (observed is bound to the booleans),
    even after a full re-sign."""
    out = str(tmp_path / "sc.json")
    card = _score(example_root, out)
    ref = card["references"][0]
    some_key = sorted(ref["per_test_pass"].keys())[0]
    ref["per_test_pass"][some_key] = False  # now truly fails a test...
    # ...but leave observed='pass_all' (the lie) and re-sign everything.
    ref["leaf_hash"] = hashing.leaf_hash(
        {k: v for k, v in ref.items() if k != "leaf_hash"}
    )
    body = {k: v for k, v in card.items() if k not in ("integrity", "meta")}
    card["integrity"]["payload_hash"] = hashing.content_hash(body)
    card["integrity"]["merkle_root"] = scorecard.merkle_root(
        scorecard._merkle_leaves(body)
    )
    open(out, "w").write(json.dumps(card, sort_keys=True, separators=(",", ":")))
    assert scorecard.verify(out) is False


def test_coverage_block_present_and_correct(tmp_path, example_root):
    """The coverage block carries an honest, correct point-estimate basis."""
    out = str(tmp_path / "sc.json")
    card = _score(example_root, out)
    cov = card["coverage"]
    n = card["totals"]["mutants_total"]
    assert cov["bank_size"] == n
    assert n > 0
    # granularity is exactly 1/N (the kill-rate resolution).
    assert cov["granularity"] == round(1.0 / n, 6)
    # basis names the bank size and disclaims a confidence interval.
    assert str(n) in cov["basis"]
    assert "POINT ESTIMATE" in cov["basis"]
    assert "confidence interval" in cov["basis"]


def test_coverage_block_is_hashed(tmp_path, example_root):
    """Coverage lives inside the payload-hashed body (not in meta/integrity)."""
    out = str(tmp_path / "sc.json")
    card = _score(example_root, out)
    assert "coverage" in card
    assert "coverage" not in card["meta"]
    assert "coverage" not in card["integrity"]
    body = {k: v for k, v in card.items() if k not in ("integrity", "meta")}
    assert "coverage" in body
    assert hashing.content_hash(body) == card["integrity"]["payload_hash"]
