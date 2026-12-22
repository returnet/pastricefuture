"""Follow-up inspection of cells withheld by the first issue-excluded pass."""

import csv
import json
from collections import Counter
from statistics import median

import numpy as np

from pipeline.accuracy import MONTHS, build
from pipeline.section_candidates import FIELDS, inputs
from pipeline.section_scan import CACHE, ROOT


def find():
    cells = build()
    data, by, rows, models, bands, extra = inputs()
    sources = json.loads((CACHE / "tasks.json").read_bytes())
    partial = json.loads((ROOT / "partial.json").read_bytes())
    split = json.loads((ROOT / "split/layout.json").read_bytes())
    loc = json.loads((ROOT / "realign.json").read_bytes())
    with np.load(ROOT / "realign.npz") as z:
        real = dict(zip(z["ix"], z["preds"], strict=True))
    focus = np.load(ROOT / "focus.npy")
    peers = {
        r["id"]: r["peer"]
        for r in data["merged"]
        if r.get("match") in ("opening", "aligned")
    }
    peers.update({v: k for k, v in peers.items()})
    {(k, con, step): i for i, (k, pub, con, step, *_) in enumerate(rows)}
    for base in range(0, len(rows), 10):
        key, pub, k, _, g, *_ = rows[base]
        if g == "unlocated":
            continue
        q = by[key]
        keijo = q.get("basis") == "first"
        row = [
            cells[key, f"전장 제{j}절" if keijo else "전장 절별 가격", MONTHS[k], j]
            for j in range(1, 11)
        ]
        known = [c.value // 10 for c in row if c.value]
        anchor = median(known) if known else None
        far = median([v // 10 for v in q["sections"] if v])
        unit = None
        for i, c in enumerate(row, base):
            if c.value:
                unit = c.value // 1000
                continue
            step = c.step
            evidence = rows[i][4]
            r = partial[key] if g == "partial" else sources[key][1]
            rect = r["rect"] if keijo else q["rect"]
            if evidence == "continuation":
                rect = bands[key]["continuation"]
            if key in split and step > 3:
                rect = split[key]["parts"][int(step <= split[key]["n"])]
                evidence = "split"
            options = []
            if rows[i][-1]:
                views = [models[i].mean(0)]
                if i in extra:
                    views.append(extra[i].mean(0))
                prob = (np.mean(views, axis=0) + focus[i]) * 0.5
                options.append((prob, evidence, rect))
            if i in real and loc[key]["dot"][step - 1] and evidence != "continuation":
                options.append((real[i].mean(0), "realigned", r["rect"]))
            if not options:
                unit = None
                continue
            prob, reason, box = max(options, key=lambda z: min(z[0].max(1)))
            ds = prob.argmax(1)
            score = float(min(prob.max(1)))
            short = keijo and list(ds[:2]) == [10, 10]
            if min(prob[:2].max(1)) < 0.48 or (
                not short and (10 in ds[:2] or not ds[0])
            ):
                unit = None
            if 10 in ds[2:]:
                continue
            if short and unit is None:
                continue
            if not short and (10 in ds[:2] or not ds[0]):
                continue
            v = int((unit if short else ds[0] * 10 + ds[1]) * 100 + ds[2] * 10 + ds[3])
            if not short:
                unit = None
            if v == 4444 or v < 1000:
                continue
            near = abs(v - (anchor or far)) < 0.032 * (anchor or far)
            peer = peers.get(key)
            match = False
            if k == 2 and peer:
                item = cells[
                    peer,
                    ("전장 절별 가격" if keijo else f"전장 제{step}절"),
                    "선한",
                    step,
                ]
                match = item.value == v * 10
            if reason == "realigned":
                if score < 0.56 and not (score > 0.32 and match):
                    continue
                if not near:
                    continue
            elif match and score > 0.32:
                pass
            elif near and score >= 0.50:
                if min((models[i].argmax(-1) == ds).sum(0)) < 1:
                    continue
            elif (
                k < 2
                and score >= 0.86
                and abs(v - far) < 0.44 * far
                and (not anchor or abs(v - anchor) < 0.055 * anchor)
            ):
                pass
            else:
                continue
            unit = v // 100
            yield [
                key,
                pub,
                q["hash"],
                " ".join(map(str, box)),
                k,
                step,
                v,
                "abbreviated" if short else "printed",
                round(score, 5),
                reason,
            ]


if __name__ == "__main__":
    results = list(find())
    with (ROOT / "followup.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(FIELDS)
        w.writerows(results)
    print(len(results), Counter(x[-1] for x in results))
