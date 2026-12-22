"""Flag numeral disagreements by issue-held-out recognition. Never patch records."""

import csv
import json
from datetime import date
from pathlib import Path

import cv2 as cv
import numpy as np
import torch
from torch import nn

from pipeline.catalog import read_release
from pipeline.glyphs import normalize

ROOT = Path(".cache/retry")
OUT = Path(".cache/stroke-review")


def samples(data):
    tasks = json.loads((ROOT / "tasks.json").read_bytes())
    for q in data["first"] + data["quotes"]:
        key = q["id"]
        if not q.get("sessions") and q.get("basis") != "first":
            continue
        if key in tasks:
            _, meta = tasks[key]
            tiles = np.load(ROOT / (key + ".npy"))
        elif q["basis"] == "first":
            meta = json.loads(Path(".cache/keijo", key + ".json").read_bytes())
            x, y, h = meta["cx"], meta["cy"], meta["match"][-1]
            image = cv.imread(".cache/keijo/" + key + ".png", 0)
            area = cv.getRectSubPix(image, (round(h * 1.84), round(h * 6.16)), (x, y))
            tiles = cv.resize(normalize(area), (40, 112))[None, None]
        else:
            continue
        assert q["hash"] == meta["hash"]
        for k, (col, values) in enumerate(
            zip(tiles, q.get("sessions") or [q["sections"]], strict=True)
        ):
            for j, v in enumerate(values):
                if v is None:
                    continue
                cell = col[j]
                if not cell.any():
                    continue
                code = list(map(int, str(v // 10)))
                assert len(code) == 4
                if j + 1 in q.get("abbreviated", []):
                    code[:2] = [10, 10]
                yield (
                    (key, meta["pub"], k if q.get("sessions") else 2, j + 1, v // 10),
                    cell,
                    code,
                )


def model():
    layers = []
    c = 1
    for f in [16, 32, 48]:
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
        nn.Linear(48 * 4 * 3, 96),
        nn.ReLU(),
        nn.Dropout(0.1),
        nn.Linear(96, 22),
    )


def heldout(a, labels, folds, dev):
    torch.manual_seed(2719)
    x = torch.as_tensor(a[:, None], device=dev)
    y = torch.tensor(labels, device=dev)
    output = np.empty((len(y), 2, 11), np.float32)
    for fold in range(3):
        net = model().to(dev)
        opt = torch.optim.AdamW(net.parameters(), lr=0.003)
        idx = torch.tensor(np.where(folds != fold)[0], device=dev)
        test = np.where(folds == fold)[0]
        for epoch in range(10):
            if epoch == 7:
                opt.param_groups[0]["lr"] = 0.0006
            for ix in idx[torch.randperm(len(idx), device=dev)].split(512):
                xx = x[ix]
                xx = torch.roll(
                    xx,
                    (int(torch.randint(-2, 3, ())), int(torch.randint(-1, 2, ()))),
                    (2, 3),
                )
                loss = nn.functional.cross_entropy(
                    net(xx).view(-1, 11), y[ix].flatten()
                )
                opt.zero_grad()
                loss.backward()
                opt.step()
        net.eval()
        with torch.no_grad():
            for batch in np.array_split(test, max(1, len(test) // 512)):
                output[batch] = (
                    net(x[torch.as_tensor(batch, device=dev)])
                    .reshape(-1, 2, 11)
                    .softmax(-1)
                    .cpu()
                    .numpy()
                )
        print("held out", fold, len(test), flush=True)
    return output


def stroke_rows(tile, half):
    """Return row positions of long strokes as a visual aid, not a transcription."""
    region = tile[58:108] if half else tile[4:54]
    line = cv.morphologyEx(region[:, 6:34], cv.MORPH_OPEN, np.ones((1, 9), np.uint8))
    profile = line.mean(axis=1)
    peaks = (
        (profile > 0.19)
        & (profile >= np.roll(profile, 1))
        & (profile > np.roll(profile, -1))
    )
    peaks[[0, -1]] = False
    return " ".join(map(str, np.flatnonzero(peaks)))


def review_queue(version, meta, tiles, score, labels):
    """One row per price, including agreements that may share a reading error."""
    guesses = score.argmax(axis=-1)
    pairs = {}
    for i, (_, pub, k, step, _) in enumerate(meta):
        if k == 2:
            pairs.setdefault((pub, step), []).append(i)

    def price(i):
        before = str(meta[i][-1])
        return "".join(
            str(v) if v < 10 else before[j] for j, v in enumerate(guesses[i])
        )

    with (OUT / "queue.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "release",
                "id",
                "pub",
                "contract",
                "step",
                "before",
                "candidate",
                "paired_change",
                "won_rows",
                "jeon_rows",
                "url",
            ]
        )
        for i, (key, pub, k, step, v) in enumerate(meta):
            if np.array_equal(labels[i], guesses[i]):
                continue
            paired = (
                k == 2
                and price(i) != str(v)
                and any(
                    j != i and meta[j][-1] == v and price(j) == price(i)
                    for j in pairs[pub, step]
                )
            )
            w.writerow(
                [
                    version,
                    key,
                    pub,
                    k,
                    step,
                    v,
                    price(i),
                    int(paired),
                    stroke_rows(tiles[i], 0),
                    stroke_rows(tiles[i], 1),
                    "https://www.nl.go.kr/newspaper/detail.do?content_id=" + key,
                ]
            )


def main():
    version, data = read_release(Path("public/data"))
    OUT.mkdir(exist_ok=True)
    meta, tiles, code = zip(*samples(data))
    tiles = np.stack(tiles)
    labels = np.array(code)
    print(version, len(meta), flush=True)
    np.save(OUT / "tiles.npy", tiles)
    (OUT / "meta.json").write_text(json.dumps(meta))
    a = np.stack(
        [
            cv.resize(part, (24, 32), interpolation=cv.INTER_AREA)
            for tile in tiles
            for part in [tile[:55], tile[57:]]
        ]
    )
    fold = np.repeat([date.fromisoformat(r[1]).toordinal() % 3 for r in meta], 2)
    score = heldout(
        a,
        labels.reshape(-1, 2),
        fold,
        "mps" if torch.backends.mps.is_available() else "cpu",
    ).reshape(-1, 4, 11)
    np.save(OUT / "scores.npy", score)
    review_queue(version, meta, tiles, score, labels)
    with (OUT / "flags.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "index",
                "id",
                "pub",
                "contract",
                "step",
                "jeon",
                "position",
                "original",
                "alternate",
                "score",
            ]
        )
        for i, (p, ds) in enumerate(zip(score, labels)):
            for j, v in enumerate(ds):
                z = int(p[j].argmax())
                if z != v:
                    w.writerow([i, *meta[i], j, v, z, round(float(p[j, z]), 5)])


if __name__ == "__main__":
    main()
