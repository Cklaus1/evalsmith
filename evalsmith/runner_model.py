"""Model-agnostic runner: execute a suite against an adapter (M5).

Instead of invoking local subject scripts (§5.1), this runner formats each test
case as a prompt via a prompt template, calls the adapter, and evaluates the
suite's assertions against the response — using the same closed-enum assertion
engine as ``runner.py``.

The scorecard produced by ``run_suite_against_adapter`` pins:
  - adapter name
  - model version (opaque string, e.g. ``"gpt-4o@2024-11-20"``)
  - seed (integer)
  - prompt template (the exact template string used to format inputs)

These four fields live in the hashed body so reproducibility claims are bound
to the exact inputs (TECH_SPEC §5.3 / A4).
"""

from __future__ import annotations

import json
import time
from typing import Any, Dict, List

from .adapter import Adapter
from .hashing import canonical_json, content_hash, leaf_hash, merkle_root
from .model import Suite
from .runner import evaluate_assertion  # reuse closed-enum engine (no exec/eval)


#: Schema version for run scorecards (distinct from meta-eval scorecards).
RUN_SCHEMA_VERSION = "evalsmith/run/1"

#: Default prompt template — third parties may supply their own via --prompt-template.
DEFAULT_PROMPT_TEMPLATE = "Input: {input}"


def _format_prompt(template: str, test_input: Any) -> str:
    """Substitute ``{input}`` in *template* with the canonical JSON of *test_input*."""
    return template.replace("{input}", canonical_json(test_input))


def _run_test(
    adapter: Adapter,
    prompt: str,
    seed: int,
    assertion: Any,
) -> bool:
    """Call the adapter, parse output, evaluate assertion. Returns True on pass."""
    raw = adapter.invoke(prompt, seed)
    # Parse JSON output if possible; fall back to treating it as a bare string.
    try:
        parsed = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        parsed = raw
    # Reuse the existing closed-enum assertion engine (no exec/eval, INV-2).
    return evaluate_assertion(assertion, parsed, exit_code=0)


def run_suite_against_adapter(
    suite: Suite,
    adapter: Adapter,
    model_version: str,
    seed: int,
    prompt_template: str = DEFAULT_PROMPT_TEMPLATE,
) -> Dict[str, Any]:
    """Execute *suite* against *adapter* and return a run scorecard dict.

    The scorecard is ready to be written; its ``integrity`` block binds
    ``model_version``, ``seed``, and ``prompt_template`` so the claims are
    reproducible and tamper-evident.

    Args:
        suite: Loaded suite of test cases.
        adapter: Instantiated adapter (satisfies the Adapter Protocol).
        model_version: Opaque version string pinned into the scorecard body.
        seed: Determinism seed passed to every adapter invocation.
        prompt_template: Template with a ``{input}`` placeholder.

    Returns:
        Full run scorecard dict (body + integrity + meta).
    """
    started = time.monotonic()

    suite_hash = content_hash(suite.to_dict())

    per_test: List[Dict[str, Any]] = []
    for tc in sorted(suite.cases, key=lambda c: c.id):
        prompt = _format_prompt(prompt_template, tc.input)
        passed = _run_test(adapter, prompt, seed, tc.assertion)
        entry: Dict[str, Any] = {
            "test_id": tc.id,
            "passed": passed,
            "prompt": prompt,
        }
        entry["leaf_hash"] = leaf_hash({k: v for k, v in entry.items() if k != "leaf_hash"})
        per_test.append(entry)

    total = len(per_test)
    passed_count = sum(1 for t in per_test if t["passed"])
    pass_rate = round(passed_count / total, 6) if total > 0 else 0.0
    decision = "PASSED" if passed_count == total else "FAILED"

    body: Dict[str, Any] = {
        "schema_version": RUN_SCHEMA_VERSION,
        "capability_id": suite.capability.id,
        "suite_hash": suite_hash,
        "adapter": adapter.adapter_name,
        "model_version": model_version,
        "prompt_template": prompt_template,
        "seed": seed,
        "per_test": per_test,
        "totals": {
            "total": total,
            "passed": passed_count,
            "pass_rate": pass_rate,
        },
        "decision": decision,
    }

    payload = content_hash(body)
    leaves = [t["leaf_hash"] for t in sorted(per_test, key=lambda t: t["test_id"])]
    root = merkle_root(leaves)

    wall_time_ms = int((time.monotonic() - started) * 1000)

    scorecard: Dict[str, Any] = dict(body)
    scorecard["integrity"] = {
        "payload_hash": payload,
        "merkle_root": root,
        "algo": "sha256",
    }
    scorecard["meta"] = {
        "wall_time_ms": wall_time_ms,
    }
    return scorecard
