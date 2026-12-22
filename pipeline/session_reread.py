"""Re-extract distant-delivery morning columns from the original scans."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv
import numpy as np

from pipeline.bridge_scan import P, line
from pipeline.glyphs import normalize

WIDE = P / "wide"


def wide(q):
    key = q["id"]
    r = json.loads(Path(".cache/keijo", key + ".json").read_text())
    l, t, right, b = q["rect"]
    if r["rect"] != q["rect"] or r["hash"] != q["hash"]:
        raise ValueError(key)
    cx = l + r["cx"]
    l = max(0, cx - 565)
    path = WIDE / (key + ".png")
    if not path.is_file():
        a = cv.imread(".cache/pages/" + q["hash"] + ".jpg", 0)
        cv.imwrite(str(path), a[t:b, l:right], [cv.IMWRITE_PNG_COMPRESSION, 1])
    return dict(r, rect=[l, t, right, b], cx=cx - l)


def keijo(q, *, threshold=13, output=P):
    r = wide(q)
    a = cv.imread(str(WIDE / (r["id"] + ".png")), 0)
    x, y = r["cx"], r["cy"]
    # Dots or commas form one straight line, even on slanted pages.
    b = a[y - 35 : y + 36, : x + 20]
    th = cv.adaptiveThreshold(
        cv.GaussianBlur(b, (3, 3), 0.55),
        255,
        cv.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv.THRESH_BINARY_INV,
        21,
        threshold,
    )
    _, _, stats, centers = cv.connectedComponentsWithStats(th)
    dots = np.array(
        [
            (cx, cy + y - 35)
            for (u, v, w, h, n), (cx, cy) in zip(stats[1:], centers[1:])
            if 14 <= n <= 265
            and 4 <= w <= 20
            and 5 <= h <= 21
            and v > 1
            and v + h < len(b) - 1
            and abs(cy - 35) < 24
        ]
    )
    if len(dots) < 8:
        return
    first = dots[(abs(dots[:, 0] - x) < 14) & (abs(dots[:, 1] - y) < 15)]
    if not len(first):
        return
    best = None
    for fx, fy in first:
        for nx, ny in dots:
            pitch = (fx - nx) / 9
            if not 31 < pitch < 55 or abs(ny - fy) > 16:
                continue
            j = np.arange(10)
            pred = np.stack([fx - pitch * j, fy + j * (ny - fy) / 9], 1)
            dist = np.linalg.norm(pred[:, None, :] - dots, axis=2)
            ds = dist.min(1)
            loss = np.minimum(ds, 14).sum() + abs(fy - y) * 0.5 + abs(fx - x) * 0.3
            if best is None or loss < best[0]:
                best = (loss, dots[dist.argmin(1)], ds)
    if not best or best[0] > 57:
        return
    loss, loc, ds = best
    ok = ds < 8
    if sum(ok) < 8:
        return
    indices = np.arange(10)
    slope, base = np.polyfit(indices[ok], loc[ok], 1)
    reg = base + slope * indices[:, None]
    loc = np.where(ok[:, None], (reg + loc) / 2, reg)
    p = -slope[0]
    # The comma type used in 1931 is offset to the right of the figures.
    if abs(base[0] - x) > 7:
        loc[:, 0] -= base[0] - x
    unit = r["match"][-1]
    out = []
    for u, v in loc:
        if u - p / 2 < 0 or v + unit * 3.08 >= len(a):
            return
        tile = cv.getRectSubPix(
            a, (round(p * 0.97), round(unit * 6.16)), (float(u), float(v))
        )
        out.append(cv.resize(normalize(tile), (40, 112), interpolation=cv.INTER_AREA))
    np.save(output / (r["id"] + ".npy"), np.stack(out))
    r.update(
        pitch=round(p, 2), loss=round(float(loss), 2), marks=ok.tolist(), date=q["date"]
    )
    return r


def previous(path):
    r = json.loads(path.read_text())
    if r["n"] != 10:
        return
    a = normalize(cv.imread(str(Path(".cache/columns") / (path.stem + ".png")), 0))
    result = line(a, r)
    if not result:
        return
    tiles, g = result
    np.save(P / ("old-" + path.stem + ".npy"), tiles)
    return g


def run():
    WIDE.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(4) as pool:
        ks = list(
            filter(
                None,
                pool.map(keijo, json.loads(Path("records/first.json").read_bytes())),
            )
        )
        (P / "aligned.json").write_text(json.dumps(ks))
        print(len(ks), flush=True)
        old = list(
            filter(
                None, pool.map(previous, sorted(Path(".cache/refined").glob("*.json")))
            )
        )
        (P / "previous.json").write_text(json.dumps(old))
        print(len(old), flush=True)


if __name__ == "__main__":
    run()
