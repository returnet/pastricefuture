"""Locate session headers in Chosen Shinbun's tabular quotations. Coordinates are clip pixels."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv

from pipeline.articles import CLIPS
from pipeline.regions import enhance

GRID = Path(".cache/grid")
# Printed 一節 center of 節, pitch and vertical spacing in calibration crops.
SEEDS = [
    ("00108851637", 1107, 147, 46, 137, 10),
    ("00108889110", 1096, 142, 45.3, 132, 10),
    ("00108900044", 1093, 150, 45, 132, 10),
    ("00108950469", 1070, 166, 43, 132, 10),
    ("00077014597", 875, 128, 37.5, 113, 10),
    ("00076956719", 944, 148, 40.4, 113, 10),
    ("00088344095", 934, 118, 40.5, 113, 10),
    ("00077026915", 881, 126, 37.6, 113, 10),
    ("00088376731", 918, 120, 39, 113, 10),
    ("00109089934", 1159, 154, 48.3, 136, 10),
    ("00109465534", 335, 141, 46.5, 137, 7),
]


def anchors():
    for key, x, y, pitch, step, n in SEEDS:
        a = cv.imread(str(CLIPS / f"CNTS-{key}.png"), 0)
        if a is None:
            continue
        top = y - round(step * 0.46)

        def chunk(first, x=x, y=y, pitch=pitch, step=step, a=a, top=top):
            pos = x - round(pitch * first)
            start = max(0, pos - round(pitch * 2.38))
            header = enhance(
                a[top : y + round(step * 0.15), start : pos + int(0.39 * pitch)]
            )
            return header, pos - start, y - top

        yield chunk(0), chunk(n - 3), pitch, step, n, key


def lookup(a, bank):
    scores = []
    h, w = a.shape
    for (t, x, y), (end, ex, ey), pitch, step, n, k in bank:
        if n == 7 and w > 1080 or (n == 10 and w < 775):
            continue
        start = max(0, int(w * 0.60) - x) if n == 10 else 0
        if w > 1660:
            start = 0
        if h < t.shape[0] or w - start < t.shape[1]:
            continue
        _, q, _, (left, top) = cv.minMaxLoc(
            cv.matchTemplate(
                a[: min(h, 225) if h < 800 else h, start:], t, cv.TM_CCOEFF_NORMED
            )
        )
        cx = left + x + start
        cy = top + y
        xlo = max(0, int(cx - (n - 3) * pitch - ex - 34))
        xhi = min(w, int(cx - (n - 3) * pitch - ex + 34 + end.shape[1]))
        ylo = max(0, cy - ey - 12)
        yhi = min(h, cy - ey + end.shape[0] + 12)
        region = a[ylo:yhi, xlo:xhi]
        if region.shape[0] < end.shape[0] or region.shape[1] < end.shape[1]:
            continue
        _, v, _, (u, j) = cv.minMaxLoc(
            cv.matchTemplate(region, end, cv.TM_CCOEFF_NORMED)
        )
        spacing = (cx - (xlo + u + ex)) / (n - 3)
        slope = (ylo + j + ey - cy) / (n - 3)
        if abs(spacing - pitch) > pitch * 0.075:
            continue
        scores.append((round((q + v) * 0.5, 4), cx, cy, spacing, step, n, k, slope))
    return max(scores, default=(0, 0, 0, 0, 0, 0, "", 0))


def identify(path, bank):
    dst = GRID / path.name
    if dst.exists():
        old = json.loads(dst.read_text())
        if "slope" in old and (old["pub"] < "1932" or old.get("version") == 2):
            return
    r = json.loads(path.read_text())
    if r["paper"] != "조선신문" or "期米" not in r["title"] or "俵合" in r["title"]:
        return
    if r["rect"][2] - r["rect"][0] < 350:
        return
    a = cv.imread(str(path.with_suffix(".png")), 0)
    if a is None:
        return
    score, x, y, pitch, step, n, key, slope = lookup(enhance(a), bank)
    r.update(
        version=2,
        score=score,
        x=x,
        y=y,
        pitch=pitch,
        step=step,
        n=n,
        template=key,
        slope=slope,
    )
    dst.write_text(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    GRID.mkdir(exist_ok=True)
    bank = list(anchors())
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda p: identify(p, bank), sorted(CLIPS.glob("*.json"))))
    rows = [json.loads(p.read_text()) for p in sorted(GRID.glob("*.json"))]
    for mo in sorted({r["pub"][:7] for r in rows}):
        rs = [r for r in rows if r["pub"].startswith(mo)]
        print(
            mo,
            len(rs),
            sum(r["score"] > 0.34 for r in rs),
            sum(r["score"] > 0.5 for r in rs),
        )
