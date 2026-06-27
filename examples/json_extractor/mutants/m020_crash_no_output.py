#!/usr/bin/env python3
# mutation_note: throws before writing output when a field is missing
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = data.get("fields", [])
result = {}
for f in fields:
    result[f] = record[f]  # KeyError on any missing field; no fallback
print(json.dumps({"result": result}, sort_keys=True))
