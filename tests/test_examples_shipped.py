import os

from evalsmith.cli import main


def test_artifacts_present(example_root):
    assert os.path.isfile(os.path.join(example_root, "evalsmith.toml"))
    assert os.path.isfile(os.path.join(example_root, "capability.json"))
    assert os.path.isfile(os.path.join(example_root, "suite", "cases.jsonl"))
    refs = [
        f
        for f in os.listdir(os.path.join(example_root, "references"))
        if f.endswith(".py")
    ]
    muts = [
        f
        for f in os.listdir(os.path.join(example_root, "mutants"))
        if f.endswith(".py")
    ]
    assert len(refs) >= 2
    assert len(muts) >= 20
    assert os.path.isfile(os.path.join(example_root, "subject_protocol.md"))


def test_cases_count(example_root):
    cases_file = os.path.join(example_root, "suite", "cases.jsonl")
    lines = [
        l for l in open(cases_file, encoding="utf-8").read().splitlines() if l.strip()
    ]
    assert len(lines) >= 25


def test_example_is_releasable(tmp_path, example_root):
    out = str(tmp_path / "sc.json")
    code = main(["score", "--root", example_root, "--out", out])
    assert code == 0  # RELEASED
    import json

    card = json.loads(open(out).read())
    assert card["decision"] == "RELEASED"
    assert card["totals"]["kill_rate"] >= 0.95
    assert card["totals"]["false_fail_rate"] == 0.0
    assert card["totals"]["mutants_total"] >= 20
    assert card["totals"]["references_total"] >= 2


def test_every_shipped_suite_is_releasable(tmp_path, any_example_root):
    """Milestone 1 is a per-suite guarantee: 'for each shipped eval suite'.
    A single hardcoded example is not sufficient evidence — every suite under
    examples/ must independently clear the kill-rate/false-fail bar."""
    out = str(tmp_path / "sc.json")
    code = main(["score", "--root", any_example_root, "--out", out])
    assert code == 0  # RELEASED
    import json

    card = json.loads(open(out).read())
    assert card["decision"] == "RELEASED"
    assert card["totals"]["kill_rate"] >= 0.95
    assert card["totals"]["false_fail_rate"] == 0.0
    assert card["totals"]["mutants_total"] >= 20
    assert card["totals"]["references_total"] >= 2
