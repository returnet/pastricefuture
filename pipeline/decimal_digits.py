"""Read fixed-point fields in the numbered 仁川期米 columns; never infer a missing digit."""

import json
import random
from pathlib import Path

import cv2 as cv
import numpy as np
import torch
from torch import nn

from pipeline.articles import CLIPS
from pipeline.decimal_grid import GRID
from pipeline.export import rows
from pipeline.glyphs import normalize

OUT = Path(".cache/refined")


def imread(p):
    return normalize(cv.imread(str(CLIPS / (p.stem + ".png")), 0))


def cell(a, r, index, k, dx=0, dy=0):
    # Normalize the four compressed vertical digits to a common baseline.
    cx = r["x"] - r["pitch"] * index
    cy = r["y"] + r["slope"] * index + (0.94 + k) * r["step"]
    cx += dx
    cy += dy
    h, w = r["step"] * 0.5, r["pitch"] * 0.5
    if cx - w < 0 or cx + w >= a.shape[1] or cy - h < 0 or cy + h >= a.shape[0]:
        return None
    return cv.resize(
        a[round(cy - h) : round(cy + h), round(cx - w) : round(cx + w)],
        (40, 112),
        interpolation=cv.INTER_AREA,
    )


def crops(tile, dx=0, dy=0):
    return np.array(
        [tile[y + dy - 10 : y + dy + 10, 3 + dx : 37 + dx] for y in [22, 39, 73, 90]]
    )


def samples():
    example = []
    for row in rows("records/digit-samples.csv"):
        p = next(GRID.glob("*" + row["suffix"] + ".json"))
        r = json.loads(p.read_text())
        a = imread(p)
        for j, txt in enumerate(row["prices"].split()):
            item = cell(a, r, j, int(row["contract"]))
            if item is None:
                raise ValueError(p)
            example.append((item, [int(g) for g in txt] if txt != "-" else [10] * 4))
    return example


def net():
    return nn.Sequential(
        nn.Conv2d(1, 24, 3, padding=1),
        nn.BatchNorm2d(24),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Conv2d(24, 48, 3, padding=1),
        nn.BatchNorm2d(48),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Conv2d(48, 64, 3, padding=1),
        nn.BatchNorm2d(64),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Flatten(),
        nn.Linear(512, 64),
        nn.ReLU(),
        nn.Dropout(0.18),
        nn.Linear(64, 11),
    )


def train(seed):
    torch.manual_seed(seed)
    random.seed(seed)
    np.random.seed(seed)
    xy = []
    for tile, labels in samples():
        for _ in range(24):
            arr = crops(tile, random.randint(-3, 3), random.randint(-2, 2))
            for j, g in enumerate(arr):
                transform = cv.getRotationMatrix2D(
                    (17, 10), random.uniform(-2, 2), random.uniform(0.90, 1.06)
                )
                v = cv.warpAffine(g, transform, (34, 20))
                xy.append((v, labels[j]))
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    xs = torch.tensor(np.stack([v for v, k in xy])[:, None]).to(device)
    ys = torch.tensor([k for v, k in xy], dtype=torch.long).to(device)
    model = net().to(device)
    optim = torch.optim.AdamW(model.parameters(), lr=0.002)
    for e in range(17):
        if e == 11:
            optim.param_groups[0]["lr"] = 0.0004
        for ix in torch.randperm(len(xs), device=device).split(256):
            x = xs[ix]
            y = ys[ix]
            logits = model(x + torch.randn_like(x) * 0.068)
            loss = nn.functional.cross_entropy(logits, y)
            optim.zero_grad()
            loss.backward()
            optim.step()
        if e % 4 == 0:
            print(seed, e, loss.item(), flush=True)
    torch.save(model.cpu().state_dict(), f".cache/digits{seed}.pt")


def load(seed):
    m = net()
    m.load_state_dict(
        torch.load(f".cache/digits{seed}.pt", weights_only=True, map_location="cpu")
    )
    return m.eval()


@torch.no_grad()
def decode(m, patches):
    offsets = [(0, 0), (-2, 0), (2, 0), (0, 2), (0, -2)]
    a = torch.tensor(
        np.concatenate([crops(t, x, y) for t in patches for x, y in offsets])[:, None]
    )
    scores = np.stack(
        [torch.cat([m1(x).softmax(dim=1) for x in a.split(512)]).numpy() for m1 in m]
    )
    return scores.reshape(len(m), len(patches), len(offsets), 4, 11).mean(2)


def alignment(a, r):
    # Estimate print displacement by matching the comma between the integer and decimal digits.
    # Blank columns have dot leaders at equal spacing and are discarded in the vote.
    reference = []
    t = r["step"] / 113
    for j in range(r["n"]):
        tile = cell(a, r, j, 2)
        if tile is None:
            continue
        if tile[6:38, 6:32].mean() < 0.20:
            continue
        marker = np.array(
            [
                [0, 0, 0, 0, 0, 0],
                [0, 1, 1, 1, 0, 0],
                [0, 1, 1, 1, 1, 0],
                [0, 0, 1, 1, 1, 0],
                [0, 0, 0, 1, 1, 0],
                [0, 0, 0, 1, 1, 0],
                [0, 0, 0, 0, 1, 0],
                [0, 0, 0, 0, 0, 0],
            ],
            np.float32,
        )
        template = cv.resize(marker, (11, 16))
        area = tile[39:73, 12:40]
        _, score, _, (x, y) = cv.minMaxLoc(
            cv.matchTemplate(area, template, cv.TM_CCOEFF_NORMED)
        )
        if score > 0.42:
            reference.append([(x + 17 - 27) * t, (y + 47 - 56) * t])
    if len(reference) < 3:
        return 0, 0
    x, y = np.median(reference, axis=0)
    return round(x), round(y)


def predict(m, p, r):
    a = imread(p)
    dx, dy = alignment(a, r)
    indices = []
    tiles = []
    for k in range(3):
        for j in range(r["n"]):
            t = cell(a, r, j, k, dx, dy)
            if t is not None:
                indices.append((k, j))
                tiles.append(t)
    if not indices:
        return
    res = decode(m, tiles)
    values = [[None] * r["n"] for _ in range(3)]
    for i, (k, j) in enumerate(indices):
        combined = res[:, i].mean(0)
        ds = combined.argmax(1)
        conf = combined.max(1).min()
        if 10 in ds or ds[0] == 0:
            continue
        code = "".join(map(str, ds))
        agreed = bool((res[:, i].argmax(2) == ds).all())
        values[k][j] = [int(code) * 10, round(float(conf), 3), agreed]
    (OUT / p.name).write_text(
        json.dumps(dict(r, values=values, offset=[dx, dy]), ensure_ascii=False)
    )


def run():
    OUT.mkdir(exist_ok=True)
    ms = [load(i) for i in (13, 49)]
    later = [load(i) for i in (27, 81)]
    for p in sorted(GRID.glob("*.json")):
        r = json.loads(p.read_text())
        if r["score"] < 0.37 or r["n"] == 0 or (OUT / p.name).exists():
            continue
        predict(later if r["pub"] >= "1932" else ms, p, r)


if __name__ == "__main__":
    for seed in [13, 49, 27, 81]:
        if not Path(f".cache/digits{seed}.pt").exists():
            train(seed)
    run()
