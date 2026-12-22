# Incheon rice futures, 1918–1939

[한국어](README.md) · [Explore the chart](https://www.afire.work/research/pastricefuture/) · [Paper in Korean](output/pdf/incheon-midu.pdf) · [Citation](CITATION.cff) · [Contribute](CONTRIBUTING.md)

What did rice futures trade for in Incheon a century ago? This independent research project reconstructs morning trading sessions from three newspapers preserved by the National Library of Korea. A reader can follow a price on the chart back to the printed table, compare newspapers and challenge a reading.

The [paper](paper/manuscript.md) reports **60,143 price readings** from **6,755 newspaper records**, consolidated into **5,022 observations**. The series mixes trading dates with publication dates when the trading date is unknown. Some observations preserve only part of a session. Check the [field definitions](paper/codebook.csv) before treating observations as daily returns or joining them to another market.

## Two newspapers, one shared error

Both initial transcriptions for the **22 January 1927** issues gave 3,132 jeon for the first quotation of the farthest delivery month. Both were wrong. In the bottom row marked 先限, read the first price column immediately to the left of the label, from top to bottom. The final digit has one horizontal stroke (一). The corrected reading is 三一·三一, or **3,131 jeon**.

| [조선신문 · sample 120](https://www.nl.go.kr/newspaper/detail.do?content_id=CNTS-00099083192) | [경성일보 · sample 147](https://www.nl.go.kr/newspaper/detail.do?content_id=CNTS-00119923311) |
| --- | --- |
| ![First table, with the far contract at the bottom](public/evidence/CNTS-00099083192.webp) | ![Second table, with ten quotations in the bottom row](public/evidence/CNTS-00119923311.webp) |

이미지 출처: 국립중앙도서관 · Images courtesy of the National Library of Korea.

The [audit sample](paper/results/audit.csv) preserves the initial and masked readings. The [decision log](paper/adjudication.csv) records the glyphs, page coordinates and reasons for each decision on disputed or unreadable entries. These internal checks do not establish an independent accuracy rate.

## Reproduce a result

From the repository root, use Python 3.12. No network, database or third-party packages are required for this step.

```sh
python3 paper/package.py
```

The script checks two appendices against their source tables, builds `output/pdf/incheon-midu-replication.zip`, then regenerates the CSV tables and summary in a temporary directory and checks them byte for byte. This starts from a fixed transcription. Repeating the original image collection and recognition requires additional local files.

To inspect the corrections without running the full pipeline, run this in Python from the repository root.

```python
import csv

with open("paper/adjudication.csv", encoding="utf-8-sig") as source:
    for row in csv.DictReader(source):
        if row["original_jeon"] != row["final_jeon"]:
            print(row["id"], row["original_jeon"], "→", row["final_jeon"], row["url"])
```

To run the chart locally, use Node.js 26 and run `npm ci`, then `npm run dev`. For a portable offline copy, run `npm run package` and open `artifacts/midu.html`.

## Why the work continues

A correct digit can still belong to the wrong market, month or session. Rechecking an entry means locating its source, verifying the column, and tracing any change through the merged series and published results. Each corrected example can become a regression test for the next release.

Continued access to AI coding tools would help a solo maintainer turn disputed readings into tests, compare extraction methods across newspaper layouts and check how corrections affect tables and charts. A reviewer still needs to inspect the print and document uncertainty. The next research question is which Incheon and Osaka contracts can be compared on the same terms. [Research plan](ROADMAP.md)

**Want to help?** Pick one [sample](paper/results/audit.csv), open its image under `public/` using the `crop` column and [report your reading](CONTRIBUTING.md). Even a single illegible cell is worth documenting.

## Reuse

Project code is licensed under [MIT](LICENSE). Original research data and the paper are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit Afirework, the [dataset](https://www.afire.work/research/pastricefuture/) and its [release ID](public/data/manifest.json), cite the [authors](CITATION.cff) for the paper, and indicate changes. Newspaper images, article metadata and third-party works retain their [source terms](public/NOTICE.txt).
