"""Produce a proposal ledger only. Never overwrite existing published readings."""

import csv
import json
from collections import Counter
from pathlib import Path
from statistics import median

import numpy as np

from pipeline.session_model import P, data, labels


def decode(name):
    probabilities = np.load(P / (name + "-all.npz"))
    baseline = np.load(P / (name + "-v1.npz"))
    for r in data(name):
        key = r["id"]
        if key not in probabilities:
            continue
        if name == "grids":
            s, z, m, f = r["score"]
            if (
                min(s, z) < 0.34
                or min(m, f) < 0.41
                or abs(r["slope"]) > 1.6
                or r["pub"] >= "1932-01-11"
            ):
                continue
            x, y = r["left"] + r["x"], r["top"] + r["y"]
            r["rect"] = [
                round(x - 9.65 * r["pitch"]),
                round(y - 0.83 * r["step"]),
                round(x + 2.64 * r["pitch"]),
                round(y + 3.62 * r["step"]),
            ]
            if min(r["rect"]) < 0:
                continue
        elif name == "previous":
            if (
                not ("仁川期米" in r["title"] or "朝取期米" in r["title"])
                or "俵合" in r["title"]
            ):
                continue
            if r["score"] < 0.43 or abs(r["slope"]) > 1.7 or r["y"] > 1.72 * r["step"]:
                continue
            if "parts" not in r and (
                r["rect"][2] - r["rect"][0] > 1700 or r["rect"][3] - r["rect"][1] > 810
            ):
                # The second band may contain Osaka. Require a first-band heading
                # and the matching Keijo first price before reducing the clip.
                if not r["pub"].startswith("1933") or r["y"] > 200:
                    continue
                x, y = r["rect"][0] + r["x"], r["rect"][1] + r["y"]
                r["rect"] = [
                    round(x - 9.65 * r["pitch"]),
                    round(y - 0.8 * r["step"]),
                    round(x + 4.4 * r["pitch"]),
                    round(y + 3.64 * r["step"]),
                ]
                r["wide"] = True
        elif not all(r["marks"]) or r["loss"] > 42:
            continue
        n = probabilities[key]
        model = (n[:2].mean(0) + n[2:].mean(0) * 3) / 4
        prior = baseline[key].mean(0)
        ds = model.argmax(2)
        score = model.max(2)
        check = np.where(prior.argmax(2) == ds, prior.max(2), 0)
        prices = ds @ [10000, 1000, 100, 10]
        shorthand = []
        unit = None
        for j, d in enumerate(ds):
            if (
                name == "aligned"
                and j
                and list(d[:2]) == [10, 10]
                and min(score[j, :2]) > 0.985
                and unit
            ):
                prices[j] = unit * 1000 + prices[j] % 1000
                check[j, :2] = 1
                shorthand.append(j + 1)
            elif 10 in d[:2] or not d[0]:
                unit = None
                score[j] = 0
            else:
                unit = prices[j] // 1000
            if 10 in d[2:]:
                score[j] = 0
            if (
                r.get("parts")
                and r["x"] - j * r["pitch"]
                < r["parts"][0][2] - r["parts"][0][0] + 0.43 * r["pitch"]
            ):
                score[j] = 0
        strong = (
            ((score >= 0.974) & (check >= 0.56)) | ((score >= 0.998) & (check >= 0.35))
        ).all(1)
        yield r, prices, score.min(1), strong, shorthand


def propose():
    old = {q["id"]: q for q in json.loads(Path("records/bulletins.json").read_bytes())}
    ks = {r[0]["pub"]: r for r in decode("aligned")}
    first = labels()
    chosen = {}
    covered = {q["date"] for q in old.values()}
    for name in ["previous", "grids"]:
        for r, vs, score, strong, abbr in decode(name):
            day = r["pub"]
            q = old.get(r["id"])
            if q and (q.get("other") or None not in q["sections"]):
                continue
            if not q and (
                day in covered
                or day < "1924-05"
                or (r.get("parts") and day not in first)
            ):
                continue
            if (name == "grids" or r.get("wide")) and (
                day not in first or first[day] != vs[0] or score[0] < 0.55
            ):
                continue
            if not q and day in first and first[day] != vs[0]:
                continue
            original = q["sections"] if q else [None] * 10
            if any(
                v and v != vs[j] and score[j] > 0.85 for j, v in enumerate(original)
            ):
                continue
            if q and sum(v == vs[j] for j, v in enumerate(original) if v) < 2:
                continue
            paired = ks.get(day)
            vals = list(original)
            for j, v in enumerate(vs):
                if vals[j]:
                    continue
                if j == 0 and day in first:
                    ok = v == first[day] and score[j] >= 0.55
                elif paired and paired[1][0] == first[day] and vs[0] == first[day]:
                    other, conf = paired[1][j], paired[2][j]
                    ok = (
                        v == other
                        and min(score[j], conf) >= 0.48
                        and max(score[j], conf) >= 0.87
                    ) or (strong[j] and conf < 0.68)
                else:
                    ok = strong[j]
                if ok:
                    vals[j] = int(v)
            good = list(filter(None, vals))
            if len(good) < 3:
                continue
            mid = median(good)
            vals = [
                v if not v or abs(v - mid) <= mid * 0.033 or original[j] else None
                for j, v in enumerate(vals)
            ]
            if q and vals == original:
                continue
            if not q and (
                not vals[0] or sum(map(bool, vals)) < (2 if day in first else 4)
            ):
                continue
            if not q and day not in first:
                nearby = [
                    median(filter(None, o["sections"]))
                    for o in old.values()
                    if o["date"][:7] == day[:7]
                ]
                if len(nearby) < 3 or abs(mid - median(nearby)) > 0.12 * median(nearby):
                    continue
            if day in chosen:
                raise ValueError(day)
            chosen[day] = (r, vals, [])
    out = list(chosen.values())
    for day, (r, vs, score, strong, abbr) in ks.items():
        if vs[0] != first[day] or score[0] < 0.65:
            continue
        peer = chosen.get(day)
        other = peer[1] if peer else None
        if other and other[0] != vs[0]:
            other = None
        if max(abs(v - vs[0]) for v in vs) > vs[0] * 0.033:
            continue
        if all(
            (other and other[j] == vs[j] and score[j] >= 0.48)
            or (strong[j] and (not other or not other[j]))
            for j in range(1, 10)
        ):
            out.append((r, list(map(int, vs)), abbr))
    return out


if __name__ == "__main__":
    out = propose()
    with (P / "morning.csv").open("w") as fp:
        writer = csv.writer(fp, lineterminator="\n")
        writer.writerow(["id", "pub", "hash", "rect", "sections", "abbreviated"])
        for r, vals, abbr in sorted(out, key=lambda item: item[0]["id"]):
            writer.writerow(
                [
                    r["id"],
                    r["pub"],
                    r["hash"],
                    " ".join(map(str, r["rect"])),
                    " ".join(str(v // 10) if v else "-" for v in vals),
                    " ".join(map(str, abbr)),
                ]
            )
    print(len(out), sum(None not in v for r, v, a in out))
    print(
        Counter(
            (r["pub"][:4], "K" if "date" in r else "C")
            for r, v, a in out
            if None not in v
        )
    )
    print(Counter(r["pub"][:4] for r, v, a in out if "date" not in r))
