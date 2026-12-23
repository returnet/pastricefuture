"""Publish frozen turnover readings while keeping the paper's snapshot intact."""

import csv
import json
from io import BytesIO
from pathlib import Path

from PIL import Image

from pipeline.catalog import digest, dump, publish, read_release
from pipeline.merge import build
from pipeline.volume import CAPACITY, COLUMNS, HEIGHT, ROWS, WIDTH
from pipeline.volume_confirmation import prepare
from pipeline.volume_evidence import tile

BASE = Path("public/data")
LIVE = Path("chart-data")


def make_sheet(cells):
    if len(cells) > CAPACITY:
        raise ValueError("Volume sheet full")
    sheet = Image.new("L", (COLUMNS * WIDTH, ROWS * HEIGHT), 255)
    for i, cell in enumerate(cells):
        x, y, u, v = json.loads(cell.rect)
        part = tile(cell, Path(".cache/pages")).crop((96, 42, 96 + u - x, 42 + v - y))
        part.thumbnail((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        sheet.paste(
            part,
            (
                i % COLUMNS * WIDTH + (WIDTH - part.width) // 2,
                i // COLUMNS * HEIGHT + (HEIGHT - part.height) // 2,
            ),
        )
    data = BytesIO()
    sheet.save(data, "WEBP", quality=84, method=3)
    return data.getvalue()


def conflicts(data, news):
    # A previously adjudicated exception applies only to the same two readings.
    with Path("records/merge-volume.csv").open() as source:
        decisions = {
            (
                r["chosen"],
                r["keijo"],
                int(r["chosen_volume"]),
                int(r["keijo_volume"]),
            ): r["reread"]
            for r in csv.DictReader(source)
            if r["reread"]
        }
    issues = {news[k["id"]][1]: k for k in data["first"]}
    for q in data["quotes"]:
        pub = q["date"]
        if q.get("basis") != "publication" or pub not in issues:
            continue
        k = issues[pub]
        a, b = q["volume"], k["volume"]
        if a != b:
            for row in (q, k):
                if row.get("volumeMethod") == "paired":
                    row["volumeMethod"] = "review"
            if a and b:
                yield {
                    "pub": pub,
                    "chosen": q["id"],
                    "keijo": k["id"],
                    "chosen_volume": a,
                    "keijo_volume": b,
                    "reread": decisions.get((q["id"], k["id"], a, b)),
                }


def generate(out, *, sheet=None):
    version, data = read_release(BASE)
    if version != "75b1e30b0bca8518":
        raise ValueError("Unexpected baseline")
    cells, _ = prepare()
    news = {a[0]: a for a in data["news"]}
    rows = {q["id"]: q for q in data["quotes"] + data["first"]}
    added = []
    for key, c in sorted(cells.items()):
        q = rows[key]
        if (q["hash"], q["date"], q["volume"], *news[key][1:3]) != (
            c.sha,
            c.chart_date,
            c.original,
            c.pub,
            c.paper,
        ):
            raise ValueError("Source mismatch " + key)
        if c.value == c.original:
            continue
        if c.original is None:
            if "volumeProof" in q:
                raise ValueError("Unexpected existing proof " + key)
            added.append(c)
        q.update(volume=c.value, volumeMethod="review")
        q.pop("volumeRaw", None)

    if sheet is None:
        sheet = make_sheet(added)
    sha = digest(sheet)[:16]
    out.mkdir(exist_ok=True)
    (out / f"volume-{sha}.webp").write_bytes(sheet)
    for i, c in enumerate(added):
        rows[c.key].update(volumeProof=[sha, i], volumeRect=json.loads(c.rect))

    reviews = list(conflicts(data, news))
    data["merged"] = build(data["quotes"], data["first"], data["news"], reviews=reviews)
    manifest = json.loads((BASE / "manifest.json").read_bytes())
    for name in ("first", "quotes", "merged"):
        manifest["files"][name] = publish(out, name, data[name])
    manifest["releaseId"] = digest(dump(manifest["files"]))[:16]
    (out / "manifest.json").write_bytes(dump(manifest))
    return manifest["releaseId"]


if __name__ == "__main__":
    print(generate(LIVE))
