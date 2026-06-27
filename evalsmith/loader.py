"""Load capability / suite / references / mutants from disk into model objects.

Fail-closed: every malformed input raises a typed error (exit code 2).
"""

from __future__ import annotations

import json
import os
from typing import List, Tuple

from .config import Config
from .errors import LoaderError, SuiteError
from .model import (
    ASSERTION_KINDS,
    EXPECTED_VALUES,
    SLUG_RE,
    Assertion,
    Capability,
    Subject,
    Suite,
    TestCase,
)


def _resolve_within(root: str, rel: str, what: str) -> str:
    """Resolve ``rel`` under ``root`` and reject path traversal (escapes root)."""
    root_abs = os.path.abspath(root)
    candidate = os.path.abspath(os.path.join(root_abs, rel))
    # Must remain inside root.
    if candidate != root_abs and not candidate.startswith(root_abs + os.sep):
        raise LoaderError(f"{what}: path '{rel}' escapes example root")
    return candidate


def load_capability(config: Config) -> Capability:
    path = _resolve_within(config.root, config.capability_file, "capability")
    if not os.path.isfile(path):
        raise LoaderError(f"capability: file not found: {config.capability_file}")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as exc:
        raise LoaderError(f"capability: invalid JSON: {exc}") from exc
    for key in ("id", "title", "description", "version"):
        if key not in data or not isinstance(data[key], str):
            raise LoaderError(f"capability: missing/invalid string field '{key}'")
    if not SLUG_RE.match(data["id"]):
        raise LoaderError(f"capability: id '{data['id']}' is not a valid slug")
    return Capability(
        id=data["id"],
        title=data["title"],
        description=data["description"],
        version=data["version"],
    )


def _parse_case(obj: dict, lineno: int) -> TestCase:
    if not isinstance(obj, dict):
        raise SuiteError(f"cases.jsonl line {lineno}: not a JSON object")
    tid = obj.get("id")
    if not isinstance(tid, str) or not SLUG_RE.match(tid):
        raise SuiteError(f"cases.jsonl line {lineno}: invalid test id {tid!r}")
    if "input" not in obj:
        raise SuiteError(f"cases.jsonl line {lineno}: missing 'input'")
    assertion = obj.get("assertion")
    if not isinstance(assertion, dict):
        raise SuiteError(f"cases.jsonl line {lineno}: missing 'assertion' object")
    kind = assertion.get("kind")
    if kind not in ASSERTION_KINDS:
        raise SuiteError(
            f"cases.jsonl line {lineno}: unknown assertion kind {kind!r}"
        )
    if "target" not in assertion and kind != "exit_zero":
        raise SuiteError(f"cases.jsonl line {lineno}: assertion missing 'target'")
    weight = obj.get("weight", 1)
    if not isinstance(weight, int) or isinstance(weight, bool) or weight < 1:
        raise SuiteError(f"cases.jsonl line {lineno}: weight must be int >= 1")
    return TestCase(
        id=tid,
        input=obj["input"],
        assertion=Assertion(kind=kind, target=assertion.get("target")),
        weight=weight,
    )


def load_cases(config: Config) -> List[TestCase]:
    path = _resolve_within(config.root, config.cases_file, "cases")
    if not os.path.isfile(path):
        raise SuiteError(f"cases: file not found: {config.cases_file}")
    cases: List[TestCase] = []
    seen: set = set()
    with open(path, "r", encoding="utf-8") as fh:
        for lineno, raw in enumerate(fh, start=1):
            line = raw.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise SuiteError(
                    f"cases.jsonl line {lineno}: malformed JSON: {exc}"
                ) from exc
            case = _parse_case(obj, lineno)
            if case.id in seen:
                raise SuiteError(
                    f"cases.jsonl line {lineno}: duplicate test id '{case.id}'"
                )
            seen.add(case.id)
            cases.append(case)
    if not cases:
        raise SuiteError("cases: suite has zero test cases")
    return cases


def load_suite(config: Config) -> Suite:
    capability = load_capability(config)
    cases = load_cases(config)
    return Suite(capability=capability, cases=cases)


def _load_subjects(config: Config, subdir: str, kind: str) -> List[Subject]:
    base = _resolve_within(config.root, subdir, f"{kind}s")
    if not os.path.isdir(base):
        raise LoaderError(f"{kind}s: directory not found: {subdir}")
    expected = "pass_all" if kind == "reference" else "fail_some"
    if expected not in EXPECTED_VALUES:  # defensive
        raise LoaderError(f"{kind}s: internal expected mismatch")
    subjects: List[Subject] = []
    for name in sorted(os.listdir(base)):
        if not name.endswith(".py"):
            continue
        sid = name[:-3]
        if not SLUG_RE.match(sid):
            raise LoaderError(f"{kind}s: file '{name}' is not a valid slug id")
        path = os.path.join(base, name)
        if not os.path.isfile(path):
            raise LoaderError(f"{kind}s: subject path missing: {name}")
        note = None
        if kind == "mutant":
            note = _read_mutation_note(path)
        subjects.append(
            Subject(
                id=sid,
                kind=kind,
                path=path,
                expected=expected,
                mutation_note=note,
            )
        )
    # id-sorted (already sorted via listdir sort, but enforce explicitly)
    subjects.sort(key=lambda s: s.id)
    return subjects


def _read_mutation_note(path: str) -> str:
    """Extract a `# mutation_note: ...` line if present; default to filename."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for _ in range(40):
                line = fh.readline()
                if not line:
                    break
                stripped = line.strip()
                if stripped.lower().startswith("# mutation_note:"):
                    return stripped.split(":", 1)[1].strip()
    except OSError:
        pass
    return os.path.basename(path)


def load_references(config: Config) -> List[Subject]:
    return _load_subjects(config, config.references_dir, "reference")


def load_mutants(config: Config) -> List[Subject]:
    return _load_subjects(config, config.mutants_dir, "mutant")


def load_all(config: Config) -> Tuple[Suite, List[Subject], List[Subject]]:
    suite = load_suite(config)
    references = load_references(config)
    mutants = load_mutants(config)
    return suite, references, mutants
