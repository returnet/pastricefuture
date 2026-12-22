"""Check source-to-release links without promoting OCR results to confirmed prices."""

import sqlite3
from collections import Counter
from pathlib import Path

from pipeline import ban, contract_dates, events
from pipeline.catalog import digest, read_release
from pipeline.contract_estimates import estimate
from pipeline.export import ticks
from pipeline.independence import read as independence
from pipeline.merge import build as merge


def audit(db, root):
    release, data = read_release(root / "data")
    if data["events"] != events.build(events.read()) or data["ban"] != ban.build():
        raise ValueError("published sources differ from reviewed records")
    verified = contract_dates.read()
    for expected, row in zip(verified, data["contracts"], strict=True):
        for source, proof in zip(expected["proof"], row["proof"], strict=True):
            image = proof["image"]
            source.update(image=image, imageSha=digest((root / image).read_bytes()))
        if expected != row:
            raise ValueError("contract date evidence " + row["date"])
    keys = {r[0]: r[1:] for r in data["news"]}
    sources = dict(
        db.execute(
            "select id, hash from evidence join scans using(path) where verified=1"
        )
    )
    missing = set(keys) - sources.keys()
    if db.execute("""select hash from evidence join scans using(path) join article using(id)
        group by hash having count(distinct pub)>1 or count(distinct paper)>1""").fetchone():
        raise ValueError("inconsistent issue or paper for a scan")
    for e in data["events"]:
        if e["id"] not in sources or keys[e["id"]][:2] != [e["date"], e["paper"]]:
            raise ValueError(e["id"])
    from pipeline.morning import read as morning
    from pipeline.restoration import load
    from pipeline.volume import attach

    bulletins, first = morning(db)
    expected_sessions = {q["id"]: q for q in bulletins + first}
    recovered = {q["id"]: q for q in load(db)}
    attach(data["quotes"] + data["first"], data["news"], root / "data", check=True)
    if data["merged"] != merge(data["quotes"], data["first"], data["news"]):
        raise ValueError("merged observations differ from sources")
    counts = Counter()
    images = set()
    for group in ("quotes", "first"):
        dates = [q["date"] for q in data[group]]
        if sorted(set(dates)) != dates:
            raise ValueError(group)
        for q in data[group]:
            key = q["id"]
            if q["hash"] != sources.get(key):
                raise ValueError("source mismatch " + key)
            if digest((root / q["image"]).read_bytes()) != q["imageSha"]:
                raise ValueError("crop " + key)
            images.add(q["image"])
            if "1919-03-20" <= q["date"] < "1919-06-02":
                raise ValueError("price inside suspension " + key)
            # Keep the original price-only ledgers independent from the volume overlay.
            if "volumeProof" in q:
                q = {k: v for k, v in q.items() if not k.startswith("volume")}
                q["volume"] = None
            if q.get("sessions") or group == "first":
                original = expected_sessions.pop(key)
                if original != {
                    k: v for k, v in q.items() if k not in ("image", "imageSha")
                }:
                    raise ValueError("changed morning record " + key)
            if q.get("reported"):
                original = recovered.pop(key)
                if any(q[k] != v for k, v in original.items()):
                    raise ValueError("restored price or provenance changed " + key)
                counts["reported"] += sum(x is not None for x in q["reported"])
            if q.get("status"):
                for value, state, raw in zip(
                    q["ticks"] + q["sections"], q["status"], q["readings"], strict=True
                ):
                    if value is None:
                        if state in (
                            "printed",
                            "unit_context",
                            "reread",
                            "contract_scan",
                        ):
                            raise ValueError(key)
                        continue
                    raw = raw.strip("·")
                    if state == "unit_context":
                        from pipeline.adjudicate import restore_unit

                        fixed = restore_unit(raw)
                        if not fixed:
                            raise ValueError(key)
                        raw = fixed[0]
                    if ticks(raw) != value:
                        raise ValueError("amount " + key)
                    counts[state] += 1
    if expected_sessions:
        raise ValueError("missing morning observations")
    if recovered:
        raise ValueError("unpublished restored observations")
    if data["independence"] != independence(data["quotes"] + data["first"]):
        raise ValueError("independence events differ from reviewed records")
    expected = estimate(
        data["contracts"], data["quotes"] + data["first"], data["news"], data["events"]
    )
    if data["estimates"] != expected:
        raise ValueError(
            "contract estimates differ from current sessions or exclusions"
        )
    pages, size = db.execute("""select count(*),sum(bytes) from (
    select distinct hash,bytes from evidence join scans using(path) where verified=1)""").fetchone()
    print(
        "release",
        release,
        "pages",
        pages,
        "bytes",
        size,
        "articles",
        len(keys),
        "missing",
        len(missing),
    )
    print(
        "price evidence",
        len(images),
        "events",
        len(data["events"]),
        "amount checks",
        dict(counts),
    )
    if missing:
        raise ValueError("missing article locations " + str(sorted(missing)[:8]))


if __name__ == "__main__":
    with sqlite3.connect("file:.cache/midu.sqlite?mode=ro", uri=True) as db:
        audit(db, Path("public"))
