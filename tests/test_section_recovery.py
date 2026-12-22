from pathlib import Path

import pytest

from pipeline.archive import complete, partial_candle
from pipeline.catalog import read_release
from pipeline.export import rows
from pipeline.morning import extend


@pytest.mark.parametrize("length,minimum", [(5, 3), (6, 3), (7, 4), (10, 5)])
def test_partial_coverage_threshold(length, minimum):
    q = {"sections": [None] + [22910] * (minimum - 1) + [None] * (length - minimum)}
    assert not complete(q) and not partial_candle(q)
    q["sections"][-1] = 22920
    assert not complete(q) and partial_candle(q)
    q["sections"] = [22900] * length
    assert complete(q) and not partial_candle(q)
    assert not partial_candle({"sections": [22900]})
    assert not complete({"sections": [22900]})


def test_every_extra_section_matches_its_scan_and_ledger():
    _, data = read_release(Path("public/data"))
    records = {r["id"]: r for r in data["quotes"] + data["first"]}
    news = {a[0]: a[1] for a in data["news"]}
    seen = set()
    for r in rows("records/section-recovery.csv"):
        key = r["id"]
        q = records[key]
        k = ["near", "middle", "far"].index(r["contract"])
        assert (key, k) not in seen
        seen.add((key, k))
        assert (news[key], q["hash"], q["rect"]) == (
            r["pub"],
            r["hash"],
            list(map(int, r["rect"].split())),
        )
        col = q["sessions"][k] if q.get("sessions") else q["sections"]
        for j, (v, code) in enumerate(zip(col, r["jeon"].split(), strict=True), 1):
            assert (code != "-") == (j in q["recovered"][str(k)])
            if code != "-":
                assert v == int(code) * 10
        if q["basis"] == "first":
            assert (
                q["ticks"][2] == col[0]
                and col[0]
                and not r["jeon"].split()[0].isdigit()
            )
            assert q["abbreviated"] == list(map(int, r["abbreviated"].split()))
        else:
            end = max(j for j, v in enumerate(col, 1) if v)
            assert q["ticks"][k] == col[end - 1] and q["steps"][k] == end


def test_first_extension_cannot_replace_opening_or_change_unit():
    q = {
        "id": "k",
        "date": "1929-01-18",
        "basis": "first",
        "hash": "h",
        "sections": [26050],
        "rect": [2, 3, 8, 9],
    }
    r = {
        "id": "k",
        "pub": "1929-01-19",
        "hash": "h",
        "rect": "1 3 8 9",
        "contract": "far",
        "jeon": "- 2610 - - - - - - - -",
        "abbreviated": "2",
        "review": "",
        "paired": "",
    }
    src = (r["pub"], "경성일보", "h", "期米")
    for changes in [
        {"jeon": "2605 2610 - - - - - - - -"},
        {"jeon": "- 2710 - - - - - - - -"},
        {"rect": "1 4 8 9"},
        {"pub": "1929-01-18"},
        {"contract": "middle"},
        {"abbreviated": "3"},
    ]:
        with pytest.raises(ValueError):
            extend(q, {**r, **changes}, src)
    extend(q, r, src)
    assert q["sections"] == [26050, 26100] + [None] * 8
    assert not partial_candle(q)
