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

from pipeline.catalog import digest, dump, publish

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
    news = list(db.execute("SELECT * FROM article ORDER BY pub,id"))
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

    def evidence(item):
        ident = item["id"]
        if ident not in articles or item["date"] > articles[ident][1]:
            raise ValueError(ident)
        src = cache / (item["hash"] + ".jpg")
        if not src.is_file():
            raise FileNotFoundError(src)
        name = ident + ".webp"
        src_crop = Path(
            ".cache/columns"
            if "sessions" in item
            else ".cache/keijo"
            if item.get("basis") == "first"
            else ".cache/early"
            if item.get("basis") == "average"
            else ".cache/regions"
        ) / (
            ident
            + ("" if "sessions" in item or item.get("basis") == "first" else "-2")
            + ".png"
        )
        desc = src_crop.with_suffix(".json")
        if src_crop.exists() and desc.exists():
            record = json.loads(desc.read_text())
            if item["hash"] == record["hash"] and record["rect"] == item["rect"]:
                with Image.open(src_crop) as crop:
                    crop.convert("L").save(photos / name, quality=74, method=2)
                return dict(
                    item,
                    image="evidence/" + name,
                    imageSha=digest((photos / name).read_bytes()),
                )
        with Image.open(src) as im:
            left, top, right, bottom = item["rect"]
            if not (0 <= left < right <= im.width and 0 <= top < bottom <= im.height):
                raise ValueError(item["rect"])
            im.draft("L", im.size)
            crop = im.crop((left, top, right, bottom)).convert("L")
            if item.get("parts"):
                pieces = [im.crop(tuple(rect)).convert("L") for rect in item["parts"]]
                crop = Image.new(
                    "L", (sum(p.width for p in pieces), max(p.height for p in pieces))
                )
                cursor = 0
                for piece in pieces:
                    crop.paste(piece, (cursor, 0))
                    cursor += piece.width
            crop.save(photos / name, quality=74, method=2)
        return dict(
            item,
            image="evidence/" + name,
            imageSha=digest((photos / name).read_bytes()),
        )

    early = Path("records/averages.json")
    if early.exists():
        with ThreadPoolExecutor(workers) as pool:
            q.extend(pool.map(evidence, json.loads(early.read_text())))
    proposals = Path("records/observations.json")
    if proposals.exists():
        with ThreadPoolExecutor(workers) as pool:
            q.extend(pool.map(evidence, json.loads(proposals.read_text())))
    later = Path("records/bulletins.json")
    if later.exists():
        with ThreadPoolExecutor(workers) as pool:
            q.extend(pool.map(evidence, json.loads(later.read_text())))
    from pipeline.restoration import load

    with ThreadPoolExecutor(workers) as pool:
        q.extend(pool.map(evidence, load(db)))
    q.sort(key=lambda x: x["date"])
    if len({q1["id"] for q1 in q}) != len(q):
        raise ValueError("duplicate price source")
    for q1 in q:
        linked = articles[q1["id"]]
        if q1.get("sessions") and linked[1] != q1["date"]:
            raise ValueError("issue date mismatch")
        if any(v is not None and v <= 0 for v in q1["sections"] + q1["ticks"]):
            raise ValueError(q1["id"])
    days = [r["date"] for r in q]
    if not days or sorted(set(days)) != days:
        raise ValueError("duplicate or unsorted day")
    first = Path("records/first.json")
    with ThreadPoolExecutor(workers) as pool:
        extra = (
            list(pool.map(evidence, json.loads(first.read_text())))
            if first.exists()
            else []
        )
    if sorted({row["date"] for row in extra}) != [row["date"] for row in extra]:
        raise ValueError("first quote date collision")
    from pipeline.ban import build as ban_sources
    from pipeline.contract_dates import publish_dates
    from pipeline.contract_estimates import estimate
    from pipeline.independence import read as independence

    content = {
        "ban": ban_sources(),
        "independence": independence(q + extra),
        "contracts": publish_dates(cache, public / "contract-dates"),
        "news": news,
        "quotes": q,
        "notes": notes(articles),
        "first": extra,
    }
    events = Path("public/data/events.json").read_bytes()
    content["estimates"] = estimate(
        content["contracts"], q + extra, news, json.loads(events)
    )
    previous = out / "manifest.json"
    old = json.loads(previous.read_text())["files"] if previous.exists() else {}
    files = {k: publish(out, k, v) for k, v in content.items()}
    (out / "events.json").write_bytes(events)
    files["events"] = {
        "path": "events.json",
        "sha256": digest(events),
        "bytes": len(events),
        "count": len(json.loads(events)),
    }
    release = {
        "schemaVersion": "1-preview",
        "files": files,
        "releaseId": digest(dump(files))[:16],
    }
    temp = out / "manifest.tmp"
    temp.write_bytes(dump(release))
    temp.replace(out / "manifest.json")
    for key, item in old.items():
        name = item["path"]
        if name != files.get(key, {}).get("path") and re.fullmatch(
            r"(?:quotes|news|notes|first|ban|contracts|estimates|independence)\.[0-9a-f]{16}\.json",
            name,
        ):
            f = out / name
            if f.exists() and digest(f.read_bytes()) == item["sha256"]:
                f.unlink()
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
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    with sqlite3.connect(args.db) as db:
        export(db, args.cache, args.public, args.workers)
