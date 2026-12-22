"""Read labelled 當中先 columns at several line spacings, with explicit units."""

import json
from pathlib import Path

import cv2 as cv
import numpy as np
import torch

from pipeline.adjudicate import EXACT, MONTH
from pipeline.catalog import read_release
from pipeline.export import ticks
from pipeline.glyphs import SYMBOLS, load, normalize
from pipeline.reader import patch
from pipeline.section_scan import ROOT


@torch.no_grad()
def run():
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    models = [load(f".cache/char{s}.pt").to(dev).eval() for s in (17, 29)]
    _, data = read_release(Path("public/data"))
    items = []
    for q in data["quotes"]:
        if not q.get("status"):
            continue
        k = q["id"]
        r = json.loads(Path(".cache/contracts", k + "-2.json").read_bytes())
        if q["hash"] != r["hash"]:
            raise ValueError(k)
        second = json.loads(Path(".cache/second", k + "-2.json").read_bytes())
        coords = r["heads"]
        a = np.pad(
            normalize(cv.imread(".cache/regions/" + k + "-2.png", 0)),
            ((0, 148), (0, 0)),
        )
        for m, tag in enumerate(MONTH):
            if tag in coords:
                x, y = coords[tag]
            else:
                match = [
                    z["xy"]
                    for z in second["settle"]
                    if z["text"].startswith(tag + "限")
                ]
                if len(match) != 1:
                    continue
                x, y = match[0][0] - 100, match[0][1] - 170
            if not 20 <= x < 650 or not 80 <= y < 290:
                continue
            items.append((k, m, x, y, a))
    result = []
    for start in range(0, len(items), 24):
        batch = items[start : start + 24]
        variants = [
            (dx, dy, p)
            for p in (34, 35, 36)
            for dy in range(-9, 13, 3)
            for dx in (-2, 1)
        ]
        x = np.stack(
            [
                patch(a, x + dx, y + dy + p * j)
                for key, m, x, y, a in batch
                for dx, dy, p in variants
                for j in range(11)
            ]
        )
        z = torch.tensor(x[:, None], device=dev)
        scores = (
            torch.stack(
                [torch.cat([net(t).softmax(1) for t in z.split(512)]) for net in models]
            )
            .cpu()
            .numpy()
            .reshape(2, len(batch), len(variants), 11, -1)
        )
        for i, (key, m, x, y, a) in enumerate(batch):
            choices = []
            for arr in scores[:, i]:
                words = {}
                for pred in arr:
                    text = "".join(SYMBOLS[d] for d in pred.argmax(1))
                    if not text.startswith(MONTH[m] + "限") or "錢" not in text:
                        continue
                    end = text.index("錢") + 1
                    w = text[2:end]
                    if not EXACT.fullmatch(w):
                        continue
                    val = ticks(w)
                    if not 10000 <= val <= 80000:
                        continue
                    sc = pred[:end].max(1)
                    words.setdefault(w, []).append(
                        float(sc.mean() * 0.6 + sc.min() * 0.4)
                    )
                choices.append(
                    sorted(
                        [
                            (sum(vals), len(vals), max(vals), w, ticks(w))
                            for w, vals in words.items()
                        ],
                        reverse=True,
                    )
                )
            result.append((key, m, x, y, choices))
        if start % 240 == 0:
            print(start, len(items), flush=True)
    (ROOT / "maeil.json").write_text(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    run()
