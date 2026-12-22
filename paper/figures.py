"""Draw the analytical figures directly from the replicated tables."""

import base64
import csv
from datetime import date
from pathlib import Path

P = Path(__file__).resolve().parent
TMP = P.parent / ".cache/paper"
TMP.mkdir(parents=True, exist_ok=True)


def read(name):
    with (P / f"results/{name}.csv").open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write(name, h, items, w=740):
    css = 'text {font-family:"Times New Roman","Apple SD Gothic Neo","Noto Sans CJK KR",sans-serif;fill:#111;font-size:16px;} .num{font-weight:700;}'
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><style>{css}</style><rect width="{w}" height="{h}" fill="white"/>'
        + "".join(items)
        + "</svg>"
    )
    (TMP / (name + ".html")).write_text(
        '<!doctype html><meta charset="utf-8"><style>body{margin:0}</style>' + svg
    )


def rect(x, y, w, h, color):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>'


def label(x, y, s, align="middle", style=""):
    return f'<text x="{x}" y="{y}" text-anchor="{align}" class="{style}">{s}</text>'


def line(x0, y0, x1, y1, col="#cdcdcd", w=1, dash=""):
    return f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y1}" stroke="{col}" stroke-width="{w}" stroke-dasharray="{dash or "none"}"/>'


def dot(x, y, r=3.5, fill="#111"):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="#111" stroke-width="1.4"/>'


def tick(x, y):
    return line(x - 6, y, x + 6, y, "#111", 1.6) + line(x, y - 6, x, y + 6, "#111", 1.6)


def axes(steps, y, end, unit="원/석"):
    items = [label(10, 17, unit, "start")]
    for k, v in enumerate(steps):
        items += [
            line(47, y(v), end, y(v), "#111" if k == 0 else "#ccc"),
            label(38, y(v) + 5, v, "end"),
        ]
    return items


def charts():
    items = []
    for j, (key, day) in enumerate(
        [
            ("00094066453", "2월 27일　4월물"),
            ("00094066831", "3월 5일　5월물"),
            ("00094067710", "3월 17일　5월물"),
        ]
    ):
        uri = base64.b64encode((P / f"figures/CNTS-{key}.png").read_bytes()).decode()
        items += [
            label(120 + 250 * j, 19, day),
            f'<image x="{j * 250}" y="31" width="239" height="190" href="data:image/png;base64,{uri}"/>',
        ]
    write("heads", 224, items)
    items = [label(6, 19, "관측 수 (일)", "start")]
    for j, (key, col) in enumerate(
        zip(("완전 캔들", "부분 캔들", "점"), ("#111", "#888", "#ddd"))
    ):
        items.extend(
            [
                rect(418 + 119 * j, 7, 13, 13, col),
                label(438 + 119 * j, 19, key, "start"),
            ]
        )
    for n in range(0, 301, 100):
        y = 234 - 0.61 * n
        items.extend([line(39, y, 735, y), label(31, y + 4, n, "end")])
    for j, r in enumerate(read("years")):
        x = 46 + 31.5 * j
        y = 234
        for key, col in zip(("full", "partial", "point"), ("#111", "#888", "#ddd")):
            h = int(r[key]) * 0.61
            y -= h
            items.append(rect(x, y, 21, h, col))
        if j % 2 == 0 or j == 21:
            items.append(
                label(x + 10, 254, r["year"] if j in (0, 21) else r["year"][2:])
            )
    write("coverage", 260, items)
    y = lambda v: 242 - (float(v) - 12) * 10.9
    items = axes([12, 16, 20, 24, 28], y, 727) + [
        line(313, 13, 347, 13, "#111", 2.4),
        dot(330, 13),
        label(354, 18, "경성일보 전체", "start"),
        line(510, 13, 548, 13, "#111", 1.5, "5 3"),
        dot(528, 13, 3.8, "white"),
        label(554, 18, "두 신문 일치 표본", "start"),
    ]
    items.append(line(382, 36, 382, 242, "#aaa"))
    series = [[], []]
    for j, r in enumerate(read("months")):
        x = 56 + j * 28.55
        items.append(line(x, y(r["max"]), x, y(r["min"]), "#777", 1.35))
        for i, (pts, key) in enumerate(zip(series, ["median", "matched_median"])):
            pts.append((x + (-2 if i == 0 else 2), y(r[key])))
        if j % 3 == 0:
            items.append(
                label(
                    x,
                    264,
                    r["month"].replace("-", ".") if j % 12 == 0 else r["month"][5:],
                )
            )
    for j, pts in enumerate(series):
        ps = " ".join(f"{a},{b}" for a, b in pts)
        dash = 'stroke-dasharray="6 4"' if j else ""
        items.append(
            f'<polyline points="{ps}" stroke="#111" fill="none" stroke-width="{1.5 if j else 2.4}" {dash}/>'
        )
        for x, v in pts:
            items.append(dot(x, v, 3.4, "white" if j else "#111"))
    write("medians", 270, items)
    cases = read("cases")
    from reproduce import read as snapshot

    d = snapshot()
    raw = {q["id"]: q for q in d["quotes"] + d["first"]}
    m = next(r for r in d["merged"] if r["date"] == "1928-05-31")
    x = lambda n: 76 + (n - 1) * 70
    y = lambda v: 192 - (v - 27.25) * 546
    items = axes([27.25, 27.30, 27.35, 27.40, 27.45, 27.50], y, 731) + [
        dot(277, 16, 7, "white"),
        label(290, 21, "경성일보", "start"),
        tick(409, 16),
        label(424, 21, "조선신문", "start"),
    ]
    for i, v in enumerate(m["sections"], 1):
        xx = x(i)
        items.append(label(xx, 215, str(i) + "절"))
        a, b = raw[m["id"]]["sections"][i - 1], raw[m["peer"]]["sections"][i - 1]
        if a:
            items.append(dot(xx, y(a / 1000), 7, "white"))
        if b:
            items.append(tick(xx, y(b / 1000)))
        if not v:
            items.append(label(xx, 155, "결측"))
        if v:
            items.append(label(xx, y(v / 1000) - 15, f"{v / 1000:.2f}"))
    write("sections", 222, items)
    for mode in ["september", "ban", "halt"]:
        if mode == "september":
            r = [q for q in cases if q["date"].startswith("1930-09")]
            x = lambda q: 61 + (q - 1) * 11.7
            y = lambda a: 212 - (a - 15) * 36
            items = axes([15, 16, 17, 18, 19, 20], y, 415)
            items.extend(
                [
                    line(x(2), 28, x(2), 212, "#555", 1.5, "4 4"),
                    label(x(2) + 6, 46, "9월 2일 보도", "start"),
                ]
            )
            for q in r:
                items.append(dot(x(int(q["date"][-2:])), y(float(q["first"]))))
            for j in (1, 5, 10, 15, 20, 25, 30):
                items.append(label(x(j), 235, str(j)))
            items.append(label(410, 255, "9월 거래일", "end"))
        if mode == "ban":
            r = [q for q in cases if "1922-09-15" <= q["date"] <= "1922-09-28"]
            x = lambda q: 64 + (q - 15) * 26
            y = lambda v: 211 - (v - 19) * 26
            items = axes([19, 20, 21, 22, 23, 24, 25], y, 417)
            items += [label(410, 21, "▲ 동아일보 발행일", "end")]
            for j in [23, 25]:
                items.append(label(x(j), 43, "▲"))
            for q in r:
                xx = x(int(q["date"][-2:]))
                items += [
                    line(xx, y(float(q["high"])), xx, y(float(q["low"])), "#222", 1.8),
                    dot(xx, y(float(q["last"])), 4.5),
                ]
            for j in (15, 17, 19, 21, 23, 25, 28):
                items.append(label(x(j), 235, str(j)))
            items.append(label(410, 255, "9월 거래일", "end"))
        if mode == "halt":
            r = [q for q in cases if "1919-02-25" <= q["date"] <= "1919-06-02"]
            x = lambda q: 55 + 3.58 * (date.fromisoformat(q) - date(1919, 2, 25)).days
            y = lambda v: 211 - (v - 30) * 17.3
            items = [
                rect(
                    x("1919-03-20"), 38, x("1919-06-01") - x("1919-03-20"), 173, "#eee"
                )
            ] + axes([30, 32, 34, 36, 38, 40], y, 415)
            items.extend(
                [
                    line(x("1919-03-01"), 40, x("1919-03-01"), 211, "#444", 1.4, "4 3"),
                    label(86, 60, "3·1운동", "start"),
                    label(265, 113, "휴회"),
                    label(265, 140, "3.20 – 6.01"),
                ]
            )
            for q in r:
                xx = x(q["date"])
                yy = y(float(q["last"]))
                if q["date"] < "1919-03":
                    items.append(dot(xx, yy, 3.5, "white"))
                elif q["date"] < "1919-06":
                    items.append(dot(xx, yy))
                else:
                    items.append(rect(xx - 4, yy - 4, 8, 8, "#111"))
            for dt in ["03-01", "04-01", "05-01", "06-02"]:
                items.append(label(x("1919-" + dt), 235, dt.replace("-", ".")))
            items.append(label(410, 255, "1919년", "end"))
        write(mode, 260, items, 428)


if __name__ == "__main__":
    charts()
