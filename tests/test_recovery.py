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
