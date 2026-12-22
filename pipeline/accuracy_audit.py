"""Reproducible blind audit of the second reading, including blank slots.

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

from pipeline.accuracy import OUT, build, fingerprint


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


def report(path):
    rows = list(csv.DictReader(path.open()))
    seed, stamp = rows[0]["seed"], rows[0]["version"]
    cells = build()
    if fingerprint(cells) != stamp:
        raise ValueError("audit version mismatch")
    n = sum(r["stratum"] == "filled" for r in rows)
    selected = sample(cells, seed, n, len(rows) - n)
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
        labels.append(r["decision"])
    result = measure(cells, selected, labels)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "audit.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)


if __name__ == "__main__":
    report(Path("records/accuracy-audit.csv"))
