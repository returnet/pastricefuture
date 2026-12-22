"""Independent re-reads using additional published training samples and offset voting."""

import json

import cv2 as cv
import numpy as np
import torch

from pipeline.decimal_digits import crops, load
from pipeline.revisit import OUT, source
from pipeline.session_model import P, data, model, pairs, train


def fields(q):
    return q.get("sessions") or [q["sections"]]


def dataset(tasks, records):
    items = []
    original = {r["id"] for r in data("aligned")}
    for key, (name, r) in tasks.items():
        if r.get("split") or (name == "aligned" and key not in original):
            continue
        # Reserve every fifth issue day, including both papers, for checks.
        if int(r["pub"][-2:]) % 5 == 0:
            continue
        q = records[key]
        for row, prices in zip(np.load(OUT / (key + ".npy")), fields(q), strict=True):
            for j, (tile, v) in enumerate(zip(row, prices), 1):
                if not v:
                    continue
                hi, lo = pairs(tile)
                digits = list(map(int, str(v // 10)))
                if j not in q.get("abbreviated", []):
                    items.append((hi, digits[:2]))
                elif j % 2 == 0:
                    items.append((hi, [10, 10]))
                items.append((lo, digits[2:]))
    return items


@torch.no_grad()
def scan(tasks, device, seeds):
    readers = []
    for s in seeds:
        net = model()
        net.load_state_dict(
            torch.load(P / f"pairs-{s}.pt", map_location="cpu", weights_only=True)
        )
        readers.append(net.eval().to(device))
    for group in ["aligned", "previous", "grids"]:
        keys = [key for key, (name, r) in tasks.items() if name == group]
        checkers = [
            load(seed).to(device)
            for seed in ((96, 97) if group == "aligned" else (27, 81))
        ]
        out = {}
        for i in range(0, len(keys), 18):
            batch = keys[i : i + 18]
            raw = np.stack([np.load(OUT / (key + ".npy")) for key in batch])
            flat = raw.reshape(-1, 112, 40)
            patches = np.stack(
                [
                    cv.resize(part, (32, 40), interpolation=cv.INTER_AREA)
                    for tile in flat
                    for part in pairs(tile)
                ]
            )
            x = torch.tensor(patches[:, None], device=device)
            shifts = [(0, 0), (2, 0), (-2, 0), (0, 2), (0, -2)]
            aug = torch.cat([x.roll((y, u), (-2, -1)) for u, y in shifts])
            scores = [
                m(aug).reshape(len(shifts), *raw.shape[:3], 4, 11).softmax(-1).mean(0)
                for m in readers
            ]
            glyphs = np.concatenate(
                [crops(t, 0, y) for t in flat for y in (-5, -2, 1, 4)]
            )
            g = torch.tensor(glyphs[:, None], device=device)
            scores.extend(
                m(g).reshape(*raw.shape[:3], 4, 4, 11).softmax(-1).mean(-3)
                for m in checkers
            )
            for key, prob in zip(
                batch, torch.stack(scores, 1).cpu().numpy(), strict=True
            ):
                out[key] = prob
        np.savez(OUT / (group + ".npz"), **out)
        print(group, len(out), flush=True)


if __name__ == "__main__":
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    tasks = json.loads((OUT / "tasks.json").read_text())
    samples = dataset(tasks, source())
    print(len(samples), flush=True)
    seeds = [701, 703]
    for seed in seeds:
        if not (P / f"pairs-{seed}.pt").exists():
            train(seed, samples, device)
    scan(tasks, device, seeds)
