#!/usr/bin/env bash
# asiloop acceptance gate — Meta-eval scorecard (milestone 2)
# done when: every suite emits a verifiable scorecard per TECH_SPEC.md §3.10/§4.7/§5
# (pinned via verify_pin: the loop must not weaken this gate)
set -uo pipefail
cd "$(dirname "$0")/.." || exit 2
{ echo "TODO: write a behavioral scorecard check per TECH_SPEC.md S8-S11" >&2; false; }
