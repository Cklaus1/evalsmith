#!/usr/bin/env python3
# mutation_note: stringifies integer values but leaves others intact
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = data.get("fields", [])
result = {}
for f in fields:
    if isinstance(record, dict) and f in record:
        v = record[f]
        if isinstance(v, int) and not isinstance(v, bool):
            v = str(v)  # wrong: 42 -> "42"
        result[f] = v
    else:
        result[f] = None
print(json.dumps({"result": result}, sort_keys=True))
