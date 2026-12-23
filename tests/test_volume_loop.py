from collections import Counter
from pathlib import Path

import pytest

from pipeline.accuracy import ledger
from pipeline.volume_loop import combine, prepare, residuals


def test_frozen_development_does_not_replace_evaluation():
    fixed, first, rest, keys = prepare()
    assert len(fixed) == 4963 and len(first) == 1440 and len(rest) == 3523
    assert len(keys) == len(set(keys)) == 1680
    assert set(keys) <= set(rest)
    assert not set(rest) & {r["id"] for r in first}
    assert not {c.sha for c in rest.values()} & {r["sha256"] for r in first}
    assert sum(r["outcome"] != "same" for r in first) == 147
    assert residuals(first, fixed) == 57
    assert Counter(
        r["method"] for r in ledger(Path("records/turnover-corrections.csv"))
    ) == {"confirmed": 90, "screen": 62, "glyph": 73, "detail": 4}
    assert all(
        r["reference"] == fixed[r["id"]].value
        for r in first
        if fixed[r["id"]].value != r["comparison"]
    )
    assert sum(c.value is not None for c in fixed.values()) == 4943


def test_exact_bound_includes_every_known_failure():
    allowed = combine(4963, 1440, 57, 1680, 77)
    denied = combine(4963, 1440, 57, 1680, 78)
    assert allowed["upper95"] <= allowed["upper975"] < 0.05
    assert allowed["pass_adjusted"] and not denied["pass_adjusted"]
    assert combine(4963, 1440, 57, 3523, 100)["upper95"] == 157 / 4963
    with pytest.raises(ValueError):
        combine(4963, 1440, 57, 3524, 100)


def test_second_sample_and_conservative_sensitivity():
    from pipeline.volume_audit import evaluate

    fixed, first, rest, keys = prepare()
    report, results = evaluate(
        rest, list(ledger(Path("records/volume-random-2.csv"))), keys=keys
    )
    assert len(results) == 1680 and report["context"] == 295
    assert (report["different"], report["unresolved"]) == (51, 47)
    combined = combine(
        len(fixed), len(first), residuals(first, fixed), len(results), 98
    )
    assert combined["upper95"] == pytest.approx(288 / 4963)
    assert not combined["pass_adjusted"]
    assert combined["upper95"] < combine(4963, 1440, 147, 1680, 98)["upper95"]
