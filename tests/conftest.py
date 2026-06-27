"""Shared pytest fixtures / helpers for evalsmith tests."""

import os
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE_ROOT = os.path.join(REPO_ROOT, "examples", "json_extractor")

# Ensure deterministic subject hashing in-process too.
os.environ.setdefault("PYTHONHASHSEED", "0")


@pytest.fixture
def repo_root():
    return REPO_ROOT


@pytest.fixture
def example_root():
    return EXAMPLE_ROOT


@pytest.fixture
def python_exe():
    return sys.executable
