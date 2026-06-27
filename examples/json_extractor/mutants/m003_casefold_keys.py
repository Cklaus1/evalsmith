#!/usr/bin/env python3
# mutation_note: case-folds record keys before lookup (should be case-sensitive)
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = data.get("fields", [])
lowered = {}
if isinstance(record, dict):
    lowered = {k.lower(): v for k, v in record.items()}
result = {}
for f in fields:
    key = f.lower()
    result[f] = lowered[key] if key in lowered else None
print(json.dumps({"result": result}, sort_keys=True))
