"""Hermetic subprocess execution of a subject implementation (A4).

Pure: no global state, interpreter passed in explicitly. Raises only on usage
errors (missing script); subject crashes/timeouts are returned as data.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass

from .errors import InternalError

# Scrubbed env per TECH_SPEC §5.2/§5.4: no inherited environment, empty PATH so
# subjects cannot reach ambient tools or the network resolvers via PATH.
SCRUBBED_ENV = {
    "PYTHONHASHSEED": "0",
    "PATH": "",
    "LC_ALL": "C",
    "PYTHONDONTWRITEBYTECODE": "1",
}


@dataclass(frozen=True)
class Invocation:
    stdout: str
    exit_code: int
    timed_out: bool
    crashed: bool


def invoke(
    interpreter: str, script_path: str, stdin_line: str, timeout_s: int
) -> Invocation:
    """Run ``interpreter script_path`` feeding one JSON line on stdin.

    Returns an Invocation. ``crashed`` is True when the process exited non-zero
    or could not produce output normally; ``timed_out`` is True on timeout.
    """
    if not os.path.isfile(script_path):
        raise InternalError(f"sandbox: subject script not found: {script_path}")

    workdir = tempfile.mkdtemp(prefix="evalsmith_subject_")
    try:
        try:
            # Capture stdout as BYTES (no text= decoding): a broken subject may
            # emit invalid UTF-8, and strict decoding inside subprocess.run would
            # raise UnicodeDecodeError, aborting the whole meta-eval run (exit 3)
            # instead of failing that one test. INV-3 / §4.1 require a broken
            # subject to be a test FAILURE, never a harness crash, so we decode
            # here with errors="replace" — garbage output becomes garbage text
            # that fails the (JSON) assertion downstream.
            proc = subprocess.run(
                [interpreter, script_path],
                input=stdin_line.encode("utf-8"),
                env=dict(SCRUBBED_ENV),
                cwd=workdir,
                capture_output=True,
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired:
            return Invocation(stdout="", exit_code=-1, timed_out=True, crashed=True)
        stdout = (proc.stdout or b"").decode("utf-8", errors="replace")
        return Invocation(
            stdout=stdout,
            exit_code=proc.returncode,
            timed_out=False,
            crashed=proc.returncode != 0,
        )
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
