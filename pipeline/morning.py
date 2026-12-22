"""Join the second reading by article ID without converting issue dates to trade dates."""

import csv
import json
from pathlib import Path

# Explicitly reviewed corrections (one jeon = ten stored ticks).
CORRECTIONS = {
    ("CNTS-00077023167", 8): (33410, 35410),
    ("CNTS-00088407984", 3): (34980, 35980),
    ("CNTS-00088407984", 10): (33690, 35690),
    ("CNTS-00109060344", 2): (25400, 26400),
}


def merge(record, original, pub, paper, sha, title):
    key = record["id"]
    values = [None if v == "-" else int(v) * 10 for v in record["sections"].split()]
    rect = list(map(int, record["rect"].split()))
    if (
        (pub, sha) != (record["pub"], record["hash"])
        or len(values) != 10
        or record["method"] not in ("", "review")
        or len(rect) != 4
        or not (0 <= rect[0] < rect[2] and 0 <= rect[1] < rect[3])
        or not any(values)
        or any(v is not None and not 10000 <= v < 100000 for v in values)
    ):
        raise ValueError("invalid morning record " + key)
    if original:
        if original["hash"] != sha:
            raise ValueError(key)
        for j, (a, b) in enumerate(zip(original["sections"], values), 1):
            if a and a != b and CORRECTIONS.get((key, j)) != (a, b):
                raise ValueError("overwritten reading " + key)
    if paper == "경성일보":
        if (
            not original
            or original["basis"] != "first"
            or None in values
            or values[0] != original["ticks"][2]
            or original["rect"][1:] != rect[1:]
            or rect[0] > original["rect"][0]
        ):
            raise ValueError("invalid first section " + key)
        abbr = list(map(int, record["abbreviated"].split()))
        if any(
            j < 2 or j > 10 or values[j - 1] // 1000 != values[j - 2] // 1000
            for j in abbr
        ):
            raise ValueError("invalid abbreviation " + key)
        return dict(original, sections=values, abbreviated=abbr, rect=rect)
    if paper != "조선신문" or "期米" not in title or record["abbreviated"]:
        raise ValueError(key)
    if original and (
        original["date"] != pub
        or original["rect"] != rect
        or original.get("other")
        or len(original["sections"]) != 10
    ):
        raise ValueError(key)
    item = original or {
        "id": key,
        "date": pub,
        "hash": sha,
        "rect": rect,
        "volume": None,
        "basis": "publication",
        "market": "朝取期米" if "朝取期米" in title else "仁川期米",
        "quality": "machine",
        "sessions": [[None] * 10 for _ in range(3)],
        "ticks": [None] * 3,
        "steps": [0] * 3,
        "raw": ["□"] * 3,
    }
    step = max(j for j, v in enumerate(values, 1) if v)
    item["sections"] = item["sessions"][2] = values
    item["ticks"][2] = values[step - 1]
    item["steps"][2] = step
    item["raw"][2] = f"제{step}절"
    if record["method"] == "review":
        item["quality"] = "draft"
    return item


def read(db):
    def load(name):
        return {
            r["id"]: r for r in json.loads(Path("records", name + ".json").read_bytes())
        }

    bulletins = load("bulletins")
    first = load("first")
    sources = {
        k: (pub, paper, sha, title)
        for k, pub, paper, sha, title in db.execute(
            "select id,pub,paper,hash,title from article join evidence using(id) join scans using(path) where verified=1"
        )
    }
    seen = set()
    with Path("records/morning.csv").open() as f:
        for r in csv.DictReader(f):
            key = r["id"]
            if key in seen:
                raise ValueError(key)
            seen.add(key)
            target = first if key in first else bulletins
            target[key] = merge(r, target.get(key), *sources[key])
    # Compare source issue dates, never the two incompatible chart axes.
    prices = {sources[q["id"]][0]: q["sections"][0] for q in first.values()}
    for q in bulletins.values():
        if "1927" <= q["date"] < "1932" and (
            not q["sections"][0] or prices.get(q["date"]) != q["sections"][0]
        ):
            raise ValueError("uncorroborated opening " + q["id"])
    return list(bulletins.values()), list(first.values())
