"""A separate character pair reader, tuned to faint impressions and displaced text."""

import json
from datetime import date

import cv2 as cv
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from pipeline.section_scan import ROOT


def images():
    tiles = np.load(ROOT / "cells.npy")
    for name in ["continuation", "bands"]:
        with np.load(ROOT / (name + ".npz")) as z:
            ix = z["ix"]
            use = ~tiles[ix].any(axis=(1, 2))
            tiles[ix[use]] = z["tiles"][use]
    return tiles


def net():
    layers = []
    c = 1
    for f in (24, 48, 64):
        layers.extend(
            [
                nn.Conv2d(c, f, 3, padding=1, bias=False),
                nn.BatchNorm2d(f),
                nn.SiLU(),
                nn.MaxPool2d(2),
            ]
        )
        c = f
    return nn.Sequential(
        *layers,
        nn.Flatten(),
        nn.Linear(4 * 6 * 64, 128),
        nn.SiLU(),
        nn.Dropout(0.15),
        nn.Linear(128, 22),
    )


def process(a):
    out = np.empty((len(a), 2, 48, 32), np.uint8)
    for i, img in enumerate(a):
        for h in [0, 1]:
            half = img[4:55] if h == 0 else img[57:108]
            # independently center halves and suppress noise between strokes.
            p = np.maximum(half.astype(np.float32) - 114, 0)
            p[:, :4] = 0
            p[:, 36:] = 0
            p[p.sum(1) > 2700] = 0
            x, y = 19.5, 25
            if p.sum() > 1800:
                x += np.clip(np.average(np.arange(40), weights=p.sum(0)) - 19.5, -4, 4)
                y += np.clip(np.average(np.arange(51), weights=p.sum(1)) - 25, -5, 5)
            region = cv.getRectSubPix(half, (35, 49), (float(x), float(y)))
            out[i, h] = cv.resize(region, (32, 48))
    return out


def train():
    torch.manual_seed(913)
    cv.setNumThreads(1)
    rows = json.loads((ROOT / "index.json").read_bytes())["rows"]
    a = images()
    tile = process(a)
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    x = torch.as_tensor(tile.reshape(-1, 1, 48, 32), device=dev).float() / 255
    labels = np.full((len(rows), 4), -1)
    folds = []
    for i, (_, pub, k, j, g, v, abbr, ok) in enumerate(rows):
        folds.append(date.fromisoformat(pub).toordinal() % 3)
        if ok and v:
            labels[i] = list(map(int, str(v)))
            if abbr:
                labels[i, :2] = 10
    folds = np.repeat(folds, 2)
    labels = labels.reshape(-1, 2)
    y = torch.tensor(labels, device=dev)
    scores = np.zeros((len(labels), 2, 11), np.float32)
    print("start", len(rows), flush=True)
    for fold in range(3):
        m = net().to(dev)
        opt = torch.optim.AdamW(m.parameters(), lr=0.002)
        idx = torch.tensor(
            np.where((folds != fold) & (labels[:, 0] >= 0))[0], device=dev
        )
        for epoch in range(14):
            if epoch == 10:
                opt.param_groups[0]["lr"] = 0.0004
            for ix in idx[torch.randperm(len(idx), device=dev)].split(512):
                xx = x[ix]
                theta = torch.eye(2, 3, device=dev)[None] + torch.randn(
                    (len(ix), 2, 3), device=dev
                ) * torch.tensor([[0.05, 0.052, 0.12], [0.04, 0.065, 0.09]], device=dev)
                xx = F.grid_sample(
                    xx,
                    F.affine_grid(theta, xx.shape, align_corners=False),
                    align_corners=False,
                )
                loss = F.cross_entropy(m(xx).reshape(-1, 11), y[ix].flatten())
                opt.zero_grad()
                loss.backward()
                opt.step()
            if epoch in (6, 13):
                print(fold, epoch, loss.item(), flush=True)
        m.eval()
        with torch.no_grad():
            for batch in np.array_split(np.where(folds == fold)[0], 120):
                z = x[torch.tensor(batch, device=dev)]
                scores[batch] = (
                    torch.stack(
                        [
                            m(z.roll(shift, (2, 3))).reshape(-1, 2, 11).softmax(-1)
                            for shift in [(0, 0), (-2, 0), (2, 0), (0, -2), (0, 2)]
                        ]
                    )
                    .mean(0)
                    .cpu()
                    .numpy()
                )
        good = (labels[:, 0] >= 0) & (folds == fold)
        print(
            "focus agreement",
            np.mean((scores[good].argmax(-1) == labels[good]).all(1)),
            flush=True,
        )
    np.save(ROOT / "focus.npy", scores.reshape(-1, 4, 11))


if __name__ == "__main__":
    train()
