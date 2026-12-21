"""Recover missing coordinates and link additional newspaper events without assuming an issue's page order."""

import argparse
import json
import re
import sqlite3
import time
from pathlib import Path

import requests

from pipeline.bulk import DEFAULT, run, save, viewer_page
from pipeline.inventory import inventory


def add_news(db):
    rows = json.loads(Path("public/data/events.json").read_text())
    for e in rows:
        if re.match(r"^\d+면", e["position"]):
            db.execute(
                "insert or ignore into article values (?,?,?,?,?,?)",
                (
                    e["id"],
                    e["date"],
                    e["paper"],
                    e["position"],
                    e["original"],
                    "이벤트",
                ),
            )
    db.commit()
    run(db, DEFAULT, 2, None, only="이벤트")


def recover(db, include_all=False):
    inventory(db)
    for attempt in range(2):
        work = db.execute(
            """select a.id,a.pos,a.category from article a left join evidence e on e.id=a.id
        where e.id is null and (a.category!='추가검토' or ?) order by a.pub,a.id""",
            (include_all,),
        ).fetchall()
        print("remaining", len(work))
        if not work:
            break
        handled = set()
        for key, pos, _ in work:
            if key in handled:
                continue
            n = int(pos.split("면")[0])
            meta = DEFAULT / f"{key}-{n}.json"
            prev = json.loads(meta.read_text()) if meta.exists() else None
            if prev and not (DEFAULT / (prev["hash"] + ".jpg")).is_file():
                prev = None
            try:
                info, raw = viewer_page(key, n, prev)
                if key not in info["areas"]:
                    print("no coordinates", key, flush=True)
                    if prev:
                        continue
                save(DEFAULT, key, n, raw, info, prev)
                found = {
                    k
                    for k, (p, poly) in info["areas"].items()
                    if p == info["viewerPage"]
                }
                handled.update(found)
                print("recovered", key, len(found), flush=True)
            except (ValueError, requests.RequestException, OSError) as err:
                print("failed", key, str(err)[:80], flush=True)
            time.sleep(0.5)
        inventory(db)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--all", action="store_true")
    p.add_argument("--events", action="store_true")
    args = p.parse_args()
    with sqlite3.connect(".cache/midu.sqlite", timeout=40) as db:
        if args.events:
            add_news(db)
        recover(db, args.all)
