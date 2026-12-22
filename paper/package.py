"""Build a frozen research bundle and check its outputs from a fresh directory."""

import csv
import hashlib
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from reproduce import HERE as p
from reproduce import SOURCE, read

root = p.parent
dst = root / "output/pdf/incheon-midu-replication.zip"
snapshot = read()
doc = (p / "manuscript.md").read_text()
codebook = doc.split("### 표 A1")[1].split("> 자료")[0].strip().splitlines()[4:]
with (p / "codebook.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["파일·필드", "형식", "정의"])
    for s in codebook:
        if s.startswith("|") and not s.startswith("|---"):
            w.writerow([x.strip() for x in s.strip("|").split("|")])
inputs = {}
for name in (
    "README.md",
    "manuscript.md",
    "sources.csv",
    "codebook.csv",
    "reread.csv",
    "adjudication.csv",
    "reproduce.py",
    "figures.py",
    "layout.py",
    "metadata.py",
    "style.css",
    "render.mjs",
    "word.py",
):
    inputs[name] = p / name
for name in ("print-corrections.csv", "price-flags-69b6301cb735fb8a.csv"):
    inputs[name] = root / "records" / name
for folder in ("figures", "demo", "results"):
    for f in (p / folder).iterdir():
        if f.suffix in (".csv", ".txt", ".png", ".jpg"):
            inputs[str(f.relative_to(p))] = f
for name in (
    "merge",
    "issue_date",
    "contract_estimates",
    "volume_context",
    "volume_scan",
    "volume",
    "archive",
    "export",
    "morning",
    "audit",
    "catalog",
    "market_check",
    "stroke_review",
):
    inputs["methods/" + name + ".py"] = root / "pipeline" / (name + ".py")
for name in ["merge-volume.csv", "contract-exclusions.csv"]:
    inputs["methods/" + name] = root / "records" / name
for name in [
    "interval.ts",
    "data.ts",
    "merged.ts",
    "quoteCsv.ts",
    "Plot.tsx",
    "main.tsx",
]:
    inputs["methods/" + name] = root / "src" / name
for name in ["pack.mjs", "plates.mjs"]:
    inputs["methods/" + name] = root / "scripts" / name
import json

inputs["snapshot/manifest.json"] = SOURCE / "manifest.json"
for item in json.loads((SOURCE / "manifest.json").read_bytes())["files"].values():
    inputs["snapshot/" + item["path"]] = SOURCE / item["path"]
audit = list(csv.DictReader((p / "results/audit.csv").open(encoding="utf-8-sig")))
assert len(audit) == 172
for r in audit:
    inputs["snapshot/" + r["crop"]] = root / "public" / r["crop"]
assert len({r["crop"] for r in audit}) == 172
assert len(codebook) > 15
assert re.fullmatch(
    "[0-9a-f]+", json.loads((SOURCE / "manifest.json").read_bytes())["releaseId"]
)
with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED) as z:
    checks = []
    for name, f in sorted(inputs.items()):
        raw = f.read_bytes()
        z.writestr(name, raw)
        checks.append(hashlib.sha256(raw).hexdigest() + "  " + name)
    z.writestr("SHA256SUMS.txt", "\n".join(checks) + "\n")
with tempfile.TemporaryDirectory() as loc:
    temp = Path(loc)
    with zipfile.ZipFile(dst) as z:
        assert z.testzip() is None
        z.extractall(temp)
    for f in (temp / "results").glob("*.csv"):
        f.unlink()
    result = subprocess.run(
        [sys.executable, "reproduce.py"], cwd=temp, capture_output=True, check=True
    )
    for f in (p / "results").glob("*.csv"):
        assert f.read_bytes() == (temp / "results" / f.name).read_bytes(), f
    assert result.stdout == (temp / "results/summary.txt").read_bytes()
print(
    "Reproduction OK:",
    len(inputs),
    "files;",
    len(audit),
    "scans;",
    dst.stat().st_size,
    "bytes",
)
