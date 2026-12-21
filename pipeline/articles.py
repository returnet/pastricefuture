"""Save lossless text-table regions and article references for subsequent transcription."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv

from pipeline.bulk import DEFAULT

cv.setNumThreads(1)
CLIPS = Path(".cache/columns")


def column(row):
    key, pub, paper, title, page, hashval, poly = row
    target = CLIPS / (key + ".json")
    if (
        target.is_file()
        and target.with_suffix(".png").is_file()
        and json.loads(target.read_text())["hash"] == hashval
    ):
        return
    pts = json.loads(poly)
    x, y = map(min, zip(*pts))
    b, t = map(max, zip(*pts))
    a = cv.imread(str(DEFAULT / (hashval + ".jpg")), cv.IMREAD_GRAYSCALE)
    rect = [
        max(0, x - 35),
        max(0, y - 35),
        min(b + 35, a.shape[1]),
        min(t + 35, a.shape[0]),
    ]
    clip = a[rect[1] : rect[3], rect[0] : rect[2]]
    if clip.size < 1000:
        return
    cv.imwrite(str(target.with_suffix(".png")), clip, [cv.IMWRITE_PNG_COMPRESSION, 1])
    target.write_text(
        json.dumps(
            {
                "id": key,
                "pub": pub,
                "paper": paper,
                "title": title,
                "viewerPage": page,
                "hash": hashval,
                "rect": rect,
            },
            ensure_ascii=False,
        )
    )


def extract(db):
    CLIPS.mkdir(exist_ok=True)
    work = db.execute("""select a.id,pub,paper,title,e.page,s.hash,e.polygon from article a join evidence e on e.id=a.id join scans s on e.path=s.path
        where (category not in ('추가검토','추가 경제면') or title like '%仁川%' or title like '%인천%') and pub >= '1916-01-01'
        order by paper='조선신문' desc, pub """).fetchall()
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(column, work))
    print("article regions", len(work))


if __name__ == "__main__":
    with sqlite3.connect(".cache/midu.sqlite") as db:
        extract(db)
