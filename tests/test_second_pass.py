import csv
from pathlib import Path

import pytest

from pipeline.accuracy import BASE, apply, build, export, frame, ledger
from pipeline.catalog import read_release


def test_source_frame():
    version, data = read_release(Path("public/data"))
    assert version == BASE
    before = frame(data)
    assert len(before) == 112452
    assert len({c.key for c in before.values()}) == 6755
    assert sum(c.original is not None for c in before.values() if not c.volume) == 60143
    assert sum(c.original is not None for c in before.values() if c.volume) == 4759
    assert sum(c.method == "outside_first_crop" for c in before.values()) == 1118 * 9


def test_changes_are_source_bound(tmp_path, monkeypatch):
    cells = build()
    assert all(
        c.value == c.original for c in cells.values() if c.original and not c.volume
    )
    assert not any(c.value == 0 for c in cells.values())
    monkeypatch.setattr("pipeline.accuracy.OUT", tmp_path)
    report = export(cells)
    assert report["price_after"] == 60143 + len(
        list(ledger(Path("records/section-second-pass.csv")))
    )
    assert report["volume_after"] == 4759 + 184
    assert report["volume_changed"] == 74
    with (tmp_path / "observations.csv").open(encoding="utf-8-sig") as f:
        assert sum(1 for _ in csv.DictReader(f)) == 112452


def test_rejects_mismatched_source_and_duplicates():
    _, data = read_release(Path("public/data"))
    cells = frame(data)
    row = next(ledger(Path("records/section-second-pass.csv")))
    with pytest.raises(ValueError):
        apply(cells, [dict(row, hash="invalid")], [])
    with pytest.raises(ValueError):
        apply(cells, [row, row], [])


def test_no_fill_from_other_paper_or_neighbour():
    import numpy as np

    from pipeline.section_candidates import propose

    row = [
        ["id", "1929-01-01", 2, j, "aligned", 2145 if j == 1 else None, False, True]
        for j in range(1, 11)
    ]
    votes = np.zeros((10, 3, 4, 11))
    votes[:, :, :, 10] = 1
    assert not propose(row, votes, 2145, True, {2: 2145}, [None] * 10)
    for i, d in enumerate([10, 10, 4, 7]):
        votes[1, :, i, :] = 0
        votes[1, :, i, d] = 1
    assert propose(row, votes, 2145, True, {2: 2148}, [None] * 10) == [
        (2, 2147, "abbreviated", 1.0)
    ]
    row[0][5] = None
    assert not propose(row, votes, 2145, True, {2: 2147}, [None] * 10)


def test_accuracy_bound_census_and_small_sample():
    from math import comb

    from pipeline.accuracy_audit import upper

    assert upper(100, 100, 4) == 4
    for x in (0, 2, 4, 8, 9):
        z = upper(32, 9, x)

        def probability(m, x=x):
            return sum(comb(m, y) * comb(32 - m, 9 - y) for y in range(x + 1)) / comb(
                32, 9
            )

        assert probability(z) >= 0.025
        if z < 32:
            assert probability(z + 1) < 0.025


def test_unresolved_is_not_success():
    from pipeline.accuracy import Cell
    from pipeline.accuracy_audit import measure

    sel = [
        Cell(
            str(i),
            "paper",
            "day",
            "day",
            "price",
            "",
            1,
            v,
            v,
            "unit",
            "sha",
            "[]",
            "test",
        )
        for i, v in enumerate([100, 100, 100, None, None, None])
    ]
    rows = {c.identity: c for c in sel}
    result = measure(rows, sel, ["100", "?", "110", "-", "?", "+"])
    assert result["rate"] == pytest.approx([2 / 3, 2 / 3])
    assert not result["pass_both"]
    with pytest.raises(ValueError):
        measure(rows, sel, ["+"] * 6)


def test_followup_audit_and_corrections(tmp_path):
    from pipeline.accuracy import correct_after_audit, fingerprint, revised
    from pipeline.accuracy_audit import report

    cells = revised()
    review = tmp_path / "review.csv"
    stats = report(Path("records/accuracy-followup.csv"), cells, review_path=review)
    assert stats["frame"] == [85208, 27244]
    assert stats["initial_disagreements"] == 324
    assert stats["sample"]["omission"] == 365
    assert stats["sample"]["gap_unknown"] == 74
    assert stats["rate"] == pytest.approx([14 / 800, 0.0427369739])
    assert stats["pass_both"] and stats["price"]["pass_both"]
    assert not stats["volume"]["pass_both"]
    rows = list(ledger(review))
    assert len(rows) == 4000
    changed = [
        r
        for r in rows
        if r["value_at_audit"] and r["decision"] not in ("?", r["value_at_audit"])
    ]
    assert len(changed) == 5
    correct_after_audit(cells)
    assert sum(c.method == "post_audit" for c in cells.values()) == 11
    assert all(
        c.value == c.original for c in cells.values() if c.original and not c.volume
    )
    for r in changed:
        c = cells[r["id"], r["field"], r["month"], int(r["step"])]
        assert c.value == int(r["decision"])
    assert fingerprint(cells) != stats["audit_sha256"]
    with pytest.raises(ValueError, match="version"):
        report(Path("records/accuracy-followup.csv"), cells)
