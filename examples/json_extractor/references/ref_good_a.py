#!/usr/bin/env python3
"""ref_good_a — functional / dict-comprehension style reference.

Reads one JSON line {"record": {...}, "fields": [...]}, writes
{"result": {field: record.get(field, None)}} for each whitelisted field.
"""
import json
import sys


def main() -> int:
    line = sys.stdin.readline()
    payload = json.loads(line)
    record = payload.get("record") or {}
    fields = payload.get("fields") or []
    if not isinstance(record, dict):
        record = {}
    result = {f: record[f] if f in record else None for f in fields}
    sys.stdout.write(json.dumps({"result": result}, sort_keys=True))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
