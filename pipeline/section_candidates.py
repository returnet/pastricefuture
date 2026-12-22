"""Screen previously empty sections. Never assign a neighbour's price."""

import csv
import json
from collections import Counter
from pathlib import Path
from statistics import median

import numpy as np

from pipeline.catalog import read_release
from pipeline.section_scan import ROOT

FIELDS = [
    "id",
    "pub",
    "hash",
    "rect",
    "contract",
    "step",
    "jeon",
    "unit",
    "confidence",
    "evidence",
]


def propose(row, models, far, keijo, peer, other):
    """Read a decimal table in printed order. Never interpolate a missing price."""
    accepted = []
    reference = [cell[5] for cell in row if cell[5]]
    anchor = median(reference) if reference else None
    unit = None
    for cell, votes, view in zip(row, models, other, strict=True):
        _, _, contract, step, _group, existing, _, located = cell
        if existing is not None:
            unit = existing // 100
            continue
        if not located:
            unit = None
            continue
        prob = votes.mean(0)
        # The second crop is the same source; never count it as another vote.
        if view is not None:
            refined = view.mean(0)
            if min(prob.max(1)) < 0.78:
                prob = 0.54 * prob + 0.46 * refined
            if min(refined.max(1)) > min(votes.mean(0).max(1)) + 0.15:
                votes = view
        digits = prob.argmax(1)
        strength = prob.max(1)
        short = keijo and list(digits[:2]) == [10, 10]
        full = 0 < digits[0] < 10 and digits[1] < 10
        if min(strength[:2]) < (0.51 if short else 0.54):
            unit = None
        elif full:
            unit = int(digits[0] * 10 + digits[1])
        elif not short:
            unit = None
        if unit is None or 10 in digits[2:]:
            continue
        confidence = float(min(strength))
        price = unit * 100 + int(digits[2] * 10 + digits[3])
        if anchor and abs(price - anchor) > 0.035 * anchor:
            continue
        if abs(price - far) > (0.038 if contract == 2 else 0.19) * far:
            continue
        check = peer.get(step)
        if confidence < (0.41 if check == price else 0.53):
            continue
        if check and check != price and confidence < 0.76:
            continue
        agreed = (votes.argmax(-1) == digits[None, :]).sum(0)
        if min(agreed) < 2 and check != price and confidence < 0.60:
            continue
        accepted.append(
            (step, price, "abbreviated" if short else "printed", round(confidence, 5))
        )
    if not anchor and accepted:
        center = median(x[1] for x in accepted)
        accepted = [
            x
            for x in accepted
            if abs(x[1] - center) < 0.035 * center
            and x[3] >= (0.73 if len(accepted) == 1 else 0.6)
        ]
    return accepted


def add_bands(rows, preds, bands):
    """Cross-check the original cell alignment or read the continuation band."""
    with np.load(ROOT / "bands.npz") as z:
        indices = z["ix"]
    other = np.load(ROOT / "bands-pred.npy")
    # Non-morning headings identified from the retained line of numbered headers.
    wrong = {
        "CNTS-00128744322",
        "CNTS-00128818094",
        "CNTS-00128820283",
        "CNTS-00128822513",
        "CNTS-00128869115",
        "CNTS-00128871433",
    }
    for i, alternative in zip(indices, other, strict=True):
        key, pub, _, step, _, _, _, located = rows[i]
        meta = bands[key]
        if step in meta.get("linked", []):
            if key in wrong or "1936-03" <= pub < "1939-05":
                continue
            rows[i][4] = "continuation"
        if not located:
            preds[i] = alternative
            rows[i][-1] = True
        else:
            # Different extraction of the same printed glyphs, not independent evidence.
            first = preds[i].mean(0)
            second = alternative.mean(0)
            if second.max(1).min() > first.max(1).min() + 0.18:
                preds[i] = alternative
    return rows, preds


def inputs():
    version, data = read_release(Path("public/data"))
    meta = json.loads((ROOT / "index.json").read_bytes())
    if meta["version"] != version:
        raise ValueError("wrong baseline")
    by = {q["id"]: q for q in data["quotes"] + data["first"]}
    rows = meta["rows"]
    preds = np.stack(
        [
            np.load(ROOT / file)
            for file in ("pred-231.npy", "pred-729.npy", "digits.npy")
        ],
        axis=1,
    )
    assert len(preds) == len(rows)
    with np.load(ROOT / "continuation.npz") as ext:
        preds[ext["ix"]] = ext["preds"]
        for idx in ext["ix"]:
            rows[idx][-1] = True
    bands = json.loads((ROOT / "bands.json").read_bytes())
    base = [r[-1] for r in rows]
    add_bands(rows, preds, bands)
    with np.load(ROOT / "refined.npz") as ext:
        extra = {
            idx: pred
            for idx, pred in zip(ext["ix"], ext["preds"], strict=True)
            if base[idx]
        }
    return data, by, rows, preds, bands, extra


def run():
    data, by, rows, preds, bands, extra = inputs()
    peers = {
        r["id"]: r["peer"]
        for r in data["merged"]
        if r.get("match") in ("opening", "aligned")
    }
    peers.update({v: k for k, v in peers.items()})
    partial = json.loads((ROOT / "partial.json").read_bytes())
    tasks = json.loads(Path(".cache/retry/tasks.json").read_bytes())
    splits = json.loads((ROOT / "split/layout.json").read_bytes())
    focus = np.load(ROOT / "focus.npy")
    counts = Counter()
    with (ROOT / "proposals.csv").open("w") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(FIELDS)
        for i in range(0, len(rows), 10):
            key, pub, k, _, group, *_ = rows[i]
            q = by[key]
            if group == "unlocated":
                continue
            keijo = group in ("aligned", "partial")
            r = partial[key] if group == "partial" else tasks[key][1]
            assert r["hash"] == q["hash"]
            rect = r["rect"] if keijo else q["rect"]
            far = median(v // 10 for v in q["sections"] if v)
            peer = {}
            if k == 2 and key in peers:
                peer = {
                    j: v // 10 for j, v in enumerate(by[peers[key]]["sections"], 1) if v
                }
            group_rows = rows[i : i + 10]
            args = (group_rows, preds[i : i + 10], far, keijo, peer)
            base = {v[0]: v for v in propose(*args, [None] * 10)}
            refined = {
                v[0]: v
                for v in propose(*args, [extra.get(idx) for idx in range(i, i + 10)])
            }
            focused = {}
            for n in range(i, i + 10):
                _, _, _, step, _, old, _, visible = rows[n]
                if old or not visible:
                    continue
                view = preds[n].mean(0)
                if n in extra:
                    view = (view + extra[n].mean(0)) / 2
                prob = (view + focus[n]) / 2
                digits = prob.argmax(1)
                # Reject unsupported strings, even when the nearby price looks plausible.
                if max(digits[2:]) >= 10 or not np.all(digits == focus[n].argmax(1)):
                    continue
                if min(prob.max(1)) < 0.56:
                    continue
                if (
                    min(np.take_along_axis(view, digits[:, None], axis=1).flatten())
                    < 0.19
                ):
                    continue
                short = keijo and list(digits[:2]) == [10, 10]
                if not short and not (0 < digits[0] < 10 and digits[1] < 10):
                    continue
                focused[step] = (digits, round(float(min(prob.max(1))), 5), short)
            known = [r[5] for r in group_rows if r[5]]
            last = None
            for j in range(1, 11):
                existing = group_rows[j - 1][5]
                if existing is not None:
                    last = existing // 100
                    continue
                candidate = refined.get(j) or base.get(j)
                if j in base and j in refined and base[j][1] != refined[j][1]:
                    candidate = None
                if j not in refined and candidate and candidate[3] < 0.72:
                    candidate = None
                if (
                    candidate
                    and candidate[2] == "abbreviated"
                    and candidate[1] // 100 != last
                ):
                    candidate = None
                if candidate:
                    _, v, unit, conf = candidate
                elif j in focused:
                    digits, conf, short = focused[j]
                    if short:
                        # This is a unit shorthand, not a quote carried forward.
                        # Reject possible unrecognised intervening unit changes.
                        if last is None:
                            continue
                        before = next(
                            (
                                u
                                for u in range(j - 2, -1, -1)
                                if group_rows[u][5] is not None
                            ),
                            0,
                        )
                        if (
                            any(
                                group_rows[u][5] is None
                                and (
                                    not group_rows[u][-1]
                                    or min(preds[i + u].mean(0)[:2, 10]) < 0.55
                                )
                                for u in range(before + 1, j - 1)
                            )
                            and conf < 0.82
                        ):
                            continue
                        v = last * 100 + int(digits[2:] @ [10, 1])
                        unit = "abbreviated"
                    else:
                        v = int(digits @ [1000, 100, 10, 1])
                        unit = "printed"
                    center = median(known) if known else far
                    if abs(v - far) > (0.038 if k == 2 else 0.19) * far:
                        continue
                    if known and abs(v - center) > 0.032 * center:
                        continue
                    if not known and conf < 0.72:
                        continue
                    if j in peer and v != peer[j] and conf < 0.68:
                        continue
                else:
                    continue
                last = v // 100
                box = rect
                kind = rows[i + j - 1][4]
                if kind == "continuation":
                    box = bands[key]["continuation"]
                if key in splits and j > 3:
                    split = splits[key]
                    box = split["parts"][int(j <= split["n"])]
                    kind = "split"
                w.writerow(
                    [
                        key,
                        pub,
                        q["hash"],
                        " ".join(map(str, box)),
                        k,
                        j,
                        v,
                        unit,
                        conf,
                        kind,
                    ]
                )
                counts[kind, k] += 1
    print(counts, sum(counts.values()))


if __name__ == "__main__":
    run()
