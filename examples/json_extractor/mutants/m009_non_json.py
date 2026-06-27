#!/usr/bin/env python3
# mutation_note: emits non-JSON (a plain string) instead of a JSON object
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
fields = data.get("fields", [])
result = {f: (record[f] if isinstance(record, dict) and f in record else None) for f in fields}
print("result: " + repr(result))  # not valid JSON
