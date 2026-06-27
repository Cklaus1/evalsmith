#!/usr/bin/env python3
# mutation_note: empties result whenever any duplicate field is requested
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = data.get("fields", [])
if len(set(fields)) != len(fields):
    print(json.dumps({"result": {}}))  # wrong: duplicates should collapse, not wipe
else:
    result = {f: (record[f] if isinstance(record, dict) and f in record else None) for f in fields}
    print(json.dumps({"result": result}, sort_keys=True))
