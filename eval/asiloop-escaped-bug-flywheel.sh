#!/usr/bin/env bash
# asiloop acceptance gate — Escaped-bug-to-control flywheel intake (milestone 3, v1 / post-MVP)
# done when: one command (`evalsmith intake --incident <incident> --root <example>`) turns a
# reported escaped bug into a NEW planted-mutant control in the example bank that (a) grows the
# bank, (b) carries incident attribution, (c) the meta-eval re-verifies the suite still reaches
# RELEASED, and (d) the newly-authored control is provably KILLED by the suite — not a survivor
# riding under the kill-rate threshold (a survivor means the flywheel learned to catch nothing).
# Fail-closed: the feature is absent today, so this gate is RED until built.
# (pinned via verify_pin: the loop must not weaken this gate)
set -uo pipefail
cd "$(dirname "$0")/.." || exit 2

REPO_ROOT="$(pwd)"
SRC_EXAMPLE="$REPO_ROOT/examples/json_extractor"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
BASE_PY="${PYTHON:-python3}"

# Run against a disposable COPY of the shipped example so intake can mutate the bank
# without dirtying the repo. INCIDENT_ID is the source incident the new control is credited to.
EXAMPLE="$WORK/example"
cp -a "$SRC_EXAMPLE" "$EXAMPLE" || exit 2
INCIDENT_ID="inc_2026_0042_dropped_nested_field"
INCIDENT="$WORK/incident.json"
SC="$WORK/scorecard.json"

fail() { echo "FAIL: Escaped-bug flywheel intake — $1" >&2; exit 1; }

# Install the package into an isolated venv so the documented entrypoint exists
# and the run is hermetic (works under PEP-668 externally-managed environments).
"$BASE_PY" -m venv "$WORK/venv" || fail "could not create venv"
PY="$WORK/venv/bin/python"
"$PY" -m pip install --quiet --upgrade pip >/dev/null 2>&1 || true
"$PY" -m pip install --quiet -e "$REPO_ROOT" >/dev/null 2>&1 || fail "pip install -e failed"

# An escaped-bug incident report: a capability failure the suite let through.
# The describing input + the wrong (degraded) output the buggy subject produced.
PYTHONHASHSEED=0 "$PY" - "$INCIDENT" "$INCIDENT_ID" <<'PYEOF' || fail "could not write incident fixture"
import json, sys
incident = {
    "incident_id": sys.argv[2],
    "capability_id": "json_extractor",
    "title": "extractor dropped a present whitelisted field",
    "input": {"record": {"a": 1, "b": 2, "c": 3}, "fields": ["a", "b", "c"]},
    "expected": {"result": {"a": 1, "b": 2, "c": 3}},
    "observed": {"result": {"a": 1, "b": 2}},
}
open(sys.argv[1], "w").write(json.dumps(incident, sort_keys=True, separators=(",", ":")))
PYEOF

# Count mutants in the bank BEFORE intake.
BEFORE="$("$PY" - "$EXAMPLE" <<'PYEOF'
import os, sys
d = os.path.join(sys.argv[1], "mutants")
print(len([f for f in os.listdir(d) if f.endswith(".py")]))
PYEOF
)"

# 1. INTAKE: convert the escaped bug into a new planted-mutant control + regression test.
PYTHONHASHSEED=0 "$PY" -m evalsmith.cli intake --incident "$INCIDENT" --root "$EXAMPLE" >"$WORK/intake.out" 2>&1
RC=$?
[ "$RC" -eq 0 ] || fail "intake did not exit 0 (got $RC) — feature absent or errored"

# 2. The mutant bank must have GROWN (a new control file appeared).
AFTER="$("$PY" - "$EXAMPLE" <<'PYEOF'
import os, sys
d = os.path.join(sys.argv[1], "mutants")
print(len([f for f in os.listdir(d) if f.endswith(".py")]))
PYEOF
)"
[ "$AFTER" -gt "$BEFORE" ] || fail "mutant bank did not grow ($BEFORE -> $AFTER)"

# 3. The NEW control must carry incident attribution (credited to its source incident id),
#    and must be a real, loadable subject (the bank still scores). We assert the incident id
#    is recorded on the new mutant — either inside the mutant file or in a sidecar manifest —
#    found by diffing the bank against the pristine shipped example.
PYTHONHASHSEED=0 "$PY" - "$EXAMPLE" "$SRC_EXAMPLE" "$INCIDENT_ID" <<'PYEOF' || fail "new control lacks incident attribution"
import os, sys
work_ex, src_ex, incident_id = sys.argv[1], sys.argv[2], sys.argv[3]
work_dir = os.path.join(work_ex, "mutants")
src_dir = os.path.join(src_ex, "mutants")
before = set(os.listdir(src_dir))
after = set(os.listdir(work_dir))
new_files = sorted(after - before)
assert new_files, f"no new mutant file relative to shipped bank: {sorted(after)}"
# At least one newly added artifact in the example tree must reference the incident id
# (attribution may live in the mutant file itself or a sidecar like an attribution manifest).
attributed = False
search_roots = [work_dir, work_ex]
for root in search_roots:
    for dirpath, _dirs, files in os.walk(root):
        for fn in files:
            p = os.path.join(dirpath, fn)
            rel = os.path.relpath(p, work_ex)
            # only consider files NOT byte-identical to the pristine shipped example
            src_p = os.path.join(src_ex, rel)
            try:
                if os.path.exists(src_p) and open(p, "rb").read() == open(src_p, "rb").read():
                    continue
            except OSError:
                pass
            try:
                if incident_id in open(p, "r", encoding="utf-8", errors="ignore").read():
                    attributed = True
            except OSError:
                pass
assert attributed, f"incident id {incident_id!r} not credited on any new/changed artifact"
print("new controls:", new_files)
PYEOF

# 4. Re-verify: the meta-eval still RELEASES the suite with the grown bank AND the
#    newly-authored control is among the KILLED mutants (the flywheel actually learned).
PYTHONHASHSEED=0 "$PY" -m evalsmith.cli score --root "$EXAMPLE" --out "$SC" >/dev/null 2>&1
RC=$?
[ "$RC" -eq 0 ] || fail "score did not RELEASE after intake (exit $RC)"
[ -f "$SC" ] || fail "scorecard not written after intake"

PYTHONHASHSEED=0 "$PY" - "$SC" "$BEFORE" "$EXAMPLE" "$SRC_EXAMPLE" <<'PYEOF' || fail "post-intake thresholds not met OR the new control survived (flywheel caught nothing)"
import json, os, sys
sc = json.load(open(sys.argv[1]))
before = int(sys.argv[2])
work_ex, src_ex = sys.argv[3], sys.argv[4]
t = sc["totals"]
assert sc["decision"] == "RELEASED", f"decision={sc['decision']}"
assert t["kill_rate"] >= 0.95, f"kill_rate={t['kill_rate']}"
assert t["false_fail_rate"] == 0.0, f"false_fail_rate={t['false_fail_rate']}"
assert t["mutants_total"] > before, f"mutants_total={t['mutants_total']} not > {before}"
# HARDENED (review found a hollow-control hole): the newly-authored control(s) must be
# KILLED by the suite, not merely present. A new control that SURVIVES still clears the
# >=95% bar on the grown bank (e.g. 20/21=0.952) while the suite learned to catch nothing.
new_stems = {f[:-3] for f in (set(os.listdir(os.path.join(work_ex, "mutants")))
                              - set(os.listdir(os.path.join(src_ex, "mutants"))))
             if f.endswith(".py")}
assert new_stems, "no new mutant control vs the shipped bank"
killed = {m["id"]: m.get("killed") for m in sc["mutants"]}
for stem in sorted(new_stems):
    assert stem in killed, f"new control {stem!r} not scored in the bank"
    assert killed[stem] is True, f"new control {stem!r} SURVIVED — flywheel caught nothing"
print("new controls killed:", sorted(new_stems))
PYEOF

echo "PASS: Escaped-bug-to-control flywheel intake"
echo "  bank grew $BEFORE -> $AFTER, new control credited to $INCIDENT_ID, KILLED, suite re-verified RELEASED"
exit 0
