"""Find Kyungsung Ilbo's Incheon market block inside a dated rice bulletin."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv
import numpy as np

from pipeline.bulk import DEFAULT
from pipeline.regions import enhance

OUT = Path(".cache/keijo")
cv.setNumThreads(1)
# id, first far-month field center at decimal mark, 先限 heading, contract-row pitch, digit height
LAYOUTS = [
    ("00118743451", 788, 409, 832, 420, 128, 18),
    ("00118776813", 555, 407, 586, 411, 135, 18),
    ("00119897033", 823, 418, 855, 427, 138, 18),
    ("00119928982", 662, 398, 697, 405, 128, 18),
    ("00119952714", 1275, 433, 1310, 438, 130, 18),
    ("00120341726", 566, 448, 604, 448, 108, 16),
    ("00120558623", 830, 448, 868, 455, 133, 17),
    ("00120970358", 694, 410, 731, 417, 106, 16),
    ("00125781186", 948, 548, 1000, 555, 136, 20),
    ("00125904022", 1855, 548, 1905, 557, 150, 20),
    ("00126072507", 810, 446, 856, 454, 135, 18),
    ("00126295597", 1712, 440, 1758, 450, 132, 18),
    ("00128708204", 1541, 453, 1589, 459, 132, 18),
    ("00128855252", 479, 452, 523, 457, 117, 18),
    ("00129153279", 479, 432, 524, 432, 115, 18),
    ("00129310180", 497, 528, 542, 532, 132, 19),
    ("00129790290", 198, 530, 240, 536, 133, 19),
    # Alternative layouts, including pages where a second session shares the strip.
    ("00119976689", 643, 446, 685, 437, 113, 17),
    ("00120386255", 677, 438, 714, 431, 108, 17),
    ("00120524997", 686, 448, 728, 440, 110, 17),
    ("00120669347", 791, 439, 826, 447, 110, 17),
    ("00125819015", 1097, 554, 1141, 563, 140, 20),
    ("00125973545", 1782, 538, 1832, 545, 156, 20),
    ("00125980731", 1639, 540, 1684, 546, 155, 20),
]


def sources(db):
    return db.execute("""select a.id,pub,title,polygon,hash from article a join evidence e using(id) join scans s on e.path=s.path
        where a.paper='경성일보' and a.title like '期米(%日)' and pub>='1926-01-01' and pub<'1939-11-08' order by pub""").fetchall()


def clip(row):
    _key, _pub, _title, poly, sha = row
    pts = np.array(json.loads(poly))
    x, y = map(int, pts.min(0))
    b, t = map(int, pts.max(0))
    a = cv.imread(str(DEFAULT / (sha + ".jpg")), cv.IMREAD_GRAYSCALE)
    return a[y : min(y + 830, t), x:b], x, y


def seeds(work):
    by = {r[0]: r for r in work}
    for key, x, y, lx, ly, step, pitch in LAYOUTS:
        key = "CNTS-" + key
        if key not in by:
            continue
        a, _xx, _yy = clip(by[key])
        # Correlate both market name and contract caption, with independent positions.
        w = round(pitch * 0.92)
        h = round(pitch * 1.9)
        lab = enhance(a[ly - h : ly + h, lx - w : lx + w])
        area = a[
            ly - 2 * step - 30 : ly - 60, lx + w + 2 : lx + w + 2 + round(4 * pitch)
        ]
        if min(area.shape) < 12:
            continue
        yield (
            int(by[key][1][:4]),
            key,
            lab,
            enhance(area),
            w,
            h,
            x - lx,
            y - ly,
            step,
            pitch,
        )


def locate(a, bank, year, *, candidates=False):
    img = enhance(a)
    results = []
    for yr, key, lab, mark, w, h, dx, dy, step, pitch in bank:
        if abs(year - yr) > 2 or (year < 1932) != (yr < 1932):
            continue
        # Restrict to top band; do not select the Osaka and Tokyo columns below.
        roi = img[: min(len(img), 675)]
        if roi.shape[1] < lab.shape[1] + mark.shape[1] or roi.shape[0] < lab.shape[0]:
            continue
        score = cv.matchTemplate(roi, lab, cv.TM_CCOEFF_NORMED)
        score[: int(step * 2.54)] = 0
        for _ in range(6 if candidates else 3):
            _, v, _, (i, j) = cv.minMaxLoc(score)
            if v < 0.38:
                break
            lx = i + w
            ly = j + h
            score[max(0, j - h) : j + h, max(0, i - w) : i + w] = 0
            ref = roi[
                max(0, ly - 2 * step - 84) : ly - 12, lx + w - 12 : lx + 8 * pitch
            ]
            if ref.shape[0] < mark.shape[0] or ref.shape[1] < mark.shape[1]:
                continue
            _, m, _, _ = cv.minMaxLoc(cv.matchTemplate(ref, mark, cv.TM_CCOEFF_NORMED))
            results.append(
                (
                    round(v + m, 4),
                    round(v, 4),
                    round(m, 4),
                    key,
                    lx + dx,
                    ly + dy,
                    step,
                    pitch,
                )
            )
    return sorted(results, reverse=True) if candidates else max(results, default=None)


def process(row, bank):
    key, pub, _title, _poly, sha = row
    dest = OUT / (key + ".json")
    if dest.exists():
        cached = json.loads(dest.read_text())
        hit = cached.get("match")
        if cached["hash"] == sha and (
            cached.get("version") == 3 or (hit and hit[1] >= 0.45 and hit[2] >= 0.32)
        ):
            return
    a, x, y = clip(row)
    result = locate(a, bank, int(pub[:4]))
    store_crop(row, a, x, y, result)


def store_crop(row, a, x, y, result):
    key, pub, title, _poly, sha = row
    dest = OUT / (key + ".json")
    record = {
        "version": 3,
        "id": key,
        "pub": pub,
        "title": title,
        "hash": sha,
        "match": result,
    }
    if result:
        _, _v, _m, _seed, cx, cy, step, _pitch = result
        left = max(0, cx - 250)
        top = max(0, cy - 3 * step - 110)
        right = min(a.shape[1], cx + 230)
        bottom = min(a.shape[0], cy + 75)
        record.update(
            rect=[x + left, y + top, x + right, y + bottom], cx=cx - left, cy=cy - top
        )
        cv.imwrite(str(dest.with_suffix(".png")), a[top:bottom, left:right])
    dest.write_text(json.dumps(record, ensure_ascii=False))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with sqlite3.connect(".cache/midu.sqlite") as db:
        work = sources(db)
    bank = list(seeds(work))
    if not bank:
        raise ValueError("calibration sources unavailable")
    print("seeds", len(bank), "sources", len(work), flush=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda r: process(r, bank), work))
