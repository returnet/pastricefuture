"""Collect only the requested page actually displayed by the public viewer."""

import argparse
import asyncio
import hashlib
import io
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from PIL import Image
from playwright.async_api import Error as BrowserError
from playwright.async_api import async_playwright

PILOT = [
    "CNTS-00094086481:2",
    "CNTS-00094086558:2",
    "CNTS-00094260296:4",
    "CNTS-00118699296:6",
    "CNTS-00088346616:8",
]


def matches(url, n):
    u = urlsplit(url)
    return (
        u.scheme == "https"
        and u.netloc == "viewer.nl.go.kr"
        and u.path == "/nlmivs/view_image.jsp"
        and parse_qs(u.query).get("page") == [str(n)]
    )


def verify(raw):
    with Image.open(io.BytesIO(raw)) as im:
        if im.format != "JPEG" or min(im.size) < 800:
            raise ValueError("원본 해상도 확인 필요")
        im.verify()
        return {
            "hash": hashlib.sha256(raw).hexdigest(),
            "width": im.width,
            "height": im.height,
        }


async def collect(browser, job, cache):
    cno, n = job.split(":")
    if not re.fullmatch(r"CNTS-\d+", cno) or not n.isdigit():
        raise ValueError(job)
    output = cache / (cno + "-" + n + ".json")
    if output.exists():
        prev = json.loads(output.read_text())
        f = cache / (prev["hash"] + ".jpg")
        if (
            f.exists()
            and prev["id"] == cno
            and prev["page"] == int(n)
            and hashlib.sha256(f.read_bytes()).hexdigest() == prev["hash"]
        ):
            return
    page = await browser.new_page(
        viewport={"width": 1440, "height": 960}, locale="ko-KR"
    )
    try:
        async with page.expect_response(
            lambda r: matches(r.url, n), timeout=140000
        ) as selected:
            await page.goto(
                "https://viewer.nl.go.kr/nlmivs/viewWonmun_js.jsp?cno=" + cno,
                wait_until="commit",
            )
        response = await selected.value
        if response.status in (403, 429, 503):
            raise PermissionError(response.status)
        if response.status != 200:
            raise ValueError(response.status)
        raw = await asyncio.wait_for(response.body(), 90)
        info = verify(raw)
        info.update(id=cno, page=int(n))
        (cache / (info["hash"] + ".jpg")).write_bytes(raw)
        tmp = output.with_suffix(".part")
        tmp.write_text(json.dumps(info))
        tmp.replace(output)
        print(job, info["hash"][:8], flush=True)
    finally:
        await page.close()


async def run(ids, workers, cache):
    cache.mkdir(exist_ok=True, parents=True)
    sem = asyncio.Semaphore(workers)
    stopped = asyncio.Event()
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel="chrome")

        async def job(cno):
            async with sem:
                for attempt in range(2):
                    if stopped.is_set():
                        return cno
                    try:
                        await collect(browser, cno, cache)
                        return None
                    except PermissionError as e:
                        print("중지", cno, e, flush=True)
                        stopped.set()
                        return cno
                    except (OSError, BrowserError, ValueError) as e:
                        print(cno, str(e), flush=True)
                        if attempt == 0:
                            await asyncio.sleep(4)
                return cno

        failed = list(
            filter(
                None, await asyncio.gather(*(job(cno) for cno in dict.fromkeys(ids)))
            )
        )
        await browser.close()
        if failed:
            raise SystemExit(failed)


def tasks(db, month, paper=None):
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise ValueError(month)
    matches = db.execute(
        "select id,pos from article where pub like ? and category='인천기미' and (? is null or paper=?) order by pub,id",
        (month + "-%", paper, paper),
    )
    return [
        cno + ":" + pos.split("면")[0]
        for cno, pos in matches
        if re.match(r"^\d+면", pos)
    ]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("ids", nargs="*")
    p.add_argument("--month")
    p.add_argument("--paper")
    p.add_argument("--limit", type=int)
    p.add_argument("--db", type=Path, default=Path(".cache/midu.sqlite"))
    p.add_argument("--workers", type=int, default=2, choices=range(1, 5))
    p.add_argument("--cache", type=Path, default=Path(".cache/pages"))
    args = p.parse_args()
    if args.month:
        if args.ids:
            p.error("기사 번호와 월 중 하나만 선택하세요")
        with sqlite3.connect(args.db) as db:
            args.ids = tasks(db, args.month, args.paper)
        if not args.ids:
            p.error("일치하는 기사 없음")
    elif args.paper:
        p.error("신문 선택에는 발행월이 필요합니다")
    ids = (args.ids or PILOT)[: args.limit]
    print(len(ids), "개 작업")
    asyncio.run(run(ids, args.workers, args.cache))
