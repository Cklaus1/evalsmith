import pytest

from evalsmith import config, gate
from evalsmith.errors import ConfigError
from evalsmith.model import DiscriminationReport, SubjectResult


def _report(kill_rate, false_fail_rate, mutants_total=20, references_total=2):
    return DiscriminationReport(
        references=[],
        mutants=[],
        per_test=[],
        references_total=references_total,
        references_failfree=int(references_total * (1 - false_fail_rate)),
        mutants_total=mutants_total,
        mutants_killed=int(round(mutants_total * kill_rate)),
        kill_rate=kill_rate,
        false_fail_rate=false_fail_rate,
        surviving_mutants=[],
        killed_mutants=[],
    )


def _cfg(example_root):
    return config.load(example_root)


def test_release_thresholds(example_root):
    cfg = _cfg(example_root)
    # >= 0.95 with 0 false-fail -> RELEASED
    assert gate.decide(_report(0.95, 0.0), cfg).decision == "RELEASED"
    assert gate.decide(_report(1.0, 0.0), cfg).decision == "RELEASED"
    # 0.949 -> BLOCKED
    assert gate.decide(_report(0.949, 0.0), cfg).decision == "BLOCKED"
    # any false fail -> BLOCKED even at 100% kill
    assert gate.decide(_report(1.0, 0.5), cfg).decision == "BLOCKED"


def test_empty_blocks(example_root):
    cfg = _cfg(example_root)
    assert gate.decide(_report(0.0, 0.0, mutants_total=0), cfg).decision == "BLOCKED"
    assert (
        gate.decide(_report(1.0, 0.0, references_total=0), cfg).decision == "BLOCKED"
    )


def test_cannot_lower_threshold(tmp_path, example_root):
    import shutil

    dst = tmp_path / "ex"
    shutil.copytree(example_root, dst)
    toml = dst / "evalsmith.toml"
    toml.write_text(
        toml.read_text(encoding="utf-8").replace(
            "kill_rate_min   = 0.95", "kill_rate_min   = 0.50"
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError):
        config.load(str(dst))


def test_block_reasons_list_surviving(example_root):
    cfg = _cfg(example_root)
    rep = _report(0.5, 0.0)
    rep.surviving_mutants = ["m099_x"]
    decision = gate.decide(rep, cfg)
    assert decision.decision == "BLOCKED"
    assert any("m099_x" in r for r in decision.reasons)
