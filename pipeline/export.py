"""Build a preview snapshot. Never promote draft transcriptions to verified data."""

import argparse
import csv
import json
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from PIL import Image

from pipeline.catalog import digest, dump, index, publish

DIGITS = "〇一二三四五六七八九"


def number(s):
    s = s.replace("廿", "二十").replace("○", "〇")
    if not s:
        raise ValueError("missing number")
    val = 0
    for char, scale in zip("萬千百十", [10000, 1000, 100, 10]):
        if char in s:
            left, s = s.split(char)
            if scale == 10000 and left:
                factor = number(left)
            elif not left:
                factor = 1
            elif len(left) == 1:
                factor = DIGITS.index(left)
            else:
                raise ValueError(left)
            val += factor * scale
    if len(s) > 1 and not (s.startswith("〇") and len(s) == 2):
        raise ValueError(s)
    return val + (DIGITS.index(s[-1]) if s else 0)


def ticks(raw):
    if raw in ("", "……", "不出來") or "□" in raw:
        return None
    m = re.fullmatch("(.+?)圓(?:(.+?)錢)?", raw)
    if not m:
        raise ValueError(raw)
    jeon = number(m[2]) if m[2] else 0
    if jeon >= 100:
        raise ValueError(raw)
    return 1000 * number(m[1]) + 10 * jeon


def rows(path):
    with Path(path).open(encoding="utf-8-sig") as fp:
        return list(csv.DictReader(fp))


def table(r, article, cache, output):
    ident = r["id"]
    if (
        article[2] != "매일신보"
        or not article[3].startswith("2면")
        or not article[1].startswith("1919-12")
    ):
        raise ValueError(ident)
    # The printed day in the table may differ from the narrative on the same page.
    trade = date(1919, 12, number(r["day"]))
    if not 0 <= (date.fromisoformat(article[1]) - trade).days <= 7:
        raise ValueError(trade)
    raw = [r[k] for k in ["near", "middle", "far"]]
    prices = [ticks(v) for v in raw]
    if any(v is not None and v <= 0 for v in prices):
        raise ValueError(raw)
    volume = None if "□" in r["volume"] else number(r["volume"].removesuffix("石"))
    src = json.loads((cache / (ident + "-2.json")).read_text())
    sha = src["hash"]
    path = cache / (sha + ".jpg")
    if (
        src["id"] != ident
        or src["page"] != 2
        or not sha.startswith(r["hash"])
        or digest(path.read_bytes()) != sha
    ):
        raise ValueError(ident)
    x, y = int(r["x"]), int(r["y"])
    rect = [x, y, x + 615, y + 550]
    with Image.open(path) as im:
        if x < 0 or y < 0 or rect[2] > im.width or rect[3] > im.height:
            raise ValueError(rect)
        crop = im.crop(rect)
        name = ident + ".webp"
        crop.save(output / name, quality=92)
    return {
        "id": ident,
        "date": str(trade),
        "ticks": prices,
        "raw": raw,
        "volume": volume,
        "volumeRaw": r["volume"],
        "image": "evidence/" + name,
        "imageSha": digest((output / name).read_bytes()),
        "hash": sha,
        "rect": rect,
        "quality": "draft",
    }


def notes(articles):
    result = []
    for r in rows("records/notes.csv"):
        key = r["출처"].split("=")[-1]
        if articles[key][1] != r["발행일"]:
            raise ValueError(key)
        value = ticks(r["원문가격표기"])
        if value != (
            int(r["원단위가격"].replace(".", "")) * 10 if r["원단위가격"] else None
        ):
            raise ValueError(r)
        result.append(
            {
                "id": key,
                "date": r["거래일"],
                "contract": r["월물"],
                "section": r["장"] + " " + r["구간"],
                "raw": r["원문가격표기"],
                "ticks": value,
                "state": "traded" if value is not None else "no_trade",
                "kind": r["비고"],
            }
        )
    return result


def sections(data):
    result = {}
    for row in data:
        if row["id"] in result:
            raise ValueError("duplicate section")
        values = []
        for k in range(1, 6):
            raw = row["s" + str(k)]
            if raw and not re.fullmatch(r"[1-9]\d*\.\d{2}", raw):
                raise ValueError(raw)
            values.append(int(raw.replace(".", "")) * 10 if raw else None)
        result[row["id"]] = values
    return result


def export(db, cache, public, workers=2):
    news = index(db)
    articles = {r[0]: r for r in news}
    out = public / "data"
    photos = public / "evidence"
    for d in [out, photos]:
        d.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(workers) as pool:
        q = list(
            pool.map(
                lambda r: table(r, articles[r["id"]], cache, photos),
                rows("records/tables.csv"),
            )
        )
    by_id = sections(rows("records/sections.csv"))
    for item in q:
        item["sections"] = by_id.pop(item["id"])
    if by_id:
        raise ValueError("unlinked section")
    days = [r["date"] for r in q]
    if not days or sorted(set(days)) != days:
        raise ValueError("duplicate or unsorted day")
    content = {"news": news, "quotes": q, "notes": notes(articles)}
    files = {k: publish(out, k, v) for k, v in content.items()}
    release = {
        "schemaVersion": "1-preview",
        "files": files,
        "releaseId": digest(dump(files))[:16],
    }
    temp = out / "manifest.tmp"
    temp.write_bytes(dump(release))
    temp.replace(out / "manifest.json")
    print(
        release["releaseId"],
        len(news),
        "articles",
        len(q),
        "tables",
        sum(v is not None for x in q for v in x["ticks"]),
        "prices",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--db", type=Path, default=Path(".cache/midu.sqlite"))
    p.add_argument("--cache", type=Path, default=Path(".cache/pages"))
    p.add_argument("--public", type=Path, default=Path("public"))
    args = p.parse_args()
    with sqlite3.connect(args.db) as db:
        export(db, args.cache, args.public)
