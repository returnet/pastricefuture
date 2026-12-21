"""Join the two runs of an article continued from the left edge of one band to the right of the next."""

import json
import sqlite3
from pathlib import Path

import cv2 as cv
import numpy as np

from pipeline.articles import CLIPS
from pipeline.decimal_grid import GRID, anchors, identify


def stitch(db):
    bank = list(anchors())
    for path in sorted(CLIPS.glob("*.json")):
        r = json.loads(path.read_text())
        if "parts" in r or r["paper"] != "조선신문" or "仁川期米" not in r["title"]:
            continue
        l, t, rt, b = r["rect"]
        if not (900 < b - t < 1180 and rt - l > 1750):
            continue
        row = db.execute(
            "select polygon from evidence where id=?", (r["id"],)
        ).fetchone()
        if not row:
            continue
        pts = json.loads(row[0])
        top = [x for x, y in pts if y < t + 100]
        bottom = [x for x, y in pts if y > b - 100]
        if len(top) < 2 or len(bottom) < 2 or max(top) >= min(bottom):
            continue
        u1, u2 = min(top), max(top)
        v1, v2 = min(bottom), max(bottom)
        total = (u2 - u1) + (v2 - v1)
        if not 960 <= total <= 1250:
            continue
        split = round((t + b) * 0.5)
        height = min(split - t, b - split) + 34
        first = [u1, t, u2, t + height]
        second = [v1, b - height, v2, b]
        a = cv.imread(str(path.with_suffix(".png")), 0)
        cropped = np.hstack([a[-height:, v1 - l : v2 - l], a[:height, u1 - l : u2 - l]])
        if cropped.size < 10000:
            continue
        r["parts"] = [second, first]
        path.write_text(json.dumps(r, ensure_ascii=False))
        cv.imwrite(str(path.with_suffix(".png")), cropped)
        for folder in [GRID, Path(".cache/refined")]:
            (folder / path.name).unlink(missing_ok=True)
        identify(path, bank)


if __name__ == "__main__":
    with sqlite3.connect(".cache/midu.sqlite") as db:
        stitch(db)
