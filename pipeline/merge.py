"""Project the original ledgers onto one date axis without changing either source."""

import csv
import re
from collections import Counter
from pathlib import Path

from pipeline.issue_date import as_day

# Dates on the actual Chosen mastheads (right edge of the second crop).
# Retain catalog transcriptions unchanged on the separate publication axis.
HEADINGS = {
    "CNTS-00088410532": ("1926-06-26", "廿五"),
    "CNTS-00088415161": ("1926-07-14", "十三"),
}


def trade_day(q, title):
    if q["id"] in HEADINGS:
        pub, text = HEADINGS[q["id"]]
        if q["date"] != pub:
            raise ValueError("changed heading " + q["id"])
        return as_day(pub, f"期米({text}日)")
    if q.get("trade"):
        return q["trade"]
    match = re.search(r"期米[, ]*\(?([^() ,日]+)日", title)
    return as_day(q["date"], f"期米({match[1]}日)") if match else None


def project(q, day=None):
    row = {key: q[key] for key in ("id", "date", "sections", "volume")}
    if q.get("reported"):
        row["reported"] = q["reported"]
    if day:
        row["date"] = day
    row["axis"] = (
        "publication"
        if q.get("basis") == "publication" and q["date"] == row["date"]
        else "trade"
    )
    return row


def combine(k, c, day, reread=None):
    if (
        k.get("market") not in ("仁川期米", "朝取仁川")
        or c.get("market") not in ("仁川期米", "朝取期米")
        or k["basis"] != "first"
        or c["basis"] != "publication"
        or not c.get("sessions")
        or c["sections"] != c["sessions"][2]
        or len(c["sections"]) != 10
        or len(k["sections"]) not in (1, 10)
    ):
        raise ValueError("market or session mismatch")
    row = project(k)
    row["peer"] = c["id"]
    if day and day != k["date"]:
        row["match"] = "date"
        return row
    left = k["sections"] + [None] * (10 - len(k["sections"]))
    right = c["sections"]
    same = []
    missing = []
    disputed = []
    values = []
    for i, (a, b) in enumerate(zip(left, right, strict=True), 1):
        if a is not None and b is not None:
            if a != b:
                disputed.append(i)
                values.append(None)
                continue
            same.append(i)
        elif b is not None:
            missing.append(i)
        values.append(a if a is not None else b)
    # A single common price is only informative at the labelled opening.
    # Disagreements require three concordant sections per conflicting one.
    if (
        not same
        or 1 in disputed
        or (len(same) == 1 and same != [1])
        or len(same) < 3 * len(disputed)
    ):
        row["match"] = "price"
        return row
    row.update(
        sections=values,
        match="opening" if len(same) == 1 else "aligned",
        added=missing,
        disputed=disputed,
    )
    a, b = k["volume"], c["volume"]
    if a is not None and b is not None and a != b:
        if reread is not None and reread not in (a, b):
            raise ValueError("unsupported turnover")
        row["volume"] = reread
        row["turnover"] = "reread" if reread else "conflict"
    elif a is not None and b is not None:
        row["turnover"] = "both"
    elif b is not None:
        row["volume"] = b
        row["turnover"] = "chosen"
    elif a is not None:
        row["turnover"] = "keijo"
    return row


def build(quotes, first, news, *, reviews=None):
    articles = {a[0]: a for a in news}
    issues = {articles[k["id"]][1]: k for k in first}
    if len(issues) != len(first):
        raise ValueError("ambiguous issue")
    index = {k["date"]: project(k) for k in first}
    if len(index) != len(first):
        raise ValueError("duplicate trade day")
    cutoff = min(index)
    dates = {
        q["id"]: trade_day(q, articles[q["id"]][4])
        for q in quotes
        if q.get("basis") == "publication"
    }
    # A held pair cannot occupy a second date printed in a conflicting heading.
    destinations = Counter(
        day for key, day in dates.items() if day and articles[key][1] not in issues
    )
    if reviews is None:
        with Path("records/merge-volume.csv").open() as f:
            reviews = list(csv.DictReader(f))
    review = {r["chosen"]: r for r in reviews}
    if len(review) != len(reviews):
        raise ValueError("duplicate review")
    for q in quotes:
        key = q["id"]
        pub, paper = articles[key][1:3]
        if q.get("basis") != "publication":
            if paper != "매일신보" or q["date"] >= cutoff:
                raise ValueError("unexpected price series " + key)
            day = q["date"]
        else:
            if (
                paper != "조선신문"
                or pub != q["date"]
                or q.get("market") not in ("仁川期米", "朝取期米")
            ):
                raise ValueError("unexpected issue " + key)
            day = dates[key]
            if pub in issues:
                k = issues[pub]
                if articles[k["id"]][2] != "경성일보":
                    raise ValueError("unexpected trading record")
                reread = None
                if q["volume"] and k["volume"] and q["volume"] != k["volume"]:
                    r = review.pop(key)
                    if (
                        r["pub"],
                        r["keijo"],
                        int(r["chosen_volume"]),
                        int(r["keijo_volume"]),
                    ) != (pub, k["id"], q["volume"], k["volume"]):
                        raise ValueError("stale turnover review " + key)
                    if r["reread"]:
                        reread = int(r["reread"])
                index[k["date"]] = combine(k, q, day, reread)
                continue
            # During overlap an undated, unpaired issue may repeat an existing
            # trading session. It remains available only on the issue-date feed.
            if not day or destinations[day] != 1:
                if pub >= cutoff or pub in destinations or day:
                    continue
                day = pub
        if day in index:
            raise ValueError("date collision " + day)
        index[day] = project(q, day)
    if review:
        raise ValueError("unlinked turnover review")
    return [index[day] for day in sorted(index)]
