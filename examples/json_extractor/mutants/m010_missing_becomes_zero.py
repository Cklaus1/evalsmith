#!/usr/bin/env python3
# mutation_note: uses 0 instead of null for missing fields
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = data.get("fields", [])
result = {}
for f in fields:
    if isinstance(record, dict) and f in record:
        result[f] = record[f]
    else:
        result[f] = 0  # wrong: missing should be null
print(json.dumps({"result": result}, sort_keys=True))
