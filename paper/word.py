"""Produce the editable, native-column Word counterpart of the print edition."""

import base64
import io
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION_START as Start
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import XmlPart
from docx.oxml import OxmlElement as node
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from lxml import html

root = Path(__file__).resolve().parents[1]
out = root / "output/pdf"
tree = html.fromstring((out / "incheon-midu.html").read_text())
d = Document()
d.core_properties.author = "Astra6.3, KM Ryu"
d.core_properties.title = tree.xpath("//title")[0].text
d.core_properties.subject = "1918~1939년 인천 미두 시세록의 구축과 검증"
d.core_properties.comments = ""


def el(t, **kw):
    a = node("w:" + t)
    for k, v in kw.items():
        a.set(qn("w:" + k), str(v))
    return a


def font(fmt, pt, bold=False):
    fmt.font.name = "Times New Roman"
    fmt.font.size = Pt(pt)
    fmt.font.color.rgb = RGBColor(0, 0, 0)
    fmt.font.bold = bold
    rp = fmt._element.get_or_add_rPr()
    f = rp.rFonts
    for attr in list(f.attrib):
        if "theme" in attr.lower():
            del f.attrib[attr]
    f.set(qn("w:eastAsia"), "Nanum Myeongjo")
    rp.append(el("lang", eastAsia="ko-KR"))


def style(name, size, spacing, margin=5, bold=False):
    st = d.styles[name]
    font(st, size, bold)
    pf = st.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(margin)
    pf.line_spacing = Pt(spacing)
    pf.widow_control = True
    for b in st.element.xpath("./w:pPr/w:pBdr"):
        b.getparent().remove(b)


for args in [
    ("Normal", 10.5, 16.4),
    ("Title", 18, 26, 6, True),
    ("Heading 1", 13.5, 19, 7, True),
    ("Heading 2", 11.4, 17, 5, True),
    ("Caption", 9.5, 13, 5, True),
]:
    style(*args)
sec = d.sections[0]
sec.page_width = Mm(210)
sec.page_height = Mm(297)
sec.left_margin = sec.right_margin = Mm(18)
sec.top_margin = Mm(21)
sec.bottom_margin = Mm(19)
sec.header_distance = Mm(10)
sec.footer_distance = Mm(9)
p = sec.header.paragraphs[0]
p.alignment = Align.CENTER
font(p.add_run("근대 고신문 시세표의 정량화와 시계열 시각화     Astra6.3, KM Ryu"), 8.5)
p = sec.footer.paragraphs[0]
p.alignment = Align.CENTER
p._p.append(el("fldSimple", instr="PAGE"))
fn = el("footnotes")
for fid, typ in [(-1, "separator"), (0, "continuationSeparator")]:
    f = el("footnote", id=fid, type=typ)
    pa = el("p")
    r = el("r")
    r.append(el(typ))
    pa.append(r)
    f.append(pa)
    fn.append(f)
part = XmlPart(
    PackURI("/word/footnotes.xml"),
    "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml",
    fn,
    d.part.package,
)
d.part.relate_to(part, RT.FOOTNOTES)


def note(p, txt):
    i = len(fn) - 1
    a = p.add_run()
    a.font.superscript = True
    a._r.append(el("footnoteReference", id=i))
    f = el("footnote", id=i)
    pa = el("p")
    pp = el("pPr")
    pp.append(el("spacing", before=0, after=15, line=230, lineRule="auto"))
    pa.append(pp)
    for t in [None, txt]:
        r = el("r")
        rp = el("rPr")
        rp.append(el("rFonts", ascii="Times New Roman", eastAsia="Nanum Myeongjo"))
        rp.append(el("sz", val=17))
        r.append(rp)
        if t is None:
            r.append(el("footnoteRef"))
        else:
            w = el("t")
            w.text = "  " + t
            w.set(qn("xml:space"), "preserve")
            r.append(w)
        pa.append(r)
    f.append(pa)
    fn.append(f)


# Some source paragraphs contain two notes, e.g. 문1 and 사3.
# Read the same rendered paragraphs as the print edition, including link labels.
note_text = {}
for paragraph in tree.xpath("//main//blockquote/p"):
    fields = re.split(r"(?:^|\s)([사문]\d+)　", paragraph.text_content())
    for key, text in zip(fields[1::2], fields[2::2], strict=True):
        if key in note_text or not text.strip():
            raise ValueError(f"Duplicate or empty footnote: {key}")
        note_text[key] = text.strip()
references = {n.text.strip("[]") for n in tree.xpath("//main//sup")}
if references != note_text.keys():
    raise ValueError(f"Unmatched footnotes: {references ^ note_text.keys()}")


def put(p, t, sz, bold=False, em=False, link=None):
    if not t:
        return
    r = p.add_run(t)
    font(r, sz, bold)
    r.font.italic = em
    if link:
        a = node("w:hyperlink")
        a.set(qn("r:id"), d.part.relate_to(link, RT.HYPERLINK, is_external=True))
        r.underline = True
        a.append(r._r)
        p._p.append(a)


def inline(p, n, size, bold=False):
    put(p, n.text, size, bold)
    for ch in n:
        if ch.tag == "sup":
            note(p, note_text[ch.text.strip("[]")])
        else:
            put(
                p,
                ch.text_content(),
                size,
                bold or ch.tag == "strong",
                ch.tag == "em",
                ch.attrib.get("href"),
            )
        put(p, ch.tail, size, bold)


cols = 1


def column(n, new=False):
    global cols, sec
    if n == cols and not new:
        return
    sec = d.add_section(Start.NEW_PAGE if new else Start.CONTINUOUS)
    prev = d.paragraphs[-1]
    prev.paragraph_format.space_after = Pt(0)
    prev.paragraph_format.space_before = Pt(0)
    prev.paragraph_format.line_spacing = Pt(1)
    old = sec._sectPr.find(qn("w:cols"))
    if old is not None:
        sec._sectPr.remove(old)
    sec._sectPr.append(el("cols", num=n, space=380, equalWidth=1))
    cols = n


def table(n, num):
    rs = n.xpath(".//tr")
    count = len(rs[0])
    tab = d.add_table(rows=len(rs), cols=count)
    tab.autofit = False
    weights = {
        2: [0.34, 0.66],
        3: [0.24, 0.17, 0.59],
        4: [0.35, 0.19, 0.23, 0.23],
        5: [0.29, 0.19, 0.16, 0.17, 0.19],
        6: [0.225, 0.155, 0.155, 0.155, 0.155, 0.155],
        7: [0.205, 0.1, 0.1, 0.15, 0.135, 0.15, 0.16],
    }[count]
    if num == 2:
        weights = [0.345, 0.25, 0.405]
    if num == 3 and count == 3:
        weights = [0.255, 0.22, 0.525]
    if num == 17:
        weights = [0.263, 0.213, 0.194, 0.33]
    if num == 18:
        weights = [0.13, 0.24, 0.085, 0.17, 0.17, 0.205]
    if num == 15:
        weights = [0.28, 0.16, 0.56]
    if num == 16 and count == 3:
        weights = [0.27, 0.35, 0.38]
    if num == 6 and count == 6:
        weights = [0.22, 0.16, 0.15, 0.15, 0.13, 0.19]
    width = 173 if cols == 1 else 82.5
    for i, w in enumerate(weights):
        tab.columns[i].width = Mm(w * width)
    prop = tab._tbl.tblPr
    edge = el("tblBorders")
    for tag in ("top", "bottom", "insideH"):
        edge.append(
            el(
                tag,
                val="single",
                sz=5 if tag != "insideH" else 3,
                color="444444" if tag != "insideH" else "B0B0B0",
            )
        )
    prop.append(edge)
    pad = el("tblCellMar")
    for k in ("top", "bottom", "left", "right"):
        pad.append(el(k, w=44 if k in ("top", "bottom") else 38, type="dxa"))
    prop.append(pad)
    for j, row in enumerate(rs):
        tr = tab.rows[j]._tr.get_or_add_trPr()
        tr.append(el("cantSplit"))
        if j == 0:
            tr.append(el("tblHeader"))
        for k, c in enumerate(row):
            dest = tab.cell(j, k)
            dest.width = Mm(width * weights[k])
            if j == 0:
                dest._tc.get_or_add_tcPr().append(el("shd", fill="EEEEEE"))
            p = dest.paragraphs[0]
            fmt = p.paragraph_format
            fmt.space_before = fmt.space_after = Pt(0)
            fmt.line_spacing = Pt(12 if cols == 2 else 14)
            fmt.keep_with_next = j == 0
            val = c.text_content()
            if k > 0 and re.match(r"^[0-9.,%]+$", val):
                p.alignment = Align.RIGHT
            inline(p, c, 8.3 if cols == 2 else 9.5, j == 0)


def emit(n, i):
    tag = n.tag
    if tag == "table":
        table(n, i)
        return
    if tag == "figure":
        p = d.add_paragraph()
        p.alignment = Align.CENTER
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(
            io.BytesIO(base64.b64decode(n[0].get("src").split(",")[1])),
            width=Mm(81 if cols == 2 else 162),
        )
        return
    if tag == "blockquote":
        p = d.add_paragraph()
        p.paragraph_format.line_spacing = Pt(12)
        p.paragraph_format.space_before = Pt(3)
        inline(p, n[0], 8.6)
        return
    caption = n.get("class") in ("graph", "table")
    kind = (
        "Caption"
        if caption
        else {"h1": "Title", "h2": "Heading 1", "h3": "Heading 2"}.get(tag, "Normal")
    )
    p = d.add_paragraph(style=kind)
    if i == 2 and tag == "p":
        p.paragraph_format.line_spacing = Pt(14.4)
        p.paragraph_format.space_after = Pt(4)
    if caption or tag.startswith("h"):
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(6)
    if caption or n.getparent().get("class") == "title":
        p.alignment = Align.CENTER
    inline(
        p,
        n,
        {
            "Normal": 10 if i == 2 else 10.5,
            "Title": 18,
            "Heading 1": 13,
            "Heading 2": 11,
            "Caption": 9.5,
        }[kind],
        kind != "Normal",
    )


for i, main in enumerate(tree.xpath("//main"), 1):
    for j, group in enumerate(main):
        cl = group.get("class")
        n = 2 if cl in ("spread", "columns") else 1
        column(n, new=(i > 1 and j == 0))
        if cl == "spread":
            for side in group:
                for block in side:
                    emit(block, i)
        else:
            for block in group:
                emit(block, i)
d.save(out / "incheon-midu.docx")
