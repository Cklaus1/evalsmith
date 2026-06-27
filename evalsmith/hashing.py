"""Canonical JSON, content hashing, and Merkle root. Stdlib only (no PKI)."""

from __future__ import annotations

import hashlib
import json
from typing import Any, List


def canonical_json(obj: Any) -> str:
    """Deterministic JSON string: sorted keys, compact separators, UTF-8.

    ensure_ascii=False keeps the byte form stable across platforms while
    still being valid UTF-8 JSON.
    """
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def content_hash(obj: Any) -> str:
    """sha256 hex digest of the canonical JSON encoding of ``obj``."""
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def _hash_pair(left_hex: str, right_hex: str) -> str:
    """Internal Merkle node = sha256 of concatenated hex digests."""
    return hashlib.sha256((left_hex + right_hex).encode("utf-8")).hexdigest()


def merkle_root(leaf_hashes: List[str]) -> str:
    """Ordered Merkle root over already-ordered leaf hex digests.

    Odd node at any level is duplicated (standard). Empty input yields the
    sha256 of the empty string so the function is total.
    """
    if not leaf_hashes:
        return hashlib.sha256(b"").hexdigest()
    level = list(leaf_hashes)
    while len(level) > 1:
        nxt: List[str] = []
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if i + 1 < len(level) else level[i]
            nxt.append(_hash_pair(left, right))
        level = nxt
    return level[0]


def leaf_hash(leaf: Any) -> str:
    """Hash of a single Merkle leaf object."""
    return content_hash(leaf)
