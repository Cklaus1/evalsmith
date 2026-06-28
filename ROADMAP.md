# Roadmap — evalsmith

Tiered by release horizon. The **MVP** tier carries behavioral done-whens and is
enrolled in asiloop's eval-gated loop; v1+ tiers combine later milestones with the
strategic expansion themes, re-ranked as each milestone ships.

## MVP — prove the wedge (eval-gated) ✅ SHIPPED
_Both milestones RELEASED; gates green; two real capabilities ship (`json_extractor`, `kv_config`)._

- [x] **M1 — Kill-rate discrimination guarantee** — a suite is released only when planted-mutant kill-rate ≥95% AND false-fail rate on references ==0% over the bank, with a kill-rate report attached. _(gate: `eval/asiloop-negative-control-planted-mutant-kill-rat.sh` → RELEASED)_
- [x] **M2 — Meta-eval scorecard** — every suite emits a verifiable, integrity-tagged scorecard with per-mutant / per-reference / per-test discrimination (and an honest, integrity-bound coverage block: bank size, granularity, point-estimate basis) a consumer can verify without reading the test code. _(gate: `eval/asiloop-meta-eval-scorecard.sh` → PASS)_

## v1 — first real launch (the rest of the product)
_Enrolled as eval-gated loop goals (M3–M5). Each carries a fail-closed behavioral gate._

- [ ] **M3 — Escaped-bug → control flywheel** — one command turns a customer-reported capability miss into a new planted-mutant control + regression test; the mutant bank grows and the meta-eval re-verifies kill-rate, each control credited to its source incident. (This is where incident-driven mutant creation begins — out of MVP scope by design.)
- [ ] **M4 — Auto-authoring of behavioral eval suites** — given a capability spec, emit a runnable suite of behavioral cases + assertions in one command, executable against any model endpoint via a thin adapter, producing pass/fail + score.
- [ ] **M5 — Model/endpoint-agnostic runner with reproducible scorecards** — one runner executes any suite against any model behind a uniform adapter, pinning model version + seed + prompt template, emitting a reproducible scorecard (same inputs → same verdict) two parties can independently re-run.

_Expansion theme (Y1): land as a self-serve GitHub CI gate — OSS + Pro/Growth tiers._

## v2 — expand (Y3)
- Org-wide eval registry · multi-model/vendor compatibility matrix · self-host deployment · Enterprise audit-grade proof · multi-CI history.

## Future — the vision (Y5)
- Full AI quality & safety platform: eval + red-team + runtime guardrails sharing the negative-control library — the industry-wide "proof-it-works" layer.

## Non-goals — what we will NOT build (MVP)
- Never trains or calls a model (eval-only).
- No PKI / key identity (scorecards are tamper-evident, not authenticated).
- No auto-generation of mutants in the MVP — mutants are shipped artifacts (M3 begins incident-driven control creation).
