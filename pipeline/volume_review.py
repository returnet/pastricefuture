"""Build a local review page from the audit ledgers and archived JPEGs."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pipeline.accuracy import OUT, ledger
from pipeline.volume_audit import population
from pipeline.volume_evidence import tile


def render(out, cache):
    frame = population()
    images = out / "volume-scans"
    if cache:
        images.mkdir(exist_ok=True, parents=True)

        def save(cell):
            tile(cell, cache).save(images / (cell.key + ".png"))

        with ThreadPoolExecutor(6) as pool:
            list(pool.map(save, frame.values()))
    data = list(ledger(out / "volume-register.csv"))
    if len(data) != len(frame) or {r["id"] for r in data} != set(frame):
        raise ValueError("Incomplete volume register")
    checks = {r["id"]: r for r in ledger(out / "volume-verified.csv")}
    detail = {r["id"]: r for r in ledger(out / "volume-disputes.csv")}
    if checks.keys() != frame.keys() or detail.keys() != frame.keys():
        raise ValueError("Incomplete full-frame confirmation")
    for r in data:
        check = checks[r["id"]]
        extra = detail[r["id"]]
        if (
            r["final"] != check["comparison"]
            or r["sha256"] != check["sha256"]
            or extra["prior_reference"] != check["reference"]
            or extra["primary"] != check["outcome"]
        ):
            raise ValueError("Confirmation mismatch " + r["id"])
        r["segment"] = check["segment"]
        r["verified"] = check["outcome"]
        r["proof"] = check["reference"]
        r["readings"] = [check[key] for key in "abcd" if check[key]]
        r["additional"] = [extra[key] for key in "ef" if extra[key]]
        r["resolved"] = extra["outcome"]
        r["newref"] = extra["reference"]
        if not (images / (r["id"] + ".png")).is_file():
            raise FileNotFoundError(r["id"])
    template = Path(__file__).with_name("volume_review.html").read_text()
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    (out / "volume-review.html").write_text(template.replace("/*ROWS*/ []", body))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=Path(".cache/pages"))
    parser.add_argument(
        "--reuse-scans",
        action="store_true",
        help="Reuse local crops from a previous build",
    )
    args = parser.parse_args()
    render(OUT, None if args.reuse_scans else args.cache)
