"""Locate December 1919 Maeil Sinbo tables and suggest draft readings for review."""

import argparse
import csv
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv

from pipeline.catalog import digest
from pipeline.export import rows, ticks

cv.setNumThreads(1)
KEYS = ("near", "middle", "far")
X = (125, 90, 55)
ROOT = Path("public/evidence")
# Locations in the four training crops, relative to the left edge of the table.
SEEDS = {"CNTS-00094086558", "CNTS-00094085429", "CNTS-00094085691", "CNTS-00094086917"}


def mask(img):
    return cv.adaptiveThreshold(
        img, 255, cv.ADAPTIVE_THRESH_GAUSSIAN_C, cv.THRESH_BINARY_INV, 31, 16
    )


def locate(page, templates):
    # Restrict the search to the trading columns in this specific layout.
    lo = page.shape[0] // 4
    region = page[lo : round(page.shape[0] * 0.86)]
    scores = []
    for tmpl in templates:
        _, score, _, (x, y) = cv.minMaxLoc(
            cv.matchTemplate(region, tmpl, cv.TM_CCOEFF_NORMED)
        )
        scores.append((score, 2 * x - 30, 2 * (y + lo) - 30))
    return max(scores)


def train(labels):
    glyphs = defaultdict(list)
    templates = []
    for row in labels:
        key = row["id"]
        a = cv.imread(str(ROOT / (key + ".webp")), cv.IMREAD_GRAYSCALE)
        if key in SEEDS:
            templates.append(
                cv.resize(a[30:214, 30:142], (56, 92), interpolation=cv.INTER_AREA)
            )
        b = mask(a)
        for k, x in zip(KEYS, X):
            raw = row[k]
            if "□" in raw or "…" in raw:
                continue
            for j, g in enumerate(raw):
                y = 218 + j * 35
                glyphs[g].append((key, b[y - 14 : y + 14, x - 14 : x + 14]))
    return templates, glyphs


def read(b, x, bank, exclude):
    # Match each printed character independently, allowing small line drift.
    text = ""
    scores = []
    for j in range(8):
        y = 218 + j * 35
        field = b[y - 22 : y + 22, x - 21 : x + 21]
        if cv.countNonZero(field[8:-8, 7:-7]) < 42:
            break
        candidates = [
            (cv.minMaxLoc(cv.matchTemplate(field, t, cv.TM_CCOEFF_NORMED))[1], g)
            for g, samples in bank.items()
            for key, t in samples
            if key != exclude
        ]
        if not candidates:
            break
        score, g = max(candidates)
        scores.append(score)
        if score < 0.35:
            text += "□"
            break
        text += g
        if g == "錢":
            break
    try:
        # Require an explicit terminator for an automated price suggestion.
        value = ticks(text) if text.endswith("錢") else None
    except ValueError:
        value = None
    return text, value, round(min(scores, default=0), 3)


def process(meta, templates, bank):
    src = json.loads(meta.read_text())
    key = src["id"]
    path = meta.parent / (src["hash"] + ".jpg")
    if digest(path.read_bytes()) != src["hash"]:
        raise ValueError(key)
    half = cv.imread(str(path), cv.IMREAD_REDUCED_GRAYSCALE_2)
    score, x, y = locate(half, templates)
    result = {
        "id": key,
        "hash": src["hash"],
        "x": x,
        "y": y,
        "match": round(score, 3),
        "status": "layout_review",
    }
    if (
        score < 0.48
        or x < 0
        or y < 0
        or x + 615 > src["width"]
        or y + 550 > src["height"]
    ):
        return result
    a = cv.imread(str(path), 0)[y : y + 550, x : x + 615]
    b = mask(a)
    for k, c in zip(KEYS, X):
        result[k], result[k + "_ticks"], result[k + "_match"] = read(b, c, bank, key)
    result["status"] = "review"
    return result


def run(cache, output, workers, ids):
    labels = rows("records/tables.csv")
    templates, bank = train(labels)
    work = [p for p in sorted(cache.glob("CNTS-*-2.json")) if p.stem[:-2] in ids]
    if not work:
        raise ValueError("대상 지면 없음")
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(lambda p: process(p, templates, bank), work))
    with output.open("w", encoding="utf-8-sig") as f:
        w = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for r in results for k in r))
        )
        w.writeheader()
        w.writerows(results)
    truth = {x["id"]: x for x in labels}
    compared = [
        (r[k + "_ticks"], ticks(truth[r["id"]][k]))
        for r in results
        if r["id"] in truth and r["status"] == "review"
        for k in KEYS
    ]
    print(
        "pages",
        len(results),
        "located",
        sum(r["status"] == "review" for r in results),
        "matching price",
        sum(a == b and b is not None for a, b in compared),
        "of",
        sum(b is not None for a, b in compared),
        "spurious",
        sum(a is not None and b is None for a, b in compared),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cache", type=Path, default=Path(".cache/pages"))
    p.add_argument("--output", type=Path, default=Path(".cache/suggestions.csv"))
    p.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    p.add_argument("--month", default="1919-12")
    p.add_argument("--db", type=Path, default=Path(".cache/midu.sqlite"))
    args = p.parse_args()
    import sqlite3

    with sqlite3.connect(args.db) as db:
        ids = {
            r[0]
            for r in db.execute(
                "select id from article where pub like ? and paper='매일신보' and category='인천기미'",
                (args.month + "-%",),
            )
        }
    run(args.cache, args.output, args.workers, ids)
