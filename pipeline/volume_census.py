"""Finish the finite frame when both random-sample bounds exceed the target."""

import json
from collections import Counter
from dataclasses import replace
from random import Random

from pipeline.accuracy import OUT, ledger
from pipeline.volume_audit import counts, evaluate, number, population, save_report
from pipeline.volume_loop import (
    RECORDS,
    combine,
    export_comparison,
    prepare,
    register,
    residuals,
)


def waves():
    fixed, first, rest, keys = prepare()
    report, second = evaluate(
        rest, list(ledger(RECORDS / "volume-random-2.csv")), keys=keys
    )
    bound = combine(
        len(fixed),
        len(first),
        residuals(first, fixed),
        len(second),
        len(second) - report["agree"],
    )
    if bound["pass_adjusted"]:
        raise ValueError("Census not scheduled")
    seen = set(keys)
    tail = {k: v for k, v in rest.items() if k not in seen}
    third_report, third = evaluate(
        tail, list(ledger(RECORDS / "volume-random-3.csv")), keys=list(tail)
    )
    save_report("volume-random-3", third_report, third)
    groups = [first, second, third]
    if Counter(r["id"] for g in groups for r in g) != Counter(fixed.keys()):
        raise ValueError("Sample split does not cover every article exactly once")
    return fixed, groups


def confirmation_order(rows, phase):
    unknown = [r["id"] for r in rows if r["outcome"] != "same"]
    controls = [r["id"] for r in rows if r["outcome"] == "same"]
    Random(491454 + phase).shuffle(controls)
    unknown += controls[:60]
    Random(818934 + phase).shuffle(unknown)
    return unknown


def confirm(groups):
    checked = {}
    for wave in [2, 3]:
        ids = confirmation_order(groups[wave - 1], wave)
        entries = list(ledger(RECORDS / f"volume-check-{wave}.csv"))
        if [(r["id"], r["no"]) for r in entries] != [
            (k, str(j)) for j, k in enumerate(ids, 1)
        ]:
            raise ValueError("Unexpected confirmation selection")
        checked.update({r["id"]: number(r["reading"]) for r in entries})
    return checked


def apply_review(fixed, groups, edits):
    refs = {r["id"]: r for g in groups[1:] for r in g}
    checks = confirm(groups)
    result = fixed.copy()
    for entry in edits:
        k = entry["id"]
        val = number(entry["after"])
        c = fixed[k]
        r = refs[k]
        if (
            result[k] != c
            or not val
            or not entry["note"]
            or r["outcome"] != "different"
            or entry["hash"] != c.sha
            or entry["pub"] != c.pub
            or entry["before"] != str(c.value)
            or val != r["reference"]
            or val != checks[k]
            or sum(r[t] == str(val) for t in "abcd") < 3
        ):
            raise ValueError("Unconfirmed correction " + k)
        result[k] = replace(c, value=val, method="volume_census")
    return result


def census_counts(frame, rows):
    results = []
    for r in rows:
        value = frame[r["id"]].value
        code = (
            "unresolved"
            if value is None or r["reference"] is None
            else "same"
            if value == r["reference"]
            else "different"
        )
        results.append({"outcome": code})
    return counts(results, len(results))


def run():
    fixed, groups = waves()
    edits = list(ledger(RECORDS / "turnover-followup.csv"))
    final = apply_review(fixed, groups, edits)
    all_rows = [r for group in groups for r in group]
    start = population()
    published = {
        k: replace(c, value=c.original)
        for k, c in start.items()
        if c.method != "reread_gap"
    }
    stat = {
        "published_with_explicit_holds": census_counts(
            published, [r for r in all_rows if r["id"] in published]
        ),
        "comparison": census_counts(start, all_rows),
        "frozen_before_round_2": census_counts(fixed, all_rows),
        "after_review": census_counts(final, all_rows),
        "before_review_by_wave": [census_counts(fixed, group) for group in groups],
        "after_review_by_wave": [census_counts(final, group) for group in groups],
        "papers": {
            name: census_counts(final, [r for r in all_rows if r["paper"] == name])
            for name in sorted({c.paper for c in final.values()})
        },
        "post_check_edits": len(edits),
        "unique_changed": sum(c.value != start[k].value for k, c in final.items()),
        "original_holds": sum(c.value is None for c in start.values()),
        "verification": "fixed masked reference, including abstentions",
    }
    stat["comparison_sha256"] = export_comparison(final)["sha256"]
    notes = {r["id"]: r["note"] for r in ledger(RECORDS / "turnover-corrections.csv")}
    for e in edits:
        k = e["id"]
        notes[k] = (notes.get(k, "") + " " + e["note"]).strip()
    register(final, groups, notes)
    (OUT / "volume-census.json").write_text(
        json.dumps(stat, indent=2, ensure_ascii=False) + "\n"
    )
    return stat


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, ensure_ascii=False))
