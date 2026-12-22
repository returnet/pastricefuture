"""Recenter the printed numeral columns using ink density within each tile."""

import json

import cv2 as cv
import numpy as np

from pipeline.section_scan import ROOT
from pipeline.section_split import infer


def recenter(cell):
    # Find text in the central area, avoiding the next column's strokes.
    a = cell.astype(np.float32) / 255
    v = a.copy()
    v[:4] = 0
    v[107:] = 0
    v[v < 0.43] = 0
    v[:, 0:4] = 0
    v[:, 36:] = 0
    v[v.mean(1) > 0.54] = 0
    x = np.arange(40)
    c = v.sum(0)
    mid = np.average(x, weights=c + 0.0001)
    shift = np.clip(mid - 19.5, -4, 4)
    # Fade the paper grain, retaining weak strokes. Move the characters
    # towards the center of their own half, not into adjacent digits.
    img = cv.getRectSubPix(a, (40, 112), (float(19.5 + shift), 55.5))
    img = np.clip((img - 0.17) * 1.30, 0, 1)
    for offset, goal in [(0, 30), (58, 24)]:
        t = img[offset : offset + 54]
        ink = np.minimum(t[:, 6:34].sum(1), 19)
        ink[[0, 1, 2, -1, -2, -3]] = 0
        top = np.where(ink > 7)[0]
        if len(top) < 4:
            continue
        # Ignore the upper/lower border and the decimal on the edge.
        center = (top[0] + top[-1]) / 2
        dy = np.clip(center - goal, -5, 5)
        t[:] = cv.getRectSubPix(t, (40, 54), (19.5, float(26.5 + dy)))
    return img


def prepare():
    rows = json.loads((ROOT / "index.json").read_bytes())["rows"]
    tiles = np.load(ROOT / "cells.npy").copy()
    for source in ["continuation", "bands"]:
        with np.load(ROOT / (source + ".npz")) as z:
            ix = z["ix"]
            use = ~tiles[ix].any(axis=(1, 2))
            tiles[ix[use]] = z["tiles"][use]
    a = np.load(ROOT / "pred-231.npy")
    ink = (tiles[:, :, 7:33] > 152).sum((1, 2))
    # Re-read every potential numeric gap and a deterministic control set.
    ix = np.array(
        [
            i
            for i, r in enumerate(rows)
            if ink[i] > 64
            and ((tiles[i, :, 6:34] > 150).sum(1) > 13).sum() > 2
            and (not r[5] or i % 13 == 0 or a[i].max(-1).min() < 0.8)
        ]
    )
    print(len(ix), flush=True)
    refined = np.stack([recenter(tiles[i]) for i in ix])
    pred = infer(rows, ix, refined)
    np.savez(ROOT / "refined.npz", ix=ix, preds=pred)


if __name__ == "__main__":
    prepare()
