"""Publish only individually reviewed Incheon maturity / listing evidence."""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from PIL import Image

from pipeline.bulk import DEFAULT
from pipeline.catalog import digest

RECORDS = Path("records/contract-dates.json")


def read(path=RECORDS):
    rows = json.loads(path.read_text(encoding="utf-8"))
    seen = set()
    for row in rows:
        day = date.fromisoformat(row["date"])
        kind = row["kind"]
        key = (day, kind)
        if key in seen or kind not in ("expiry", "listing"):
            raise ValueError(key)
        if not row["proof"] or not row["note"].strip():
            raise ValueError(key)
        if row["month"] is not None and not (
            kind == "listing" and 1 <= row["month"] <= 12
        ):
            raise ValueError(key)
        seen.add(key)
        for s in row["proof"]:
            if not re.fullmatch(r"CNTS-\d{11}", s["id"]) or not re.fullmatch(
                r"[0-9a-f]{64}", s["hash"]
            ):
                raise ValueError(s["id"])
            if date.fromisoformat(s["pub"]) < day or not s["paper"] or not s["pos"]:
                raise ValueError(key)
    return sorted(rows, key=lambda r: r["date"])


def publish_dates(cache=DEFAULT, dest=Path("public/contract-dates")):
    dest.mkdir(parents=True, exist_ok=True)
    rows = read()

    def crop(row):
        for i, s in enumerate(row["proof"]):
            scan = cache / (s["hash"] + ".jpg")
            if digest(scan.read_bytes()) != s["hash"]:
                raise ValueError(scan)
            x, y, r, b = s["rect"]
            with Image.open(scan) as im:
                if not (0 <= x < r <= im.width and 0 <= y < b <= im.height):
                    raise ValueError((scan, s["rect"], im.size))
                name = f"{row['date']}-{row['kind']}-{i}.webp"
                file = dest / name
                im.crop((x, y, r, b)).convert("L").save(file, quality=83)
            s.update(image="contract-dates/" + name, imageSha=digest(file.read_bytes()))

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(crop, rows))
    return rows
