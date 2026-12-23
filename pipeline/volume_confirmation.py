"""One prospective random check of the frozen post-census comparison."""

import hashlib
import json
from random import Random

from pipeline.accuracy import correct_after_audit, fingerprint, ledger, revised
from pipeline.volume_audit import counts, evaluate, population, save_report
from pipeline.volume_census import apply_review, waves
from pipeline.volume_loop import RECORDS

SIZE = 1920
SEED = "7f22b48c35c0db76cde294c174b9ce9ba1153c1f47ed47e9a2c9cafee84563dd"
VERSION = "f271c14b36cd0ceb35b5503067dfdc8e1b8d467402059c9bf25eff4825722f24"


def prepare(*, remaining=False):
    fixed, groups = waves()
    final = apply_review(fixed, groups, list(ledger(RECORDS / "turnover-followup.csv")))
    cells = correct_after_audit(revised())
    for c in final.values():
        cells[c.identity] = c
    if fingerprint(cells) != VERSION:
        raise ValueError("Post-census comparison not locked")
    keys = sorted(final)
    Random(int(SEED, 16)).shuffle(keys)
    return final, keys[SIZE:] if remaining else keys[:SIZE]


def describe(stats, rows, size):
    stats.pop("pass_adjusted", None)
    stats.update(seed=SEED, sha256=VERSION, pass_upper95=stats["upper95"] < 0.05)
    stats["controls_disagree"] = sum(
        bool(r["context_no"])
        and r["a"] == r["b"] == str(r["comparison"])
        and r["outcome"] != "same"
        for r in rows
    )
    stats["sampling_fraction"] = len(rows) / size
    # Compare all editions with exactly the same masked readings. Restrict
    # the old public baseline to records already in that frame.
    prior = population()

    def baseline(field):
        check = []
        for row in rows:
            source = prior[row["id"]]
            if field == "original" and source.method == "reread_gap":
                continue
            value = getattr(source, field)
            code = (
                "unresolved"
                if not value or row["reference"] is None
                else "same"
                if value == row["reference"]
                else "different"
            )
            check.append({"outcome": code})
        size = sum(
            field != "original" or c.method != "reread_gap" for c in prior.values()
        )
        return counts(check, size)

    stats["before"] = baseline("value")
    stats["public_with_explicit_holds"] = baseline("original")
    return stats


def run():
    final, keys = prepare()
    raw = RECORDS / "volume-confirmation.csv"
    stats, rows = evaluate(final, list(ledger(raw)), keys=keys)
    stats["ledger_sha256"] = hashlib.sha256(raw.read_bytes()).hexdigest()
    describe(stats, rows, len(final))
    save_report("volume-confirmation", stats, rows)
    return stats


def complete():
    """Count all masked outcomes, keeping the original random result separate."""
    final, sample = prepare()
    _, balance = prepare(remaining=True)
    first = RECORDS / "volume-confirmation.csv"
    rest = RECORDS / "volume-balance.csv"
    _, a = evaluate(final, list(ledger(first)), keys=sample)
    _, b = evaluate({k: final[k] for k in balance}, list(ledger(rest)), keys=balance)
    rows = a + b
    if len(rows) != len(final) or {r["id"] for r in rows} != set(final):
        raise ValueError("The two samples must cover the frame exactly once")
    for segment, group in (("random", a), ("balance", b)):
        for r in group:
            r["segment"] = segment
    stats = describe(counts(rows, len(final)), rows, len(final))
    stats["ledger_hashes"] = {
        f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in (first, rest)
    }
    stats["balance"] = counts(b, len(b))
    stats["papers"] = {}
    for paper in sorted({c.paper for c in final.values()}):
        sub = [r for r in rows if r["paper"] == paper]
        stats["papers"][paper] = counts(sub, len(sub))
    stats["unresolved_in_transcription"] = sum(r["comparison"] is None for r in rows)
    stats["masked_only_unresolved"] = sum(
        r["comparison"] is not None and r["reference"] is None for r in rows
    )
    stats["raw_failures"] = [
        sum(r["comparison"] is None or str(r["comparison"]) != r[g] for r in rows)
        for g in ("a", "b")
    ]
    stats["context"] = sum(bool(r["context_no"]) for r in rows)
    save_report("volume-verified", stats, rows)
    return stats


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, ensure_ascii=False))
    print(json.dumps(complete(), indent=2, ensure_ascii=False))
