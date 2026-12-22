import json
from pathlib import Path

import pytest

from pipeline.independence import read

DATA = Path("public/data")


def test_independence_sources_and_dates():
    files = json.loads((DATA / "manifest.json").read_text())["files"]

    def part(name):
        return json.loads((DATA / files[name]["path"]).read_text())

    prices = part("quotes") + part("first")
    events = read(prices)
    assert events == part("independence")
    assert len(events) == len({e["article"]["id"] for e in events}) == 46
    assert all("1918-09-07" <= e["date"] <= "1939-10-02" for e in events)
    assert all(e["article"]["pub"] == e["date"] for e in events)
    by_day = {e["date"]: e for e in events}
    assert "3·1운동" in by_day["1919-03-01"]["title"]
    assert by_day["1919-03-01"]["article"]["id"] == "CNTS-00135603875"
    assert "윤봉길" in by_day["1932-04-29"]["title"]
    assert by_day["1932-04-29"]["article"]["id"] == "CNTS-00093675107"
    assert "봉오동" in by_day["1920-06-07"]["title"]
    assert "청산리" in by_day["1920-10-21"]["title"]
    assert "유관순" in by_day["1919-04-01"]["title"]
    assert not any(q["date"] == "1919-04-01" for q in prices)


@pytest.mark.parametrize(
    "day,pub",
    [
        ("1909-10-26", "1909-10-26"),
        ("1939-10-03", "1939-10-03"),
        ("1919-03-01", "1919-03-02"),
    ],
)
def test_reject_outside_coverage_or_different_issue(tmp_path, day, pub):
    row = json.loads(Path("records/independence.json").read_text())[0]
    row["date"] = day
    row["article"]["pub"] = pub
    file = tmp_path / "events.json"
    file.write_text(json.dumps([row]))
    with pytest.raises(ValueError):
        read([{"date": "1918-09-07"}, {"date": "1939-10-02"}], file)
