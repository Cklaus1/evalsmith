import json
import os
import shutil

from evalsmith import config, gate, loader, metaeval, scorecard
from evalsmith.cli import main

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE_ROOT = os.path.join(REPO_ROOT, "examples", "json_extractor")

TOML = """
[suite]
capability = "capability.json"
cases = "suite/cases.jsonl"
[subjects]
references_dir = "references"
mutants_dir = "mutants"
[run]
timeout_s = 10
[gate]
kill_rate_min = 0.95
false_fail_max = 0.0
"""

CAP = json.dumps(
    {"id": "demo", "title": "t", "description": "d", "version": "1.0.0"}
)

REF = (
    "import json,sys\n"
    "d=json.loads(sys.stdin.readline())\n"
    "rec=d.get('record',{}); fields=d.get('fields',[])\n"
    "print(json.dumps({'result': {f: rec.get(f) for f in fields}}, sort_keys=True))\n"
)


def _make_root(tmp_path, cases, refs, muts):
    root = tmp_path / "suite_root"
    (root / "suite").mkdir(parents=True)
    (root / "references").mkdir()
    (root / "mutants").mkdir()
    (root / "evalsmith.toml").write_text(TOML, encoding="utf-8")
    (root / "capability.json").write_text(CAP, encoding="utf-8")
    (root / "suite" / "cases.jsonl").write_text(
        "\n".join(json.dumps(c) for c in cases) + "\n", encoding="utf-8"
    )
    for name, body in refs.items():
        (root / "references" / name).write_text(body, encoding="utf-8")
    for name, body in muts.items():
        (root / "mutants" / name).write_text(body, encoding="utf-8")
    return str(root)


def test_weak_suite_blocks(tmp_path):
    """A trivial test no mutant fails -> kill_rate 0 -> BLOCKED, exit 1."""
    cases = [
        {
            "id": "trivial",
            "input": {"record": {}, "fields": []},
            "assertion": {"kind": "exit_zero", "target": None},
        }
    ]
    # mutant that still exits 0 (passes the trivial test).
    muts = {
        "m001_harmless.py": "# mutation_note: harmless\n"
        "import sys\nsys.stdin.readline()\nprint('{}')\n"
    }
    root = _make_root(tmp_path, cases, {"ref_good.py": REF}, muts)
    out = str(tmp_path / "sc.json")
    code = main(["score", "--root", root, "--out", out])
    assert code == 1  # BLOCKED
    card = json.loads(open(out).read())
    assert card["decision"] == "BLOCKED"
    assert card["totals"]["kill_rate"] < 0.95
    # surviving mutant listed in a reason
    assert any("m001_harmless" in r for r in card["decision_reasons"])


def test_false_failing_suite_blocks(tmp_path):
    """An assertion that a correct reference cannot satisfy -> false_fail>0 -> BLOCKED."""
    cases = [
        {
            "id": "impossible",
            "input": {"record": {"a": 1}, "fields": ["a"]},
            # Wrong expected target: the reference emits {"result":{"a":1}}.
            "assertion": {"kind": "equals", "target": {"result": {"a": 999}}},
        }
    ]
    muts = {
        "m001_x.py": "# mutation_note: x\nimport sys\nsys.stdin.readline()\nprint('{}')\n"
    }
    root = _make_root(tmp_path, cases, {"ref_good.py": REF}, muts)
    out = str(tmp_path / "sc.json")
    code = main(["score", "--root", root, "--out", out])
    assert code == 1
    card = json.loads(open(out).read())
    assert card["decision"] == "BLOCKED"
    assert card["totals"]["false_fail_rate"] > 0.0


def test_killed_mutant_actually_red():
    """For the shipped example, >=1 mutant flips >=1 specific test to red."""
    cfg = config.load(EXAMPLE_ROOT)
    suite, refs, muts = loader.load_all(cfg)
    report = metaeval.run(suite, refs, muts, timeout_s=cfg.timeout_s)
    # m006_ignore_whitelist must fail the 'whitelist_excludes_extra' case.
    target = next(m for m in report.mutants if m.id == "m006_ignore_whitelist")
    assert target.per_test_pass["whitelist_excludes_extra"] is False
    # And at least one per_test entry is discriminating (kills>0, ref_fail==0).
    assert any(t.discriminating for t in report.per_test)


def test_tampered_scorecard_rejected(tmp_path):
    out = str(tmp_path / "sc.json")
    assert main(["score", "--root", EXAMPLE_ROOT, "--out", out]) == 0
    card = json.loads(open(out).read())
    # flip one boolean in a mutant leaf
    card["mutants"][0]["killed"] = not card["mutants"][0]["killed"]
    open(out, "w").write(json.dumps(card, sort_keys=True, separators=(",", ":")))
    assert main(["verify", "--scorecard", out]) == 1


def test_malformed_inputs_fail_closed(tmp_path):
    """duplicate id / unknown kind / traversal / missing file -> exit 2, no scorecard."""
    # 1. missing file
    out = str(tmp_path / "a.json")
    assert main(["score", "--root", str(tmp_path / "nope"), "--out", out]) == 2
    assert not os.path.exists(out)

    # 2. duplicate test id
    dup = {
        "id": "x",
        "input": {"record": {}, "fields": []},
        "assertion": {"kind": "exit_zero", "target": None},
    }
    root = _make_root(
        tmp_path, [dup, dup], {"ref_good.py": REF}, {"m001_x.py": "print('{}')\n"}
    )
    out2 = str(tmp_path / "b.json")
    assert main(["score", "--root", root, "--out", out2]) == 2
    assert not os.path.exists(out2)

    # 3. unknown assertion kind
    bad_cases = [
        {
            "id": "y",
            "input": {"record": {}, "fields": []},
            "assertion": {"kind": "bogus", "target": 1},
        }
    ]
    root3 = tmp_path / "r3"
    shutil.copytree(EXAMPLE_ROOT, root3)
    (root3 / "suite" / "cases.jsonl").write_text(
        "\n".join(json.dumps(c) for c in bad_cases) + "\n", encoding="utf-8"
    )
    out3 = str(tmp_path / "c.json")
    assert main(["score", "--root", str(root3), "--out", out3]) == 2
    assert not os.path.exists(out3)
