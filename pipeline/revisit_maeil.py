"""Find additional candidates in the early vertical tables. All results require review."""

import json
from pathlib import Path

import cv2 as cv
import numpy as np

from pipeline.adjudicate import EXACT, MONTH, ORDINALS, restore_unit
from pipeline.export import ticks
from pipeline.glyphs import load, normalize
from pipeline.reader import glyphs, string
from pipeline.revisit import OUT


def hypotheses(ms, a, x, y):
    offsets = [(u, v) for u in [-4, 0, 4] for v in [-6, -3, 0, 3, 6]]
    coords = [(x + u, y + v + 35 * j) for u, v in offsets for j in range(8)]
    votes = []
    for model in ms:
        pred = glyphs([model], a, coords).reshape(len(offsets), 8, -1)
        text, conf = string(pred.mean(0))
        votes.append([text.strip("·"), min(conf[: len(text.rstrip("·"))], default=0)])
    return votes


def retry():
    ms = [load(f".cache/char{s}.pt") for s in [17, 29]]
    results = []
    for q in json.loads(Path("records/observations.json").read_text()):
        ids = q["id"] + "-2"
        first, second = [
            json.loads(Path(".cache", f, ids + ".json").read_text())
            for f in ["ocr", "second"]
        ]
        if not q["hash"] == first["hash"] == second["hash"]:
            raise ValueError(ids)
        a = np.pad(
            normalize(cv.imread(".cache/regions/" + ids + ".png", 0)),
            100,
            constant_values=0.12,
        )
        for j, value in enumerate(q["ticks"] + q["sections"]):
            if value is not None:
                continue
            header = MONTH[j] + "限" if j < 3 else ORDINALS[j - 3] + "節"
            targets = [
                c
                for r in [first, second]
                for c in r["settle" if j < 3 else "sections"]
                if c["text"].startswith(header)
            ]
            if j >= 3:
                targets.append(first["sections"][j - 3])
            for x, y in dict.fromkeys(tuple(c["xy"]) for c in targets):
                if not (22 < x < a.shape[1] - 22 and 25 < y < a.shape[0] - 270):
                    continue
                votes = hypotheses(ms, a, x, y)
                if votes[0][0] != votes[1][0]:
                    continue
                word = votes[0][0]
                if not EXACT.fullmatch(word):
                    fixed = restore_unit(word)
                    if not fixed:
                        continue
                    word = fixed[0]
                if not word.endswith("錢"):
                    continue
                results.append(
                    [
                        q["id"],
                        q["date"],
                        j,
                        x - 100,
                        y - 100,
                        word,
                        ticks(word),
                        votes,
                        q["ticks"],
                        q["sections"],
                    ]
                )
                break
    (OUT / "early.json").write_text(json.dumps(results, ensure_ascii=False))
    print(len(results))


if __name__ == "__main__":
    retry()
