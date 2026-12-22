"""Reproducible internal audit of the second reading, including blank slots.

Units of analysis are individual newspaper fields. Draw simple random samples
without replacement separately from the emitted and not-emitted fields.
The audit file uses integer ticks (0.001 won) and seok. '?' is unresolved
and is counted against the target. '-' means a structural blank (including
non-trading); '+' is a visible quotation in a blank slot, amount not entered.
"""

import csv
import json
from collections import Counter
from hashlib import sha256
from math import exp, lgamma
from pathlib import Path

from pipeline.accuracy import OUT, build, fingerprint, ledger, revised


def logchoose(n, r):
    return lgamma(n + 1) - lgamma(r + 1) - lgamma(n - r + 1)


def upper(N, n, hits, alpha=0.025):
    """Exact one-sided upper count, inverting the hypergeometric lower tail."""
    if not 0 <= hits <= n <= N or not 0 < alpha < 1:
        raise ValueError("invalid sample")
    if n == N:
        return hits
    if hits == n:
        return N
    lo = hits
    hi = N - n + hits + 1
    while lo + 1 < hi:
        guess = (lo + hi) // 2
        prob = sum(
            exp(logchoose(guess, j) + logchoose(N - guess, n - j) - logchoose(N, n))
            for j in range(max(0, n - N + guess), hits + 1)
        )
        if prob >= alpha:
            lo = guess
        else:
            hi = guess
    return lo


def sample(cells, seed, n_read, n_gap):
    def rank(c):
        name = "|".join(map(str, c.identity))
        return sha256((seed + "|" + name).encode()).digest()

    ordered = sorted(cells.values(), key=rank)
    filled = [c for c in ordered if c.value is not None]
    gaps = [c for c in ordered if c.value is None]
    if not (0 < n_read <= len(filled) and 0 < n_gap <= len(gaps)):
        raise ValueError("invalid sample size")
    return sorted(filled[:n_read] + gaps[:n_gap], key=rank)


def measure(cells, selected, labels):
    if len({c.identity for c in selected}) != len(selected):
        raise ValueError("duplicate sample")
    events = Counter()
    for c, label in zip(selected, labels, strict=True):
        if c != cells[c.identity]:
            raise ValueError("wrong dataset")
        if label not in ("-", "?", "+") and not (label.isdigit() and int(label) > 0):
            raise ValueError("missing decision " + str(c.identity))
        if c.value is None:
            events["blanks"] += 1
            if label == "-":
                events["structural"] += 1
            elif label == "?":
                events["gap_unknown"] += 1
            else:
                events["omission"] += 1
        else:
            events["filled"] += 1
            if label == "+":
                raise ValueError("value required")
            if label == "?":
                events["read_unknown"] += 1
            elif str(c.value) != label:
                events["error"] += 1
    F = sum(c.value is not None for c in cells.values())
    G = len(cells) - F
    e = events["error"] + events["read_unknown"]
    g = events["omission"] + events["gap_unknown"]
    n, m = events["filled"], events["blanks"]
    if not n or not m:
        raise ValueError("both strata required")
    E = upper(F, n, e)
    M = upper(G, m, g)
    # For omissions use the smallest defensible denominator: count only
    # correct filled cells and genuinely missing values, not false positives.
    error = e / n
    misses = G * g / m
    missing = misses / (F * (1 - error) + misses) if F * (1 - error) + misses else 1.0
    bounds = [E / F, M / (F - E + M) if F - E + M else 1.0]
    return {
        "frame": [F, G],
        "sample": dict(events),
        "rate": [error, missing],
        "upper95": bounds,
        "pass_both": max(bounds) < 0.05,
    }


def report(path, cells, pilot=False, review_path=None):
    rows = list(ledger(path))
    seed, stamp = rows[0]["seed"], rows[0]["version"]
    expected = "midu-20261223-audit-01" if pilot else "midu-final-v1-" + stamp
    if seed != expected or fingerprint(cells) != stamp:
        raise ValueError("audit version mismatch")
    selected = sample(cells, seed, *((640, 2000) if pilot else (800, 3200)))
    labels = []
    for i, (c, r) in enumerate(zip(selected, rows, strict=True), 1):
        if (
            r["seed"],
            r["version"],
            r["number"],
            r["id"],
            r["field"],
            r["month"],
            r["step"],
            r["stratum"],
        ) != (
            seed,
            stamp,
            str(i),
            c.key,
            c.field,
            c.month,
            str(c.step),
            "filled" if c.value is not None else "gap",
        ):
            raise ValueError(i)
        if not pilot:
            basis = r["blank_basis"]
            allowed = (
                {"volume_unreported"}
                if c.volume
                else {"dot_leader", "no_numeric_quote"}
            )
            if basis not in (allowed if r["decision"] == "-" else {""}):
                raise ValueError(f"invalid blank basis at {i}")
        labels.append(r["decision"])
    result = measure(cells, selected, labels)
    if not pilot:
        result["blank_basis"] = dict(
            Counter(r["blank_basis"] for r in rows if r["blank_basis"])
        )
    result["audit_sha256"] = stamp
    result["initial_disagreements"] = sum(
        c.value is not None and str(c.value) != r["initial"]
        for c, r in zip(selected, rows, strict=True)
    )
    for volume, key in ((False, "price"), (True, "volume")):
        subset = {k: c for k, c in cells.items() if c.volume == volume}
        pairs = [
            (c, label)
            for c, label in zip(selected, labels, strict=True)
            if c.volume == volume
        ]
        result[key] = measure(subset, *zip(*pairs, strict=True))
    if review_path:
        with review_path.open("w", encoding="utf-8-sig", newline="") as stream:
            out = csv.writer(stream)
            out.writerow(
                [
                    *rows[0],
                    "paper",
                    "publication",
                    "value_at_audit",
                    "unit",
                    "sha256",
                    "rect",
                    "source",
                ]
            )
            for r, c in zip(rows, selected, strict=True):
                out.writerow(
                    [
                        *r.values(),
                        c.paper,
                        c.pub,
                        c.value,
                        c.unit,
                        c.sha,
                        c.rect,
                        "https://www.nl.go.kr/newspaper/detail.do?content_id=" + c.key,
                    ]
                )
    return result


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, source, builder in [
        ("pilot", "accuracy-audit", build),
        ("audit", "accuracy-followup", revised),
    ]:
        result = report(
            Path(f"records/{source}.csv"),
            builder(),
            pilot=name == "pilot",
            review_path=OUT / "audit-review.csv" if name == "audit" else None,
        )
        (OUT / f"{name}.json").write_text(json.dumps(result, indent=2) + "\n")
        print(name, result)
