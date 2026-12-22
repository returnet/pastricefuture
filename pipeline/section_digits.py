"""Independent single-glyph reader for numbered sessions; hold out issue dates."""

import json
from datetime import date

import numpy as np
import torch
from torch import nn

from pipeline.section_scan import ROOT


def network():
    return nn.Sequential(
        nn.Conv2d(1, 24, 3, padding=1, bias=False),
        nn.BatchNorm2d(24),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Conv2d(24, 40, 3, padding=1, bias=False),
        nn.BatchNorm2d(40),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Conv2d(40, 48, 3, padding=1, bias=False),
        nn.BatchNorm2d(48),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Flatten(),
        nn.Linear(48 * 3 * 4, 64),
        nn.ReLU(),
        nn.Dropout(0.12),
        nn.Linear(64, 11),
    )


def make_glyphs(tiles):
    return np.stack(
        [tiles[:, y - 12 : y + 12, 4:36] for y in [21, 39, 73, 91]], 1
    ).reshape(-1, 24, 32)


def train():
    torch.manual_seed(3811)
    rows = json.loads((ROOT / "index.json").read_bytes())["rows"]
    a = np.load(ROOT / "cells.npy", mmap_mode="r")
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    x = torch.tensor(make_glyphs(a)[:, None], device=dev).float() / 255
    labels = np.full((len(rows), 4), -1)
    folds = []
    for i, (_, pub, k, j, g, v, abbr, ok) in enumerate(rows):
        folds.append(date.fromisoformat(pub).toordinal() % 3)
        if ok and v:
            labels[i] = list(map(int, str(v)))
            if abbr:
                labels[i, :2] = 10
    folds = np.repeat(folds, 4)
    labels = labels.flatten()
    y = torch.tensor(labels, device=dev)
    scores = np.zeros((len(labels), 11), np.float32)
    for fold in range(3):
        net = network().to(dev)
        opt = torch.optim.AdamW(net.parameters(), lr=0.003)
        idx = torch.tensor(np.where((folds != fold) & (labels >= 0))[0], device=dev)
        for epoch in range(10):
            if epoch == 7:
                opt.param_groups[0]["lr"] = 0.00045
            for ix in idx[torch.randperm(len(idx), device=dev)].split(768):
                xx = x[ix].roll(
                    (int(torch.randint(-2, 3, ())), int(torch.randint(-2, 3, ()))),
                    (2, 3),
                )
                loss = nn.functional.cross_entropy(net(xx), y[ix])
                opt.zero_grad()
                loss.backward()
                opt.step()
            if epoch in (3, 9):
                print(fold, epoch, loss.item(), flush=True)
        net.eval()
        with torch.no_grad():
            for batch in np.array_split(np.where(folds == fold)[0], 100):
                z = x[torch.tensor(batch, device=dev)]
                scores[batch] = (
                    torch.stack(
                        [
                            net(z.roll(shift, (2, 3))).softmax(-1)
                            for shift in [(0, 0), (-2, 0), (2, 0), (0, -2), (0, 2)]
                        ]
                    )
                    .mean(0)
                    .cpu()
                    .numpy()
                )
        torch.save(net.cpu().state_dict(), ROOT / f"digits-{fold}.pt")
        good = (labels >= 0) & (folds == fold)
        print(
            "glyph agreement",
            np.mean(scores[good].argmax(-1) == labels[good]),
            flush=True,
        )
    np.save(ROOT / "digits.npy", scores.reshape(-1, 4, 11))


if __name__ == "__main__":
    train()
