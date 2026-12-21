"""Small recognizer for numerals and units in the annotated Maeil Sinbo typeface."""

import random
from pathlib import Path

import cv2 as cv
import numpy as np
import torch
from torch import nn

from pipeline.export import rows

SYMBOLS = "·一二三四五六七八九十○圓錢當中先限節廿日萬千百石"
COLUMNS = (125, 90, 55)
SECTIONS = (393, 358, 323, 288, 253)
cv.setNumThreads(1)
torch.set_num_threads(4)


def normalize(a):
    a = a.astype(np.float32)
    b = cv.GaussianBlur(a, (0, 0), 5)
    diff = b - a
    contrast = cv.GaussianBlur(diff * diff, (0, 0), 11)
    return np.clip((diff / (np.sqrt(contrast) + 5) + 0.25) / 2.3, 0, 1)


def kanji(n):
    return (
        (
            ("" if n < 10 else ("" if n < 20 else SYMBOLS[n // 10]) + "十")
            + (SYMBOLS[n % 10] if n % 10 else "")
        )
        if n
        else "○"
    )


def money(value):
    a, b = map(int, value.split("."))
    return kanji(a) + "圓" + (("○" if b < 10 else "") + kanji(b) + "錢" if b else "")


def examples():
    labeled = []
    details = {r["id"]: r for r in rows("records/sections.csv")}
    for r in rows("records/tables.csv"):
        key = r["id"]
        a = normalize(cv.imread("public/evidence/" + key + ".webp", 0))

        def add(text, x, y, step=35, a=a, key=key):
            for j, c in enumerate(text):
                cy = int(y + j * step)
                if c in SYMBOLS and 20 < cy < len(a) - 20:
                    labeled.append((key, c, a[cy - 20 : cy + 20, x - 20 : x + 20]))

        for k, x, label in zip(("near", "middle", "far"), COLUMNS, "當中先"):
            add(label + "限", x, 148)
            raw = r[k]
            if "…" in raw or not raw:
                add("······", x, 218)
            else:
                add(raw, x, 218)
                if len(raw) < 8:
                    add("·", x, 218 + 35 * len(raw))
        for i, x in enumerate(SECTIONS):
            add(SYMBOLS[i + 1] + "節", x, 166)
            val = details[key]["s" + str(i + 1)]
            if val:
                text = money(val)
                add(text, x, 253)
                if len(text) < 8:
                    add("·", x, 253 + 35 * len(text))
        if len(r["day"]) == 2:
            add(r["day"] + "日", 539, 37)
        else:
            add(r["day"] + "日", 539, 49, 59)
    return labeled


def build():
    return nn.Sequential(
        nn.Conv2d(1, 24, 3, padding=1),
        nn.BatchNorm2d(24),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Conv2d(24, 40, 3, padding=1),
        nn.BatchNorm2d(40),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Conv2d(40, 64, 3, padding=1),
        nn.BatchNorm2d(64),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Flatten(),
        nn.Linear(64 * 3 * 3, 96),
        nn.ReLU(),
        nn.Dropout(0.2),
        nn.Linear(96, len(SYMBOLS)),
    )


def augment(tile):
    x, y = np.random.uniform(-3, 3, 2)
    delta = np.random.uniform(-2, 2)
    trans = cv.getRotationMatrix2D((20, 20), np.random.uniform(-4, 4), 1 + delta / 35)
    trans[:, 2] += (x, y)
    a = cv.warpAffine(tile, trans, (40, 40))[3:37, 3:37]
    if random.random() < 0.4:
        a = cv.GaussianBlur(a, (3, 3), 0.8)
    return cv.resize(a, (24, 24), interpolation=cv.INTER_AREA)


def train(seed, out):
    np.random.seed(seed)
    torch.manual_seed(seed)
    random.seed(seed)
    all_data = examples()
    x = np.stack([augment(tile) for _ in range(12) for _, _, tile in all_data])
    y = np.array([SYMBOLS.index(c) for _, c, _ in all_data] * 12)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    print(len(y), device, flush=True)
    x = torch.tensor(x[:, None]).to(device)
    y = torch.tensor(y, dtype=torch.long).to(device)
    model = build().to(device)
    optim = torch.optim.AdamW(model.parameters(), lr=0.003)
    for epoch in range(16):
        if epoch == 11:
            optim.param_groups[0]["lr"] = 0.0006
        for idx in torch.randperm(len(y), device=device).split(256):
            xb = x[idx]
            xb = xb + torch.randn_like(xb) * 0.07
            pred = model(xb)
            loss = nn.functional.cross_entropy(pred, y[idx])
            optim.zero_grad()
            loss.backward()
            optim.step()
        if epoch % 5 == 0:
            print(epoch, loss.item(), flush=True)
    torch.save(model.cpu().state_dict(), out)


def load(path):
    m = build()
    m.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
    return m.eval()


if __name__ == "__main__":
    for s in [17, 29]:
        train(s, Path(f".cache/char{s}.pt"))
