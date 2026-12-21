"""Find Maeil Sinbo morning-session tables for visual transcription."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv

from pipeline.bulk import DEFAULT
from pipeline.regions import enhance

OUT = Path(".cache/morning2")
# Locate the block by its public-price heading, low/high, close and first headings.
ANCHORS = [
    ("94135019", 811, 5854, 0),
    ("94153308", 1936, 5512, 3),
    ("94167061", 1348, 4878, 1),
    ("94165728", 4040, 5370, 1),
    ("94175888", 1364, 5414, 1),
    ("94198050", 2954, 5894, 2),
    ("94135831", 1918, 5842, 0),
    ("94142616", 322, 5366, 0),
    ("94137254", 2808, 5884, 0),
    ("94187355", 3490, 5908, 2),
]
cv.setNumThreads(1)


def pages(db):
    return [
        (key, day, sha)
        for key, day, sha in db.execute("""select a.id,pub,hash from article a join evidence e using(id) join scans using(path)
        where a.paper='매일신보' and a.pos like '2면%' and a.pub between '1921-07-01' and '1924-05-04'
        order by a.pub,a.category!='인천기미',a.category!='추가 경제면',a.id""")
    ]


def process(inputs):
    OUT.mkdir(exist_ok=True)
    tasks = {}
    for key, day, sha in inputs:
        tasks.setdefault(sha, (key, day, sha))
    lookup = {k: z for k, _, z in inputs}
    bank = []
    for suffix, x, y, style in ANCHORS:
        key = "CNTS-000" + suffix
        if key not in lookup:
            continue
        a = cv.imread(
            str(DEFAULT / (lookup[key] + ".jpg")), cv.IMREAD_REDUCED_GRAYSCALE_2
        )
        # Include 一節 and 低價, not the varying daily numerals.
        dy = {0: 20, 3: -47}.get(style, 0)
        bank.append(
            (
                enhance(
                    a[y // 2 - 67 + dy : y // 2 + 20 + dy, x // 2 - 35 : x // 2 + 72]
                ),
                style,
                dy,
            )
        )

    def scan(job):
        key, day, sha = job
        dst = OUT / (key + ".json")
        if dst.exists():
            return
        file = str(DEFAULT / (sha + ".jpg"))
        small = cv.imread(file, cv.IMREAD_REDUCED_GRAYSCALE_2)
        start = int(len(small) * 0.55)
        a = enhance(small[start:])
        choices = []
        for templ, style, dy in bank:
            if (
                (style == 0 and day >= "1922")
                or (style != 0 and day < "1922")
                or (style == 3 and day >= "1922-09")
            ):
                continue
            _, v, _, (x, y) = cv.minMaxLoc(
                cv.matchTemplate(a, templ, cv.TM_CCOEFF_NORMED)
            )
            choices.append(
                (round(v, 4), style, 2 * (x + 35), 2 * (start + y + 67 - dy))
            )
        if not choices:
            return
        score, style, x, y = max(choices)
        rec = {
            "id": key,
            "pub": day,
            "hash": sha,
            "score": score,
            "style": style,
            "x": x,
            "y": y,
        }
        if score >= 0.31:
            a = cv.imread(file, 0)
            l, t, b, r = (
                max(0, x - 380),
                max(0, y - 335),
                min(x + 252, a.shape[1]),
                min(y + 340, a.shape[0]),
            )
            cv.imwrite(str(dst.with_suffix(".png")), a[t:r, l:b])
            rec["rect"] = [l, t, b, r]
        dst.write_text(json.dumps(rec))

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(scan, tasks.values()))


if __name__ == "__main__":
    with sqlite3.connect(".cache/midu.sqlite") as db:
        process(pages(db))
