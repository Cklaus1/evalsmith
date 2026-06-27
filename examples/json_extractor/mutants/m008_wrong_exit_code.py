#!/usr/bin/env python3
# mutation_note: produces correct output but exits non-zero
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = data.get("fields", [])
result = {f: (record[f] if isinstance(record, dict) and f in record else None) for f in fields}
print(json.dumps({"result": result}, sort_keys=True))
sys.exit(3)  # wrong exit code
