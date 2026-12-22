"""Read Chosen Shinbun's anonymous 期米 tables from verified scans, in issue order."""

import hashlib
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv
import numpy as np

from pipeline.decimal_digits import cell
from pipeline.glyphs import normalize

P = Path(".cache/bridge")
RAW = P / "raw"
# Centers of the first 節, distance between columns, vertical row pitch,
# and absolute centers of the printed market and far-month labels in each cut.
SEEDS = [
    ("1927-06-01", 1165, 175, 37.8, 110, 1208, 143, 1201, 508),
    ("1928-06-01", 1010, 207, 50.6, 147, 1073, 166, 1057, 648),
    ("1929-06-01", 911, 198, 50.5, 146, 967, 160, 960, 640),
    ("1930-06-01", 1137, 224, 49, 146, 1196, 184, 1186, 661),
    ("1931-10-16", 1275, 188, 45.5, 138, 1338, 162, 1320, 579),
    ("1931-01-20", 1329, 198, 49, 147, 1394, 172, 1376, 640),
    ("1931-06-02", 1251, 210, 49, 147, 1325, 182, 1303, 653),
]


def candidates(db):
    pages = {}
    for key, day, title, sha, polygon in db.execute("""
        select id,pub,title,hash,polygon from article join evidence using(id)
        join scans using(path) where verified=1 and paper='조선신문'
        and pub>'1926-09-08' and pub<'1932-03-04' order by pub,id
        """):
        if not title.startswith(("期米", "仁川期米")):
            continue
        rank = (
            0
            if title == "期米"
            else 1
            if "仁川期米" in title
            else 2
            if title.endswith("日)")
            else 3
        )
        if sha in pages and pages[sha][0] <= rank:
            continue
        points = json.loads(polygon)
        y = min(v for u, v in points)
        right = max(u for u, v in points if v < y + 70)
        pages[sha] = (
            rank,
            {
                "id": key,
                "pub": day,
                "hash": sha,
                "left": max(0, right - 1930),
                "top": max(0, y - 100),
                "title": title,
                "right": right + 290,
                "bottom": y + 805,
            },
        )
    return [r for _, r in pages.values()]


def cut(r):
    path = RAW / (r["id"] + ".png")
    if not path.exists():
        raw = (Path(".cache/pages") / (r["hash"] + ".jpg")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != r["hash"]:
            raise ValueError(r["id"])
        a = cv.imdecode(np.frombuffer(raw, np.uint8), 0)
        cv.imwrite(
            str(path),
            a[r["top"] : r["bottom"], r["left"] : r["right"]],
            [cv.IMWRITE_PNG_COMPRESSION, 1],
        )
    return normalize(cv.imread(str(path), 0))


def bank(rows):
    for day, x, y, pitch, step, u, v, f, g in SEEDS:
        a = cut(next(r for r in rows if r["pub"] == day and r["title"] == "期米"))
        w = round(0.42 * pitch)
        h = round(0.31 * step)

        def header(x, y=y, a=a, w=w, h=h, pitch=pitch):
            return a[y - h : y + round(h * 0.4), x - round(2 * pitch) - w : x + w]

        yield (
            header(x),
            header(x - round(7 * pitch)),
            a[v - h : v + h, u - w : u + w],
            a[g - round(0.86 * h) : g + round(0.86 * h), f - w : f + w],
            pitch,
            step,
            u - x,
            v - y,
            f - x,
            g - y,
        )


def match(a, t, x, y, dx, dy):
    l = max(0, x - dx)
    top = max(0, y - dy)
    b = a[top : y + dy + t.shape[0], l : x + dx + t.shape[1]]
    if min(np.subtract(b.shape, t.shape)) < 0:
        return 0, 0, 0
    _, s, _, (u, v) = cv.minMaxLoc(cv.matchTemplate(b, t, cv.TM_CCOEFF_NORMED))
    return s, l + u, top + v


def locate(a, templates):
    best = None
    for head, end, market, far, p, step, mx, my, fx, fy in templates:
        l = 0 if a.shape[1] > 2050 else max(0, a.shape[1] - 1160)
        s, x, y = match(a[:360, l:], head, 0, 0, 1100, 410)
        if s < 0.29:
            continue
        x += l
        z, b, c = match(a, end, x - round(7 * p), y, 32, 10)
        pitch = (x - b) / 7
        slope = (c - y) / 7
        if z < 0.29 or abs(pitch / p - 1) > 0.07:
            continue
        x += head.shape[1] - round(0.42 * p)
        y += round(0.31 * step)
        m, _, _ = match(
            a,
            market,
            x + mx - market.shape[1] // 2,
            y + my - market.shape[0] // 2,
            21,
            32,
        )
        f, _, _ = match(
            a, far, x + fx - far.shape[1] // 2, y + fy - far.shape[0] // 2, 23, 30
        )
        score = [round(v, 3) for v in (s, z, m, f)]
        if best is None or sum(best["score"]) < sum(score):
            best = {
                "x": x,
                "y": y,
                "pitch": pitch,
                "step": step,
                "slope": slope,
                "n": 10,
                "score": score,
            }
    return best


def line(a, grid):
    # Fit the separator between adjacent prices from the vertical whitespace.
    x, y, p, s, t = [grid[k] for k in ("x", "y", "pitch", "slope", "step")]
    row = y + 2.94 * t
    z = round(row)
    ink = a[z - round(0.35 * t) : z + round(0.35 * t)].mean(0)
    if len(ink) == 0 or x - 9.5 * p < 0 or x + 0.5 * p >= len(ink):
        return
    ink = np.convolve(ink, np.ones(round(p * 0.11)), mode="same")
    # The first column is bounded by 先限 and the second price.
    u, v = np.mgrid[-round(0.47 * p) : round(0.47 * p) + 1, -6:7]
    j = np.arange(-0.5, 9.6, 1)
    ids = np.rint(x + u[:, :, None] - (p + v[:, :, None] / 9) * j).astype(int)
    cost = ink[np.clip(ids, 0, len(ink) - 1)].mean(2)
    i, k = np.unravel_index(cost.argmin(), cost.shape)
    dx = u[i, k]
    pitch = p + v[i, k] / 9
    # Estimate the vertical offset from the two pairs of numerals.
    mids = []
    for j in range(10):
        cx = round(x + dx - j * pitch)
        cy = round(row + j * s)
        w = round(0.39 * pitch)
        h = round(0.62 * t)
        if cx - w < 0 or cy - h < 0 or cy + h > len(a):
            continue
        area = a[cy - h : cy + h, cx - w : cx + w]
        proj = area.mean(1)
        # Two pairs of numerals flank the comma.
        window = np.array([-0.325, -0.17, 0.145, 0.30])
        offsets = np.arange(-round(0.14 * t), round(0.14 * t) + 1)
        centers = np.rint(t * window).astype(int)
        signal = np.convolve(proj, np.ones(round(0.106 * t)), mode="same")
        scores = signal[h + centers[:, None] + offsets].sum(0)
        mids.append(offsets[scores.argmax()])
    if len(mids) < 7:
        return
    dy = round(np.median(mids))
    reg = dict(grid, pitch=float(pitch))
    tiles = [cell(a, reg, j, 2, int(dx), dy) for j in range(10)]
    if any(t is None for t in tiles):
        return
    return np.stack(tiles), dict(reg, dx=int(dx), dy=dy)


def read(r, templates):
    a = cut(r)
    grid = locate(a, templates)
    if not grid:
        return dict(r, score=[0] * 4)
    result = line(a, grid)
    if not result:
        return dict(r, score=[0] * 4)
    tiles, grid = result
    np.save(P / (r["id"] + ".npy"), tiles)
    return dict(r, **grid)


def scan():
    RAW.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect("file:.cache/midu.sqlite?mode=ro", uri=True) as db:
        rows = candidates(db)
    templates = list(bank(rows))
    with ThreadPoolExecutor(4) as pool:
        result = list(pool.map(lambda r: read(r, templates), rows))
    (P / "grids.json").write_text(json.dumps(result))


if __name__ == "__main__":
    scan()
