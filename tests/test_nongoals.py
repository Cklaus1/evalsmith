import os
import re

import evalsmith

FORBIDDEN = [
    r"\bimport\s+socket\b",
    r"\bimport\s+requests\b",
    r"\bfrom\s+urllib\s+import\s+request\b",
    r"\bimport\s+urllib\.request\b",
    r"\bimport\s+http\b",
    r"\bimport\s+openai\b",
    r"\bimport\s+anthropic\b",
    r"\beval\s*\(",
    r"\bexec\s*\(",
]


def _runtime_modules():
    pkg_dir = os.path.dirname(evalsmith.__file__)
    return [
        os.path.join(pkg_dir, f)
        for f in os.listdir(pkg_dir)
        if f.endswith(".py")
    ]


def test_no_network_no_model_imports():
    for path in _runtime_modules():
        src = open(path, encoding="utf-8").read()
        for pat in FORBIDDEN:
            assert re.search(pat, src) is None, f"{pat} found in {path}"


def test_no_pytest_import_in_runtime():
    for path in _runtime_modules():
        src = open(path, encoding="utf-8").read()
        assert "import pytest" not in src, f"pytest imported in {path}"


def test_score_runs_with_sockets_blocked(tmp_path, example_root, monkeypatch):
    """Runtime non-goal: score succeeds even if the network is unavailable."""
    import socket

    def _blocked(*a, **k):
        raise OSError("network disabled for test")

    monkeypatch.setattr(socket.socket, "connect", _blocked)
    from evalsmith.cli import main

    out = str(tmp_path / "sc.json")
    assert main(["score", "--root", example_root, "--out", out]) == 0
