"""Keep all readings and corrections separate from the frozen web edition."""

import csv
import hashlib
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path
from random import Random

from pipeline.accuracy import OUT, correct_after_audit, export, ledger, revised
from pipeline.accuracy_audit import upper
from pipeline.volume_audit import SIZE, draw, evaluate, number, population, save_report

SECOND = 1680
PATCH = "55fcc564a668c9615f3d5eb630a7dea6d8c5cad473a32c5ec54810c042f2cad5"
RECORDS = Path("records")


def validate_checks(first):
    """Independently read all discrepancies plus a shuffled control set."""
    targets = [r["id"] for r in first if r["outcome"] != "same"]
    controls = [r["id"] for r in first if r["outcome"] == "same"]
    Random(771128).shuffle(controls)
    keys = targets + controls[:60]
    Random(811974).shuffle(keys)
    checks = list(ledger(RECORDS / "volume-check.csv"))
    if [(row["no"], row["id"]) for row in checks] != [
        (str(i), k) for i, k in enumerate(keys, 1)
    ]:
        raise ValueError("Unexpected follow-up selection")
    return {r["id"]: number(r["reading"]) for r in checks}


def fixed_frame(frame, first):
    path = RECORDS / "turnover-corrections.csv"
    if hashlib.sha256(path.read_bytes()).hexdigest() != PATCH:
        raise ValueError("Candidate volumes changed after freeze")
    controls = validate_checks(first)
    audit = {r["id"]: r for r in first}
    dev = list(ledger(RECORDS / "volume-development.csv"))
    rest = {r["id"]: r for r in dev}
    if len(rest) != len(dev) or set(rest) != set(frame) - set(audit):
        raise ValueError("Invalid development partition")
    result = dict(frame)
    changed = set()
    for r in ledger(path):
        i = r["id"]
        c = frame[i]
        z = number(r["after"])
        if (
            i in changed
            or not z
            or c.value == z
            or not r["note"]
            or (c.pub, c.sha, str(c.value or ""), z)
            != (r["pub"], r["hash"], r["before"], number(r["crop"]))
        ):
            raise ValueError("Invalid changed source " + i)
        if i in audit:
            a = audit[i]
            if (
                r["method"] != "confirmed"
                or a["outcome"] != "different"
                or z != a["reference"]
                or z != controls[i]
                or z != number(r["context"])
                or sum(a[key] == str(z) for key in "abcd") < 3
            ):
                raise ValueError("Failed confirmation " + i)
        else:
            e = rest[i]
            if (
                e["reading"] != r["crop"]
                or e["check"] != r["context"]
                or (r["method"] != "screen" and number(e["check"]) != z)
            ):
                raise ValueError("Mismatched source review " + i)
        changed.add(i)
        result[i] = replace(c, value=z, method="volume_" + r["method"])
    for i, r in rest.items():
        if (r["before"], r["frozen"]) != (
            str(frame[i].value or ""),
            str(result[i].value or ""),
        ):
            raise ValueError("Development review disagrees with frozen snapshot " + i)
    return result


def residuals(first, frozen):
    return sum(
        r["reference"] is None
        or frozen[r["id"]].value is None
        or frozen[r["id"]].value != r["reference"]
        for r in first
    )


def combine(total, known, residual, sample, fail):
    """One enumerated domain and a uniform sample of its complement."""
    other = total - known
    if not (0 <= residual <= known and 0 < sample <= other and 0 <= fail <= sample):
        raise ValueError("Invalid audit domains")
    bound95 = upper(other, sample, fail, 0.05)
    bound975 = upper(other, sample, fail, 0.025)
    return {
        "population": total,
        "enumerated": known,
        "residual": residual,
        "remaining_population": other,
        "sample": sample,
        "failures": fail,
        "estimate": (residual + other * fail / sample) / total,
        "upper95": (residual + bound95) / total,
        "upper975": (residual + bound975) / total,
        "pass_adjusted": (residual + bound975) * 20 < total,
    }


def prepare():
    frame = population()
    keys = draw(frame)
    first_report, first = evaluate(frame, list(ledger(RECORDS / "volume-random.csv")))
    if first_report["pass_adjusted"]:
        raise ValueError("Second audit not scheduled")
    fixed = fixed_frame(frame, first)
    rest = {k: fixed[k] for k in keys[SIZE:]}
    return fixed, first, rest, keys[SIZE : SIZE + SECOND]


def export_comparison(fixed):
    cells = correct_after_audit(revised())
    for c in fixed.values():
        cells[c.identity] = c
    return export(cells)


def register(fixed, groups, notes):
    """Join original, staged and final readings without relabelling old audits."""
    frame = population()
    data = []
    numbers = {r["id"]: (j, r) for j, group in enumerate(groups, 1) for r in group}
    if len(numbers) != sum(map(len, groups)):
        raise ValueError("Duplicate audit ID")
    for i in sorted(frame, key=lambda i: (frame[i].pub, frame[i].paper)):
        c = frame[i]
        j, r = numbers.get(i, ("", {}))
        data.append(
            {
                "id": i,
                "pub": c.pub,
                "paper": c.paper,
                "round": j,
                "public": c.original,
                "before": c.value,
                "locked": r.get("comparison"),
                "reference": r.get("reference"),
                "final": fixed[i].value,
                "outcome": r.get("outcome", ""),
                "a": r.get("a", ""),
                "b": r.get("b", ""),
                "c": r.get("c", ""),
                "d": r.get("d", ""),
                "note": notes.get(i, ""),
                "sha256": c.sha,
                "rect": c.rect,
                "url": "https://www.nl.go.kr/newspaper/detail.do?content_id=" + i,
            }
        )
    with (OUT / "volume-register.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def run():
    fixed, first, rest, keys = prepare()
    report, second = evaluate(
        rest, list(ledger(RECORDS / "volume-random-2.csv")), keys=keys
    )
    residual = residuals(first, fixed)
    fail = report["n"] - report["agree"]
    overall = combine(len(fixed), len(first), residual, report["n"], fail)
    overall["uncorrected_first_sensitivity"] = combine(
        len(fixed),
        len(first),
        sum(r["outcome"] != "same" for r in first),
        report["n"],
        fail,
    )
    overall["revision_methods"] = Counter(
        r["method"] for r in ledger(RECORDS / "turnover-corrections.csv")
    )
    overall["patch_sha256"] = PATCH
    report["patch_sha256"] = PATCH
    summary = export_comparison(fixed)
    overall["comparison_sha256"] = summary["sha256"]
    save_report("volume-random-2", report, second)
    (OUT / "volume-loop.json").write_text(json.dumps(overall, indent=2) + "\n")
    register(
        fixed,
        [first, second],
        {r["id"]: r["note"] for r in ledger(RECORDS / "turnover-corrections.csv")},
    )
    return overall


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
