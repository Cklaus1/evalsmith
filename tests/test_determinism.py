import json
import os

from evalsmith.cli import main


def _strip_meta(card):
    return {k: v for k, v in card.items() if k != "meta"}


def test_byte_identical_runs(tmp_path, example_root):
    out1 = str(tmp_path / "sc1.json")
    out2 = str(tmp_path / "sc2.json")
    assert main(["score", "--root", example_root, "--out", out1]) == 0
    assert main(["score", "--root", example_root, "--out", out2]) == 0

    c1 = json.loads(open(out1).read())
    c2 = json.loads(open(out2).read())

    # Only meta.wall_time_ms may differ.
    assert c1["integrity"]["payload_hash"] == c2["integrity"]["payload_hash"]
    assert c1["integrity"]["merkle_root"] == c2["integrity"]["merkle_root"]
    assert _strip_meta(c1) == _strip_meta(c2)


def test_canonical_serialization(tmp_path, example_root):
    out = str(tmp_path / "sc.json")
    assert main(["score", "--root", example_root, "--out", out]) == 0
    raw = open(out).read()
    # Re-serialize with canonical settings and confirm the on-disk bytes match
    # (proves compact separators + sorted keys were used). Spaces inside string
    # VALUES are fine; what matters is the structural separators.
    reloaded = json.loads(raw)
    canonical = json.dumps(
        reloaded, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    assert raw == canonical
