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
    assert sum(q["volume"] is not None for q in all_rows) == 88 + len(added)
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
