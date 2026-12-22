"""Build hand-curated, publication-dated events. No price inference from news."""

import argparse
import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path

SOURCE = (
    "https://www.nl.go.kr/newspaper/asset/newspaper_lod/시대별_02_일제강점기_csv.zip"
)
ARCHIVE_SHA = "5cd7c2003cd5bb966920d08dc2d13563a1d27a942e4520f14970e88792d90138"
CURATED = Path("records/events.csv")
PUBLIC = Path("public/data/events.json")
CATEGORIES = {"market", "economy", "society"}


# Pin the announcement and the subsequent closure report to the last surviving
# price. Publication dates continue to govern search, citation and replay.
TRANSITION = {"CNTS-00094981202", "CNTS-00094989140"}
LAST_QUOTE = "1939-10-02"

TEXT_CHECKED = {
    *TRANSITION,
    "CNTS-00094993562",
    "CNTS-00095000737",
    "CNTS-00094068004",
    "CNTS-00094068520",
    "CNTS-00094068567",
    "CNTS-00094073300",
    "CNTS-00094073367",
    "CNTS-00094073435",
}


def event(row):
    id_ = row["id"]
    if not re.fullmatch("CNTS-[0-9]{11}", id_):
        raise ValueError(id_)
    pub = datetime.strptime(row["pub"], "%Y%m%d").date()
    if (
        pub.strftime("%Y%m%d") != row["pub"]
        or not "19161015" <= row["pub"] <= "19400303"
    ):
        raise ValueError(row["pub"])
    if row["category"] not in CATEGORIES:
        raise ValueError(row["category"])
    for key in ("paper", "position", "headline", "title", "summary"):
        if not row[key].strip():
            raise ValueError(f"{id_} missing {key}")
    return {
        "id": id_,
        "date": pub.isoformat(),
        **({"chartDate": LAST_QUOTE} if id_ in TRANSITION else {}),
        "category": row["category"],
        "paper": row["paper"],
        "position": row["position"],
        "title": row["title"],
        "original": " · ".join(x for x in (row["headline"], row["subtitle"]) if x),
        "summary": row["summary"],
        "url": "https://www.nl.go.kr/newspaper/detail.do?content_id=" + id_,
        "basis": "article" if id_ in TEXT_CHECKED else "headline",
    }


def build(rows):
    result = sorted((event(r) for r in rows), key=lambda r: (r["date"], r["id"]))
    if len({x["id"] for x in result}) != len(result):
        raise ValueError("duplicate article")
    if any(n > 3 for n in Counter(x["date"] for x in result).values()):
        raise ValueError("more than three headlines per publication day")
    return result


def field(raw):
    return " / ".join(json.loads(raw)) if raw else ""


def verify(rows, path):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != ARCHIVE_SHA:
            raise ValueError("unrecognized archive revision")
    want = {r["id"]: r for r in rows}
    seen = set()
    csv.field_size_limit(32000000)
    with (
        zipfile.ZipFile(path) as archive,
        archive.open("시대별2_일제강점기.csv") as data,
    ):
        reader = csv.reader(io.TextIOWrapper(data, encoding="utf-8-sig", newline=""))
        header = next(reader)
        mapping = {
            k: header.index(field_name)
            for k, field_name in (
                ("id", "uri"),
                ("pub", "issued"),
                ("paper", "newspaperKorName"),
                ("position", "newsposition"),
                ("headline", "label"),
                ("subtitle", "remainderOfTitle"),
            )
        }
        for index, raw in enumerate(reader, 1):
            src = raw[mapping["id"]]
            id_ = (
                src[2:-2] if src.startswith('["') and src.endswith('"]') else field(src)
            )
            if id_ not in want:
                continue
            if id_ in seen:
                raise ValueError(f"duplicate source {id_}")
            for key, col in mapping.items():
                if field(raw[col]) != want[id_][key]:
                    raise ValueError(f"{id_}: {key} differs from source")
            seen.add(id_)
    if index != 6491649 or seen != set(want):
        raise ValueError((index, set(want) - seen))
    print("Verified", len(seen), "articles against", index, "CSV rows")


def read():
    with CURATED.open(encoding="utf-8", newline="") as fp:
        return list(csv.DictReader(fp))


def publish(events, path=PUBLIC):
    raw = (
        json.dumps(events, ensure_ascii=False, separators=(",", ":")) + "\n"
    ).encode()
    path.parent.mkdir(exist_ok=True, parents=True)
    part = path.with_suffix(".tmp")
    part.write_bytes(raw)
    part.replace(path)
    return raw


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--verify", type=Path, metavar="ERA_ZIP")
    args = p.parse_args()
    rows = read()
    events = build(rows)
    if args.verify:
        verify(rows, args.verify)
    publish(events)
    print(len(events), Counter(e["category"] for e in events))
