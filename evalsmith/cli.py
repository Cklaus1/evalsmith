"""CLI: arg parsing, command dispatch, exit codes (no business logic).

Exit codes (TECH_SPEC §6.3):
  0 success / RELEASED / verified
  1 BLOCKED / integrity MISMATCH
  2 validation / usage error (no scorecard written)
  3 internal error
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import List, Optional

from . import __version__, author as _author_mod, config, gate, intake, loader, metaeval, scorecard
from .adapter import get_adapter
from .errors import EvalsmithError
from .runner_model import DEFAULT_PROMPT_TEMPLATE, run_suite_against_adapter


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evalsmith",
        description="Behavioral eval suites with planted-mutant kill-rate discrimination.",
    )
    parser.add_argument("--version", action="version", version=f"evalsmith {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="author/assemble + validate the suite (no scoring)")
    p_build.add_argument("--root", required=True)
    p_build.add_argument("--out", default="scorecard.json")
    p_build.add_argument("--json", action="store_true", dest="as_json")

    p_score = sub.add_parser("score", help="build + meta-eval + gate + write scorecard")
    p_score.add_argument("--root", required=True)
    p_score.add_argument("--out", default="scorecard.json")
    p_score.add_argument("--json", action="store_true", dest="as_json")

    p_verify = sub.add_parser("verify", help="recompute & verify integrity (reads only scorecard)")
    p_verify.add_argument("--scorecard", required=True)
    p_verify.add_argument("--json", action="store_true", dest="as_json")

    p_report = sub.add_parser("report", help="pretty-print kill-rate + discrimination table")
    p_report.add_argument("--scorecard", required=True)
    p_report.add_argument("--json", action="store_true", dest="as_json")

    p_intake = sub.add_parser(
        "intake",
        help="convert an escaped-bug incident report into a new planted-mutant control",
    )
    p_intake.add_argument("--incident", required=True, help="path to incident JSON file")
    p_intake.add_argument("--root", required=True, help="example root dir (contains mutants/)")
    p_intake.add_argument("--json", action="store_true", dest="as_json")

    p_author = sub.add_parser(
        "author",
        help="auto-author a runnable suite directory from a capability spec",
    )
    p_author.add_argument("--capability", required=True, help="path to capability spec JSON")
    p_author.add_argument("--out", required=True, help="output suite directory to create")
    p_author.add_argument("--json", action="store_true", dest="as_json")

    p_run = sub.add_parser(
        "run",
        help="run a suite against a model endpoint via a uniform adapter (M5)",
    )
    p_run.add_argument("--suite", required=True, help="example root dir (contains evalsmith.toml)")
    p_run.add_argument("--adapter", required=True, help="adapter name (e.g. 'mock')")
    p_run.add_argument(
        "--model-version",
        default="unknown@0.0.0",
        help="opaque model version string pinned into the scorecard",
    )
    p_run.add_argument("--seed", type=int, default=0, help="determinism seed")
    p_run.add_argument(
        "--prompt-template",
        default=DEFAULT_PROMPT_TEMPLATE,
        help="prompt template with {input} placeholder",
    )
    p_run.add_argument("--out", default="run_scorecard.json")
    p_run.add_argument("--json", action="store_true", dest="as_json")

    return parser


def _cmd_build(args) -> int:
    cfg = config.load(args.root)
    suite, references, mutants = loader.load_all(cfg)
    if args.as_json:
        print(
            json.dumps(
                {
                    "status": "ok",
                    "capability_id": suite.capability.id,
                    "cases": len(suite.cases),
                    "references": len(references),
                    "mutants": len(mutants),
                },
                sort_keys=True,
                separators=(",", ":"),
            )
        )
    else:
        print(f"capability: {suite.capability.id} ({suite.capability.title})")
        print(
            f"suite: {len(suite.cases)} cases | "
            f"{len(references)} references | {len(mutants)} mutants"
        )
        print("build OK (validated; not scored)")
    return 0


def _cmd_score(args) -> int:
    cfg = config.load(args.root)
    suite, references, mutants = loader.load_all(cfg)

    started = time.monotonic()
    report = metaeval.run(suite, references, mutants, timeout_s=cfg.timeout_s)
    decision = gate.decide(report, cfg)
    wall_time_ms = int((time.monotonic() - started) * 1000)

    card = scorecard.build(suite, cfg, report, decision, wall_time_ms)
    scorecard.write(card, args.out)

    if args.as_json:
        print(
            json.dumps(
                {
                    "decision": decision.decision,
                    "kill_rate": report.kill_rate,
                    "false_fail_rate": report.false_fail_rate,
                    "mutants_killed": report.mutants_killed,
                    "mutants_total": report.mutants_total,
                    "references_failfree": report.references_failfree,
                    "references_total": report.references_total,
                    "out": args.out,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
        )
    else:
        _print_killrate(report)
        print(f"decision: {decision.decision}")
        for reason in decision.reasons:
            print(f"  - {reason}")
        print(f"scorecard written: {args.out}")

    return 0 if decision.decision == "RELEASED" else 1


def _print_killrate(report) -> None:
    print("=== kill-rate report ===")
    print(
        f"kill_rate: {report.kill_rate:.6f} "
        f"({report.mutants_killed}/{report.mutants_total} mutants killed)"
    )
    print(
        f"false_fail_rate: {report.false_fail_rate:.6f} "
        f"({report.references_failfree}/{report.references_total} references fail-free)"
    )
    if report.surviving_mutants:
        print(f"surviving mutants: {', '.join(report.surviving_mutants)}")
    else:
        print("surviving mutants: none")


def _cmd_verify(args) -> int:
    ok = scorecard.verify(args.scorecard)
    if args.as_json:
        print(json.dumps({"verified": ok}, sort_keys=True, separators=(",", ":")))
    else:
        print("VERIFIED: integrity OK" if ok else "MISMATCH: integrity verification FAILED")
    return 0 if ok else 1


def _cmd_report(args) -> int:
    card = scorecard.load(args.scorecard)
    totals = card.get("totals", {})
    if args.as_json:
        print(
            json.dumps(
                {
                    "decision": card.get("decision"),
                    "totals": totals,
                    "per_test": card.get("per_test", []),
                },
                sort_keys=True,
                separators=(",", ":"),
            )
        )
        return 0
    print(f"capability: {card.get('capability_id')}")
    print(f"decision: {card.get('decision')}")
    print(
        f"kill_rate: {totals.get('kill_rate')} "
        f"({totals.get('mutants_killed')}/{totals.get('mutants_total')} mutants killed)"
    )
    print(
        f"false_fail_rate: {totals.get('false_fail_rate')} "
        f"({totals.get('references_failfree')}/{totals.get('references_total')} refs fail-free)"
    )
    print("--- per-test discrimination ---")
    for td in sorted(card.get("per_test", []), key=lambda t: t["test_id"]):
        mark = "DISC" if td.get("discriminating") else "----"
        print(
            f"  [{mark}] {td['test_id']}: "
            f"kills={len(td.get('kills_mutants', []))} "
            f"ref_fail={len(td.get('references_failed', []))}"
        )
    return 0


def _cmd_intake(args) -> int:
    """Convert a reported escaped-bug incident into a new planted-mutant control
    plus a regression test (escaped-bug flywheel, milestone 3). Business logic
    lives in ``intake.py``; this only formats output and maps errors to codes."""
    result = intake.run(args.incident, args.root)
    if args.as_json:
        print(
            json.dumps(
                {
                    "incident_id": result.incident_id,
                    "mutant_file": result.mutant_file,
                    "mutant_id": result.mutant_id,
                    "regression_test_id": result.regression_test_id,
                    "bank_size_before": result.bank_size_before,
                    "bank_size_after": result.bank_size_after,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
        )
    else:
        print(
            f"intake: wrote {result.mutant_file} + regression test "
            f"{result.regression_test_id} (credited to incident {result.incident_id!r})"
        )
        print(f"  mutant bank grew {result.bank_size_before} -> {result.bank_size_after}")
    return 0


def _cmd_author(args) -> int:
    _author_mod.author_suite(args.capability, args.out)
    if args.as_json:
        print(
            json.dumps(
                {"status": "ok", "out": args.out},
                sort_keys=True,
                separators=(",", ":"),
            )
        )
    else:
        print(f"author: suite written to {args.out}")
    return 0


def _cmd_run(args) -> int:
    """Run a suite against a model adapter, emitting a reproducible run scorecard."""
    adapter = get_adapter(args.adapter)
    cfg = config.load(args.suite)
    suite, _refs, _mutants = loader.load_all(cfg)

    card = run_suite_against_adapter(
        suite,
        adapter,
        model_version=args.model_version,
        seed=args.seed,
        prompt_template=args.prompt_template,
    )
    scorecard.write(card, args.out)

    if args.as_json:
        print(
            json.dumps(
                {
                    "decision": card["decision"],
                    "totals": card["totals"],
                    "adapter": card["adapter"],
                    "model_version": card["model_version"],
                    "out": args.out,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
        )
    else:
        t = card["totals"]
        print(
            f"run: {t['passed']}/{t['total']} tests passed "
            f"(pass_rate={t['pass_rate']:.6f}) | decision: {card['decision']}"
        )
        print(f"adapter: {card['adapter']}  model: {card['model_version']}  seed: {card['seed']}")
        print(f"run scorecard written: {args.out}")
    return 0


_DISPATCH = {
    "author": _cmd_author,
    "build": _cmd_build,
    "run": _cmd_run,
    "score": _cmd_score,
    "verify": _cmd_verify,
    "report": _cmd_report,
    "intake": _cmd_intake,
}


def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return _DISPATCH[args.command](args)
    except EvalsmithError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.exit_code
    except Exception as exc:  # internal error, fail-closed
        print(f"internal error: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
