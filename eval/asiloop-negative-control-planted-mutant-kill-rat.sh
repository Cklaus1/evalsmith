#!/usr/bin/env bash
# asiloop acceptance gate — Negative-control / planted-mutant kill-rate as a discrimination guarantee
# done when: For each shipped eval suite, the meta-eval injects a fixed bank of planted mutants (capability-degraded variants) and reference-correct impls; the suite is only released when kill-rate on mutants is >=95% AND false-fail rate on correct impls is 0% over the bank, with the kill-rate report attached to the suite artifact
# (pinned via verify_pin: the loop must not weaken this gate)
set -uo pipefail
cd "$(dirname "$0")/.." || exit 2
if { echo "TODO: write a behavioral check for: Negative-control / planted-mutant kill-rate as a discrimination guarantee" >&2; false; }; then
  echo "PASS: Negative-control / planted-mutant kill-rate as a discrimination guarantee"; exit 0
else
  echo "FAIL: Negative-control / planted-mutant kill-rate as a discrimination guarantee — For each shipped eval suite, the meta-eval injects a fixed bank of planted mutants (capability-degraded variants) and reference-correct impls; the suite is only released when kill-rate on mutants is >=95% AND false-fail rate on correct impls is 0% over the bank, with the kill-rate report attached to the suite artifact"; exit 1
fi
