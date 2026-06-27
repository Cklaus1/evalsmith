#!/usr/bin/env python3
# mutation_note: drops the last whitelisted field from the result
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = list(data.get("fields", []))
if fields:
    fields = fields[:-1]  # off-by-one: silently drop the last field
result = {f: (record[f] if isinstance(record, dict) and f in record else None) for f in fields}
print(json.dumps({"result": result}, sort_keys=True))
