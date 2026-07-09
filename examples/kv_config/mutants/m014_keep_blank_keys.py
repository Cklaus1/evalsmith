#!/usr/bin/env python3
# mutation_note: emits a phantom "" key for blank/garbage lines instead of skipping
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
    # wrong: only blank lines are skipped; a no-'=' line emits a phantom "" key
    if not line:
        continue
    key, _, value = line.partition("=")
    config[key.strip()] = coerce(value.strip())
print(json.dumps({"config": config}, sort_keys=True))
