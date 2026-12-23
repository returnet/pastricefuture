"""Additional masked disambiguation. Never update the primary verification."""

import json
from collections import Counter
from random import Random

from pipeline.accuracy import OUT, ledger
from pipeline.volume_audit import counts, number, save_report
from pipeline.volume_loop import RECORDS


def selection(rows):
    unresolved = [r["id"] for r in rows if not r["reference"]]
    others = [r["id"] for r in rows if r["reference"]]
    rng = Random(19390719)
    keys = unresolved + rng.sample(others, 120)
    rng.shuffle(keys)
    other = keys.copy()
    Random(19210602).shuffle(other)
    return keys, other


def resolve(row, x, y):
    previous = int(row["reference"]) if row["reference"] else None
    if x is None or x != y:
        return previous
    if previous is not None:
        return previous if previous == x else None
    support = sum(row[k] == str(x) for k in "abcd")
    return x if support >= 2 else None


def audit(rows, more):
    keys, other = selection(rows)
    numbers = {k: str(j) for j, k in enumerate(other, 1)}
    if [(r["id"], r["e_no"], r["f_no"]) for r in more] != [
        (k, str(j), numbers[k]) for j, k in enumerate(keys, 1)
    ]:
        raise ValueError("Supplementary reading order changed")
    by = {r["id"]: r for r in more}
    out = []
    detail = Counter()
    for row in rows:
        r = row.copy()
        r["primary"] = row["outcome"]
        r["prior_reference"] = row["reference"]
        r.update(e="", f="")
        if rec := by.get(r["id"]):
            if rec["sha256"] != row["sha256"]:
                raise ValueError("Wrong scan")
            r.update(e=rec["e"], f=rec["f"])
            value = resolve(row, number(r["e"]), number(r["f"]))
            r["reference"] = str(value or "")
            if not r["comparison"] or not value:
                r["outcome"] = "unresolved"
            elif str(value) == r["comparison"]:
                r["outcome"] = "same"
            else:
                r["outcome"] = "different"
            if row["reference"]:
                detail["controls"] += 1
                detail["controls_disputed"] += int(value is None)
            else:
                detail["rechecked"] += 1
                detail["resolved"] += int(value is not None)
                detail["recovered_agreement"] += int(r["outcome"] == "same")
                detail["recovered_difference"] += int(r["outcome"] == "different")
        out.append(r)
    stats = counts(out, len(out))
    stats.update(detail)
    # This is a sensitivity analysis on the same sample, not a new trial.
    stats["posthoc_random"] = counts(
        [r for r in out if r["segment"] == "random"], len(out)
    )
    stats["resolved_but_transcription_missing"] = sum(
        not r["comparison"] and not r["prior_reference"] and bool(r["reference"])
        for r in out
    )
    stats["papers"] = {}
    for name in sorted({r["paper"] for r in out}):
        sub = [r for r in out if r["paper"] == name]
        stats["papers"][name] = counts(sub, len(sub))
    return stats, out


def run():
    rows = list(ledger(OUT / "volume-verified.csv"))
    more = list(ledger(RECORDS / "volume-disputes.csv"))
    stats, result = audit(rows, more)
    save_report("volume-disputes", stats, result)
    return stats


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, ensure_ascii=False))
