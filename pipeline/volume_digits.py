"""Read 出來高 amounts in seok, excluding the tested issue dates from training."""

import csv
import json
from datetime import date
from pathlib import Path

import cv2 as cv
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from pipeline.catalog import read_release
from pipeline.volume_scan import OUT, C, K, image

ROOT = Path(".cache/accuracy")


def crop(key, hit, keijo):
    _, i, x, y, u, v, label, _, _, end = hit
    w, h = (K if keijo else C)[label][4:6]
    if keijo and abs(x - u) <= 10:
        l = (x + u) // 2 - round(w * 0.6)
        r = l + round(w * 1.2)
        t, b = y + int(h * 0.5), v - int(0.34 * h)
    elif keijo:
        l, r, t, b = x - 14, x + 14, y + 53, y + 302
    else:
        l, r = x - round(w * 0.64), x + round(w * 0.64)
        t, b = y + end - 269, y + end + 67
    if keijo and label in (0, 14, 15):
        t -= 5
    a = image(key, i)
    if (
        a is None
        or t < 0
        or min(r, a.shape[1]) - max(l, 0) < 13
        or min(b, len(a)) - t < 56
    ):
        return
    return cv.resize(a[t:b, max(0, l) : r], (32, 160), interpolation=cv.INTER_AREA)


def prepare():
    from concurrent.futures import ThreadPoolExecutor

    _, d = read_release(Path("public/data"))
    by = {q["id"]: q for q in d["first"] + d["quotes"]}
    hits = json.loads((OUT / "hits.json").read_bytes())

    def task(key):
        return key, crop(key, hits[key][0], by[key].get("basis") == "first")

    with ThreadPoolExecutor(4) as pool:
        crops = {
            k: x
            for k, x in pool.map(
                task, [k for k, opts in hits.items() if opts and opts[0][0] >= 0.345]
            )
            if x is not None
        }
    np.savez(ROOT / "volume-crops.npz", **crops)


def net():
    layers = []
    c = 1
    for f in [24, 40, 56, 64]:
        layers.extend(
            [
                nn.Conv2d(c, f, 3, padding=1, bias=False),
                nn.BatchNorm2d(f),
                nn.ReLU(),
                nn.MaxPool2d(2),
            ]
        )
        c = f
    return nn.Sequential(
        *layers,
        nn.Flatten(),
        nn.Linear(1280, 192),
        nn.BatchNorm1d(192),
        nn.ReLU(),
        nn.Dropout(0.25),
        nn.Linear(192, 44),
    )


def train(seed):
    torch.manual_seed(seed)
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    _, d = read_release(Path("public/data"))
    dates = {row[0]: row[1] for row in d["news"]}
    with (Path("records") / "volumes.csv").open() as stream:
        ledger = {
            row["id"]: row["volume"]
            for row in csv.DictReader(stream)
            if row["volume"].endswith("00")
        }
    with np.load(ROOT / "volume-crops.npz") as f:
        keys = sorted(f.files)
        a = np.stack([f[k] for k in keys])
    lo, hi = np.percentile(a, [3, 78], axis=(1, 2), keepdims=True)
    x = torch.tensor(
        np.clip((hi - a) / np.maximum(30, hi - lo), -0.18, 1.4)[:, None],
        dtype=torch.float32,
        device=dev,
    )
    y = torch.tensor(
        [
            [
                int(c) if c.isdigit() else 10
                for c in ledger.get(k, "")[:-2].rjust(4, "-")
            ]
            for k in keys
        ],
        device=dev,
    )
    folds = np.array([date.fromisoformat(dates[k]).toordinal() % 3 for k in keys])
    result = {}
    for fold in range(3):
        model = net().to(dev)
        opt = torch.optim.AdamW(model.parameters(), lr=0.002)
        train = torch.tensor(
            [i for i, k in enumerate(keys) if folds[i] != fold and k in ledger],
            device=dev,
        )
        for epoch in range(32):
            if epoch == 23:
                opt.param_groups[0]["lr"] = 0.00045
            for idx in train[torch.randperm(len(train), device=dev)].split(144):
                batch = x[idx]
                theta = torch.eye(2, 3, device=dev)[None].repeat(len(idx), 1, 1)
                theta += torch.randn_like(theta) * torch.tensor(
                    [[0.06, 0.05, 0.07], [0.004, 0.04, 0.048]], device=dev
                )
                sample = F.grid_sample(
                    batch,
                    F.affine_grid(theta, batch.shape, align_corners=False),
                    align_corners=False,
                )
                loss = F.cross_entropy(model(sample).reshape(-1, 11), y[idx].flatten())
                opt.zero_grad()
                loss.backward()
                opt.step()
        model.eval()
        with torch.no_grad():
            for ix in np.array_split(np.where(folds == fold)[0], 16):
                batch = x[torch.tensor(ix, device=dev)]
                pred = (
                    torch.stack(
                        [
                            model(batch.roll(shift, (2, 3)))
                            .reshape(-1, 4, 11)
                            .softmax(-1)
                            for shift in [(0, 0), (2, 0), (-2, 0), (0, 1), (0, -1)]
                        ]
                    )
                    .mean(0)
                    .cpu()
                    .numpy()
                )
                for j, prob in zip(ix, pred, strict=True):
                    result[keys[j]] = prob
        valid = [k for k in result if k in ledger]
        print(
            seed,
            fold,
            len(valid),
            sum(decode(result[k])[0] != ledger[k] for k in valid),
            flush=True,
        )
    np.savez(ROOT / f"volume-{seed}.npz", **result)


def decode(p):
    text = "".join("-" if d == 10 else str(d) for d in p.argmax(1)).lstrip("-")
    return (
        text + "00" if text.isdigit() and not text.startswith("0") else "",
        float(p.max(1).min()),
    )


if __name__ == "__main__":
    if not (ROOT / "volume-crops.npz").is_file():
        prepare()
    for seed in [133, 712]:
        train(seed)
