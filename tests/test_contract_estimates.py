import json
from collections import Counter
from datetime import date
from pathlib import Path

from pipeline.contract_estimates import (
    calendar_target,
    estimate,
    exclusions,
    headline_day,
    sessions,
    spacing,
)

DATA = Path("public/data")


def test_estimate_snapshot_and_exclusions():
    files = json.loads((DATA / "manifest.json").read_text())["files"]

    def part(key):
        return json.loads((DATA / files[key]["path"]).read_text())

    news = part("news")
    catalog = {r[0]: r for r in news}
    prices = part("quotes") + part("first")
    confirmed = part("contracts")
    actual = part("estimates")
    assert actual == estimate(confirmed, prices, news, part("events"))
    assert Counter(r["kind"] for r in actual) == {"expiry": 110, "listing": 45}
    assert len({(r["date"][:7], r["kind"]) for r in confirmed + actual}) == len(
        confirmed
    ) + len(actual)
    assert not any("estimate" in r for r in confirmed)
    limits = exclusions()
    for limit in limits:
        pub = catalog[limit["source"]][1][:7]
        assert limit["start"] <= pub <= (limit["end"] or "9999-12")
    for r in actual:
        ref = r["estimate"]
        assert not r["proof"] and r["month"] is None
        assert catalog[ref["source"]][1:4] == [ref["pub"], ref["paper"], ref["pos"]]
        assert r["date"] <= ref["pub"]
        assert date.fromisoformat(r["date"]).weekday() != 6
        assert not any(
            window["start"] <= r["date"][:7] <= (window["end"] or "9999-12")
            for window in limits
        )
    assert not any(
        r["date"] in {"1920-05-01", "1925-09-29", "1936-02-28"} for r in actual
    )
    assert any(r["date"] == "1927-06-01" for r in actual)


def test_no_estimates_during_disruptions_even_with_apparent_prices():
    days = [
        "1919-03-29",
        "1919-04-01",
        "1919-05-01",
        "1919-06-02",
        "1925-09-29",
        "1936-02-28",
        "1937-08-30",
        "1939-09-29",
        "1939-11-01",
        "1927-06-01",
    ]
    quotes = [{"id": day, "date": day, "ticks": [100]} for day in days]
    news = [[day, day, "매일신보", "2면", "仁川期米"] for day in days]
    assert [r["date"] for r in estimate([], quotes, news, [])] == ["1927-06-01"]
    event = {"date": "1927-06-03", "category": "market", "title": "인천 거래 중단"}
    assert estimate([], quotes, news, [event]) == []


def test_session_needs_a_trading_date_and_must_not_be_halted():
    assert headline_day("1927-04-01", "期米(卅日)") == date(1927, 3, 30)
    assert headline_day("1927-04-07", "期米(一日)") is None
    price = {"id": "q", "date": "1927-06-01", "ticks": [1]}
    news = [["q", "1927-06-02", "조선신문", "4면", "仁川期米"]]
    assert not sessions([{**price, "basis": "publication"}], news)
    assert not sessions([{**price, "ticks": [None]}], news)
    assert not sessions([], [["other", "1927-06-02", "조선신문", "3면", "期米(一日)"]])
    news.append(["halt", "1927-06-02", "조선신문", "4면", "期米(一日), 仁取臨時休會"])
    assert not sessions([price], news)


def test_session_calendar_and_spacing():
    assert calendar_target(1928, 4, "listing") == date(1928, 4, 2)
    assert calendar_target(1935, 4, "expiry") == date(1935, 4, 27)
    assert calendar_target(1936, 12, "expiry") == date(1936, 12, 19)
    assert calendar_target(1928, 2, "expiry") == date(1928, 2, 28)
    assert not spacing(
        date(1927, 6, 1), "listing", {("1927-05", "listing"): date(1927, 5, 22)}
    )
    assert not spacing(
        date(1927, 6, 1), "listing", {("1927-06", "expiry"): date(1927, 6, 3)}
    )
    assert spacing(
        date(1936, 12, 19), "expiry", {("1937-01", "expiry"): date(1937, 1, 29)}
    )
