# Incheon rice futures, 1918–1939

The **Incheon Rice Futures Archive** is a personal research project. I used morning price tables from three newspapers to reconstruct rice futures prices and trading volumes in Incheon from 1918 to 1939.

Select a date on the chart to see the prices alongside the original newspaper page. This repository contains the transcriptions, tools for reading the tables, web chart and scripts for checking the results.

**[Explore the live archive ↗](https://www.afire.work/research/pastricefuture/)** · [한국어](README.md) · [Data and code](#data-and-code) · [Run locally](#run-locally) · [Contribute](CONTRIBUTING.md) · [![Verify](https://github.com/returnet/pastricefuture/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/returnet/pastricefuture/actions/workflows/verify.yml)

[![Incheon rice futures in May 1928 alongside the original price table from 경성일보](docs/incheon-midu.png)](https://www.afire.work/research/pastricefuture/#1928-05-31-merged-bars)

## Explore the archive

Open [31 May 1928](https://www.afire.work/research/pastricefuture/#1928-05-31-merged-bars) to see the view above. Expand **두 지면 대조** in the right panel to compare two newspapers and see which readings went into the chart. Switch between daily, weekly, monthly and yearly views, search the article index, or select **CSV 저장** to download the selected series.

## Data and code

The archive draws on three newspapers preserved by the National Library of Korea. The dataset contains **60,143 price readings** from **6,755 newspaper records**, consolidated into **5,022 observations**. The series mixes trading dates with publication dates when the trading date is unknown. Some observations preserve only part of a session. Check the [field definitions](paper/codebook.csv) before treating observations as daily returns or joining them to another market.

| Directory | Contents |
| --- | --- |
| [pipeline/](pipeline/) | Collection, transcription and comparison across newspapers |
| [records/](records/) | Transcribed tables and corrections |
| [public/data/](public/data/manifest.json) and [public/evidence/](public/evidence/) | Data manifest and newspaper clippings |
| [src/](src/) | Web chart, article search and source viewer |
| [paper/](paper/README.md) | Development notes, analysis scripts and results |

### Adapting the tools to another newspaper

[regions.py](pipeline/regions.py) locates tables on a page. [glyphs.py](pipeline/glyphs.py) and [reader.py](pipeline/reader.py) read the digits. [merge.py](pipeline/merge.py) compares trading dates and prices across newspapers.

Start with a few pages from the new publication. Replace the sample crops in `regions.templates()` and adjust the reading coordinates to match the new column spacing and delivery months. The [collection workflow](docs/collection-results.md) requires full-page scans and training files that are outside this repository.

## Run locally

Use Node.js 26. A shallow clone skips older versions of the newspaper images.

```sh
git clone --depth 1 https://github.com/returnet/pastricefuture.git
cd pastricefuture
npm ci
npm run dev
```

Run `npm run package` to build a standalone copy at `artifacts/midu.html`.

## Check the results

The [development notes](output/pdf/incheon-midu.pdf) ([Markdown](paper/manuscript.md)) describe how I read and compared the tables. They have not undergone peer review. Astra6.3 is the generative AI tool I used for transcription, analysis, literature searches and drafting.

[Download the PDF and replication ZIP for dataset 75b1e30b0bca8518](https://github.com/returnet/pastricefuture/releases/tag/75b1e30b0bca8518). The current [manifest](public/data/manifest.json) lists the version under `releaseId`.

From the repository root, use Python 3.12. No network, database or third-party packages are required for this step.

```sh
python3 paper/package.py
```

The script checks two appendices against their source tables, builds `output/pdf/incheon-midu-replication.zip`, then regenerates the CSV tables and summary in a temporary directory and checks them byte for byte. This starts from a fixed transcription. Repeating the original image collection and recognition requires additional local files.

## Checking the transcriptions

The [audit sample](paper/results/audit.csv) preserves the initial and masked readings. The [decision log](paper/adjudication.csv) records the glyphs, page coordinates and reasons for each decision on disputed or unreadable entries. These internal checks do not establish an independent accuracy rate.

<details>
<summary>Examples from 1927 and 1929 · Comparing readings and tracing corrections</summary>

Both initial transcriptions for the **22 January 1927** issues gave 3,132 jeon for the first quotation of the farthest delivery month. Both were wrong. In the bottom row marked 先限, read the first price column immediately to the left of the label, from top to bottom. The final digit has one horizontal stroke (一). The corrected reading is 三一·三一, or **3,131 jeon**.

| [조선신문 · sample 120](https://www.nl.go.kr/newspaper/detail.do?content_id=CNTS-00099083192) | [경성일보 · sample 147](https://www.nl.go.kr/newspaper/detail.do?content_id=CNTS-00119923311) |
| --- | --- |
| ![First table, with the far contract at the bottom](public/evidence/CNTS-00099083192.webp) | ![Second table, with ten quotations in the bottom row](public/evidence/CNTS-00119923311.webp) |

이미지 출처: 국립중앙도서관 · Images courtesy of the National Library of Korea.

The 3 September 1929 issue of 경성일보 lists the full price only for the first of five consecutive quotations. Correcting 22.35 to 21.35 also lowered each of the next four prices by one won. The [correction log](records/price-recheck.csv) records all five entries under `CNTS-00120609001`.

To inspect the corrections without running the full pipeline, run this in Python from the repository root.

```python
import csv

with open("paper/adjudication.csv", encoding="utf-8-sig") as source:
    for row in csv.DictReader(source):
        if row["original_jeon"] != row["final_jeon"]:
            print(row["id"], row["original_jeon"], "→", row["final_jeon"], row["url"])
```

</details>

## Further research and contributions

I use multimodal language models (LLMs) to reread the same scans without showing them earlier transcriptions. Repeating the checks across many pages takes substantial computing time. The next review will focus on layouts where digits are often confused, then trace each correction through the merged series and summary tables. The [research plan](ROADMAP.md) also outlines a comparison with Osaka.

To check a reading, pick one [sample](paper/results/audit.csv), open its image under `public/` using the `crop` column and [report your reading](CONTRIBUTING.md).

## Reuse

Project code is licensed under [MIT](LICENSE). The original research data and development notes are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). When reusing them, include [attribution](CITATION.cff), the [source](https://www.afire.work/research/pastricefuture/), a license link and a note of any changes. Newspaper images, article metadata and other third-party materials retain their [source terms](public/NOTICE.txt).
