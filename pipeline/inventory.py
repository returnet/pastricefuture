"""Join the public issue index to actual scanned pages. One row per source article."""

import argparse
import csv
import hashlib
import json
import sqlite3
from pathlib import Path

from pipeline.bulk import DEFAULT


def inventory(db, cache=DEFAULT, verify=False):
    db.execute(
        "create table if not exists scans(path text primary key, stamp integer, hash text, n integer, bytes integer, verified integer)"
    )
    db.execute(
        "create table if not exists evidence(id text primary key,path text,page integer,polygon text)"
    )
    db.execute("create index if not exists evidence_path on evidence(path)")
    catalog = {r[0] for r in db.execute("select id from article")}
    existing = {
        r[0]: r[1:]
        for r in db.execute("select path,stamp,verified,hash,bytes from scans")
    }
    changed = 0
    checked = set()
    linked_ids = {row[0] for row in db.execute("select id from evidence")}
    for p in sorted(cache.glob("CNTS-*.json")):
        stamp = p.stat().st_mtime_ns
        prev = existing.pop(p.stem, None)
        r = json.loads(p.read_text())
        if "areas" not in r:
            if verify and prev:
                raise ValueError(f"missing page index: {p}")
            continue
        image = cache / (r["hash"] + ".jpg")
        if not image.is_file():
            if verify:
                raise FileNotFoundError(image)
            continue
        # Recheck the actual JPEG once per hash, even when the index did not
        # change. Only the database update can be skipped on a verified run.
        if verify and image not in checked:
            with image.open("rb") as file:
                if hashlib.file_digest(file, "sha256").hexdigest() != r["hash"]:
                    raise ValueError(image)
            checked.add(image)
        size = image.stat().st_size
        if (
            prev
            and prev[0] == stamp
            and (not verify or prev[1])
            and prev[2] == r["hash"]
            and prev[3] == size
            and p.stem.rsplit("-", 1)[0] in linked_ids
        ):
            continue
        db.execute("delete from evidence where path=?", (p.stem,))
        db.execute(
            "insert or replace into scans values(?,?,?,?,?,?)",
            (
                p.stem,
                stamp,
                r["hash"],
                r["viewerPage"],
                size,
                int(verify),
            ),
        )
        for key, (n, xy) in r["areas"].items():
            # Nine Sidae Ilbo articles and one Maeil Sinbo article use scan 4 for printed page 6.
            # Only use coordinates for the inspected, explicitly matched articles.
            linked = (
                key == r["id"]
                and n == 6
                and r["viewerPage"] == 4
                and key
                in {
                    "CNTS-00094300399",
                    "CNTS-00093384331",
                    "CNTS-00093385121",
                    "CNTS-00093385958",
                    "CNTS-00093385953",
                    "CNTS-00093388364",
                    "CNTS-00093397245",
                    "CNTS-00093386757",
                    "CNTS-00093390886",
                    "CNTS-00093397252",
                }
            )
            if key not in catalog or (n != r["viewerPage"] and not linked):
                continue
            if (
                min(min(a, b) for a, b in xy) < 0
                or max(a for a, b in xy) > r["width"] + 50
                or max(b for a, b in xy) > r["height"] + 50
            ):
                continue
            db.execute(
                "insert or replace into evidence values(?,?,?,?)",
                (key, p.stem, r["viewerPage"], json.dumps(xy)),
            )
        changed += 1
        if changed % 100 == 0:
            db.commit()
    if verify and existing:
        raise FileNotFoundError(cache / (min(existing) + ".json"))
    # Some issue indexes return an empty table of contents. Use the reviewed
    # coordinates only for the exact image, leaving supplied polygons intact.
    reviews = Path("records/page-review.csv")
    if reviews.is_file():
        with reviews.open() as stream:
            for record in csv.DictReader(stream):
                if record["id"] not in catalog:
                    continue
                db.execute(
                    """insert or ignore into evidence
                 select ?,path,n,? from scans where path=? and hash=? and n=?""",
                    (
                        record["id"],
                        record["polygon"],
                        record["page_id"],
                        record["sha256"],
                        int(record["viewer_page"]),
                    ),
                )
    db.commit()
    print(
        "new or checked",
        changed,
        "total scans, distinct, verified, GB",
        db.execute(
            "select count(*),count(distinct hash),sum(verified),round(sum(bytes)*1e-9,3) from scans"
        ).fetchone(),
    )
    print(
        db.execute(
            """select category,count(*),count(e.id) from article a left join evidence e on e.id=a.id group by 1"""
        ).fetchall()
    )


def extend(db):
    groups = json.loads(Path(".cache/extgroups.json").read_text())
    db.executemany(
        "insert or ignore into article values (?,?,?,?,?,?)",
        (row for group in groups for row in group),
    )
    db.commit()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--verify", action="store_true")
    p.add_argument("--extend", action="store_true")
    args = p.parse_args()
    with sqlite3.connect(".cache/midu.sqlite") as db:
        if args.extend:
            extend(db)
        inventory(db, verify=args.verify)
