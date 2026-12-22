# 근대 고신문 시세표의 정량화와 시계열 시각화

**1918~1939년 인천 미두 시세록의 구축과 검증**

Astra6.3 (제1저자), KM Ryu (제2저자)

## 분석 고정판

- 자료판 `71723f8f3d13acb2`, 시세록 소스 `609a32d`. [웹 시세록](https://www.afire.work/research/pastricefuture/)의 최신 자료판과 구별한다.
- 저장소에는 웹 차트가 사용하는 `output/pdf/incheon-midu.pdf`를 포함한다. 재현 ZIP은 저장소 루트에서 `python3 paper/package.py`로 생성한다. ZIP·HTML·Word 편집본은 로컬 산출물이다. 공개 릴리스를 만들 때는 검증된 ZIP과 같은 판의 PDF를 첨부한다.
- 배포용 ZIP을 독립 폴더에 풀고 그 폴더에서 아래 명령을 실행한다. 분석에는 네트워크 접속이나 별도 패키지가 필요 없다. Python 3.12에서 검사했다.

```sh
python3 reproduce.py
```

프로젝트 안에서는 `python3 paper/reproduce.py`로 실행한다. ZIP 안에선 `snapshot/`을 우선 사용하고 저장소에서는 `public/data/`의 자료판을 확인한다. ID·건수·해시가 달라지면 실행을 중단한다. `python -O`는 검증문을 생략하므로 사용하지 않는다. CSV는 UTF-8이다.

## 논문과 부속 자료의 대응

부록 A는 사료의 관측 항목과 판독 기준을 설명한다. 실제 필드명은 `codebook.csv`에 있다. 부록 B의 추출 순서는 발행일(YYYY-MM-DD) 앞에 `midu-paper-v1|`를 붙인 UTF-8 문자열의 SHA-256 오름차순이다. 86일을 고른 다음 기사 식별자에도 같은 절차를 적용했다. 본문 표와 그림에 쓰인 대조표의 파일명은 아래 재집계 결과에 정리했다. 자료 구축에는 SQLite, 웹 시각화에는 TypeScript, React, Lightweight Charts와 WebAssembly를 사용했다.

## 근거·단위

- `sources.csv`는 사례별 주요 원문 53건의 서지와 링크다. 신문사의 원제에는 옛한글·한자 이체자가 있다. 기사 ID가 같은 면의 다른 기사로 연결되는 경우 시세표 발췌와 좌표도 대조한다.
- `snapshot/`에 manifest.json 및 그 안에 명시된 JSON 10종을 넣었다. 원계열은 quotes, first이며 통합 파일은 merged이다. 각 파일의 실제 이름에는 자료판 해시 접두어가 들어간다. 원계열 파일에서 일자별 기사의 위치와 크롭 정보를 확인할 수 있다.
- `snapshot/evidence/`에 수록한 172개 시세표 발췌는 연구 표본 86쌍의 근거다. 표본의 원문을 재확인할 때는 `results/audit.csv`의 crop과 url을 사용한다. 표본 밖의 원본 JPEG와 웹 전체의 이미지 묶음은 포함하지 않았다.
- `reread.csv`는 시각 언어 모델의 재판독 전사이며 정답지가 아니다. 1번부터 172번까지 기사 ID를 섞은 순서다. first_jeon은 전, 공란은 판독 보류다. 재현 스크립트는 고정된 판독표를 읽고 일치율과 발행일 단위 부트스트랩을 계산한다. 난수 생성기는 Python random.Random(19391002), 반복 수는 20,000, 양 끝 경계는 오름차순 500·19,500번째다. 재판독은 사람에 의한 독립 검수가 아니다.
- 표본의 가림은 기존 정답 열을 보이지 않는 방식으로 수행했다. 지면 위치 탐색에 기존 좌표를 사용했다. 표본 41번은 자동 위치가 다른 열을 가리켜 시세표의 先限 제1절로 이동했다. 같은 날짜의 두 값은 독립 표본이 아니다.
- 가격은 JSON 및 pairs.csv에서 원의 1/1,000, audit.csv에서 전, cases.csv·months.csv·changes.csv에서 원이다. 수량은 모두 석이다. 동일 발행일의 두 신문을 합계로 더하지 않는다.
- `methods/`의 판독·날짜 대조 코드는 연구 시점의 구현 사본이다. 이 폴더의 개별 모듈은 프로젝트의 다른 모듈과 로컬 이미지 캐시를 전제로 하며, 배포판에서 통계를 재현하는 독립 진입점은 reproduce.py다.
- 논문에 인용한 표와 그림의 근거는 manuscript.md, codebook.csv, results, sources.csv에 있다. `demo/`는 차트와 원지면의 관계를 보여 주는 부속 시연 이미지다. 논문 본문에는 흑백 분석 그림을 사용했다.

## 원지면 재대조

- 표 9와 9a는 초판 `980df690ac8e2b4e` 기준의 가림 실험이다. `results/audit.csv`에서 release_jeon과 status는 초판 값과 초판 대비 일치 여부, current_jeon은 정정판 값이다. 125개 일치 칸은 현행 값과 초판 값이 같다. 정정으로 원래 실험의 일치율을 다시 쓰지 않는다.
- 부록 D의 `adjudication.csv`는 불일치·보류 47칸의 원본 JPEG 해시, 표 좌표, 정규화한 숫자(glyphs), 초판·가림·채택값과 판정 이유를 담는다. direct는 제1절 자체에서 읽은 칸, assisted는 마모된 획을 이웃 절과 상대 신문으로 보완한 칸이다. 자료판의 원본 해시와 웹용 발췌의 해시는 서로 다르다.
- outcome은 original_error(초판만 정정), reread_error(가림만 오류), both_error(둘 다 오류), unread_retained(가림 보류 후 초판 유지)로 구분한다. 빈칸은 최초 일치로 이번 전수 대조 대상에서 제외됐다. AI의 사후 대조이며 전체 가격의 정확도 추정에 쓰지 않는다.
- 추가로 1935.07.25 발행 조선신문 CNTS-00109398542의 거래량을 48,600석에서 54,500석으로 정정했다. 경성일보 CNTS-00128722152와 일치한다. 원본상의 거래량 열은 각 행의 volumeRect로 찾는다.

### 추가 가림 판독

- `panel-readings.csv`는 직전판 `28fc518e98f0582d`을 기준으로 기록한 4,137회 판독 시도다. A·B·D는 같은 가격 673개 후보와 비교 표본 100개를 순서를 바꿔 읽었다. C·E는 당시 거래량 불일치 300쌍의 600칸과 비교용 100칸을 읽었다. 비교용 수량은 경성일보·조선신문 순으로 거래량 근거가 있는 비충돌 레코드에서 Python Random(28271)로 추출했다. F는 1918~1923년 매일신보에서 연간 무작위 12면과 변동이 큰 8면을 골라 검사했다. A와 F는 같은 실행 주체다. A·C는 GPT-6.3 Astra, B는 GPT-6.1 Terra(각 xhigh), D·E는 GPT-6.3 Astra(max)이다. 동일 계열 모델의 반복 판독은 독립 검수가 아니다.
- num은 판독별 제시 순서다. before는 직전판 가격(전) 또는 거래량(석), reading은 가림 판독값이다. 약식 표기에서 한두 자리만 읽은 경우 전 단위다. 숫자가 아닌 값은 판독 보류다. confidence는 모델이 붙인 등급이다. F의 reported는 시·고·저·종, average는 평균가격의 절 번호, section은 첫 절과 마지막 절 위치다. 빈칸도 포함해 시도 단위로 집계했다.
- `panel-corrections.csv`는 신문별 기사·해시·월물·절별로 대조한 변경 대장이다. direct 52칸(후보 47칸, 주변 지면 5칸), average 1칸, abbreviated 81칸, volume 59건을 고쳤다. withheld는 고가 한 칸을 비운 기록이다. reading은 수사를 정규화한 값이며 약식 가격은 전 단위만 적었다. 자료판의 reported 두 번째 값이 비어 있고 종가가 있으면 관측 최고는 시가와 종가 중 큰 값이다.

### 확대 검사

- 초판 표본을 대조한 중간 자료판 `69b6301cb735fb8a`를 기준으로 확대 검사를 수행했다. 추가 정정표 `print-corrections.csv`의 price는 전, volume은 석이다. contract는 0부터 당한·중한·선한, step은 1부터 시작한다. reading은 인쇄 숫자를 표준화한 문자열이다. ID와 원지면 해시로 news 및 원계열에 연결한다.
- `price-flags-69b6301cb735fb8a.csv`에는 위치별 후보를 보존했다. position은 십 원 자리부터 0~3, 숫자 10은 공란 분류다. score는 분류 점수이며 정답 확률로 보정하지 않았다. 810칸 중 정정하지 않은 709칸에는 오탐과 추가 판정 대상이 섞여 있다. methods/stroke_review.py를 재학습하려면 프로젝트의 원본 이미지와 로컬 타일 캐시가 필요하다. ZIP은 저장된 판독 결과와 정정 대장을 검증한다.

### 유사 활자 대조

- `price-screen.csv`는 중간 자료판 `49ba537859762e04`의 미정정 후보 709칸과 이전 검사에서 판독기가 기존 전사와 일치한 100칸을 섞은 검사 목록이다. 원·전별로 같은 발행일과 검사 대상을 제외한 숫자 영상 중 유사한 최대 9개를 비교했다. won과 jeon은 각 두 자리 숫자의 최빈값, votes는 해당 지지 수다. 0으로 시작하는 두 자리도 문자열로 읽는다. 후보는 자동 채택하지 않는다.
- 원래 타일과 점수 캐시를 보존한 프로젝트에서 `.venv/bin/python -m pipeline.price_recheck`로 비교 목록을 재생성한다. 표본은 기사 식별자·월물·절을 기준으로 고정된 순서를 사용했다. 작은 발췌가 다른 단을 가리키거나 단위가 생략되는 사례가 있으므로 표제·이웃 열·분할 지면을 확인해야 한다.
- `price-recheck.csv`에는 직접 판독을 고친 36칸과 원 단위 생략에 따라 함께 고친 9칸이 들어 있다. before와 after는 전 단위이며 reading은 원문의 숫자 형태를 정규화한 표기다. 비교 표본 100칸에서 추가 정정한 값은 없다. 현재 대조는 정확도 추정용 독립 검수가 아니다.

## 재집계 결과

| 결과 | 산출 내용 |
|---|---|
| coverage, years | 표 8, 8a와 그림 2. 연도별 관측 유형과 거래량 수록 건수 |
| section_overlap, joins, pairs | 표 4·6. 두 신문의 공통 절 수, 가격 차이와 거래량 대조 |
| audit | 표 9·9a. 표본의 원값·재판독·가림 ID·신문·출처 |
| gains, transition, sensitivity | 표 11·11a·13. 보완에 따른 캔들 수 변화와 제1절 잠정 연결 민감도 |
| months, cases, changes | 표 12와 그림 4~7. 월별 중앙값·사례 날짜별 가격·기간 변화율 |
| volume_comparison | 양쪽 거래량이 달랐던 273쌍의 판정과 통합 수록값 |
| summary.txt | 분석 실행 시 표준 출력의 기록 |

## 편집

Markdown은 자료와 서술의 편집 원본이다. 인쇄판에서는 항목을 2단으로 배치하고, 부록 C·D의 표도 Markdown 본문에 수록한다. 배포 묶음 생성 시 sources.csv와 adjudication.csv의 행·수치·원문 링크를 대조한다. `figures.py`는 지면과 집계표로 도판을 만들고 `layout.py`는 HTML을 작성한다. 프로젝트 루트에서 Python의 markdown-it-py, pypdf와 Playwright가 설치된 Chrome 환경으로 `PAPER_PYTHON=python3 node paper/render.mjs`를 실행한다. Word 문서 생성은 python-docx 및 lxml 환경의 `python3 paper/word.py`를 사용한다. 본문 서체는 나눔명조(Nanum Myeongjo)다. 저장소에서 `python3 paper/package.py`를 실행하면 표본이 포함된 ZIP을 다시 만들고 별도 디렉터리에서 CSV 일치 여부를 검사한다.

## 이용 조건

직접 작성한 코드는 MIT(LICENSE), 논문과 직접 구축한 연구 데이터는 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ko)을 적용한다. 논문은 위 저자와 제목, 데이터는 Afirework의 [인천 미두 시세록](https://www.afire.work/research/pastricefuture/)과 자료판을 표시하고 라이선스 링크와 변경 사항을 밝힌다. 원자료와 외부 인용물은 제외한다.

## 원자료 이용 조건

**이미지 출처: 국립중앙도서관**
[대한민국 신문아카이브 기사 메타데이터](https://www.nl.go.kr/newspaper/dataset.do)는 공공누리 제1유형(출처 표시)이다. [고신문 이미지 이용 조건](https://www.nl.go.kr/newspaper/introduce.do)은 별도로 적용한다. 동아일보 원문 등 외부 자료는 각 원출처의 이용 조건을 따른다. 이 패키지는 원자료의 이용허락 범위를 변경하지 않는다.
