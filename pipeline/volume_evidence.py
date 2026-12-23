"""Rebuild the masked turnover sheets from the original scans and frozen ledger."""

import argparse
import io
import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from pipeline.accuracy import OUT, ledger
from pipeline.volume_audit import (
    SIZE,
    context_keys,
    draw,
    number,
    order_b,
    order_d,
    population,
)


def tile(cell, cache):
    x, y, u, v = json.loads(cell.rect)
    raw = (cache / (cell.sha + ".jpg")).read_bytes()
    if sha256(raw).hexdigest() != cell.sha:
        raise ValueError("Page mismatch " + cell.key)
    with Image.open(io.BytesIO(raw)) as scan:
        if not 0 <= x < u <= scan.width or not 0 <= y < v <= scan.height:
            raise ValueError("Invalid region " + cell.key)
        scan.draft("L", scan.size)
        return scan.crop((x - 96, y - 42, u + 96, max(v + 60, y + 600))).convert("L")


def geometry(cell):
    x, y, u, v = json.loads(cell.rect)
    cx = 96 + (u - x) // 2
    h = v - y
    if cell.paper == "경성일보":
        bottom = 42 + h + (13 if cell.pub < "1926-09" else 6)
        top = 113 if cell.pub < "1927" else min(140, bottom - 198)
        half = 29 if cell.pub < "1931" else 34
    elif cell.paper == "조선신문":
        top = 42 + h - (218 if cell.pub >= "1934-03" else 340)
        bottom = h + 45
        half = 36
    elif u - x >= 600:
        cx = 322 if u - x == 700 else 273
        top, bottom, half = 96, 580, 102
    elif cell.pub < "1921":
        top, bottom, half = 28, 42 + h + 30, 64
    else:
        top, bottom, half = 96, 42 + h + 22, 42
    return cx, top, bottom, half


def label(cell):
    return {"매일신보": "M", "경성일보": "K", "조선신문": "C"}[cell.paper]


def first_sheet(cells, images, offset, second):
    board = Image.new("L", (6 * 236, 4 * 390), 241)
    draw_label = ImageDraw.Draw(board)
    for j, cell in enumerate(cells):
        scan = images[cell.key]
        cx, top, bottom, half = geometry(cell)
        x = j % 6 * 236
        y = j // 6 * 390
        draw_label.text((x + 2, y), f"{offset + j + 1} {label(cell)}", 0, font_size=18)
        if cell.paper == "매일신보":
            region = scan.crop((cx - half - 14, 18, cx + half + 14, bottom + 8))
            region.thumbnail((231, 355))
            board.paste(
                ImageOps.autocontrast(region, cutoff=0.15).resize(
                    (225 if half > 90 else 155, 353)
                ),
                (x + 3, y + 24),
            )
        else:
            margin = 8 if second else 0
            region = scan.crop(
                (
                    cx - half - margin,
                    top - (33 if second else 0),
                    cx + half + margin,
                    bottom + (9 if second else 0),
                )
            )
            board.paste(
                ImageOps.autocontrast(region, cutoff=1 if second else 0.1).resize(
                    (142, 354)
                ),
                (x, y + 24),
            )
            board.paste(
                scan.crop((cx - 44, 18, cx + 44, bottom + 55)).resize((88, 354)),
                (x + 143, y + 24),
            )
    return board


def neighbours(frame):
    result = {}
    for paper in {c.paper for c in frame.values()}:
        items = sorted((c.pub, c.key) for c in frame.values() if c.paper == paper)
        ids = [None, *[k for _, k in items], None]
        for i, k in enumerate(ids[1:-1]):
            result[k] = ids[i : i + 3]
    return result


def context_sheet(cells, frame, images, near, offset):
    board = Image.new("L", (4 * 438, 3 * 522), 240)
    draw_label = ImageDraw.Draw(board)
    for j, cell in enumerate(cells):
        x = j % 4 * 438
        y = j // 4 * 522
        draw_label.text(
            (x + 3, y), f"{offset + j + 1} {label(cell)} {cell.pub}", 0, font_size=17
        )
        for h, key in enumerate(near[cell.key]):
            if not key:
                continue
            other = frame[key]
            cx, top, end, half = geometry(other)
            left = x + (0, 94, 231)[h]
            width = (91, 134, 91)[h]
            _, start, _, bottom = json.loads(other.rect)
            if cell.paper == "매일신보":
                box = (
                    (cx - 162, 48, cx + 163, 615)
                    if half == 102
                    else (cx - 77, 14, cx + 87, end + 20)
                )
            elif cell.paper == "경성일보":
                box = (
                    (cx - 62, 36, cx + 32, 490)
                    if cell.pub < "1926-09"
                    else (cx - 32, 32, cx + 38, 630)
                )
            else:
                box = (cx - 80, 47, cx + 43, bottom - start + 63)
            if h == 1:
                if cell.paper == "매일신보":
                    detail = (cx - half, 32, cx + half, end + 16)
                else:
                    detail = (cx - half, top - 12, cx + half, end + 4)
                magnified = ImageOps.autocontrast(images[key].crop(detail), cutoff=0.12)
                board.paste(magnified.resize((108, 415)), (x + 324, y + 61))
                draw_label.text((x + 330, y + 24), "TARGET", 0, font_size=14)
                draw_label.rectangle(
                    (left - 1, y + 39, left + width, y + 516), outline=0, width=1
                )
            draw_label.text(
                (left + 3, y + 21),
                ("TARGET  " if h == 1 else "") + other.pub[5:],
                0,
                font_size=14,
            )
            board.paste(
                ImageOps.autocontrast(images[key].crop(box), cutoff=0.1).resize(
                    (width, 475)
                ),
                (left, y + 40),
            )
    return board


def enlarged_sheet(cells, frame, images, near, offset):
    """Reproduce the higher-magnification supplementary ballot."""
    b = Image.new("L", (4 * 444, 3 * 572), 239)
    dr = ImageDraw.Draw(b)
    for idx, c in enumerate(cells):
        i = c.key
        x = idx % 4 * 444
        y = idx // 4 * 572
        dr.text((x + 2, y), f"{offset + idx + 1} {c.pub} " + label(c), 0, font_size=19)
        for n, k in enumerate(near[i]):
            if not k:
                continue
            a = images[k]
            cx, t, u, h = geometry(frame[k])
            w = [79, 114, 79][n]
            l = x + [1, 82, 198][n]
            if c.paper == "매일신보":
                box = (
                    (cx - 133, 24, cx + 135, 602)
                    if frame[k].method == "baseline"
                    else (cx - 68, 22, cx + 74, u + 35)
                )
            elif c.paper == "조선신문":
                box = (cx - 79, 62, cx + 43, u + 42)
            else:
                box = (
                    (cx - 64, 39, cx + 29, 474)
                    if c.pub < "1926-09"
                    else (cx - 42, 42, cx + 35, 636)
                )
            dr.text(
                (l + 1, y + 24),
                ("TARGET " if n == 1 else "") + frame[k].pub[5:],
                0,
                font_size=13,
            )
            b.paste(
                ImageOps.autocontrast(a.crop(box), cutoff=0.15).resize((w, 510)),
                (l, y + 44),
            )
            if n == 1:
                dx = 138 if frame[k].method == "baseline" else h
                start = 47 if frame[k].paper == "매일신보" else t - 14
                z = ImageOps.autocontrast(
                    a.crop((cx - dx, start, cx + dx, u + 7)), cutoff=0.25
                )
                dr.text((x + 287, y + 24), "TARGET", 0, font_size=15)
                b.paste(z.resize((159, 510)), (x + 280, y + 44))
                dr.rectangle((l - 1, y + 43, l + w, y + 555), outline=0, width=1)
    return b


def generate(frame, orders, cache, dest):
    near = neighbours(frame)
    needed = {
        i
        for code, keys in orders.items()
        for key in keys
        for i in ([key] if code in ("a", "b") else near[key])
        if i
    }
    dest.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(5) as pool:
        images = dict(
            zip(needed, pool.map(lambda k: tile(frame[k], cache), needed), strict=True)
        )
    for code, keys in orders.items():
        n = 24 if code in ("a", "b") else 12
        for off in range(0, len(keys), n):
            cells = [frame[key] for key in keys[off : off + n]]
            board = (
                first_sheet(cells, images, off, code == "b")
                if n == 24
                else (enlarged_sheet if code in ("e", "f") else context_sheet)(
                    cells, frame, images, near, off
                )
            )
            board.save(dest / f"q{code}{off // n:02}.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=Path(".cache/pages"))
    parser.add_argument("--dest", type=Path, default=OUT / "volume-sheets")
    parser.add_argument(
        "--context", type=Path, help="CSV of initial readings, with id,a,b columns"
    )
    parser.add_argument("--round", type=int, choices=[1, 2, 3, 4, 5, 6], default=1)
    args = parser.parse_args()
    if args.round in (4, 5):
        from pipeline.volume_confirmation import prepare

        frame, keys = prepare(remaining=args.round == 5)
    elif args.round in (2, 3):
        from pipeline.volume_loop import prepare

        frame, _, rest, keys = prepare()
        if args.round == 3:
            drawn = set(keys)
            keys = [k for k in rest if k not in drawn]
    else:
        frame = population()
        keys = draw(frame)[:SIZE]
    if args.round == 6:
        from pipeline.volume_disputes import selection

        e, f = selection(list(ledger(OUT / "volume-verified.csv")))
        orders = {"e": e, "f": f}
    elif args.context:
        rows = list(ledger(args.context))
        if [r["id"] for r in rows] != keys:
            raise ValueError("Sample IDs")
        review = context_keys(
            keys,
            frame,
            *[{r["id"]: number(r[code]) for r in rows} for code in ("a", "b")],
        )
        orders = {"c": review, "d": order_d(review)}
    else:
        orders = {"a": keys, "b": order_b(keys)}
    generate(frame, orders, args.cache, args.dest)
