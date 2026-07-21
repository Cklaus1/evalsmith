"""Regression tests for the model-agnostic runner + uniform adapter (milestone 5).

These cover the M5 trust boundary and failure paths that the pinned acceptance
gate (`eval/asiloop-model-agnostic-runner.sh`) does NOT exercise:
  - reproducibility of the run scorecard (byte-identical hashed verdict),
  - model/seed/prompt-template pinning into the hashed body,
  - `verify` working on a run scorecard and rejecting a tampered one,
  - unknown-adapter as a usage error (exit 2), not an internal error (exit 3),
  - a broken/raising adapter failing the test instead of aborting the run.
"""

import json

import pytest

from evalsmith import config, loader, scorecard
from evalsmith.adapter import MockAdapter, get_adapter
from evalsmith.cli import main
from evalsmith.errors import AdapterError
from evalsmith.model import Assertion
from evalsmith.runner_model import _run_test, run_suite_against_adapter


def _load_suite(example_root):
    cfg = config.load(example_root)
    suite, _refs, _muts = loader.load_all(cfg)
    return suite


# --- reproducibility ---------------------------------------------------------


def test_run_byte_identical_verdict(tmp_path, example_root):
    out1 = str(tmp_path / "r1.json")
    out2 = str(tmp_path / "r2.json")
    args = [
        "run", "--suite", example_root, "--adapter", "mock",
        "--model-version", "test-model@1.0.0", "--seed", "1234",
    ]
    assert main(args + ["--out", out1]) == 0
    assert main(args + ["--out", out2]) == 0
    a = json.load(open(out1))
    b = json.load(open(out2))
    assert a["decision"] == b["decision"]
    assert a["integrity"]["payload_hash"] == b["integrity"]["payload_hash"]
    assert a["integrity"]["merkle_root"] == b["integrity"]["merkle_root"]
    # everything but the non-hashed wall-time meta must match exactly
    strip = lambda c: {k: v for k, v in c.items() if k != "meta"}
    assert strip(a) == strip(b)


def test_run_pins_model_seed_and_template(example_root):
    suite = _load_suite(example_root)
    card = run_suite_against_adapter(
        suite, MockAdapter(),
        model_version="gpt-x@2026-01-01", seed=99,
        prompt_template="Q: {input}",
    )
    assert card["model_version"] == "gpt-x@2026-01-01"
    assert card["seed"] == 99
    assert card["prompt_template"] == "Q: {input}"
    # all three live in the HASHED body so they are bound by payload_hash
    body = {k: v for k, v in card.items() if k not in ("integrity", "meta")}
    blob = json.dumps(body, sort_keys=True)
    for needle in ("gpt-x@2026-01-01", "99", "Q: "):
        assert needle in blob


def test_seed_changes_verdict_hash(example_root):
    suite = _load_suite(example_root)
    a = run_suite_against_adapter(suite, MockAdapter(), "m@1", seed=1)
    b = run_suite_against_adapter(suite, MockAdapter(), "m@1", seed=2)
    # different seed -> different pinned input -> different payload hash
    assert a["integrity"]["payload_hash"] != b["integrity"]["payload_hash"]


# --- trust boundary: verify ---------------------------------------------------


def test_verify_run_scorecard_ok(tmp_path, example_root):
    out = str(tmp_path / "run.json")
    assert main([
        "run", "--suite", example_root, "--adapter", "mock",
        "--model-version", "m@1", "--seed", "7", "--out", out,
    ]) == 0
    assert scorecard.verify(out) is True
    # via the CLI entrypoint too (the documented trust mechanism)
    assert main(["verify", "--scorecard", out]) == 0


def test_verify_run_scorecard_tampered_passed_flag(tmp_path, example_root):
    out = str(tmp_path / "run.json")
    main([
        "run", "--suite", example_root, "--adapter", "mock",
        "--model-version", "m@1", "--seed", "7", "--out", out,
    ])
    card = json.load(open(out))
    card["per_test"][0]["passed"] = not card["per_test"][0]["passed"]
    open(out, "w").write(json.dumps(card))
    assert scorecard.verify(out) is False
    assert main(["verify", "--scorecard", out]) == 1


def test_verify_run_scorecard_tampered_decision(tmp_path, example_root):
    out = str(tmp_path / "run.json")
    main([
        "run", "--suite", example_root, "--adapter", "mock",
        "--model-version", "m@1", "--seed", "7", "--out", out,
    ])
    card = json.load(open(out))
    # flip the decision but leave totals intact -> re-derived decision mismatches
    card["decision"] = "PASSED" if card["decision"] == "FAILED" else "FAILED"
    # keep payload_hash consistent with the new body so only the decision-rule
    # check can catch it (proves we re-derive, not merely hash-compare)
    body = {k: v for k, v in card.items() if k not in ("integrity", "meta")}
    from evalsmith.hashing import content_hash
    card["integrity"]["payload_hash"] = content_hash(body)
    open(out, "w").write(json.dumps(card))
    assert scorecard.verify(out) is False


def test_verify_run_scorecard_total_bound_to_leaves(tmp_path, example_root):
    """A FAILED run must not be forgeable as PASSED by shrinking `total` to
    `passed` while leaving the real (merkle-bound) per-test leaves intact.

    The mock adapter fails most cases, so the honest decision is FAILED. Forge
    total==passed and decision=PASSED, then FULLY re-sign; verify must reject it
    because `total` is bound to the number of per-test leaves (the M5 trust
    mechanism's per-test evidence is not decorative).
    """
    from evalsmith.hashing import content_hash, merkle_root

    out = str(tmp_path / "run.json")
    main([
        "run", "--suite", example_root, "--adapter", "mock",
        "--model-version", "m@1", "--seed", "7", "--out", out,
    ])
    card = json.load(open(out))
    assert card["decision"] == "FAILED"  # mock fails most cases
    assert len(card["per_test"]) > card["totals"]["passed"]

    card["totals"]["total"] = card["totals"]["passed"]  # lie: total == passed
    card["decision"] = "PASSED"  # lie
    body = {k: v for k, v in card.items() if k not in ("integrity", "meta")}
    card["integrity"]["payload_hash"] = content_hash(body)
    leaves = [t["leaf_hash"] for t in sorted(card["per_test"], key=lambda t: t["test_id"])]
    card["integrity"]["merkle_root"] = merkle_root(leaves)
    open(out, "w").write(json.dumps(card, sort_keys=True, separators=(",", ":")))
    assert scorecard.verify(out) is False


# --- usage / failure paths ----------------------------------------------------


def test_unknown_adapter_is_usage_error(tmp_path, example_root):
    out = str(tmp_path / "x.json")
    rc = main([
        "run", "--suite", example_root, "--adapter", "does_not_exist", "--out", out,
    ])
    assert rc == 2  # usage error, not internal error (3)
    import os
    assert not os.path.exists(out)  # fail closed: no scorecard written


def test_get_adapter_raises_adapter_error():
    with pytest.raises(AdapterError):
        get_adapter("nope")


def test_raising_adapter_fails_test_not_run():
    class Boom:
        adapter_name = "boom"

        def invoke(self, prompt, seed):
            raise RuntimeError("endpoint down")

    # a model that errors is a failed test, never an abort
    assert _run_test(Boom(), "p", 1, Assertion(kind="contains_keys", target=["a"])) is False


def test_non_string_adapter_output_fails_closed():
    class WrongType:
        adapter_name = "wrong"

        def invoke(self, prompt, seed):
            return {"not": "a string"}  # violates invoke -> str contract

    assert _run_test(WrongType(), "p", 1, Assertion(kind="exit_zero", target=None)) is False


def test_raising_adapter_does_not_abort_full_run(example_root):
    suite = _load_suite(example_root)

    class Boom:
        adapter_name = "boom"

        def invoke(self, prompt, seed):
            raise RuntimeError("endpoint down")

    card = run_suite_against_adapter(suite, Boom(), "m@1", seed=1)
    # run completes, every test failed, decision FAILED, and it still verifies
    assert card["decision"] == "FAILED"
    assert card["totals"]["passed"] == 0
    assert card["totals"]["total"] > 0


def test_output_is_bound_into_verdict(example_root):
    """Two adapters with DIFFERENT outputs but the SAME pass/fail must produce
    DIFFERENT payload hashes — the scorecard binds what the model actually said,
    not merely the derived verdict (else the reproducibility claim is hollow)."""
    suite = _load_suite(example_root)

    class Const:
        adapter_name = "const"

        def __init__(self, token):
            self._token = token

        def invoke(self, prompt, seed):
            # output never satisfies the extraction suite -> all tests fail either
            # way, so pass/fail is identical across the two adapters
            return json.dumps({"unrelated": self._token})

    a = run_suite_against_adapter(suite, Const("alpha"), "m@1", seed=1)
    b = run_suite_against_adapter(suite, Const("beta"), "m@1", seed=1)
    assert a["decision"] == b["decision"] == "FAILED"
    assert [t["passed"] for t in a["per_test"]] == [t["passed"] for t in b["per_test"]]
    # ... yet the hashed verdicts differ because the model OUTPUTS differ
    assert a["integrity"]["payload_hash"] != b["integrity"]["payload_hash"]


def test_per_test_records_output_hash(example_root):
    suite = _load_suite(example_root)
    card = run_suite_against_adapter(suite, MockAdapter(), "m@1", seed=1)
    for entry in card["per_test"]:
        assert isinstance(entry.get("output_hash"), str) and len(entry["output_hash"]) == 64


def test_mock_adapter_deterministic():
    m = MockAdapter()
    assert m.invoke("hello", 5) == m.invoke("hello", 5)
    assert m.invoke("hello", 5) != m.invoke("hello", 6)
    assert m.invoke("a", 5) != m.invoke("b", 5)


# --- edge cases: empty suite emit/verify agreement ---------------------------


def test_empty_suite_emit_and_verify_agree(tmp_path):
    """A run over a zero-case suite must not be stamped PASSED (vacuous truth),
    and — critically — emission must agree with verification. Regression for an
    emit/verify divergence where the runner wrote decision=PASSED for total==0
    while `_verify_run` re-derived FAILED, so the freshly written scorecard could
    not pass its own integrity check."""
    from evalsmith.model import Capability, Suite

    empty = Suite(capability=Capability(id="c", title="t", description="d", version="1"), cases=[])
    card = run_suite_against_adapter(empty, MockAdapter(), "m@1", seed=1)
    assert card["decision"] == "FAILED"  # empty != vacuous pass
    assert card["totals"]["total"] == 0
    out = str(tmp_path / "empty.json")
    scorecard.write(card, out)
    assert scorecard.verify(out) is True  # emit and verify agree


# --- edge cases: a hanging adapter must not wedge the run --------------------


def test_invoke_times_out_on_hanging_adapter():
    """A hung adapter (never returns, never raises) fails closed as None rather
    than blocking the runner forever."""
    import time as _time

    from evalsmith.runner_model import _invoke

    class Hang:
        adapter_name = "hang"

        def invoke(self, prompt, seed):
            _time.sleep(30)  # far past the tiny budget below
            return "{}"

    assert _invoke(Hang(), "p", 1, timeout_s=0.1) is None


def test_hanging_adapter_does_not_wedge_full_run(example_root):
    """The whole run completes (bounded) with a FAILED verdict when the adapter
    hangs on every case — the reproducible-scorecard promise cannot be defeated
    by a single wedged endpoint."""
    import time as _time

    suite = _load_suite(example_root)

    class Hang:
        adapter_name = "hang"

        def invoke(self, prompt, seed):
            _time.sleep(30)
            return "{}"

    card = run_suite_against_adapter(suite, Hang(), "m@1", seed=1, invoke_timeout_s=0.05)
    assert card["decision"] == "FAILED"
    assert card["totals"]["passed"] == 0
    assert card["totals"]["total"] > 0
