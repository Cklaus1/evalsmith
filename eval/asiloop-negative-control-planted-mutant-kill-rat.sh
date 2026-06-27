#!/usr/bin/env bash
# asiloop acceptance gate — Negative-control / planted-mutant kill-rate as a discrimination guarantee
# done when: For each shipped eval suite, the meta-eval injects a fixed bank of planted mutants
# (capability-degraded variants) and reference-correct impls; the suite is only released when
# kill-rate on mutants is >=95% AND false-fail rate on correct impls is 0% over the bank, with the
# kill-rate report attached to the suite artifact.
# (pinned via verify_pin: the loop must not weaken this gate)
set -uo pipefail
cd "$(dirname "$0")/.." || exit 2

REPO_ROOT="$(pwd)"
EXAMPLE="$REPO_ROOT/examples/json_extractor"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
SC="$WORK/scorecard.json"
BASE_PY="${PYTHON:-python3}"

fail() { echo "FAIL: Negative-control / planted-mutant kill-rate — $1" >&2; exit 1; }

# Install the package into an isolated venv so the documented entrypoint exists
# and the run is hermetic (works under PEP-668 externally-managed environments).
"$BASE_PY" -m venv "$WORK/venv" || fail "could not create venv"
PY="$WORK/venv/bin/python"
"$PY" -m pip install --quiet --upgrade pip >/dev/null 2>&1 || true
"$PY" -m pip install --quiet -e "$REPO_ROOT" >/dev/null 2>&1 || fail "pip install -e failed"

# Run `evalsmith score` on the shipped example via the installed entrypoint.
PYTHONHASHSEED=0 "$PY" -m evalsmith.cli score --root "$EXAMPLE" --out "$SC" --json >"$WORK/out.json"
RC=$?

# 1. score must have RELEASED (exit 0) and written a scorecard.
[ "$RC" -eq 0 ] || fail "score exit code $RC (expected 0 RELEASED)"
[ -f "$SC" ] || fail "scorecard not written at $SC"

# 2. Parse the kill-rate report attached to the scorecard artifact and assert the bank thresholds.
PYTHONHASHSEED=0 "$PY" - "$SC" <<'PYEOF' || fail "scorecard thresholds not met"
import json, sys
sc = json.load(open(sys.argv[1]))
t = sc["totals"]
assert sc["decision"] == "RELEASED", f"decision={sc['decision']}"
assert t["kill_rate"] >= 0.95, f"kill_rate={t['kill_rate']}"
assert t["false_fail_rate"] == 0.0, f"false_fail_rate={t['false_fail_rate']}"
assert t["mutants_total"] >= 20, f"mutants_total={t['mutants_total']}"
assert t["references_total"] >= 2, f"references_total={t['references_total']}"
PYEOF

echo "PASS: Negative-control / planted-mutant kill-rate as a discrimination guarantee"
echo "  kill_rate>=0.95, false_fail==0, decision=RELEASED, scorecard attached"
exit 0
