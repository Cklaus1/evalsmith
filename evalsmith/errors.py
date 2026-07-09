"""Typed exceptions. Every fail-closed path raises one of these.

Each carries an `exit_code` per TECH_SPEC §6.3:
  2 = validation / usage error (no scorecard written)
  3 = internal error (no scorecard written)
"""

from __future__ import annotations


class EvalsmithError(Exception):
    """Base class for all evalsmith errors."""

    exit_code: int = 3


class ConfigError(EvalsmithError):
    """evalsmith.toml missing required keys, wrong types, or loosened thresholds."""

    exit_code = 2


class SuiteError(EvalsmithError):
    """cases.jsonl malformed, duplicate test id, or unknown assertion kind."""

    exit_code = 2


class LoaderError(EvalsmithError):
    """A subject path is missing, escapes the root, or expected/kind mismatch."""

    exit_code = 2


class AuthorError(EvalsmithError):
    """Capability spec is malformed or the auto-authoring heuristic failed."""

    exit_code = 2


class IntakeError(EvalsmithError):
    """Incident report is malformed, untrustworthy, or cannot be turned into a
    valid planted-mutant control (escaped-bug flywheel, milestone 3)."""

    exit_code = 2


class AdapterError(EvalsmithError):
    """An adapter name cannot be resolved, or the requested adapter is unusable
    (model-agnostic runner, milestone 5). A bad --adapter is a usage error."""

    exit_code = 2


class IntegrityError(EvalsmithError):
    """Scorecard integrity could not be verified."""

    exit_code = 1


class InternalError(EvalsmithError):
    """Unexpected internal failure."""

    exit_code = 3
