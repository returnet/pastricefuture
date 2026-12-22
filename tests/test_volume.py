from pathlib import Path

import pytest

from pipeline.catalog import read_release
from pipeline.volume import attach, reading, records


def test_volume_provenance_and_index():
    root = Path("public/data")
    _, data = read_release(root)
    all_rows = data["quotes"] + data["first"]
    attach(all_rows, data["news"], root, check=True)
    added = [q for q in all_rows if "volumeProof" in q]
    assert len(added) == len({tuple(q["volumeProof"]) for q in added}) == len(records())
    assert sum(q["volume"] is not None for q in all_rows) == 88 + sum(
        q["volumeMethod"] != "pending" for q in added
    )
    assert all((q["volume"] is None) == (q["volumeMethod"] == "pending") for q in added)
    by_id = {q["id"]: q for q in all_rows}
    assert by_id["CNTS-00094159768"]["volume"] == 86800
    # Same edition date, distinct chart dates. The adjacent 累計 is not turnover.
    assert by_id["CNTS-00120341726"]["date"] == "1928-05-31"
    assert by_id["CNTS-00099217890"]["date"] == "1928-06-01"
    assert (
        by_id["CNTS-00120341726"]["volume"]
        == by_id["CNTS-00099217890"]["volume"]
        == 13500
    )
    assert by_id["CNTS-00120973629"]["volume"] is None
    assert by_id["CNTS-00094074865"]["volume"] == 124850
    # A valid sheet cannot be reassigned to a different source.
    by_id["CNTS-00120973629"]["volumeProof"] = added[0]["volumeProof"]
    with pytest.raises(ValueError, match="unlinked"):
        attach(all_rows, data["news"], root, check=True)


def test_volume_cannot_move_between_issues_or_series():
    r = records()["CNTS-00120341726"]
    q = {"id": r["id"], "hash": r["hash"], "date": r["date"], "basis": "first"}
    source = [r["pub"], r["paper"]]
    for key, value in (
        ("hash", "changed"),
        ("date", r["pub"]),
        ("basis", "publication"),
        ("id", "other"),
    ):
        with pytest.raises(ValueError):
            reading(dict(q, **{key: value}), source, r, "sheet", 0)
    with pytest.raises(ValueError):
        reading(q, [r["date"], r["paper"]], r, "sheet", 0)


def test_volume_validation_uses_both_papers_and_counts_abstentions():
    import csv
    from collections import Counter

    _, data = read_release(Path("public/data"))
    sources = {r["id"]: r for r in data["first"] + data["quotes"]}
    with Path("records/volume-validation.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    cohort = {r["id"]: r for r in rows}
    assert len(rows) == len(cohort) == 634
    pairs = [r for r in data["merged"] if r["id"] in cohort]
    assert len(pairs) == 317
    for row in pairs:
        a, b = (sources[row[k]] for k in ("id", "peer"))
        assert b["id"] in cohort
        assert (
            len(a["sections"]) == 10
            and None not in a["sections"]
            and a["sections"] == b["sections"]
        )
        assert cohort[a["id"]]["pub"] == cohort[b["id"]]["pub"]
    assert Counter(r["status"] for r in rows) == {
        "keep": 559,
        "hold": 21,
        "correct": 54,
    }
    assert sum(r["before"] != r["validation"] for r in rows) == 72
    assert sum(not r["after"] or r["after"] != r["validation"] for r in rows) == 31
    for key, r in cohort.items():
        src = sources[key]
        assert src["hash"] == r["hash"]
        assert src["volume"] == (int(r["released"]) if r["released"] else None)
        assert (not r["released"]) == (src["volumeMethod"] == "pending")
        if r["after"] != r["validation"]:
            assert r["context_no"] and r["context_a"] and r["context_b"]
