"""Complete Keijo grids across newspaper bands using printed numbers and headings."""

import json
from pathlib import Path

import cv2 as cv
import numpy as np

from pipeline.glyphs import normalize
from pipeline.section_scan import CACHE, ROOT

# Header of section 10 and center of decimal mark in far column.
EXAMPLES = [
    ("00128712613", 448, 190, 581, 42.5),
    ("00129793363", 290, 312, 735, 44.8),
]


def dots(img, y):
    raw = img[y - 34 : y + 35]
    points = []
    for level in (8, 18, 28):
        ink = cv.adaptiveThreshold(
            cv.GaussianBlur(raw, (3, 3), 0.5),
            255,
            cv.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv.THRESH_BINARY_INV,
            21,
            level,
        )
        _, _, stats, centers = cv.connectedComponentsWithStats(ink)
        for (x, v, w, h, n), (cx, cy) in zip(stats[1:], centers[1:]):
            if 11 <= n <= 286 and 4 <= w <= 20 and 4 <= h <= 21 and 8 < cy < 60:
                points.append((cx, cy + y - 34))
    return np.array(points).reshape(-1, 2)


def fit(img, x, y, p, span, drift=4):
    points = dots(img, y)
    if len(points) < 2:
        return
    points -= np.array([x, y], float)
    points = points[(points[:, 0] < 18) & (points[:, 0] > -span * (p + drift))]
    if len(points) < 2:
        return
    j = np.arange(span)
    sx, sy = np.meshgrid(
        np.arange(p - drift, p + drift + 0.1, 0.25), np.arange(-9, 10, 3)
    )
    ideal = sy.ravel()[:, None] - sx.ravel()[:, None] * j
    dist = (ideal[:, :, None] - points[None, None, :, 0]) ** 2 + (
        points[None, None, :, 1] * 0.44
    ) ** 2
    penalty = (
        np.minimum(dist.min(2), 100).sum(1)
        + sy.ravel() ** 2 * 0.1
        + (sx.ravel() - p) ** 2 * 2
    )
    bx = ideal[penalty.argmin()]
    idx = dist[penalty.argmin()].argmin(1)
    mask = (np.abs(points[idx, 0] - bx) < 8) & (np.abs(points[idx, 1]) < 21)
    if mask.sum() < 2:
        return
    delta, base = np.polyfit(j[mask], points[idx][mask], 1)
    if abs(delta[0] + p) > drift + 1 or abs(delta[1]) > 3 or abs(base[0]) > 13:
        return
    pred = base + delta * j[:, None]
    e = np.linalg.norm(pred[:, None, :] - points[None, :, :], axis=2)
    aligned = (pred + points[e.argmin(1)]) / 2
    ok = e.min(1) < 8
    if np.abs(base[0]) > 6:
        aligned[:, 0] -= base[0]
    return aligned + [x, y], ok, -delta[0]


def strip(key):
    return cv.imread(".cache/volume/bands/" + key + "-1.png", 0)[:830, -720:]


def template(key, x, y):
    return normalize(strip(key))[y - 35 : y + 35, x - 17 : x + 17]


def lower(key, year, refs):
    im = strip(key)
    if im is None:
        return
    pic = normalize(im)
    trials = []
    for (_, _, _, cy, p), pat, hy in refs:
        _, peak, _, (x, y) = cv.minMaxLoc(
            cv.matchTemplate(pic[95:430, 140:610], pat, cv.TM_CCOEFF_NORMED)
        )
        x += 157
        y += 130
        if peak < 0.44:
            continue
        row = fit(im[:, ::-1].copy(), 719 - x, y + cy - hy, p, 8, 2.5)
        if row is None:
            continue
        loc, ok, pitch = row
        loc[:, 0] = 719 - loc[:, 0]
        ok &= loc[:, 0] < 660
        if not ok[0] or sum(ok) < 2:
            continue
        # Verify the headings and stop at the paper edge.
        for j, (u, v) in enumerate(loc):
            if not ok[j]:
                continue
            corner = pic[y - 35 : y + 35, round(u) - 15 : round(u) + 15]
            if corner.shape != (70, 30) or (corner > 0.60).sum() < 116:
                ok[j] = False
        trials.append((peak, loc[::-1], ok[::-1], pitch, y))
    if trials:
        return max(trials, key=lambda x: x[0])


def sample(img, loc, ok, p, h):
    out = np.zeros((10, 112, 40), np.uint8)
    for j, (x, y) in enumerate(loc):
        if (
            ok[j]
            and x >= p * 0.45
            and x + p * 0.45 < img.shape[1]
            and y + 2.6 * h < len(img)
        ):
            a = cv.getRectSubPix(
                img, (round(p * 0.97), round(h * 6.16)), (float(x), float(y))
            )
            out[j] = np.uint8(
                np.round(
                    cv.resize(normalize(a), (40, 112), interpolation=cv.INTER_AREA)
                    * 255
                )
            )
    return out


def prepare():
    cv.setNumThreads(1)
    partial = json.loads((ROOT / "partial.json").read_bytes())
    tasks = json.loads((CACHE / "tasks.json").read_bytes())
    rows = json.loads((ROOT / "index.json").read_bytes())["rows"]
    boxes = json.loads(Path(".cache/volume/boxes.json").read_bytes())
    refs = [
        (entry, template("CNTS-" + entry[0], entry[1], entry[2]), entry[2])
        for entry in EXAMPLES
    ]
    records = {}
    ix = []
    cells = []
    for i in range(0, len(rows), 10):
        key, pub, _, _, group, *_ = rows[i]
        if group not in ("partial", "aligned"):
            continue
        r = partial[key] if key in partial else tasks[key][1]
        img = cv.imread(".cache/bridge/wide/" + key + ".png", 0)
        x, y = r["cx"], r["cy"]
        h = r["match"][-1]
        p = r["pitch"]
        if pub[:4] == "1931" and p < 40:
            p = 47
        result = fit(img, x, y, p, 10)
        row = {"rect": r["rect"], "pub": pub}
        picks = {}
        if result:
            loc, ok, pitch = result
            if ok[0] and sum(ok) >= 3 and (group == "partial" or abs(pitch - p) < 1.7):
                tiles = sample(img, loc, ok, pitch, h)
                row.update(main=loc.round(1).tolist(), marks=ok.tolist())
                for j in range(10):
                    if tiles[j].any():
                        picks[j] = tiles[j]
        if group == "partial" and pub >= "1935" and x < 490:
            extra = lower(key, pub[:4], refs)
            if extra:
                peak, loc, ok, pitch, hy = extra
                a = strip(key)
                tiles = sample(a, loc, ok, pitch, h)
                _l, t, u, _b = boxes[key][1]
                xx = u - a.shape[1]
                row.update(
                    second=loc.round(1).tolist(),
                    valid=ok.tolist(),
                    score=round(peak, 3),
                    header=hy,
                    continuation=[
                        xx + int(loc[-1, 0] - pitch * 0.6),
                        t + hy - 52,
                        u,
                        t + min(len(a), int(max(loc[:, 1]) + 65)),
                    ],
                )
                for j in range(2, 10):
                    if tiles[j - 2].any() and j not in picks and not rows[i + j][-1]:
                        picks[j] = tiles[j - 2]
                        row.setdefault("linked", []).append(j + 1)
        records[key] = row
        for j, tile in picks.items():
            ix.append(i + j)
            cells.append(tile)
    print(len(ix), sum(len(r.get("linked", [])) for r in records.values()), flush=True)
    (ROOT / "bands.json").write_text(json.dumps(records))
    return ix, np.stack(cells)


def classify():
    from pipeline.section_split import infer

    rows = json.loads((ROOT / "index.json").read_bytes())["rows"]
    with np.load(ROOT / "bands.npz") as cache:
        ix, tiles = cache["ix"], cache["tiles"]
    preds = infer(rows, ix, tiles.astype(np.float32) / 255)
    np.save(ROOT / "bands-pred.npy", preds)


if __name__ == "__main__":
    ix, tiles = prepare()
    np.savez(ROOT / "bands.npz", ix=ix, tiles=tiles)
    classify()
