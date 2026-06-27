"""Dataclasses for evalsmith. Stdlib only.

These mirror TECH_SPEC §3. Serialization helpers emit plain dicts that are
fed to ``hashing.canonical_json`` for deterministic output.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

SLUG_RE = re.compile(r"^[a-z0-9_]+$")

ASSERTION_KINDS = frozenset(
    {"equals", "contains_keys", "jsonpath_equals", "regex_match", "exit_zero"}
)
SUBJECT_KINDS = frozenset({"reference", "mutant"})
EXPECTED_VALUES = frozenset({"pass_all", "fail_some"})

SCHEMA_VERSION = "evalsmith/1"


@dataclass(frozen=True)
class Capability:
    id: str
    title: str
    description: str
    version: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "version": self.version,
        }


@dataclass(frozen=True)
class Assertion:
    kind: str
    target: Any

    def to_dict(self) -> Dict[str, Any]:
        return {"kind": self.kind, "target": self.target}


@dataclass(frozen=True)
class TestCase:
    id: str
    input: Any
    assertion: Assertion
    weight: int = 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "input": self.input,
            "assertion": self.assertion.to_dict(),
            "weight": self.weight,
        }


@dataclass(frozen=True)
class Subject:
    id: str
    kind: str  # "reference" | "mutant"
    path: str  # absolute path on disk
    expected: str  # "pass_all" | "fail_some"
    mutation_note: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "id": self.id,
            "kind": self.kind,
            "path": self.path,
            "expected": self.expected,
        }
        if self.mutation_note is not None:
            d["mutation_note"] = self.mutation_note
        return d


@dataclass(frozen=True)
class Suite:
    capability: Capability
    cases: List[TestCase]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "capability": self.capability.to_dict(),
            "cases": [c.to_dict() for c in self.cases],
        }


# --- runtime / result objects -------------------------------------------------


@dataclass
class TestOutcome:
    test_id: str
    passed: bool


@dataclass
class SubjectResult:
    id: str
    kind: str
    expected: str
    observed: str  # "pass_all" | "fail_some"
    killed: Optional[bool]  # mutants only; references => None
    per_test_pass: Dict[str, bool]
    leaf_hash: str = ""

    def leaf_payload(self) -> Dict[str, Any]:
        """The hashed leaf body (excludes leaf_hash itself)."""
        return {
            "id": self.id,
            "kind": self.kind,
            "expected": self.expected,
            "observed": self.observed,
            "killed": self.killed,
            "per_test_pass": dict(sorted(self.per_test_pass.items())),
        }

    def to_dict(self) -> Dict[str, Any]:
        d = self.leaf_payload()
        d["leaf_hash"] = self.leaf_hash
        return d


@dataclass
class TestDiscrimination:
    test_id: str
    kills_mutants: List[str]
    references_failed: List[str]
    discriminating: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "test_id": self.test_id,
            "kills_mutants": sorted(self.kills_mutants),
            "references_failed": sorted(self.references_failed),
            "discriminating": self.discriminating,
        }


@dataclass
class DiscriminationReport:
    references: List[SubjectResult]
    mutants: List[SubjectResult]
    per_test: List[TestDiscrimination]
    references_total: int
    references_failfree: int
    mutants_total: int
    mutants_killed: int
    kill_rate: float
    false_fail_rate: float
    surviving_mutants: List[str] = field(default_factory=list)
    killed_mutants: List[str] = field(default_factory=list)


@dataclass
class ReleaseDecision:
    decision: str  # "RELEASED" | "BLOCKED"
    reasons: List[str]
