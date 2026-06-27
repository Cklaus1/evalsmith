# Goal: Negative-control / planted-mutant kill-rate as a discrimination guarantee

Close the gap **Negative-control / planted-mutant kill-rate as a discrimination guarantee** (important) in this repo.

## Definition of done
`eval/asiloop-negative-control-planted-mutant-kill-rat.sh` exits 0 — i.e. **For each shipped eval suite, the meta-eval injects a fixed bank of planted mutants (capability-degraded variants) and reference-correct impls; the suite is only released when kill-rate on mutants is >=95% AND false-fail rate on correct impls is 0% over the bank, with the kill-rate report attached to the suite artifact**. asiloop
re-runs that gate before any DONE sticks, and it is integrity-pinned,
so make it pass with real work — never weaken the eval.

## Each iteration
1. Do the smallest real step toward: negative-control / planted-mutant kill-rate as a discrimination guarantee.
2. Keep the existing test suite green; commit the step.
3. Run `eval/asiloop-negative-control-planted-mutant-kill-rat.sh`; output `__ASILOOP_DONE__` only when it passes.

## Spec
This goal builds **milestone 1** of `docs/prd-evalsmith.md`. Read the PRD for scope, non-goals, and the success metric before each step.

## Engineering spec
Implement strictly against `TECH_SPEC.md` (architecture + the §0 mandatory acceptance
bar: user-journey smoke test, real artifacts, working quickstart, hermetic+reproducible,
integrity). Honor every acceptance check; never weaken the pinned gate. Follow the
capability-builder method (test-first, mutation-test your own gate, self-review).
