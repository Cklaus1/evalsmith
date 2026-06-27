#!/usr/bin/env python3
# mutation_note: coerces every value to a string (wrong type)
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = data.get("fields", [])
result = {}
for f in fields:
    if isinstance(record, dict) and f in record:
        result[f] = str(record[f])  # wrong: stringifies ints/bools/etc
    else:
        result[f] = None
print(json.dumps({"result": result}, sort_keys=True))
