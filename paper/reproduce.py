"""Recompute paper tables offline with Python 3.10+; no network or database."""

import csv
import hashlib
import json
from collections import Counter
from itertools import groupby
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
SNAP = HERE / "snapshot"
SOURCE = SNAP if SNAP.exists() else HERE.parent / "public/data"
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
VERSION = "75b1e30b0bca8518"
BASE = "https://www.nl.go.kr/newspaper/detail.do?content_id="


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read():
    m = json.loads((SOURCE / "manifest.json").read_bytes())
    assert m["releaseId"] == VERSION
    meta = json.dumps(
        m["files"], ensure_ascii=False, separators=(",", ":"), sort_keys=True
    )
    assert digest(meta.encode())[:16] == VERSION
    data = {}
    for name, info in m["files"].items():
        raw = (SOURCE / info["path"]).read_bytes()
        assert digest(raw) == info["sha256"] and len(raw) == info["bytes"]
        data[name] = json.loads(raw)
        assert len(data[name]) == info["count"]
    return data


def write(name, columns, rows):
    with (OUT / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(columns.split())
        w.writerows(rows)


def kind(q):
    values = q.get("reported") or q["sections"]
    n = len(values) - values.count(None)
    if n < 3 or n * 2 < len(values):
        return "point"
    return "full" if n == len(values) else "partial"


def stats(rows):
    c = Counter(kind(q) for q in rows)
    return [
        len(rows),
        c["full"],
        c["partial"],
        c["point"],
        sum(q["volume"] is not None for q in rows),
    ]


def first(q):
    return q["sections"][0]


def rank(value):
    return digest(("midu-paper-v1|" + value).encode())


def counts(pairs, field):
    both = [
        (field(c), field(k))
        for c, k in pairs
        if field(c) is not None and field(k) is not None
    ]
    return [len(pairs), len(both), sum(x == y for x, y in both)]


def volume_audit(ledger, by, news):
    """Keep the 317 original issue pairs, including every abstention."""
    with (ledger / "volume-validation.csv").open() as f:
        rows = list(csv.DictReader(f))
    checks = {r["id"]: r for r in rows}
    assert len(rows) == len(checks) == 634
    for column, count in (
        ("screen_no", 634),
        ("validation_no", 634),
        ("context_no", 96),
    ):
        assert sorted(int(r[column]) for r in rows if r[column]) == list(
            range(1, count + 1)
        )
    out = []
    for r in rows:
        key = r["id"]
        q = by[key]
        assert news[key][1:3] == [r["pub"], r["paper"]]
        assert (q["hash"], q["volumeRect"]) == (
            r["hash"],
            list(map(int, r["rect"].split())),
        )
        assert r["released"] == str(q["volume"] or "") and r["before"].isdigit()
        status = (
            "hold"
            if not r["after"]
            else "keep"
            if r["after"] == r["before"]
            else "correct"
        )
        assert r["status"] == status and (status == "keep" or r["note"])
        assert (q["volumeMethod"] == "pending") == (not r["released"])
        if r["released"] != r["after"]:
            assert r["followup"] and r["context_no"]
            assert r["released"] == r["context_a"] == r["context_b"]
        else:
            assert not r["followup"]
        if not r["after"]:
            outcome = "held"
        elif not r["validation"].isdigit():
            outcome = "unread"
        elif r["validation"] == r["after"]:
            outcome = "same"
        else:
            outcome = "different"
        if outcome != "same":
            assert r["context_no"]
        assert bool(r["context_no"]) == bool(r["context_a"]) == bool(r["context_b"])
        out.append([key, r["pub"], r["paper"], status, outcome, BASE + key])
    write("volume_audit", "id pub paper status outcome url", out)
    print("volume edits", Counter(r["status"] for r in rows))
    for col in ("before", "after"):
        failed = sum(not r[col] or r[col] != r["validation"] for r in rows)
        print("volume validation", col, failed, len(rows), f"{failed / len(rows):.2%}")
    print("volume outcomes", Counter(r[4] for r in out))
    for paper in ("조선신문", "경성일보"):
        print(paper, Counter(r[4] for r in out if r[2] == paper))
    focus = [r for r in rows if r["context_no"]]
    print(
        "extended readings",
        len(focus),
        sum(
            r["context_a"].isdigit() and r["context_a"] == r["context_b"] for r in focus
        ),
    )
    print("post-validation revisions", sum(r["released"] != r["after"] for r in rows))
    return checks


def main():
    data = read()
    news = {r[0]: r for r in data["news"]}

    def pub(q):
        return news[q["id"]][1]

    raw = data["quotes"] + data["first"]
    by = {q["id"]: q for q in raw}
    ledger = HERE if SNAP.exists() else HERE.parent / "records"
    validation = volume_audit(ledger, by, news)

    def prior_volume(row):
        item = validation.get(row["id"])
        return int(item["before"]) if item else row["volume"]

    with (ledger / "print-corrections.csv").open() as f:
        changes = list(csv.DictReader(f))
    with (ledger / "price-flags-69b6301cb735fb8a.csv").open() as f:
        flags = {
            (r["id"], r["contract"], r["step"], r["jeon"]) for r in csv.DictReader(f)
        }
    print("screened disagreements", len(flags), Counter(r["field"] for r in changes))
    for r in changes:
        q = by[r["id"]]
        assert pub(q) == r["pub"] and q["hash"] == r["hash"]
        if r["field"] == "volume":
            assert prior_volume(q) == int(r["after"])
        else:
            assert (r["id"], r["contract"], r["step"], r["before"]) in flags
            col = (
                q["sessions"][int(r["contract"])]
                if q.get("sessions")
                else q["sections"]
            )
            assert col[int(r["step"]) - 1] == int(r["after"]) * 10
    assert by["CNTS-00109398542"]["volume"] == by["CNTS-00128722152"]["volume"] == 54500
    with (ledger / "price-screen.csv").open() as f:
        screened = list(csv.DictReader(f))
    with (ledger / "price-recheck.csv").open() as f:
        recheck = list(csv.DictReader(f))

    def cell(r):
        return r["id"], r["contract"], r["step"]

    old = {cell(r) for r in changes if r["field"] == "price"}
    marked = {r[:3] for r in flags}
    targets = {cell(r) for r in screened if r["cohort"] == "flag"}
    controls = {cell(r) for r in screened if r["cohort"] == "control"}
    assert targets == marked - old and not controls & marked
    assert len(controls) == 100 and len(screened) == len(targets) + len(controls)
    revisions = {cell(r): r for r in recheck}
    assert len(revisions) == len(recheck)
    for r in recheck:
        key, k, j = cell(r)
        q = by[key]
        assert q["hash"] == r["hash"] and pub(q) == r["pub"]
        col = q["sessions"][int(k)] if q.get("sessions") else q["sections"]
        assert col[int(j) - 1] == int(r["after"]) * 10
        if r["basis"] == "abbreviated":
            assert int(j) in q["abbreviated"]
            assert int(r["before"]) % 100 == int(r["after"]) % 100
            assert int(r["after"]) // 100 == int(revisions[key, k, "1"]["after"]) // 100
        else:
            assert r["basis"] == "direct" and cell(r) in targets
    print(
        "follow-up", len(targets), len(controls), Counter(r["basis"] for r in recheck)
    )
    with (ledger / "panel-corrections.csv").open() as f:
        panel = list(csv.DictReader(f))
    edits = {cell(r): r for r in panel}
    assert len(edits) == len(panel)
    assert not edits.keys() & ({cell(r) for r in changes} | revisions.keys())
    assert Counter(r["field"] for r in panel) == {
        "direct": 52,
        "average": 1,
        "abbreviated": 81,
        "volume": 59,
        "withheld": 1,
    }

    def value(r):
        key, k, j = cell(r)
        row = by[key]
        assert row["hash"] == r["hash"] and pub(row) == r["pub"]
        if r["field"] == "volume":
            return prior_volume(row)
        col = (
            row["sessions"][int(k)]
            if "sessions" in row
            else row.get("reported", row["sections"])
        )
        ticks = col[int(j) - 1]
        return ticks // 10 if ticks is not None else None

    for r in panel:
        key, k, j = cell(r)
        assert r["before"] != r["after"] and r["note"] and r["reading"]
        assert value(r) == (int(r["after"]) if r["after"] else None)
        if r["field"] == "abbreviated":
            row = by[key]
            assert int(j) in row["abbreviated"]
            assert int(r["before"]) % 100 == int(r["after"]) % 100
            assert all(
                i in row["abbreviated"] or not row["sections"][i - 1]
                for i in range(2, int(j))
            )
            assert int(r["after"]) // 100 == int(edits[key, k, "1"]["after"]) // 100
        if r["field"] == "withheld":
            assert by[key]["reported"] == [29520, None, 29300, 29750]
    with (ledger / "panel-readings.csv").open() as f:
        reads = list(csv.DictReader(f))
    cohorts = {}
    for r in reads:
        previous = edits.get(cell(r))
        observed = value(r)
        assert r["before"] == (previous["before"] if previous else str(observed or ""))
        bucket = cohorts.setdefault(r["reader"], {})
        assert cell(r) not in bucket
        bucket[cell(r)] = r["cohort"]
    assert (
        cohorts["A"]
        == cohorts["B"]
        == cohorts["D"]
        == {cell(r): r["cohort"] for r in screened if cell(r) not in revisions}
    )
    assert cohorts["C"] == cohorts["E"] and Counter(cohorts["C"].values()) == {
        "conflict": 600,
        "control": 100,
    }
    assert len(cohorts["F"]) == 418 and len({c[0] for c in cohorts["F"]}) == 120
    print("panel", len(reads), Counter(r["field"] for r in panel))
    # Count unique source cells separately from the number of editorial actions.
    previous_ids = [r["id"] for r in changes + panel if r["field"] == "volume"]
    revised_ids = (
        previous_ids
        + ["CNTS-00109398542"]
        + [
            k
            for k, r in validation.items()
            if r["released"] and r["released"] != r["before"]
        ]
    )
    print(
        "volume revisions and distinct entries", len(revised_ids), len(set(revised_ids))
    )
    c = {pub(q): q for q in data["quotes"] if q.get("sessions")}
    k = {pub(q): q for q in data["first"]}
    merged = data["merged"]
    assert len({r["date"] for r in merged}) == len(merged)
    groups = [
        (paper, [q for q in raw if news[q["id"]][2] == paper])
        for paper in ("매일신보", "조선신문", "경성일보")
    ] + [("통합", merged)]
    write(
        "coverage",
        "source n full partial point volume",
        [[name, *stats(rs)] for name, rs in groups],
    )
    years = []
    for year, items in groupby(merged, key=lambda q: q["date"][:4]):
        rows = list(items)
        years.append(
            [
                year,
                *stats(rows),
                sum(q["axis"] == "publication" for q in rows),
                sum(bool(q.get("added")) for q in rows),
            ]
        )
    write("years", "year n full partial point volume publication supplemented", years)
    pairs = [(c[d], k[d]) for d in sorted(c.keys() & k.keys())]
    write(
        "joins",
        "field n comparable same",
        [
            ["first_section", *counts(pairs, first)],
            ["volume", *counts(pairs, lambda r: r["volume"])],
        ],
    )
    frozen = [
        (a, b)
        for a, b in pairs
        if len(a["sections"]) == 10
        and a["sections"] == b["sections"]
        and None not in a["sections"]
        and prior_volume(a)
        and prior_volume(b)
    ]
    assert len(frozen) == 317 and {r["id"] for pair in frozen for r in pair} == set(
        validation
    )
    assert sum(prior_volume(a) != prior_volume(b) for a, b in frozen) == 87
    print(
        "fixed pairs",
        Counter(
            "held"
            if not a["volume"] or not b["volume"]
            else "same"
            if a["volume"] == b["volume"]
            else "different"
            for a, b in frozen
        ),
    )
    print(
        "shared volume corrections",
        sum(
            prior_volume(a) == prior_volume(b)
            and all(validation[r["id"]]["status"] == "correct" for r in (a, b))
            for a, b in frozen
        ),
    )
    comp = []
    for a, b in pairs:
        jointly = [(x, y) for x, y in zip(a["sections"], b["sections"]) if x and y]
        diff = sum(x != y for x, y in jointly)
        comp.append(
            [
                pub(a),
                a["id"],
                b["id"],
                b["date"],
                first(a),
                first(b),
                len(jointly),
                diff,
                a["volume"],
                b["volume"],
            ]
        )
    write(
        "pairs",
        "pub chosen keijo trade c_first k_first common_sections differences c_volume k_volume",
        comp,
    )
    overlap = []
    for lo, hi in [(0, 0), (1, 1), (2, 4), (5, 9), (10, 10), (0, 10)]:
        group = [r for r in comp if lo <= r[6] <= hi]
        overlap.append(
            [
                lo,
                hi,
                len(group),
                sum(r[6] for r in group),
                sum(r[7] for r in group),
                sum(r[7] > 0 for r in group) if hi else None,
            ]
        )
    assert sum(r[2] for r in overlap[:-1]) == len(pairs)
    write(
        "section_overlap",
        "min_common max_common pairs cells different_cells different_pairs",
        overlap,
    )
    print("common sections", sum(r[6] for r in comp), sum(r[7] for r in comp))
    print(
        "volume where 10 identical",
        counts(
            [
                (a, b)
                for a, b in pairs
                if a["sections"] == b["sections"] and None not in a["sections"]
            ],
            lambda r: r["volume"],
        ),
    )
    print(
        "matching",
        Counter(r.get("match") for r in merged),
        Counter(r.get("turnover") for r in merged),
    )
    print(
        "added, withheld",
        sum(len(q.get("added", [])) for q in merged),
        sum(len(q.get("disputed", [])) for q in merged),
    )
    for label, rows in [
        ("all", merged),
        ("multiple", [q for q in merged if q.get("match") == "aligned"]),
        ("one", [q for q in merged if q.get("match") == "opening"]),
    ]:
        print(label, stats(rows), Counter((kind(by[q["id"]]), kind(q)) for q in rows))
    print(
        "held price/volume",
        Counter(
            q.get("match")
            for q in merged
            if q.get("peer")
            and by[q["id"]]["volume"]
            and by[q["peer"]]["volume"]
            and by[q["peer"]]["volume"] != by[q["id"]]["volume"]
        ),
    )
    counterfactual = [by[q["id"]] if q.get("match") == "opening" else q for q in merged]
    print("reverted", stats(counterfactual))
    write(
        "sensitivity",
        "rule n full partial point volume",
        [
            [name, *stats(values)]
            for name, values in [
                ("released", merged),
                ("revert_opening", counterfactual),
                ("exclude_opening", [q for q in merged if q.get("match") != "opening"]),
            ]
        ],
    )
    gains = []
    for year in range(1926, 1936):
        linked = [
            q
            for q in merged
            if q["date"][:4] == str(year) and q.get("match") in ("opening", "aligned")
        ]
        changes = [
            q for q in linked if kind(q) != "point" and kind(by[q["id"]]) == "point"
        ]
        gains.append(
            [
                year,
                len(linked),
                len(changes),
                sum(q["match"] == "aligned" for q in changes),
                sum(q["match"] == "opening" for q in changes),
            ]
        )
    write("gains", "year linked new multiple opening", gains)
    write(
        "volume_comparison",
        "pub chosen_id keijo_id chosen_volume keijo_volume date match turnover adopted",
        [
            [
                pub(b),
                a["id"],
                b["id"],
                a["volume"],
                b["volume"],
                r["date"],
                r["match"],
                r.get("turnover"),
                r["volume"],
            ]
            for a, b in pairs
            if a["volume"] and b["volume"] and a["volume"] != b["volume"]
            for r in [next(z for z in merged if z["id"] == b["id"])]
        ],
    )
    # Draw date clusters, then mask the source pairs by a separate article-ID ordering.
    sample = sorted(c.keys() & k.keys(), key=rank)[:86]
    masked = sorted(
        [q for day in sample for q in (c[day], k[day])], key=lambda q: rank(q["id"])
    )
    with (HERE / "reread.csv").open() as f:
        readings = list(csv.DictReader(f))
    # Preserve the masked test against the pre-correction release (980df690ac8e2b4e).
    with (HERE / "adjudication.csv").open(encoding="utf-8-sig") as f:
        decisions = {int(r["blind_id"]): r for r in csv.DictReader(f)}
    assert len(decisions) == 47
    outcomes = Counter()
    audit = []
    for i, (q, r) in enumerate(zip(masked, readings, strict=True), 1):
        assert int(r["blind_id"]) == i and r["id"] == q["id"]
        trial = int(r["first_jeon"]) if r["first_jeon"] else None
        assert first(q) and first(q) % 10 == 0
        current = first(q) // 10
        decision = decisions.get(i)
        ref = int(decision["original_jeon"]) if decision else current
        status = (
            "unread" if trial is None else ("same" if trial == ref else "different")
        )
        assert (status != "same") == bool(decision)
        outcome = ""
        if decision:
            assert decision["id"] == q["id"] and decision["pub"] == pub(q)
            assert decision["reread_jeon"] == r["first_jeon"]
            assert decision["page_sha256"] == q["hash"]
            assert list(map(int, decision["rect"].split())) == q["rect"]
            assert int(decision["final_jeon"]) == current
            assert decision["basis"] in ("direct", "assisted")
            if trial is None:
                outcome = "unread_retained"
                assert current == ref
            elif ref == current:
                outcome = "reread_error"
            elif trial == current:
                outcome = "original_error"
            else:
                outcome = "both_error"
            outcomes[outcome] += 1
        audit.append(
            [
                i,
                q["id"],
                pub(q),
                news[q["id"]][2],
                ref,
                trial,
                status,
                BASE + q["id"],
                q["image"],
                q["imageSha"],
                current,
                outcome,
            ]
        )
    write(
        "audit",
        "blind_id id pub paper release_jeon reread_jeon status url crop sha256 current_jeon outcome",
        audit,
    )
    print("adjudication", outcomes, Counter(r["basis"] for r in decisions.values()))
    print("blind", Counter((r[3], r[6]) for r in audit))
    print(
        "disagreement >=10 won",
        sum(r[5] is not None and abs(r[4] - r[5]) >= 1000 for r in audit),
    )
    print(
        "paired blind",
        Counter(tuple(sorted(r[6] for r in audit if r[2] == d)) for d in sample),
    )
    print(
        "sample sources (original)",
        sum(len({r[4] for r in audit if r[2] == d}) == 1 for d in sample),
    )
    print("sample sources (current)", counts([(c[d], k[d]) for d in sample], first))
    # Preserve pairing when resampling masked readings (one cluster per issue).
    import random

    rng = random.Random(19391002)
    clusters = [
        (
            sum(r[6] == "same" for r in audit if r[2] == d),
            sum(r[6] != "unread" for r in audit if r[2] == d),
        )
        for d in sample
    ]
    ratios = []
    for _ in range(20000):
        drawn = rng.choices(clusters, k=len(clusters))
        ratios.append(sum(r[0] for r in drawn) / sum(r[1] for r in drawn))
    ratios.sort()
    print("date bootstrap, order 500 and 19500", ratios[499], ratios[19499])
    print(
        "absolute differences",
        Counter(abs(r[4] - r[5]) for r in audit if r[6] == "different"),
    )
    print(
        "coverage excluding opening",
        stats([q for q in merged if q.get("match") != "opening"]),
    )
    families = []
    for q in raw:
        if q.get("reported"):
            nums = q["reported"]
        elif q.get("sessions"):
            nums = [v for series in q["sessions"] for v in series]
        elif q.get("basis") in ("first", "average"):
            nums = q["sections"]
        else:
            nums = q["sections"] + q["ticks"]
        families.append((news[q["id"]][2], sum(v is not None for v in nums)))
    print(
        "price fields",
        {p: sum(n for paper, n in families if paper == p) for p, _ in groups[:-1]},
    )
    for r in audit:
        crop = SOURCE / r[8]
        if not crop.exists():
            crop = SOURCE.parent / r[8]
        if SNAP.exists() or crop.is_file():
            assert digest(crop.read_bytes()) == r[9]
    print("start end", merged[0]["date"], merged[-1]["date"])
    print("sources", len(news), len(raw), len(merged), len({r["date"] for r in raw}))
    print(
        "timeline",
        sum(r["timeline"] for r in data["ban"]),
        len({r["date"] for r in data["ban"] if r["timeline"]}),
        len(data["independence"]),
    )
    months = []
    for month, items in groupby(
        (q for q in data["first"] if "1929" <= q["date"] < "1931"),
        lambda q: q["date"][:7],
    ):
        qs = list(items)
        values = [first(q) for q in qs]
        check = [first(q) for q in qs if pub(q) in c and first(c[pub(q)]) == first(q)]
        months.append(
            [
                month,
                len(qs),
                min(values) / 1000,
                median(values) / 1000,
                max(values) / 1000,
                len(check),
                median(check) / 1000 if check else None,
            ]
        )
    write("months", "month n min median max matched_n matched_median", months)
    out = []
    for q in merged:
        day = q["date"]
        if not any(
            a <= day <= b
            for a, b in [
                ("1919-02-25", "1919-06-02"),
                ("1922-09-01", "1922-09-30"),
                ("1929-10-01", "1930-10-31"),
                ("1928-05-31", "1928-05-31"),
            ]
        ):
            continue
        vs = [x for x in q.get("reported", q["sections"]) if x]
        out.append(
            [
                day,
                q["id"],
                pub(q),
                q.get("peer"),
                q["axis"],
                kind(q),
                vs[0] / 1000,
                max(vs) / 1000,
                min(vs) / 1000,
                vs[-1] / 1000,
                q["volume"],
                BASE + q["id"],
            ]
        )
    write("cases", "date id pub peer axis type first high low last volume url", out)
    print(
        "contracts",
        Counter(r["kind"] for r in data["contracts"]),
        Counter(r["kind"] for r in data["estimates"]),
    )
    print(
        "events",
        Counter(r["category"] for r in data["events"]),
        Counter(q["axis"] for q in merged),
    )
    # Compute percentage comparisons from the released observations.
    px = {r[0]: r[9] for r in out}
    monthly = {r[0]: r for r in months}
    comparisons = []
    for a, b in [
        ("1919-03-05", "1919-03-17"),
        ("1922-09-19", "1922-09-22"),
        ("1922-09-22", "1922-09-25"),
    ]:
        comparisons.append(
            ["daily_last", a, b, px[a], px[b], round(100 * (px[b] / px[a] - 1), 4)]
        )
    for j, desc in [(3, "first_median"), (6, "match_median")]:
        a, b = "1929-10", "1930-10"
        start, end = monthly[a][j], monthly[b][j]
        comparisons.append([desc, a, b, start, end, round(100 * (end / start - 1), 4)])
    write("changes", "series from to start_won end_won percent", comparisons)
    print("case %", comparisons)
    print("audit denominator", len(masked), len([r for r in audit if r[6] != "unread"]))
    print(
        "audit brackets",
        Counter(
            "below1"
            if diff < 100
            else "1_to_under10"
            if diff < 1000
            else "10"
            if diff == 1000
            else "over10"
            for row in audit
            if row[6] == "different"
            for diff in [abs(row[4] - row[5])]
        ),
    )
    print("article basis", Counter(r["basis"] for r in data["events"]))
    print(
        "combined candles with volume",
        sum(kind(q) != "point" and q["volume"] is not None for q in merged),
    )
    write(
        "transition",
        "before after count",
        [
            [
                u,
                v,
                sum(
                    kind(by[q["id"]]) == u
                    and kind(q) == v
                    and q.get("match") in ("aligned", "opening")
                    for q in merged
                ),
            ]
            for u in ("full", "partial", "point")
            for v in ("full", "partial", "point")
        ],
    )
    print("status", [r["date"] for r in merged if r.get("match") == "date"])
    print("verified", VERSION)


if __name__ == "__main__":
    main()
