#!/usr/bin/env python3
# mutation_note: omits the "result" wrapper key, emitting the bare map
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = data.get("fields", [])
result = {f: (record[f] if isinstance(record, dict) and f in record else None) for f in fields}
print(json.dumps(result, sort_keys=True))  # missing {"result": ...} wrapper
