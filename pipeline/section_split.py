"""Locate the continuation of the Incheon morning table in 1927 Chosen issues."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv
import numpy as np

from pipeline.catalog import digest
from pipeline.glyphs import normalize
from pipeline.section_scan import CACHE, ROOT

# Pixel centers of the 十節 heading in the continuation band. Offsets are
# relative to the original page left and bottom of the previous clip minus 5.
SEEDS = {
    3: ("CNTS-00099080242", 1806, 92, 37, 110, 431),
    9: ("CNTS-00099121449", 1871, 92, 37, 110, 428),
    4: ("CNTS-00099166799", 2164, 100, 48, 145, 537),
}


def crop(page, x, y, p, h):
    crop = cv.getRectSubPix(page, (round(p), round(h)), (float(x), float(y)))
    return cv.resize(crop, (40, 112), interpolation=cv.INTER_AREA)


def layout(pub):
    if pub < "1927-05":
        return 3
    if pub < "1927-09-16":
        return 9
    return 4


def continuation(page, template, params, n, p):
    _, x, y, sp, sh, cy = params
    m = 10 - n
    # Include the 十 heading and, where possible, adjacent morning
    # headings; the subsequent heading 一 starts the afternoon session.
    left = round(x - 0.47 * sp)
    y0 = y - round(0.36 * sh)
    pattern = template[y0 : y + round(0.36 * sh), left : x + round((m - 0.52) * sp)]
    best = (-1, None)
    area = page[: int(180 * p / 37), int(page.shape[1] * 0.44) :]
    for ratio in [0.974, 1.0, 1.026, 1.052]:
        scale = p / sp * ratio
        pat = cv.resize(pattern, None, fx=scale, fy=p / sp)
        _, score, _, (u, v) = cv.minMaxLoc(
            cv.matchTemplate(area, pat, cv.TM_CCOEFF_NORMED)
        )
        if score > best[0]:
            xx = u + int(page.shape[1] * 0.44) + (x - left) * scale
            yy = v + (cy - y0) * p / sp
            best = (score, (xx, yy, scale * sp))
    return best


def read_scan(item):
    key, r = item
    path = ROOT / "split" / (key + ".png")
    src = Path(".cache/pages") / (r["hash"] + ".jpg")
    raw = src.read_bytes()
    if digest(raw) != r["hash"]:
        raise ValueError(key)
    page = cv.imdecode(np.frombuffer(raw, np.uint8), 0)
    l, t, u, b = r["rect"]
    h, p = (110, 37) if b - t < 500 else (145, 48)
    n = layout(r["pub"])
    top = page[t:b, max(0, l - (n - 3) * p - 40) : u]
    bottom = page[b - 5 : b + round(4.85 * h), : int(page.shape[1] * 0.55)]
    cv.imwrite(str(path), bottom, [cv.IMWRITE_PNG_COMPRESSION, 1])
    cv.imwrite(str(path.with_suffix(".top.png")), top, [cv.IMWRITE_PNG_COMPRESSION, 1])


def prepare(refresh=False):
    cv.setNumThreads(1)
    base = ROOT / "split"
    base.mkdir(exist_ok=True)
    items = {
        key: r
        for key, (_, r) in json.loads((CACHE / "tasks.json").read_bytes()).items()
        if r.get("split")
    }
    if refresh:
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(read_scan, items.items()))

    def load(k):
        return normalize(cv.imread(str(base / (k + ".png")), 0))

    templates = {n: load(r[0]) for n, r in SEEDS.items()}
    result = {}
    for key, r in items.items():
        _l, t, u, b = r["rect"]
        h, p = (110, 37) if b - t < 500 else (145, 48)
        n = layout(r["pub"])
        lower = load(key)
        score, (x, y, step) = continuation(lower, templates[n], SEEDS[n], n, p)
        upper = load(key + ".top")
        tiles = np.zeros((3, 10, 112, 40), np.float32)
        top_x = upper.shape[1] - 5 * p
        top_y = upper.shape[0] - round(0.55 * h)
        for k in range(3):
            for j in range(3, 10):
                if j < n:
                    col = top_x - (j + 1) * p
                    if col >= 0.45 * p:
                        tiles[k, j] = crop(upper, col, top_y - (2.06 - k) * h, p, h)
                else:
                    tiles[k, j] = crop(
                        lower, x + (9 - j) * step, y - (2 - k) * h, step, h
                    )
        np.save(base / (key + ".npy"), tiles)
        result[key] = {
            "n": n,
            "score": round(score, 4),
            "x": round(x, 2),
            "y": round(y, 2),
            "pitch": round(step, 2),
            "parts": [
                [
                    max(0, round(x - 0.58 * step)),
                    b - 5,
                    min(lower.shape[1], round(x + (9.54 - n) * step)),
                    b - 5 + len(lower),
                ],
                [u - upper.shape[1], t, u, b],
            ],
        }
    (base / "layout.json").write_text(json.dumps(result))
    for n in SEEDS:
        print(
            n,
            np.percentile(
                [r["score"] for r in result.values() if r["n"] == n],
                [0, 10, 50, 90, 100],
            ),
        )


def classify():
    """Read continuation strips with the same issue holdout as the main run."""
    rows = json.loads((ROOT / "index.json").read_bytes())["rows"]
    base = ROOT / "split"
    layout = json.loads((base / "layout.json").read_bytes())
    # These two template matches land on the afternoon headers, verified on the scans.
    excluded = {"CNTS-00099094628", "CNTS-00099153364"}
    ix = []
    tiles = []
    for i, (key, pub, k, j, group, val, abbr, ok) in enumerate(rows):
        if key not in layout or key in excluded or j <= 3:
            continue
        if j == 4 and k == 0:
            cache = np.load(base / (key + ".npy"))
        if ok or val:
            raise ValueError(key)
        ix.append(i)
        tiles.append(cache[k, j - 1])
    a = np.stack(tiles)
    preds = infer(rows, ix, a)
    np.savez(
        ROOT / "continuation.npz", ix=ix, tiles=np.uint8(np.round(a * 255)), preds=preds
    )


def infer(rows, ix, a):
    from datetime import date

    import torch

    from pipeline.section_digits import make_glyphs, network
    from pipeline.section_scan import cnn

    folds = np.array([date.fromisoformat(rows[i][1]).toordinal() % 3 for i in ix])
    x = torch.tensor(
        np.stack(
            [
                cv.resize(half, (32, 40), interpolation=cv.INTER_AREA)
                for t in a
                for half in (t[:54], t[58:])
            ]
        )[:, None]
    )
    y = torch.tensor(make_glyphs(a)[:, None])
    preds = np.empty((len(ix), 3, 4, 11), np.float32)
    torch.set_num_threads(3)
    with torch.no_grad():
        for fold in range(3):
            for rank, seed in enumerate([231, 729, None]):
                net = cnn() if seed else network()
                file = f"net-{seed}-{fold}.pt" if seed else f"digits-{fold}.pt"
                net.load_state_dict(
                    torch.load(ROOT / file, map_location="cpu", weights_only=True)
                )
                net.eval()
                xx = x if seed else y
                for batch in np.array_split(
                    np.where(folds == fold)[0], max(1, len(ix) // 500)
                ):
                    z = xx.reshape(len(ix), -1, *xx.shape[1:])[batch].flatten(0, 1)
                    preds[batch, rank] = (
                        torch.stack(
                            [
                                net(z.roll(shift, (2, 3)))
                                .reshape(-1, 4, 11)
                                .softmax(-1)
                                for shift in [(0, 0), (2, 0), (-2, 0), (0, 2), (0, -2)]
                            ]
                        )
                        .mean(0)
                        .numpy()
                    )
    return preds


if __name__ == "__main__":
    prepare(True)
    classify()
