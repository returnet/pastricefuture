import json
from collections import Counter

import pytest

from pipeline.events import CATEGORIES, PUBLIC, build, event, read


def test_curated_events():
    rows = read()
    expected = build(rows)
    dates = [r["date"] for r in expected]
    assert json.loads(PUBLIC.read_text(encoding="utf-8")) == expected
    assert {r["category"] for r in expected} == CATEGORIES
    assert Counter(r["basis"] for r in expected) == {"article": 6, "headline": 385}
    assert all(r["url"].endswith("content_id=" + r["id"]) for r in expected)
    assert len({day[:7] for day in dates}) == 282
    assert max(Counter(dates).values()) <= 3
    assert len({r["title"] for r in expected}) == len(expected)
    assert all("price" not in r for r in expected)


def test_publication_date_preserves_past_and_future_references():
    by_id = {e["id"]: e for e in build(read())}
    assert by_id["CNTS-00094989140"]["date"] == "1939-11-08"
    assert "昨日" in by_id["CNTS-00094989140"]["original"]
    assert by_id["CNTS-00095000737"]["date"] == "1940-01-13"
    assert "二月一日" in by_id["CNTS-00095000737"]["original"]
    assert by_id["CNTS-00094086903"]["date"] == "1919-12-27"
    assert by_id["CNTS-00094085569"]["category"] == "society"


@pytest.mark.parametrize(
    "changes",
    [
        {"id": "CNTS-123"},
        {"pub": "1919123"},
        {"pub": "19190229"},
        {"pub": "19500201"},
        {"title": " "},
        {"paper": ""},
        {"position": " "},
        {"headline": ""},
        {"category": "other"},
    ],
)
def test_invalid_event(changes):
    with pytest.raises(ValueError):
        event({**read()[0], **changes})


def test_collision_and_day_limit():
    a = read()[0]
    with pytest.raises(ValueError, match="duplicate"):
        build([a, a])
    with pytest.raises(ValueError, match="three"):
        build([dict(a, id=f"CNTS-{i:011d}") for i in range(4)])
