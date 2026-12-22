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
    set_column(item, 2, values)
    if record["method"] == "review":
        item["quality"] = "draft"
    return item


def set_column(item, k, values):
    step = max(j for j, v in enumerate(values, 1) if v)
    item["sessions"][k] = values
    if k == 2:
        item["sections"] = values
    item["ticks"][k] = values[step - 1]
    item["steps"][k] = step
    item["raw"][k] = f"제{step}절"


def add_delivery(record, item):
    if (record["id"], record["pub"], record["hash"]) != (
        item["id"],
        item["date"],
        item["hash"],
    ) or item.get("basis") != "publication":
        raise ValueError("wrong issue for delivery prices")
    for k, field in enumerate(("near", "middle")):
        if not record[field]:
            continue
        col = item["sessions"][k].copy()
        for j, (previous, raw) in enumerate(
            zip(col, record[field].split(), strict=True)
        ):
            if raw == "-":
                continue
            if previous is not None or not 1000 <= int(raw) < 10000:
                raise ValueError("invalid delivery addition " + item["id"])
            col[j] = int(raw) * 10
        set_column(item, k, col)


def extend(q, r, source):
    """Attach vetted extra cells without replacing data or changing the time axis."""
    pub, paper, sha, _ = source
    key = r["id"]
    rect = list(map(int, r["rect"].split()))
    if (q["id"], q["hash"], pub, sha) != (key, r["hash"], r["pub"], r["hash"]):
        raise ValueError("wrong evidence " + key)
    k = ("near", "middle", "far").index(r["contract"])
    keijo = paper == "경성일보"
    if keijo:
        if (
            k != 2
            or q["basis"] != "first"
            or len(q["sections"]) != 1
            or q["date"] > pub
            or rect[1:] != q["rect"][1:]
            or not 0 <= rect[0] <= q["rect"][0]
        ):
            raise ValueError("invalid Keijo extension " + key)
        values = [*q["sections"]] + [None] * 9
    elif (
        paper == "조선신문"
        and q.get("sessions")
        and q["date"] == pub
        and rect == q["rect"]
    ):
        values = q["sessions"][k].copy()
    else:
        raise ValueError("invalid issue extension " + key)
    added = set()
    for i, (v, raw) in enumerate(zip(values, r["jeon"].split(), strict=True)):
        if raw == "-":
            continue
        if v is not None or not 1000 <= int(raw) <= 9999:
            raise ValueError("overwritten cell " + key)
        values[i] = int(raw) * 10
        added.add(i + 1)
    short, review, paired = [
        set(map(int, r[name].split())) for name in ("abbreviated", "review", "paired")
    ]
    if (
        not added
        or not (short | review | paired) <= added
        or review & paired
        or (short and not keijo)
    ):
        raise ValueError("invalid cell metadata " + key)
    if keijo:
        unit = values[0] // 1000
        for i, value in enumerate(values, 1):
            if value is None:
                continue
            if i in short and value // 1000 != unit:
                raise ValueError("wrong repeated unit " + key)
            unit = value // 1000
        q.update(rect=rect, sections=values, abbreviated=sorted(short))
    else:
        set_column(q, k, values)
    q.setdefault("recovered", {})[str(k)] = sorted(added)
    if review:
        q.setdefault("checked", {})[str(k)] = sorted(review)


def apply_extensions(bulletins, first, sources):
    seen = set()
    with Path("records/section-recovery.csv").open() as f:
        for row in csv.DictReader(f):
            key = row["id"]
            pair = (key, row["contract"])
            if pair in seen:
                raise ValueError("duplicate extension " + key)
            seen.add(pair)
            q = first[key] if key in first else bulletins[key]
            extend(q, row, sources[key])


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
    with Path("records/delivery.csv").open() as f:
        for record in csv.DictReader(f):
            add_delivery(record, bulletins[record["id"]])
    apply_extensions(bulletins, first, sources)
    # Compare source issue dates, never the two incompatible chart axes.
    prices = {sources[q["id"]][0]: q["sections"][0] for q in first.values()}
    for q in bulletins.values():
        if not "1927" <= q["date"] < "1932":
            continue
        left, right = q["sections"][0], prices.get(q["date"])
        # Preserve distinct printed figures. The date projection will hold the pair.
        if (q["id"], q["date"], left, right) in {
            ("CNTS-00099131040", "1927-07-28", 30790, 30970),
            ("CNTS-00099142089", "1927-09-06", 25890, 25690),
            ("CNTS-00099185667", "1928-02-17", 27580, 27560),
        }:
            continue
        if not left or left != right:
            raise ValueError("uncorroborated opening " + q["id"])
    return list(bulletins.values()), list(first.values())
