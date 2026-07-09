#!/usr/bin/env bash
# asiloop acceptance gate — Auto-authoring of behavioral eval suites for a named capability
# (milestone 4, v1 / post-MVP)
# done when: one command (`evalsmith author --capability <spec> --out <dir>`) emits a runnable
# suite (cases + assertions + references + mutants) from a capability spec, and that authored
# suite then PASSES `evalsmith score` (reaches RELEASED, verifiable scorecard). Fail-closed:
# the `author` feature is absent today, so this gate is RED until built.
# (pinned via verify_pin: the loop must not weaken this gate)
set -uo pipefail
cd "$(dirname "$0")/.." || exit 2

REPO_ROOT="$(pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
BASE_PY="${PYTHON:-python3}"

SPEC="$WORK/capability_spec.json"
SUITE_DIR="$WORK/authored_suite"
SC="$WORK/scorecard.json"

fail() { echo "FAIL: Auto-authoring suites — $1" >&2; exit 1; }

# Install the package into an isolated venv so the documented entrypoint exists
# and the run is hermetic (works under PEP-668 externally-managed environments).
"$BASE_PY" -m venv "$WORK/venv" || fail "could not create venv"
PY="$WORK/venv/bin/python"
"$PY" -m pip install --quiet --upgrade pip >/dev/null 2>&1 || true
"$PY" -m pip install --quiet -e "$REPO_ROOT" >/dev/null 2>&1 || fail "pip install -e failed"

# A capability spec fixture: a named behavior the agent must author a suite for.
PYTHONHASHSEED=0 "$PY" - "$SPEC" <<'PYEOF' || fail "could not write capability spec fixture"
import json, sys
spec = {
    "id": "json_extractor",
    "title": "JSON field extractor",
    "description": "Extract a flat set of whitelisted fields from a noisy JSON record and "
                   "emit a normalized record; missing fields become null.",
    "version": "1.0.0",
    "behaviors": [
        {"name": "extracts whitelisted fields", "example_input": {"record": {"a": 1, "b": 2, "c": 3}, "fields": ["a", "b"]}, "example_output": {"result": {"a": 1, "b": 2}}},
        {"name": "missing field becomes null", "example_input": {"record": {"a": 1}, "fields": ["a", "z"]}, "example_output": {"result": {"a": 1, "z": None}}},
        {"name": "non-whitelisted field excluded", "example_input": {"record": {"a": 1, "secret": "x"}, "fields": ["a"]}, "example_output": {"result": {"a": 1}}},
    ],
}
open(sys.argv[1], "w").write(json.dumps(spec, sort_keys=True, separators=(",", ":")))
PYEOF

# 1. AUTHOR: emit a runnable suite directory from the capability spec, in one command.
PYTHONHASHSEED=0 "$PY" -m evalsmith.cli author --capability "$SPEC" --out "$SUITE_DIR" >"$WORK/author.out" 2>&1
RC=$?
[ "$RC" -eq 0 ] || fail "author did not exit 0 (got $RC) — feature absent or errored"

# 2. The authored suite must be a real runnable suite directory (toml + cases with assertions).
[ -d "$SUITE_DIR" ] || fail "author produced no suite directory at $SUITE_DIR"
[ -f "$SUITE_DIR/evalsmith.toml" ] || fail "authored suite missing evalsmith.toml"
PYTHONHASHSEED=0 "$PY" - "$SUITE_DIR" <<'PYEOF' || fail "authored suite has no real cases/assertions"
import json, os, sys
root = sys.argv[1]
# Find the cases file referenced by config (default suite/cases.jsonl), require >=1 case
# with a declarative assertion from the closed enum (no eval/exec).
candidates = [os.path.join(root, "suite", "cases.jsonl"), os.path.join(root, "cases.jsonl")]
cases_path = next((p for p in candidates if os.path.exists(p)), None)
assert cases_path, f"no cases.jsonl found under {root}"
allowed = {"equals", "contains_keys", "jsonpath_equals", "regex_match", "exit_zero"}
n = 0
with open(cases_path) as fh:
    for line in fh:
        line = line.strip()
        if not line:
            continue
        c = json.loads(line)
        assert "input" in c and "assertion" in c, f"case missing input/assertion: {c}"
        assert c["assertion"]["kind"] in allowed, f"unknown assertion kind: {c['assertion']}"
        n += 1
assert n >= 1, "authored suite has zero test cases"
print("authored cases:", n)
PYEOF

# 3. The authored suite must SCORE to RELEASED through the existing pipeline.
PYTHONHASHSEED=0 "$PY" -m evalsmith.cli score --root "$SUITE_DIR" --out "$SC" >/dev/null 2>&1
RC=$?
[ "$RC" -eq 0 ] || fail "authored suite did not RELEASE under score (exit $RC)"
[ -f "$SC" ] || fail "scorecard not written for authored suite"

PYTHONHASHSEED=0 "$PY" - "$SC" <<'PYEOF' || fail "authored-suite scorecard thresholds not met"
import json, sys
sc = json.load(open(sys.argv[1]))
t = sc["totals"]
assert sc["decision"] == "RELEASED", f"decision={sc['decision']}"
assert t["kill_rate"] >= 0.95, f"kill_rate={t['kill_rate']}"
assert t["false_fail_rate"] == 0.0, f"false_fail_rate={t['false_fail_rate']}"
assert t["mutants_total"] > 0 and t["references_total"] > 0, t
PYEOF

# 4. The authored scorecard must be independently verifiable (integrity holds).
PYTHONHASHSEED=0 "$PY" -m evalsmith.cli verify --scorecard "$SC" >/dev/null 2>&1
[ "$?" -eq 0 ] || fail "authored-suite scorecard failed verify"

echo "PASS: Auto-authoring of behavioral eval suites for a named capability"
echo "  author emitted a runnable suite from the spec; it scored RELEASED and verified"
exit 0
