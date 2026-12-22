"""Curated events dated by occurrence, paired with same-day newspaper metadata."""

import json
import re
from datetime import date
from pathlib import Path


def read(prices, path=Path("records/independence.json")):
    days = [q["date"] for q in prices]
    first, last = min(days), max(days)
    rows = json.loads(path.read_text(encoding="utf-8"))
    seen = set()
    for row in rows:
        day = row["date"]
        article = row["article"]
        key = day, row["title"]
        if (
            day != date.fromisoformat(day).isoformat()
            or not first <= day <= last
            or day != article["pub"]
            or key in seen
            or not row["url"].startswith("https://")
            or not re.fullmatch(r"CNTS-\d{11}", article["id"])
            or not all(
                row[k].strip()
                for k in ("title", "category", "place", "summary", "source")
            )
            or not all(article[k].strip() for k in ("paper", "position", "headline"))
        ):
            raise ValueError(key)
        seen.add(key)
    return sorted(rows, key=lambda r: r["date"])
