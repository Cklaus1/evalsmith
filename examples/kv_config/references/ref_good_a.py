#!/usr/bin/env python3
"""ref_good_a — functional / helper-per-concern reference.

Reads one JSON line {"text": "<raw config>"}, parses each line into a
key=value pair with #-comment stripping and scalar coercion, and writes
{"config": {key: coerced_value}} (last duplicate key wins).
"""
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


def parse(text):
    config = {}
    for raw in text.split("\n"):
        line = raw.split("#", 1)[0].strip()
        if not line or "=" not in line:
            continue
        key, value = line.split("=", 1)
        config[key.strip()] = coerce(value.strip())
    return config


def main() -> int:
    payload = json.loads(sys.stdin.readline())
    text = payload.get("text") or ""
    sys.stdout.write(json.dumps({"config": parse(text)}, sort_keys=True))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
