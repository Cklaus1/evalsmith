import json
import os
import sys

import pytest

from evalsmith import config, loader, runner, sandbox
from evalsmith.model import Assertion, Subject, Suite, Capability, TestCase


def _make_subject(tmp_path, name, body, kind="reference"):
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return Subject(
        id=name[:-3],
        kind=kind,
        path=str(p),
        expected="pass_all" if kind == "reference" else "fail_some",
    )


ECHO = """
import json, sys
d = json.loads(sys.stdin.readline())
print(json.dumps({"result": d.get("fields", [])}))
"""


def test_sandbox_hermetic(tmp_path):
    script = tmp_path / "env.py"
    script.write_text(
        "import os,json,sys\n"
        "sys.stdin.readline()\n"
        'print(json.dumps({"path": os.environ.get("PATH"), '
        '"hashseed": os.environ.get("PYTHONHASHSEED")}))\n',
        encoding="utf-8",
    )
    inv = sandbox.invoke(sys.executable, str(script), "{}\n", 10)
    out = json.loads(inv.stdout)
    assert out["path"] == ""
    assert out["hashseed"] == "0"
    assert inv.exit_code == 0
    assert not inv.timed_out


def test_sandbox_timeout(tmp_path):
    script = tmp_path / "slow.py"
    script.write_text("import time\ntime.sleep(5)\n", encoding="utf-8")
    inv = sandbox.invoke(sys.executable, str(script), "{}\n", 1)
    assert inv.timed_out
    assert inv.crashed


def test_sandbox_invalid_utf8_stdout_does_not_raise(tmp_path):
    """A subject emitting invalid UTF-8 must not crash the harness (INV-3).

    Strict decoding inside subprocess.run(text=True) would raise
    UnicodeDecodeError and abort the whole meta-eval; the sandbox decodes
    leniently so garbage bytes become garbage text instead.
    """
    script = tmp_path / "badutf8.py"
    script.write_text(
        "import os,sys\nsys.stdin.readline()\n"
        r"os.write(1, b'\xff\xfe\x80 not valid utf8\n')" + "\n",
        encoding="utf-8",
    )
    inv = sandbox.invoke(sys.executable, str(script), "{}\n", 10)  # must not raise
    assert isinstance(inv.stdout, str)
    assert "�" in inv.stdout  # replacement char present
    assert inv.exit_code == 0


def test_invalid_utf8_subject_is_fail_not_crash(tmp_path):
    """INV-3 end-to-end: a mutant whose output is invalid UTF-8 is KILLED (its
    test fails), never an abort of the run."""
    body = (
        "# mutation_note: emits invalid utf-8 bytes\n"
        "import os,sys\nsys.stdin.readline()\n"
        r"os.write(1, b'\xff\xfe garbage')" + "\n"
    )
    subj = _make_subject(tmp_path, "mbad.py", body, kind="mutant")
    case = TestCase("t", {"fields": [1]}, Assertion("equals", {"result": [1]}))
    res = runner.run_suite(_suite(case), subj)  # must not raise
    assert res.per_test_pass["t"] is False
    assert res.observed == "fail_some"
    assert res.killed is True


def test_sandbox_uses_passed_interpreter(tmp_path):
    script = tmp_path / "interp.py"
    script.write_text(
        'import sys,json\nsys.stdin.readline()\nprint(json.dumps(sys.executable))\n',
        encoding="utf-8",
    )
    inv = sandbox.invoke(sys.executable, str(script), "{}\n", 10)
    assert json.loads(inv.stdout) == sys.executable


def _suite(case):
    cap = Capability("c", "t", "d", "1.0.0")
    return Suite(capability=cap, cases=[case])


def test_equals_pass_and_fail(tmp_path):
    body = (
        "import json,sys\n"
        "d=json.loads(sys.stdin.readline())\n"
        'print(json.dumps({"result": d["fields"]}))\n'
    )
    subj = _make_subject(tmp_path, "s.py", body)
    case = TestCase(
        "t", {"fields": [1, 2]}, Assertion("equals", {"result": [1, 2]})
    )
    res = runner.run_suite(_suite(case), subj)
    assert res.observed == "pass_all"


def test_crash_is_fail(tmp_path):
    subj = _make_subject(tmp_path, "crash.py", "raise SystemExit(1)\n")
    case = TestCase("t", {}, Assertion("equals", {"result": []}))
    res = runner.run_suite(_suite(case), subj)
    assert res.observed == "fail_some"
    assert res.per_test_pass["t"] is False


def test_crash_after_correct_output_is_fail(tmp_path):
    """INV-3 / §5.1: a subject that prints correct JSON then exits non-zero is a
    crash and MUST fail — otherwise a broken/crashing subject silently survives.
    """
    body = (
        "import json,sys\n"
        "d=json.loads(sys.stdin.readline())\n"
        'print(json.dumps({"result": d["fields"]}))\n'
        "sys.stdout.flush()\n"
        "sys.exit(1)  # crash AFTER emitting correct output\n"
    )
    subj = _make_subject(tmp_path, "crashgood.py", body, kind="mutant")
    case = TestCase(
        "t", {"fields": [1, 2]}, Assertion("equals", {"result": [1, 2]})
    )
    res = runner.run_suite(_suite(case), subj)
    assert res.per_test_pass["t"] is False
    assert res.observed == "fail_some"
    assert res.killed is True  # the mutant is correctly killed


def test_timeout_is_fail(tmp_path):
    subj = _make_subject(tmp_path, "slow.py", "import time\ntime.sleep(5)\n")
    case = TestCase("t", {}, Assertion("exit_zero", None))
    res = runner.run_suite(_suite(case), subj, timeout_s=1)
    assert res.observed == "fail_some"


def test_non_json_is_fail(tmp_path):
    subj = _make_subject(tmp_path, "nj.py", "print('not json at all')\n")
    case = TestCase("t", {}, Assertion("equals", {"result": []}))
    res = runner.run_suite(_suite(case), subj)
    assert res.per_test_pass["t"] is False


def test_exit_zero_assertion(tmp_path):
    subj = _make_subject(tmp_path, "ok.py", "print('{}')\n")
    case = TestCase("t", {}, Assertion("exit_zero", None))
    res = runner.run_suite(_suite(case), subj)
    assert res.per_test_pass["t"] is True


def test_contains_keys(tmp_path):
    subj = _make_subject(
        tmp_path, "ck.py",
        'import json,sys\nsys.stdin.readline()\nprint(json.dumps({"result": {}, "x": 1}))\n',
    )
    case = TestCase("t", {}, Assertion("contains_keys", ["result", "x"]))
    res = runner.run_suite(_suite(case), subj)
    assert res.per_test_pass["t"] is True


def test_regex_match_redos_is_bounded():
    """A subject's crafted output must not hang the harness on a backtracking
    regex; the bounded search returns (fail-closed) instead of spinning forever.
    """
    import time

    evil = r"(a+)+$"
    # 25 a's + a non-match: enough backtracking to exceed the watchdog budget,
    # but small enough that the abandoned daemon thread unwinds quickly after.
    payload = {"x": "a" * 25 + "b"}
    t0 = time.time()
    res = runner.evaluate_assertion(Assertion("regex_match", evil), payload, 0)
    elapsed = time.time() - t0
    assert res is False  # fail-closed, no match
    # Forward progress: the *call* must return promptly even under CPU
    # contention. Generous bound — the point is "does not hang", not a tight SLA.
    assert elapsed < 10.0, f"regex_match was not bounded (took {elapsed:.1f}s)"


def test_regex_match_oversized_payload_fails_closed():
    """A pathologically long subject output is rejected (fail-closed) before any
    expensive scan, so length alone cannot be used to stall the harness."""
    huge = "a" * (64 * 1024 + 1)
    res = runner.evaluate_assertion(Assertion("regex_match", r"a"), huge, 0)
    assert res is False


def test_regex_match_normal_still_works():
    res = runner.evaluate_assertion(
        Assertion("regex_match", r'"ok":\s*true'), {"ok": True}, 0
    )
    assert res is True


def test_bool_int_distinguished():
    # true must not equal 1 (JSON type-strictness)
    assert runner.evaluate_assertion(Assertion("equals", {"a": True}), {"a": 1}, 0) is False
    assert runner.evaluate_assertion(Assertion("equals", {"a": True}), {"a": True}, 0) is True


def test_references_pass_all_cases(example_root):
    cfg = config.load(example_root)
    suite, references, _ = loader.load_all(cfg)
    for ref in references:
        res = runner.run_suite(suite, ref, timeout_s=cfg.timeout_s)
        assert res.observed == "pass_all", f"{ref.id} failed: {res.per_test_pass}"
