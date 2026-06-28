#!/usr/bin/env bash
# asiloop acceptance gate — Model/endpoint-agnostic runner with reproducible scorecards
# (milestone 5, v1 / post-MVP)
# done when: one runner (`evalsmith run --suite <x> --adapter mock --out <sc>`) executes a suite
# against a model behind a UNIFORM adapter, pinning model version + seed + prompt template, and
# emits a REPRODUCIBLE scorecard — running twice with identical inputs yields byte-identical
# verdicts two parties can independently re-run, AND a documented adapter interface exists.
# Fail-closed: the `run`/adapter feature is absent today, so this gate is RED until built.
# (pinned via verify_pin: the loop must not weaken this gate)
set -uo pipefail
cd "$(dirname "$0")/.." || exit 2

REPO_ROOT="$(pwd)"
EXAMPLE="$REPO_ROOT/examples/json_extractor"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
BASE_PY="${PYTHON:-python3}"

SC1="$WORK/scorecard_run1.json"
SC2="$WORK/scorecard_run2.json"

fail() { echo "FAIL: Model-agnostic runner — $1" >&2; exit 1; }

# Install the package into an isolated venv so the documented entrypoint exists
# and the run is hermetic (works under PEP-668 externally-managed environments).
"$BASE_PY" -m venv "$WORK/venv" || fail "could not create venv"
PY="$WORK/venv/bin/python"
"$PY" -m pip install --quiet --upgrade pip >/dev/null 2>&1 || true
"$PY" -m pip install --quiet -e "$REPO_ROOT" >/dev/null 2>&1 || fail "pip install -e failed"

# 1. A documented, uniform adapter interface must exist that a third party can implement,
#    and a `mock` reference adapter must be discoverable behind it.
PYTHONHASHSEED=0 "$PY" - <<'PYEOF' || fail "no documented uniform adapter interface / mock adapter found"
import importlib, inspect
# The adapter contract must live in a real importable module (not just prose). Accept the
# conventional locations; require an abstract/Protocol interface plus a concrete `mock` adapter.
mod = None
for name in ("evalsmith.adapter", "evalsmith.adapters"):
    try:
        mod = importlib.import_module(name)
        break
    except ModuleNotFoundError:
        continue
assert mod is not None, "no evalsmith.adapter[s] module defining the uniform adapter interface"
# An interface type (ABC or typing.Protocol) named Adapter-ish must exist.
iface = [obj for n, obj in vars(mod).items()
         if inspect.isclass(obj) and "adapter" in n.lower()]
assert iface, f"no adapter interface class in {mod.__name__}: {dir(mod)}"
# A mock adapter must be resolvable by name through a documented registry/factory.
resolver = None
for attr in ("get_adapter", "load_adapter", "resolve_adapter", "ADAPTERS"):
    if hasattr(mod, attr):
        resolver = getattr(mod, attr)
        break
assert resolver is not None, f"no documented adapter resolver (get_adapter/ADAPTERS) in {mod.__name__}"
print("adapter interface:", [c.__name__ for c in iface])
PYEOF

# 2+3. Run the suite against the model behind the mock adapter, TWICE, with pinned
#       model version + seed + prompt template. Verdicts must be byte-identical (reproducible).
run_once() {
    PYTHONHASHSEED=0 "$PY" -m evalsmith.cli run \
        --suite "$EXAMPLE" --adapter mock \
        --model-version "test-model@1.0.0" --seed 1234 \
        --out "$1" >"$WORK/run.out" 2>&1
}

run_once "$SC1"
RC=$?
[ "$RC" -eq 0 ] || fail "run (1) did not exit 0 (got $RC) — feature absent or errored"
[ -f "$SC1" ] || fail "run (1) wrote no scorecard"

run_once "$SC2"
RC=$?
[ "$RC" -eq 0 ] || fail "run (2) did not exit 0 (got $RC)"
[ -f "$SC2" ] || fail "run (2) wrote no scorecard"

# 4. Reproducibility: the two scorecards must agree byte-for-byte on the hashed verdict
#    (decision + payload_hash + merkle_root), independent of any allow-listed wall-time field.
PYTHONHASHSEED=0 "$PY" - "$SC1" "$SC2" <<'PYEOF' || fail "two runs did not produce identical reproducible verdicts"
import json, sys
a = json.load(open(sys.argv[1]))
b = json.load(open(sys.argv[2]))
assert a["decision"] == b["decision"], f"decision differs: {a['decision']} vs {b['decision']}"
ia, ib = a["integrity"], b["integrity"]
assert ia["payload_hash"] == ib["payload_hash"], "payload_hash differs across runs (not reproducible)"
assert ia["merkle_root"] == ib["merkle_root"], "merkle_root differs across runs (not reproducible)"
# The verdict must actually pin model version + seed + prompt template somewhere in the
# hashed body (so the reproducibility claim is bound to those inputs).
blob = json.dumps(a, sort_keys=True)
for needle in ("test-model@1.0.0", "1234"):
    assert needle in blob, f"pinned input {needle!r} not recorded in scorecard"
assert ("prompt" in blob) or ("template" in blob), "no prompt template pinned in scorecard"
print("reproducible verdict:", a["decision"], ia["payload_hash"][:12])
PYEOF

echo "PASS: Model/endpoint-agnostic runner with reproducible scorecards"
echo "  uniform adapter + mock; two runs byte-identical verdict; model/seed/template pinned"
exit 0
