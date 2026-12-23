from math import comb

import pytest

from pipeline.accuracy_audit import upper
from pipeline.volume_audit import SIZE, counts, decision, draw, number, population


@pytest.mark.parametrize("hits", [0, 1, 31, 58, 59, 73])
@pytest.mark.parametrize("alpha", [0.05, 0.025])
def test_confidence_boundary_by_integer_arithmetic(hits, alpha):
    m = 4963
    n = SIZE
    k = upper(m, n, hits, alpha)

    def tail(t):
        return sum(comb(t, j) * comb(m - t, n - j) for j in range(hits + 1))

    den = comb(m, n)
    scale = round(1 / alpha)
    assert scale * tail(k) >= den > scale * tail(k + 1)
    if hits in (58, 59) and alpha == 0.025:
        assert (k / m < 0.05) == (hits == 58)


def test_consensus_never_receives_the_transcribed_amount():
    assert decision(1300, 2300, 4500, 4500) == 4500
    assert decision(2300, 2300, None, 2300) == 2300
    assert decision(2300, 2300, 1300, None) is None
    assert decision(2300, 2300, None, None) is None
    assert number("?") is None
    for value in ("0", "", "1.0", "2300?"):
        with pytest.raises(ValueError):
            number(value)
    report = counts([{"outcome": s} for s in ("same", "unresolved", "different")], 3)
    assert report["rate"] == report["upper95"] == 2 / 3


def test_turnover_sampling_frame_includes_single_paper_and_pending():
    frame = population()
    assert len(frame) == 4963
    assert len({c.sha for c in frame.values()}) == 4963
    assert sum(c.value is None for c in frame.values()) == 20
    assert (
        sum(c.original is None and c.value is not None for c in frame.values()) == 184
    )
    assert (
        sum(c.original and c.original != c.value or False for c in frame.values()) == 74
    )
    assert draw(frame) == draw(dict(reversed(list(frame.items()))))
    selected = [frame[k] for k in draw(frame)[:SIZE]]
    for name in ("매일신보", "조선신문", "경성일보"):
        assert any(c.paper == name for c in selected)
    assert {c.method for c in frame.values()} == {c.method for c in selected}


def test_locked_first_readings_cannot_be_relabelled():
    from pathlib import Path

    from pipeline.accuracy import ledger
    from pipeline.volume_audit import evaluate

    cells = population()
    rows = list(ledger(Path("records/volume-random.csv")))
    report, items = evaluate(cells, rows)
    assert report["raw_failures"] == [133, 153]
    assert (report["different"], report["unresolved"], report["context"]) == (
        116,
        31,
        289,
    )
    assert not report["pass_adjusted"]
    assert sum(r["outcome"] != "same" for r in items) == 147
    with pytest.raises(ValueError, match="order"):
        evaluate(cells, rows[1:])
    rows[0]["sha256"] = "bad"
    with pytest.raises(ValueError, match="page"):
        evaluate(cells, rows)
