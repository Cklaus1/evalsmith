#!/usr/bin/env python3
"""ref_good_b — regex/imperative reference (genuinely different code path).

Tokenizes each line with an explicit comment-cut + regex key/value split and
an imperative coercion ladder, rather than str helpers, to prove the suite is
not overfit to one implementation style.
"""
import json
import re
import sys

_INT_RE = re.compile(r"^-?[0-9]+$")


def coerce_scalar(value):
    if value == "true":
        return True
    if value == "false":
        return False
    if _INT_RE.match(value):
        return int(value)
    if ("." in value) or ("e" in value) or ("E" in value):
        try:
            return float(value)
        except ValueError:
            return value
    return value


def main() -> int:
    data = json.loads(sys.stdin.readline())
    text = data.get("text", "")
    config = {}
    for raw in text.split("\n"):
        # Cut an inline comment, then trim.
        hash_at = raw.find("#")
        body = raw if hash_at < 0 else raw[:hash_at]
        body = body.strip()
        if not body:
            continue
        eq = body.find("=")
        if eq < 0:
            continue
        key = body[:eq].strip()
        value = body[eq + 1 :].strip()
        config[key] = coerce_scalar(value)
    print(json.dumps({"config": config}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
