"""Regression tests for auto-authoring suites from a capability spec (M4).

These pin the fixes from the adversarial review of `evalsmith author`:
 - a thin spec (examples that don't cover every edge) still yields a suite that
   reaches RELEASED, because the author synthesizes the discriminating edge
   cases and self-verifies through the real pipeline before claiming success;
 - the author fails closed (exit 2, no leftover artifact) when it cannot author
   a releasable suite, instead of silently emitting a BLOCKED one;
 - malformed specs / behaviors fail closed with a validation error, not an
   uncaught internal crash;
 - the author refuses to overwrite an existing suite directory.
"""

import json
import os

import pytest

from evalsmith import author, config, gate, loader, metaeval
from evalsmith.cli import main
from evalsmith.errors import AuthorError


def _write_spec(tmp_path, obj, name="spec.json"):
    p = tmp_path / name
    p.write_text(json.dumps(obj), encoding="utf-8")
    return str(p)


def _score(root):
    cfg = config.load(root)
    suite, refs, mutants = loader.load_all(cfg)
    report = metaeval.run(suite, refs, mutants, timeout_s=cfg.timeout_s)
    return report, gate.decide(report, cfg)


_THIN_SPEC = {
    "id": "thin_extractor",
    "title": "Thin extractor",
    "description": "extract whitelisted fields",
    "version": "1.0.0",
    # Single behavior with no missing-field and no non-whitelisted-field example:
    # before the fix this authored a suite that only killed 2/5 mutants.
    "behaviors": [
        {
            "name": "extracts fields",
            "example_input": {"record": {"a": 1, "b": 2}, "fields": ["a", "b"]},
            "example_output": {"result": {"a": 1, "b": 2}},
        }
    ],
}


def test_thin_spec_authors_releasable_suite(tmp_path):
    """A spec whose examples don't exercise the edges must still RELEASE."""
    spec = _write_spec(tmp_path, _THIN_SPEC)
    out = str(tmp_path / "suite")
    author.author_suite(spec, out)

    report, decision = _score(out)
    assert decision.decision == "RELEASED", decision.reasons
    assert report.kill_rate >= 0.95, report.surviving_mutants
    assert report.false_fail_rate == 0.0


def test_authored_suite_uses_closed_assertion_enum(tmp_path):
    spec = _write_spec(tmp_path, _THIN_SPEC)
    out = str(tmp_path / "suite")
    author.author_suite(spec, out)
    cfg = config.load(out)
    suite, _, _ = loader.load_all(cfg)
    allowed = {"equals", "contains_keys", "jsonpath_equals", "regex_match", "exit_zero"}
    assert suite.cases, "authored suite has no cases"
    for case in suite.cases:
        assert case.assertion.kind in allowed


def test_author_via_cli_exit_zero(tmp_path):
    spec = _write_spec(tmp_path, _THIN_SPEC)
    out = str(tmp_path / "suite")
    assert main(["author", "--capability", spec, "--out", out]) == 0
    assert os.path.isfile(os.path.join(out, "evalsmith.toml"))


def test_undiscriminable_spec_fails_closed(tmp_path):
    """Self-verify safety net: a spec too thin to discriminate must NOT emit a
    BLOCKED suite under the guise of success — it fails closed and leaves no dir."""
    weak = {
        "id": "weak_cap",
        "title": "Weak",
        "description": "echo",
        "version": "1.0.0",
        # Fallback (non-field-extraction) pattern whose output is {} so the
        # empty-output mutant survives -> suite can't reach RELEASED.
        "behaviors": [
            {"name": "noop", "example_input": {"x": 1}, "example_output": {}}
        ],
    }
    spec = _write_spec(tmp_path, weak)
    out = str(tmp_path / "weaksuite")
    with pytest.raises(AuthorError):
        author.author_suite(spec, out)
    assert not os.path.exists(out), "fail-closed must leave no half-baked artifact"
    # And through the CLI: exit code 2 (validation), no crash.
    rc = main(["author", "--capability", spec, "--out", str(tmp_path / "weaksuite2")])
    assert rc == 2


def test_malformed_behavior_fails_closed(tmp_path):
    """A behavior missing example_input is a validation error (exit 2), not an
    uncaught internal crash (exit 3)."""
    bad = {
        "id": "bad",
        "title": "Bad",
        "description": "x",
        "version": "1.0.0",
        "behaviors": [{"name": "oops"}],
    }
    spec = _write_spec(tmp_path, bad)
    out = str(tmp_path / "suite")
    with pytest.raises(AuthorError):
        author.author_suite(spec, out)
    rc = main(["author", "--capability", spec, "--out", str(tmp_path / "suite2")])
    assert rc == 2


def test_missing_id_fails_closed(tmp_path):
    spec = _write_spec(tmp_path, {"title": "t", "description": "d", "version": "1.0.0"})
    with pytest.raises(AuthorError):
        author.author_suite(spec, str(tmp_path / "s"))


def test_non_slug_id_fails_closed(tmp_path):
    spec = _write_spec(
        tmp_path,
        {"id": "Bad-ID", "title": "t", "description": "d", "version": "1.0.0",
         "behaviors": _THIN_SPEC["behaviors"]},
    )
    with pytest.raises(AuthorError):
        author.author_suite(spec, str(tmp_path / "s"))


def test_unreadable_spec_fails_closed(tmp_path):
    with pytest.raises(AuthorError):
        author.author_suite(str(tmp_path / "nope.json"), str(tmp_path / "s"))


def test_refuses_to_overwrite_existing_suite(tmp_path):
    spec = _write_spec(tmp_path, _THIN_SPEC)
    out = str(tmp_path / "suite")
    author.author_suite(spec, out)  # succeeds
    with pytest.raises(AuthorError):
        author.author_suite(spec, out)  # second run must refuse


def test_authored_suite_is_deterministic(tmp_path):
    """Two authoring runs of the same spec produce byte-identical cases.jsonl."""
    spec = _write_spec(tmp_path, _THIN_SPEC)
    out_a = str(tmp_path / "a")
    out_b = str(tmp_path / "b")
    author.author_suite(spec, out_a)
    author.author_suite(spec, out_b)
    ca = open(os.path.join(out_a, "suite", "cases.jsonl")).read()
    cb = open(os.path.join(out_b, "suite", "cases.jsonl")).read()
    assert ca == cb
