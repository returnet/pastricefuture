"""Search above/below the original decimal mark for complete ten-column grids."""

import json

import cv2 as cv
import numpy as np

from pipeline.section_bands import fit, sample
from pipeline.section_scan import CACHE, ROOT
from pipeline.section_split import infer


def expand():
    rows = json.load((ROOT / "index.json").open())["rows"]
    partial = json.load((ROOT / "partial.json").open())
    tasks = json.load((CACHE / "tasks.json").open())
    stored = json.load((ROOT / "bands.json").open())
    coordinates = {}
    ix = []
    tiles = []
    cv.setNumThreads(1)
    for i in range(0, len(rows), 10):
        key, _pub, _k, j, group, *_ = rows[i]
        if group not in ("partial", "aligned"):
            continue
        r = partial[key] if group == "partial" else tasks[key][1]
        x, y, h = r["cx"], r["cy"], r["match"][-1]
        p = r["pitch"]
        if x < 9 * p:
            continue
        known = stored[key].get("marks", [False] * 10)
        if all(known) and all(r["marks"]):
            continue
        im = cv.imread(".cache/bridge/wide/" + key + ".png", 0)
        best = None
        for dy in [0, 22, -22, 44, -44]:
            if y + dy + 40 >= len(im):
                continue
            result = fit(im, x, y + dy, p, 10)
            if result is None:
                continue
            loc, ok, pitch = result
            if sum(ok) < 7 or loc[-1, 0] < p * 0.45 or abs(loc[0, 0] - x) > 11:
                continue
            j = np.arange(10)
            slope, base = np.polyfit(j[ok], loc[ok], 1)
            centers = base + slope * j[:, None]
            err = np.abs(loc[ok] - centers[ok]).mean()
            quality = sum(ok) - err * 0.4 - abs(centers[0, 1] - y) * 0.018
            if best is None or quality > best[0]:
                best = quality, centers, ok, pitch
        if best is None:
            continue
        quality, centers, ok, pitch = best
        new = sample(im, centers, np.ones(10, bool), pitch, h)
        coordinates[key] = {"centers": centers.round(2).tolist(), "dot": ok.tolist()}
        for j, t in enumerate(new):
            if t.any():
                tiles.append(t)
                ix.append(i + j)
    (ROOT / "realign.json").write_text(json.dumps(coordinates))
    print(len(ix), flush=True)
    a = np.stack(tiles)
    preds = infer(rows, ix, a.astype(np.float32) / 255)
    np.savez(ROOT / "realign.npz", ix=ix, tiles=a, preds=preds)


if __name__ == "__main__":
    expand()
