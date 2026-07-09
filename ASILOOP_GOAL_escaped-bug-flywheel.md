# Goal: Escaped-bug-to-control flywheel intake (milestone 3, v1 / post-MVP)

Build **milestone 3** (v1, post-MVP) of `evalsmith`: turn a reported capability
failure that the suite missed into a NEW planted-mutant control + regression test,
in one command — so the mutant bank grows from real incidents and the meta-eval
re-verifies kill-rate. This extends the MVP (`TECH_SPEC.md` §1.3 M1/M2) past its
explicit non-goal "no mutant auto-gen": M3 is exactly the escaped-bug intake that
grows the bank.

## Definition of done
`eval/asiloop-escaped-bug-flywheel.sh` exits 0 — i.e. a single command
`evalsmith intake --incident <incident.json> --root <example>` converts a reported
escaped bug (a capability-degraded behavior the existing suite let through) into:
1. a NEW planted-mutant file added to the example's `mutants/` bank (the bank grows),
2. the new mutant carries **incident attribution** (it is credited to its source
   incident id / report), and
3. the meta-eval re-verifies the suite still reaches **RELEASED** (`evalsmith score`
   exits 0, kill_rate >= 0.95, false_fail == 0) with the larger bank.

The gate is integrity-pinned (`verify_pin`) — make it pass with real work; never
weaken or stub the eval. It MUST fail (non-zero) until the `intake` feature exists.

## Each iteration
1. Do the smallest real step toward the flywheel intake (new `intake` subcommand
   in `cli.py`, the incident->mutant authoring path, the attribution record).
2. Keep the existing MVP test suite green; commit the step.
3. Run `eval/asiloop-escaped-bug-flywheel.sh`; output `__ASILOOP_DONE__` only when it passes.

## Engineering spec
Implement strictly against `TECH_SPEC.md` (architecture + the §0 mandatory acceptance
bar: user-journey smoke test, real artifacts, working quickstart, hermetic+reproducible,
integrity). The new mutant must obey the subject protocol (§5.1) and the data model
(§3.3 Mutant + a `mutation_note`/incident attribution). Honor every acceptance check;
**never weaken the pinned gate**. Follow the capability-builder method (test-first,
mutation-test your own gate, self-review). This is a v1 milestone beyond the MVP
non-goal in §1.2 — growing the bank from escaped bugs is now in scope.
