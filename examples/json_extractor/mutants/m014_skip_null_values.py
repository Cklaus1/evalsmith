#!/usr/bin/env python3
# mutation_note: omits keys whose record value is null (should keep them)
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = data.get("fields", [])
result = {}
for f in fields:
    if isinstance(record, dict) and f in record:
        if record[f] is None:
            continue  # wrong: drops the key entirely
        result[f] = record[f]
    else:
        result[f] = None
print(json.dumps({"result": result}, sort_keys=True))
