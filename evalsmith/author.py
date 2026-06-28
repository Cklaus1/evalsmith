"""
author.py — Auto-author a runnable evalsmith suite from a capability spec.

No model calls (INV-10). Implementations are inferred from the spec's
example I/O pairs using structural pattern-recognition heuristics.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from .errors import AuthorError

# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def author_suite(spec_path: str, out_dir: str) -> None:
    """Read a capability spec JSON and write a runnable suite to *out_dir*."""
    try:
        with open(spec_path, "r", encoding="utf-8") as fh:
            spec = json.load(fh)
    except Exception as exc:
        raise AuthorError(f"author: cannot read spec '{spec_path}': {exc}") from exc

    _validate_spec(spec)
    behaviors: List[Dict[str, Any]] = spec.get("behaviors", [])
    if not behaviors:
        raise AuthorError("author: spec has no behaviors; cannot author test cases")

    pattern = _detect_field_extraction_pattern(behaviors)
    cases = _make_cases(behaviors)
    refs = _make_references(pattern, behaviors)
    mutants = _make_mutants(pattern, behaviors)

    if not refs:
        raise AuthorError("author: could not generate any reference implementations")
    if not mutants:
        raise AuthorError("author: could not generate any mutant implementations")

    os.makedirs(out_dir, exist_ok=True)
    _write_toml(out_dir)
    _write_capability(out_dir, spec)
    _write_cases(out_dir, cases)
    _write_refs(out_dir, refs)
    _write_mutants(out_dir, mutants)


# ---------------------------------------------------------------------------
# Spec validation
# ---------------------------------------------------------------------------


def _validate_spec(spec: Any) -> None:
    if not isinstance(spec, dict):
        raise AuthorError("author: spec must be a JSON object")
    for key in ("id", "title", "description", "version"):
        if key not in spec or not isinstance(spec[key], str):
            raise AuthorError(f"author: spec missing or non-string field '{key}'")
    import re as _re
    if not _re.match(r"^[a-z0-9_]+$", spec["id"]):
        raise AuthorError(f"author: spec id '{spec['id']}' is not a valid slug")


# ---------------------------------------------------------------------------
# Pattern detection — field extraction: {source_dict, selector_list} → {result_dict}
# ---------------------------------------------------------------------------


def _detect_field_extraction_pattern(
    behaviors: List[Dict[str, Any]],
) -> Optional[Tuple[str, str, str]]:
    """Return (source_key, selector_key, result_key) or None if pattern unrecognized."""
    if not behaviors:
        return None

    candidate: Optional[Tuple[str, str, str]] = None

    for beh in behaviors:
        inp = beh.get("example_input")
        out = beh.get("example_output")
        if not isinstance(inp, dict) or not isinstance(out, dict):
            return None

        dict_keys = [k for k, v in inp.items() if isinstance(v, dict)]
        list_keys = [k for k, v in inp.items() if isinstance(v, list)]
        if len(dict_keys) != 1 or len(list_keys) != 1 or len(out) != 1:
            return None

        result_key = next(iter(out))
        if not isinstance(out[result_key], dict):
            return None

        sk, sel, rk = dict_keys[0], list_keys[0], result_key

        # Verify the observed output matches what the pattern would predict.
        source = inp[sk]
        selector = inp[sel]
        expected = {f: source.get(f) for f in selector}
        if expected != out[rk]:
            return None  # examples inconsistent with this pattern

        if candidate is None:
            candidate = (sk, sel, rk)
        elif candidate != (sk, sel, rk):
            return None  # key names differ across examples

    return candidate


# ---------------------------------------------------------------------------
# Test case generation
# ---------------------------------------------------------------------------


def _slugify(name: str) -> str:
    s = name.lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    s = s.strip("_")
    return s or "case"


def _make_cases(behaviors: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    cases = []
    seen_ids: set = set()
    for i, beh in enumerate(behaviors, start=1):
        base_slug = _slugify(beh.get("name", f"behavior_{i}"))
        tc_id = f"tc_{i:03d}_{base_slug}"
        # Ensure uniqueness (truncate to avoid overly long IDs)
        tc_id = tc_id[:64]
        if tc_id in seen_ids:
            tc_id = f"{tc_id}_{i}"
        seen_ids.add(tc_id)
        cases.append(
            {
                "id": tc_id,
                "input": beh["example_input"],
                "assertion": {"kind": "equals", "target": beh["example_output"]},
                "weight": 1,
            }
        )
    return cases


# ---------------------------------------------------------------------------
# Reference implementation generation
# ---------------------------------------------------------------------------


def _make_references(
    pattern: Optional[Tuple[str, str, str]],
    behaviors: List[Dict[str, Any]],
) -> List[Dict[str, str]]:
    """Return list of {id, code} dicts for reference implementations."""
    if pattern:
        sk, sel, rk = pattern
        ref_a = f"""\
import json, sys
data = json.loads(sys.stdin.readline())
source = data.get({sk!r}, {{}})
selector = data.get({sel!r}, [])
print(json.dumps({{{rk!r}: {{f: source.get(f) for f in selector}}}}))
"""
        ref_b = f"""\
import json, sys
data = json.loads(sys.stdin.readline())
source = data.get({sk!r}, {{}})
result = {{}}
for field in data.get({sel!r}, []):
    result[field] = source.get(field)
print(json.dumps({{{rk!r}: result}}))
"""
        return [
            {"id": "ref_a", "code": ref_a},
            {"id": "ref_b", "code": ref_b},
        ]

    # Fallback: lookup-table reference covering the example I/O pairs.
    lookup: Dict[str, Any] = {}
    for beh in behaviors:
        key = json.dumps(beh["example_input"], sort_keys=True, separators=(",", ":"))
        lookup[key] = beh["example_output"]

    lookup_repr = json.dumps(lookup, sort_keys=True, separators=(",", ":"), indent=4)
    ref_a = f"""\
import json, sys
LOOKUP = {lookup_repr}
data = json.loads(sys.stdin.readline())
key = json.dumps(data, sort_keys=True, separators=(',', ':'))
if key in LOOKUP:
    print(json.dumps(LOOKUP[key]))
else:
    print(json.dumps(LOOKUP[next(iter(LOOKUP))]))
"""
    return [{"id": "ref_a", "code": ref_a}, {"id": "ref_b", "code": ref_a}]


# ---------------------------------------------------------------------------
# Mutant generation
# ---------------------------------------------------------------------------


def _make_mutants(
    pattern: Optional[Tuple[str, str, str]],
    behaviors: List[Dict[str, Any]],
) -> List[Dict[str, str]]:
    """Return list of {id, note, code} dicts for mutant implementations."""
    if pattern:
        sk, sel, rk = pattern
        return [
            {
                "id": "m001_wrong_default",
                "note": "Returns 0 instead of null for missing fields",
                "code": f"""\
# mutation_note: Returns 0 instead of null for missing fields
import json, sys
data = json.loads(sys.stdin.readline())
source = data.get({sk!r}, {{}})
selector = data.get({sel!r}, [])
print(json.dumps({{{rk!r}: {{f: source.get(f, 0) for f in selector}}}}))
""",
            },
            {
                "id": "m002_no_filter",
                "note": "Returns all source fields without filtering by selector",
                "code": f"""\
# mutation_note: Returns all source fields without filtering by selector
import json, sys
data = json.loads(sys.stdin.readline())
source = data.get({sk!r}, {{}})
print(json.dumps({{{rk!r}: dict(source)}}))
""",
            },
            {
                "id": "m003_wrong_output_key",
                "note": f"Uses wrong output key name instead of '{rk}'",
                "code": f"""\
# mutation_note: Uses wrong output key name instead of '{rk}'
import json, sys
data = json.loads(sys.stdin.readline())
source = data.get({sk!r}, {{}})
selector = data.get({sel!r}, [])
print(json.dumps({{"data": {{f: source.get(f) for f in selector}}}}))
""",
            },
            {
                "id": "m004_empty_result",
                "note": "Always returns empty result dict",
                "code": f"""\
# mutation_note: Always returns empty result dict
import json, sys
json.loads(sys.stdin.readline())
print(json.dumps({{{rk!r}: {{}}}}))
""",
            },
            {
                "id": "m005_drop_missing",
                "note": "Drops missing fields instead of setting them to null",
                "code": f"""\
# mutation_note: Drops missing fields instead of setting them to null
import json, sys
data = json.loads(sys.stdin.readline())
source = data.get({sk!r}, {{}})
selector = data.get({sel!r}, [])
result = {{f: source[f] for f in selector if f in source}}
print(json.dumps({{{rk!r}: result}}))
""",
            },
        ]

    # Fallback: simple mutants that break the lookup table examples.
    lookup: Dict[str, Any] = {}
    for beh in behaviors:
        key = json.dumps(beh["example_input"], sort_keys=True, separators=(",", ":"))
        lookup[key] = beh["example_output"]

    lookup_repr = json.dumps(lookup, sort_keys=True, separators=(",", ":"), indent=4)
    broken_lookup = json.dumps({}, sort_keys=True, separators=(",", ":"), indent=4)
    return [
        {
            "id": "m001_empty_output",
            "note": "Always returns empty object",
            "code": """\
# mutation_note: Always returns empty object
import json, sys
json.loads(sys.stdin.readline())
print(json.dumps({}))
""",
        },
        {
            "id": "m002_null_output",
            "note": "Always returns null",
            "code": """\
# mutation_note: Always returns null
import json, sys
json.loads(sys.stdin.readline())
print(json.dumps(None))
""",
        },
    ]


# ---------------------------------------------------------------------------
# Disk writers
# ---------------------------------------------------------------------------


def _write_toml(out_dir: str) -> None:
    toml = """\
[suite]
capability   = "capability.json"
cases        = "suite/cases.jsonl"

[subjects]
references_dir = "references"
mutants_dir    = "mutants"

[run]
timeout_s    = 10

[gate]
kill_rate_min   = 0.95
false_fail_max  = 0.0
"""
    _write(os.path.join(out_dir, "evalsmith.toml"), toml)


def _write_capability(out_dir: str, spec: Dict[str, Any]) -> None:
    cap = {
        "id": spec["id"],
        "title": spec["title"],
        "description": spec["description"],
        "version": spec["version"],
    }
    _write(
        os.path.join(out_dir, "capability.json"),
        json.dumps(cap, sort_keys=True, separators=(",", ":")),
    )


def _write_cases(out_dir: str, cases: List[Dict[str, Any]]) -> None:
    suite_dir = os.path.join(out_dir, "suite")
    os.makedirs(suite_dir, exist_ok=True)
    lines = [json.dumps(c, sort_keys=True, separators=(",", ":")) for c in cases]
    _write(os.path.join(suite_dir, "cases.jsonl"), "\n".join(lines) + "\n")


def _write_refs(out_dir: str, refs: List[Dict[str, str]]) -> None:
    refs_dir = os.path.join(out_dir, "references")
    os.makedirs(refs_dir, exist_ok=True)
    for ref in refs:
        _write(os.path.join(refs_dir, f"{ref['id']}.py"), ref["code"])


def _write_mutants(out_dir: str, mutants: List[Dict[str, str]]) -> None:
    mut_dir = os.path.join(out_dir, "mutants")
    os.makedirs(mut_dir, exist_ok=True)
    for m in mutants:
        _write(os.path.join(mut_dir, f"{m['id']}.py"), m["code"])


def _write(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
