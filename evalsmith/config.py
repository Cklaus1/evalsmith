"""Load + validate evalsmith.toml into a Config (fail-closed).

Prefers stdlib ``tomllib`` (Python 3.11+); falls back to ``tomli``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict

from .errors import ConfigError

try:  # pragma: no cover - import shim
    import tomllib as _toml  # type: ignore
except ModuleNotFoundError:  # pragma: no cover - 3.10 fallback
    import tomli as _toml  # type: ignore

KILL_RATE_FLOOR = 0.95
FALSE_FAIL_CEILING = 0.0


@dataclass(frozen=True)
class Config:
    root: str
    capability_file: str
    cases_file: str
    references_dir: str
    mutants_dir: str
    timeout_s: int
    kill_rate_min: float
    false_fail_max: float

    def to_dict(self) -> Dict[str, Any]:
        """Canonical, path-independent view used for config_hash.

        Only relative settings + thresholds are hashed; the absolute ``root``
        is excluded so the hash is reproducible across machines.
        """
        return {
            "capability": self.capability_file,
            "cases": self.cases_file,
            "references_dir": self.references_dir,
            "mutants_dir": self.mutants_dir,
            "timeout_s": self.timeout_s,
            "kill_rate_min": self.kill_rate_min,
            "false_fail_max": self.false_fail_max,
        }


def _require(d: Dict[str, Any], section: str, key: str, typ: type) -> Any:
    if section not in d or not isinstance(d[section], dict):
        raise ConfigError(f"config: missing required [{section}] section")
    if key not in d[section]:
        raise ConfigError(f"config: missing required key [{section}].{key}")
    val = d[section][key]
    if typ is float and isinstance(val, int) and not isinstance(val, bool):
        val = float(val)
    if not isinstance(val, typ) or isinstance(val, bool) and typ is not bool:
        raise ConfigError(
            f"config: key [{section}].{key} must be {typ.__name__}, got {type(val).__name__}"
        )
    return val


def load(root: str) -> Config:
    """Load and validate ``<root>/evalsmith.toml``. Raises ConfigError."""
    toml_path = os.path.join(root, "evalsmith.toml")
    if not os.path.isfile(toml_path):
        raise ConfigError(f"config: evalsmith.toml not found at {toml_path}")
    try:
        with open(toml_path, "rb") as fh:
            data = _toml.load(fh)
    except Exception as exc:  # malformed TOML
        raise ConfigError(f"config: cannot parse evalsmith.toml: {exc}") from exc

    capability = _require(data, "suite", "capability", str)
    cases = _require(data, "suite", "cases", str)
    references_dir = _require(data, "subjects", "references_dir", str)
    mutants_dir = _require(data, "subjects", "mutants_dir", str)
    timeout_s = _require(data, "run", "timeout_s", int)
    kill_rate_min = _require(data, "gate", "kill_rate_min", float)
    false_fail_max = _require(data, "gate", "false_fail_max", float)

    if timeout_s <= 0:
        raise ConfigError("config: [run].timeout_s must be > 0")

    # INV-4: thresholds may only be made stricter, never loosened.
    if kill_rate_min < KILL_RATE_FLOOR:
        raise ConfigError(
            f"config: [gate].kill_rate_min={kill_rate_min} below floor {KILL_RATE_FLOOR} "
            "(no silent loosening, INV-4)"
        )
    if false_fail_max > FALSE_FAIL_CEILING:
        raise ConfigError(
            f"config: [gate].false_fail_max={false_fail_max} above ceiling {FALSE_FAIL_CEILING} "
            "(no silent loosening, INV-4)"
        )

    return Config(
        root=os.path.abspath(root),
        capability_file=capability,
        cases_file=cases,
        references_dir=references_dir,
        mutants_dir=mutants_dir,
        timeout_s=timeout_s,
        kill_rate_min=float(kill_rate_min),
        false_fail_max=float(false_fail_max),
    )
