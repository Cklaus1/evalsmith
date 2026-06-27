# Goal: Meta-eval scorecard (milestone 2)

Build **milestone 2** of `TECH_SPEC.md` (§S8–S11): the meta-eval scorecard.

## Definition of done
`eval/asiloop-meta-eval-scorecard.sh` exits 0 — every suite emits a verifiable
scorecard (passes-correct / fails-broken, per-test discrimination scores, an
integrity tag) per TECH_SPEC.md §3.10 / §4.7 / §5; `evalsmith verify` round-trips
and detects tampering. Integrity-pinned — make it pass with real work.

## Each iteration
Implement against `TECH_SPEC.md` §S8–S11; self-review against the spec; keep the
suite green; commit per slice. Output __ASILOOP_DONE__ only when the eval passes.

## Engineering spec
Implement strictly against `TECH_SPEC.md` (architecture + the §0 mandatory acceptance
bar: user-journey smoke test, real artifacts, working quickstart, hermetic+reproducible,
integrity). Honor every acceptance check; never weaken the pinned gate. Follow the
capability-builder method (test-first, mutation-test your own gate, self-review).
