"""Publish the first visible 先限 field only, on its own dated track."""

import json
from collections import Counter
from datetime import date
from pathlib import Path
from statistics import median

from pipeline.catalog import dump
from pipeline.export import rows


def select(proposals, reference):
    manual = {r["id"]: r["label"] for r in rows("records/keijo-seeds.csv")}
    trusted = sorted(
        [
            r
            for r in proposals
            if r["confidence"] >= 0.965
            and r["match"][2] >= 0.44
            and r["match"][1] >= 0.51
        ],
        key=lambda r: r["date"],
    )
    from pipeline.keijo_digits import as_day
    from pipeline.market_check import acceptable, check

    scores = check()
    trusted = [r for r in trusted if acceptable(r["pub"], scores.get(r["id"], 0))]

    read = {r["id"]: r for r in trusted}
    for row in rows("records/first-review.csv"):
        r = json.loads(Path(".cache/keijo", row["id"] + ".json").read_text())
        if r["pub"] != row["pub"]:
            raise ValueError(row["id"])
        day = as_day(r["pub"], r["title"])
        if not day or not acceptable(r["pub"], scores.get(r["id"], 0)):
            continue
        manual[r["id"]] = row["label"]
        read[r["id"]] = dict(r, date=day, code=row["label"], manual=True)
    trusted = sorted(read.values(), key=lambda r: r["date"])
    seen = Counter(r["date"] for r in trusted)
    other = {r["date"]: r["sections"][0] for r in reference if r["sections"][0]}
    accepted = []
    for i, r in enumerate(trusted):
        day = r["date"]
        if seen[day] != 1 or day >= "1939-11-07":
            continue
        val = int(r["code"]) * 10
        if r["id"] in manual and r["code"] != manual[r["id"]]:
            continue
        # Exact agreement with a second paper, or at least two nearby dated quotes.
        match = other.get(r["pub"]) == val
        peers = [
            int(q["code"]) * 10
            for q in trusted[max(0, i - 6) : i + 7]
            if q["date"] != day
            and abs((date.fromisoformat(day) - date.fromisoformat(q["date"])).days)
            <= 16
        ]
        if (
            r["id"] not in manual
            and not match
            and (len(peers) < 2 or abs(val - median(peers)) > median(peers) * 0.09)
        ):
            continue
        accepted.append(
            {
                "id": r["id"],
                "date": day,
                "hash": r["hash"],
                "rect": r["rect"],
                "basis": "first",
                "market": "仁川期米" if day < "1932-01-11" else "朝取仁川",
                "raw": ["", "", r["code"][:2] + "·" + r["code"][2:]],
                "sections": [val],
                "ticks": [None, None, val],
                "volume": None,
                "quality": "draft" if r.get("manual") else "machine",
                "comparison": match,
            }
        )
    return accepted


if __name__ == "__main__":
    selected = select(
        json.loads(Path(".cache/keijo-proposals.json").read_text()),
        json.loads(Path("records/bulletins.json").read_text()),
    )
    print(
        "first field",
        len(selected),
        "same publication matches",
        sum(r["comparison"] for r in selected),
    )
    Path(".cache/first.json").write_bytes(dump(selected))
