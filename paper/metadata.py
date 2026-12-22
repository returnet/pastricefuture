"""Set the PDF bibliographic record and preserve internal bookmarks and links."""

from pathlib import Path

from pypdf import PdfReader, PdfWriter

p = Path(__file__).resolve().parent
pdf = p.parent / "output/pdf/incheon-midu.pdf"
writer = PdfWriter(clone_from=pdf)
title, subject = [
    line.lstrip("# ")
    for line in (p / "manuscript.md").read_text().splitlines()[:3]
    if line.startswith("#")
]
writer.add_metadata(
    {
        "/Title": title,
        "/Author": "Astra6.3, KM Ryu",
        "/Subject": subject,
        "/Keywords": "인천미두취인소, 쌀 선물시장, 디지털 인문학, 시계열 시각화, 고신문 아카이브",
    }
)
tmp = pdf.with_suffix(".tmp")
writer.write(tmp)
reader = PdfReader(tmp)
assert len(reader.pages) == 17 and reader.metadata.author == "Astra6.3, KM Ryu"
tmp.replace(pdf)
