from copy import deepcopy
from pathlib import Path

import pytest

from pipeline.archive import raw_prices
from pipeline.catalog import read_release
from pipeline.export import rows
from pipeline.morning import merge


def test_bridge_all_months_keep_the_source_axis_and_first_price():
    _, data = read_release(Path("public/data"))
    news = {a[0]: a for a in data["news"]}
    quotes = [q for q in data["quotes"] if "1927" <= q["date"] < "1932"]
    first = [q for q in data["first"] if "1927" <= q["date"] < "1932"]
    assert len({q["date"][:7] for q in quotes}) == 60
    assert len(first) == 1354
    for q in quotes:
        assert news[q["id"]][1:3] == [q["date"], "조선신문"]
        assert q["basis"] == "publication"
        assert q["sections"] == q["sessions"][2]
        assert q["sections"][q["steps"][2] - 1] == q["ticks"][2]
        assert not any(q["sections"][q["steps"][2] :])
    a = next(q for q in quotes if q["date"] == "1927-06-01")
    b = next(q for q in first if q["date"] == "1927-05-31")
    assert a["id"] != b["id"] and news[b["id"]][1] == a["date"]
    assert (
        a["sections"]
        == b["sections"]
        == [34790, 34750, 34700, 34640, 34690, 34700, 34700, 34700, 34690, 34670]
    )
    assert [row[3] for row in raw_prices(b)] == b["sections"]
    # Published disagreement in the tenth column remains visible.
    assert (
        next(q for q in data["quotes"] if q["id"] == "CNTS-00108898405")["sections"][-1]
        == 19970
    )
    assert (
        next(q for q in data["first"] if q["id"] == "CNTS-00125923170")["sections"][-1]
        == 19870
    )


def test_all_new_observations_are_backed_by_the_ledger():
    _, data = read_release(Path("public/data"))
    ledger = rows("records/morning.csv")
    released = {q["id"]: q for q in data["quotes"] + data["first"]}
    pubs = {a[0]: a[1] for a in data["news"]}
    assert len(ledger) == len({r["id"] for r in ledger})
    for r in ledger:
        q = released[r["id"]]
        assert r["hash"] == q["hash"] and r["pub"] == pubs[r["id"]]
        assert [int(v) for v in r["rect"].split()] == q["rect"]
        assert [None if v == "-" else int(v) * 10 for v in r["sections"].split()] == q[
            "sections"
        ]
        if q["basis"] == "first":
            assert q["date"] <= r["pub"] and q["sections"][0] == q["ticks"][2]
            assert q["abbreviated"] == list(map(int, r["abbreviated"].split()))
            assert len(q["sections"]) == 10 and all(q["sections"])


def test_reject_price_replacement_unanchored_abbreviation_or_wrong_issue():
    r = {
        "id": "key",
        "pub": "1928-01-12",
        "hash": "sha",
        "rect": "0 1 9 10",
        "sections": "2580 2581 2582 2582 2582 2582 2582 2582 2582 2582",
        "abbreviated": "2",
        "method": "",
    }
    base = {
        "id": "key",
        "basis": "first",
        "sections": [25800],
        "hash": "sha",
        "ticks": [None, None, 25800],
        "rect": [1, 1, 9, 10],
    }
    for change in [
        {"abbreviated": "1"},
        {"pub": "1928-01-11"},
        {"hash": "other"},
        {"sections": r["sections"].replace("2581", "2681")},
        {"sections": r["sections"].replace("2582", "-")},
        {"sections": r["sections"].replace("2580", "2581")},
    ]:
        with pytest.raises(ValueError):
            merge(
                {**r, **change},
                deepcopy(base),
                r["pub"],
                "경성일보",
                "sha",
                "期米(十一日)",
            )
