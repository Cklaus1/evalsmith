import json
import os

import pytest

from evalsmith import config, loader
from evalsmith.errors import LoaderError, SuiteError


def test_loads_example(example_root):
    cfg = config.load(example_root)
    suite, references, mutants = loader.load_all(cfg)
    assert suite.capability.id == "json_extractor"
    assert len(suite.cases) >= 25
    assert len(references) >= 2
    assert len(mutants) >= 20


def test_subjects_id_sorted(example_root):
    cfg = config.load(example_root)
    _, references, mutants = loader.load_all(cfg)
    assert [m.id for m in mutants] == sorted(m.id for m in mutants)
    assert [r.id for r in references] == sorted(r.id for r in references)


def test_mutants_have_notes(example_root):
    cfg = config.load(example_root)
    _, _, mutants = loader.load_all(cfg)
    for m in mutants:
        assert m.mutation_note
        assert m.expected == "fail_some"


def test_references_expected_pass_all(example_root):
    cfg = config.load(example_root)
    _, references, _ = loader.load_all(cfg)
    for r in references:
        assert r.expected == "pass_all"


def _example_config(tmp_path, example_root):
    # Build a config rooted at a copy so we can corrupt the suite.
    import shutil

    dst = tmp_path / "ex"
    shutil.copytree(example_root, dst)
    return config.load(str(dst)), dst


def test_unknown_assertion_kind(tmp_path, example_root):
    cfg, dst = _example_config(tmp_path, example_root)
    cases = dst / "suite" / "cases.jsonl"
    cases.write_text(
        json.dumps(
            {"id": "x", "input": {}, "assertion": {"kind": "nope", "target": 1}}
        )
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(SuiteError):
        loader.load_cases(cfg)


def test_duplicate_test_id(tmp_path, example_root):
    cfg, dst = _example_config(tmp_path, example_root)
    cases = dst / "suite" / "cases.jsonl"
    line = json.dumps(
        {"id": "dup", "input": {}, "assertion": {"kind": "exit_zero", "target": None}}
    )
    cases.write_text(line + "\n" + line + "\n", encoding="utf-8")
    with pytest.raises(SuiteError):
        loader.load_cases(cfg)


def test_malformed_jsonl_line(tmp_path, example_root):
    cfg, dst = _example_config(tmp_path, example_root)
    cases = dst / "suite" / "cases.jsonl"
    cases.write_text("{not json}\n", encoding="utf-8")
    with pytest.raises(SuiteError):
        loader.load_cases(cfg)


def test_path_traversal_rejected(tmp_path, example_root):
    cfg, dst = _example_config(tmp_path, example_root)
    # Corrupt config to point references_dir outside root.
    toml = dst / "evalsmith.toml"
    text = toml.read_text(encoding="utf-8").replace(
        'references_dir = "references"', 'references_dir = "../../etc"'
    )
    toml.write_text(text, encoding="utf-8")
    cfg2 = config.load(str(dst))
    with pytest.raises(LoaderError):
        loader.load_references(cfg2)


def test_missing_capability_file(tmp_path, example_root):
    cfg, dst = _example_config(tmp_path, example_root)
    os.remove(dst / "capability.json")
    with pytest.raises(LoaderError):
        loader.load_capability(cfg)
