#!/usr/bin/env python3
# mutation_note: ignores the whitelist and returns the entire record
import json
import sys

data = json.loads(sys.stdin.readline())
record = data.get("record", {})
if not isinstance(record, dict):
    record = {}
print(json.dumps({"result": dict(record)}, sort_keys=True))  # leaks all fields
