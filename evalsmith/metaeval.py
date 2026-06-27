"""Meta-eval: run suite vs references + mutants -> DiscriminationReport (M1)."""

from __future__ import annotations

import sys
from typing import List, Optional

from . import runner
from .model import (
    DiscriminationReport,
    Subject,
    SubjectResult,
    Suite,
    TestDiscrimination,
)


def _round6(x: float) -> float:
    return round(x, 6)


def run(
    suite: Suite,
    references: List[Subject],
    mutants: List[Subject],
    timeout_s: int = 10,
    interpreter: Optional[str] = None,
) -> DiscriminationReport:
    """Run the suite against every reference and mutant (id-sorted)."""
    interp = interpreter or sys.executable

    ref_results: List[SubjectResult] = [
        runner.run_suite(suite, r, timeout_s=timeout_s, interpreter=interp)
        for r in sorted(references, key=lambda s: s.id)
    ]
    mut_results: List[SubjectResult] = [
        runner.run_suite(suite, m, timeout_s=timeout_s, interpreter=interp)
        for m in sorted(mutants, key=lambda s: s.id)
    ]

    references_total = len(ref_results)
    mutants_total = len(mut_results)
    references_failfree = sum(1 for r in ref_results if r.observed == "pass_all")
    mutants_killed = sum(1 for m in mut_results if m.observed == "fail_some")

    # INV-5: no proof from emptiness.
    if mutants_total == 0:
        kill_rate = 0.0
    else:
        kill_rate = _round6(mutants_killed / mutants_total)
    if references_total == 0:
        false_fail_rate = 1.0
    else:
        false_fail_rate = _round6(
            (references_total - references_failfree) / references_total
        )

    killed_mutants = sorted(
        m.id for m in mut_results if m.observed == "fail_some"
    )
    surviving_mutants = sorted(
        m.id for m in mut_results if m.observed != "fail_some"
    )

    per_test = _build_per_test(suite, ref_results, mut_results)

    return DiscriminationReport(
        references=ref_results,
        mutants=mut_results,
        per_test=per_test,
        references_total=references_total,
        references_failfree=references_failfree,
        mutants_total=mutants_total,
        mutants_killed=mutants_killed,
        kill_rate=kill_rate,
        false_fail_rate=false_fail_rate,
        surviving_mutants=surviving_mutants,
        killed_mutants=killed_mutants,
    )


def _build_per_test(
    suite: Suite,
    ref_results: List[SubjectResult],
    mut_results: List[SubjectResult],
) -> List[TestDiscrimination]:
    per_test: List[TestDiscrimination] = []
    for case in sorted(suite.cases, key=lambda c: c.id):
        tid = case.id
        kills = sorted(
            m.id for m in mut_results if not m.per_test_pass.get(tid, True)
        )
        ref_failed = sorted(
            r.id for r in ref_results if not r.per_test_pass.get(tid, True)
        )
        discriminating = len(kills) > 0 and len(ref_failed) == 0
        per_test.append(
            TestDiscrimination(
                test_id=tid,
                kills_mutants=kills,
                references_failed=ref_failed,
                discriminating=discriminating,
            )
        )
    return per_test
