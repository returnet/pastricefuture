"""Require the two glyphs of 仁川 next to the quote, independent of the 先限 match."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv
import numpy as np

from pipeline.keijo import LAYOUTS, OUT, clip, locate, seeds, sources, store_crop
from pipeline.regions import enhance

# Coordinates of 仁 and 川 in the normalized vertical market strip.
ANCHORS = [
    (50, 115, 242),
    (43, 120, 242),
    (61, 121, 241),
    (43, 117, 242),
    (29, 118, 241),
    (43, 60, 178),
    (56, 115, 212),
    (43, 75, 216),
    (72, 63, 179),
    (69, 194, 242),
    (65, 206, 270),
    (59, 204, 271),
    (58, 177, 266),
    (69, 177, 270),
    (68, 177, 271),
    (58, 181, 269),
    (69, 189, 275),
    (46, 68, 183),
    (44, 64, 185),
    (37, 65, 184),
    (49, 69, 181),
    (68, 91, 226),
    (61, 166, 222),
    (55, 165, 218),
]


def strip(r):
    a = cv.imread(str(OUT / (r["id"] + ".png")), 0)
    x, y = r["cx"], r["cy"]
    step = r["match"][-2]
    return normalize(a, x, y, step)


def normalize(a, x, y, step):
    roi = a[max(0, y - round(step * 2.95)) : y + 2, x + 45 : x + 142]
    if not roi.size:
        return np.zeros((347, 95), np.uint8)
    return cv.resize(roi, (95, 347))


def bank():
    for coords, layout in zip(ANCHORS, LAYOUTS, strict=True):
        p = OUT / ("CNTS-" + layout[0] + ".json")
        if not p.is_file():
            continue
        r = json.loads(p.read_text())
        a = enhance(strip(r))
        x, y, z = coords
        yield (
            int(r["pub"][:4]),
            (
                r["id"],
                y,
                z,
                a[y - 19 : y + 19, x - 19 : x + 19],
                a[z - 19 : z + 19, x - 19 : x + 19],
            ),
        )


def score(img, y, z, first, second):
    # Both characters must fall on one narrow vertical line.
    one = cv.matchTemplate(img[y - 49 : y + 49], first, cv.TM_CCOEFF_NORMED)
    two = cv.matchTemplate(img[z - 49 : z + 49], second, cv.TM_CCOEFF_NORMED)
    best = cv.dilate(two, np.ones((25, 11), np.uint8))
    return float(np.minimum(one, best).max())


def verify(r, refs):
    if not r.get("match"):
        return 0
    return strength(strip(r), int(r["pub"][:4]), refs)


def strength(tile, year, refs):
    a = enhance(tile)
    return round(
        max(
            (
                score(a, y, z, f, g)
                for yr, (_, y, z, f, g) in refs
                if abs(year - yr) <= 2 and (year < 1932) == (yr < 1932)
            ),
            default=0,
        ),
        4,
    )


def acceptable(pub, score):
    return score >= (0.50 if pub >= "1932" else 0.30)


def check():
    refs = list(bank())
    data = [json.loads(p.read_text()) for p in OUT.glob("*.json")]
    with ThreadPoolExecutor(4) as pool:
        scores = dict(
            zip([r["id"] for r in data], pool.map(lambda r: verify(r, refs), data))
        )
    Path(".cache/markets.json").write_text(json.dumps(scores, sort_keys=True))
    return scores


def relocate():
    # In some editions the clearing table or another exchange appears before Incheon.
    scores = check()
    refs = list(bank())
    with sqlite3.connect(".cache/midu.sqlite") as db:
        work = sources(db)
    templates = list(seeds(work))
    todo = [r for r in work if not acceptable(r[1], scores.get(r[0], 0))]

    def retry(row):
        a, x, y = clip(row)
        year = int(row[1][:4])
        for result in locate(a, templates, year, candidates=True):
            _, v, _, _, cx, cy, step, _ = result
            if v < 0.45:
                continue
            value = strength(normalize(a, cx, cy, step), year, refs)
            if acceptable(row[1], value):
                store_crop(row, a, x, y, result)
                return 1
        return 0

    with ThreadPoolExecutor(3) as pool:
        print("relocated", sum(pool.map(retry, todo)), "of", len(todo))
    check()


if __name__ == "__main__":
    relocate()
