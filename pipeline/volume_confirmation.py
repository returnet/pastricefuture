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


def prepare():
    fixed, groups = waves()
    final = apply_review(fixed, groups, list(ledger(RECORDS / "turnover-followup.csv")))
    cells = correct_after_audit(revised())
    for c in final.values():
        cells[c.identity] = c
    if fingerprint(cells) != VERSION:
        raise ValueError("Post-census comparison not locked")
    keys = sorted(final)
    Random(int(SEED, 16)).shuffle(keys)
    return final, keys[:SIZE]


def run():
    final, keys = prepare()
    raw = RECORDS / "volume-confirmation.csv"
    stats, rows = evaluate(final, list(ledger(raw)), keys=keys)
    stats.pop("pass_adjusted")
    stats.update(
        seed=SEED,
        sha256=VERSION,
        ledger_sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),
        pass_upper95=stats["upper95"] < 0.05,
    )
    stats["controls_disagree"] = sum(
        bool(r["context_no"])
        and r["a"] == r["b"] == str(r["comparison"])
        and r["outcome"] != "same"
        for r in rows
    )
    stats["sampling_fraction"] = len(keys) / len(final)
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
    save_report("volume-confirmation", stats, rows)
    return stats


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, ensure_ascii=False))
