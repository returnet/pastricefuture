"""Build a versioned second reading without altering the frozen publication.

The frame includes potential but unreported fields. A null in the output
is not by itself evidence of an OCR miss. Double-counting derived candles
or a merged price would also bias the denominator.
"""

import csv
import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from pipeline.archive import raw_prices
from pipeline.catalog import read_release

BASE = "75b1e30b0bca8518"
OUT = Path("artifacts/accuracy")
MONTHS = ("당한", "중한", "선한")


@dataclass
class Cell:
    key: str
    paper: str
    pub: str
    chart_date: str
    field: str
    month: str
    step: int
    original: int | None
    value: int | None
    unit: str
    sha: str
    rect: str
    method: str

    @property
    def identity(self):
        return self.key, self.field, self.month, self.step

    @property
    def volume(self):
        return self.field == "거래량"


def frame(data):
    news = {n[0]: n for n in data["news"]}
    out = {}
    for q in data["quotes"] + data["first"]:
        key = q["id"]
        pub, paper = news[key][1:3]
        fields = list(raw_prices(q))
        if q.get("basis") == "first" and len(fields) == 1:
            fields.extend(
                ("선한", f"전장 제{step}절", step, None, None, "outside_first_crop")
                for step in range(2, 11)
            )
        fields.append(
            (
                None,
                "거래량",
                0,
                q.get("volume"),
                None,
                q.get("volumeMethod", "baseline"),
            )
        )
        for month, field, step, value, _, status in fields:
            vol = field == "거래량"
            if vol and q.get("volumeRect"):
                rect = q["volumeRect"]
            else:
                rect = q.get("parts", q["rect"])
            cell = Cell(
                key,
                paper,
                pub,
                q["date"],
                field,
                month or "",
                step or 0,
                value,
                value,
                "석" if vol else "원/1000",
                q["hash"],
                json.dumps(rect, separators=(",", ":")),
                status,
            )
            if cell.identity in out:
                raise ValueError(cell.identity)
            out[cell.identity] = cell
    return out


def ledger(path):
    with path.open(encoding="utf-8-sig") as stream:
        yield from csv.DictReader(stream)


def put(cell, r, val, method):
    rect = list(map(int, r["rect"].split()))
    x, y, u, v = rect
    if not (
        0 <= x < u
        and 0 <= y < v
        and (val is not None and val > 0 or val is None and method == "context_hold")
        and (
            "confidence" not in r
            or r.get("evidence") == "glyph_check"
            and r["confidence"] == ""
            or 0 <= float(r["confidence"]) <= 1
        )
    ):
        raise ValueError(r)
    if (cell.sha, cell.pub) != (r["hash"], r["pub"]):
        raise ValueError(cell.identity)
    cell.value = val
    cell.rect = json.dumps(rect, separators=(",", ":"))
    cell.method = method


def apply(cells, prices, volumes):
    seen = set()
    for r in prices:
        k, j = int(r["contract"]), int(r["step"])
        if not 0 <= k <= 2 or not 1 <= j <= 10:
            raise ValueError(r)
        keijo = r["evidence"] in (
            "aligned",
            "partial",
            "continuation",
            "realigned",
            "glyph_check",
            "mark_check",
        )
        field = f"전장 제{j}절" if keijo else "전장 절별 가격"
        c = cells[r["id"], field, MONTHS[k], j]
        price = int(r["jeon"])
        if (
            c.value is not None
            or not 1000 <= price < 10000
            or r["unit"] not in ("printed", "abbreviated")
        ):
            raise ValueError(c.identity)
        if r["unit"] == "abbreviated" and not keijo:
            raise ValueError(c.identity)
        put(c, r, 10 * price, "reread_" + r["unit"])
        seen.add(c.identity)
    check_units(cells)
    for r in volumes:
        c = cells[r["id"], "거래량", "", 0]
        before = int(r["before"]) if r["before"] else None
        if (
            c.identity in seen
            or c.value != before
            or (r["source"] == "gap") != (before is None)
        ):
            raise ValueError(c.identity)
        put(c, r, int(r["seok"]), "reread_" + r["source"])
        seen.add(c.identity)


def check_units(cells):
    for c in cells.values():
        if c.method == "reread_abbreviated":
            prev = (
                cells[c.key, f"전장 제{j}절", c.month, j].value
                for j in range(c.step - 1, 0, -1)
            )
            unit = next((v // 1000 for v in prev if v), None)
            if unit != c.value // 1000:
                raise ValueError("unconfirmed unit " + str(c.identity))


def build():
    version, data = read_release(Path("public/data"))
    if version != BASE:
        raise ValueError("Expected " + BASE)
    cells = frame(data)
    apply(
        cells,
        ledger(Path("records/section-second-pass.csv")),
        ledger(Path("records/volume-second-pass.csv")),
    )
    return cells


def revised():
    cells = build()
    apply(cells, ledger(Path("records/section-followup.csv")), [])
    for r in ledger(Path("records/maeil-followup.csv")):
        month = int(r["contract"])
        if not 0 <= month < 3:
            raise ValueError(r)
        c = cells[r["id"], "장입가격", MONTHS[month], 0]
        if c.value is not None or r["basis"] not in ("char_pair", "supported"):
            raise ValueError(c.identity)
        put(c, r, int(r["ticks"]), r["basis"])
    seen = set()
    for r in ledger(Path("records/section-context.csv")):
        j = int(r["step"])
        c = cells[r["id"], f"전장 제{j}절", "선한", j]
        old = int(r["before"]) if r["before"] else None
        val = int(r["after"]) if r["after"] else None
        if (
            c.identity in seen
            or old != c.value
            or c.original is not None
            or (r["reason"] == "hold") != (val is None)
            or old == val
        ):
            raise ValueError(c.identity)
        put(c, r, val, "context_hold" if val is None else "context")
        seen.add(c.identity)
    return cells


def correct_after_audit(cells):
    """Apply confirmed corrections only after scoring the frozen sample."""
    seen = set()
    for r in ledger(Path("records/accuracy-corrections.csv")):
        j = int(r["step"])
        field = (
            "전장 절별 가격"
            if (r["id"], "전장 절별 가격", "선한", j) in cells
            else f"전장 제{j}절"
        )
        c = cells[r["id"], field, "선한", j]
        val = int(r["after"])
        if (
            c.identity in seen
            or c.original is not None
            or c.value != int(r["before"])
            or c.value == val
            or not r["reason"].strip()
            or val % 10
            or not 10000 <= val < 100000
        ):
            raise ValueError(c.identity)
        put(c, r, val, "post_audit")
        seen.add(c.identity)
    check_units(cells)
    return cells


def fingerprint(cells):
    body = [(key, c.sha, c.value, c.rect, c.method) for key, c in sorted(cells.items())]
    return hashlib.sha256(json.dumps(body, separators=(",", ":")).encode()).hexdigest()


def export(cells):
    OUT.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    with (OUT / "observations.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "기사ID",
                "신문",
                "발행일",
                "차트 기준일",
                "항목",
                "월물",
                "절",
                "종전",
                "재판독 반영",
                "단위",
                "지면 SHA-256",
                "영역",
                "방식",
                "원문",
            ]
        )
        for c in cells.values():
            w.writerow(
                [
                    c.key,
                    c.paper,
                    c.pub,
                    c.chart_date,
                    c.field,
                    c.month,
                    c.step or "",
                    c.original,
                    c.value,
                    c.unit,
                    c.sha,
                    c.rect,
                    c.method,
                    "https://www.nl.go.kr/newspaper/detail.do?content_id=" + c.key,
                ]
            )
            tag = "volume" if c.volume else "price"
            counts[tag + "_slots"] += 1
            counts[tag + "_before"] += int(c.original is not None)
            counts[tag + "_after"] += int(c.value is not None)
            counts[tag + "_changed"] += int(
                c.original is not None and c.original != c.value
            )
    summary = {"base": BASE, "sha256": fingerprint(cells), **counts}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    print(export(correct_after_audit(revised())))
