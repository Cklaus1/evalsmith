"""Regression tests for the escaped-bug -> planted-mutant flywheel (M3).

These pin the fixes from the adversarial review:
 - the authored control is a REAL control (provably killed), not a survivor,
   because intake also authors a regression test (the goal's "+ regression test");
 - the trust boundary fails closed on untrustworthy incidents, leaving the
   example tree byte-for-byte unchanged.
"""

import json
import os
import shutil

import pytest

from evalsmith import intake
from evalsmith.cli import main
from evalsmith.errors import IntakeError


def _copy_example(tmp_path, example_root):
    dst = tmp_path / "ex"
    shutil.copytree(example_root, dst)
    return str(dst)


def _write(tmp_path, name, obj):
    p = tmp_path / name
    p.write_text(json.dumps(obj), encoding="utf-8")
    return str(p)


def _incident(**overrides):
    base = {
        "incident_id": "inc_test_0001_drop",
        "capability_id": "json_extractor",
        "title": "extractor dropped a present whitelisted field",
        # 4 fields: this count is NOT exercised by any shipped suite case, so a
        # naive mutant (drop-last-when-len==4) would SURVIVE the existing suite.
        "input": {"record": {"a": 1, "b": 2, "c": 3, "d": 4}, "fields": ["a", "b", "c", "d"]},
        "expected": {"result": {"a": 1, "b": 2, "c": 3, "d": 4}},
        "observed": {"result": {"a": 1, "b": 2, "c": 3}},
    }
    base.update(overrides)
    return base


def _snapshot(root):
    """Map relpath -> bytes for every file under root (to assert no mutation)."""
    snap = {}
    for dirpath, _dirs, files in os.walk(root):
        for fn in files:
            p = os.path.join(dirpath, fn)
            snap[os.path.relpath(p, root)] = open(p, "rb").read()
    return snap


# --------------------------------------------------------------------------- #
# The core flywheel guarantee
# --------------------------------------------------------------------------- #


def test_intake_grows_bank_and_control_is_actually_killed(tmp_path, example_root):
    """The authored control must be KILLED (not a survivor) even when the
    incident's scenario is uncovered by the existing suite — the whole point of
    the flywheel. This is the bug the review found: pre-fix the new control
    survived yet score still RELEASED at 20/21."""
    root = _copy_example(tmp_path, example_root)
    inc = _write(tmp_path, "inc.json", _incident())

    before = len([f for f in os.listdir(os.path.join(root, "mutants")) if f.endswith(".py")])
    result = intake.run(inc, root)
    after = len([f for f in os.listdir(os.path.join(root, "mutants")) if f.endswith(".py")])
    assert after == before + 1
    assert result.bank_size_after == result.bank_size_before + 1

    # A regression test was authored too.
    cases = [
        json.loads(l)
        for l in open(os.path.join(root, "suite", "cases.jsonl"), encoding="utf-8")
        if l.strip()
    ]
    reg = [c for c in cases if c["id"] == result.regression_test_id]
    assert len(reg) == 1, "exactly one regression test should be appended"

    # Score the grown bank: the NEW mutant must be killed (killed=True).
    out = str(tmp_path / "sc.json")
    code = main(["score", "--root", root, "--out", out])
    assert code == 0
    card = json.loads(open(out).read())
    assert card["decision"] == "RELEASED"
    new = [m for m in card["mutants"] if m["id"] == result.mutant_id]
    assert len(new) == 1
    assert new[0]["killed"] is True, "intake-authored control must be killed, not survive"
    assert card["totals"]["false_fail_rate"] == 0.0


def test_intake_attribution_recorded(tmp_path, example_root):
    root = _copy_example(tmp_path, example_root)
    inc = _write(tmp_path, "inc.json", _incident())
    result = intake.run(inc, root)
    mutant_path = os.path.join(root, "mutants", result.mutant_file)
    text = open(mutant_path, encoding="utf-8").read()
    assert "inc_test_0001_drop" in text, "mutant must be credited to its incident"
    # The regression test id also encodes the incident for traceability.
    assert "inc_test_0001_drop" in result.regression_test_id


# --------------------------------------------------------------------------- #
# Trust boundary — every untrustworthy incident fails closed, no mutation
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "mutate, msg_substr",
    [
        (lambda i: i.update(capability_id="not_this_one"), "does not match"),
        (lambda i: i.update(observed=i["expected"]), "no degradation"),
        # 'expected' a correct reference would never produce -> reject (would
        # otherwise false-fail a good reference and wrongly BLOCK the suite).
        (lambda i: i.update(expected={"result": {"a": 999, "b": 2, "c": 3, "d": 4}}),
         "not reproduced by reference"),
        # Unsupported mutation pattern (not a strict-subset drop).
        (lambda i: i.update(
            input={"record": {"a": 1}, "fields": ["a"]},
            expected={"result": {"a": 1}},
            observed={"result": {"a": 2}}),
         "unsupported pattern"),
    ],
)
def test_untrustworthy_incident_fails_closed(tmp_path, example_root, mutate, msg_substr):
    root = _copy_example(tmp_path, example_root)
    before = _snapshot(root)
    bad = _incident()
    mutate(bad)
    inc = _write(tmp_path, "inc.json", bad)
    with pytest.raises(IntakeError) as ei:
        intake.run(inc, root)
    assert msg_substr in str(ei.value)
    assert ei.value.exit_code == 2
    assert _snapshot(root) == before, "rejected incident must leave the example unchanged"


@pytest.mark.parametrize("missing", list(intake.REQUIRED_INCIDENT_KEYS))
def test_missing_required_key_fails_closed(tmp_path, example_root, missing):
    root = _copy_example(tmp_path, example_root)
    before = _snapshot(root)
    bad = _incident()
    del bad[missing]
    inc = _write(tmp_path, "inc.json", bad)
    with pytest.raises(IntakeError):
        intake.run(inc, root)
    assert _snapshot(root) == before


def test_malformed_incident_json_fails_closed(tmp_path, example_root):
    root = _copy_example(tmp_path, example_root)
    before = _snapshot(root)
    inc = tmp_path / "bad.json"
    inc.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(IntakeError):
        intake.run(str(inc), root)
    assert _snapshot(root) == before


def test_missing_incident_file_fails_closed(tmp_path, example_root):
    root = _copy_example(tmp_path, example_root)
    with pytest.raises(IntakeError):
        intake.run(str(tmp_path / "nope.json"), root)


def test_idempotent_double_ingest_rejected(tmp_path, example_root):
    """Re-ingesting the same incident must not silently duplicate the control."""
    root = _copy_example(tmp_path, example_root)
    inc = _write(tmp_path, "inc.json", _incident())
    intake.run(inc, root)
    after_first = _snapshot(root)
    with pytest.raises(IntakeError) as ei:
        intake.run(inc, root)
    assert "already ingested" in str(ei.value)
    assert _snapshot(root) == after_first, "second ingest must not change anything"


def test_cli_intake_exit_codes(tmp_path, example_root):
    """The CLI maps intake outcomes to the documented exit codes (0 / 2)."""
    root = _copy_example(tmp_path, example_root)
    inc = _write(tmp_path, "inc.json", _incident())
    assert main(["intake", "--incident", inc, "--root", root]) == 0
    # second run -> validation error -> exit 2
    assert main(["intake", "--incident", inc, "--root", root]) == 2
    # missing capability match -> exit 2
    bad = _incident(incident_id="inc_other", capability_id="WRONG")
    inc2 = _write(tmp_path, "inc2.json", bad)
    assert main(["intake", "--incident", inc2, "--root", root]) == 2
