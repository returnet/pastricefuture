"""Rebuild the issue-excluded visual comparison queue from frozen stroke tiles.

The queue is evidence for inspection only. It never rewrites a price ledger.
"""

import csv
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

import cv2 as cv
import numpy as np

CACHE = Path(".cache/stroke-review")


def rank(value):
    return sha256(("midu-holdout-2|" + value).encode()).digest()


def identity(row):
    return row[0], row[2], row[3]


def load_rows(path):
    with path.open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def select(meta, flags, edits):
    marked = set()
    for r in flags:
        i = int(r["index"])
        if list(meta[i]) != [
            r["id"],
            r["pub"],
            int(r["contract"]),
            int(r["step"]),
            int(r["jeon"]),
        ]:
            raise ValueError("Wrong tile order or source version")
        marked.add(i)
    previous = {
        (r["id"], int(r["contract"]), int(r["step"]))
        for r in edits
        if r["field"] == "price"
    }
    clean = set(range(len(meta))) - marked
    controls = set(
        sorted(clean, key=lambda i: rank("|".join(map(str, identity(meta[i])))))[:100]
    )
    candidates = {i for i in marked if identity(meta[i]) not in previous}
    masked = sorted(candidates | controls, key=lambda i: rank("mask|" + str(i)))
    return sorted(clean - controls), masked, controls


def neighbors(meta, tiles, probabilities, pool, queries, half):
    # Compare the two printed digit pairs separately. Restrict the match to
    # the middle of a column to avoid adjacent numerals and paper rules.
    rows = slice(58, 107) if half else slice(5, 54)
    features = np.stack(
        [
            cv.resize(t, (9, 25), interpolation=cv.INTER_AREA)
            for t in tiles[:, rows, 6:34]
        ]
    )
    features = np.maximum(features - 0.15, 0).reshape(len(tiles), -1)
    features /= np.linalg.norm(features, axis=1, keepdims=True).clip(0.001)
    pattern = features[pool].T
    for j in range(0, len(queries), 60):
        batch = queries[j : j + 60]
        for i, similarity in zip(batch, features[batch] @ pattern, strict=True):
            top = np.argpartition(-similarity, 64)[:64]
            digits = []
            for b in sorted(top, key=lambda b: -similarity[b]):
                u = pool[b]
                if meta[u][1] == meta[i][1] or (
                    not half and probabilities[u, 0, 10] > 0.75
                ):
                    continue
                digits.append(str(meta[u][-1])[2 * half : 2 * half + 2])
                if len(digits) == 9:
                    break
            yield Counter(digits).most_common(1)[0] if digits else ("", 0)


def main():
    meta = json.loads((CACHE / "meta.json").read_bytes())
    tiles = np.load(CACHE / "tiles.npy", mmap_mode="r")
    scores = np.load(CACHE / "scores.npy")
    pool, queries, controls = select(
        meta,
        load_rows(Path("records/price-flags-69b6301cb735fb8a.csv")),
        load_rows(Path("records/print-corrections.csv")),
    )
    # Run the two halves in sequence to bound peak memory usage.
    won = list(neighbors(meta, tiles, scores, pool, queries, 0))
    jeon = neighbors(meta, tiles, scores, pool, queries, 1)
    with (CACHE / "recheck.csv").open("w") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(
            ["number", "id", "pub", "contract", "step", "before", "cohort", "won", "votes_won", "jeon", "votes_jeon"]
        )
        for number, (i, a, b) in enumerate(zip(queries, won, jeon, strict=True), 1):
            out.writerow(
                [number, *meta[i], "control" if i in controls else "flag", *a, *b]
            )


if __name__ == "__main__":
    main()
