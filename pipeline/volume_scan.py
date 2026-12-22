"""Locate candidate 出來高 columns. Candidates require review before transcription."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv
import numpy as np

from pipeline.catalog import digest, read_release

OUT = Path(".cache/volume")
# image ID, band, center X/Y of 出來高, width and height, 累計 Y-offset,
# and Y-offset to the bottom of the number (before 石 for Chosen).
K = [
    ("00118773908", 0, 77, 161, 23, 71, 0, 237),
    ("00119966517", 1, 1182, 210, 27, 87, 286, 200),
    ("00120348211", 1, 1263, 190, 27, 85, 237, 183),
    ("00120565596", 0, 48, 138, 18, 72, 225, 180),
    ("00120977077", 0, 149, 142, 17, 71, 213, 156),
    ("00125788764", 0, 392, 128, 34, 110, 280, 203),
    ("00125915076", 0, 375, 152, 34, 110, 275, 222),
    ("00126081179", 0, 133, 159, 30, 91, 248, 184),
    ("00126304710", 0, 404, 166, 30, 90, 215, 153),
    ("00128720354", 1, 715, 207, 28, 98, 255, 178),
    ("00128890459", 1, 833, 219, 28, 96, 236, 179),
    ("00129158266", 1, 825, 210, 28, 95, 245, 175),
    ("00129319137", 1, 799, 310, 28, 102, 245, 184),
    ("00129784141", 1, 473, 300, 29, 100, 235, 180),
    ("00118765198", 0, 373, 161, 22, 75, 0, 260),
    ("00119935662", 1, 1367, 246, 21, 71, 0, 266),
    ("00120619904", 0, 102, 138, 22, 98, 236, 169),
    ("00126134662", 0, 78, 162, 14, 86, 228, 170),
    ("00129306173", 1, 815, 322, 29, 98, 246, 180),
]
C = [
    ("00076986142", 0, 555, 200, 26, 90, 0, 395),
    ("00077044015", 0, 634, 235, 26, 90, 0, 363),
    ("00099226200", 1, 1260, 427, 34, 110, 0, 434),
    ("00099321855", 1, 1119, 420, 34, 108, 0, 434),
    ("00099515373", 0, 246, 215, 34, 111, 0, 445),
    ("00109459037", 0, 302, 264, 33, 105, 0, 425),
    ("00108894617", 0, 234, 227, 34, 105, 0, 395),
    ("00109134230", 0, 275, 253, 34, 110, 0, 419),
]
cv.setNumThreads(1)


def image(key, i):
    return cv.imread(str(OUT / "bands" / f"{key}-{i}.png"), 0)


def sharpen(a):
    return cv.addWeighted(a, 1, cv.GaussianBlur(a, (0, 0), 4), -1, 128)


def seeds(ls, years):
    for label, (k, i, x, y, w, h, dy, end) in enumerate(ls):
        a = sharpen(image("CNTS-" + k, i))

        def cut(cx, cy, hh, a=a, w=w):
            return a[cy - hh // 2 : cy + hh // 2, cx - w // 2 : cx + w // 2]

        # Early tables put 累計 in the next column. Later Keijo puts it below.
        if ls is C:
            dx = -40 if label < 2 else -48
            if label in (5, 7):
                dy = -16
        else:
            dx = {0: -26, 14: -34, 15: -34}.get(label, 0)
        top = cut(x, y, h)
        bottom = cut(x + dx, y + dy, round(h * 0.65) if dx == 0 else h)
        yield int(years[k]), label, top, bottom, dx, dy, end


def prepare(q, right):
    """Retain the page offset of both the price block and its continuation."""
    key = q["id"]
    raw = (Path(".cache/pages") / (q["hash"] + ".jpg")).read_bytes()
    if digest(raw) != q["hash"]:
        raise ValueError(key)
    page = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_GRAYSCALE)
    height, width = page.shape
    _, top, end, bottom = q["rect"]
    if q.get("basis") == "reported":
        boxes = [
            (
                max(0, end - 1380),
                max(0, top - 130),
                min(width, end + 260),
                min(height, bottom + 170),
            )
        ]
    else:
        edge = min(width, right[key] + 95)
        boxes = [
            (
                max(0, end - 1650),
                max(0, top - 85),
                min(width, end + 75),
                min(height, top + 820),
            ),
            (max(0, edge - 1530), top + 350, edge, min(height, top + 1520)),
        ]
    for i, (x, y, u, v) in enumerate(boxes):
        if v > y and not cv.imwrite(
            str(OUT / "bands" / f"{key}-{i}.png"),
            page[y:v, x:u],
            [cv.IMWRITE_PNG_COMPRESSION, 1],
        ):
            raise OSError(key)
    return key, boxes


def scan(q, bank):
    key = q["id"]
    year = int(q["date"][:4])
    is_k = q.get("basis") == "first"
    hits = []
    for i in [0, 1]:
        if i == 1 and (not is_k and year in (1924, 1925, 1934, 1935)):
            continue
        a = image(key, i)
        if a is None:
            continue
        h, w = a.shape
        # The continuation runs from the far right of the following band.
        if not i:
            y1, y2 = 42, 402
            if is_k:
                x1, x2 = 0, min(w, max(270, w - 830))
            else:
                x1, x2 = 0, max(0, w - 667)
        else:
            y1, y2 = (70, 490) if is_k else (70, 565)
            x1, x2 = max(0, w - (1300 if is_k else 1050)), w
        if x2 - x1 < 65 or y2 > h:
            continue
        roi = sharpen(a[y1:y2, x1:x2])
        mini = cv.resize(roi, None, fx=0.5, fy=0.5, interpolation=cv.INTER_AREA)
        for yr, label, top, bottom, dx, dy, end in bank:
            if abs(yr - year) > (1 if is_k else 2):
                continue
            if not is_k and (year < 1928) != (yr < 1928) and year != 1927:
                continue
            small = cv.resize(top, None, fx=0.5, fy=0.5, interpolation=cv.INTER_AREA)
            _, cor, _, (sx, sy) = cv.minMaxLoc(
                cv.matchTemplate(mini, small, cv.TM_CCOEFF_NORMED)
            )
            if cor < 0.34:
                continue
            tx = max(0, sx * 2 - 4)
            ty = max(0, sy * 2 - 4)
            region = roi[ty : sy * 2 + top.shape[0] + 4, tx : sx * 2 + top.shape[1] + 4]
            _, s, _, (xx, yy) = cv.minMaxLoc(
                cv.matchTemplate(region, top, cv.TM_CCOEFF_NORMED)
            )
            x = xx + tx + x1 + top.shape[1] // 2
            y = yy + ty + y1 + top.shape[0] // 2
            a1 = max(0, x + dx - 32)
            b1 = max(0, y + dy - bottom.shape[0] // 2 - 50)
            box = a[b1 : y + dy + bottom.shape[0] // 2 + 50, a1 : x + dx + 32]
            if np.any(np.subtract(box.shape, bottom.shape) < 0):
                continue
            _, z, _, (u, v) = cv.minMaxLoc(
                cv.matchTemplate(sharpen(box), bottom, cv.TM_CCOEFF_NORMED)
            )
            bx = u + a1 + bottom.shape[1] // 2
            by = v + b1 + bottom.shape[0] // 2
            if abs(bx - x - dx) > (10 if not dx else 14):
                continue
            if not dx and abs(by - y - dy) > 45:
                continue
            if dx and abs(by - y - dy) > 28:
                continue
            quality = round(0.54 * s + 0.46 * z, 4)
            hits.append(
                (quality, i, x, y, bx, by, label, round(s, 3), round(z, 3), end)
            )
    return key, sorted(hits, reverse=True)[:3]


def run():
    _, data = read_release(Path("public/data"))
    quotes = [
        q for q in data["quotes"] if q.get("sessions") or q.get("kind") == "issue"
    ] + data["first"]
    maeil = [
        q
        for q in data["quotes"]
        if q.get("basis") == "reported" and "1921-07" <= q["date"] < "1923"
    ]
    with sqlite3.connect("file:.cache/midu.sqlite?mode=ro", uri=True) as db:
        right = {
            k: max(p[0] for p in json.loads(poly))
            for k, poly in db.execute("select id,polygon from evidence")
        }
    years = {q["id"].removeprefix("CNTS-"): int(q["date"][:4]) for q in quotes}
    (OUT / "bands").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(5) as pool:
        boxes = dict(pool.map(lambda q: prepare(q, right), quotes + maeil))
        (OUT / "boxes.json").write_text(json.dumps(boxes))
        kb = list(seeds(K, years))
        cb = list(seeds(C, years))
        results = dict(
            pool.map(lambda q: scan(q, kb if q["basis"] == "first" else cb), quotes)
        )
        (OUT / "hits.json").write_text(json.dumps(results))

    # Maeil printed both side-by-side and vertically stacked headings.
    templates = []
    for key, x, y, w, h in [
        ("00094159768", 525, 223, 70, 132),
        ("00094143781", 492, 357, 34, 98),
        ("00094163678", 574, 338, 30, 118),
        ("00094168221", 563, 338, 30, 118),
    ]:
        templates.append(sharpen(image("CNTS-" + key, 0))[y : y + h, x : x + w])
    candidates = {}
    for q in maeil:
        key = q["id"]
        roi = sharpen(image(key, 0)[:600])
        hits = []
        for i, template in enumerate(templates):
            _, score, _, (x, y) = cv.minMaxLoc(
                cv.matchTemplate(roi, template, cv.TM_CCOEFF_NORMED)
            )
            hits.append((round(score, 3), i, x, y))
        candidates[key] = sorted(hits, reverse=True)
    (OUT / "maeil-hits.json").write_text(json.dumps(candidates))


if __name__ == "__main__":
    run()
