#!/usr/bin/env python3
# mutation_note: coerces boolean values to integers (True->1, False->0)
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = data.get("fields", [])
result = {}
for f in fields:
    if isinstance(record, dict) and f in record:
        v = record[f]
        if isinstance(v, bool):
            v = int(v)  # wrong: changes true -> 1
        result[f] = v
    else:
        result[f] = None
print(json.dumps({"result": result}, sort_keys=True))
