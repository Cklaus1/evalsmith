"""Shared pytest fixtures / helpers for evalsmith tests."""

import os
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES_DIR = os.path.join(REPO_ROOT, "examples")
EXAMPLE_ROOT = os.path.join(EXAMPLES_DIR, "json_extractor")
ALL_EXAMPLE_ROOTS = sorted(
    os.path.join(EXAMPLES_DIR, d)
    for d in os.listdir(EXAMPLES_DIR)
    if os.path.isfile(os.path.join(EXAMPLES_DIR, d, "evalsmith.toml"))
)

# Ensure deterministic subject hashing in-process too.
os.environ.setdefault("PYTHONHASHSEED", "0")


@pytest.fixture
def repo_root():
    return REPO_ROOT


@pytest.fixture
def example_root():
    return EXAMPLE_ROOT


@pytest.fixture(params=ALL_EXAMPLE_ROOTS, ids=[os.path.basename(p) for p in ALL_EXAMPLE_ROOTS])
def any_example_root(request):
    """Every shipped eval suite under examples/ — milestone 1 requires the
    kill-rate/false-fail bar to hold for EACH shipped suite, not just one."""
    return request.param


@pytest.fixture
def python_exe():
    return sys.executable
