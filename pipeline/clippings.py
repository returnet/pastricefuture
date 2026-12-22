"""Export the verified article regions used in the reading room."""

import json
import sqlite3
from pathlib import Path

from PIL import Image

from pipeline.bulk import DEFAULT
from pipeline.catalog import digest

ARTICLES = (
    "CNTS-00094068520",
    "CNTS-00094086481",
    "CNTS-00094090551",
    "CNTS-00094104446",
    "CNTS-00094225332",
    "CNTS-00099266257",
    "CNTS-00094981202",
    "CNTS-00094989140",
    "CNTS-00094993562",
)


def export(db, dest):
    dest.mkdir(exist_ok=True)
    index = dest / "sources.json"
    catalog = json.loads(index.read_text()) if index.exists() else {}
    for key in ARTICLES:
        sha, poly = db.execute(
            "select hash,polygon from evidence join scans using(path) where id=? and verified=1",
            (key,),
        ).fetchone()
        file = DEFAULT / (sha + ".jpg")
        if digest(file.read_bytes()) != sha:
            raise ValueError(key)
        pts = json.loads(poly)
        rect = [*map(min, zip(*pts)), *map(max, zip(*pts))]
        out = dest / (key + ".webp")
        with Image.open(file) as page:
            if not (
                0 <= rect[0] < rect[2] <= page.width
                and 0 <= rect[1] < rect[3] <= page.height
            ):
                raise ValueError(rect)
            page.crop(tuple(rect)).convert("L").save(out, quality=85)
        catalog[key] = {"hash": sha, "rect": rect, "imageSha": digest(out.read_bytes())}
    (dest / "sources.json").write_text(json.dumps(catalog, indent=2) + "\n")


if __name__ == "__main__":
    with sqlite3.connect("file:.cache/midu.sqlite?mode=ro", uri=True) as db:
        export(db, Path("public/clippings"))
