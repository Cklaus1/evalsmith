#!/usr/bin/env python3
"""ref_good_b — imperative style reference (genuinely different code path).

Builds the result with an explicit loop and membership test rather than a
comprehension, to prove the suite is not overfit to one implementation style.
"""
import json
import sys


def extract(record, fields):
    out = {}
    seen = set()
    for field in fields:
        if field in seen:
            continue
        seen.add(field)
        if isinstance(record, dict) and field in record:
            out[field] = record[field]
        else:
            out[field] = None
    return out


def main() -> int:
    raw = sys.stdin.readline()
    data = json.loads(raw)
    record = data.get("record", {})
    fields = data.get("fields", [])
    result = extract(record, fields)
    print(json.dumps({"result": result}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
