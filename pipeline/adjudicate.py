"""Conservative reading rules for the 1919–21 price tables. No filled-in digits."""

import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from statistics import median

from pipeline.catalog import dump
from pipeline.export import number, rows, ticks

YEN = r"(?:[二三四五六七八九]?十[一二三四五六七八九]?)"
SEN = r"(?:[二三四五六七八九]?十[一二三四五六七八九]?|○[○一二三四五六七八九]|[一二三四五六七八九])"
EXACT = re.compile(f"({YEN})圓(?:({SEN})錢)?")
# Only a damaged unit is eligible. Digits and the zero circle can never become unit placeholders.
UNIT = re.compile(f"({YEN})([圓錢·□])({SEN})([圓錢·□]?)")
MONTH = "當中先"
ORDINALS = "一二三四五六"


def restore_unit(word):
    """Only the unit positions may change. Preserve the printed digit sequence."""
    m = UNIT.fullmatch(word)
    if not m or (m[2] != "圓") + (m[4] != "錢") != 1:
        return None
    if not m[4] and len(word) >= 8:
        return None
    return m[1] + "圓" + m[3] + "錢", ("圓" if m[2] != "圓" else "錢")


def proposal(field, header):
    raw = field["text"]
    if not raw.startswith(header):
        return None
    word = raw[2:].strip("·")
    weights = field["p"][2 + len(raw[2:]) - len(raw[2:].lstrip("·")) :]
    if not word:
        return None
    explicit = EXACT.fullmatch(word)
    inferred = None
    if not explicit:
        repaired = restore_unit(word)
        if not repaired:
            return None
        word, inferred = repaired
    if len(weights) < len(raw[2:].strip("·")):
        return None
    low = min((v for g, v in zip(word, weights) if g not in "圓錢"), default=0)
    if low < 80 or (inferred and low < 95):
        return None
    if not inferred and min(weights[: len(word)]) < 66:
        return None
    if not word.endswith("錢"):
        return None
    try:
        value = ticks(word)
    except ValueError:
        return None
    return {
        "text": word,
        "value": value,
        "score": low,
        "unit": inferred,
        "source": raw[2:].rstrip("·"),
    }


def parse(r, count):
    slots = []
    for label in MONTH:
        choices = [f for f in r["settle"] if f["text"].startswith(label + "限")]
        slots.append(
            proposal(choices[0], label + "限")
            if len(choices) == 1 and r["match"] > 3.8
            else None
        )
    for label, field in zip(ORDINALS[:count], r["sections"]):
        slots.append(proposal(field, label + "節"))
    return slots


def assess(v, peers, context):
    if not v:
        return "unread"
    if v.get("conflict"):
        return "conflict"
    price = v["value"]
    if not peers and not context:
        return "isolated"
    if peers and abs(price - median(peers)) > max(2800, median(peers) * 0.13):
        return "anomaly"
    if context and abs(price - median(context)) > max(3000, median(context) * 0.20):
        return "anomaly"
    if v["unit"]:
        if (
            len(peers) < 2
            or len(context) < 2
            or max(abs(price - median(xs)) / median(xs) for xs in (peers, context))
            > 0.095
        ):
            return "unit_review"
        return "unit_context"
    return "printed"


def reread(text):
    if text == "?":
        return {"hold": True}
    if "□" in text:
        # A reader can mark a lost unit, never a missing numeral.
        repaired = restore_unit(text)
        if not repaired:
            raise ValueError("invalid unit placeholder " + text)
        word, unit = repaired
        return {"text": word, "value": ticks(word), "source": text, "unit": unit}
    n = ticks(text)
    if n is None or n <= 0:
        raise ValueError(text)
    return {"value": n, "text": text, "source": text, "unit": None, "manual": True}


def adjudicate(pages):
    def reference(v):
        return v and not (v.get("hold") or v.get("conflict") or v["unit"])

    for i, (r, slots) in enumerate(pages):
        d = date.fromisoformat(r["day"])
        accepted = []
        status = []
        for k, v in enumerate(slots):
            if v and v.get("hold"):
                accepted.append(None)
                status.append("hold")
                continue
            if v and v.get("manual"):
                accepted.append(v)
                status.append("reread")
                continue
            peers = [
                x["value"]
                for j, x in enumerate(slots)
                if reference(x) and j != k and (j < 3) == (k < 3)
            ]
            cross = [x["value"] for j, x in enumerate(slots) if reference(x) and j != k]
            context = []
            for rn, other in pages[max(0, i - 4) : i + 5]:
                if rn == r or abs((date.fromisoformat(rn["day"]) - d).days) > 7:
                    continue
                if k < len(other) and reference(other[k]):
                    context.append(other[k]["value"])
            state = assess(v, peers or cross, context)
            status.append(state)
            accepted.append(v if state in ("printed", "unit_context") else None)
        yield r, accepted, status


def generate(ocr=Path(".cache/ocr")):
    records = []
    for header in rows("records/headers.csv"):
        if not header["day"]:
            continue
        f = ocr / (header["id"] + "-2.json")
        r = json.loads(f.read_text())
        if (
            r["pub"] != header["pub"]
            or r["id"] != header["id"]
            or r["pub"] < header["day"]
        ):
            raise ValueError(f)
        r["day"] = header["day"]
        n = int(header["count"])
        first = parse(r, n)
        second = json.loads((Path(".cache/second") / f.name).read_text())
        if second["hash"] != r["hash"]:
            raise ValueError("image mismatch")
        again = parse(second, n)
        merged = []
        for a, b in zip(first, again):
            if a and b and a["value"] != b["value"]:
                merged.append(dict(a, conflict=True))
            elif a and b:
                merged.append(a if not a["unit"] else b)
            else:
                v = a or b
                merged.append(v if v and v["score"] >= 87 else None)
        records.append((r, merged))
    records.sort(key=lambda x: x[0]["day"])
    if len({r["day"] for r, _ in records}) != len(records):
        raise ValueError("conflicting printed dates")
    stats = Counter()
    items = []
    reviews = {r["id"]: r for r in rows("records/rechecked.csv")}
    for r, slots in records:
        review = reviews.pop(r["id"], None)
        if review:
            fields = ["near", "middle", "far"] + [
                f"s{k}" for k in range(1, len(slots) - 2)
            ]
            for j, field in enumerate(fields):
                if review[field]:
                    slots[j] = reread(review[field])
    for r, slots, status in adjudicate(records):
        stats.update(status)
        if not any(slots):
            continue
        values = [v["value"] if v else None for v in slots]
        item = {
            "id": r["id"],
            "date": r["day"],
            "hash": r["hash"],
            "rect": r["rect"],
            "sections": values[3:],
            "ticks": values[:3],
            "quality": "machine",
            "volume": None,
            "raw": [v["text"] if v else "□" for v in slots[:3]],
            "readings": [v["source"] if v else None for v in slots],
            "status": status,
        }
        items.append(item)
    if reviews:
        raise ValueError("unmatched review")
    volumes = {r["date"]: r["volume"] for r in rows("records/turnover.csv")}
    for item in items:
        raw = volumes.pop(item["date"], None)
        if raw is not None:
            item["volumeRaw"] = raw
            item["volume"] = number(raw.removesuffix("石").replace("萬○", "萬"))
    if volumes:
        raise ValueError("unattached volume")
    print(len(items), "observations", stats)
    print(
        "complete candles",
        sum(None not in x["sections"] for x in items),
        "points",
        sum(any(x["sections"]) and None in x["sections"] for x in items),
    )
    return items


if __name__ == "__main__":
    out = generate()
    Path(".cache/proposals.json").write_bytes(dump(out))
