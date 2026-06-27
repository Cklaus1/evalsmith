# Startup Validation PRD — evalsmith

> An agent that auto-authors behavioral eval suites and then proves each one can fail — via mutation-testing and negative controls — so teams know their evals actually discriminate capability from noise.

## Executive Summary
Build it. Every team shipping LLM features writes evals, but almost none can prove their evals would catch a regression — the discrimination problem is real, painful, and currently unguaranteed. evalsmith's defensible insight is to treat eval suites like code under mutation testing: plant known-bad mutants and measure kill-rate, turning 'we have evals' into 'our evals provably discriminate.' Lead with a free OSS GitHub Action CI gate to win developer trust and distribution (PLG), narrow to AI-capability evals with explicit specs to stay rigorous, and monetize the hosted meta-eval/dashboard layer.

**Decision:** `BUILD`  |  **Overall score:** 78/100  |  votes: founder:build · customer:build · investor:build · product:build · asi:build

Three build votes plus two pivots the board already resolved into a sharper thesis: the wedge is the meta-eval discrimination layer (planted-mutant kill-rate proving a suite can actually fail), not commodity eval authoring. Scope is narrowed to AI capabilities with explicit specs, and distribution is a free OSS CI gate (PLG). The pivots concerned scope and moat-location, both now settled, so this is a BUILD of a refined version.

## The One Thing (forced focus)
| Category | Recommendation |
|---|---|
| #1 ICP | Applied AI / agent platform teams shipping LLM features to production who already write evals but can't prove those evals would catch a regression. |
| #1 Problem | Eval suites silently fail to discriminate — they pass whether the model is good or broken — and teams have no way to know their safety net actually has holes. |
| #1 Solution | Auto-author behavioral eval suites with negative controls, then prove they work by planting known-bad mutants and measuring kill-rate, so every suite ships with a discrimination guarantee. |
| #1 Differentiator | Meta-eval via mutation testing: we don't just generate evals (commodity), we prove they can fail using planted-mutant kill-rate — the only credible discrimination guarantee. |
| #1 Moat | An accumulating library of capability specs, mutant taxonomies, and kill-rate benchmarks per AI capability; the more suites run through the CI gate, the better the mutant generation and the harder it is to replicate the discrimination data. |
| #1 Business model | Open-core PLG: free OSS GitHub Action CI gate for adoption; paid hosted meta-eval dashboard, mutant library, and team analytics. |
| #1 Pricing | Free OSS gate; paid team tier ~$300-1k/mo for hosted dashboard, mutant taxonomy, and CI history; enterprise seat/usage pricing for higher volume. |
| #1 Go-to-market | Bottoms-up developer-led: ship the OSS GitHub Action, win on a viral 'your evals don't actually discriminate — here's the proof' moment in PRs, expand to the paid hosted meta-eval layer. |
| #1 Landing page | Your evals pass. But would they catch a regression? Prove it. |
| #1 Message | Most eval suites can't fail — evalsmith proves yours can, with planted-mutant kill-rate as a discrimination guarantee on every CI run. |
| #1 Name | evalsmith |
| #1 Tagline | Evals that prove they can fail. |

## Market Analysis
**Problem.** AI/agent teams ship LLM features to production gated by vibes-based evals — handwritten assertion suites and LLM-judge prompts nobody trusts. The evals pass green, but no one has proven they can fail: a suite that gives a thumbs-up to a broken model is worse than no eval, because it manufactures false confidence. Teams have no way to know whether their eval actually discriminates capability from noise, so regressions ship and incidents recur.

**Current solutions.**
- Hand-written eval datasets + brittle string/regex assertions maintained by hand
- LLM-as-judge prompts with no calibration against ground truth
- Eval platforms (LangSmith, Braintrust) that run and track evals but assume the human authored a good one
- promptfoo / OpenAI Evals YAML configs hand-authored per use case
- Spreadsheets of golden examples + manual spot-checking in prod

**Market size.** TAM ~$4-6B (LLMOps/eval+observability by 2027); SAM ~$300-500M — AI-native teams shipping LLM/agent features to prod who buy eval/observability and feel eval-trust pain  ·  **Growth.** LLMOps/eval tooling growing ~35-45% YoY; eval-specific spend accelerating as agentic deployments push reliability from nice-to-have to gating requirement  ·  **Timing.** Agents are now in production loops where a bad eval ships real failures; enterprise buyers demand evidence of testing rigor; mutation-testing/negative-controls are well understood in software QA but absent from LLM evals

**Tailwinds.**
- Agentic AI in production raising the cost of undetected regressions
- Enterprise/regulatory pressure for auditable AI testing evidence
- LLM costs falling, making it cheap to auto-author and mutation-test large eval suites
- Eval platforms commoditizing the run/track layer, opening room above them for a validity/discrimination layer
- Trust crisis in benchmarks/evals (contamination, gaming) creating demand for provably-discriminating tests

**Headwinds.**
- Incumbents (LangSmith, Braintrust, promptfoo) can bolt on negative-controls as a feature
- Buyers underestimate eval-validity pain until an incident — education-heavy sale
- 'Vibes are fine' inertia; evals seen as cost center not gate
- Foundation labs may ship native eval-authoring/grading, compressing the category
- Ground-truth scarcity: mutation-testing needs known-good/known-bad references some domains lack

## Top 5 ICPs (ranked)
| Score | ICP | Buyer | Size | Pain | Urgency | ACV |
|---|---|---|---|---|---|---|
| 88 | Applied AI / agent platform team shipping LLM features to prod | Head of AI / Eng lead for AI | 100-1000 | 9 | 8 | $40k |
| 82 | AI-native startup (Series A/B) with agentic product as the core | Founding/Staff ML or AI eng | 20-150 | 8 | 8 | $20k |
| 76 | Foundation-model / capability lab eval team | Eval/Safety research lead | 200-2000 | 9 | 7 | $120k |
| 70 | Regulated-enterprise AI platform team (fintech/health) | Director of AI Platform / MLOps | 1000-10000 | 8 | 6 | $90k |
| 67 | AI consultancy / agency building LLM features for clients | Delivery / practice lead | 50-500 | 7 | 7 | $30k |

## AI Debate
- **Founder:** The mutation-testing loop ASI describes is exactly my answer to 'who evals the eval-factory' — kill-rate on planted mutants is the falsifiable meta-signal. Without it, control-backed tests are just a nicer-looking hand-wave.
- **ASI:** Agreed, but the flywheel only spins if teams fund the meta-eval layer, and Customer's worry about tautological tests is precisely what high mutant kill-rate disproves at scale.
- **Customer:** Mutant kill-rate is necessary but not sufficient — synthetic mutants can be trivially distinguishable from the real regressions I ship, so I need proof the suite catches my historical bugs, not just your planted ones.
- **Product:** That's my point: 'any capability or repo' makes the mutants shallow and generic; pick one narrow domain and the negative controls plus mutants get sharp enough to catch Customer's real regressions.
- **Investor:** Narrowing helps depth but worsens my thesis — a single-domain eval feature is even easier for LangSmith or a foundation lab to bundle; the meta-eval discrimination layer is the only thing that looks like a durable, usage-priced moat.
- **Founder:** Then the wedge is the meta-eval as the product, not the eval authoring — we sell the proof-of-discrimination CI gate, and authoring becomes the commodity input we ride on top of.

**Tensions to resolve.**
- Breadth vs depth: 'any capability or repo' maximizes TAM but yields shallow controls; narrowing sharpens discrimination but eases incumbent bundling
- Validity of the meta-eval: synthetic mutant kill-rate may not correlate with catching real, historically-shipped regressions — needs replay against actual bug history
- Moat location: is the defensible asset the eval authoring, the negative-control primitive, or the meta-eval discrimination layer — and will customers pay separately for the last
- Commoditization timing: whether a durable gate can be established before foundation labs / LangSmith / Braintrust bundle auto-eval-authoring as a free feature

## Top 5 MVP Features (judge-weighted)
| Weighted | Feature | F | C | I | P | ASI | Done-when |
|---|---|---|---|---|---|---|---|
| 51.9 | Negative-control / planted-mutant kill-rate as a discrimination guarantee | 9 | 10 | 9 | 9 | 10 | For each shipped eval suite, the meta-eval injects a fixed bank of planted mutants (capability-degraded variants) and reference-correct impls; the suite is only released when kill-rate on mutants is >=95% AND false-fail rate on correct impls is 0% over the bank, with the kill-rate report attached to the suite artifact |
| 49.6 | Meta-eval scorecard (passes-correct / fails-broken proof attached to every suite) | 9 | 10 | 8 | 9 | 9 | Every generated suite emits a signed scorecard showing it passed all reference-correct implementations and failed every planted-broken one, with per-test discrimination scores; a customer can verify the suite is trustworthy without reading test code |
| 48.7 | Escaped-bug-to-control flywheel intake | 8 | 9 | 9 | 8 | 10 | When a customer reports a capability failure the suite missed, one command converts that failure into a new planted-mutant control + regression test; the mutant bank grows and the meta-eval re-verifies kill-rate, with the new control credited to its source incident |
| 47.4 | Auto-authoring of behavioral eval suites for a named capability | 9 | 9 | 8 | 8 | 9 | Given a capability spec (e.g. 'multi-hop tool use', 'JSON-schema adherence'), the agent emits a runnable suite of behavioral test cases with assertions and expected behaviors, executable against any model endpoint via a thin adapter, producing pass/fail + score in one command |
| 44.0 | Model/endpoint-agnostic runner with reproducible scorecards | 8 | 8 | 8 | 8 | 8 | A single runner executes any suite against any model behind a uniform adapter, pinning model version, seed, and prompt template, and emits a reproducible scorecard (same inputs -> same verdict) two parties can independently re-run |

**What NOT to build now.**
- Any-repo autodetection / auto-discovery of what to eval (scored 3 — require an explicit capability spec)
- A general-purpose model leaderboard or benchmark-ranking product
- Human-labeling/annotation marketplace or crowdsourced grading
- Security/red-team vulnerability auditing (separate tool, out of scope)
- Training, fine-tuning, or RLHF tooling — eval-only, never optimize the model under test
- A hosted inference platform or model gateway of our own

## Competitor Analysis
- **LangSmith** — strengths: Deep LangChain install base, tracing+eval+dataset workflow, strong distribution; weaknesses: Assumes you authored a good eval; no validity/discrimination layer; pricing: Seat + usage; ~$39/seat/mo, enterprise custom; missing: No proof an eval can fail — no negative controls or mutation-testing
- **Braintrust** — strengths: Best-in-class eval DX, scoring/experiment tracking, enterprise traction; weaknesses: Run/track layer; eval quality is the user's problem; no meta-eval; pricing: Free tier; usage-based; enterprise custom; missing: No auto-authoring of rigorous suites; no mutation-testing to validate the eval itself
- **promptfoo** — strengths: OSS, dev-loved, easy CI integration, red-team add-ons; weaknesses: Config-driven, human-authored cases; assertion quality unverified; pricing: OSS free; enterprise tier; missing: Does not prove the eval discriminates — no negative-control generation
- **OpenAI Evals** — strengths: Native to OpenAI stack, free framework, public registry; weaknesses: Hand-authored YAML; OpenAI-centric; passive registry; pricing: Free framework (pay inference); missing: No automated authoring, no negative controls, no meta-eval validity check
- **Patronus AI / Galileo** — strengths: Managed eval + guardrails, hallucination metrics, enterprise GTM; weaknesses: Metric/guardrail framing, not provable eval discrimination; black-box scorers; pricing: Enterprise custom; missing: No mutation-testing / negative-control proof that the eval can detect the failure it claims to

## Blind-Spot Analysis (what every competitor misses)
- Every competitor evaluates the model but never evaluates the eval — none prove a suite can fail when the capability is broken
- All assume a competent human authored a discriminating test; none measure the eval's own discrimination power
- Treating green = correct, when a non-discriminating eval that always passes is the most dangerous failure mode
- No one ships a meta-eval layer that scores eval validity itself as the durable asset

**Unique capability.** An agent that auto-authors behavioral eval suites and then proves each one can fail — via mutation-testing and negative controls — so teams know their evals actually discriminate capability from noise.

**Jobs-to-be-done.** When I ship an LLM/agent feature, help me trust that my eval will actually catch it when the capability breaks — so green means safe, not just green.

**Wedge strategy.** Drop into one team's existing eval suite and generate negative-controls/mutations that expose which of their current evals can't fail — a sharp 'your evals don't discriminate' moment — then expand to auto-authoring and the meta-eval layer across all their capabilities.

## Compounding Moats
- Meta-eval scorecard — provable discrimination (passes-correct/fails-broken) as the trust primitive — 10/10
- Compounding mutant/control bank fed by every escaped bug (data flywheel) — 9/10
- Capability-to-mutant taxonomy: a library of failure modes per capability rivals can't cold-start — 8/10
- Reproducible, independently re-runnable scorecards become the citable standard buyers ask vendors for — 8/10
- Switching cost: customer regression history + custom controls live in our suite format — 7/10

## Self-Evolving Strategy
- **Daily:** Re-run meta-eval kill-rate across all live suites; auto-quarantine any suite whose mutant kill-rate or correct-pass rate regressed; ingest new escaped-bug incidents into the mutant bank queue
- **Weekly:** Mine recent failures to synthesize new planted mutants per capability; propose new behavioral test cases for under-covered failure modes and gate them through the meta-eval before merge
- **Monthly:** Refresh the capability-to-mutant taxonomy from aggregate flywheel data; retire redundant controls; recalibrate discrimination thresholds against observed escape rate
- **Quarterly:** Expand to adjacent capability domains where the mutant taxonomy generalizes; publish anonymized discrimination benchmarks to set the market standard
- **Eventually:** The agent proposes, plants, verifies, and ships controls autonomously, with humans only adjudicating novel failure classes the meta-eval flags as out-of-distribution

**Data flywheel.** Every eval run, planted mutant, reference-correct impl, and especially every escaped bug is captured as a labeled (capability, failure-mode, discrimination-outcome) datum. Escaped bugs become new controls, which raise kill-rate and tighten the suite; the growing mutant/control bank and capability taxonomy make each new suite faster to author and harder to fool, compounding discrimination power competitors can't replicate without the same incident history.

**Agent architecture.**
- product: Suite-author agent (capability spec -> behavioral tests), Mutant-smith agent (synthesizes planted-broken variants), Meta-eval verifier agent (gates suites on kill-rate/correct-pass), Flywheel-intake agent (escaped bug -> new control)
- ops: Runner/orchestration agent (reproducible scorecards across endpoints), Quarantine agent (auto-pulls regressed suites), Taxonomy-curator agent (maintains capability->failure-mode library)
- support: Triage agent that converts customer-reported misses into intake tickets credited to the flywheel
- sales: Discrimination-report agent that generates the kill-rate scorecard a prospect can verify on their own model

**AI-native opportunities.**
- Mutant synthesis (planting realistic capability-degraded variants) becomes fully autonomous
- Escaped-bug-to-control conversion runs without human authoring
- Discrimination-threshold calibration self-tunes against observed escape rates
- Suite authoring from a capability spec becomes one-shot autonomous, human only approves scope
- Taxonomy curation and redundant-control retirement run unattended

**Experimentation framework.** Treat kill-rate and false-fail rate as the objective. Continuously A/B candidate mutants and test cases against held-out reference impls: a candidate control is admitted only if it raises mutant kill-rate without introducing correct-impl false-fails, measured on a frozen meta-eval holdout. The loop auto-generates mutant variants, scores marginal discrimination lift, keeps winners, retires zero-lift controls, and recalibrates thresholds — every change gated by the same passes-correct/fails-broken invariant the product sells.

## Business Model
- hybrid — 9/10
- usage — 8/10
- subscription — 7/10
- seat — 6/10
- outcome — 5/10

## Pricing
| Tier | Ideal customer | Price | Expansion |
|---|---|---|---|
| Starter | Solo builders & small AI/agent teams running vibes-based evals in CI | $0 free / $49/mo | Land on one repo's CI; expand by capabilities tracked and eval runs/month |
| Pro | Funded AI product teams shipping agents weekly | $499/mo | Seats, eval-run volume, added repos and model targets |
| Growth | Scale-ups with multiple models/agents in production | $2,500/mo | Usage overages, additional orgs, premium model targets |
| Enterprise | Regulated/large orgs needing audit-grade proof AI works | $50k-$250k/yr | Seats, business units, regulatory modules |
| Unlimited | AI labs / platforms standardizing on evalsmith as the proof layer | Custom ($300k+/yr) | Platform OEM, revenue share, embedded in their CI/CD |

**First-time buyer offers.**
- Founder pricing: 50% off Pro for life for the first 100 teams
- Free CI gate forever for open-source repos (logo + leaderboard)
- 30-day pilot: we auto-author your top-5 capability suites with negative controls, free
- Prove-it guarantee: if our negative controls don't catch a planted regression in your suite, the quarter is free
- Design-partner program: 10 teams co-author the negative-control library, locked Growth pricing

**Positioning.** Instead of *Yet another eval framework / LLM-judge prompt you write by hand* → **The CI gate that proves your AI works — negative controls and mutation testing for evals**

## Top 5 Names (judge-weighted)
| Weighted | Name |
|---|---|
| 48.3 | evalsmith |
| 39.5 | falsify |
| 37.3 | trustgate |
| 37.2 | killrate |
| 36.4 | negative-control |

**Taglines (top 10).**
- Prove it works.
- Negative controls for your AI evals.
- The CI gate that catches what vibes miss.
- Evals that can actually fail.
- If your eval can't fail, it can't pass.
- Mutation testing for AI behavior.
- Stop shipping on vibes.
- Auto-authored evals with controls that bite.
- Make your AI prove it — every PR.
- From vibes to verdicts.

## Landing Page
- **Hero:** Prove your AI works — on every PR.
- **Subhead:** evalsmith auto-authors rigorous behavioral eval suites with negative controls and mutation testing, then gates your CI so regressions can't ship.
- **CTA:** Add the CI gate — free for OSS
- **Benefits:** Negative controls expose evals that pass for the wrong reason, Mutation testing proves your suite can actually fail, Auto-authored suites — no hand-written LLM-judge prompts, PR-blocking gate stops capability regressions before merge, Drift & contamination alerts when models or data shift

**Messaging (top).**
- Vibes-based evals pass even when your model is broken — evalsmith makes them able to fail.
- Negative controls and mutation testing: borrowed from science and software testing, applied to AI behavior.
- A green eval means nothing if it can't go red. We prove yours can.
- Ship agents on proof, not vibes — gate every PR.
- Your eval suite is itself untested. evalsmith tests the test.

**Ad angles.**
- google: AI Eval CI Gate | Prove It Works
- linkedin: Your eval suite passes even when the model breaks. Here's why — and the fix.
- meta: Green evals that can't go red are lying to you.
- reddit: We built negative-control + mutation testing for LLM evals because our 'passing' suite missed a real regression. Free for OSS.
- x: Your eval is green. Can it ever go red? If not, it's measuring vibes.
- youtube: Watch a 'passing' eval suite miss a planted regression — then watch evalsmith catch it.
- email: Subject: Your eval suite has never failed (that's the problem). How negative controls catch the regressions vibes-based evals miss — free CI gate for your repo.

## Go-To-Market (ranked)
- **PLG** (9/10) — Self-serve GitHub Action + free OSS tier creates bottom-up adoption with near-zero friction
- **community** (8/10) — AI/agent eval discourse rewards a rigorous negative-control narrative and public leaderboards
- **founder-led** (8/10) — Early design partners and the negative-control library are best co-built founder-to-founder
- **partners** (7/10) — GitHub Marketplace, model vendors, and agent frameworks distribute the gate as a standard proof layer
- **sales** (6/10) — Needed only for Enterprise/regulated audit-grade deals; lands after PLG proves value

## Growth Loops
- **acquisition:** Free OSS CI gate posts a status check + leaderboard badge on public PRs, exposing every contributor and viewer to evalsmith
- **usage:** More capabilities tracked -> more eval runs -> more regressions caught -> deeper CI dependence -> seat and volume expansion
- **content:** Each caught regression becomes a shareable 'your eval was lying' case study fueling inbound
- **learning:** Every eval run and planted-regression result improves the negative-control and mutation libraries, raising catch-rate for all customers
- **agent:** Coding/agent CI bots call evalsmith's gate API automatically, embedding it in autonomous ship pipelines

## Risks & Mitigations
- [competition] Eval framework incumbents (LangSmith, Braintrust, OpenAI evals) add negative-control/mutation features → Win the rigor narrative + library moat; be the CI-gate proof layer that integrates atop any framework rather than competing as another runner
- [market] Teams stay content with vibes-based evals; rigor seen as nice-to-have → Lead with caught-regression proof and a prove-it guarantee; tie gate to shipping confidence and audit pressure
- [technical] Auto-authored evals are noisy/flaky or negative controls misfire, eroding trust → Mutation-testing self-validation, flake detection, human-in-the-loop review for early suites, calibrated confidence on each gate
- [execution] Eval-gen inference cost erodes margins at high run volume → Cache + distill eval-gen, tier usage pools, route routine runs to cheaper models
- [legal] Customer data / proprietary model behavior exposure during eval-gen → VPC/self-host eval-gen, no-training guarantee, data residency, SOC2 and audit trails

## Kill Criteria
- Under 50 active gated repos and <10 paying teams by D90 despite free OSS distribution
- Negative-control catch-rate on planted regressions <70% — core claim unproven
- >15% sustained gate flake/false-block rate eroding CI trust
- CAC payback >18 months with net retention <100% at the $1M ARR mark
- An incumbent ships equivalent negative-control gating and our catch-rate isn't differentiated

## Founder Leverage (founder vs. agent)
- Co-build negative-control library and rigor narrative with elite design-partner agent teams — **founder**
- Auto-author eval suites, run mutation testing, generate caught-regression case studies — **agent**
- Operate the GitHub Action CI gate and post PR status checks at scale — **agent**
- Close first Enterprise/regulated audit-grade deals — **founder**
- Continuously expand negative-control + mutation libraries from aggregated run data — **agent**

## PRFAQ (Amazon-style)
**Press release.**
SAN FRANCISCO — Today evalsmith launched the first CI gate that proves AI capabilities actually work. Most AI and agent teams rely on hand-written, vibes-based eval suites that pass even when the model is broken — because they lack negative controls and have never been proven able to fail. evalsmith auto-authors rigorous behavioral eval suites with built-in negative controls, runs mutation testing to verify each suite can detect regressions, and ships as a GitHub Action that blocks any PR which breaks a capability. Early design partners caught silent agent regressions their previous evals passed clean. 'A green eval is worthless if it can never go red,' said the founder. evalsmith is free forever for open-source repos, with founder pricing for the first 100 teams.

**FAQ.**
- **Q:** Who is this for?  **A:** AI and agent teams shipping capabilities into production who rely on vibes-based evals and want CI-gated proof that things work.
- **Q:** How does it integrate?  **A:** Drop in the GitHub Action; point it at your capabilities or existing suites. It augments them with negative controls and a mutation-testing sensitivity score, then posts a PR status check.
- **Q:** Why negative controls and mutation testing?  **A:** They are the only way to prove an eval can actually fail — and therefore that passing means something.

## Success Metrics
- **d30:** 200+ OSS repos install the gate; 25 paying teams; first publicized caught-regression case study
- **d90:** $25k MRR; 1,000+ repos gated; 10 design partners co-building the negative-control library; <5% gate flake rate
- **y1:** $1M ARR; 100+ paying teams; GitHub Marketplace top eval app; published mutation-testing benchmark for evals
- **y3:** $15M ARR; standard proof layer for agent teams; multi-CI + self-host; first Enterprise/regulated logos
- **y10:** Default 'proof-it-works' gate across the AI industry; eval rigor standard embedded in major model/agent platforms

## Exit Opportunities
- Acquirers: GitHub/Microsoft, Datadog, OpenAI, Anthropic, GitLab, Braintrust, Hugging Face
- IPO path: DevTools/observability SaaS path: become the testing/proof standard for AI, then IPO on durable ARR + net-retention
- Platform: From eval CI gate to full AI quality platform: monitoring, red-teaming, safety controls, and runtime guardrails sharing the negative-control library
- OSS: Open-source the CI gate runner and negative-control spec to drive adoption; monetize hosted eval-gen, registry, scale, and audit/compliance

## Expansion Map
- Y1: Land on GitHub CI gate for AI capabilities; OSS + Pro/Growth self-serve
- Y3: Org-wide eval registry, multi-model/vendor matrix, self-host, Enterprise audit-grade proof
- Y5: Full AI quality & safety platform (eval + red-team + runtime guardrails) as the industry proof layer

---
*Generated by `asiloop new --startup` — a 5-judge panel (Founder/Customer/Investor/Product/ASI). The One Thing page becomes the repo's VISION and the top-5 MVP features become its milestone ladder; a Kill verdict blocks enrollment.*