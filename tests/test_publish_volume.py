import json
from collections import Counter

from PIL import Image

from pipeline.catalog import read_release
from pipeline.publish_volume import BASE, LIVE, generate


def test_chart_reproduces_frozen_turnover_and_preserves_all_prices(tmp_path):
    (sheet,) = LIVE.glob("volume-*.webp")
    assert generate(tmp_path, sheet=sheet.read_bytes()) == "59c3f3507fefb093"
    assert {p.name for p in tmp_path.iterdir()} == {p.name for p in LIVE.iterdir()}
    for p in tmp_path.iterdir():
        assert p.read_bytes() == (LIVE / p.name).read_bytes()
    _, baseline = read_release(BASE)
    files = json.loads((LIVE / "manifest.json").read_bytes())["files"]
    changes = Counter()
    slots = []
    for feed in ("first", "quotes", "merged"):
        current = json.loads((LIVE / files[feed]["path"]).read_bytes())
        for a, b in zip(baseline[feed], current, strict=True):
            assert without_turnover(a) == without_turnover(b)
            if feed == "merged":
                if b.get("turnover") == "conflict":
                    assert b["volume"] is None
                    changes["conflicts"] += 1
                changes["reported"] += b["volume"] is not None
            elif a["volume"] != b["volume"]:
                assert b["volume"] > 0 and b["volumeMethod"] == "review"
                if a["volume"] is not None:
                    changes["corrected"] += 1
                else:
                    sha, i = b["volumeProof"]
                    assert sheet.name == f"volume-{sha}.webp"
                    slots.append(i)
    assert changes == {"conflicts": 288, "reported": 3543, "corrected": 344}
    assert sorted(slots) == list(range(184))
    with Image.open(sheet) as im:
        for i in slots:
            x, y = i % 50 * 48, i // 50 * 544
            assert im.crop((x, y, x + 48, y + 544)).convert("L").getextrema()[0] < 200


def without_turnover(row):
    return {
        k: v for k, v in row.items() if not k.startswith("volume") and k != "turnover"
    }
