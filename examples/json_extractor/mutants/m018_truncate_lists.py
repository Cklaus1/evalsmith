#!/usr/bin/env python3
# mutation_note: off-by-one truncation of list values (drops last element)
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = data.get("fields", [])
result = {}
for f in fields:
    if isinstance(record, dict) and f in record:
        v = record[f]
        if isinstance(v, list) and v:
            v = v[:-1]  # wrong: off-by-one truncation
        result[f] = v
    else:
        result[f] = None
print(json.dumps({"result": result}, sort_keys=True))
