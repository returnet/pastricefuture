"""Publish directly quoted prices separately from derived section candles."""

import csv
from datetime import date
from pathlib import Path


def restore(row, sources):
    key = row["id"]
    pub, paper, sha = sources[key]
    d = row["day"]
    kind = row["kind"]
    if kind not in ("table", "reopen", "dispatch", "issue"):
        raise ValueError(key)
    if (row["pub"], row["hash"]) != (pub, sha):
        raise ValueError("mismatched evidence " + key)
    if kind == "issue":
        if d != pub or paper != "조선신문":
            raise ValueError(key)
    elif (
        paper != "매일신보"
        or not 0 <= (date.fromisoformat(pub) - date.fromisoformat(d)).days <= 7
    ):
        raise ValueError(key)
    if "1919-03-20" <= d < "1919-06-02":
        raise ValueError("suspended " + key)
    fields = [row[k] for k in ("open", "high", "low", "close")]
    quoted = [int(v) * 10 if v else None for v in fields]
    o, h, l, c = quoted
    if any(v is not None and v <= 0 for v in quoted) or not o:
        raise ValueError("invalid price " + key)
    if kind in ("table", "reopen"):
        # 1921-09-01: the printed high 二〇·一五 is below the low.
        if (
            key == "CNTS-00094137920"
            and sha
            == "462c17c625514e072a15ef6ab9fb9565a04c44da2a5b3a4b25e419be274487c3"
        ):
            if quoted != [29520, None, 29300, 29750]:
                raise ValueError("changed inconsistent high " + key)
        elif None in quoted or not l <= min(o, c) <= max(o, c) <= h:
            raise ValueError("inconsistent OHLC " + key)
    elif any(quoted[1:]):
        raise ValueError("unexpected extra prices " + key)
    if row["quality"] == "machine" and (kind != "table" or float(row["score"]) < 0.75):
        raise ValueError(key)
    return {
        "id": key,
        "date": d,
        "hash": sha,
        "rect": list(map(int, row["rect"].split())),
        "quality": row["quality"],
        "volume": None,
        "basis": "publication" if kind == "issue" else "reported",
        "market": "仁川期米",
        "kind": kind,
        "reported": quoted,
        "ticks": [None] * 3,
        "raw": [""] * 3,
        "sections": [],
    }


def load(db):
    src = {
        key: (pub, paper, sha)
        for key, pub, paper, sha in db.execute(
            "select id,pub,paper,hash from article join evidence using(id) join scans using(path) where verified=1"
        )
    }
    with Path("records/restored.csv").open() as stream:
        return [restore(row, src) for row in csv.DictReader(stream)]
