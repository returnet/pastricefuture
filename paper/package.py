"""Build a frozen research bundle and check its outputs from a fresh directory."""

import csv
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from reproduce import HERE as p
from reproduce import SOURCE, VERSION, read

root = p.parent
dst = root / "output/pdf/incheon-midu-replication.zip"
snapshot = read()
assert f'version: "{VERSION}"' in (root / "CITATION.cff").read_text(), (
    "Update CITATION.cff to match the dataset version"
)
with (p / "codebook.csv").open(encoding="utf-8-sig") as f:
    codebook = list(csv.DictReader(f))
# Check the editorial tables against the independent source and decision ledgers.
manuscript = (p / "manuscript.md").read_text()
for title, filename, count in (("C", "sources.csv", 53), ("D", "adjudication.csv", 47)):
    appendix = manuscript.split("## 부록 " + title + "　", 1)[1].split("\n---\n", 1)[0]
    actual = [line for line in appendix.splitlines() if line.startswith("|")][2:]
    with (p / filename).open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(actual) == count
    for r, line in zip(rows, actual, strict=True):
        date = r["pub"].replace("-", "")
        day = ".".join([date[:4], date[4:6], date[6:]])
        if title == "C":
            cols = [
                day,
                r["paper"],
                r["position"].replace(" ", ""),
                f"[{r['id'].removeprefix('CNTS-')}]({r['url']})",
            ]
        else:
            final = r["final_jeon"]
            if final != r["original_jeon"]:
                final = f"**{final}**"
            if r["basis"] == "assisted":
                final += "*"
            cols = [
                f"[{r['blind_id']}]({r['url']})",
                day[2:],
                r["paper"][0],
                r["original_jeon"],
                r["reread_jeon"] or "—",
                final,
            ]
        assert line == "|" + "|".join(cols) + "|", (line, cols)
assert {
    r["blind_id"]
    for r in rows
    if r["final_jeon"] == "3131" and r["original_jeon"] == "3132"
} == {"120", "147"}

inputs = {name: root / name for name in ("LICENSE", "CITATION.cff")}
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
for name in (
    "volume-validation.csv",
    "panel-readings.csv",
    "panel-corrections.csv",
    "price-screen.csv",
    "price-recheck.csv",
    "print-corrections.csv",
    "price-flags-69b6301cb735fb8a.csv",
):
    inputs[name] = root / "records" / name
for folder in ("figures", "demo", "results"):
    for f in (p / folder).iterdir():
        if f.suffix in (".csv", ".txt", ".png", ".jpg"):
            inputs[str(f.relative_to(p))] = f
for name in (
    "merge",
    "issue_date",
    "contract_estimates",
    "restoration",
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
    "price_recheck",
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


def source_record():
    # An exported source tree may have no Git metadata or Git executable.
    revision = "unavailable"
    if (root / ".git").exists():

        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=root, text=True, stderr=subprocess.DEVNULL
            ).strip()

        try:
            head = git("rev-parse", "HEAD")
            dirty = git("status", "--porcelain")
            revision = head + (" (working tree modified)" if dirty else "")
        except (OSError, subprocess.CalledProcessError):
            pass
    return f"Dataset: {VERSION}\nSource commit: {revision}\n".encode()


with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED) as z:
    record = source_record()
    z.writestr("SOURCE.txt", record)
    checks = [hashlib.sha256(record).hexdigest() + "  SOURCE.txt"]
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
    len(checks),
    "files;",
    len(audit),
    "scans;",
    dst.stat().st_size,
    "bytes",
)
