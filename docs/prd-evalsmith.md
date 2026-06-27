# PRD — evalsmith

> An agent that auto-authors behavioral eval suites and then proves each one can fail — via mutation-testing and negative controls — so teams know their evals actually discriminate capability from noise.

## Overview
**Problem / idea.** An agent that auto-authors behavioral eval suites and then proves each one can fail — via mutation-testing and negative controls — so teams know their evals actually discriminate capability from noise.

**Objective.** Build it. Every team shipping LLM features writes evals, but almost none can prove their evals would catch a regression — the discrimination problem is real, painful, and currently unguaranteed. evalsmith's defensible insight is to treat eval suites like code under mutation testing: plant known-bad mutants and measure kill-rate, turning 'we have evals' into 'our evals provably discriminate.' Lead with a free OSS GitHub Action CI gate to win developer trust and distribution (PLG), narrow to AI-capability evals with explicit specs to stay rigorous, and monetize the hosted meta-eval/dashboard layer.

**The one thing:** obsess over Applied AI / agent platform teams shipping LLM features to production who already write evals but can't prove those evals would catch a regression. — solve Eval suites silently fail to discriminate — they pass whether the model is good or broken — and teams have no way to know their safety net actually has holes. with Auto-author behavioral eval suites with negative controls, then prove they work by planting known-bad mutants and measuring kill-rate, so every suite ships with a discrimination guarantee.. Differentiator: Meta-eval via mutation testing: we don't just generate evals (commodity), we prove they can fail using planted-mutant kill-rate — the only credible discrimination guarantee.. Moat: An accumulating library of capability specs, mutant taxonomies, and kill-rate benchmarks per AI capability; the more suites run through the CI gate, the better the mutant generation and the harder it is to replicate the discrimination data..

**Success metric.** $25k MRR; 1,000+ repos gated; 10 design partners co-building the negative-control library; <5% gate flake rate

## Non-goals
- Any-repo autodetection / auto-discovery of what to eval (scored 3 — require an explicit capability spec)
- A general-purpose model leaderboard or benchmark-ranking product
- Human-labeling/annotation marketplace or crowdsourced grading
- Security/red-team vulnerability auditing (separate tool, out of scope)
- Training, fine-tuning, or RLHF tooling — eval-only, never optimize the model under test
- A hosted inference platform or model gateway of our own

## Milestones (each drafts to an eval-gated slice)
1. **Negative-control / planted-mutant kill-rate as a discrimination guarantee**
   - done when: For each shipped eval suite, the meta-eval injects a fixed bank of planted mutants (capability-degraded variants) and reference-correct impls; the suite is only released when kill-rate on mutants is >=95% AND false-fail rate on correct impls is 0% over the bank, with the kill-rate report attached to the suite artifact
2. **Meta-eval scorecard (passes-correct / fails-broken proof attached to every suite)**
   - done when: Every generated suite emits a signed scorecard showing it passed all reference-correct implementations and failed every planted-broken one, with per-test discrimination scores; a customer can verify the suite is trustworthy without reading test code
3. **Escaped-bug-to-control flywheel intake**
   - done when: When a customer reports a capability failure the suite missed, one command converts that failure into a new planted-mutant control + regression test; the mutant bank grows and the meta-eval re-verifies kill-rate, with the new control credited to its source incident
4. **Auto-authoring of behavioral eval suites for a named capability**
   - done when: Given a capability spec (e.g. 'multi-hop tool use', 'JSON-schema adherence'), the agent emits a runnable suite of behavioral test cases with assertions and expected behaviors, executable against any model endpoint via a thin adapter, producing pass/fail + score in one command
5. **Model/endpoint-agnostic runner with reproducible scorecards**
   - done when: A single runner executes any suite against any model behind a uniform adapter, pinning model version, seed, and prompt template, and emits a reproducible scorecard (same inputs -> same verdict) two parties can independently re-run

## Risks & mitigations
- Eval framework incumbents (LangSmith, Braintrust, OpenAI evals) add negative-control/mutation features -> Win the rigor narrative + library moat; be the CI-gate proof layer that integrates atop any framework rather than competing as another runner
- Teams stay content with vibes-based evals; rigor seen as nice-to-have -> Lead with caught-regression proof and a prove-it guarantee; tie gate to shipping confidence and audit pressure
- Auto-authored evals are noisy/flaky or negative controls misfire, eroding trust -> Mutation-testing self-validation, flake detection, human-in-the-loop review for early suites, calibrated confidence on each gate
- Eval-gen inference cost erodes margins at high run volume -> Cache + distill eval-gen, tier usage pools, route routine runs to cheaper models
- Customer data / proprietary model behavior exposure during eval-gen -> VPC/self-host eval-gen, no-training guarantee, data residency, SOC2 and audit trails

## To be specified by the loop
- Architecture & data flow
- Data handling & privacy
- Error handling & resilience
- Testing plan (unit/integration/e2e)

---
*asiloop drafts each milestone as a pinned, eval-gated goal (`asiloop draft <repo> --all`). Edit this PRD before enrolling to steer the climb.*
