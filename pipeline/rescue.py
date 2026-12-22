"""Reassess missing columns against the frozen review index. Never impute a price."""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import numpy as np

from pipeline.rescue_model import ROOT, baseline_records
from pipeline.revisit import OUT


def inspect_table(z, updated, r, keijo):
    models = np.concatenate([z[:2], updated[None]])
    digits = models.mean(0).argmax(-1)
    prob = np.take_along_axis(models, digits[None, ..., None], -1)[..., 0]
    confidence = prob.min(0)
    baseline = np.take_along_axis(z[2:], digits[None, ..., None], -1)[..., 0].mean(0)
    result = []
    for k, col in enumerate(digits):
        prices = []
        for j, row in enumerate(col):
            unit = 0 if 10 in row[:2] or not row[0] else int(row[0] * 10 + row[1])
            short = (
                keijo
                and j > 0
                and list(row[:2]) == [10, 10]
                and confidence[k, j, :2].min() > 0.985
            )
            if short:
                baseline[k, j, :2] = 1
            valid = 10 not in row[2:] and (unit != 0 or short)
            if keijo and not r["marks"][j]:
                valid = False
            if r.get("split") and j >= 3:
                valid = False
            if (
                r.get("parts")
                and r["x"] - j * r["pitch"]
                < r["parts"][0][2] - r["parts"][0][0] + 0.48 * r["pitch"]
            ):
                valid = False
            code = int(unit * 100 + row[2] * 10 + row[3]) if valid else None
            prices.append(
                (
                    code,
                    short,
                    float(confidence[k, j].min()),
                    float(baseline[k, j].min()),
                    float(prob[2, k, j].min()),
                )
            )
        result.append(prices)
    return result


def strong(p, prior):
    return (p >= 0.90 and prior >= 0.30) or (p >= 0.99 and prior >= 0.09)


def recovered(records, tasks, scores, gaps, keijo_cells, manual):
    wanted = defaultdict(set)
    for k, c, j in gaps:
        wanted[k].add((c, j))
    by_issue = {tasks[k][1]["pub"]: k for k in scores if tasks[k][0] == "aligned"}
    cs = {tasks[k][1]["pub"]: k for k in scores if tasks[k][0] != "aligned"}
    accepted = {}
    for key in wanted:
        q = records[key]
        meta = tasks[key][1]
        peer = by_issue.get(meta["pub"])
        vals = q["sessions"]
        anchor = median(filter(None, vals[2])) / 10
        if meta.get("parts") and not q.get("parts"):
            continue
        if (
            not meta.get("split")
            and sum(
                v and v == scores[key][2][j][0] * 10
                for j, v in enumerate(vals[2])
                if v and scores[key][2][j][0]
            )
            < 2
        ):
            continue
        for k, j in sorted(wanted[key]):
            v, _, p, g, new = scores[key][k][j]
            seq = vals[k]
            if seq[j] is not None:
                raise ValueError(key)
            peers = [a // 10 for a in seq if a]
            ref = median(peers) if peers else anchor
            if not v or abs(v - anchor) > anchor * (0.036 if k == 2 else 0.17):
                continue
            if abs(v - ref) > ref * (0.025 if len(peers) >= 2 else 0.055):
                continue
            reason = ""
            if strong(p, g):
                reason = "ensemble"
            if k == 2 and peer:
                other = records[peer]["sections"]
                matches = (
                    other[0] == vals[2][0] and j < len(other) and other[j] == v * 10
                )
                if matches and new > 0.8 and p > 0.40:
                    reason = "paired"
                tr = scores[peer][0]
                if (
                    vals[2][0]
                    and tr[0][0] == vals[2][0] // 10
                    and tr[0][2] > 0.75
                    and tasks[peer][1]["loss"] <= 42
                ):
                    unit = tr[0][0] // 100
                    observed = None
                    for val, ab, prob, _, _ in tr[: j + 1]:
                        if val is None or prob < 0.5:
                            unit = None
                        elif not ab:
                            unit = val // 100
                        observed = (
                            unit * 100 + val % 100 if val is not None and unit else None
                        )
                    if observed == v and tr[j][2] > 0.65 and new > 0.90 and p > 0.55:
                        reason = "paired"
            decision = manual.get((key, k, j))
            if decision is not None:
                reason = "review" if decision == v and new > 0.36 else ""
            if reason:
                accepted[key, k, j] = (v, False, reason)
    for key, indices in keijo_cells.items():
        q = records[key]
        r = tasks[key][1]
        peer = cs.get(r["pub"])
        opened = q["sections"][0] // 10
        row = scores[key][0]
        if r["loss"] > 42 or row[0][0] != opened or row[0][2] < 0.56:
            continue
        last = opened
        anchor = opened // 100
        for j, (v, short, p, g, new) in enumerate(row[1:], 1):
            # Repeating only the printed unit is safe within an uninterrupted
            # run of blank upper halves. A lost unit stops the run.
            if not short:
                anchor = None
            if not v and not (short and v == 0):
                continue
            if j not in indices or not r["marks"][j]:
                if not r["marks"][j]:
                    anchor = None
                continue
            if short:
                if anchor is None:
                    continue
                v += anchor * 100
            if abs(v - opened) > 0.031 * opened or abs(v - last) > 0.023 * last:
                continue
            reason = "ensemble" if strong(p, g) else ""
            if peer:
                ref = records[peer]["sections"]
                if ref[0] == opened * 10 and j < len(ref):
                    prior = (
                        ref[j] // 10
                        if ref[j]
                        else accepted.get((peer, 2, j), (None,))[0]
                    )
                    if prior is not None:
                        if prior != v:
                            reason = ""
                        elif p > 0.51 and new > 0.75:
                            reason = "paired"
            if reason:
                accepted[key, 2, j] = (v, short, reason)
                anchor = v // 100
                last = v
    return accepted


def run():
    records = baseline_records()
    tasks = json.loads((OUT / "tasks.json").read_text())
    gaps = []
    cells = defaultdict(set)
    with Path("records/rescue-targets.csv").open() as f:
        for r in csv.DictReader(f):
            key = r["id"]
            steps = [int(v) - 1 for v in r["steps"].split()]
            if r["column"].startswith("경성일보"):
                cells[key].update(steps)
            elif r["column"].startswith("조선신문"):
                k = ["당한", "중한", "선한"].index(r["contract"])
                gaps.extend((key, k, j) for j in steps)
    manual = {}
    with Path("records/rescue-review.csv").open() as f:
        for r in csv.DictReader(f):
            manual[r["id"], 2, int(r["step"]) - 1] = int(r["code"])
    scores = {}
    checks = Counter()
    with np.load(ROOT / "scores.npz") as updated:
        for name in ["previous", "grids", "aligned"]:
            with np.load(OUT / (name + ".npz")) as old:
                for key in old.files:
                    r = tasks[key][1]
                    if records[key]["hash"] != r["hash"]:
                        raise ValueError(key)
                    scores[key] = inspect_table(
                        old[key], updated[key], r, name == "aligned"
                    )
                    if int(r["pub"][-2:]) % 5:
                        continue
                    q = records[key]
                    for k, row in enumerate(q.get("sessions") or [q["sections"]]):
                        for j, x in enumerate(row):
                            v, short, p, g, _ = scores[key][k][j]
                            if not x or not strong(p, g) or v is None:
                                continue
                            checks[name, x // 10 % (100 if short else 10000) == v] += 1
    accepted = recovered(records, tasks, scores, gaps, cells, manual)
    out = []
    for (key, k, j), (v, abbr, reason) in sorted(accepted.items()):
        meta = tasks[key][1]
        q = records[key]
        rect = meta["rect"] if q.get("basis") == "first" else q["rect"]
        out.append(
            [
                key,
                meta["pub"],
                q["hash"],
                " ".join(map(str, rect)),
                k,
                j + 1,
                v,
                int(abbr),
                reason,
            ]
        )
    with (ROOT / "additions.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "id",
                "pub",
                "hash",
                "rect",
                "month",
                "step",
                "jeon",
                "abbreviated",
                "method",
            ]
        )
        w.writerows(out)
    print(checks)
    print(
        Counter(
            (tasks[key][0] == "aligned", k, reason)
            for key, pub, h, rect, k, j, v, a, reason in out
        )
    )
    print("prior", len(set(manual) & accepted.keys()), len(out))


if __name__ == "__main__":
    run()
