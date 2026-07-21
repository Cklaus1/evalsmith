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
import threading
import time
from typing import Any, Dict, List, Optional

from .adapter import Adapter
from .hashing import canonical_json, content_hash, leaf_hash, merkle_root
from .model import Suite
from .runner import evaluate_assertion  # reuse closed-enum engine (no exec/eval)


#: Schema version for run scorecards (distinct from meta-eval scorecards).
RUN_SCHEMA_VERSION = "evalsmith/run/1"

#: Default prompt template — third parties may supply their own via --prompt-template.
DEFAULT_PROMPT_TEMPLATE = "Input: {input}"

#: Wall-clock budget (seconds) for a single adapter invocation. A real model
#: endpoint can HANG (dropped connection, wedged server) without ever raising —
#: an in-process ``adapter.invoke`` that never returns would otherwise wedge the
#: whole run forever, defeating the reproducible-scorecard promise. Bounding each
#: call means a hung adapter fails closed as a broken model (INV-3: a model that
#: cannot answer is a test failure, never an abort). This bound is a wall-clock
#: LIVENESS safeguard and is deliberately NOT part of the hashed body: for a
#: well-behaved adapter that returns within budget it never fires, so the verdict
#: stays byte-identical across parties regardless of its value; an adapter that
#: trips it is non-deterministic (hangs) and thus outside the reproducibility
#: guarantee by definition.
DEFAULT_INVOKE_TIMEOUT_S = 60.0


def _format_prompt(template: str, test_input: Any) -> str:
    """Substitute ``{input}`` in *template* with the canonical JSON of *test_input*."""
    return template.replace("{input}", canonical_json(test_input))


def _invoke(
    adapter: Adapter, prompt: str, seed: int, timeout_s: Optional[float] = None
) -> Any:
    """Call the adapter; return the raw string output, or ``None`` if broken.

    Mirrors the local-subject runner's INV-3 contract (TECH_SPEC §4.1/§10): a
    broken model — one whose adapter raises (endpoint down, timeout, quota),
    returns a non-string, or HANGS past ``timeout_s`` — yields ``None`` so the
    case fails, never aborts. A model that cannot answer is exactly the red
    signal an eval exists to surface.

    When ``timeout_s`` is ``None`` the call runs inline (unbounded). When set, it
    runs in a daemon watchdog thread; if the adapter does not return within the
    budget the abandoned thread is left to die and the invocation fails closed.
    Python cannot interrupt a wedged call, so the watchdog only stops *us* from
    blocking on it — the same fail-closed pattern the regex guard uses.
    """
    if timeout_s is None:
        try:
            raw = adapter.invoke(prompt, seed)
        except Exception:
            return None
    else:
        box: Dict[str, Any] = {}

        def _work() -> None:
            try:
                box["raw"] = adapter.invoke(prompt, seed)
            except Exception:
                box["raw"] = None

        t = threading.Thread(target=_work, daemon=True)
        t.start()
        t.join(timeout_s)
        if t.is_alive():  # hung past budget -> fail closed (daemon abandoned)
            return None
        raw = box.get("raw")
    if not isinstance(raw, str):
        # The Adapter contract is invoke(...) -> str; anything else (including a
        # broken/timed-out call recorded as None) fails closed rather than
        # crashing assertion eval.
        return None
    return raw


def _grade(assertion: Any, raw: Any) -> bool:
    """Evaluate *assertion* against raw adapter output (``None`` => fail)."""
    if raw is None:
        return False
    # Parse JSON output if possible; fall back to treating it as a bare string.
    try:
        parsed = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        parsed = raw
    # Reuse the existing closed-enum assertion engine (no exec/eval, INV-2).
    return evaluate_assertion(assertion, parsed, exit_code=0)


def _run_test(
    adapter: Adapter,
    prompt: str,
    seed: int,
    assertion: Any,
    timeout_s: Optional[float] = None,
) -> bool:
    """Call the adapter, parse output, evaluate assertion. Returns True on pass."""
    return _grade(assertion, _invoke(adapter, prompt, seed, timeout_s))


def run_suite_against_adapter(
    suite: Suite,
    adapter: Adapter,
    model_version: str,
    seed: int,
    prompt_template: str = DEFAULT_PROMPT_TEMPLATE,
    invoke_timeout_s: Optional[float] = DEFAULT_INVOKE_TIMEOUT_S,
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
        raw = _invoke(adapter, prompt, seed, invoke_timeout_s)
        passed = _grade(tc.assertion, raw)
        entry: Dict[str, Any] = {
            "test_id": tc.id,
            "passed": passed,
            "prompt": prompt,
            # Bind the ACTUAL model response into the hashed verdict. Without this
            # the scorecard records only pass/fail, so a model whose output drifts
            # without flipping pass/fail would still hash identically — making the
            # "reproducible record of a model run" claim hollow. ``content_hash``
            # of the raw string (or of ``None`` when the model gave no usable
            # output) makes two parties' agreement bind what the model said, not
            # merely the derived verdict.
            "output_hash": content_hash(raw),
        }
        entry["leaf_hash"] = leaf_hash({k: v for k, v in entry.items() if k != "leaf_hash"})
        per_test.append(entry)

    total = len(per_test)
    passed_count = sum(1 for t in per_test if t["passed"])
    pass_rate = round(passed_count / total, 6) if total > 0 else 0.0
    # ``total > 0`` guard: an empty suite is a vacuous non-result, not a pass.
    # This MUST match ``scorecard._verify_run``'s re-derivation exactly — without
    # the guard, emission would stamp PASSED for total==0 while verify re-derives
    # FAILED, so a scorecard the runner just wrote would fail its own integrity
    # check (emit/verify divergence). Loader forbids empty suites, but the public
    # API accepts a hand-built Suite, so the two paths must agree.
    decision = "PASSED" if (total > 0 and passed_count == total) else "FAILED"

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
