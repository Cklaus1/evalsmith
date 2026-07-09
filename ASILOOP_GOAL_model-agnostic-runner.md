# Goal: Model/endpoint-agnostic runner with reproducible scorecards (milestone 5, v1 / post-MVP)

Build **milestone 5** (v1, post-MVP) of `evalsmith`: one runner executes any suite
against any model behind a UNIFORM adapter, pinning model version + seed + prompt
template, and emits a REPRODUCIBLE scorecard (same inputs -> same verdict) that two
parties can independently re-run. This extends the MVP (`TECH_SPEC.md` §5 sandbox +
§4 runner, which today drives local subject scripts) to drive a model endpoint behind
a documented adapter — without breaking the MVP non-goal for the local subject path.

## Definition of done
`eval/asiloop-model-agnostic-runner.sh` exits 0 — i.e. a single command
`evalsmith run --suite <example> --adapter mock --out <scorecard.json>`:
1. runs the suite against a model behind a **uniform adapter** (a documented adapter
   interface exists, with a `mock` reference adapter),
2. pins model version + seed + prompt template into the scorecard, and
3. is **reproducible**: running it TWICE with identical inputs yields **byte-identical
   verdicts** (same decision + same hashed scorecard body modulo any allow-listed
   wall-time field) — so two parties can independently re-run and agree.

The gate is integrity-pinned (`verify_pin`) — make it pass with real work; never
weaken or stub the eval. It MUST fail (non-zero) until the `run`/adapter feature exists.

## Each iteration
1. Do the smallest real step toward the agnostic runner (the `run` subcommand, the
   uniform adapter interface + a `mock` adapter, model/seed/prompt pinning,
   reproducible scorecard emission).
2. Keep the existing MVP test suite green; commit the step.
3. Run `eval/asiloop-model-agnostic-runner.sh`; output `__ASILOOP_DONE__` only when it passes.

## Engineering spec
Implement strictly against `TECH_SPEC.md` (architecture + the §0 mandatory acceptance
bar: user-journey smoke test, real artifacts, working quickstart, hermetic+reproducible,
integrity). Reproducibility MUST follow the determinism guarantees (§3.4 / §5.3:
sort_keys, no timestamps in hashed payload, wall_time outside the hashed region). The
adapter interface MUST be documented (a module/protocol a third party can implement).
Honor every acceptance check; **never weaken the pinned gate**. Follow the
capability-builder method (test-first, mutation-test your own gate, self-review). This
is a v1 milestone beyond the MVP local-subject runner — a model-agnostic adapter runner
is now in scope.
