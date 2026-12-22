"""Read a day explicitly printed in the dated rice heading."""

import re
import unicodedata
from datetime import date, timedelta

from pipeline.export import number


def as_day(pub, title):
    m = re.fullmatch(
        r"期米\(([一二三四五六七八九十廿卅]+)日\)",
        unicodedata.normalize("NFKC", title).strip().replace("卄", "廿"),
    )
    if not m:
        return
    try:
        n = number(m[1].replace("卅", "三十"))
    except ValueError:
        return
    for offset in range(8):
        d = date.fromisoformat(pub) - timedelta(days=offset)
        if d.day == n:
            return str(d)
