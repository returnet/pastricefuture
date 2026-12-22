from collections import Counter
from pathlib import Path

import pytest

from pipeline.catalog import read_release
from pipeline.merge import build, combine


def test_projection_preserves_the_markets_and_never_adds_turnover():
    _, data = read_release(Path("public/data"))
    rows = data["merged"]
    assert rows == build(data["quotes"], data["first"], data["news"])
    assert len(rows) == 5022
    assert sorted({q["date"] for q in rows}) == [q["date"] for q in rows]
    assert Counter(q.get("match") for q in rows) == {
        None: 3314,
        "aligned": 1391,
        "opening": 282,
        "price": 30,
        "date": 5,
    }
    by_id = {q["id"]: q for q in data["quotes"] + data["first"]}
    articles = {a[0]: a for a in data["news"]}
    for row in rows:
        src = by_id[row["id"]]
        assert row["date"] <= articles[src["id"]][1]
        if row["axis"] == "publication":
            assert row["date"] == src["date"] and src["basis"] == "publication"
        if "peer" not in row or row["match"] in ("price", "date"):
            assert (row["sections"], row["volume"]) == (src["sections"], src["volume"])
            continue
        peer = by_id[row["peer"]]
        assert src["date"] == row["date"] and articles[src["id"]][1] == peer["date"]
        assert (
            articles[src["id"]][2] == "경성일보"
            and articles[peer["id"]][2] == "조선신문"
        )
        assert peer["sections"] == peer["sessions"][2]
        for i, v in enumerate(row["sections"]):
            k = src["sections"][i] if i < len(src["sections"]) else None
            c = peer["sections"][i]
            if k and c and k != c:
                assert i + 1 in row["disputed"] and v is None
            else:
                assert v == (k or c)
        if row.get("turnover") == "conflict":
            assert row["volume"] is None
        else:
            assert row["volume"] in (src["volume"], peer["volume"])
            if src["volume"] and peer["volume"] and src["volume"] != peer["volume"]:
                assert row["turnover"] == "reread"


def test_reject_neighboring_markets_and_wrong_dates():
    k = {
        "id": "k",
        "market": "朝取仁川",
        "date": "1932-02-01",
        "volume": 30000,
        "sections": [12300],
        "basis": "first",
    }
    c = {
        "id": "c",
        "market": "朝取期米",
        "basis": "publication",
        "date": "1932-02-02",
        "sections": [12300] * 10,
        "volume": 32000,
    }
    c["sessions"] = [[], [], c["sections"]]
    assert combine(k, c, "1932-01-31")["match"] == "date"
    assert combine(k, c, None)["volume"] is None
    with pytest.raises(ValueError):
        combine(k, c, None, 62000)
    for market in ["釜山期米", "群山期米", "東京期米", "大阪期米"]:
        with pytest.raises(ValueError):
            combine(k, dict(c, market=market), None)
        with pytest.raises(ValueError):
            combine(dict(k, market=market), c, None)
