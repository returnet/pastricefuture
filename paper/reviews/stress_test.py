"""Run from repository root: .venv/bin/python -m paper.reviews.stress_test"""

import csv
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from paper.reproduce import first, kind, read
from pipeline import contract_estimates as calendar
from pipeline.merge import build, trade_day


def candidate_check(data):
    """Optional. Requires local proposal cache, page metadata and training dependencies."""
    from pipeline import first_quote, market_check

    proposals = json.loads(Path(".cache/keijo-proposals.json").read_bytes())
    scores = json.loads(Path(".cache/markets.json").read_bytes())
    baseline = json.loads(Path("records/bulletins.json").read_bytes())

    def triples(group):
        return sorted((r["id"], r["date"], first(r)) for r in group)

    with patch.object(market_check, "check", return_value=scores):
        original = first_quote.select(proposals, baseline)
        without = first_quote.select(proposals, [])
    assert triples(original) == triples(data["first"])
    return {
        "original": len(original),
        "without": len(without),
        "changed_triples": len(set(triples(original)) ^ set(triples(without))),
    }


def run():
    data = read()
    news = {row[0]: row for row in data["news"]}
    c = {q["date"]: q for q in data["quotes"] if q.get("sessions")}
    k = {news[q["id"]][1]: q for q in data["first"]}
    t = {q["date"]: q for q in k.values()}
    rows = {r["id"]: r for r in data["merged"]}
    assert build(data["quotes"], data["first"], data["news"]) == data["merged"]
    pairs = sorted(c.keys() & k.keys())
    # Replicate C(d) vs T(d) and P(d), then use T(d-1) as a stronger control.
    common = [
        d
        for d in pairs
        if d in t and all(first(q) is not None for q in (c[d], k[d], t[d]))
    ]
    old = {q["id"]: q for q in json.loads(Path("records/bulletins.json").read_bytes())}
    with open("records/first-review.csv") as f:
        reviewed = {r["id"]: int(r["label"]) * 10 for r in csv.DictReader(f)}

    def compare(group):
        return {
            "n": len(group),
            "display": sum(first(c[d]) == first(t[d]) for d in group),
            "issue": sum(first(c[d]) == first(k[d]) for d in group),
        }

    earlier = [
        d
        for d in common
        if c[d]["id"] in old
        and first(old[c[d]["id"]]) == first(c[d])
        and all(reviewed.get(q["id"]) == first(q) for q in (k[d], t[d]))
    ]
    dates = {d: trade_day(c[d], news[c[d]["id"]][4]) for d in pairs}
    headings = Counter()
    for d in pairs:
        status = (
            "missing"
            if dates[d] is None
            else "same"
            if dates[d] == k[d]["date"]
            else "different"
        )
        # Compare dates before any price-based rejection by merge.combine.
        headings[status] += 1
    prior = {d: (date.fromisoformat(d) - timedelta(days=1)).isoformat() for d in pairs}
    joint = [
        d
        for d in pairs
        if prior[d] in t
        and all(first(q) is not None for q in (c[d], k[d], t[prior[d]]))
    ]
    different = [d for d in joint if k[d]["id"] != t[prior[d]]["id"]]
    result = {
        "common": compare(common),
        "earlier": compare(earlier),
        "headings": headings,
        "lag_control": {
            "n": len(joint),
            "different_records": different,
            "lag_matches": sum(first(c[d]) == first(t[prior[d]]) for d in joint),
            "issue_matches": sum(first(c[d]) == first(k[d]) for d in joint),
        },
        "rules": {},
    }
    assert len(pairs) == 1708 and len(common) == 1299
    result["exceptions"] = [
        {
            "issue": d,
            "keijo": k[d]["date"],
            "chosen": dates[d],
            "keijo_id": k[d]["id"],
            "chosen_id": c[d]["id"],
            "first_same": first(k[d]) == first(c[d]),
            "sunday": date.fromisoformat(k[d]["date"]).weekday() == 6,
        }
        for d in pairs
        if dates[d] not in (None, k[d]["date"]) or prior[d] != k[d]["date"]
    ]
    result["lag_control"]["two_day"] = sum(prior[d] != k[d]["date"] for d in pairs)
    result["lag_control"]["two_day_readable"] = sum(
        prior[d] != k[d]["date"] and first(c[d]) is not None for d in pairs
    )
    result["flag"] = {
        str(flag): compare([d for d in common if k[d]["comparison"] == flag])
        for flag in (False, True)
    }
    result["contracts_with_month"] = sum(bool(r["month"]) for r in data["contracts"])

    # A digit difference can flag a source for inspection, not diagnose its cause.
    def one_edit(x, y):
        a, b = sorted([str(x), str(y)], key=len)
        if len(a) == len(b):
            return sum(i != j for i, j in zip(a, b)) == 1
        return any(a == b[:i] + b[i + 1 :] for i in range(len(b)))

    volumes = [
        (c[d]["volume"], k[d]["volume"])
        for d in pairs
        if len(k[d]["sections"]) == 10
        and None not in k[d]["sections"]
        and k[d]["sections"] == c[d]["sections"]
        and None not in (c[d]["volume"], k[d]["volume"])
        and c[d]["volume"] != k[d]["volume"]
    ]
    result["volume"] = {
        "disputed": len(volumes),
        "one_edit": sum(one_edit(a, b) for a, b in volumes),
    }
    changes = {}
    with open("paper/results/audit.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["status"] == "different":
                changes.setdefault(r["pub"], []).append(
                    int(r["reread_jeon"]) - int(r["release_jeon"])
                )
    result["paired_reread_jeon"] = {d: v for d, v in changes.items() if len(v) == 2}
    result["neighbor_checks"] = {}
    for shift in (-1, 1):
        neighbors = [
            (first(c[d]), first(t[next_day]))
            for d in pairs
            if rows[k[d]["id"]]["match"] == "aligned" and first(c[d]) is not None
            for next_day in [
                (date.fromisoformat(k[d]["date"]) + timedelta(days=shift)).isoformat()
            ]
            if next_day in t and first(t[next_day]) is not None
        ]
        result["neighbor_checks"][str(shift)] = {
            "n": len(neighbors),
            "same": sum(a == b for a, b in neighbors),
        }
    for name, ratio in (("no_disagreement", None), ("3_to_1", 3), ("2_to_1", 2)):
        count = Counter()
        for d in pairs:
            a, b = k[d], c[d]
            left = a["sections"] + [None] * (10 - len(a["sections"]))
            vals = list(zip(left, b["sections"], strict=True))
            same = [i for i, (x, y) in enumerate(vals) if x is not None and x == y]
            diff = [
                i
                for i, (x, y) in enumerate(vals)
                if x is not None and y is not None and x != y
            ]
            allow = (
                dates[d] in (None, a["date"])
                and 0 not in diff
                and (len(same) >= 2 or same == [0])
                and (not diff or (ratio and len(same) >= ratio * len(diff)))
            )
            if ratio == 3:
                assert bool(allow) == (rows[a["id"]]["match"] in ("aligned", "opening"))
            if not allow:
                continue
            merged = [
                None if i in diff else x if x is not None else y
                for i, (x, y) in enumerate(vals)
            ]
            if ratio == 3:
                assert merged == rows[a["id"]]["sections"]
            count["linked"] += 1
            count["added"] += sum(x is None and y is not None for x, y in vals)
            count["removed"] += len(diff)
            gain = kind(a) == "point" and kind({"sections": merged}) != "point"
            count["new_candles"] += gain
            tight = dates[d] == a["date"] and len(same) >= 2 and not diff
            count["dated_multiple_clean"] += tight
            count["dated_multiple_clean_gain"] += tight and gain
        result["rules"][name] = count

    # Hide each confirmed month-kind in turn. Other proofs, trading sessions,
    # calendar rules fitted to the historical corpus and exclusions stay fixed.
    contracts = data["contracts"]
    quotes = data["quotes"] + data["first"]
    args = quotes, data["news"], data["events"]
    assert calendar.estimate(contracts, *args) == data["estimates"]
    observed = calendar.sessions(quotes, data["news"])
    tests = {"listing": Counter(), "expiry": Counter()}
    misses = []
    with patch.object(calendar, "sessions", return_value=observed):
        for i, r in enumerate(contracts):
            kind_ = r["kind"]
            target = r["date"]
            guesses = [
                v["date"]
                for v in calendar.estimate(contracts[:i] + contracts[i + 1 :], *args)
                if v["kind"] == kind_ and v["date"][:7] == target[:7]
            ]
            assert len(guesses) <= 1
            status = (
                "withheld"
                if not guesses
                else "exact"
                if guesses[0] == target
                else "miss"
            )
            tests[kind_][status] += 1
            if status == "miss":
                misses.append([kind_, target, guesses[0]])
    result.update(calendar=tests, misses=misses)
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates", action="store_true")
    args = parser.parse_args()
    report = candidate_check(read()) if args.candidates else run()
    print(json.dumps(report, indent=2, sort_keys=True))
