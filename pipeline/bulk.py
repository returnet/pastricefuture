"""Collect the public viewer's requested newspaper pages without its adjacent-page prefetch."""

import argparse
import collections
import concurrent.futures
import hashlib
import json
import re
import shutil
import sqlite3
import threading
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from pipeline.fetch import verify

BASE = "https://viewer.nl.go.kr"
DEFAULT = Path(".cache/pages")


class Pause(Exception):
    pass


def outline(html, cno):
    current = re.search(r"var currentPage\s*=\s*(\d+)", html)
    if not current:
        raise ValueError("missing viewer page")
    areas = {}
    for idx, region, key in re.findall(
        r"tocListSelect\('(\d+)',\s*'([(),\d ]+)=(CNTS-\d+)'", html
    ):
        pts = [tuple(map(int, xy)) for xy in re.findall(r"\((\d+),(\d+)\)", region)]
        if len(pts) >= 3:
            areas[key] = [int(idx), pts]
    shown = int(current[1])
    maximum = re.search(r'var vol_maxpage\s*=\s*"(\d+)"', html)
    if cno in areas and (not maximum or 1 <= areas[cno][0] <= int(maximum[1])):
        shown = areas[cno][0]
    # 1926-11-21 Maeil Sinbo. The TOC says 6, but the scan at page 4
    # contains the exact title 期米 二十日 and matches the article polygon.
    if cno == "CNTS-00094300399" and areas.get(cno, [None])[0] == 6:
        shown = 4
    return {"viewerPage": shown, "areas": areas}


def viewer_page(cno, page, existing=None):
    if not re.fullmatch(r"CNTS-\d+", cno) or page <= 0:
        raise ValueError(cno)
    # The archive links this article to the 2/28 issue. Enter through the
    # 1937-03-04 front page and require the exact article in its own TOC.
    issue = "CNTS-00118383474" if cno == "CNTS-00118382841" else cno
    with requests.Session() as s:
        s.headers.update(
            {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36"
            }
        )

        def get(url, data=None):
            if not url.startswith(BASE + "/"):
                raise ValueError("unexpected address")
            r = s.request(
                "GET" if data is None else "POST",
                url,
                data=data,
                timeout=(12, 65),
                allow_redirects=False,
            )
            if r.status_code in (403, 429, 503):
                raise Pause(r.status_code)
            if r.status_code != 200:
                raise ValueError("HTTP " + str(r.status_code))
            s.headers["Referer"] = url
            r.encoding = "utf-8"
            return r

        start = get(BASE + "/nlmivs/viewWonmun_js.jsp?cno=" + issue)
        m = re.search(r'location.href\s*=\s*"([^"]+)', start.text)
        if not m:
            raise ValueError("viewer link")
        form_page = get(urljoin(start.url, m[1]))
        form = BeautifulSoup(form_page.text, "html.parser").select_one("form#frmIdMain")
        if not form:
            raise ValueError("viewer missing")
        data = {i["name"]: i.get("value", "") for i in form.select("input[name]")}
        if data.get("cno") != issue:
            raise ValueError("wrong cno")
        # Match the public HTML viewer submission, including its article index.
        data["ax"] = "Y"
        view = get(urljoin(form_page.url, form["action"]), data)
        info = outline(view.text, cno)
        if issue != cno:
            if cno not in info["areas"] or info["areas"][cno][0] != page:
                raise ValueError("missing article in alternate issue")
            info["issueAnchor"] = issue
            if existing and existing.get("issueAnchor") != issue:
                existing = None
        page = info["viewerPage"]
        if existing and existing.get("viewerPage", existing["page"]) == page:
            return info, None
        r = get(
            BASE + f"/nlmivs/view_image.jsp?cno={issue}&vol=0&page={page}&twoThreeYn=N"
        )
        if "image/" not in r.headers.get("Content-Type", "") or not r.content.endswith(
            b"\xff\xd9"
        ):
            raise ValueError("not a complete JPEG")
        return info, r.content


def groups(db):
    by = collections.defaultdict(list)
    for row in db.execute(
        "select * from article order by category='추가검토',category!='인천기미',id"
    ):
        _cno, day, paper, pos, _title, _cat = row
        n = int(pos.split("면")[0])
        by[(day, paper, n)].append(row)

    def priority(item):
        (day, paper, n), rows = item
        near = abs(int(day[:4]) * 12 + int(day[5:7]) - 1919 * 12 - 12)
        primary = rows[0][-1] != "추가검토"
        if primary and paper == "매일신보" and n == 2 and day < "1923":
            return (0, near, day)
        if primary and day.startswith("1925-09"):
            return (1, 0, day)
        if primary:
            return (2, 0, day)
        if any(re.search("仁川|인천|朝取", r[4]) for r in rows):
            return (3, 0, day)
        return (4, 0, day)

    return sorted(by.items(), key=priority)


def saved(cache, rows, n, verify_hash=False):
    for r in rows:
        p = cache / f"{r[0]}-{n}.json"
        if p.exists():
            info = json.loads(p.read_text())
            f = cache / (info["hash"] + ".jpg")
            if (
                info["id"] == r[0]
                and info["page"] == n
                and f.is_file()
                and f.stat().st_size > 0
            ):
                if (
                    verify_hash
                    and hashlib.sha256(f.read_bytes()).hexdigest() != info["hash"]
                ):
                    continue
                return r[0]
    return None


def save(cache, cno, n, raw, viewer, previous):
    if raw is None:
        size = 0
        info = previous
    else:
        size = len(raw)
        info = verify(raw)
        info.update(id=cno, page=n, bytes=size)
        photo = cache / (info["hash"] + ".jpg")
        tmp = cache / f"{cno}-{n}.download"
        tmp.write_bytes(raw)
        tmp.replace(photo)
    info.update(viewer)
    meta = cache / f"{cno}-{n}.json"
    part = meta.with_suffix(".part")
    part.write_text(json.dumps(info))
    part.replace(meta)
    return size


def run(db, cache, workers, limit, only=None):
    work = groups(db)
    todo = []
    for key, rows in work:
        if only and rows[0][-1] != only:
            continue
        known = saved(cache, rows, key[2])
        if known:
            meta = json.loads((cache / f"{known}-{key[2]}.json").read_text())
            if "viewerPage" in meta:
                continue
            rows = sorted(rows, key=lambda row: row[0] != known)
        todo.append((key, rows))
    todo = todo[:limit]
    print("groups", len(work), "todo", len(todo), flush=True)
    cache.mkdir(exist_ok=True, parents=True)
    stop = threading.Event()
    lock = threading.Lock()
    last = [0.0]

    def job(item):
        (day, paper, n), rows = item
        for attempt in range(3):
            if stop.is_set():
                return
            if shutil.disk_usage(cache).free < 30 * 1024**3:
                stop.set()
                return ("paused", "disk")
            cno = rows[min(attempt, len(rows) - 1)][0]
            try:
                with lock:
                    time.sleep(max(0, last[0] + 0.40 - time.monotonic()))
                    last[0] = time.monotonic()
                if stop.is_set():
                    return
                meta = cache / f"{cno}-{n}.json"
                prev = json.loads(meta.read_text()) if meta.exists() else None
                if prev and not (cache / (prev["hash"] + ".jpg")).exists():
                    prev = None
                viewer, raw = viewer_page(cno, n, prev)
                size = save(cache, cno, n, raw, viewer, prev)
                return ("ok", cno, n, day, paper, size)
            except Pause as e:
                stop.set()
                return ("paused", cno, str(e))
            except (ValueError, requests.RequestException, OSError) as e:
                if attempt == 2:
                    return ("error", cno, n, day, paper, str(e)[:140])
                time.sleep(2**attempt)

    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        results = pool.map(job, todo)
        for i, result in enumerate(results):
            if result:
                print(i + 1, *result, flush=True)
    if stop.is_set():
        raise SystemExit("paused")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=6, choices=range(1, 9))
    p.add_argument("--limit", type=int)
    args = p.parse_args()
    with sqlite3.connect(".cache/midu.sqlite") as db:
        run(db, DEFAULT, args.workers, args.limit)
