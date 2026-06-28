"""Escaped-bug -> planted-mutant flywheel intake (milestone 3, v1 / post-MVP).

Turn a reported capability failure the suite *missed* into a NEW planted-mutant
control PLUS a regression test case, so the suite provably now catches the
escaped behavior and the mutant bank grows from real incidents. Each authored
control carries **incident attribution** (it is credited to its source incident
id). After authoring, the meta-eval re-verifies the (larger) bank.

Fail-closed (TECH_SPEC §5.5 spirit): every malformed/untrustworthy incident
raises ``IntakeError`` (exit 2) and leaves the example tree byte-for-byte
unchanged — nothing is written until ALL validation and self-verification of the
authored control has passed.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from typing import Any, List, Optional

from . import config as config_mod
from . import loader, runner
from .errors import IntakeError
from .model import Assertion, Subject, TestCase

REQUIRED_INCIDENT_KEYS = (
    "incident_id",
    "capability_id",
    "title",
    "input",
    "expected",
    "observed",
)


@dataclass
class IntakeResult:
    incident_id: str
    mutant_file: str  # basename written into mutants/
    mutant_id: str
    regression_test_id: str
    bank_size_before: int
    bank_size_after: int


# --------------------------------------------------------------------------- #
# Incident loading / validation
# --------------------------------------------------------------------------- #


def load_incident(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            incident = json.load(fh)
    except OSError as exc:
        raise IntakeError(f"intake: cannot open incident: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise IntakeError(f"intake: incident is not valid JSON: {exc}") from exc
    if not isinstance(incident, dict):
        raise IntakeError("intake: incident must be a JSON object")
    for key in REQUIRED_INCIDENT_KEYS:
        if key not in incident:
            raise IntakeError(f"intake: incident missing required key: {key!r}")
    if not isinstance(incident["incident_id"], str) or not incident["incident_id"]:
        raise IntakeError("intake: incident_id must be a non-empty string")
    if not isinstance(incident["capability_id"], str):
        raise IntakeError("intake: capability_id must be a string")
    if not isinstance(incident["title"], str) or not incident["title"]:
        raise IntakeError("intake: title must be a non-empty string")
    return incident


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


# --------------------------------------------------------------------------- #
# Mutant synthesis
# --------------------------------------------------------------------------- #


def synthesize_mutant(incident: dict, ordinal: int) -> str:
    """Synthesize planted-mutant source from an incident report.

    Supports the 'dropped whitelisted field' pattern: the observed (degraded)
    result is a strict subset of the expected result. Raises ``IntakeError`` for
    unrecognised patterns (fail-closed — we never author a hollow control).
    """
    expected = incident["expected"]
    observed = incident["observed"]
    input_data = incident["input"]

    exp_result = expected.get("result") if isinstance(expected, dict) else None
    obs_result = observed.get("result") if isinstance(observed, dict) else None
    fields = input_data.get("fields") if isinstance(input_data, dict) else None

    if (
        isinstance(exp_result, dict)
        and isinstance(obs_result, dict)
        and isinstance(fields, list)
        and set(obs_result.keys()) < set(exp_result.keys())
        and len(fields) >= 2
    ):
        return _make_drop_field_mutant(incident, len(fields))

    raise IntakeError(
        "intake: cannot derive a mutation from the incident diff "
        "(unsupported pattern; only 'dropped whitelisted field' is supported)"
    )


def _make_drop_field_mutant(incident: dict, n: int) -> str:
    """Source for a mutant that silently drops the last field when exactly *n*
    fields are requested — generalising the 'dropped present field' escape so it
    is a real behavioral defect, not a single-input needle."""
    incident_id = incident["incident_id"]
    title = incident["title"]
    note = f"{title} (intake from incident {incident_id})"
    lines = [
        "#!/usr/bin/env python3",
        f"# mutation_note: {note}",
        f"# incident_id: {incident_id}",
        "import json",
        "import sys",
        "",
        "data = json.loads(sys.stdin.readline())",
        'record = data.get("record", {})',
        'fields = list(data.get("fields", []))',
        f"# Bug: when exactly {n} fields are requested, the last is silently dropped.",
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


# --------------------------------------------------------------------------- #
# Orchestration
# --------------------------------------------------------------------------- #


def _next_ordinal(mutant_files: List[str]) -> int:
    nums = [
        int(m.group(1))
        for f in mutant_files
        if (m := re.match(r"^m(\d+)_", f)) is not None
    ]
    return (max(nums) + 1) if nums else 1


def _regression_case(incident: dict) -> TestCase:
    """A regression test that pins the previously-escaped behavior: feed the
    incident input, assert the (correct) expected output. Correct references
    pass it; the new mutant fails it."""
    reg_id = ("regression_" + _slug(incident["incident_id"]))[:64]
    if not reg_id or reg_id == "regression_":
        raise IntakeError("intake: incident_id does not yield a valid test id")
    return TestCase(
        id=reg_id,
        input=incident["input"],
        assertion=Assertion(kind="equals", target=incident["expected"]),
        weight=1,
    )


def _atomic_append_line(path: str, line: str) -> None:
    """Append one newline-terminated line to a text file atomically."""
    with open(path, "r", encoding="utf-8") as fh:
        body = fh.read()
    if body and not body.endswith("\n"):
        body += "\n"
    body += line + "\n"
    dir_ = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=dir_, prefix=".cases.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(body)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def run(incident_path: str, root: str) -> IntakeResult:
    """Convert an escaped-bug incident into a new planted-mutant control + a
    regression test. Returns an :class:`IntakeResult`; raises ``IntakeError``
    (or another typed error) on any failure, leaving the example unchanged."""
    incident = load_incident(incident_path)
    incident_id = incident["incident_id"]

    # Validate the target example by loading it the same way ``score`` does.
    # A malformed example fails closed here (ConfigError/LoaderError/SuiteError).
    cfg = config_mod.load(root)
    suite, references, mutants = loader.load_all(cfg)

    # Trust boundary 1: the incident must describe THIS capability.
    if incident["capability_id"] != suite.capability.id:
        raise IntakeError(
            f"intake: incident capability_id {incident['capability_id']!r} does not "
            f"match example capability {suite.capability.id!r}"
        )

    # Trust boundary 2: the incident must be a genuine degradation.
    if incident["observed"] == incident["expected"]:
        raise IntakeError(
            "intake: incident observed == expected (no degradation to control for)"
        )

    if not references:
        raise IntakeError("intake: example has no references to validate against")

    # Build the regression test and reject any incident already ingested.
    reg_case = _regression_case(incident)
    if any(c.id == reg_case.id for c in suite.cases):
        raise IntakeError(
            f"intake: incident {incident_id!r} already ingested "
            f"(regression test {reg_case.id!r} exists)"
        )

    # Trust boundary 3: the incident's 'expected' must be what a correct
    # reference actually produces — otherwise the regression test would
    # false-fail a good reference and wrongly BLOCK the suite. Validating
    # against EVERY reference also guards against an overfit single impl.
    interp = sys.executable
    for ref in references:
        if not runner.run_case(interp, ref, reg_case, cfg.timeout_s):
            raise IntakeError(
                f"intake: incident 'expected' is not reproduced by reference "
                f"{ref.id!r}; the report is inconsistent with known-good behavior"
            )

    # Synthesize the mutant and stage it in a temp file so we can self-verify
    # BEFORE touching the example (fail-closed: no partial artifacts).
    mutants_dir = os.path.join(cfg.root, cfg.mutants_dir)
    bank_before = len([f for f in os.listdir(mutants_dir) if f.endswith(".py")])
    ordinal = _next_ordinal(sorted(os.listdir(mutants_dir)))

    mutant_src = synthesize_mutant(incident, ordinal)

    slug = _slug(incident["title"]) or _slug(incident_id) or "control"
    filename = f"m{ordinal:03d}_{slug}"[:60] + ".py"
    if not re.match(r"^[a-z0-9_]+$", filename[:-3]):
        raise IntakeError(f"intake: derived mutant id {filename[:-3]!r} is not a valid slug")
    final_path = os.path.join(mutants_dir, filename)
    if os.path.exists(final_path):
        raise IntakeError(f"intake: mutant file {filename!r} already exists")

    with tempfile.TemporaryDirectory() as staging:
        staged = os.path.join(staging, filename)
        with open(staged, "w", encoding="utf-8") as fh:
            fh.write(mutant_src)

        # The flywheel invariant: the authored control MUST be killed by the
        # regression test (the suite now catches the escaped bug). A surviving
        # control is a hollow result — reject it.
        staged_subject = Subject(
            id=filename[:-3], kind="mutant", path=staged, expected="fail_some"
        )
        if runner.run_case(interp, staged_subject, reg_case, cfg.timeout_s):
            raise IntakeError(
                "intake: synthesized control is NOT killed by its regression test "
                "(it does not reproduce the escaped bug) — refusing to add a hollow control"
            )

        # All checks passed — commit both artifacts.
        os.replace(staged, final_path)

    try:
        cases_path = loader._resolve_within(cfg.root, cfg.cases_file, "cases")
        reg_line = json.dumps(
            reg_case.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        _atomic_append_line(cases_path, reg_line)
    except BaseException:
        # Roll back the mutant so a failed append never leaves a half-ingested
        # incident (the mutant without its regression test).
        if os.path.exists(final_path):
            os.unlink(final_path)
        raise

    bank_after = len([f for f in os.listdir(mutants_dir) if f.endswith(".py")])
    return IntakeResult(
        incident_id=incident_id,
        mutant_file=filename,
        mutant_id=filename[:-3],
        regression_test_id=reg_case.id,
        bank_size_before=bank_before,
        bank_size_after=bank_after,
    )
