"""Recover contract columns after a change in horizontal placement or order."""

import json
from datetime import date
from pathlib import Path

import cv2 as cv
import numpy as np
import torch

from pipeline.adjudicate import MONTH, assess, proposal
from pipeline.catalog import dump
from pipeline.glyphs import SYMBOLS, load, normalize
from pipeline.reader import glyphs, string
from pipeline.regions import OUT

DEST = Path(".cache/contracts")


def locate(models, a):
    centers = [(x, y) for y in range(113, 212, 5) for x in range(42, 297, 5)]
    h = glyphs(models, a, centers + [(x, y + 35) for x, y in centers])
    lim = h[len(centers) :, SYMBOLS.index("限")]
    result = {}
    for label in MONTH:
        scores = h[: len(centers), SYMBOLS.index(label)] * lim
        if scores.max() < 0.91:
            continue
        x0, y0 = centers[int(scores.argmax())]
        mask = scores > 0.84
        peaks = np.array(centers)[mask]
        if np.max(np.abs(peaks - [x0, y0])) > 22:
            continue
        x, y = np.mean(peaks, axis=0).round().astype(int)
        result[label] = (int(x), int(y))
    if len(result) < 2:
        return {}
    # A lone apparent contract character must not create a price.
    return {
        label: (x, y)
        for label, (x, y) in result.items()
        if any(abs(v - y) < 9 and 29 <= abs(x - u) <= 41 for u, v in result.values())
    }


def candidate(models, a, x, y, label):
    offsets = [(dx, dy) for dy in range(-12, 13, 3) for dx in (-3, 0, 3)]
    pts = [(x + dx, y + 70 + j * 35 + dy) for dx, dy in offsets for j in range(8)]
    accepted = []
    for model in models:
        p = glyphs([model], a, pts).reshape(len(offsets), 8, -1)
        confidence = p.max(axis=2).mean(axis=1)
        best = np.exp(35 * (confidence - confidence.max()))
        value, weights = string(np.average(p, axis=0, weights=best))
        field = {"text": label + "限" + value, "p": [100, 100] + weights}
        v = proposal(field, label + "限")
        if not v or v["unit"] or v["score"] < 92:
            return
        accepted.append(v)
    if len({r["text"] for r in accepted}) == 1:
        return accepted[0]


def run():
    DEST.mkdir(exist_ok=True)
    torch.set_num_threads(3)
    models = [load(f".cache/char{s}.pt") for s in (17, 29)]
    from pipeline.export import rows

    for h in rows("records/headers.csv"):
        if not h["day"]:
            continue
        name = h["id"] + "-2"
        dest = DEST / (name + ".json")
        if dest.exists():
            continue
        rec = json.loads((OUT / (name + ".json")).read_text())
        a = np.pad(
            normalize(cv.imread(str(OUT / (name + ".png")), 0)), ((0, 80), (0, 0))
        )
        heads = locate(models, a)
        quotes = {k: candidate(models, a, x, y, k) for k, (x, y) in heads.items()}
        dest.write_text(
            json.dumps(
                {"id": h["id"], "hash": rec["hash"], "heads": heads, "quotes": quotes},
                ensure_ascii=False,
            )
        )


def merge(items):
    # Evaluate against the unmodified base series to avoid chains of fills.
    pending = []
    for i, item in enumerate(items):
        key = item["id"]
        data = json.loads((DEST / (key + "-2.json")).read_text())
        if data["id"] != key or data["hash"] != item["hash"]:
            raise ValueError("contract source mismatch " + key)
        day = date.fromisoformat(item["date"])
        for k, label in enumerate(MONTH):
            v = data["quotes"].get(label)
            if not v or item["status"][k] != "unread":
                continue
            peers = [
                x
                for j, x in enumerate(item["ticks"])
                if x and item["status"][j] != "unit_context"
            ]
            if not peers:
                peers = [
                    x
                    for j, x in enumerate(item["sections"])
                    if x and item["status"][j + 3] != "unit_context"
                ]
            context = [
                r["ticks"][k]
                for r in items[max(0, i - 7) : i + 8]
                if r["ticks"][k]
                and r["status"][k] != "unit_context"
                and abs((date.fromisoformat(r["date"]) - day).days) <= 10
            ]
            if (
                len(peers) > 0
                and len(context) >= 2
                and assess(v, peers, context) == "printed"
            ):
                pending.append((item, k, v))
    for row, k, v in pending:
        row["ticks"][k] = v["value"]
        row["raw"][k] = v["text"]
        row["readings"][k] = v["source"]
        row["status"][k] = "contract_scan"
    return len(pending)


if __name__ == "__main__":
    run()
    items = json.loads(Path(".cache/proposals.json").read_text())
    print("additional contract prices", merge(items))
    Path(".cache/with-contracts.json").write_bytes(dump(items))
