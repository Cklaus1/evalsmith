#!/usr/bin/env python3
# mutation_note: rotates values so each field gets the next field's value
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = list(data.get("fields", []))
vals = [record[f] if isinstance(record, dict) and f in record else None for f in fields]
if len(vals) > 1:
    vals = vals[1:] + vals[:1]  # swap/rotate values across fields
result = {f: v for f, v in zip(fields, vals)}
print(json.dumps({"result": result}, sort_keys=True))
