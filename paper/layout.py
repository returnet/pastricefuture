"""Build the paginated two-column edition from the cited manuscript."""

import base64
import re
from pathlib import Path

from markdown_it import MarkdownIt

P = Path(__file__).resolve().parent
out = P.parent / "output/pdf"
out.mkdir(parents=True, exist_ok=True)
md = MarkdownIt().enable("table")
parts = [""] + (P / "manuscript.md").read_text().strip().split("\n---\n")


def embed(m):
    img = (P / m[1]).read_bytes()
    return 'src="data:image/png;base64,' + base64.b64encode(img).decode() + '"'


def html(s):
    text = re.sub(r'src="(figures/[^"]+)"', embed, md.render(s.strip()))
    text = re.sub(r"<p>(<img .*?>)</p>", r"<figure>\1</figure>", text)
    text = text.replace("<h3>표 ", '<h3 class="table">표 ').replace(
        "<h3>그림 ", '<h3 class="graph">그림 '
    )
    return re.sub(r"\[(사\d+|문\d+)\]", r"<sup>[\1]</sup>", text)


def split(k, key):
    s = parts[k]
    i = s.index(key)
    return s[:i], s[i:]


def cols(a, b=None):
    if b is None:
        return '<div class="columns">' + html(a) + "</div>"
    return (
        '<div class="spread"><div>' + html(a) + "</div><div>" + html(b) + "</div></div>"
    )


def wide(a):
    return '<div class="wide">' + html(a) + "</div>"


def combine(*ks):
    return "\n\n".join(parts[i] for i in ks)


def cutfig(i, cap):
    a, b = split(i, cap)
    c = b.split("\n\n", 3)
    return a, "\n\n".join(c[:3]), c[3] if len(c) == 4 else ""


def sections():
    top, summary = split(1, "### 자료판")
    first, second = split(2, "### 1.2")
    title, ab = top.split("### 초록")
    yield (
        '<div class="title">'
        + html(title)
        + '</div><div class="abstract">'
        + html("### 초록" + ab)
        + "</div>"
        + cols(first)
        + wide(summary)
    )
    intro, details = split(4, "### 표 2")
    yield cols(second + "\n\n" + parts[3] + "\n\n" + intro)
    a, fig, b = cutfig(5, "### 그림 1")
    yield cols(details, a + b) + wide(fig)
    yield cols(parts[6], parts[7])
    yield cols(parts[8], parts[9])
    a, fig, b = cutfig(10, "### 그림 2")
    yield cols(a + b) + wide(fig)
    yield cols(parts[11])
    a, fig, b = cutfig(12, "### 그림 3")
    side, closing = split(13, "1939년 10월 2일의 선한")
    yield cols(a + b, side) + wide(fig)
    yield cols(parts[14])
    a, fig, b = cutfig(15, "### 그림 4")
    heading, text = a.split("### 4.1", 1)
    yield wide(heading + fig) + cols("### 4.1" + text + b, parts[16])
    yield cols(parts[17], parts[18])
    yield cols(parts[19], parts[20])
    conclusion, english = split(21, "### Reconstructing")
    yield (
        cols("## 5.4　제도 전환과 마지막 시세\n\n" + closing + "\n\n" + conclusion)
        + '<div class="english" lang="en">'
        + html(english)
        + "</div>"
    )
    yield cols(combine(22, 23))
    yield wide(parts[24])
    yield cols(parts[25])
    # Keep the full tables visible in Markdown. Split each across two print
    # columns with repeated headings, preserving the same rows and links.
    for appendix in (26, 27):
        intro, table, tail = re.split(
            r"\n\n(?=\|)|(?<=\|)\n\n", parts[appendix].strip(), maxsplit=2
        )
        title, separator, *entries = table.splitlines()
        mid = (len(entries) + 1) // 2

        def half(rows, title=title, separator=separator):
            return "\n".join([title, separator, *rows])

        yield wide(intro) + cols(half(entries[:mid]), half(entries[mid:])) + wide(tail)


def build():
    title = parts[1].splitlines()[0][2:]
    doc = (
        f'<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="author" content="Astra6.3, KM Ryu"><title>{title}</title><style>'
        + (P / "style.css").read_text()
        + "</style><body>"
    )
    for i, body in enumerate(sections(), 1):
        running = (
            "<header><span>근대 고신문 시세표의 정량화와 시계열 시각화</span><span>Astra6.3 · KM Ryu</span></header>"
            if i > 1
            else ""
        )
        doc += f'<section class="page p{i}">{running}<main class="content">{body}</main><footer>−　{i}　−</footer></section>'
    return doc + "</body></html>"


(out / "incheon-midu.html").write_text(build())
