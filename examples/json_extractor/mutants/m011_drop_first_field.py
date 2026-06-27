#!/usr/bin/env python3
# mutation_note: off-by-one slice that drops the first whitelisted field
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = list(data.get("fields", []))
if fields:
    fields = fields[1:]  # drops first field
result = {f: (record[f] if isinstance(record, dict) and f in record else None) for f in fields}
print(json.dumps({"result": result}, sort_keys=True))
