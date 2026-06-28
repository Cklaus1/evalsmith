#!/usr/bin/env python3
# mutation_note: throws before writing output when a value is the empty string
import json
import sys


def coerce(value):
    if value == "true":
        return True
    if value == "false":
        return False
    return int(value)  # no fallback: ValueError on any non-int, no output written


data = json.loads(sys.stdin.readline())
text = data.get("text") or ""
config = {}
for raw in text.split("\n"):
    line = raw.split("#", 1)[0].strip()
    if not line or "=" not in line:
        continue
    key, value = line.split("=", 1)
    config[key.strip()] = coerce(value.strip())
print(json.dumps({"config": config}, sort_keys=True))
