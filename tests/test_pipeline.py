import json
import sqlite3
from pathlib import Path

import pytest

from pipeline.catalog import digest, dump, index, ingest
from pipeline.export import number, rows, sections, ticks
from pipeline.fetch import matches, tasks, verify


@pytest.mark.parametrize(
    "source,expected",
    [
        ("廿四", 24),
        ("四十一萬千二百", 411200),
        ("二十九萬二千五百", 292500),
        ("十", 10),
    ],
)
def test_numbers(source, expected):
    assert number(source) == expected


@pytest.mark.parametrize(
    "raw,value",
    [
        ("四十七圓九十五錢", 47950),
        ("五十圓", 50000),
        ("四十八圓○七錢", 48070),
        ("不出來", None),
        ("……", None),
        ("五十圓□十七錢", None),
    ],
)
def test_quotes(raw, value):
    assert ticks(raw) == value


@pytest.mark.parametrize(
    "bad", ["五十錢", "四十圓百錢", "四十圓三四五錢", "四十圓八十十錢"]
)
def test_invalid(bad):
    with pytest.raises(ValueError):
        ticks(bad)


def test_transactions(tmp_path):
    db = sqlite3.connect(":memory:")
    for name, id in [("midu-index", "CNTS-1"), ("midu-review", "CNTS-2")]:
        (tmp_path / (name + ".csv")).write_text(
            "발행일,신문명,지면,기사제목,분류,원문링크\n19191220,매일신보,2면 8단,仁川期米,인천기미,https://www.nl.go.kr/newspaper/detail.do?content_id="
            + id
            + "\n"
        )
    for _ in range(2):
        ingest(tmp_path, db)
    assert tasks(db, "1919-12", "매일신보") == ["CNTS-1:2", "CNTS-2:2"]
    (tmp_path / "midu-review.csv").write_bytes(
        (tmp_path / "midu-index.csv").read_bytes()
    )
    with pytest.raises(sqlite3.IntegrityError):
        ingest(tmp_path, db)
    assert len(index(db)) == 2


def test_detect_page():
    url = "https://viewer.nl.go.kr/nlmivs/view_image.jsp?page=2"
    assert matches(url, 2) and not matches(url, 1)
    assert not matches(url.replace("viewer", "invalid"), 2)
    with pytest.raises(OSError):
        verify(b"<html>error</html>")


def test_sections():
    a = rows("records/sections.csv")
    with pytest.raises(ValueError):
        sections(a + [a[0]])
    with pytest.raises(ValueError):
        sections([{**a[0], "s1": "-1"}])


def test_snapshot():
    path = Path("public/data")
    meta = json.loads((path / "manifest.json").read_text())
    assert meta["releaseId"] == digest(dump(meta["files"]))[:16]
    files = {}
    for name, item in meta["files"].items():
        raw = (path / item["path"]).read_bytes()
        assert digest(raw) == item["sha256"] and len(raw) == item["bytes"]
        files[name] = json.loads(raw)
        assert len(files[name]) == item["count"]
    ids = {a[0]: a[1] for a in files["news"]}
    assert len(ids) == len(files["news"]) >= 25203
    expect = sections(rows("records/sections.csv"))
    assert len(files["quotes"]) >= 700
    assert sorted({q["date"] for q in files["quotes"]}) == [
        q["date"] for q in files["quotes"]
    ]
    assert len(files["events"]) == 392
    for q in files["quotes"]:
        assert (
            q["quality"] in {"draft", "machine", "reviewed"}
            and q["date"] <= ids[q["id"]]
        )
        if q.get("reported"):
            o, h, l, c = q["reported"]
            assert o > 0 and not q["sections"] and not any(q["ticks"])
            if q["kind"] in ("issue", "dispatch"):
                assert h is l is c is None
            elif q["id"] == "CNTS-00094137920":
                assert q["reported"] == [29520, None, 29300, 29750]
            else:
                assert l <= min(o, c) <= max(o, c) <= h
        elif q.get("basis") == "publication":
            assert ids[q["id"]] == q["date"] and q["sections"] == q["sessions"][2]
            assert all(len(col) in (7, 10) for col in q["sessions"])
            for k, series in enumerate(q["sessions"]):
                assert q["ticks"][k] == next(
                    (x for x in reversed(series) if x is not None), None
                )
        else:
            assert q["ticks"] == list(map(ticks, q["raw"]))
            if q.get("basis") == "average":
                assert all(v is None for v in q["ticks"]) and len(q["sections"]) == 5
            if q["id"] in expect:
                assert q["sections"] == expect[q["id"]]
            else:
                assert len(q["sections"]) in (5, 6)
        assert all(
            n is None or n > 0 and n % 10 == 0 for n in q["ticks"] + q["sections"]
        )
        assert digest((Path("public") / q["image"]).read_bytes()) == q["imageSha"]
    assert len(files["notes"]) == 6
    assert all(
        (n["ticks"] is None) == (n["state"] == "no_trade") for n in files["notes"]
    )
    assert files["notes"][0]["date"] == "1919-12-18"
    assert (
        next(q["date"] for q in files["quotes"] if q["id"] == files["notes"][0]["id"])
        == "1919-12-19"
    )


def test_full_verification_does_not_trust_previous_size(tmp_path):
    from pipeline.inventory import inventory

    db = sqlite3.connect(":memory:")
    db.execute("create table article(id text, category text)")
    db.execute("insert into article values ('CNTS-123', '시세')")
    raw = b"original"
    page = tmp_path / (digest(raw) + ".jpg")
    page.write_bytes(raw)
    meta = tmp_path / "CNTS-123-2.json"
    meta.write_text(
        json.dumps(
            {
                "id": "CNTS-123",
                "hash": digest(raw),
                "viewerPage": 2,
                "width": 15,
                "height": 15,
                "areas": {"CNTS-123": [2, [[0, 0], [1, 5], [6, 1]]]},
            }
        )
    )
    inventory(db, tmp_path, verify=True)
    page.write_bytes(b"modified")
    assert page.stat().st_size == len(raw)
    with pytest.raises(ValueError):
        inventory(db, tmp_path, verify=True)
    page.unlink()
    with pytest.raises(FileNotFoundError):
        inventory(db, tmp_path, verify=True)
    meta.unlink()
    with pytest.raises(FileNotFoundError):
        inventory(db, tmp_path, verify=True)


def test_release_reader_rejects_corruption(tmp_path):
    from pipeline.catalog import publish, read_release

    files = {"sample": publish(tmp_path, "sample", [1])}
    manifest = tmp_path / "manifest.json"
    manifest.write_bytes(
        dump(
            {
                "files": files,
                "releaseId": digest(dump(files))[:16],
                "schemaVersion": "1-preview",
            }
        )
    )
    assert read_release(tmp_path)[1]["sample"] == [1]
    (tmp_path / files["sample"]["path"]).write_text("[2]")
    with pytest.raises(ValueError, match="sample"):
        read_release(tmp_path)
    manifest.write_bytes(
        dump({"files": files, "releaseId": "stale", "schemaVersion": "1-preview"})
    )
    with pytest.raises(ValueError, match="manifest"):
        read_release(tmp_path)
