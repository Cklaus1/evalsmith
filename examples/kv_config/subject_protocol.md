# Subject protocol — kv_config

A **subject** (reference or mutant) is invoked as:

```
<python> <subject_path>
```

where `<python>` is the pinned interpreter (`sys.executable`), **not** ambient
`python` on `PATH`. The sandbox scrubs the environment (`PATH=""`,
`PYTHONHASHSEED=0`, `LC_ALL=C`, `PYTHONDONTWRITEBYTECODE=1`) and runs the
subject in a fresh temp cwd.

## I/O contract

- Read **exactly one** line of JSON from **stdin**.
- Write **exactly one** line of JSON to **stdout**.
- Exit **0** on success.

Note the I/O *shape* is deliberately different from `json_extractor`: the
capability operates on a **raw text blob** (line-oriented lexing), not a
structured JSON record — the JSON envelope only carries that opaque text.

## Capability: parse a key=value config blob

**Input** (one JSON line on stdin):

```json
{"text": "host=localhost\nport=8080\n# a comment\ndebug=true\n"}
```

`text` is the **raw config source** as a single string (newline-separated).

**Output** (one JSON line on stdout):

```json
{"config": {"host": "localhost", "port": 8080, "debug": true}}
```

### Rules

1. Split `text` on `\n` into lines. A line is processed independently.
2. Strip a `#`-comment: everything from the first `#` to end-of-line is
   discarded. A line that is empty (or only a comment / only whitespace)
   after stripping is **skipped** entirely.
3. A kept line MUST contain a `=`. Split on the **first** `=` into key / value.
   - The key is `.strip()`-ed of surrounding whitespace.
   - The value is `.strip()`-ed of surrounding whitespace.
4. **Scalar coercion** of the (trimmed) value, in this exact precedence:
   - `true` / `false` (exact, case-sensitive) → JSON boolean `true` / `false`;
   - an integer literal (optional leading `-`, all digits) → JSON integer;
   - a float literal (parses via `float()` and contains `.`, `e`, or `E`) →
     JSON number;
   - otherwise → the trimmed **string** verbatim (no quote stripping).
5. An **empty** value (e.g. `key=`) coerces to the empty string `""`.
6. Duplicate keys: the **last** assignment in source order wins.
7. Key order in the output object does not matter (the runner canonicalizes).
8. The subject must not crash on blank/comment-only/edge inputs; it always
   emits one JSON line (`{"config": {...}}`) and exits 0.
