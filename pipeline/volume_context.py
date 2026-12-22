"""Screen printed turnover columns for atypical neighboring market layouts.

Run after volume_scan. Correlation is a review trigger, never a market ID.
"""

import csv
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import cv2 as cv

from pipeline.volume import records
from pipeline.volume_scan import OUT, image, sharpen


def context(location):
    key, band, x, y = location
    page = image(key, band)
    tile = page[max(0, y - 125) : y + 240, max(0, x - 200) : x + 250]
    tile = cv.copyMakeBorder(
        tile,
        max(0, 125 - y),
        0,
        max(0, 200 - x),
        max(0, x + 250 - page.shape[1]),
        cv.BORDER_CONSTANT,
        value=210,
    )
    tile = sharpen(tile)
    tile[55:265, 183:218] = 128
    return cv.resize(tile, (150, 122), interpolation=cv.INTER_AREA)


def assess(group):
    # Sample across the year and exclude the candidate itself from comparisons.
    refs = [(item[0], context(item)) for item in group[:: max(1, len(group) // 6)]]
    for item in group:
        key = item[0]
        tile = context(item)
        best = 0
        for other, ref in refs:
            if key == other:
                continue
            for left, right in ((18, 58), (74, 122)):
                anchor = ref[26:77, left:right]
                if anchor.std() < 6:
                    continue
                crop = tile[14:89, left - 10 : right + 10]
                result = cv.matchTemplate(crop, anchor, cv.TM_CCOEFF_NORMED)
                best = max(best, cv.minMaxLoc(result)[1])
        yield key, round(best, 3)


def audit_layouts():
    hits = json.loads((OUT / "hits.json").read_bytes())
    boxes = json.loads((OUT / "boxes.json").read_bytes())
    groups = defaultdict(list)
    ledger = records()
    for key, r in ledger.items():
        if r["paper"] == "매일신보":
            continue
        _, band, x, y, *_ = hits[key][0]
        left, top, *_ = boxes[key][band]
        x0, y0, x1, y1 = map(int, r["rect"].split())
        if not (x0 <= x + left < x1 and y0 <= y + top < y1):
            raise ValueError("turnover heading outside recorded crop " + key)
        groups[r["paper"], r["date"][:4], band].append((key, band, x, y))
    with ThreadPoolExecutor(5) as pool:
        batches = pool.map(lambda group: list(assess(group)), groups.values())
        with (OUT / "context-review.csv").open("w") as stream:
            writer = csv.writer(stream)
            writer.writerow(["id", "paper", "date", "neighbor_score", "review"])
            for batch in batches:
                for key, score in batch:
                    writer.writerow(
                        [
                            key,
                            ledger[key]["paper"],
                            ledger[key]["date"],
                            score,
                            score < 0.38,
                        ]
                    )


if __name__ == "__main__":
    audit_layouts()
