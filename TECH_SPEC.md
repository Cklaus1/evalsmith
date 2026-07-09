# evalsmith — TECH SPEC (MVP)

**Status:** implementation-ready · **Audience:** an implementer who builds STRICTLY against this doc · **Domain:** behavioral eval suites for AI capabilities, with planted-mutant kill-rate discrimination and a verifiable scorecard.

---

## §0 Requirement → Section → Acceptance-Check Index

A gate MUST verify every row below is satisfied. Each acceptance check names a concrete artifact (test id, file, or command) the implementer cannot skip. A requirement is "met" only when its named test exists, runs in CI, and passes.

| # | Mandatory requirement | Spec section | Acceptance check (must exist & pass) |
|---|---|---|---|
| A1 | Real user journey through the actual CLI + end-to-end smoke test driving that CLI as a user would | §6 (CLI contract), §8 BO-9, §9 `test_smoke_user_journey` | `tests/e2e/test_smoke.py::test_smoke_user_journey` runs the documented 4-command journey via subprocess against the installed `evalsmith` entrypoint and asserts a released scorecard is produced |
| A2 | Real shipped artifacts (example capability suite, reference impls, planted mutants, config), not toy fixtures | §3 (data model), §7 (shipped artifacts), §8 BO-2 | `examples/json_extractor/` ships ≥1 capability, ≥2 references, ≥20 mutants, valid `evalsmith.toml`; `tests/test_examples_shipped.py::test_example_is_releasable` proves the shipped example reaches RELEASED |
| A3 | README quickstart whose commands are executed by a test | §7.4, §9 `test_readme_quickstart` | `tests/e2e/test_readme.py::test_readme_quickstart` extracts fenced ` ```bash ` blocks tagged `quickstart` from `README.md` and executes them in order in a clean tmpdir; all exit 0 |
| A4 | Hermetic, isolated, reproducible execution (no ambient PATH/global state; deterministic output across runs) | §5.4 (sandbox), §10 INV-7..INV-9, §9 `test_determinism` | `tests/test_determinism.py::test_byte_identical_runs` runs the same suite twice and asserts byte-identical scorecard payloads (modulo a single allow-listed `wall_time_ms` field) |
| A5 | Integrity/robustness: validate inputs, fail closed, bind trust claims | §3.5 (integrity tag), §5.5 (validation), §10 INV-1..INV-6, §9 `test_integrity` + `test_fail_closed` | `tests/test_integrity.py` proves: (a) tampering with any scored field fails verification; (b) malformed/missing inputs exit non-zero with no scorecard written |

Supporting coverage required by the brief (also gated):

| # | Requirement | Section | Acceptance check |
|---|---|---|---|
| B1 | Kill-rate ≥95% AND false-fail ==0% release rule, with kill-rate report | §4.2, §4.3 | `tests/test_release_gate.py::test_release_thresholds` |
| B2 | Verifiable scorecard w/ per-mutant/per-reference/per-test discrimination, verifiable without reading test code | §3.4, §4.4, §6 `verify` | `tests/test_scorecard.py::test_consumer_verify_no_test_source` |
| B3 | Adversarial/negative tests proving the system can FAIL (red on broken impls) | §9.3 | `tests/test_adversarial.py` (5 named cases) |
| B4 | Non-goals enforced: never trains/calls a model; no mutant auto-gen; no PKI | §1.2, §10 INV-10 | `tests/test_nongoals.py::test_no_network_no_model_imports` |

---

## §1 Overview & Scope

### 1.1 What evalsmith does
`evalsmith` is a CLI an AI/agent team runs in CI. Given a **capability** (a named behavior an AI artifact is supposed to exhibit) plus a set of **reference implementations** (known-good) and **planted mutants** (known-broken variants), it:

1. **Authors / assembles** a behavioral eval suite (a set of deterministic test cases) for the capability.
2. **Meta-evaluates** the suite by running it against references and mutants.
3. **Releases** the suite only when it kills ≥95% of planted mutants AND false-fails 0% of references.
4. **Emits an integrity-tagged scorecard** that a teammate can verify (cryptographic content hash + Merkle-style per-test binding) without reading the eval test source.

The product proves the eval discriminates: a released suite goes **red on broken implementations** and **green on correct ones**. This is mutation-testing applied to the eval itself.

### 1.2 Non-goals (enforced, see INV-10)
- **Never trains or calls a model.** evalsmith is eval-only. No network calls, no model SDK imports at runtime. Capability behavior is exercised by running the **subject implementation** (a local executable/function the suite drives), not by prompting an LLM.
- **No auto-generation of mutants in the MVP.** Mutants are supplied as shipped artifacts. (A future milestone may generate them; out of scope here.)
- **No PKI / key identity.** Integrity is content-addressed (hashing), not signed with asymmetric keys. The scorecard binds *what was scored*; it does not assert *who* produced it.

### 1.3 In scope (MVP milestones, build in order)
- **M1 — Kill-rate discrimination guarantee:** release only when kill-rate ≥95% AND false-fail ==0%, with a kill-rate report.
- **M2 — Meta-eval scorecard:** verifiable, integrity-tagged scorecard with per-mutant / per-reference / per-test discrimination, verifiable without reading test code.

---

## §2 Architecture & Modules

### 2.1 Tech baseline (fixed — do not deviate)
- **Language:** Python 3.11 (only stdlib + the two deps below; this keeps execution hermetic).
- **Dependencies (pinned, the ONLY allowed third-party deps):** `tomli>=2.0` (TOML parse on 3.11; if 3.11.x `tomllib` is available it MUST be preferred and `tomli` used only as fallback), `pytest>=8.0` (test runner only, never imported by `evalsmith/` runtime). No other deps. Hashing uses stdlib `hashlib`. JSON uses stdlib `json`.
- **Entry point:** console script `evalsmith` → `evalsmith.cli:main`.
- **Determinism:** all dict serialization uses `json.dumps(..., sort_keys=True, separators=(",", ":"))`. No `set` ordering, no `dict` insertion-order reliance in outputs, no timestamps in hashed payloads (wall time lives outside the hashed region — see §3.4).

### 2.2 File tree (single-responsibility modules)
```
evalsmith/
  __init__.py            # version string only
  cli.py                 # arg parsing, command dispatch, exit codes (NO business logic)
  config.py              # load + validate evalsmith.toml -> Config (fail-closed)
  model.py               # dataclasses: Capability, TestCase, Reference, Mutant, Suite, Scorecard
  loader.py              # load capability/suite/references/mutants from disk into model objects
  sandbox.py             # hermetic subprocess execution of a subject impl (A4)
  runner.py              # run a Suite against a subject -> TestOutcome[]; pure orchestration
  metaeval.py            # run suite vs references+mutants -> DiscriminationReport (M1 core)
  gate.py                # apply release thresholds -> ReleaseDecision (kill>=95 & ff==0)
  scorecard.py           # build + serialize + integrity-tag + verify scorecard (M2 core)
  hashing.py             # canonical_json(), content_hash(), merkle_root() (no PKI)
  errors.py              # typed exceptions; all fail-closed paths raise these
examples/
  json_extractor/        # SHIPPED real artifact (A2)
    evalsmith.toml
    capability.json
    suite/               # the eval test cases (data, not code)
      cases.jsonl
    references/
      ref_good_a.py
      ref_good_b.py
    mutants/
      m001_drop_field.py ... m020_*.py   # >=20 planted mutants
    subject_protocol.md  # how a subject impl is invoked (the contract)
README.md                # quickstart (A3), with ```bash quickstart fenced blocks
pyproject.toml           # console_script entrypoint, pinned deps
tests/
  test_config.py
  test_loader.py
  test_runner.py
  test_metaeval.py
  test_release_gate.py
  test_scorecard.py
  test_integrity.py
  test_determinism.py
  test_examples_shipped.py
  test_nongoals.py
  test_adversarial.py
  e2e/
    test_smoke.py
    test_readme.py
```

### 2.3 Dependency graph (acyclic; arrows = "imports / depends on")
```
cli -> config, loader, metaeval, gate, scorecard, errors
config -> errors
loader -> model, config, errors
runner -> sandbox, model, errors
metaeval -> runner, model, errors
gate -> model, errors
scorecard -> hashing, model, errors
hashing -> (stdlib only)
sandbox -> (stdlib only)
model -> (stdlib only)
errors -> (stdlib only)
```
**Invariant:** `evalsmith/` MUST NOT import `pytest`, any network library, or any model/LLM SDK (enforced by `test_nongoals.py`, INV-10). No module may import `cli` (no cycles).

---

## §3 Data Model

All persisted/serialized objects are JSON-canonicalizable via `hashing.canonical_json` (sort_keys, compact separators, UTF-8, `ensure_ascii=False`). Dataclasses live in `model.py`.

### 3.1 Capability
```
Capability:
  id: str            # slug, ^[a-z0-9_]+$
  title: str
  description: str
  version: str       # semver-ish "MAJOR.MINOR.PATCH"
```
File: `capability.json`.

### 3.2 TestCase (the eval unit)
A test case is **data**, not code. It feeds input to a subject and asserts on output.
```
TestCase:
  id: str            # ^[a-z0-9_]+$, unique within suite
  input: JSON        # passed to subject on stdin as a single JSON line
  assertion:         # declarative; evaluated by runner, no eval()/exec()
    kind: enum {"equals","contains_keys","jsonpath_equals","regex_match","exit_zero"}
    target: str|JSON # interpretation depends on kind
  weight: int >= 1   # default 1; used for weighted discrimination (optional reporting)
```
Suite test cases are stored as JSONL in `suite/cases.jsonl` (one TestCase per line). Assertions are a **closed enum** — no arbitrary code in suites (INV-2, fail-closed on unknown kind).

### 3.3 Reference & Mutant (subjects)
```
Subject (Reference | Mutant):
  id: str            # ^[a-z0-9_]+$
  kind: enum {"reference","mutant"}
  path: str          # relative path to an executable subject (a .py run via the pinned interpreter)
  expected: enum {"pass_all","fail_some"}   # reference => pass_all; mutant => fail_some
  mutation_note: str?  # mutants only: human description of what was broken
```
A **subject** is invoked per the **subject protocol** (§5.1): it reads one JSON line from stdin, writes one JSON line to stdout, exits 0. References MUST pass every test; mutants MUST fail ≥1 test to be "killed."

### 3.4 Scorecard (the verifiable output)
```
Scorecard:
  schema_version: "evalsmith/1"
  capability_id: str
  suite_hash: str                 # content_hash of canonical suite (cases.jsonl)
  config_hash: str
  references: [ SubjectResult ]    # per-reference
  mutants:    [ SubjectResult ]    # per-mutant
  per_test:   [ TestDiscrimination ]
  totals:
    references_total: int
    references_failfree: int       # references that passed all -> false_fail = total - failfree
    mutants_total: int
    mutants_killed: int
    kill_rate: float               # mutants_killed / mutants_total, 6-dp rounded
    false_fail_rate: float         # (references_total - references_failfree)/references_total
  coverage:                        # statistical-honesty block (HASHED — bound by integrity)
    bank_size: int                 # N = planted mutants assessed (== mutants_total)
    granularity: float             # 1/N, 6-dp — kill-rate resolution (one mutant flipping)
    basis: str                     # point-estimate disclaimer (not a confidence interval)
  decision: enum {"RELEASED","BLOCKED"}
  decision_reasons: [str]
  integrity:                       # see §3.5 — OUTSIDE the hashed body? NO: integrity covers body
    payload_hash: str              # content_hash of everything above except `integrity`
    merkle_root: str               # root over per-subject + per-test leaf hashes
    algo: "sha256"
  meta:                            # NON-hashed, informational only
    wall_time_ms: int
    evalsmith_version: str
```
- `SubjectResult { id, kind, expected, observed: "pass_all"|"fail_some", killed: bool|null, per_test_pass: {test_id: bool}, leaf_hash }`.
  - For references: `killed = null`; for mutants: `killed = (observed == "fail_some")`.
- `TestDiscrimination { test_id, kills_mutants: [mutant_id...], references_failed: [ref_id...], discriminating: bool }` where `discriminating = (len(kills_mutants) > 0 and len(references_failed) == 0)`.
- **Verifiability without test code:** a consumer recomputes `payload_hash` and `merkle_root` from the scorecard JSON alone (§4.4). They never need `cases.jsonl` source to verify the *integrity* of the claims; they only need the suite source if they want to re-run, not to trust the binding.

### 3.5 Integrity tag (no PKI — A5)
- `payload_hash = sha256(canonical_json(scorecard_without_integrity_and_meta))`.
- `merkle_root` = ordered Merkle root of leaf hashes: each `SubjectResult.leaf_hash` (sorted by `id`) followed by each `TestDiscrimination` leaf (sorted by `test_id`). Leaf hash = `sha256(canonical_json(leaf))`. Internal node = `sha256(left || right)` over hex digests concatenated; odd node duplicated (standard).
- Verification (`evalsmith verify`) recomputes both and compares. Any single-bit change to a scored field flips `payload_hash` → verification fails closed (INV-1).
- `meta` (wall_time_ms) is explicitly excluded from hashing so runs are reproducible (A4 / INV-8).

---

## §4 Core Logic

### 4.1 Run a suite against one subject (`runner.run_suite(suite, subject) -> SubjectResult`)
For each `TestCase` in suite order:
1. Invoke subject in the sandbox (§5.4) with `input` as one JSON line on stdin; capture stdout, exit code, with a wall-clock timeout (`config.timeout_s`, default 10).
2. Evaluate `assertion` against (stdout JSON, exit code) per `kind`. On subject crash / timeout / non-JSON stdout when JSON is required → test result = **fail** (NOT error-abort) — a broken subject failing is the *expected* signal.
3. Record `per_test_pass[test_id] = bool`.
`observed = "pass_all" if all true else "fail_some"`. Compute `leaf_hash`.

### 4.2 Meta-eval (`metaeval.run(suite, references, mutants) -> DiscriminationReport`)
- Run suite against every reference and every mutant (§4.1).
- `references_failfree` = count of references with `observed == "pass_all"`.
- `mutants_killed` = count of mutants with `observed == "fail_some"`.
- `kill_rate = mutants_killed / mutants_total` (define 0 mutants → kill_rate = 0.0 and BLOCK; you cannot prove discrimination with zero mutants — INV-5).
- `false_fail_rate = (references_total - references_failfree) / references_total` (0 references → BLOCK, INV-5).
- Build `per_test` discrimination (§3.4).
- **Kill-rate report** (M1 deliverable): human-readable table printed to stdout AND embedded in scorecard totals (`kill_rate`, `false_fail_rate`, killed mutant ids, surviving mutant ids).

### 4.3 Release gate (`gate.decide(report, config) -> ReleaseDecision`)
```
RELEASED iff kill_rate >= 0.95 AND false_fail_rate == 0.0 AND mutants_total > 0 AND references_total > 0
otherwise BLOCKED with decision_reasons enumerating each failed condition.
```
Thresholds are constants (`KILL_RATE_MIN = 0.95`, `FALSE_FAIL_MAX = 0.0`) overridable in config but NEVER above-loosened silently: config may make them *stricter* only; a config attempting to lower `KILL_RATE_MIN` below 0.95 is a fail-closed config error (INV-4). Float compare uses `>=` on rounded(6) values.

### 4.4 Scorecard build + verify (`scorecard.build(...)`, `scorecard.verify(path) -> bool`)
- `build`: assemble §3.4 structure, compute leaf hashes, merkle root, payload hash, write `scorecard.json` atomically (write tmp, fsync, rename).
- `verify`: load JSON; recompute `payload_hash` over body-minus-integrity-minus-meta and `merkle_root` over leaves; compare to stored; also recompute each leaf, re-derive `decision` from `totals` via the gate, and re-derive the `coverage` block (`bank_size == mutants_total`, `granularity == 1/bank_size`) and confirm both match the stored values. Returns True only if ALL match. Verification reads ONLY the scorecard file — never the suite/test source (B2).

---

## §5 Execution, Sandbox & Validation

### 5.1 Subject protocol (the contract every reference/mutant obeys)
- Invoked as `<python> <subject_path>` (the pinned interpreter from `sys.executable`, NOT ambient `python` on PATH — A4).
- Reads exactly one line of JSON from stdin. Writes exactly one line of JSON to stdout. Exit 0 on success.
- No filesystem writes outside cwd tmpdir; no network (enforced by sandbox env, §5.4).
- Documented in `examples/json_extractor/subject_protocol.md` and §7.

### 5.2 Hermetic execution (A4)
- Subjects run with `subprocess.run([sys.executable, path], ...)` — interpreter resolved from `sys.executable`, never from `$PATH`.
- Environment is **scrubbed**: pass `env={"PYTHONHASHSEED":"0","PATH":"","LC_ALL":"C","PYTHONDONTWRITEBYTECODE":"1"}` plus a minimal allowlist (no inherited env). `cwd` = a fresh `tempfile.mkdtemp()` per subject, removed after.
- `PYTHONHASHSEED=0` guarantees deterministic dict/set hashing inside subjects. Timeout enforced; on timeout the subject result is `fail` and the process is killed.

### 5.3 Determinism guarantees (A4 / INV-7..9)
- All collections serialized with `sort_keys=True`. Subjects iterated in id-sorted order. No timestamps inside hashed payload. `wall_time_ms` is the ONLY non-deterministic field and lives in `meta` (excluded from hashing). `test_determinism.py` asserts two runs produce byte-identical `payload_hash`, `merkle_root`, and full body-minus-meta.

### 5.4 Sandbox module API
```
sandbox.invoke(interpreter, script_path, stdin_line: str, timeout_s: int) -> Invocation
Invocation { stdout: str, exit_code: int, timed_out: bool, crashed: bool }
```
Pure: no global state, takes interpreter explicitly. Raises only on usage errors (missing script), never on subject failure.

### 5.5 Input validation & fail-closed (A5)
`config.load` and `loader.load_*` MUST reject and exit non-zero (no partial scorecard written) when:
- `evalsmith.toml` missing required keys or has wrong types → `ConfigError`.
- `cases.jsonl` has a malformed line, duplicate test id, or unknown `assertion.kind` → `SuiteError`.
- a reference/mutant `path` does not exist or escapes the example root (path traversal) → `LoaderError`.
- `expected` mismatches `kind` (e.g., a reference marked `fail_some`) → `LoaderError`.
- zero references or zero mutants → handled at gate as BLOCK (INV-5) with explicit reason.
All errors print a single diagnostic line to stderr and set exit code per §6.3. **No scorecard file is created on any validation failure** (INV-6).

---

## §6 Interface — CLI / API Contract

### 6.1 Commands
```
evalsmith build   --root <dir> [--out scorecard.json]   # author/assemble suite from artifacts (no scoring)
evalsmith score   --root <dir> [--out scorecard.json]   # build + meta-eval + gate + write scorecard
evalsmith verify  --scorecard <path>                     # recompute & verify integrity; reads ONLY scorecard
evalsmith report  --scorecard <path>                     # pretty-print kill-rate + discrimination table
```
- `--root` points at a directory containing `evalsmith.toml` (+ capability/suite/references/mutants per config).
- `score` is the primary command (the gate). `build` produces/validates the suite artifact only.
- All commands accept `--json` to emit machine-readable status to stdout; default is human-readable.

### 6.2 `score` behavior (canonical)
1. Load + validate config and artifacts (fail-closed §5.5).
2. Meta-eval (§4.2). 3. Gate (§4.3). 4. Build + write scorecard (§4.4) **only if no validation error**. A BLOCKED suite still writes a scorecard (it is a valid, verifiable "BLOCKED" claim) — but exit code reflects the decision (§6.3).
5. Print kill-rate report. Print `RELEASED`/`BLOCKED` and reasons.

### 6.3 Exit codes (stable contract — tested)
| Code | Meaning |
|---|---|
| 0 | `score`: RELEASED. `verify`: integrity OK. `report`/`build`: success. |
| 1 | `score`: BLOCKED (valid run, thresholds not met). `verify`: integrity MISMATCH. |
| 2 | Validation / usage error (bad config, malformed suite, missing path, traversal) — no scorecard written. |
| 3 | Internal error (unexpected exception) — no scorecard written. |

### 6.4 User journey (A1 — the real path a user walks)
```bash
# 1. Look at the shipped example
evalsmith report --scorecard /dev/null   # (helptext path) — or just open example
# 2. Score the example capability suite
evalsmith score --root examples/json_extractor --out /tmp/sc.json
# 3. Read the kill-rate report
evalsmith report --scorecard /tmp/sc.json
# 4. A teammate verifies the scorecard WITHOUT reading the eval tests
evalsmith verify --scorecard /tmp/sc.json   # exit 0 == trustworthy
```
`test_smoke_user_journey` drives steps 2–4 via subprocess and asserts: step 2 → exit 0 + RELEASED + file exists; step 3 → kill_rate line present; step 4 → exit 0, and a tampered copy → exit 1.

---

## §7 Shipped Artifacts (A2)

### 7.1 `examples/json_extractor/` — a real capability
**Capability:** "Extract a flat set of fields from a noisy JSON record and emit a normalized record." Real enough to have non-trivial behavior (missing-field handling, type coercion, key whitelisting).

### 7.2 References (≥2, both must `pass_all`)
- `ref_good_a.py`, `ref_good_b.py` — two genuinely different correct implementations (one dict-comprehension based, one imperative) to prove the suite isn't overfit to one style.

### 7.3 Mutants (≥20, each must be killed)
Each mutant is a single, plausible behavioral defect, e.g.: drops a required field, off-by-one on list slice, wrong type coercion (int vs str), case-folds a key it shouldn't, returns null instead of empty object, swaps two fields, ignores whitelist, crashes on empty input, wrong exit code, emits non-JSON. ≥20 distinct files `m001_*`..`m0NN_*`, each with `mutation_note`. The suite MUST kill ≥95% (≥19/20).

### 7.4 README quickstart (A3)
`README.md` contains a section with fenced blocks tagged ` ```bash quickstart ` that, run top-to-bottom in a clean checkout, install the package and run the §6.4 journey, ending in `evalsmith verify ... && echo OK`. `test_readme_quickstart` extracts and executes them.

### 7.5 `evalsmith.toml` (real config)
```toml
[suite]
capability   = "capability.json"
cases        = "suite/cases.jsonl"
[subjects]
references_dir = "references"
mutants_dir    = "mutants"
[run]
timeout_s    = 10
[gate]
kill_rate_min   = 0.95     # may be raised, never lowered below 0.95 (INV-4)
false_fail_max  = 0.0
```

---

## §8 Build Order (small, independently-testable slices)

Each slice ships with its own passing test before the next begins.

- **BO-1 `hashing` + `model`:** canonical_json, content_hash, merkle_root; dataclasses. Test: `test_scorecard.py::test_canonical_and_merkle` (known vectors, order-independence).
- **BO-2 shipped artifacts skeleton + `config` + `loader`:** write the real example (§7) and load/validate it. Tests: `test_config.py`, `test_loader.py`, `test_examples_shipped.py::test_artifacts_present` (counts: ≥2 refs, ≥20 mutants, valid toml). **A2 lands here.**
- **BO-3 `sandbox`:** hermetic invoke with scrubbed env, timeout, `sys.executable`. Tests: `test_runner.py::test_sandbox_hermetic` (asserts `$PATH=""`, deterministic, timeout→timed_out). **A4 foundation.**
- **BO-4 `runner`:** assertion engine (closed enum), per-test pass map, broken-subject→fail (not abort). Tests: `test_runner.py` incl. crash/timeout/non-JSON → fail.
- **BO-5 `metaeval`:** references+mutants → DiscriminationReport, kill-rate & false-fail. Test: `test_metaeval.py`.
- **BO-6 `gate`:** thresholds, BLOCK on 0 refs/mutants, no-loosen rule. Test: `test_release_gate.py::test_release_thresholds` (≥95 pass; 94.9 block; any false-fail block; lowered-threshold config error). **B1 lands here.**
- **BO-7 `scorecard`:** build/write atomic + `verify`. Tests: `test_scorecard.py::test_consumer_verify_no_test_source`, `test_integrity.py` (tamper→fail). **A5 + B2 land here.**
- **BO-8 `cli`:** arg parse, dispatch, exit codes, `--json`. Test: `test_cli` exit-code matrix.
- **BO-9 e2e:** `test_smoke.py` (A1 journey), `test_readme.py` (A3), `test_determinism.py` (A4), `test_nongoals.py` (B4), `test_adversarial.py` (B3). **A1/A3 land here; A4 finalized.**

---

## §9 Test Plan

### 9.1 Unit (per BO slice above)
Listed inline in §8. Every module has a dedicated test file.

### 9.2 Mandatory acceptance tests (one per §0 row)
- `tests/e2e/test_smoke.py::test_smoke_user_journey` (A1)
- `tests/test_examples_shipped.py::test_example_is_releasable` + `::test_artifacts_present` (A2)
- `tests/e2e/test_readme.py::test_readme_quickstart` (A3)
- `tests/test_determinism.py::test_byte_identical_runs` (A4)
- `tests/test_integrity.py::test_tamper_fails` + `::test_fail_closed_no_scorecard` (A5)
- `tests/test_release_gate.py::test_release_thresholds` (B1)
- `tests/test_scorecard.py::test_consumer_verify_no_test_source` (B2)
- `tests/test_nongoals.py::test_no_network_no_model_imports` (B4)

### 9.3 Adversarial / negative — proving the thing can FAIL (B3)
`tests/test_adversarial.py` MUST include, each asserting the OPPOSITE of the happy path:
1. **`test_weak_suite_blocks`:** a suite with one trivial test that no mutant fails → kill_rate < 0.95 → BLOCKED, exit 1, scorecard says BLOCKED, surviving mutants listed.
2. **`test_false_failing_suite_blocks`:** a suite whose assertion is wrong so a correct reference fails → false_fail_rate > 0 → BLOCKED even if kill_rate is 100%.
3. **`test_killed_mutant_actually_red`:** for the shipped example, assert ≥1 specific mutant flips a specific test to red (per_test discrimination non-empty) — proves real red signal.
4. **`test_tampered_scorecard_rejected`:** flip one boolean in a released scorecard → `verify` exit 1.
5. **`test_malformed_inputs_fail_closed`:** duplicate test id / unknown assertion kind / path traversal / missing file → exit 2, NO scorecard written (assert file absent).

### 9.4 Determinism & non-goals
- `test_determinism.py`: run `score` twice, assert equal `payload_hash` & `merkle_root` & body-minus-meta.
- `test_nongoals.py`: (a) static — grep `evalsmith/*.py` for forbidden imports (`socket`, `requests`, `urllib.request`, `http`, `openai`, `anthropic`, any model SDK) → none at runtime; (b) runtime — run `score` with sockets monkey-blocked / under a no-network guard and assert it still succeeds (no network attempted).

### 9.5 CI wiring
A single `pytest` invocation runs everything hermetically. CI MUST pin `PYTHONHASHSEED=0`. No test reaches the network; no test depends on ambient tools beyond the pinned interpreter and deps.

---

## §10 Invariants (gate-checkable)

- **INV-1 (integrity binds claims, A5):** changing any scored field changes `payload_hash`; `verify` returns False. *Check:* `test_integrity.py::test_tamper_fails`.
- **INV-2 (no code in suites):** assertions are a closed enum; no `eval`/`exec`; unknown kind → fail-closed. *Check:* `test_loader.py::test_unknown_assertion_kind`.
- **INV-3 (broken subject → red, not crash):** subject crash/timeout/bad-output counts as test failure, never aborts the run. *Check:* `test_runner.py::test_crash_is_fail`.
- **INV-4 (no silent loosening):** config cannot lower thresholds below the floor (kill 0.95 / ff 0.0); attempt → ConfigError. *Check:* `test_release_gate.py::test_cannot_lower_threshold`.
- **INV-5 (no proof from emptiness):** zero references or zero mutants → BLOCKED. *Check:* `test_release_gate.py::test_empty_blocks`.
- **INV-6 (fail closed leaves no artifact, A5):** any validation error → exit 2 and NO scorecard file written. *Check:* `test_adversarial.py::test_malformed_inputs_fail_closed`.
- **INV-7 (deterministic serialization, A4):** all outputs sort_keys + compact; subject iteration id-sorted. *Check:* `test_determinism.py`.
- **INV-8 (time excluded from trust, A4):** only `meta.wall_time_ms` varies between runs; it is outside the hashed payload. *Check:* `test_determinism.py::test_byte_identical_runs` (allow-lists `wall_time_ms` only).
- **INV-9 (hermetic env, A4):** subjects run with scrubbed env (`PATH=""`), `sys.executable`, fresh tmp cwd. *Check:* `test_runner.py::test_sandbox_hermetic`.
- **INV-10 (non-goals, B4):** no model trained/called; no network; no mutant auto-gen; no PKI. *Check:* `test_nongoals.py::test_no_network_no_model_imports`.
- **INV-11 (verify needs no test source, B2):** `verify` opens only the scorecard file. *Check:* `test_scorecard.py::test_consumer_verify_no_test_source` (run in a dir where suite files are absent/renamed).
- **INV-12 (release rule, B1):** RELEASED ⟺ kill_rate ≥ 0.95 ∧ false_fail_rate == 0 ∧ refs>0 ∧ mutants>0. *Check:* `test_release_gate.py::test_release_thresholds`.

---

## §11 Done Definition (DONE-honesty gate)

The MVP is DONE only when, in one hermetic `pytest` run with `PYTHONHASHSEED=0`:
1. Every §0 and supporting acceptance test exists and passes.
2. The shipped `examples/json_extractor` reaches **RELEASED** (kill_rate ≥ 0.95, false_fail == 0).
3. `evalsmith verify` on that scorecard exits 0; a one-bit-tampered copy exits 1.
4. README quickstart commands execute green via `test_readme_quickstart`.
5. No runtime module imports pytest, network, or a model SDK.
6. Two consecutive `score` runs produce byte-identical scorecards modulo `meta.wall_time_ms`.

A claim of DONE that has not run the full `pytest` suite green is invalid.
