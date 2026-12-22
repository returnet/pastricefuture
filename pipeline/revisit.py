"""Second pass over remaining gaps. Work only on local evidence, never edit the release."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv
import numpy as np

from pipeline.bridge_scan import P
from pipeline.catalog import read_release
from pipeline.decimal_digits import cell
from pipeline.glyphs import normalize
from pipeline.session_model import data, tiles

OUT = Path(".cache/retry")


def source():
    _, release = read_release(Path("public/data"))
    return {q["id"]: q for q in release["quotes"] + release["first"]}


def blocks(job):
    name, r = job
    key = r["id"]
    dest = OUT / (key + ".npy")
    if dest.is_file():
        return
    if r.get("split"):
        # These reviewed first-band clips end five pitches right of 先限.
        # Do not look past the first three visible headings.
        l, t, bottom_x, b = r["rect"]
        p, step = (37, 110) if bottom_x - l <= 333 else (48, 145)
        a = normalize(
            cv.imread(".cache/pages/" + r["hash"] + ".jpg", 0)[t:b, l:bottom_x]
        )
        grid = {
            "x": a.shape[1] - 6 * p,
            "y": a.shape[0] - round(0.55 * step) - 3 * step,
            "pitch": p,
            "step": step,
            "slope": 0,
        }
        cols = np.zeros((3, 10, 112, 40), np.float32)
        for k in range(3):
            for j in range(3):
                tile = cell(a, grid, j, k)
                if tile is not None:
                    cols[k, j] = tile
        np.save(dest, cols)
        return
    far = tiles(r, name)
    if name == "aligned":
        np.save(dest, far[None])
        return
    root = Path(".cache/columns") if name == "previous" else P / "raw"
    a = normalize(cv.imread(str(root / (key + ".png")), 0))
    series = []
    for k in range(2):
        cols = []
        for j in range(10):
            t = cell(
                a, r, j, k, round(r["dx"] * (k + 1) / 3), round(r["dy"] * (k + 1) / 3)
            )
            cols.append(t if t is not None else np.zeros_like(far[0]))
        series.append(cols)
    np.save(dest, np.stack([*series, far]))


def prepare():
    OUT.mkdir(exist_ok=True)
    records = source()
    tasks = {}
    for name in ["previous", "grids", "aligned"]:
        for r in data(name):
            key = r["id"]
            if key not in records or not r.get("pitch"):
                continue
            q = records[key]
            if q["hash"] != r["hash"]:
                raise ValueError(key)
            if name != "aligned" and (
                not q.get("sessions") or len(q["sections"]) != 10 or q.get("other")
            ):
                continue
            if name == "grids" and (min(r["score"]) < 0.34 or q["quality"] == "draft"):
                continue
            tasks[key] = (name, r)
    for key, q in records.items():
        if (
            q.get("sessions")
            and q["quality"] == "draft"
            and q["date"].startswith("1927")
        ):
            tasks[key] = ("previous", dict(q, split=True, pub=q["date"]))
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(blocks, tasks.values()))
    (OUT / "tasks.json").write_text(json.dumps(tasks))
    print(len(tasks))


def retry_alignment():
    from pipeline.session_reread import keijo

    tasks = json.loads((OUT / "tasks.json").read_text())
    missing = [
        q
        for q in json.loads(Path("records/first.json").read_bytes())
        if q["id"] not in tasks
    ]

    def retry(q):
        for level in [8, 19, 5, 26]:
            r = keijo(q, threshold=level, output=OUT)
            if r and all(r["marks"]) and r["loss"] < 40:
                dest = OUT / (q["id"] + ".npy")
                np.save(dest, np.load(dest)[None])
                return r

    with ThreadPoolExecutor(4) as pool:
        results = list(filter(None, pool.map(retry, missing)))
    for r in results:
        tasks[r["id"]] = ["aligned", r]
    (OUT / "tasks.json").write_text(json.dumps(tasks))
    print(len(results), "more of", len(missing))


if __name__ == "__main__":
    prepare()
    retry_alignment()
