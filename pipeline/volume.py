"""Join table-level 出來高 to the source record, never to a nearby date."""

import csv
import json
from concurrent.futures import ThreadPoolExecutor
from itertools import batched
from pathlib import Path

from PIL import Image

from pipeline.catalog import digest, dump

# Each sheet stays below 16 megapixels. Only opened on request.
COLUMNS, ROWS = 50, 12
WIDTH, HEIGHT = 48, 544
CAPACITY = COLUMNS * ROWS
SHEETS = Path("records/volume-sheets.json")


def records(path=Path("records/volumes.csv")):
    items = {}
    with path.open() as stream:
        for r in csv.DictReader(stream):
            key = r["id"]
            x, y, u, v = map(int, r["rect"].split())
            pending = r["method"] == "pending"
            n = None if pending else int(r["volume"])
            if (
                key in items
                or not (0 <= x < u and 0 <= y < v)
                or (pending and r["volume"] != "")
                or (not pending and not 0 < n < 1_000_000)
                or (
                    not pending
                    and r["paper"] != "매일신보"
                    and n % 100
                    # 1927-12-27, 四·四三〇. Keep the printed tens digit.
                    and (key, r["hash"], r["method"], n)
                    != (
                        "CNTS-00120247356",
                        "4d75d4ca72612be05d143f9a268882927b4fd3501f3bc1dd1a916482faec7413",
                        "review",
                        4430,
                    )
                )
                or r["method"] not in {"paired", "digits", "review", "pending"}
                or r["paper"] not in {"조선신문", "경성일보", "매일신보"}
            ):
                raise ValueError("invalid volume " + key)
            items[key] = r
    pairs = {}
    for r in items.values():
        if r["method"] == "paired":
            pairs.setdefault((r["pub"], r["volume"]), []).append(r["paper"])
    if any(sorted(p) != ["경성일보", "조선신문"] for p in pairs.values()):
        raise ValueError("inconsistent volume comparison")
    return items


def make_sheets():
    from io import BytesIO

    def crop(r):
        raw = (Path(".cache/pages") / (r["hash"] + ".jpg")).read_bytes()
        if digest(raw) != r["hash"]:
            raise ValueError(r["id"])
        box = tuple(map(int, r["rect"].split()))
        with Image.open(BytesIO(raw)) as im:
            if box[2] > im.width or box[3] > im.height:
                raise ValueError(r["id"])
            im.draft("L", im.size)
            part = im.crop(box).convert("L")
            part.thumbnail((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
            return part

    saved = dict(json.loads(SHEETS.read_bytes())) if SHEETS.exists() else {}
    index = []
    with ThreadPoolExecutor(5) as pool:
        for batch in batched(records().values(), CAPACITY):
            key = digest(dump(batch))
            if sha := saved.get(key):
                path = Path("public/data") / f"volume-{sha[:16]}.webp"
                if path.exists() and digest(path.read_bytes()) == sha:
                    index.append([key, sha])
                    continue
            sheet = Image.new("L", (COLUMNS * WIDTH, ROWS * HEIGHT), 255)
            for i, part in enumerate(pool.map(crop, batch)):
                sheet.paste(
                    part,
                    (
                        (i % COLUMNS) * WIDTH + (WIDTH - part.width) // 2,
                        (i // COLUMNS) * HEIGHT,
                    ),
                )
            data = BytesIO()
            sheet.save(data, "WEBP", quality=84, method=3)
            raw = data.getvalue()
            sha = digest(raw)
            (Path("public/data") / f"volume-{sha[:16]}.webp").write_bytes(raw)
            index.append([key, sha])
            print(len(index), len(batch), len(raw), flush=True)
    SHEETS.write_bytes(dump(index))


def attach(quotes, news, root, *, check=False):
    sources = {r[0]: r[1:3] for r in news}
    rows = {q["id"]: q for q in quotes}
    ledger = records()
    if len(rows) != len(quotes) or not ledger.keys() <= rows.keys():
        raise ValueError("duplicate or missing volume source")
    if check and {k for k, q in rows.items() if "volumeProof" in q} != ledger.keys():
        raise ValueError("unlinked volume proof")
    batches = batched(ledger.values(), CAPACITY)
    for batch, (key, sha) in zip(batches, json.loads(SHEETS.read_bytes()), strict=True):
        if (
            digest(dump(batch)) != key
            or digest((root / f"volume-{sha[:16]}.webp").read_bytes()) != sha
        ):
            raise ValueError("volume evidence mismatch")
        for i, r in enumerate(batch):
            q = rows[r["id"]]
            fields = reading(q, sources[r["id"]], r, sha[:16], i)
            if check:
                if any(q.get(k) != v for k, v in fields.items()):
                    raise ValueError("changed volume " + r["id"])
            elif q.get("volume") is not None:
                raise ValueError("overwritten volume " + r["id"])
            else:
                q.update(fields)


def reading(q, source, r, sheet, index):
    if (
        q["id"] != r["id"]
        or q["date"] != r["date"]
        or q["hash"] != r["hash"]
        or list(source) != [r["pub"], r["paper"]]
        or q["date"] > r["pub"]
        or q.get("basis")
        not in {
            "경성일보": ("first",),
            "조선신문": ("publication",),
            "매일신보": ("reported", "average", None),
        }[r["paper"]]
    ):
        raise ValueError("volume source mismatch " + r["id"])
    return {
        "volume": int(r["volume"]) if r["volume"] else None,
        "volumeRect": list(map(int, r["rect"].split())),
        "volumeMethod": r["method"],
        "volumeProof": [sheet, index],
    }


if __name__ == "__main__":
    make_sheets()
