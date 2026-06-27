"""A1: real end-to-end user journey driving the CLI as a user would.

Uses ``python -m evalsmith.cli`` (equivalent to the installed ``evalsmith``
console script — same entrypoint, no ambient PATH dependency).
"""

import json
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXAMPLE_ROOT = os.path.join(REPO_ROOT, "examples", "json_extractor")


def _run(args, cwd=None):
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = "0"
    env["PYTHONPATH"] = REPO_ROOT + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "evalsmith.cli", *args],
        cwd=cwd or REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )


def test_smoke_user_journey(tmp_path):
    sc = str(tmp_path / "sc.json")

    # Step 2: score the example -> exit 0, RELEASED, file exists.
    r2 = _run(["score", "--root", EXAMPLE_ROOT, "--out", sc])
    assert r2.returncode == 0, r2.stderr
    assert "RELEASED" in r2.stdout
    assert os.path.isfile(sc)

    # Step 3: report -> kill_rate line present.
    r3 = _run(["report", "--scorecard", sc])
    assert r3.returncode == 0, r3.stderr
    assert "kill_rate" in r3.stdout

    # Step 4: verify -> exit 0.
    r4 = _run(["verify", "--scorecard", sc])
    assert r4.returncode == 0, r4.stderr

    # Tampered copy -> exit 1.
    tampered = str(tmp_path / "tampered.json")
    card = json.loads(open(sc).read())
    card["totals"]["kill_rate"] = 0.0
    open(tampered, "w").write(json.dumps(card, sort_keys=True, separators=(",", ":")))
    r5 = _run(["verify", "--scorecard", tampered])
    assert r5.returncode == 1


def test_score_json_output(tmp_path):
    sc = str(tmp_path / "sc.json")
    r = _run(["score", "--root", EXAMPLE_ROOT, "--out", sc, "--json"])
    assert r.returncode == 0
    payload = json.loads(r.stdout.strip().splitlines()[-1])
    assert payload["decision"] == "RELEASED"
    assert payload["kill_rate"] >= 0.95
