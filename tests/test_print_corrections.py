import csv
from collections import Counter
from pathlib import Path

from pipeline.catalog import read_release


def test_revised_cells_and_page_identity():
    _, data = read_release(Path("public/data"))
    quotes = {q["id"]: q for q in data["first"] + data["quotes"]}
    issues = {a[0]: a[1] for a in data["news"]}
    with Path("records/price-flags-69b6301cb735fb8a.csv").open() as f:
        flags = {
            (r["id"], r["contract"], r["step"], r["jeon"]) for r in csv.DictReader(f)
        }
    with Path("records/print-corrections.csv").open() as f:
        changes = list(csv.DictReader(f))
    with Path("records/volume-validation.csv").open() as f:
        revised = {r["id"]: r for r in csv.DictReader(f)}
    seen = set()
    assert Counter(r["field"] for r in changes) == {"price": 101, "volume": 44}
    for r in changes:
        key = r["id"]
        cell = key, r["contract"], r["step"]
        assert cell not in seen and r["before"] != r["after"]
        seen.add(cell)
        q = quotes[key]
        assert (issues[key], q["hash"]) == (r["pub"], r["hash"])
        assert r["reading"].replace("·", "") == r["after"].translate(
            str.maketrans("0123456789", "〇一二三四五六七八九")
        )
        if r["field"] == "volume":
            if key in revised:
                assert revised[key]["before"] == r["after"]
            else:
                assert q["volume"] == int(r["after"])
            continue
        assert (*cell, r["before"]) in flags
        k, j = int(r["contract"]), int(r["step"]) - 1
        row = q["sessions"][k] if q.get("sessions") else q["sections"]
        assert row[j] == int(r["after"]) * 10
        if k == 2:
            assert row == q["sections"]
        if q.get("sessions"):
            assert row[q["steps"][k] - 1] == q["ticks"][k]
        else:
            assert row[0] == q["ticks"][2]


def test_agreement_cannot_replace_a_printed_price():
    _, data = read_release(Path("public/data"))
    n = {a[0]: a[1] for a in data["news"]}
    m = {n[r["id"]]: r for r in data["merged"] if r.get("peer")}
    assert m["1927-06-02"]["sections"][0] == 35210
    assert m["1927-09-06"]["match"] == "price"
    assert m["1928-02-17"]["match"] == "price"
