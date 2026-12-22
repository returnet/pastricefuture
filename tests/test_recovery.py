import json
from pathlib import Path

import pytest

from pipeline.adjudicate import assess, proposal
from pipeline.bulk import outline
from pipeline.export import rows
from pipeline.publication import extract


def test_viewer_page_does_not_assume_print_number():
    source = "var currentPage = 1; tocListSelect('4', '(1,2),(100,2),(100,500),(1,500)=CNTS-123')"
    result = outline(source, "CNTS-123")
    assert result["viewerPage"] == 4
    assert result["areas"]["CNTS-123"][1][2] == (100, 500)


def test_damaged_unit_requires_peer_and_time_support():
    v = proposal({"text": "一節四十七□三十五錢", "p": [99] * 10}, "一節")
    assert v["unit"] == "圓" and v["value"] == 47350
    assert assess(v, [47000, 47500], [48100, 46500]) == "unit_context"
    assert assess(v, [47000, 47500], []) == "unit_review"
    assert assess(v, [31000, 31000], [31800, 31200]) == "anomaly"


@pytest.mark.parametrize(
    "text",
    [
        "一節四十七□三十五□",
        "一節四十七圓□十五錢",
        "一節四十七○三十五錢",
        "二節四十七圓三十五錢",
    ],
)
def test_never_guess_a_digit_or_a_different_session(text):
    assert proposal({"text": text, "p": [99] * len(text)}, "一節") is None


def test_crop_market_mismatch():
    assert extract({"title": "大阪期米", "score": 1, "slope": 0}) is None
    assert extract({"title": "朝取期米俵合", "score": 1, "slope": 0}) is None


def test_comparison():
    table = next(
        r
        for r in json.loads(Path("records/bulletins.json").read_text())
        if r["id"] == "CNTS-00088346616"
    )
    assert table["trade"] == "1925-09-14" and table["date"] == "1925-09-15"
    assert table["other"] == "CNTS-00118699296"
    for r in rows("records/comparison.csv"):
        assert table["sessions"][{"선한": 2, "중한": 1}[r["contract"]]] == list(
            map(int, r["ticks"].split())
        )


def test_viewer_falls_back_to_its_actual_page_for_supplements():
    source = "var currentPage = 4; var vol_maxpage = \"4\"; tocListSelect('6', '(1,2),(100,2),(100,500),(1,500)=CNTS-123')"
    result = outline(source, "CNTS-123")
    assert result["viewerPage"] == 4 and result["areas"]["CNTS-123"][0] == 6


def test_restore_without_wiki():
    import sqlite3

    from pipeline.restore import restore

    with sqlite3.connect(":memory:") as db:
        count = restore(db, Path("public/data"))
        assert count == restore(db, Path("public/data"))
        assert count == db.execute("select count(*) from article").fetchone()[0]


@pytest.mark.parametrize(
    "pub,title,expected",
    [
        ("1930-06-01", "期米(卅一日)", "1930-05-31"),
        ("1932-03-27", "期米(卄六日)", "1932-03-26"),
        ("1927-03-02", "期米(一日)", "1927-03-01"),
        ("1928-03-01", "期米(廿九日)", "1928-02-29"),
        ("1931-03-01", "期米(廿九日)", None),
        ("1931-03-02", "期米", None),
    ],
)
def test_keijo_date(pub, title, expected):
    from pipeline.keijo_digits import as_day

    assert as_day(pub, title) == expected


def test_early_and_first_tracks():
    meta = json.loads(Path("public/data/manifest.json").read_text())

    def get(name):
        return json.loads(
            (Path("public/data") / meta["files"][name]["path"]).read_text()
        )

    first = get("first")
    assert first and len(first) == len({r["date"] for r in first})
    dates = {r[0]: r[1] for r in get("news")}
    for v in first:
        assert v["basis"] == "first" and v["date"] <= dates[v["id"]]
        assert v["ticks"][:2] == [None, None] and v["sections"][0] == v["ticks"][2]
        assert len(v["sections"]) in (1, 10)
        assert all(p is None or p > 0 for p in v["sections"])
        if len(v["sections"]) == 10:
            assert any(v["sections"][1:])
        assert v["sections"][0] > 0
        assert (Path("public") / v["image"]).exists()
    early = [r for r in get("quotes") if r.get("basis") == "average"]
    assert len(early) == len(
        [
            line
            for line in Path("records/average.txt").read_text().splitlines()
            if line and not line.startswith("#")
        ]
    )
    assert all(len(v["sections"]) == 5 for v in early)


def test_reread_unit_context_cannot_reinforce_itself():
    from pipeline.adjudicate import adjudicate, reread

    damaged = reread("四十七圓三十五□")
    assert damaged["value"] == 47350 and damaged["unit"] == "錢"
    assert damaged["source"] == "四十七圓三十五□"
    with pytest.raises(ValueError):
        reread("四十七圓三十□錢")
    with pytest.raises(ValueError):
        reread("四十七□三十五□")
    same = reread("四十七圓二十錢")
    before = ({"day": "1919-12-01"}, [same])
    after = ({"day": "1919-12-03"}, [same])
    day = {"day": "1919-12-02"}
    for untrusted in (damaged, reread("?"), dict(same, conflict=True)):
        readings = [before, (day, [damaged, same, untrusted]), after]
        _, fields, states = list(adjudicate(readings))[1]
        assert fields[0] is None and states[0] == "unit_review"
    result = list(adjudicate([before, (day, [damaged, same, same]), after]))[1]
    assert result[2] == ["unit_context", "reread", "reread"]


def test_market_label_pair_on_same_line():
    import numpy as np

    from pipeline.market_check import acceptable, score

    rng = np.random.default_rng(7)
    tile = rng.integers(0, 256, (347, 95), dtype=np.uint8)
    first = tile[70:108, 5:43]
    aligned = tile[190:228, 6:44]
    other = tile[190:228, 50:88]
    assert acceptable("1935-06-11", score(tile, 89, 209, first, aligned))
    assert not acceptable("1935-06-11", score(tile, 89, 209, first, other))


def test_price_digits_must_all_have_scores():
    assert proposal({"text": "一節四十七□三十五錢", "p": [99] * 8}, "一節") is None


def test_maeil_scan_for_missing_page_six():
    source = """var currentPage = 1; var vol_maxpage = "6";
    tocListSelect('6', '(4446,2175),(3118,2175),(3118,2686),(4446,2686),(4446,2175)=CNTS-00094300399')"""
    assert outline(source, "CNTS-00094300399")["viewerPage"] == 4
    assert outline(source.replace("399", "398"), "CNTS-00094300398")["viewerPage"] == 6


def test_first_quote_market_and_last_reading():
    by_id = {r["id"]: r for r in json.loads(Path("records/first.json").read_text())}
    assert by_id["CNTS-00129892483"]["sections"] == [35900]
    assert by_id["CNTS-00126025172"]["rect"][0] > 1000
    assert all(r["date"] < "1939-11-07" for r in by_id.values())
    # The Tokyo quote from the narrow column on this issue must not get published.
    if "CNTS-00128710792" in by_id:
        assert by_id["CNTS-00128710792"]["sections"] != [29560]


def test_pending_metadata_cannot_be_promoted_with_a_different_headline():
    from pipeline.mods import parse

    raw = """<mods><contentsId>CNTS-001</contentsId><dateIssued>19370304</dateIssued>
        <list>4면 8단</list><title>期米(三日)</title><partNumber>第12851號</partNumber>
        <identifier>G701:B-001</identifier></mods>"""
    args = ["CNTS-001", "1937-03-04", "4면 8단", "期米(三日)"]
    assert parse(raw, *args) == ("第12851號", "G701:B-001")
    with pytest.raises(ValueError):
        parse(raw.replace("期米(三日)", ""), *args)
    with pytest.raises(ValueError):
        parse(raw.replace("三日", "四日"), *args)


def test_suspension_and_news_dates():
    meta = json.loads(Path("public/data/manifest.json").read_text())
    quotes = json.loads(
        (Path("public/data") / meta["files"]["quotes"]["path"]).read_text()
    )
    assert not [q for q in quotes if "1919-03-20" <= q["date"] < "1919-06-02"]
    reopening = next(q for q in quotes if q["date"] == "1919-06-02")
    assert reopening["reported"] == [38800, 39500, 38050, 38120]
    events = {
        e["id"]: e for e in json.loads(Path("public/data/events.json").read_text())
    }
    assert events[reopening["id"]]["date"] == "1919-06-03"
    assert events["CNTS-00094068567"]["date"] == "1919-03-31"
    assert events["CNTS-00094068004"]["date"] == "1919-03-22"
    gap = {q["date"][:7] for q in quotes if "1921-07" <= q["date"] < "1924-05"}
    assert len(gap) == 34


def test_reported_price_keeps_its_own_evidence():
    from pipeline.restoration import restore

    r = rows("records/restored.csv")[0]
    sources = {r["id"]: (r["pub"], "매일신보", r["hash"])}
    assert restore(r, sources)["reported"][3] == 38120
    for change in [
        {"day": "1919-06-01"},
        {"high": "3850"},
        {"close": ""},
        {"hash": "wrong"},
        {"kind": "issue"},
    ]:
        with pytest.raises(ValueError):
            restore({**r, **change}, sources)
