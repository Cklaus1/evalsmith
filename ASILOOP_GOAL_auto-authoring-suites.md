# Goal: Auto-authoring of behavioral eval suites for a named capability (milestone 4, v1 / post-MVP)

Build **milestone 4** (v1, post-MVP) of `evalsmith`: given a capability spec, emit a
runnable suite of behavioral test cases + assertions in ONE command, executable via a
thin adapter, producing pass/fail + a score. This extends the MVP (`TECH_SPEC.md`
§1.3 M1/M2 + §6.1 `build`) from "assemble a suite from hand-written artifacts" to
"author a suite from a capability spec."

## Definition of done
`eval/asiloop-auto-authoring-suites.sh` exits 0 — i.e. a single command
`evalsmith author --capability <spec.json> --out <suite_dir>` consumes a capability
spec fixture and produces a runnable suite directory (`evalsmith.toml`, capability,
`suite/cases.jsonl` with real declarative assertions, and references + mutants) that
then **passes `evalsmith score`**: the authored suite reaches **RELEASED** (exit 0,
kill_rate >= 0.95, false_fail == 0) and emits a verifiable scorecard.

The gate is integrity-pinned (`verify_pin`) — make it pass with real work; never
weaken or stub the eval. It MUST fail (non-zero) until the `author` feature exists.

## Each iteration
1. Do the smallest real step toward auto-authoring (the `author` subcommand, the
   spec->cases generator, the emitted runnable suite directory + references/mutants).
2. Keep the existing MVP test suite green; commit the step.
3. Run `eval/asiloop-auto-authoring-suites.sh`; output `__ASILOOP_DONE__` only when it passes.

## Engineering spec
Implement strictly against `TECH_SPEC.md` (architecture + the §0 mandatory acceptance
bar: user-journey smoke test, real artifacts, working quickstart, hermetic+reproducible,
integrity). Authored test cases MUST use the closed assertion enum (§3.2, no eval/exec)
and the authored suite must load + score through the existing pipeline (§4). Honor every
acceptance check; **never weaken the pinned gate**. Follow the capability-builder method
(test-first, mutation-test your own gate, self-review). This is a v1 milestone beyond
the MVP `build` command — authoring from a capability spec is now in scope.
