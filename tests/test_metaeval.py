from evalsmith import config, loader, metaeval


def test_example_discrimination(example_root):
    cfg = config.load(example_root)
    suite, references, mutants = loader.load_all(cfg)
    report = metaeval.run(suite, references, mutants, timeout_s=cfg.timeout_s)
    assert report.references_total >= 2
    assert report.mutants_total >= 20
    assert report.references_failfree == report.references_total
    assert report.kill_rate >= 0.95
    assert report.false_fail_rate == 0.0


def test_every_mutant_killed(example_root):
    cfg = config.load(example_root)
    suite, references, mutants = loader.load_all(cfg)
    report = metaeval.run(suite, references, mutants, timeout_s=cfg.timeout_s)
    # We engineered the suite to kill all 20.
    assert report.mutants_killed == report.mutants_total
    assert report.surviving_mutants == []


def test_per_test_discrimination_present(example_root):
    cfg = config.load(example_root)
    suite, references, mutants = loader.load_all(cfg)
    report = metaeval.run(suite, references, mutants, timeout_s=cfg.timeout_s)
    assert len(report.per_test) == len(suite.cases)
    discriminating = [t for t in report.per_test if t.discriminating]
    assert discriminating, "at least one test must discriminate"
    for t in report.per_test:
        # No reference may fail any case.
        assert t.references_failed == []


def test_kill_rate_rounded(example_root):
    cfg = config.load(example_root)
    suite, references, mutants = loader.load_all(cfg)
    report = metaeval.run(suite, references, mutants, timeout_s=cfg.timeout_s)
    assert report.kill_rate == round(report.kill_rate, 6)
