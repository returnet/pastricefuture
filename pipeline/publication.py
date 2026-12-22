"""Assemble a separate publication-date series. Do not infer a trade day from issue dates."""

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from pipeline.catalog import dump
from pipeline.export import rows


def extract(r):
    # Keep different exchanges apart even if their prices follow the same trend.
    if (
        r["score"] < 0.43
        or abs(r["slope"]) > 1.7
        or not re.search(r"仁川期米|朝取期米", r["title"])
        or "俵合" in r["title"]
    ):
        return
    if "parts" not in r and (
        r["rect"][2] - r["rect"][0] > 1700 or r["rect"][3] - r["rect"][1] > 810
    ):
        return
    if r["x"] < r["pitch"] * (r["n"] - 0.5) or r["y"] > r["step"] * 1.72:
        return
    values = []
    for series in r["values"]:
        values.append([v[0] if v and v[1] >= 0.95 and v[2] else None for v in series])
    if sum(v is not None for v in values[2]) < 3:
        return
    for vs in values:
        if "parts" in r:
            boundary = r["parts"][0][2] - r["parts"][0][0]
            for j in range(len(vs)):
                if r["x"] - j * r["pitch"] < boundary + r["pitch"] * 0.43:
                    vs[j] = None
        nonempty = list(filter(None, vs))
        if not nonempty:
            continue
        mid = median(nonempty)
        for i, v in enumerate(vs):
            if v and (len(nonempty) < 2 or abs(v - mid) > mid * 0.045):
                vs[i] = None
    return values


def output(folder):
    data = []
    for f in sorted(folder.glob("*.json")):
        r = json.loads(f.read_text())
        values = extract(r)
        if values and sum(v is not None for v in values[2]) >= 3:
            data.append(dict(r, values=values))
    data.sort(key=lambda r: r["pub"])
    res = []
    import datetime as dt

    comparisons = defaultdict(list)
    for row in rows("records/comparison.csv"):
        comparisons[row["source"]].append(row)
    for i, r in enumerate(data):
        key = r["id"]
        day = r["pub"]
        if (i and data[i - 1]["pub"] == day) or (
            i + 1 < len(data) and data[i + 1]["pub"] == day
        ):
            continue
        sections = r["values"]
        center = median(filter(None, sections[2]))
        around = [
            median(filter(None, o["values"][2]))
            for o in data[max(0, i - 4) : i + 5]
            if o["pub"] != day
            and abs((dt.date.fromisoformat(day) - dt.date.fromisoformat(o["pub"])).days)
            <= 12
        ]
        if len(around) < 2 or abs(center - median(around)) > 0.12 * median(around):
            continue
        for vs in sections[:2]:
            if any(v and abs(v - center) > 0.28 * center for v in vs):
                vs[:] = [None] * len(vs)
        # Do not make a last-reading observation look like a closing price.
        steps = [max([j + 1 for j, v in enumerate(vs) if v] + [0]) for vs in sections]
        values = [vs[n - 1] if n else None for vs, n in zip(sections, steps)]
        item = {
            "id": key,
            "date": day,
            "hash": r["hash"],
            "rect": r["rect"],
            "sessions": sections,
            "sections": sections[2],
            "ticks": values,
            "steps": steps,
            "quality": "machine",
            "volume": None,
            "raw": [f"제{j}절" if j else "□" for j in steps],
            "basis": "publication",
            "market": "朝取期米" if "朝取期米" in r["title"] else "仁川期米",
        }
        if "parts" in r:
            item["parts"] = r["parts"]
        for row in comparisons[key]:
            if row["issue"] != day:
                raise ValueError(f"comparison issue mismatch: {key}")
            j = ["당한", "중한", "선한"].index(row["contract"])
            manual = list(map(int, row["ticks"].split()))
            if len(manual) != len(sections[j]):
                raise ValueError(key)
            sections[j][:] = manual
            item["steps"][j] = len(manual)
            item["ticks"][j] = manual[-1]
            item["raw"][j] = "제" + str(len(manual)) + "절"
            item.update(trade=row["trade"], other=row["other"])
        res.append(item)
    print(
        len(res),
        "issues",
        sum(sum(bool(v) for col in q["sessions"] for v in col) for q in res),
        "fields",
        sum(None not in q["sections"] for q in res),
        "full",
    )
    print(Counter(x["date"][:4] for x in res))
    return res


if __name__ == "__main__":
    data = output(Path(".cache/refined"))
    Path(".cache/bulletin.json").write_bytes(dump(data))
