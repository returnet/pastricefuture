"""Evaluate the first complete distant-delivery quote on dated Keijo page images."""

import json
import random
import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path

import cv2 as cv
import numpy as np
import torch

from pipeline.catalog import dump
from pipeline.decimal_digits import crops, net
from pipeline.export import number, rows
from pipeline.glyphs import normalize
from pipeline.keijo import OUT


def as_day(pub, title):
    m = re.fullmatch(
        r"期米\(([一二三四五六七八九十廿卅]+)日\)",
        unicodedata.normalize("NFKC", title).strip().replace("卄", "廿"),
    )
    if not m:
        return
    try:
        n = number(m[1].replace("卅", "三十"))
    except ValueError:
        return
    for offset in range(8):
        d = date.fromisoformat(pub) - timedelta(days=offset)
        if d.day == n:
            return str(d)


def patch(r):
    a = cv.imread(str(OUT / (r["id"] + ".png")), 0)
    x, y = r["cx"], r["cy"]
    unit = r["match"][-1]
    w = round(unit * 1.04)
    lo = y - 24
    left = x - w
    if lo < 1 or left < 1:
        return
    block = a[lo : y + 27, left : x + w]
    th = cv.adaptiveThreshold(
        cv.GaussianBlur(block, (3, 3), 0.6),
        255,
        cv.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv.THRESH_BINARY_INV,
        21,
        14,
    )
    _, _, stats, centers = cv.connectedComponentsWithStats(th)
    candidates = []
    for (u, v, b, h, count), (cx, cy) in zip(stats[1:], centers[1:]):
        if (
            not 24 <= count <= 260
            or not 5 <= b <= 20
            or not 5 <= h <= 20
            or abs(cx - w) > unit * 0.65
        ):
            continue
        if v <= 1 or v + h >= len(block) - 1:
            continue
        score = abs(cx - w) * 0.7 + abs(cy - 24) * 0.5 + abs(b - h) * 0.5 - 0.1 * count
        candidates.append((score, round(cy + lo)))
    if not candidates:
        return
    cy = min(candidates)[1]
    height = round(unit * 3.08)
    if cy - height < 0 or cy + height > len(a):
        return
    crop = normalize(a[cy - height : cy + height, x - w : x + w])
    return cv.resize(crop, (40, 112), interpolation=cv.INTER_AREA)


def train(seed):
    from pipeline.decimal_digits import samples

    np.random.seed(seed)
    random.seed(seed)
    torch.manual_seed(seed)
    labels = []
    for row in rows("records/keijo-seeds.csv"):
        tile = patch(json.loads((OUT / (row["id"] + ".json")).read_text()))
        if tile is not None:
            labels.append((tile, [int(x) for x in row["label"]]))
    print("usable seeds", len(labels), flush=True)
    for j, row in enumerate(rows("records/first-review.csv")):
        if j % 4 == 0:
            continue
        image = OUT / (row["id"] + ".json")
        if not image.exists():
            continue
        tile = patch(json.loads(image.read_text()))
        if tile is not None:
            labels.append((tile, [int(x) for x in row["label"]]))
    data = labels * 2 + samples()
    values = [
        (crops(tile, random.randint(-2, 2), random.randint(-2, 2)), lab)
        for tile, lab in data
        for _ in range(10)
    ]
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    x = torch.tensor(np.vstack([p for p, _ in values])[:, None], device=device)
    y = torch.tensor(np.array([s for _, s in values]).flatten(), device=device)
    m = net().to(device)
    opt = torch.optim.AdamW(m.parameters(), lr=0.002)
    for epoch in range(16):
        if epoch == 10:
            opt.param_groups[0]["lr"] = 0.00035
        for ix in torch.randperm(len(x), device=device).split(256):
            a = x[ix]
            scores = m(a + torch.randn_like(a) * 0.07)
            loss = torch.nn.functional.cross_entropy(scores, y[ix])
            opt.zero_grad()
            loss.backward()
            opt.step()
    torch.save(m.cpu().state_dict(), f".cache/digits{seed}.pt")


def predict():
    from pipeline.decimal_digits import decode, load

    models = [load(seed) for seed in (96, 97)]
    fields = []
    for p in sorted(OUT.glob("*.json")):
        r = json.loads(p.read_text())
        if not r.get("match"):
            continue
        _, v, m, *_ = r["match"]
        if v < 0.47 or m < 0.42:
            continue
        trade = as_day(r["pub"], r["title"])
        if not trade:
            continue
        tile = patch(r)
        if tile is not None:
            fields.append((r, tile, trade))
    results = []
    for i in range(0, len(fields), 60):
        chunk = fields[i : i + 60]
        preds = decode(models, [t for _, t, _ in chunk])
        for (r, t, trade), val in zip(chunk, preds.transpose(1, 0, 2, 3)):
            cls = val.argmax(2)
            conf = val.mean(0).max(1).min()
            if 10 in cls or cls[0, 0] == 0 or not (cls[0] == cls[1]).all():
                continue
            code = "".join(map(str, cls[0]))
            results.append(
                dict(r, date=trade, code=code, confidence=round(float(conf), 4))
            )
    Path(".cache/keijo-proposals.json").write_bytes(dump(results))
    print(
        len(fields), len(results), "high", sum(r["confidence"] >= 0.96 for r in results)
    )


if __name__ == "__main__":
    for seed in (96, 97):
        if not Path(f".cache/digits{seed}.pt").exists():
            train(seed)
    predict()
