"""Propose only readings supported by both model families or matching print."""

import json
from collections import Counter
from statistics import median

import numpy as np

from pipeline.revisit import OUT, source


def read(r, z, keijo):
    # Model families: two digit-pair readers and two single-glyph readers.
    pair = z[:2]
    d = pair.mean(0).argmax(-1)
    token_score = np.take_along_axis(pair, d[None, ..., None], -1).min(0)[..., 0]
    prior = np.take_along_axis(z[2:], d[None, ..., None], -1).min(0)[..., 0]
    values = d @ [10000, 1000, 100, 10]
    abbreviated = []
    for k, seq in enumerate(d):
        unit = None
        for j, ds in enumerate(seq):
            if (
                keijo
                and list(ds[:2]) == [10, 10]
                and min(token_score[k, j, :2]) > 0.99
                and unit
            ):
                values[k, j] = unit * 1000 + values[k, j] % 1000
                prior[k, j, :2] = 1
                abbreviated.append(j + 1)
            elif 10 in ds[:2] or not ds[0]:
                unit = None
                token_score[k, j] = 0
            else:
                unit = values[k, j] // 1000
            if (
                10 in ds[2:]
                or (keijo and not r["marks"][j])
                or (r.get("split") and j >= 3)
            ):
                token_score[k, j] = 0
            if (
                r.get("parts")
                and r["x"] - j * r["pitch"]
                < r["parts"][0][2] - r["parts"][0][0] + 0.48 * r["pitch"]
            ):
                token_score[k, j] = 0
    strict = ((token_score >= 0.982) & (prior >= 0.47)).all(2)
    return values, token_score.min(2), strict, abbreviated, prior.min(2)


def candidates():
    tasks = json.loads((OUT / "tasks.json").read_text())
    records = source()
    ct = Counter()
    keijo = {}
    chosen = {}
    for group in ["aligned", "grids", "previous"]:
        with np.load(OUT / (group + ".npz")) as scores:
            for key in scores.files:
                _, r = tasks[key]
                q = records[key]
                k = group == "aligned"
                if k and (not all(r["marks"]) or r["loss"] > 42):
                    continue
                if not k and r.get("parts") and not q.get("parts"):
                    continue
                vs, conf, strict, abbr, _ = read(r, scores[key], k)
                d = r["pub"]
                original = [q["sections"]] if k else q["sessions"]
                for j, row in enumerate(original):
                    for i, value in enumerate(row):
                        if not value:
                            continue
                        if int(d[-2:]) % 5 == 0 and strict[j, i]:
                            ct[group, "known"] += 1
                            ct[group, "disagree"] += int(vs[j, i] != value)
                anchor = original[-1]
                if any(
                    v and v != vs[-1, j] and conf[-1, j] > 0.95
                    for j, v in enumerate(anchor)
                ):
                    continue
                if k:
                    if vs[0, 0] == anchor[0] and conf[0, 0] > 0.85:
                        keijo[d] = key, vs[0], conf[0], strict[0], abbr
                    continue
                if sum(
                    v == vs[2, j] and conf[2, j] > 0.7
                    for j, v in enumerate(anchor)
                    if v
                ) < (1 if r.get("split") else 2):
                    continue
                center = median(filter(None, anchor))
                peer = keijo.get(d)
                if peer and peer[1][0] != vs[2, 0]:
                    peer = None
                vals = [list(row) for row in original]
                for j, row in enumerate(vals):
                    for i, v in enumerate(row):
                        if v:
                            continue
                        price = int(vs[j, i])
                        ok = strict[j, i]
                        if j == 2 and peer:
                            if (
                                peer[1][i] == price
                                and min(peer[2][i], conf[j, i]) >= 0.60
                                and max(peer[2][i], conf[j, i]) >= 0.95
                            ):
                                ok = True
                            if peer[1][i] != price and peer[2][i] > 0.65:
                                ok = False
                        if not ok or abs(price - center) > center * (
                            0.027 if j == 2 else 0.19
                        ):
                            continue
                        row[i] = price
                    if j != 2:
                        # Empty columns often contain dot leaders: require corroborating
                        # numeric fields within this delivery month on this same page.
                        good = list(filter(None, row))
                        for i, v in enumerate(row):
                            if (
                                v
                                and not original[j][i]
                                and (
                                    len(good) < 3
                                    or abs(v - median(good)) > 0.026 * median(good)
                                )
                            ):
                                row[i] = None
                chosen[d] = key, vals
    proposals = []
    for d, (key, vals) in chosen.items():
        q = records[key]
        for k, (orig, new) in enumerate(zip(q["sessions"], vals, strict=True)):
            if orig != new:
                proposals.append([key, d, k, new, []])
    for d, (key, vs, conf, strong, abbr) in keijo.items():
        if len(records[key]["sections"]) != 1:
            continue
        other = chosen[d][1][-1] if d in chosen else [None] * 10
        if other[0] != vs[0]:
            other = [None] * 10
        if max(abs(v - vs[0]) for v in vs) > vs[0] * 0.030:
            continue
        if all(
            (other[j] == vs[j] and conf[j] >= 0.60) if other[j] else strong[j]
            for j in range(1, 10)
        ):
            proposals.append([key, d, 2, list(map(int, vs)), abbr])
    print(ct)
    print(
        Counter(
            ("K" if records[key].get("basis") == "first" else k, None not in new)
            for key, d, k, new, abbr in proposals
        )
    )
    (OUT / "proposals.json").write_text(json.dumps(proposals))


if __name__ == "__main__":
    candidates()
