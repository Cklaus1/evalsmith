"""A3: README quickstart blocks are extracted and executed in a clean tmpdir."""

import os
import re
import subprocess
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
README = os.path.join(REPO_ROOT, "README.md")

# Match fenced blocks tagged ```bash quickstart
_BLOCK_RE = re.compile(r"```bash quickstart\n(.*?)```", re.DOTALL)


def extract_quickstart_blocks(text):
    return [m.group(1) for m in _BLOCK_RE.finditer(text)]


def test_quickstart_blocks_exist():
    blocks = extract_quickstart_blocks(open(README, encoding="utf-8").read())
    assert blocks, "README must contain a ```bash quickstart block"


@pytest.mark.skipif(
    os.environ.get("EVALSMITH_SKIP_PIP") == "1",
    reason="pip-based quickstart skipped by env",
)
def test_readme_quickstart(tmp_path):
    blocks = extract_quickstart_blocks(open(README, encoding="utf-8").read())
    assert blocks

    # Build an isolated venv so the editable install is hermetic.
    venv = tmp_path / "venv"
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    bindir = venv / ("Scripts" if os.name == "nt" else "bin")
    py = str(bindir / "python")

    env = dict(os.environ)
    env["PYTHONHASHSEED"] = "0"
    env["EVALSMITH_REPO"] = REPO_ROOT
    # Quickstart calls `python`/`pip`/`evalsmith`; point them at the venv.
    env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
    env["VIRTUAL_ENV"] = str(venv)

    workdir = tmp_path / "work"
    workdir.mkdir()

    for block in blocks:
        proc = subprocess.run(
            ["bash", "-c", block],
            cwd=str(workdir),
            env=env,
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, (
            f"quickstart block failed (exit {proc.returncode})\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    # The final block should have printed OK from `verify ... && echo OK`.
    assert os.path.isfile(workdir / "scorecard.json")
