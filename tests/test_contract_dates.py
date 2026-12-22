import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pytest

from pipeline.catalog import digest
from pipeline.contract_dates import read

PUBLIC = Path("public")


def test_contract_dates_and_source_evidence():
    records = read()
    files = json.loads((PUBLIC / "data/manifest.json").read_text())["files"]

    def part(name):
        return json.loads((PUBLIC / "data" / files[name]["path"]).read_text())

    assert Counter(r["kind"] for r in records) == {"expiry": 94, "listing": 182}
    market = {q["date"] for name in ["quotes", "first"] for q in part(name)}
    months = {day[:7] for day in market}
    assert all(row["date"][:7] in months for row in records)
    assert "1924-09-01" not in market
    assert "1924-09-01" in {r["date"] for r in records}
    assert not any(r["date"] == "1919-12-31" for r in records)
    assert not any(r["date"] == "1928-11-30" for r in records)
    assert not any(r["date"] == "1920-05-01" for r in records)
    expiry, listing = (
        {r["date"][:7] for r in records if r["kind"] == kind}
        for kind in ("expiry", "listing")
    )
    assert (len(expiry & listing), len(expiry - listing), len(listing - expiry)) == (
        72,
        22,
        110,
    )
    assert len(months - expiry - listing) == 48
    assert "1927-06" not in listing  # 표제 일자와 발회 시황이 상충
    dates = {r["date"]: r for r in records}
    march = dates["1927-03-01"]
    assert march["month"] == 5
    assert [p["id"] for p in march["proof"]] == [
        "CNTS-00094309285",
        "CNTS-00119932037",
    ]
    assert all(p["pub"] == "1927-03-02" for p in march["proof"])
    assert dates["1923-07-02"]["month"] == 9
    assert dates["1923-10-02"]["month"] is None
    assert dates["1936-12-01"]["proof"][-1]["id"] == "CNTS-00118358539"
    assert dates["1937-07-30"]["kind"] == "expiry"
    assert dates["1937-07-01"]["kind"] == "listing"
    assert dates["1921-04-01"]["month"] == 6
    assert dates["1928-11-29"]["proof"][-1]["id"] == "CNTS-00099266257"
    catalog = {a[0]: a[1:4] for a in part("news")}
    paths = set()
    released = part("contracts")
    for event in released:
        for proof in event["proof"]:
            path = PUBLIC / proof.pop("image")
            assert digest(path.read_bytes()) == proof.pop("imageSha")
            assert path not in paths
            paths.add(path)
            if proof["id"] in catalog:
                assert catalog[proof["id"]] == [
                    proof["pub"],
                    proof["paper"],
                    proof["pos"],
                ]
    assert released == records
    assert paths == set((PUBLIC / "contract-dates").glob("*.webp"))


@pytest.mark.parametrize("defect", ["missing", "duplicate", "date", "type", "id"])
def test_contract_dates_reject_unverified_rows(defect, tmp_path):
    row = read()[0]
    data = [row]
    if defect == "missing":
        row["proof"] = []
    elif defect == "duplicate":
        data.append(row)
    elif defect == "date":
        row["proof"][0]["pub"] = (
            date.fromisoformat(row["date"]) - timedelta(days=1)
        ).isoformat()
    elif defect == "type":
        row["kind"] = "estimated"
    else:
        row["proof"][0]["id"] = ""
    file = tmp_path / "bad.json"
    file.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        read(file)
