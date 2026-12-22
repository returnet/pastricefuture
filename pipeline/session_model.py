"""Read pairs of vertically printed numerals, including explicit blank upper halves."""

import json
import sqlite3
from pathlib import Path

import cv2 as cv
import numpy as np
import torch
from torch import nn

from pipeline.bridge_scan import P


def data(name):
    return json.loads((P / (name + ".json")).read_text())


def labels():
    with sqlite3.connect("file:.cache/midu.sqlite?mode=ro", uri=True) as db:
        issues = dict(db.execute("select id,pub from article"))
    base = json.loads(Path("records/first.json").read_bytes())
    return {issues[q["id"]]: q["sections"][0] for q in base}


def tiles(r, name):
    return np.load(P / (("old-" if name == "previous" else "") + r["id"] + ".npy"))


def pairs(a):
    return np.stack([a[:54], a[58:]])


def samples():
    first = labels()
    old = {q["id"]: q for q in json.loads(Path("records/bulletins.json").read_bytes())}
    samples = []
    for name in ["aligned", "previous", "grids"]:
        for r in data(name):
            if int(r["pub"][-2:]) % 5 == 0:
                continue
            if name == "grids" and min(r["score"]) < 0.38:
                continue
            if name == "previous":
                if r["id"] not in old:
                    continue
                prices = old[r["id"]]["sections"]
            else:
                if r["pub"] not in first:
                    continue
                prices = [first[r["pub"]]]
            a = tiles(r, name)
            for tile, v in zip(a, prices):
                if v and 10000 <= v < 100000:
                    hi, lo = pairs(tile)
                    ds = list(map(int, str(v // 10)))
                    samples.extend([(hi, ds[:2]), (lo, ds[2:])])
            if name == "aligned" and r["pub"] >= "1928":
                for tile in a[1:4]:
                    hi, lo = pairs(tile)
                    if (hi[:47, 4:36] > 0.6).sum() < 27:
                        samples.append((hi, [10, 10]))
    return samples


def model():
    layers = []
    c = 1
    for f in (24, 48, 64):
        layers.extend(
            [
                nn.Conv2d(c, f, 3, padding=1),
                nn.BatchNorm2d(f),
                nn.ReLU(),
                nn.MaxPool2d(2),
            ]
        )
        c = f
    return nn.Sequential(
        *layers,
        nn.Flatten(),
        nn.Linear(64 * 5 * 4, 128),
        nn.ReLU(),
        nn.Dropout(0.2),
        nn.Linear(128, 22),
    )


def train(seed, example, device):
    torch.manual_seed(seed)
    np.random.seed(seed)
    x = torch.tensor(
        np.stack(
            [cv.resize(t, (32, 40), interpolation=cv.INTER_AREA) for t, l in example]
        )[:, None],
        device=device,
    )
    y = torch.tensor([l for t, l in example], device=device)
    net = model().to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=0.002)
    short = seed in (173, 278)
    for epoch in range(31 if short else 76):
        if epoch == (23 if short else 52):
            opt.param_groups[0]["lr"] = 0.0004
        for ix in torch.randperm(len(x), device=device).split(256):
            a = x[ix]
            theta = torch.eye(2, 3, device=device)[None].repeat(len(a), 1, 1)
            scale = torch.tensor(
                [[0.09, 0.04, 0.16], [0.025, 0.11, 0.12]], device=device
            )
            theta += (torch.rand(theta.shape, device=device) * 2 - 1) * scale
            aug = nn.functional.grid_sample(
                a,
                nn.functional.affine_grid(theta, a.shape, align_corners=False),
                align_corners=False,
                padding_mode="border",
            )
            pred = net(aug + torch.randn_like(a) * 0.05)
            loss = nn.functional.cross_entropy(pred.view(-1, 11), y[ix].flatten())
            opt.zero_grad()
            loss.backward()
            opt.step()
        if epoch % 10 == 0:
            print(seed, epoch, float(loss.detach().cpu()), flush=True)
    torch.save(net.cpu().state_dict(), P / f"pairs-{seed}.pt")


@torch.no_grad()
def predict(seeds, device):
    models = []
    for seed in seeds:
        net = model()
        net.load_state_dict(
            torch.load(P / f"pairs-{seed}.pt", weights_only=True, map_location="cpu")
        )
        models.append(net.to(device).eval())
    for name in ["aligned", "previous", "grids"]:
        rows = [r for r in data(name) if name != "grids" or min(r["score"]) > 0]
        result = {}
        for off in range(0, len(rows), 50):
            rs = rows[off : off + 50]
            batch = np.stack(
                [
                    cv.resize(v, (32, 40), interpolation=cv.INTER_AREA)
                    for r in rs
                    for t in tiles(r, name)
                    for v in pairs(t)
                ]
            )
            x = torch.tensor(batch[:, None], device=device)
            probs = (
                torch.stack(
                    [net(x).reshape(len(rs), 10, 4, 11).softmax(-1) for net in models]
                )
                .cpu()
                .numpy()
            )
            for r, arr in zip(rs, probs.transpose(1, 0, 2, 3, 4)):
                result[r["id"]] = arr
        np.savez(P / (name + "-all.npz"), **result)
        print(name, len(rows), flush=True)


@torch.no_grad()
def baseline(device):
    from pipeline.decimal_digits import crops, load

    for name in ["grids", "previous", "aligned"]:
        models = [
            load(seed).to(device)
            for seed in ((96, 97) if name == "aligned" else (27, 81))
        ]
        rows = [r for r in data(name) if name != "grids" or min(r["score"]) > 0]
        result = {}
        for off in range(0, len(rows), 25):
            rs = rows[off : off + 25]
            ts = np.vstack([tiles(r, name) for r in rs])
            crop = np.concatenate([crops(t, 0, y) for t in ts for y in (-3, 0, 3)])
            x = torch.tensor(crop[:, None], device=device)
            probs = (
                torch.stack(
                    [
                        net(x).reshape(len(rs), 10, 3, 4, 11).softmax(-1).mean(2)
                        for net in models
                    ]
                )
                .cpu()
                .numpy()
            )
            for r, arr in zip(rs, probs.transpose(1, 0, 2, 3, 4)):
                result[r["id"]] = arr
        np.savez(P / (name + "-v1.npz"), **result)
        print(name, len(rows), flush=True)


if __name__ == "__main__":
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    seeds = [173, 278, 412, 573]
    example = samples()
    print(len(example), flush=True)
    for seed in seeds:
        if not (P / f"pairs-{seed}.pt").exists():
            train(seed, example, device)
    predict(seeds, device)
    baseline(device)
