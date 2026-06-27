#!/usr/bin/env python3
# mutation_note: crashes (KeyError) when record is empty
import json
import sys

data = json.loads(sys.stdin.readline())
record = data["record"]
fields = data["fields"]
if not record:
    raise KeyError("record is empty")  # crash instead of returning nulls
result = {f: record.get(f) for f in fields}
print(json.dumps({"result": result}, sort_keys=True))
