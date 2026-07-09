#!/usr/bin/env python3
# mutation_note: drops keys whose value is empty instead of mapping to ""
import json
import sys


def coerce(value):
    if value == "true":
        return True
    if value == "false":
        return False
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
    value = value.strip()
    if value == "":
        continue  # wrong: should keep key with "" value
    config[key.strip()] = coerce(value)
print(json.dumps({"config": config}, sort_keys=True))
