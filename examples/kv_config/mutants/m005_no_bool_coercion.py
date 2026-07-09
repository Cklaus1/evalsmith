#!/usr/bin/env python3
# mutation_note: leaves "true"/"false" as strings (no boolean coercion)
import json
import sys


def coerce(value):
    # bool coercion removed
    try:
        return int(value)
    except ValueError:
        pass
    if any(ch in value for ch in (".", "e", "E")):
        try:
            return float(value)
        except ValueError:
            pass
    return value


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
