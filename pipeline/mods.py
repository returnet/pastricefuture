"""Cross-check outstanding references against the archive's public MODS records."""

import sqlite3
import time
import unicodedata
from pathlib import Path
from xml.etree import ElementTree

import requests

BASE = "https://www.nl.go.kr/NL/search/mods_view.do?contents_id="
OUT = Path(".cache/mods")


def parse(raw, key, day, pos, title):
    r = ElementTree.fromstring(raw)

    def text(field):
        return r.findtext(".//{*}" + field, "").strip()

    if (
        text("contentsId") != key
        or text("dateIssued") != day.replace("-", "")
        or text("list") != pos
    ):
        raise ValueError("metadata mismatch " + key)

    def clean(s):
        return "".join(c for c in unicodedata.normalize("NFKC", s) if c.isalnum())

    if not clean(text("title")) or clean(text("title")) not in clean(title):
        raise ValueError("headline mismatch " + key)
    return text("partNumber"), text("identifier")


def recover(db):
    OUT.mkdir(exist_ok=True)
    todo = db.execute("""select a.id,pub,pos,title from article a left join evidence e using(id)
        where e.id is null order by pub""").fetchall()
    for attempt in range(2):
        failed = []
        for row in todo:
            key = row[0]
            f = OUT / (key + ".xml")
            if f.exists() and f.stat().st_size:
                parse(f.read_bytes(), *row)
                continue
            time.sleep(0.8)
            resp = requests.get(BASE + key, timeout=30)
            resp.raise_for_status()
            if not resp.content:
                failed.append(row)
                continue
            info = parse(resp.content, *row)
            f.write_bytes(resp.content)
            print(key, *info, flush=True)
        todo = failed
        if not todo:
            break
    print("unresolved", len(todo))


if __name__ == "__main__":
    with sqlite3.connect("file:.cache/midu.sqlite?mode=ro", uri=True) as db:
        recover(db)
