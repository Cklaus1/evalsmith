#!/usr/bin/env bash
# asiloop acceptance gate — Meta-eval scorecard (milestone 2)
# done when: every suite emits a verifiable, integrity-tagged scorecard with per-test /
# per-subject discrimination that a consumer can verify without reading the eval test source,
# and any tampering with a scored field fails verification (fail-closed).
# (pinned via verify_pin: the loop must not weaken this gate)
set -uo pipefail
cd "$(dirname "$0")/.." || exit 2

REPO_ROOT="$(pwd)"
EXAMPLE="$REPO_ROOT/examples/json_extractor"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
SC="$WORK/scorecard.json"
TAMPER="$WORK/tampered.json"
BASE_PY="${PYTHON:-python3}"

fail() { echo "FAIL: Meta-eval scorecard — $1" >&2; exit 1; }

# Install the package into an isolated venv so the documented entrypoint exists
# and the run is hermetic (works under PEP-668 externally-managed environments).
"$BASE_PY" -m venv "$WORK/venv" || fail "could not create venv"
PY="$WORK/venv/bin/python"
"$PY" -m pip install --quiet --upgrade pip >/dev/null 2>&1 || true
"$PY" -m pip install --quiet -e "$REPO_ROOT" >/dev/null 2>&1 || fail "pip install -e failed"

# 1. score -> writes a scorecard, exit 0 (RELEASED).
PYTHONHASHSEED=0 "$PY" -m evalsmith.cli score --root "$EXAMPLE" --out "$SC" >/dev/null
[ "$?" -eq 0 ] || fail "score did not exit 0"
[ -f "$SC" ] || fail "scorecard not written"

# 2. integrity + per-test discrimination fields must be present in the artifact.
PYTHONHASHSEED=0 "$PY" - "$SC" <<'PYEOF' || fail "scorecard missing required integrity/discrimination fields"
import json, sys
sc = json.load(open(sys.argv[1]))
integ = sc["integrity"]
assert integ["algo"] == "sha256", integ
assert len(integ["payload_hash"]) == 64, "payload_hash"
assert len(integ["merkle_root"]) == 64, "merkle_root"
assert sc["per_test"], "per_test discrimination missing"
assert any(t["discriminating"] for t in sc["per_test"]), "no discriminating test"
assert sc["references"] and sc["mutants"], "per-subject results missing"
for s in sc["references"] + sc["mutants"]:
    assert "per_test_pass" in s and "leaf_hash" in s, "subject leaf incomplete"
PYEOF

# 3. verify the untampered scorecard -> exit 0.
PYTHONHASHSEED=0 "$PY" -m evalsmith.cli verify --scorecard "$SC" >/dev/null
[ "$?" -eq 0 ] || fail "verify of untampered scorecard did not exit 0"

# 4. tamper one scored field, then verify -> must exit 1 (fail-closed).
PYTHONHASHSEED=0 "$PY" - "$SC" "$TAMPER" <<'PYEOF' || fail "could not build tampered copy"
import json, sys
sc = json.load(open(sys.argv[1]))
sc["totals"]["mutants_killed"] = sc["totals"]["mutants_killed"] - 1
open(sys.argv[2], "w").write(json.dumps(sc, sort_keys=True, separators=(",", ":")))
PYEOF

PYTHONHASHSEED=0 "$PY" -m evalsmith.cli verify --scorecard "$TAMPER" >/dev/null
RC=$?
[ "$RC" -eq 1 ] || fail "verify of tampered scorecard exited $RC (expected 1)"

echo "PASS: Meta-eval scorecard — verifiable, integrity-tagged, per-test discrimination; tamper rejected"
exit 0
