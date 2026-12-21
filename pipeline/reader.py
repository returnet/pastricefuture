"""Layout-specific transcription. Keep raw proposals independent of release decisions."""

import argparse
import json
from pathlib import Path

import cv2 as cv
import numpy as np
import torch

from pipeline.glyphs import SYMBOLS, load, normalize
from pipeline.regions import OUT


@torch.no_grad()
def apply(models, x):
    z = torch.from_numpy(np.stack(x)[:, None])
    y = [torch.cat([model(b).softmax(1) for b in z.split(512)]) for model in models]
    return torch.stack(y).mean(0).numpy()


def patch(a, x, y):
    return cv.resize(
        a[y - 17 : y + 17, x - 17 : x + 17], (24, 24), interpolation=cv.INTER_AREA
    )


def glyphs(models, a, coords):
    return apply(models, [patch(a, round(x), round(y)) for x, y in coords])


def string(pred):
    keys = pred.argmax(axis=1)
    return "".join(SYMBOLS[k] for k in keys), [
        round(100 * float(p)) for p in pred.max(axis=1)
    ]


def axis(models, a, xs, ybase):
    # Register numerals from the second character 十 in 2-digit prices.
    options = [(dx, dy) for dx in (-5, 0, 5) for dy in range(-18, 19, 5)]
    pts = [(x + dx, ybase + dy + 35) for dx, dy in options for x in xs]
    pred = glyphs(models, a, pts).reshape(len(options), len(xs), -1)
    scores = pred[:, :, SYMBOLS.index("十")].sum(1)
    # Average the plateau to avoid taking the first high-confidence sample.
    keep = np.flatnonzero(scores >= max(0.6, scores.max() * 0.92))
    if len(keep):
        return tuple(
            np.mean([options[k] for k in keep], axis=0).round().astype(int).tolist()
        )
    return (0, 0)


def read_group(models, a, xs, y, header_y, expected):
    dx, dy = axis(models, a, xs, y)
    n = len(xs)
    versions = [(-2, 0), (2, 0), (0, -3), (0, 3), (0, 0)]
    pts = []
    for vx, vy in versions:
        for x in xs:
            pts.extend((x + dx + vx, header_y + 35 * j + vy) for j in range(2))
            pts.extend((x + dx + vx, y + dy + 35 * j + vy) for j in range(8))
    p = glyphs(models, a, pts).reshape(len(versions), n, 10, -1)
    # Letter scores across alternate offsets. Wrong offsets may agree only on units.
    ans = []
    for i, col in enumerate(p.mean(0)):
        s, prob = string(col)
        ans.append({"text": s, "p": prob, "xy": [xs[i] + dx, y + dy]})
    return ans


def detect_months(models, a, cx, cy):
    # Scan both orientations. The order of the contract headings changed.
    centers = [
        (x, y) for x in range(cx - 160, cx - 55, 5) for y in range(cy - 72, cy - 12, 6)
    ]
    grid = [
        (x + j * 35, y + k * 35)
        for x, y in centers
        for j in (-2, -1, 0)
        for k in (0, 1)
    ]
    pred = glyphs(models, a, grid).reshape(len(centers), 3, 2, -1)
    candidates = []
    for order in ["先中當", "當中先"]:
        scores = sum(
            pred[:, j, 0, SYMBOLS.index(c)] for j, c in enumerate(order)
        ) + pred[:, :, 1, SYMBOLS.index("限")].sum(1)
        ids = np.flatnonzero(scores >= scores.max() - 0.12)
        x, y = np.mean([centers[k] for k in ids], axis=0).round().astype(int).tolist()
        candidates.append((float(scores.max()), x, y, order))
    return max(candidates)


def recognize(models, r, img):
    # Extra margin lets us detect the older bottom row and mark clipped text as uncertain.
    pad = 100
    a = np.pad(normalize(img), pad, constant_values=0.12)
    x = r["x"] + pad
    y = r["y"] + pad
    sections = read_group(
        models, a, [x + 35 * j for j in (4, 3, 2, 1, 0, -1)], y + 54, y - 35, "節"
    )
    strength, u, v, order = detect_months(models, a, x, y)
    settle = read_group(models, a, [u - 70, u - 35, u], v + 70, v, "限")
    return dict(
        r, sections=sections, order=order, settle=settle, match=round(strength, 2)
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--month", default="")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    root = Path(".cache/ocr")
    root.mkdir(exist_ok=True)
    models = [load(f".cache/char{s}.pt") for s in (17, 29)]
    torch.set_num_threads(2)
    for f in sorted(OUT.glob("*.json")):
        r = json.loads(f.read_text())
        if not r["found"] or not r["pub"].startswith(args.month):
            continue
        dst = root / f.name
        if dst.exists() and not args.force:
            continue
        img = cv.imread(str(f.with_suffix(".png")), 0)
        result = recognize(models, r, img)
        dst.write_text(json.dumps(result, ensure_ascii=False))
        print(
            r["pub"],
            r["id"][-5:],
            result["match"],
            *(v["text"].rstrip("·") for v in result["settle"] + result["sections"]),
        )


if __name__ == "__main__":
    main()
