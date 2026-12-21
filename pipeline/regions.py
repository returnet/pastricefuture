"""Search all rows, including the narrow strip at the bottom of the page."""

import argparse
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv

from pipeline.bulk import DEFAULT as CACHE
from pipeline.export import rows

OUT = Path(".cache/regions")
cv.setNumThreads(1)


def enhance(a):
    return cv.addWeighted(a, 1.4, cv.GaussianBlur(a, (0, 0), 3), -1.4, 128)


def templates():
    for r in rows("records/tables.csv"):
        if r["id"] not in ("CNTS-00094086558", "CNTS-00094085691"):
            continue
        src = json.loads((CACHE / (r["id"] + "-2.json")).read_text())
        im = cv.imread(str(CACHE / (src["hash"] + ".jpg")), 0)
        x, y = int(r["x"]) + 253, int(r["y"]) + 199
        crop = im[y - 48 : y + 14, x - 15 : x + 155]
        yield enhance(cv.resize(crop, (85, 31), interpolation=cv.INTER_AREA))


def find(source, tmpls):
    a = enhance(source)
    best = []
    for t in tmpls:
        _, score, _, (x, y) = cv.minMaxLoc(cv.matchTemplate(a, t, cv.TM_CCOEFF_NORMED))
        best.append((round(score, 4), x * 2 + 15, y * 2 + 48))
    return max(best)


def region(item, bank):
    fn, row = item
    src = json.loads(fn.read_text())
    src.pop("areas", None)
    dst = OUT / (fn.stem + ".json")
    if dst.exists() and (
        dst.with_suffix(".png").exists() or not json.loads(dst.read_text())["found"]
    ):
        old = json.loads(dst.read_text())
        if old["hash"] == src["hash"]:
            return old
    img = CACHE / (src["hash"] + ".jpg")
    small = cv.imread(str(img), cv.IMREAD_REDUCED_GRAYSCALE_2)
    score, x, y = find(small, bank)
    valid = score >= 0.31
    rect = [
        max(0, x - 300),
        max(0, y - 206),
        min(x + 400, src["width"]),
        min(y + 352, src["height"]),
    ]
    if valid:
        xx, yy, right, bottom = rect
        a = cv.imread(str(img), 0)[yy:bottom, xx:right]
        cv.imwrite(str(dst.with_suffix(".png")), a)
    r = dict(
        src,
        pub=row[1],
        paper=row[2],
        title=row[4],
        rect=rect,
        score=score,
        found=valid,
        x=x - rect[0],
        y=y - rect[1],
    )
    dst.write_text(json.dumps(r, ensure_ascii=False))
    return r


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    OUT.mkdir(exist_ok=True)
    db = sqlite3.connect(".cache/midu.sqlite")
    by = {r[0]: r for r in db.execute("select * from article where paper='매일신보'")}
    work = [
        (p, by[p.stem.rsplit("-", 1)[0]])
        for p in sorted(CACHE.glob("CNTS-*.json"))
        if p.stem.rsplit("-", 1)[0] in by
    ]
    bank = list(templates())[:2]
    with ThreadPoolExecutor(args.workers) as pool:
        records = list(pool.map(lambda v: region(v, bank), work))
    for m in sorted({r["pub"][:7] for r in records}):
        group = [r for r in records if r["pub"].startswith(m)]
        print(
            m,
            len(group),
            sum(r["found"] for r in group),
            round(max(r["score"] for r in group), 2),
        )
