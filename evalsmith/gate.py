"""Release gate: apply thresholds -> ReleaseDecision (INV-12)."""

from __future__ import annotations

from typing import List

from .config import Config
from .model import DiscriminationReport, ReleaseDecision

KILL_RATE_MIN = 0.95
FALSE_FAIL_MAX = 0.0


def decide(report: DiscriminationReport, config: Config) -> ReleaseDecision:
    """RELEASED iff kill_rate>=min AND false_fail==max AND refs>0 AND mutants>0.

    Effective thresholds are the stricter of the floor and config (config is
    validated to never loosen below the floor in config.load, INV-4).
    """
    kill_min = max(KILL_RATE_MIN, config.kill_rate_min)
    ff_max = min(FALSE_FAIL_MAX, config.false_fail_max)

    reasons: List[str] = []

    if report.mutants_total <= 0:
        reasons.append("zero mutants: cannot prove discrimination (INV-5)")
    if report.references_total <= 0:
        reasons.append("zero references: cannot prove no-false-fail (INV-5)")

    if report.mutants_total > 0 and report.kill_rate < kill_min:
        reasons.append(
            f"kill_rate {report.kill_rate:.6f} < required {kill_min:.6f} "
            f"(surviving mutants: {', '.join(report.surviving_mutants) or 'none'})"
        )

    if report.references_total > 0 and report.false_fail_rate > ff_max:
        failed_refs = [
            r.id for r in report.references if r.observed != "pass_all"
        ]
        reasons.append(
            f"false_fail_rate {report.false_fail_rate:.6f} > allowed {ff_max:.6f} "
            f"(references failed: {', '.join(sorted(failed_refs)) or 'none'})"
        )

    decision = "RELEASED" if not reasons else "BLOCKED"
    if decision == "RELEASED":
        reasons = [
            f"kill_rate {report.kill_rate:.6f} >= {kill_min:.6f}",
            f"false_fail_rate {report.false_fail_rate:.6f} <= {ff_max:.6f}",
            f"{report.references_total} references, {report.mutants_total} mutants",
        ]
    return ReleaseDecision(decision=decision, reasons=reasons)
