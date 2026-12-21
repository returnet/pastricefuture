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
        assert v["ticks"][:2] == [None, None] and v["sections"] == [v["ticks"][2]]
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
