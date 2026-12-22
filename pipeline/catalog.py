"""Build a reproducible catalogue from National Library CSV extracts."""

import argparse
import csv
import hashlib
import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path


def dump(obj):
    return json.dumps(
        obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def parse(row):
    day = datetime.strptime(row["발행일"], "%Y%m%d").date().isoformat()
    url = row["원문링크"]
    match = re.fullmatch(
        r"https://(?:www\.)?nl\.go\.kr/newspaper/detail\.do\?content_id=(CNTS-[0-9]+)",
        url,
    )
    if not match:
        raise ValueError(url)
    return (match[1], day, row["신문명"], row["지면"], row["기사제목"], row["분류"])


def ingest(folder, db):
    db.execute("pragma journal_mode=wal")
    db.execute(
        "create table if not exists article(id text primary key,pub text,paper text,pos text,title text,category text)"
    )
    with db:
        db.execute("delete from article")
        for f in ["midu-index.csv", "midu-review.csv"]:
            with (folder / f).open(encoding="utf-8-sig") as stream:
                db.executemany(
                    "insert into article values(?,?,?,?,?,?)",
                    (parse(r) for r in csv.DictReader(stream)),
                )
    return db.execute(
        "select category,count(*) from article group by category"
    ).fetchall()


def index(db):
    return db.execute(
        "select * from article where category!='추가검토' order by pub,id"
    ).fetchall()


def read_release(directory):
    """Verify a single snapshot before either auditing it or exporting CSVs."""
    manifest = json.loads((directory / "manifest.json").read_bytes())
    files = manifest["files"]
    release = digest(dump(files))[:16]
    if manifest["schemaVersion"] != "1-preview" or manifest["releaseId"] != release:
        raise ValueError("invalid release manifest")
    data = {}
    for name, meta in files.items():
        raw = (directory / meta["path"]).read_bytes()
        if len(raw) != meta["bytes"] or digest(raw) != meta["sha256"]:
            raise ValueError(name)
        rows = json.loads(raw)
        if not isinstance(rows, list) or len(rows) != meta["count"]:
            raise ValueError(name)
        data[name] = rows
    return release, data


def publish(out, name, data):
    encoded = dump(data)
    key = digest(encoded)
    path = f"{name}.{key[:16]}.json"
    (out / path).write_bytes(encoded)
    return {"path": path, "sha256": key, "bytes": len(encoded), "count": len(data)}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--db", type=Path, default=Path(".cache/midu.sqlite"))
    args = p.parse_args()
    args.db.parent.mkdir(exist_ok=True, parents=True)
    with sqlite3.connect(args.db) as db:
        print(ingest(args.folder, db))
        print("주요 기사", len(index(db)))
