import os

import pytest

from evalsmith import config
from evalsmith.errors import ConfigError


def _write(tmp_path, text):
    p = tmp_path / "evalsmith.toml"
    p.write_text(text, encoding="utf-8")
    return str(tmp_path)


VALID = """
[suite]
capability = "capability.json"
cases = "suite/cases.jsonl"
[subjects]
references_dir = "references"
mutants_dir = "mutants"
[run]
timeout_s = 10
[gate]
kill_rate_min = 0.95
false_fail_max = 0.0
"""


def test_loads_example_config(example_root):
    cfg = config.load(example_root)
    assert cfg.capability_file == "capability.json"
    assert cfg.references_dir == "references"
    assert cfg.mutants_dir == "mutants"
    assert cfg.timeout_s == 10
    assert cfg.kill_rate_min == 0.95
    assert cfg.false_fail_max == 0.0
    assert os.path.isabs(cfg.root)


def test_valid_config(tmp_path):
    cfg = config.load(_write(tmp_path, VALID))
    assert cfg.kill_rate_min == 0.95


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError):
        config.load(str(tmp_path))


def test_missing_required_key(tmp_path):
    bad = VALID.replace('timeout_s = 10', "")
    with pytest.raises(ConfigError):
        config.load(_write(tmp_path, bad))


def test_wrong_type(tmp_path):
    bad = VALID.replace("timeout_s = 10", 'timeout_s = "ten"')
    with pytest.raises(ConfigError):
        config.load(_write(tmp_path, bad))


def test_cannot_lower_kill_rate(tmp_path):
    bad = VALID.replace("kill_rate_min = 0.95", "kill_rate_min = 0.5")
    with pytest.raises(ConfigError):
        config.load(_write(tmp_path, bad))


def test_can_raise_kill_rate(tmp_path):
    ok = VALID.replace("kill_rate_min = 0.95", "kill_rate_min = 0.99")
    cfg = config.load(_write(tmp_path, ok))
    assert cfg.kill_rate_min == 0.99


def test_cannot_raise_false_fail(tmp_path):
    bad = VALID.replace("false_fail_max = 0.0", "false_fail_max = 0.1")
    with pytest.raises(ConfigError):
        config.load(_write(tmp_path, bad))


def test_config_hash_excludes_root(tmp_path):
    cfg = config.load(_write(tmp_path, VALID))
    d = cfg.to_dict()
    assert "root" not in d
    assert d["kill_rate_min"] == 0.95
