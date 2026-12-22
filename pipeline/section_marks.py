"""Read non-uniformly spaced columns by following individual printed decimal marks."""

import json

import cv2 as cv
import numpy as np

from pipeline.glyphs import normalize
from pipeline.section_scan import CACHE, ROOT
from pipeline.section_split import infer


def track(image, x, y, pitch, year):
    best = None
    modern = year >= "1935"
    for level in (9, 17, 25, 34):
        a = image[y - 32 : y + 33, : x + 24]
        ink = cv.adaptiveThreshold(
            cv.GaussianBlur(a, (3, 3), 0.6),
            255,
            cv.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv.THRESH_BINARY_INV,
            21,
            level,
        )
        _, _, stats, centers = cv.connectedComponentsWithStats(ink)
        points = []
        for (u, v, w, h, n), (cx, cy) in zip(stats[1:], centers[1:]):
            if not (
                4 <= w <= 19
                and 5 <= h <= 21
                and 12 <= n <= 240
                and v > 0
                and v + h < len(a)
            ):
                continue
            if modern and (w > 16 or h > 17 or w > 1.9 * h):
                continue
            points.append((cx, cy - 32 + y))
        for px, py in points:
            if abs(px - x) > 12 or abs(py - y) > 14:
                continue
            pos = [(px, py)]
            penalty = 0.1 * abs(px - x) + 0.25 * abs(py - y)
            while len(pos) < 10:
                u, v = pos[-1]
                opt = []
                for cx, cy in points:
                    dx = u - cx
                    if modern:
                        if not 24 <= dx <= 55:
                            continue
                    elif abs(dx - pitch) > 8:
                        continue
                    if abs(cy - v) > 6 or abs(cy - y) > 21:
                        continue
                    opt.append((abs(cy - v) + abs(dx - pitch) * 0.25, cx, cy))
                if not opt:
                    break
                error, cx, cy = min(opt)
                penalty += error
                pos.append((cx, cy))
            merit = 10 * len(pos) - penalty
            if best is None or merit > best[0]:
                best = (merit, pos)
    if not best or len(best[1]) < 2:
        return []
    return best[1]


def run():
    cv.setNumThreads(1)
    index = json.loads((ROOT / "index.json").read_bytes())["rows"]
    partial = json.loads((ROOT / "partial.json").read_bytes())
    tasks = json.loads((CACHE / "tasks.json").read_bytes())
    coords = {}
    ids = []
    tiles = []
    for i in range(0, len(index), 10):
        key, pub, _, _, group, *_ = index[i]
        if group not in ("aligned", "partial"):
            continue
        r = partial[key] if group == "partial" else tasks[key][1]
        if all(row[5] for row in index[i : i + 10]):
            continue
        x, y = r["cx"], r["cy"]
        pitch = 43 if pub >= "1935" else r["pitch"]
        img = cv.imread(".cache/bridge/wide/" + key + ".png", 0)
        marks = track(img, x, y, pitch, pub)
        if not marks:
            continue
        coords[key] = np.round(marks, 2).tolist()
        # Some early commas sit to the right of both digits.
        shift = marks[0][0] - x if abs(marks[0][0] - x) > 6 else 0
        for j, (cx, cy) in enumerate(marks):
            width = min(
                [pitch]
                + [abs(marks[u][0] - cx) for u in [j - 1, j + 1] if 0 <= u < len(marks)]
            )
            h = r["match"][-1]
            if pub >= "1935":
                h = 17.3 if pub < "1938" else 18.5
            if cx - shift < width * 0.5:
                continue
            raw = cv.getRectSubPix(
                img,
                (round(width * 0.98), round(h * 6.16)),
                (float(cx - shift), float(cy)),
            )
            tiles.append(
                cv.resize(normalize(raw), (40, 112), interpolation=cv.INTER_AREA)
            )
            ids.append(i + j)
    (ROOT / "marks.json").write_text(json.dumps(coords))
    print(len(ids), len(coords), flush=True)
    a = np.stack(tiles)
    preds = infer(index, ids, a)
    np.savez(ROOT / "marks.npz", ix=ids, tiles=np.uint8(a * 255), preds=preds)


if __name__ == "__main__":
    run()
