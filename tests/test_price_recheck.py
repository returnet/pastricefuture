import csv
from collections import Counter
from pathlib import Path

from pipeline.archive import partial_candle, raw_prices
from pipeline.catalog import read_release


def ledger(name):
    with Path("records", name + ".csv").open() as f:
        return list(csv.DictReader(f))


def cell(r):
    return r["id"], r["contract"], r["step"]


def test_followup_cohorts_and_sources():
    _, data = read_release(Path("public/data"))
    news = {r[0]: r[1] for r in data["news"]}
    by = {q["id"]: q for q in data["quotes"] + data["first"]}
    previous = {cell(r) for r in ledger("print-corrections") if r["field"] == "price"}
    flags = {cell(r) for r in ledger("price-flags-69b6301cb735fb8a")}
    screen = ledger("price-screen")
    assert Counter(r["cohort"] for r in screen) == {"control": 100, "flag": 709}
    assert len({cell(r) for r in screen}) == len(screen)
    assert {cell(r) for r in screen if r["cohort"] == "flag"} == flags - previous
    assert not {cell(r) for r in screen if r["cohort"] == "control"} & flags
    edits = ledger("price-recheck")
    changes = {cell(r): r for r in edits}
    assert len(edits) == len(changes)
    assert Counter(r["basis"] for r in edits) == {"direct": 36, "abbreviated": 9}
    for r in edits:
        key, k, j = cell(r)
        q = by[key]
        assert (news[key], q["hash"]) == (r["pub"], r["hash"])
        v = int(r["after"])
        assert v != int(r["before"]) and r["note"]
        if r["basis"] == "direct":
            assert cell(r) in flags - previous
        else:
            assert int(j) in q["abbreviated"]
            assert v % 100 == int(r["before"]) % 100
            assert v // 100 == int(changes[key, k, "1"]["after"]) // 100
        col = q["sessions"][int(k)] if "sessions" in q else q["sections"]
        assert col[int(j) - 1] == v * 10
    panel = {cell(r): r for r in ledger("panel-corrections")}
    for r in screen:
        key, k, j = cell(r)
        q = by[key]
        col = q["sessions"][int(k)] if "sessions" in q else q["sections"]
        edit = changes.get(cell(r)) or panel.get(cell(r))
        if edit:
            assert r["before"] == edit["before"]
            assert col[int(j) - 1] == int(edit["after"]) * 10
        else:
            assert col[int(j) - 1] == int(r["before"]) * 10


def test_corrected_units_preserve_missing_sections_and_repeated_precision():
    _, data = read_release(Path("public/data"))
    by = {q["date"]: q for q in data["merged"]}
    assert (
        by["1929-09-02"]["sections"] == [21350, 21430, 21470, 21400, 21300] + [None] * 5
    )
    assert by["1929-09-06"]["sections"] == [21060] + [None] * 4 + [
        21150,
        21100,
        21100,
        21100,
        21130,
    ]
    assert by["1936-06-16"]["sections"] == [32440]


def test_panel_revisions_and_volume_conflicts():
    _, data = read_release(Path("public/data"))
    by = {q["id"]: q for q in data["quotes"] + data["first"]}
    days = {q["date"]: q for q in data["merged"]}
    assert days["1934-04-17"]["sections"] == [
        22450,
        22400,
        22490,
        22470,
        22470,
        22450,
        22430,
        22400,
        22360,
        22370,
    ]
    assert partial_candle(days["1921-09-01"])
    assert list(raw_prices(by["CNTS-00094137920"]))[1][3:] == (None, None, "hold")
    assert days["1921-09-01"]["reported"] == [29520, None, 29300, 29750]
    assert by["CNTS-00120247356"]["volume"] == 4430
    assert days["1927-12-26"]["turnover"] == "conflict"
    assert days["1927-12-26"]["volume"] is None
    assert days["1927-06-25"]["turnover"] == "both"
    assert days["1927-06-25"]["volume"] == 35200
    assert sum(day["volume"] is not None for day in days.values()) == 3459
