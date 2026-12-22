"""Read digit pairs after local contrast adjustment. Produce candidates only."""

import json

import cv2 as cv
import numpy as np
import torch
from torch import nn

from pipeline.catalog import read_release
from pipeline.revisit import OUT
from pipeline.revisit_model import fields

ROOT = OUT.parent / "rescue"


def baseline_records():
    release, tables = read_release(ROOT / "baseline")
    if release != "3137ef35ebf72ec8":
        raise ValueError("Unexpected training snapshot")
    return {q["id"]: q for q in tables["quotes"] + tables["first"]}


def network():
    layers = []
    c = 1
    for f in (24, 40, 64):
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
        nn.Linear(64 * 5 * 4, 128),
        nn.SiLU(),
        nn.Dropout(0.18),
        nn.Linear(128, 22),
    )


def patches(ts):
    return np.stack(
        [
            cv.resize(t, (32, 40), interpolation=cv.INTER_AREA)
            for cell in ts.reshape(-1, 112, 40)
            for t in (cell[:55], cell[57:])
        ]
    )


def examples(tasks, records):
    x = []
    y = []
    for key, (_, r) in tasks.items():
        if int(r["pub"][-2:]) % 5 == 0 or r.get("split"):
            continue
        q = records[key]
        a = np.load(OUT / (key + ".npy"))
        for row, prices in zip(a, fields(q), strict=True):
            for j, (v, tile) in enumerate(zip(prices, row), 1):
                if not v:
                    continue
                code = list(map(int, str(v // 10)))
                if j in q.get("abbreviated", []):
                    code[:2] = [10, 10]
                y.extend([code[:2], code[2:]])
                x.append(tile)
    return patches(np.stack(x)), np.array(y)


def standard(x):
    # Suppress page texture while preserving fine horizontal strokes.
    return torch.clamp((x - 0.22) * 1.8, 0, 1)


def train(tasks, device, weights):
    torch.manual_seed(1350)
    samples, labels = examples(tasks, baseline_records())
    print("training pairs", len(labels), flush=True)
    x = standard(torch.from_numpy(samples[:, None]).to(device))
    y = torch.tensor(labels, device=device)
    net = network().to(device)
    epochs = 40
    opt = torch.optim.AdamW(net.parameters(), lr=0.002)
    scheduler = torch.optim.lr_scheduler.OneCycleLR(
        opt, 0.003, steps_per_epoch=(len(x) + 383) // 384, epochs=epochs, pct_start=0.12
    )
    scale = torch.tensor([[0.11, 0.05, 0.14], [0.025, 0.12, 0.16]], device=device)
    for epoch in range(epochs):
        for ix in torch.randperm(len(x), device=device).split(384):
            a = x[ix]
            theta = (
                torch.eye(2, 3, device=device)[None]
                + (torch.rand(len(a), 2, 3, device=device) * 2 - 1) * scale
            )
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
            scheduler.step()
        if epoch % 5 == 0:
            print(epoch, loss.item(), flush=True)
    torch.save(net.cpu().state_dict(), weights)


@torch.no_grad()
def predict(tasks, device, weights):
    net = network()
    net.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
    net.to(device).eval()
    scores = {}
    for step in range(0, len(tasks), 32):
        keys = list(tasks)[step : step + 32]
        stack = [np.load(OUT / (k + ".npy")) for k in keys]
        counts = [len(s) for s in stack]
        x = standard(
            torch.tensor(patches(np.concatenate(stack))[:, None], device=device)
        )
        shifts = [(0, 0), (0, 2), (0, -2), (2, 0), (-2, 0)]
        outputs = torch.stack(
            [
                net(x.roll(shift, (-2, -1))).reshape(-1, 10, 4, 11).softmax(-1)
                for shift in shifts
            ]
        )
        avg = outputs.mean(0).cpu().numpy()
        scores.update(zip(keys, np.split(avg, np.cumsum(counts)[:-1]), strict=True))
    np.savez(ROOT / "scores.npz", **scores)
    print(len(scores), "tables", flush=True)


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True)
    jobs = json.loads((OUT / "tasks.json").read_text())
    path = ROOT / "reader.pt"
    backend = "mps" if torch.backends.mps.is_available() else "cpu"
    if not path.exists():
        train(jobs, backend, path)
    predict(jobs, backend, path)
