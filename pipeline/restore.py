"""Create a local catalogue from the exact static release bundled in this checkout."""

import argparse
import json
import sqlite3
from pathlib import Path

from pipeline.catalog import digest


def restore(db, root):
    info = json.loads((root / "manifest.json").read_text())["files"]["news"]
    data = (root / info["path"]).read_bytes()
    if digest(data) != info["sha256"]:
        raise ValueError("catalogue checksum mismatch")
    entries = json.loads(data)
    if len(entries) != info["count"]:
        raise ValueError("catalogue count mismatch")
    with db:
        db.execute(
            "create table if not exists article(id text primary key,pub text,paper text,pos text,title text,category text)"
        )
        db.executemany("insert or ignore into article values(?,?,?,?,?,?)", entries)
    return len(entries)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--db", type=Path, default=Path(".cache/midu.sqlite"))
    args = p.parse_args()
    args.db.parent.mkdir(exist_ok=True, parents=True)
    with sqlite3.connect(args.db) as db:
        print(restore(db, Path("public/data")))
