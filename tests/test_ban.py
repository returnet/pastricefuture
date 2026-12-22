import hashlib
import json
import re
from pathlib import Path

from pipeline.ban import build

DATA = Path("public/data")
IMAGES = Path("public/clippings")


def test_ban_release():
    rows = build()
    files = json.loads((DATA / "manifest.json").read_text())["files"]
    raw = (DATA / files["ban"]["path"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == files["ban"]["sha256"]
    assert json.loads(raw) == rows
    assert len(rows) == len({r["key"] for r in rows}) == 96
    assert all("local" not in r and "extra" not in r for r in rows)
    assert all(r["url"].startswith("https://") for r in rows)
    assert sum(bool(r.get("modern")) for r in rows) == 59
    dates = [r["date"] for r in rows if r["timeline"]]
    assert dates == sorted(dates)
    assert len(dates) == 34 and len(set(dates)) == 28
    assert {r["category"] for r in rows if r["timeline"]} == {"인물"}
    months = {
        q["date"][:7]
        for key in ("quotes", "first")
        for q in json.loads((DATA / files[key]["path"]).read_text())
    }
    assert all(d[:7] in months for d in dates)
    note = Path("docs/ban-bokchang.md").read_text()
    refs = set(re.findall(r"\]\[([^\]]+)\]", note))
    assert refs - {r["key"] for r in rows} == {"p19", "p22", "p25"}


def test_ban_clips():
    clips = json.loads((IMAGES / "sources.json").read_text())
    ids = [r["key"] for r in build() if r["timeline"] and r["key"].startswith("CNTS-")]
    assert len(ids) == 8
    for key in ids:
        buf = (IMAGES / (key + ".webp")).read_bytes()
        assert hashlib.sha256(buf).hexdigest() == clips[key]["imageSha"]
