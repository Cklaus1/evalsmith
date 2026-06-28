"""Generalization: the engine discriminates across MULTIPLE shipped capabilities.

A single shipped example proves the engine works for one demo; the discrimination
guarantee is a property of the *engine*, not of `json_extractor`. These tests
drive the real gate across every shipped example and assert each independently
reaches RELEASED — proving the engine generalizes across distinct I/O shapes
(`json_extractor` projects a JSON record; `kv_config` lexes a raw text blob).
"""

import json
import os

import pytest

from evalsmith.cli import main

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES_DIR = os.path.join(REPO_ROOT, "examples")

# Every capability shipped under examples/ must independently pass the gate.
SHIPPED_EXAMPLES = ["json_extractor", "kv_config"]


def _example_root(name):
    return os.path.join(EXAMPLES_DIR, name)


def test_at_least_two_distinct_capabilities():
    """The engine ships >=2 capabilities (generalization, not a single demo)."""
    on_disk = sorted(
        d
        for d in os.listdir(EXAMPLES_DIR)
        if os.path.isfile(os.path.join(EXAMPLES_DIR, d, "evalsmith.toml"))
    )
    for name in SHIPPED_EXAMPLES:
        assert name in on_disk
    assert len(SHIPPED_EXAMPLES) >= 2


@pytest.mark.parametrize("name", SHIPPED_EXAMPLES)
def test_shipped_example_artifacts(name):
    root = _example_root(name)
    assert os.path.isfile(os.path.join(root, "evalsmith.toml"))
    assert os.path.isfile(os.path.join(root, "capability.json"))
    assert os.path.isfile(os.path.join(root, "suite", "cases.jsonl"))
    assert os.path.isfile(os.path.join(root, "subject_protocol.md"))
    refs = [f for f in os.listdir(os.path.join(root, "references")) if f.endswith(".py")]
    muts = [f for f in os.listdir(os.path.join(root, "mutants")) if f.endswith(".py")]
    assert len(refs) >= 2
    assert len(muts) >= 15


@pytest.mark.parametrize("name", SHIPPED_EXAMPLES)
def test_shipped_example_passes_gate(tmp_path, name):
    """Each shipped capability independently reaches RELEASED via the real CLI."""
    root = _example_root(name)
    out = str(tmp_path / f"{name}.json")
    code = main(["score", "--root", root, "--out", out])
    assert code == 0  # RELEASED
    card = json.loads(open(out).read())
    assert card["capability_id"] == name
    assert card["decision"] == "RELEASED"
    assert card["totals"]["kill_rate"] >= 0.95
    assert card["totals"]["false_fail_rate"] == 0.0
    assert card["totals"]["mutants_total"] >= 15
    assert card["totals"]["references_total"] >= 2


def test_capabilities_are_distinct_shapes():
    """The shipped capabilities exercise genuinely different I/O shapes."""
    je = json.loads(open(os.path.join(_example_root("json_extractor"), "capability.json")).read())
    kv = json.loads(open(os.path.join(_example_root("kv_config"), "capability.json")).read())
    assert je["id"] != kv["id"]
    # json_extractor projects a structured {record, fields} object; kv_config
    # lexes a single raw {text} blob. A shared overfit harness could not pass both.
    je_case = open(os.path.join(_example_root("json_extractor"), "suite", "cases.jsonl")).readline()
    kv_case = open(os.path.join(_example_root("kv_config"), "suite", "cases.jsonl")).readline()
    assert '"record"' in je_case and '"fields"' in je_case
    assert '"text"' in kv_case
