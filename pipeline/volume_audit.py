"""Masked, random comparison of newspaper turnovers in the frozen second pass."""

import csv
import json
from collections import Counter
from pathlib import Path
from random import Random

from pipeline.accuracy import OUT, fingerprint, ledger, revised
from pipeline.accuracy_audit import upper

VERSION = "9cc43e36c2b8f67c7ae81d8808de8fd9756e6cc7c0c316b8db6d744de5258105"
SEED = 0x4FD3F3067427791604F2D18669CE771061F0F5D1C9AEDCF1D4FC64CC98442E04
SIZE = 1440
CONTROLS = 120
BASE_URL = "https://www.nl.go.kr/newspaper/detail.do?content_id="


def population():
    cells = revised()
    if fingerprint(cells) != VERSION:
        raise ValueError("Changed second-pass input")
    return {
        c.key: c
        for c in cells.values()
        if c.volume and (c.value is not None or c.method == "pending")
    }


def draw(frame):
    keys = sorted(frame)
    Random(SEED).shuffle(keys)
    return keys


def order_b(keys):
    items = list(keys)
    Random(4229219).shuffle(items)
    return items


def order_d(keys):
    items = list(keys)
    Random(687577).shuffle(items)
    return items


def context_keys(keys, frame, left, right):
    """Never show the routing reason, existing transcription or votes to readers."""
    equal = [
        k
        for k in keys
        if frame[k].value is not None and frame[k].value == left[k] == right[k]
    ]
    rng = Random(682091)
    selected = set(equal) - set(rng.sample(equal, CONTROLS))
    review = [k for k in keys if k not in selected]
    rng.shuffle(review)
    return review


def number(value):
    if value == "?":
        return None
    if not value.isascii() or not value.isdecimal() or not 0 < int(value) < 1_000_000:
        raise ValueError(f"Invalid reading {value!r}")
    return int(value)


def decision(a, b, c, d):
    if c is not None and c == d:
        return c
    tally = Counter(v for v in (a, b, c, d) if v is not None)
    return next((v for v, count in tally.items() if count >= 3), None)


def counts(rows, size):
    n = len(rows)
    miss = sum(row["outcome"] == "different" for row in rows)
    hold = sum(row["outcome"] == "unresolved" for row in rows)
    failures = miss + hold
    return {
        "population": size,
        "n": n,
        "agree": n - failures,
        "different": miss,
        "unresolved": hold,
        "rate": failures / n,
        "upper95": upper(size, n, failures, 0.05) / size,
        "upper975": upper(size, n, failures, 0.025) / size,
    }


def evaluate(frame, rows, *, keys=None):
    if keys is None:
        keys = draw(frame)[:SIZE]
    if not keys or not set(keys) <= frame.keys() or len(set(keys)) != len(keys):
        raise ValueError("Invalid audit IDs")
    if [r["id"] for r in rows] != keys:
        raise ValueError("Unexpected sample order or missing article")
    by = {r["id"]: r for r in rows}
    second = {k: n for n, k in enumerate(order_b(keys), 1)}
    left = {k: number(r["a"]) for k, r in by.items()}
    right = {k: number(r["b"]) for k, r in by.items()}
    review = context_keys(keys, frame, left, right)
    extra = {k: n for n, k in enumerate(review, 1)}
    output = []
    for n, k in enumerate(keys, 1):
        r = by[k]
        cell = frame[k]
        if (r["sha256"], r["a_no"], r["b_no"], r["context_no"]) != (
            cell.sha,
            str(n),
            str(second[k]),
            str(extra.get(k, "")),
        ):
            raise ValueError(f"Wrong page or assignment {k}")
        if k in extra:
            reference = decision(left[k], right[k], number(r["c"]), number(r["d"]))
        else:
            if r["c"] or r["d"]:
                raise ValueError("Unexpected additional readings")
            reference = left[k]
        result = (
            "unresolved"
            if cell.value is None or reference is None
            else "same"
            if reference == cell.value
            else "different"
        )
        output.append(
            dict(
                **r,
                paper=cell.paper,
                publication=cell.pub,
                method=cell.method,
                public=cell.original,
                comparison=cell.value,
                reference=reference,
                outcome=result,
                rect=cell.rect,
                url=BASE_URL + k,
            )
        )
    report = counts(output, len(frame))
    report.update(
        sha256=VERSION,
        seed=f"{SEED:064x}",
        context=len(extra),
        controls=CONTROLS,
        raw_failures=[
            sum(v is None or v != frame[k].value for k, v in z.items())
            for z in (left, right)
        ],
        pass_adjusted=report["upper975"] < 0.05,
    )
    for name, func in (
        ("papers", lambda x: x.paper),
        ("methods", lambda x: x.method),
        ("years", lambda x: x.pub[:4]),
    ):
        sizes = Counter(map(func, frame.values()))
        report[name] = {
            g: counts([r for r in output if func(frame[r["id"]]) == g], s)
            for g, s in sorted(sizes.items())
            if any(func(frame[k]) == g for k in keys)
        }
    return report, output


def save_report(name, report, results):
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=list(results[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(results)
    (OUT / f"{name}.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    )


def export_audit():
    report, results = evaluate(
        population(), list(ledger(Path("records/volume-random.csv")))
    )
    save_report("volume-random", report, results)
    return report


if __name__ == "__main__":
    print(json.dumps(export_audit(), indent=2, ensure_ascii=False))
