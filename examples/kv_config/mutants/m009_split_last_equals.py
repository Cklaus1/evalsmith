#!/usr/bin/env python3
# mutation_note: splits on the LAST '=' instead of the first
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
    key, value = line.rsplit("=", 1)  # wrong: last '=' splits "a=b=c" badly
    config[key.strip()] = coerce(value.strip())
print(json.dumps({"config": config}, sort_keys=True))
