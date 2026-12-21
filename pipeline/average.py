"""Early Maeil Sinbo tables print five average prices as four-digit fixed point."""

import json
from datetime import date, timedelta
from pathlib import Path

from pipeline.catalog import dump


def average():
    output = []
    for line in Path("records/average.txt").read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        key, day, *fields = line.split()
        f = Path(".cache/regions/CNTS-000940" + key + "-2.json")
        r = json.loads(f.read_text())
        pub = date.fromisoformat(r["pub"])
        days = [pub - timedelta(days=n) for n in range(8)]
        observed = next(d for d in days if d.day == int(day))
        if not r["found"] or len(fields) != 5:
            raise ValueError(key)
        sections = [None if n == "?" else int(n) * 10 for n in fields]
        x = r["x"] + r["rect"][0]
        y = r["y"] + r["rect"][1]
        rect = [
            max(0, x - 110),
            max(0, y - 215),
            min(r["width"], x + 540),
            min(r["height"], y + 300),
        ]
        output.append(
            {
                "id": r["id"],
                "date": str(observed),
                "hash": r["hash"],
                "rect": rect,
                "quality": "draft",
                "basis": "average",
                "raw": ["", "", ""],
                "ticks": [None] * 3,
                "volume": None,
                "sections": sections,
            }
        )
    if len({q["date"] for q in output}) != len(output):
        raise ValueError("duplicate dates")
    return output


if __name__ == "__main__":
    a = average()
    print(len(a), a[0]["date"], a[-1]["date"])
    Path(".cache/averages.json").write_bytes(dump(a))
