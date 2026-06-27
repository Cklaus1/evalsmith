# evalsmith

An agent that auto-authors behavioral eval suites and then proves each one can fail — via mutation-testing and negative controls — so teams know their evals actually discriminate capability from noise.

Incubated with [asiloop](https://github.com/Cklaus1/asiloop) — see [VISION.md](VISION.md), [ROADMAP.md](ROADMAP.md), and the full spec in [docs/prd-evalsmith.md](docs/prd-evalsmith.md).

## What it does

`evalsmith` runs a behavioral eval **suite** against **reference** implementations
(known-good) and **planted mutants** (known-broken). It releases the suite only
when it kills ≥95% of mutants AND false-fails 0% of references, and emits an
integrity-tagged **scorecard** a teammate can verify without reading the eval
test source.

## Quickstart

The block below installs `evalsmith` from a checkout of this repo and runs the
four-command user journey on the shipped `json_extractor` example, ending in a
verified scorecard. `$EVALSMITH_REPO` defaults to the current directory.

```bash quickstart
set -euo pipefail
EVALSMITH_REPO="${EVALSMITH_REPO:-$(pwd)}"

# 1. Install evalsmith (editable) from the repo checkout.
python -m pip install -e "$EVALSMITH_REPO" >/dev/null

# 2. Score the example capability suite (builds + meta-evals + gates + writes scorecard).
evalsmith score --root "$EVALSMITH_REPO/examples/json_extractor" --out scorecard.json

# 3. Read the kill-rate / discrimination report.
evalsmith report --scorecard scorecard.json

# 4. A teammate verifies the scorecard WITHOUT reading the eval tests.
evalsmith verify --scorecard scorecard.json && echo OK
```

A successful run prints a `kill_rate` line, a `RELEASED` decision, and finally
`OK` once verification passes.

## CLI

```
evalsmith build   --root <dir> [--out scorecard.json]   # validate/assemble suite (no scoring)
evalsmith score   --root <dir> [--out scorecard.json]   # build + meta-eval + gate + write scorecard
evalsmith verify  --scorecard <path>                     # recompute & verify integrity (reads only scorecard)
evalsmith report  --scorecard <path>                     # pretty-print kill-rate + discrimination table
```

Exit codes: `0` success / RELEASED / verified · `1` BLOCKED / integrity mismatch ·
`2` validation error (no scorecard written) · `3` internal error.
