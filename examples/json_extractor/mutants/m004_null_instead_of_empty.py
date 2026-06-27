#!/usr/bin/env python3
# mutation_note: emits result=null when fields list is empty instead of {}
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = data.get("fields", [])
if not fields:
    print(json.dumps({"result": None}))  # wrong: should be {}
else:
    result = {f: (record[f] if isinstance(record, dict) and f in record else None) for f in fields}
    print(json.dumps({"result": result}, sort_keys=True))
