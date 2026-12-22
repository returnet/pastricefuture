# 검증에 참여하기 · Contributing

신문 원문과 시세록의 숫자가 다르면 한국어나 영어로 알려 주세요. 코드를 직접 고치실 필요는 없습니다.

Reports in English or Korean are welcome. No code changes are required.

## 지면 한 칸 확인하기

1. [표본 판독표](paper/results/audit.csv)에서 확인할 기사를 고릅니다. 저장소의 `public/` 폴더에서 `crop` 열에 적힌 파일을 열면 시세표가 나옵니다. 지면 전체를 보려면 같은 행의 `url`을 엽니다.
2. 인천의 전장 시세표가 맞는지 먼저 확인한 뒤 월물과 절을 찾습니다. 발행일과 거래일은 따로 적고, 불명확한 날짜는 비워 둡니다.
3. 인쇄된 글자와 해석한 값을 구분해 적습니다. 예를 들어 `三一·三一`은 31원 31전이며 판독표에서는 3131전입니다. 거래량 단위는 석입니다.
4. GitHub Issues에서 **지면 판독 제보 / Source reading**을 선택합니다. 숫자를 확정하기 어려우면 보이지 않는 획이나 잘린 열을 설명해 주세요. 시세록의 값을 먼저 봤는지도 적어 주세요.

기존 판독값을 보지 않고 검수하려면 **표를 열기 전에** 이슈에 신문명과 기간을 적어 주세요. 이렇게 값을 가리고 읽은 결과는 일반 제보와 따로 기록합니다.

## Report a reading

Choose an entry from the [audit sample](paper/results/audit.csv). Open `public/<crop>` for the clipping or follow `url` for the source. The CSV includes previous readings, so ask for a masked sample **before opening it** if you want to do a blind review.

Open a GitHub issue using **지면 판독 제보 / Source reading**. Include the article ID, publication date, market, contract and position. Record the printed characters separately from your interpretation. Use jeon for prices (100 jeon per won) and seok for volume. If a digit is unclear, describe what is visible. Say whether you consulted another paper or saw the published value.

## 코드와 자료 수정 · Code and data changes

- 판독값을 고칠 때는 원문 링크와 고친 이유를 남겨 주세요. [정정 사례](paper/adjudication.csv)처럼 앞뒤 절을 참고한 경우 그 사실도 적습니다. 발췌 파일과 원본 지면의 해시는 서로 다릅니다.
- `public/data/`의 파일만 고치면 다음에 자료를 내보낼 때 수정한 내용이 사라질 수 있습니다. [수집 절차](docs/collection-results.md)를 따라 입력 기록이나 변환 코드를 수정하고 어느 날짜의 어떤 값이 달라졌는지 적어 주세요. 원본 캐시가 없다면 이슈만 올려도 됩니다.
- For a data correction, link the source, identify the affected observations and explain your reasoning. Update the input ledger or transformation so the next export preserves the fix. Keep private caches and credentials out of patches.

| 변경 범위 / Change | 확인 방법 / Local check |
| --- | --- |
| Python | Python 3.12 · `python -m pip install -r requirements.txt` · `python -m pytest -q` |
| 개발기록 집계 / Development notes | `python3 paper/package.py` |
| 차트 / Chart | Node.js 26 + Chrome · `npm ci` · `npm run package` · `npm run test:e2e` |

PR에는 실행한 검사와 확인하지 못한 부분을 적습니다. 개발기록 수치는 분석 당시의 자료판으로 검산합니다. 새 자료판에서 결과가 달라지면 변경 이유를 먼저 설명해 주세요.

In your pull request, list the checks you ran and any limitations. Explain changes to the frozen research results before updating the expected values.
