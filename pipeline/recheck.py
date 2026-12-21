"""Second pass with a locally aligned grid, evaluated independently of the first result."""

import json
from pathlib import Path

import cv2 as cv
import numpy as np
import torch

from pipeline.export import rows
from pipeline.glyphs import SYMBOLS, load, normalize
from pipeline.reader import glyphs, string
from pipeline.regions import OUT


def grid(ms, a, xs, cy):
    # Adjust a column's vertical registration using all glyphs, not predicted prices.
    coords = [
        (-2, -5),
        (2, -5),
        (0, -8),
        (-3, -1),
        (0, 0),
        (3, 1),
        (-2, 5),
        (2, 5),
        (0, 8),
    ]
    pts = [
        (x + dx, cy + dy + 35 * j) for x in xs for dx, dy in coords for j in range(8)
    ]
    prob = glyphs(ms, a, pts).reshape(len(xs), len(coords), 8, -1)
    rs = []
    for x, p in zip(xs, prob):
        scores = p.max(axis=2).mean(axis=1)
        quality = np.exp(20 * (scores - scores.max()))
        text, confidence = string(np.average(p, axis=0, weights=quality))
        rs.append({"text": text, "p": confidence, "xy": [x, cy]})
    return rs


def align(ms, a, r):
    r["x"] + 100
    settle = r["settle"]
    # Printed height of the contracts differs from the trading table in the earlier issues.
    start = settle[0]["xy"][0]
    loc = settle[0]["xy"][1]
    if r["match"] < 4.5:
        # The column headings moved left in the summer layout.
        centers = [(x, y) for x in range(111, 371, 5) for y in range(230, 305, 6)]
        rr = glyphs(
            ms, a, [(x, y) for x, y in centers] + [(x, y + 35) for x, y in centers]
        )
        scores = (
            np.array([rr[: len(centers), SYMBOLS.index(c)] for c in "先中當"]).max(0)
            + rr[len(centers) :, SYMBOLS.index("限")]
        )
        i = scores.argmax()
        if scores[i] < 1.6:
            return []
        x, y = centers[i]
        k = np.argmax([rr[i, SYMBOLS.index(c)] for c in "先中當"])
        start = int(x - k * 35)
        loc = y + 70
    yc = 360 if loc >= 340 else 325
    xs = [start + j * 35 for j in range(3)]
    if min(xs) < 20:
        return []
    hdr = glyphs(
        ms,
        a,
        [
            (x + dx, y + dy)
            for x in xs
            for dx, dy in [(-2, 0), (2, 0), (0, -3), (0, 3)]
            for y in [yc - 70, yc - 35]
        ],
    )
    hdr = hdr.reshape(3, 4, 2, -1).mean(axis=1)
    res = grid(ms, a, xs, yc)
    for h, col in zip(hdr, res):
        word, scores = string(h)
        col["text"] = word + col["text"]
        col["p"] = scores + col["p"]
    if r["match"] >= 4.5:
        for col, prev in zip(res, settle):
            col["text"] = prev["text"][:2] + col["text"][2:]
            col["p"][:2] = prev["p"][:2]
    return res


def run():
    dst = Path(".cache/second")
    dst.mkdir(exist_ok=True)
    models = [load(".cache/char29.pt")]
    torch.set_num_threads(3)
    for h in rows("records/headers.csv"):
        ident = h["id"] + "-2"
        dest = dst / (ident + ".json")
        if dest.exists() and "revision" in json.loads(dest.read_text()):
            continue
        r = json.loads((Path(".cache/ocr") / (ident + ".json")).read_text())
        a = np.pad(
            normalize(cv.imread(str(OUT / (ident + ".png")), 0)),
            100,
            constant_values=0.12,
        )
        xs = [r["x"] + 100 + 35 * j for j in [4, 3, 2, 1, 0, -1]]
        sec = grid(models, a, xs, r["y"] + 155)
        for k, col in enumerate(sec):
            col["text"] = r["sections"][k]["text"][:2] + col["text"]
            col["p"] = r["sections"][k]["p"][:2] + col["p"]
        result = dict(r, revision=2, sections=sec, settle=align(models, a, r))
        dest.write_text(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    run()
