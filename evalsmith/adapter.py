"""Uniform adapter interface for model backends (M5 — model-agnostic runner).

A third party implements ``Adapter`` to connect evalsmith's ``run`` command to
their model endpoint. The ``mock`` reference adapter ships here as a concrete
example for use in tests and CI (no network calls, fully deterministic).

Third-party adapter implementation guide
----------------------------------------
1. Satisfy the ``Adapter`` Protocol (duck-typing) — or subclass if preferred.
2. Implement ``invoke(prompt, seed) -> str``: send the prompt, return raw output.
3. Register the class in a fork's ``ADAPTERS`` dict or pass ``--adapter`` with a
   dotted import path (a future extension; today only registry names are accepted).

Determinism contract
--------------------
For a reproducible scorecard (TECH_SPEC §5.3 / A4): given the same prompt and
seed, ``invoke`` MUST return the same string on every call and across processes.
Adapters backed by real models must pin the model version AND use the seed (e.g.
via the API's temperature=0 + seed parameter) so two parties re-running with
identical inputs get identical outputs.
"""

from __future__ import annotations

import hashlib
import json
from typing import Dict, Protocol, runtime_checkable

from .errors import AdapterError


@runtime_checkable
class Adapter(Protocol):
    """Uniform interface every model adapter must satisfy.

    The runner formats each test case as a prompt, calls ``invoke``, and then
    evaluates the raw output string against the suite's assertions.  The adapter
    has no knowledge of assertions — it only translates prompt → model output.

    Attributes:
        adapter_name: Short unique identifier (e.g. ``"mock"``, ``"openai"``).
    """

    adapter_name: str

    def invoke(self, prompt: str, seed: int) -> str:
        """Send *prompt* to the model with *seed* and return raw text output.

        Args:
            prompt: Fully-formatted prompt string produced by the runner's
                prompt template (test case input already substituted).
            seed: Integer seed for determinism.  Real adapters should honour
                this via the API's seed/temperature parameters.  The mock uses
                it as part of the replay key.

        Returns:
            Raw model output string (may be JSON or free text).
        """
        ...


class MockAdapter:
    """Reference mock adapter — deterministic, hermetic, no network calls.

    Returns a stable JSON string derived from ``sha256(seed:prompt)`` so that
    two identically-parameterised runs produce byte-identical output, satisfying
    the reproducibility requirement (TECH_SPEC §5.3 / A4).
    """

    adapter_name: str = "mock"

    def invoke(self, prompt: str, seed: int) -> str:
        key = hashlib.sha256(f"{seed}:{prompt}".encode("utf-8")).hexdigest()[:16]
        return json.dumps({"mock": True, "key": key}, sort_keys=True, separators=(",", ":"))


def get_adapter(name: str) -> Adapter:
    """Resolve an adapter by registry name.

    Raises ``AdapterError`` (a usage error, exit code 2 — TECH_SPEC §6.3) for an
    unknown name, so a typo in ``--adapter`` fails closed as a usage error rather
    than surfacing as an opaque internal error (exit 3).
    """
    if name not in ADAPTERS:
        raise AdapterError(
            f"unknown adapter: {name!r}. Known adapters: {sorted(ADAPTERS)}"
        )
    return ADAPTERS[name]()


#: Registry mapping adapter names to their classes.
#: Third parties can extend this in a fork or plugin.
ADAPTERS: Dict[str, type] = {
    "mock": MockAdapter,
}
