"""Issue-held-out reading of decimal quotations, including cells blank in the ledger.

Run after pipeline.revisit. The local image cache is read only. No accepted
ledger, integrated price or price from the other newspaper is changed here.
"""

import argparse
import json
from datetime import date
from pathlib import Path

import cv2 as cv
import numpy as np
import torch
from torch import nn

from pipeline.catalog import read_release
from pipeline.glyphs import normalize

ROOT = Path(".cache/accuracy")
CACHE = Path(".cache/retry")


def partial(key, bank):
    """Locate short rows of Keijo prices by fitting the printed decimal points."""
    r = json.loads((Path(".cache/keijo") / (key + ".json")).read_bytes())
    img = cv.imread(".cache/bridge/wide/" + key + ".png", 0)
    x = min(565, r["rect"][0] + r["cx"])
    y = r["cy"]
    h = r["match"][-1]
    day = date.fromisoformat(r["pub"]).toordinal()
    near = sorted(bank, key=lambda b: abs(b[0] - day))[:25]
    pitch = np.median([item[1] for item in near])
    r["rect"][0] += r["cx"] - x
    r["cx"] = x
    points = []
    for threshold in (10, 20, 30):
        patch = img[y - 35 : y + 36, : x + 20]
        ink = cv.adaptiveThreshold(
            cv.GaussianBlur(patch, (3, 3), 0.55),
            255,
            cv.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv.THRESH_BINARY_INV,
            21,
            threshold,
        )
        _, _, stats, centers = cv.connectedComponentsWithStats(ink)
        for (_, v, w, b, n), (cx, cy) in zip(stats[1:], centers[1:]):
            if 14 <= n <= 245 and 4 <= w <= 19 and 5 <= b <= 21 and 13 <= cy <= 57:
                points.append((cx, cy + y - 35))
    out = np.zeros((1, 10, 112, 40), np.float32)
    r["marks"] = [False] * 10
    r["pitch"] = float(pitch)
    if not points:
        return r, out
    points = np.asarray(points)
    offsets = points - [x, y]
    j = np.arange(10)

    # Restrict a fit to the vicinity of the labelled first column, never
    # slide by a whole pitch to make the OCR agree with a known price.
    def fit(pred):
        residual = np.linalg.norm(pred[:, None, :] - offsets[None, :, :], axis=2)
        idx = residual.argmin(1)
        return offsets[idx], residual.min(1)

    pred = np.stack([-pitch * j, np.zeros(10)], 1)
    for tol in (14, 10, 8):
        loc, err = fit(pred)
        ok = (err < tol) & (x + pred[:, 0] >= pitch * 0.42)
        if not ok[0] or sum(ok) < 2:
            break
        slope, base = np.polyfit(j[ok], loc[ok], 1)
        if abs(slope[0] + pitch) > 4 or abs(slope[1]) > 3 or abs(base[0]) > 13:
            break
        pred = base + slope * j[:, None]
    loc, err = fit(pred)
    ok = (err < 8) & (x + pred[:, 0] >= pitch * 0.47)
    if not ok[0] or sum(ok) < 2:
        return r, out
    coords = (pred + loc) / 2 + [x, y]
    if abs(pred[0, 0]) > 6:
        coords[:, 0] -= pred[0, 0]
    r["marks"] = ok.tolist()
    r["centers"] = coords.round(2).tolist()
    for i, (u, v) in enumerate(coords):
        if not ok[i] or v + 3 * h >= len(img):
            continue
        tile = cv.getRectSubPix(
            img, (round(pitch * 0.97), round(h * 6.16)), (float(u), float(v))
        )
        out[0, i] = cv.resize(normalize(tile), (40, 112), interpolation=cv.INTER_AREA)
    return r, out


def prepare():
    ROOT.mkdir(exist_ok=True, parents=True)
    version, data = read_release(Path("public/data"))
    tasks = json.loads((CACHE / "tasks.json").read_bytes())
    bank = [
        (date.fromisoformat(r["pub"]).toordinal(), r["pitch"])
        for group, r in tasks.values()
        if group == "aligned"
    ]
    index = []
    total = len(data["first"]) * 10 + sum(
        30 for q in data["quotes"] if q.get("sessions")
    )
    tiles = np.lib.format.open_memmap(
        ROOT / "cells.npy", "w+", np.uint8, (total, 112, 40)
    )
    extra = {}
    for q in data["first"] + data["quotes"]:
        key = q["id"]
        is_k = q.get("basis") == "first"
        if not is_k and not q.get("sessions"):
            continue
        if key in tasks:
            group, r = tasks[key]
            a = np.load(CACHE / (key + ".npy"))
        elif is_k:
            group = "partial"
            r, a = partial(key, bank)
            extra[key] = r
        else:
            group = "unlocated"
            r = {"pub": q["date"], "hash": q["hash"]}
            a = np.zeros((3, 10, 112, 40), np.float32)
        assert r["hash"] == q["hash"]
        values = q.get("sessions") or [
            q["sections"] + [None] * (10 - len(q["sections"]))
        ]
        for k, (row, vv) in enumerate(zip(a, values, strict=True)):
            for j, (cell, v) in enumerate(zip(row, vv, strict=True)):
                loc = bool(cell.any())
                if is_k:
                    loc = loc and r["marks"][j]
                tiles[len(index)] = np.round(cell * 255).astype(np.uint8)
                index.append(
                    [
                        key,
                        r["pub"],
                        2 if is_k else k,
                        j + 1,
                        group,
                        v // 10 if v else None,
                        j + 1 in q.get("abbreviated", []),
                        loc,
                    ]
                )
    assert len(index) == total
    (ROOT / "index.json").write_text(json.dumps({"version": version, "rows": index}))
    (ROOT / "partial.json").write_text(json.dumps(extra))
    print(
        version,
        total,
        "located",
        sum(x[-1] for x in index),
        "partial",
        sum(x[-1] for x in index if x[4] == "partial"),
        flush=True,
    )


def cnn():
    layers = []
    c = 1
    for f in (20, 32, 48):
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
        nn.Linear(48 * 5 * 4, 128),
        nn.ReLU(),
        nn.Dropout(0.15),
        nn.Linear(128, 22),
    )


def train(seed):
    cv.setNumThreads(1)
    torch.manual_seed(seed)
    meta = json.loads((ROOT / "index.json").read_bytes())
    rows = meta["rows"]
    tiles = np.load(ROOT / "cells.npy", mmap_mode="r")
    pieces = np.stack(
        [
            cv.resize(p, (32, 40), interpolation=cv.INTER_AREA)
            for t in tiles
            for p in (t[:54], t[58:])
        ]
    )
    # Dot leaders are narrow. Require that the whole cell contains no long
    # horizontal strokes before using it as a negative training example.
    dot = np.zeros(len(tiles), bool)
    for start in range(0, len(tiles), 500):
        z = tiles[start : start + 500, :, 5:35]
        ink = cv.morphologyEx(
            z.reshape(-1, 30), cv.MORPH_OPEN, np.ones((1, 11), np.uint8)
        )
        dot[start : start + len(z)] = (ink.reshape(len(z), -1) > 145).sum(1) < 5
    labels = []
    folds = []
    for i, (_, pub, k, j, group, v, abbr, ok) in enumerate(rows):
        folds.extend([date.fromisoformat(pub).toordinal() % 3] * 2)
        if ok and v:
            digits = list(map(int, str(v)))
            labels.extend([[10, 10] if abbr else digits[:2], digits[2:]])
        elif ok and dot[i] and group in ("grids", "previous") and k != 2:
            labels.extend([[10, 10], [10, 10]])
        else:
            labels.extend([[-1, -1], [-1, -1]])
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    folds = np.array(folds)
    labeled = np.array(labels)[:, 0] >= 0
    x = torch.as_tensor(pieces[:, None], device=dev).float() / 255
    y = torch.tensor(labels, device=dev)
    scores = np.zeros((len(labels), 2, 11), np.float32)
    print(dev, len(labels), labeled.sum(), dot.sum(), flush=True)
    for fold in range(3):
        net = cnn().to(dev)
        opt = torch.optim.AdamW(net.parameters(), lr=0.003)
        idx = torch.tensor(np.where((folds != fold) & labeled)[0], device=dev)
        for epoch in range(12):
            if epoch == 9:
                opt.param_groups[0]["lr"] = 0.00055
            for ix in idx[torch.randperm(len(idx), device=dev)].split(512):
                a = x[ix]
                a = a.roll(
                    (int(torch.randint(-3, 4, ())), int(torch.randint(-2, 3, ()))),
                    (2, 3),
                )
                loss = nn.functional.cross_entropy(
                    net(a).reshape(-1, 11), y[ix].flatten()
                )
                opt.zero_grad()
                loss.backward()
                opt.step()
            if epoch % 4 == 3:
                print(seed, fold, epoch, loss.item(), flush=True)
        net.eval()
        with torch.no_grad():
            for batch in np.array_split(np.where(folds == fold)[0], 80):
                a = x[torch.tensor(batch, device=dev)]
                scores[batch] = (
                    torch.stack(
                        [
                            net(a.roll(shift, (2, 3))).reshape(-1, 2, 11).softmax(-1)
                            for shift in [(0, 0), (0, 2), (0, -2), (-2, 0), (2, 0)]
                        ]
                    )
                    .mean(0)
                    .cpu()
                    .numpy()
                )
        torch.save(net.cpu().state_dict(), ROOT / f"net-{seed}-{fold}.pt")
        good = labeled & (folds == fold)
        print(
            "agreement",
            np.mean((scores[good].argmax(-1) == np.array(labels)[good]).all(1)),
            flush=True,
        )
    np.save(ROOT / f"pred-{seed}.npy", scores.reshape(-1, 4, 11))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--train", type=int)
    args = parser.parse_args()
    if args.prepare:
        prepare()
    if args.train:
        train(args.train)
