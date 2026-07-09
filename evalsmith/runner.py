"""Run a Suite against one subject -> SubjectResult. Pure orchestration.

The assertion engine is a closed enum (INV-2): no eval/exec. A broken subject
(crash, timeout, non-JSON output) counts as a test *failure*, never an abort
(INV-3).
"""

from __future__ import annotations

import json
import re
import sys
import threading
from typing import Any, List, Optional

from . import sandbox
from .errors import SuiteError
from .hashing import leaf_hash
from .model import Assertion, Subject, SubjectResult, Suite, TestCase

# Subject stdout is untrusted; ``re`` has no interrupt, so a crafted string
# against a backtracking-prone pattern (ReDoS) could otherwise pin the
# (in-process, timeout-less) harness indefinitely. Two layers, both fail-closed
# (over-cap / over-budget -> no match):
#  1. a length cap — catastrophic backtracking scales with input length, and any
#     well-formed JSON subject result is far under this bound; and
#  2. a wall-clock watchdog for the short-but-pathological case the cap misses.
_REGEX_MAX_PAYLOAD = 64 * 1024
_REGEX_BUDGET_S = 1.0


def _bounded_regex_search(pattern: str, payload: str) -> bool:
    """``re.search`` bounded by length + a watchdog; fail-closed on overrun.

    Python's ``re`` cannot be interrupted mid-match, so a runaway search keeps
    burning CPU until it finishes on its own; the watchdog only stops *us* from
    blocking on it. The result of an over-budget search is reported as a
    non-match so a subject cannot stall the whole meta-eval.
    """
    if len(payload) > _REGEX_MAX_PAYLOAD:
        return False

    result: dict = {}

    def _work() -> None:
        try:
            result["matched"] = re.search(pattern, payload) is not None
        except re.error:
            result["matched"] = False

    t = threading.Thread(target=_work, daemon=True)
    t.start()
    t.join(_REGEX_BUDGET_S)
    if t.is_alive():  # over budget -> fail closed (daemon is abandoned)
        return False
    return bool(result.get("matched", False))


def _load_stdout_json(stdout: str) -> Optional[Any]:
    """Parse the subject's single stdout JSON line; None if unparseable."""
    text = stdout.strip()
    if not text:
        return None
    # The protocol writes exactly one JSON line; take the last non-empty line.
    last = text.splitlines()[-1].strip()
    try:
        return json.loads(last)
    except (json.JSONDecodeError, ValueError):
        return None


def _json_equal(a: Any, b: Any) -> bool:
    """Type-strict deep equality for JSON values.

    Unlike Python's ``==``, this treats ``True``/``False`` as distinct from
    ``1``/``0`` (so a bool->int coercion is detectable) and ints as distinct
    from floats of equal value, matching JSON type semantics.
    """
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            return False
        return all(_json_equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return False
        return all(_json_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return type(a) is type(b) and a == b
    return a == b


def _jsonpath_get(obj: Any, path: str) -> Any:
    """Minimal dotted/bracket path lookup. Raises KeyError/IndexError/TypeError.

    Supports: ``a.b.c`` and ``a[0].b``. Leading ``$.`` or ``$`` is stripped.
    """
    if path.startswith("$"):
        path = path[1:]
    if path.startswith("."):
        path = path[1:]
    cur = obj
    # tokenize on '.' but allow [idx]
    token = ""
    tokens: List[str] = []
    i = 0
    while i < len(path):
        ch = path[i]
        if ch == ".":
            if token:
                tokens.append(token)
                token = ""
        elif ch == "[":
            if token:
                tokens.append(token)
                token = ""
            j = path.index("]", i)
            tokens.append(path[i : j + 1])
            i = j
        else:
            token += ch
        i += 1
    if token:
        tokens.append(token)
    for tok in tokens:
        if tok.startswith("[") and tok.endswith("]"):
            idx = int(tok[1:-1])
            cur = cur[idx]
        else:
            cur = cur[tok]
    return cur


def evaluate_assertion(
    assertion: Assertion, stdout_json: Optional[Any], exit_code: int
) -> bool:
    """Evaluate a single declarative assertion. Returns pass/fail."""
    kind = assertion.kind
    target = assertion.target

    if kind == "exit_zero":
        return exit_code == 0

    if kind == "equals":
        if stdout_json is None:
            return False
        return _json_equal(stdout_json, target)

    if kind == "contains_keys":
        if not isinstance(stdout_json, dict):
            return False
        if not isinstance(target, list):
            return False
        return all(k in stdout_json for k in target)

    if kind == "jsonpath_equals":
        if stdout_json is None or not isinstance(target, dict):
            return False
        path = target.get("path")
        expected = target.get("value")
        if not isinstance(path, str):
            return False
        try:
            actual = _jsonpath_get(stdout_json, path)
        except (KeyError, IndexError, TypeError, ValueError):
            return False
        return _json_equal(actual, expected)

    if kind == "regex_match":
        if stdout_json is None or not isinstance(target, str):
            # regex matches against the raw stringified stdout JSON
            return False
        try:
            payload = (
                stdout_json
                if isinstance(stdout_json, str)
                else json.dumps(stdout_json, sort_keys=True)
            )
        except (TypeError, ValueError):
            return False
        # A subject controls ``payload``; a crafted string against a
        # backtracking-prone pattern can otherwise hang the (in-process,
        # timeout-less) harness forever. Bound the search with a wall-clock
        # watchdog and fail closed (no match) if it does not complete.
        return _bounded_regex_search(target, payload)

    # Unknown kind should have been rejected at load time; fail-closed.
    raise SuiteError(f"runner: unknown assertion kind {kind!r}")


def run_case(
    interpreter: str, subject: Subject, case: TestCase, timeout_s: int
) -> bool:
    """Run one test case against the subject; return pass/fail."""
    stdin_line = json.dumps(
        case.input, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    inv = sandbox.invoke(interpreter, subject.path, stdin_line, timeout_s)
    if inv.timed_out:
        return False
    # exit_zero asserts purely on exit code; other kinds need parsed stdout.
    if case.assertion.kind == "exit_zero":
        return evaluate_assertion(case.assertion, None, inv.exit_code)
    # Subject protocol (TECH_SPEC §5.1/§5.3): a subject signals success by
    # exiting 0. A non-zero exit is a crash and MUST fail the case (INV-3) even
    # if the subject happened to print correct-looking JSON to stdout *before*
    # crashing — otherwise a broken/crashing subject silently grades green.
    if inv.crashed:
        return False
    stdout_json = _load_stdout_json(inv.stdout)
    return evaluate_assertion(case.assertion, stdout_json, inv.exit_code)


def run_suite(
    suite: Suite,
    subject: Subject,
    timeout_s: int = 10,
    interpreter: Optional[str] = None,
) -> SubjectResult:
    """Run every case (in suite order) against ``subject``."""
    interp = interpreter or sys.executable
    per_test_pass: dict = {}
    for case in suite.cases:
        per_test_pass[case.id] = run_case(interp, subject, case, timeout_s)
    observed = "pass_all" if all(per_test_pass.values()) else "fail_some"
    killed: Optional[bool]
    if subject.kind == "mutant":
        killed = observed == "fail_some"
    else:
        killed = None
    result = SubjectResult(
        id=subject.id,
        kind=subject.kind,
        expected=subject.expected,
        observed=observed,
        killed=killed,
        per_test_pass=per_test_pass,
    )
    result.leaf_hash = leaf_hash(result.leaf_payload())
    return result
