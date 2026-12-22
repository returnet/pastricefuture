"""Calculate provisional dates separately from transcribed contract records."""

import calendar
import csv
import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path

EXCLUSIONS = Path("records/contract-exclusions.csv")


def exclusions():
    with EXCLUSIONS.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def calendar_target(year, month, kind):
    """Empirical patterns in the reviewed sample, not an exchange rulebook."""
    last = calendar.monthrange(year, month)[1]
    days = [date(year, month, i) for i in range(1, last + 1)]
    days = [d for d in days if d.weekday() != 6]
    if kind == "listing":
        # The new year and pre-1935 October regularly start late.
        start = 4 if month == 1 else 2 if month == 10 and year < 1935 else 1
        return next(d for d in days if d.day >= start)
    if kind != "expiry":
        raise ValueError(kind)
    if month == 12:
        return max(d for d in days if d.day <= 20)
    if month == 4 and year >= 1929:
        days = [d for d in days if d.day != 29]
    return days[-2]


def headline_day(pub, title):
    from pipeline.export import number

    title = unicodedata.normalize("NFKC", title).replace("卄", "廿")
    match = re.match(r"期米\(([一二三四五六七八九十廿卅]+)日(?:前[場塲])?\)", title)
    if match:
        try:
            n = number(match[1].replace("卅", "三十"))
        except ValueError:
            return None
        for lag in range(1, 4):
            day = date.fromisoformat(pub) - timedelta(days=lag)
            if day.day == n:
                return day
    return None


def sessions(quotes, news):
    # A publication-axis point alone does not date a session. Some unpriced
    # sessions have a dated Keijo table or an Incheon caption on the same page.
    result = {}
    captions = set()
    titles = {r[0]: r[4] for r in news}
    halted = set()
    for _, pub, paper, pos, title, *_ in news:
        if paper == "조선신문" and re.search("仁川期米|朝取期米", title):
            captions.add((pub, pos.split()[0]))
    for key, pub, paper, pos, title, *_ in news:
        if paper != "경성일보" and not (
            paper == "조선신문" and (pub, pos.split()[0]) in captions
        ):
            continue
        day = headline_day(pub, title)
        if (
            day
            and re.search("仁川|仁取|朝取", title)
            and re.search("停止|休|中止|解合|破綻", title)
        ):
            halted.add(day)
        if day and not re.search("停止|休|中止|解合|破綻|大阪|東京|大豆", title):
            result.setdefault(day, ("header", key))
    for row in quotes:
        trade = row.get("trade") if row.get("basis") == "publication" else row["date"]
        if trade and any(
            any(row.get(k) or []) for k in ("ticks", "sections", "reported")
        ):
            day = date.fromisoformat(trade)
            printed = re.search(r"仁川期米\D{0,5}([0-9]{1,2})日", titles[row["id"]])
            if printed and int(printed[1]) != day.day:
                continue
            result[day] = ("price", row["id"])
    return {
        d: value for d, value in result.items() if d not in halted and d.weekday() != 6
    }


def spacing(day, kind, confirmed):
    """Reject implausible distances. Never use an estimate as a new anchor."""
    for delta in (-1, 1):
        index = day.year * 12 + day.month - 1 + delta
        y, m = divmod(index, 12)
        other = confirmed.get((f"{y:04}-{m + 1:02}", kind))
        if other:
            gap = abs((day - other).days)
            if kind == "listing":
                lo, hi = (26, 36) if 1 in (day.month, other.month) else (27, 33)
            elif 12 in (other.month, day.month):
                lo, hi = (19, 23) if 11 in (other.month, day.month) else (39, 43)
            else:
                lo, hi = 28, 33
            if not lo <= gap <= hi:
                return False
    opposite = "expiry" if kind == "listing" else "listing"
    partner = confirmed.get((day.isoformat()[:7], opposite))
    if partner:
        gap = (day - partner).days * (1 if kind == "expiry" else -1)
        lo, hi = (18, 19) if day.month == 12 else (23, 29)
        if not lo <= gap <= hi:
            return False
    return True


def estimate(contracts, quotes, news, events):
    confirmed = {
        (r["date"][:7], r["kind"]): date.fromisoformat(r["date"]) for r in contracts
    }
    observed = sessions(quotes, news)
    limits = exclusions()
    # Do not infer normal trading in a month flagged by new suspension reports.
    blocked = {
        e["date"][:7]
        for e in events
        if e["category"] == "market"
        and re.search("휴회|휴장|거래 중단|파탄|폐장|거래 정지", e["title"])
        and "쌀 선물은 거래" not in e["title"]
    }
    months = sorted({q["date"][:7] for q in quotes})
    if not months or not observed:
        return []
    start, end = min(q["date"] for q in quotes), max(q["date"] for q in quotes)
    articles = {a[0]: a for a in news}
    results = []
    for mo in months:
        if mo in blocked or any(
            r["start"] <= mo <= (r["end"] or "9999-12") for r in limits
        ):
            continue
        year, month = map(int, mo.split("-"))
        for kind in ("listing", "expiry"):
            if (mo, kind) in confirmed:
                continue
            day = calendar_target(year, month, kind)
            if kind == "listing" and month == 1:
                # Do not let a late first surviving issue shift the date past the 6th.
                while day not in observed and day.day < 6:
                    day += timedelta(days=1)
            if day not in observed or not start <= day.isoformat() <= end:
                continue
            if not spacing(day, kind, confirmed):
                continue
            basis, source = observed[day]
            if kind == "listing":
                rule = "월초 첫 개장 후보일"
                if month == 1:
                    rule = "연초 4~6일 중 개장 기록이 가장 이른 날"
                elif month == 10 and year < 1935:
                    rule = "당시 10월 전환 사례에 따라 2일 이후 첫 개장 후보일"
            elif month == 12:
                rule = "12월 납회 사례에 따라 20일 또는 그 직전 개장 후보일"
            elif month == 4 and year >= 1929:
                rule = "4월 납회 사례에 따라 29일을 제외한 월말 두 번째 개장 후보일"
            else:
                rule = "월말에서 거꾸로 센 두 번째 개장 후보일"
            note = f"{rule}을 기준으로 계산했습니다."
            if kind == "expiry" and (mo, "listing") in confirmed:
                start_day = confirmed[mo, "listing"]
                note += f" 이달 {start_day.day}일에 확인된 월물 전환에서 {(day - start_day).days}일 뒤입니다."
            if kind == "listing" and (mo, "expiry") in confirmed:
                end_day = confirmed[mo, "expiry"]
                note += f" 이달 {end_day.day}일에 확인된 당한 만기에서 {(end_day - day).days}일 전입니다."
            if kind == "expiry" and year < 1925:
                note += " 이 시기에는 확인된 만기일이 없어 1925년 이후의 패턴을 적용했습니다."
            results.append(
                {
                    "date": day.isoformat(),
                    "kind": kind,
                    "month": None,
                    "proof": [],
                    "estimate": {
                        "basis": basis,
                        "source": source,
                        "pub": articles[source][1],
                        "paper": articles[source][2],
                        "pos": articles[source][3],
                    },
                    "note": note,
                }
            )
    return results
