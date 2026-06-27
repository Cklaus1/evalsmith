# Subject protocol — json_extractor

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

## Capability: extract whitelisted fields from a noisy record

**Input** (one JSON line on stdin):

```json
{"record": { ...arbitrary noisy JSON object... }, "fields": ["field1", "field2"]}
```

**Output** (one JSON line on stdout):

```json
{"result": {"field1": <value or null>, "field2": <value or null>}}
```

### Rules

1. `result` contains **exactly** the keys listed in `fields` (the whitelist) —
   no extra keys from `record`, even if `record` has more fields.
2. For each field in `fields`:
   - if the field is a key of `record`, copy its value **verbatim** (no type
     coercion, no case-folding);
   - otherwise the value is `null`.
3. Field order does not matter (output is canonicalized by the runner).
4. `fields` may be empty → `result` is `{}` (an empty object, **not** null).
5. `record` may be empty or `fields` may reference absent keys → all `null`.
6. Duplicate fields in `fields` collapse to a single key.
7. The subject must not crash on empty/edge inputs; it always emits one JSON
   line and exits 0.
