"""Build the Ban Bok-chang timeline and bibliography from the reviewed corpus."""

import csv
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path("records")
PAGE = {
    "isi": 146,
    "ii-2024": 49,
    "ii-people": 59,
    "ii-history": 36,
    "kdi-2009": 32,
    "background": 146,
}
ORIGINAL = {
    "isi": "仁取盛衰記（29）米屋の子守が一躍成金に　豪勢な結婚披露",
    "mag2": "長安 『才子佳人』, 榮華와 興亡記",
    "ma1934": "『運命과 死生觀』 座談會",
    "mag-1929": "百萬長者가 沒落한 實話",
    "mag-1935": "金鑛柱式으로 巨富가 된 이들",
    "gaebyeok": "仁川아 너는 엇더한 都市?(2)",
    "byeol": "米豆取引所의 秘密內幕",
}


def build(root=ROOT):
    with (root / "ban-modern.tsv").open(encoding="utf-8", newline="") as f:
        versions = list(csv.DictReader(f, delimiter="\t"))
    modern = {r["key"]: r for r in versions}
    if len(modern) != len(versions):
        raise ValueError("duplicate translation")
    with (root / "ban-bokchang.csv").open(encoding="utf-8-sig", newline="") as f:
        sources = list(csv.DictReader(f))
    result = []
    for r in sources:
        key = r["key"]
        # No filesystem paths, screenshots, or third-party PDFs in the static release.
        item = {k: v for k, v in r.items() if k not in ("extra", "local")}
        if urlsplit(r["url"]).scheme != "https" or not urlsplit(r["url"]).netloc:
            raise ValueError(key)
        if key in PAGE:
            item["url"] = r["url"].split("#")[0] + "#page=" + str(PAGE[key])
        if key == "1922021600209204009":
            item["title"] = "미신친목총회 후속 보도"
        if key in ORIGINAL:
            item["original"] = ORIGINAL[key]
        item["timeline"] = r["category"] == "인물" and r["scope"] in (
            "당대 신문",
            "당대 잡지",
        )
        if item["timeline"]:
            date.fromisoformat(r["date"])
        if r["scope"] in ("당대 신문", "당대 잡지", "후대 신문"):
            version = modern.pop(key)
            if not version["text"].strip() or version["kind"] not in (
                "사진",
                "명단",
                "본문",
                "표제",
                "좌담",
                "소설",
            ):
                raise ValueError(key)
            item.update(modern=version["text"], kind=version["kind"])
        result.append(item)
    if modern or len({x["key"] for x in result}) != len(result):
        raise ValueError("inconsistent bibliography")
    return result


def clippings(path=Path("artifacts/ban/newspapers"), dest=Path("public/clippings")):
    """Rebuild only the National Library excerpts already in the local collection."""
    import json

    from PIL import Image

    from pipeline.catalog import digest

    index = dest / "sources.json"
    catalog = json.loads(index.read_text())
    for row in build():
        key = row["key"]
        if not row["timeline"] or not key.startswith("CNTS-"):
            continue
        src = path / (row["date"].replace("-", "") + "-" + key + ".json")
        meta = json.loads(src.read_text())
        scan = path / meta["scan"]
        if meta["id"] != key or digest(scan.read_bytes()) != meta["sha256"]:
            raise ValueError(key)
        xy = meta["polygon"]
        rect = [*map(min, zip(*xy)), *map(max, zip(*xy))]
        out = dest / (key + ".webp")
        with Image.open(scan) as page:
            page.crop(tuple(rect)).convert("L").save(out, quality=85)
        catalog[key] = {
            "hash": meta["sha256"],
            "rect": rect,
            "imageSha": digest(out.read_bytes()),
        }
    index.write_text(json.dumps(catalog, indent=2) + "\n")


if __name__ == "__main__":
    clippings()
