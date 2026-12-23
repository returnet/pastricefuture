# 인천 미두 시세 복원

**인천 미두 시세록**은 옛 신문에 실린 쌀 선물 시세를 모아 차트로 만든 개인 연구 프로젝트다. 1918년부터 1939년까지 매일신보·조선신문·경성일보에 실린 인천 미두시장의 오전장 시세표에서 가격과 거래량을 옮겼다.

차트에서 날짜를 고르면 그날의 시세와 신문 지면을 나란히 볼 수 있다. 이 저장소에는 신문에서 옮긴 자료와 판독 프로그램, 웹 차트 소스 코드, 집계 결과를 다시 계산하는 스크립트가 들어 있다.

**[인천 미두 시세록 바로가기 ↗](https://www.afire.work/research/pastricefuture/)** · [English](README.en.md) · [수록 자료](#수록-자료와-저장소-구성) · [로컬 실행](#정적-앱-빌드) · [판독 제보](CONTRIBUTING.md) · [![Verify](https://github.com/returnet/pastricefuture/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/returnet/pastricefuture/actions/workflows/verify.yml)

[![1928년 5월 인천 미두 통합 시세와 경성일보에 실린 시세표](docs/incheon-midu.png)](https://www.afire.work/research/pastricefuture/#1928-05-31-merged-bars)

## 시세록 둘러보기

[1928년 5월 31일](https://www.afire.work/research/pastricefuture/#1928-05-31-merged-bars)을 열면 위 화면이 나온다. 오른쪽 ‘사료 대조’에서 ‘두 지면 대조’를 펼치면 경성일보와 조선신문에 실린 가격을 비교하고 통합 차트에 어느 쪽 값을 썼는지 확인할 수 있다.

- **시세와 거래량**은 일·주·월·연 단위로 볼 수 있다. ‘월물 비교’를 선택하면 결제월에 따른 가격 차이가 보인다.
- **기사 색인**에서 당시의 시장 소식과 경제 기사를 찾을 수 있다. 가격 기록이 없는 날의 기사도 검색할 수 있다.
- **CSV 저장**을 누르면 선택한 기간과 계열의 자료를 내려받는다. 파일에 담기는 항목은 [화면과 CSV 대조](#화면과-csv-대조)에 정리했다.

<details>
<summary>차트 사용법 · 미두 읽기 · CSV 대조</summary>

## 화면 사용법

데스크톱에서는 차트가 남은 화면을 채운다. 오른쪽 사료와 가격표는 차트와 따로 스크롤할 수 있다. 지표 도구가 한 줄에 다 보이지 않으면 마우스 휠을 굴리거나 가로로 스크롤한다. 창을 줄여도 차트는 최소 높이를 유지한다. 휴대폰에서는 사료가 차트 아래에 나온다.

상단 ‘라이선스’에서 원자료 이용 조건과 차트 라이브러리 출처를 확인한다. 원문 옆에도 출처를 짧게 적었다.

## 미두 읽기

사료 옆의 ‘읽기’나 신문 이벤트의 ‘관련 글 읽기’를 누르면 해설이 열린다.

[미두 읽기](https://www.afire.work/research/pastricefuture/#read-reopening)에서 당시 기사와 가격표를 나란히 보고 관련 시세로 이동할 수 있다. 거래소의 휴회와 재개, 한 지면에 실린 두 거래일, 허위 전보 사건, 예방주사 증명, 시정연보의 다섯 가격, 전장 열 절, 거래량과 금액 차이, 폐장과 해산식을 다룬다. [용어 사전](https://www.afire.work/research/pastricefuture/#read-words)은 한글과 한자로 검색할 수 있다.

국립중앙도서관이 제공한 신문 지면에서 해당 기사만 잘라 실었다. 새 발췌본은 수집용 환경에서 `python -m pipeline.clippings`로 생성한다. `public/clippings/sources.json`에 원 지면 해시, 영역 좌표, 발췌 이미지 해시를 남겼다. 가격과 기사의 발행일은 기존 데이터에 연결하며, 연보의 시점별 가격과 박물관의 계산 예시는 차트의 관측 수에 포함하지 않는다.

### 독립운동과 그날의 신문

[1919년 3월](https://www.afire.work/research/pastricefuture/#1919-03-01-bars)의 태극기 표식을 누르면 사건 설명과 그날 발행된 신문의 민생 기사를 함께 볼 수 있다. [1932년 4월](https://www.afire.work/research/pastricefuture/#1932-04-29)에는 윤봉길 의사의 상하이 의거와 평양 전차 승무원 채용 기사 제목을 실었다. 하단 범례의 ‘독립운동’에서 인물과 사건, 분야별로 검색하거나 행을 끌 수 있다. 표식이 겹치면 하나로 묶되 팝업에는 사건별 날짜를 표시한다.

[연표와 출처](docs/independence.md)의 사건 46건은 각각 같은 날 발행된 기사 한 건과 짝지었다. 기사 제목은 현대어로 줄여 썼다. 오프라인 파일에서도 연표와 기사 제목이 열리며, 외부 사료와 신문 원문은 인터넷 연결이 필요하다.

### 인물 자료

[1921년 1월 차트](https://www.afire.work/research/pastricefuture/#1921-01-15-bars)에서 일반 기사 바로 위의 반복창 얼굴을 누르면 해당 자료가 열린다. 신문 33건과 잡지 1건을 같은 날 나온 것끼리 묶어 28일치로 정리했다. 같은 날 나온 판본과 화면에서 겹치는 날짜는 하나의 원형 사진에 묶고 각 자료의 발행일을 따로 표시한다. 시세가 없는 발행일에는 가격을 채우지 않는다. 하단 범례의 ‘미두왕’에서 전체 자료를 검색하거나 조사 노트의 인용을 따라갈 수 있다. 리플레이에서는 발행일이 분명하고 재생 시점까지 나온 자료만 보인다.

[현대어 번역 59건](records/ban-modern.tsv)은 확인한 표제·본문 발췌·사진 설명 등을 구분한 의역이다. 수집용 환경에서 `python -m pipeline.ban`으로 국립중앙도서관 지면 8건을 발췌하고 `python -m pipeline.export`로 자료 목록과 번역을 결합한다. 외부 원문과 서지 링크를 열 때는 인터넷 연결이 필요하다.

[미두왕 반복창 조사 노트](docs/ban-bokchang.md)와 [검토 자료 96건](records/ban-bokchang.csv)을 함께 읽는다. 신문명·발행일·기사별 식별자와 출처 링크를 남겼다. 조준호 등 다른 인물, 가명 후보, 문학 작품은 인물 기사와 구분했다. `artifacts/ban/index.html`은 로컬 연구용 자료실이며 신문 뷰어 열람 화면과 외부 문헌 PDF는 사이트 배포 파일에 넣지 않았다.

## 읽는 방법

- [통합 시세](https://www.afire.work/research/pastricefuture/#1928-05-31-merged-bars)가 기본 화면이다. 날짜 기준을 확인하고 ‘두 지면 대조’를 열면 경성일보와 조선신문의 전장 가격, 통합 시세와 거래량을 나란히 볼 수 있다. 신문명을 누르면 근거 지면과 원문 링크가 바뀐다. 신문 선택은 현재 화면에서만 유지한다. 처음 열거나 새로고침할 때, 뒤로 가기로 돌아올 때는 통합 시세가 나온다. 직접 선택한 차트 주기와 유형만 localStorage에 저장한다. 날짜 링크는 해당 주기와 유형으로 열리며 저장값은 바꾸지 않는다.
- [통합 판정과 검증](docs/collection-results.md#통합-시세)은 같은 발행일의 지면을 연결한 기준과 거래량 불일치를 설명한다. ‘통합’의 일별 CSV와 분석용 ZIP의 `merged.csv`는 기준일마다 한 행을 담는다.

- [1937년 7월](https://www.afire.work/research/pastricefuture/#1937-07-30-keijo)에서 거래 개시와 마감 표식을 눌러 지면을 확인할 수 있다. 상단 ‘만기·전환’의 기본값은 [원문 확인 276건](docs/contract-dates.md)이다. ‘예상일 포함’을 켜면 예상 155건이 추가된다. [1927년 3월](https://www.afire.work/research/pastricefuture/#1927-03-01)에는 1일 전환과 30일 예상 만기가 함께 보인다. [월별 대조표](docs/contract-coverage.md)에서 전환일과 만기일의 확인 범위를 비교할 수 있다. 주·월·연봉을 보거나 화면이 좁을 때는 여러 날짜를 한 표식으로 묶는다. 표식을 누르면 각 날짜가 나온다.

- ‘거래 제도’의 ‘만기와 실물 인수’에서 10월물과 선한 열을 번갈아 추적할 수 있다. 1924년 신보 기사와 1928년 당한 인수도 기사를 펼쳐 보고 [1928년 11월 29일 경성일보 선한 시세](https://www.afire.work/research/pastricefuture/#1928-11-29-keijo-bars)로 이동할 수 있다. ‘현대 선물과 비교’는 초기 정관과 당시 관행을 CBOT 벼 선물과 코스피200 선물의 규정과 대조한다. 외부 링크를 제외한 본문과 지면은 오프라인에서도 열린다.

- D는 일별 원자료, [W는 주봉](https://www.afire.work/research/pastricefuture/#1919-12-26-W-bars), [M은 월봉](https://www.afire.work/research/pastricefuture/#1921-01-17-M-bars), [Y는 연봉](https://www.afire.work/research/pastricefuture/#1921-01-17-Y-bars)이다. W와 M은 연도 선택 또는 전체 기간, Y는 선택한 신문 계열의 전체 기간을 보여 준다. 주는 월요일부터 일요일까지이며 목요일이 속한 연도에 배치한다. 일별 근거를 열면 해당 날짜의 일봉과 지면으로 이동한다.
- 주·월·연봉은 해당 기간에 판독한 전장 가격의 첫 값, 최고, 최저, 마지막 값으로 계산한다. 경성일보는 제1절부터 제10절까지 판독한 값만 사용한다. 하루치 자료만 있으면 그날의 일봉 표시 기준을 적용한다. 라인과 점은 기간 안의 마지막 판독값, 거래량은 기재된 값의 합이다. 한 기간 안에서 기준이 바뀌면 ‘복수 기준’으로 표시하며 빈 기간은 보간하지 않는다. 기사는 발행일에 따라 묶는다. [마지막 시세일](https://www.afire.work/research/pastricefuture/#1939-10-02-merged-bars)의 ② 표식은 조선미곡시장주식회사령과 인천 미두시장 폐장 보도를 함께 보여 준다. 두 기사의 실제 발행일은 팝업에 적고 리플레이에도 그대로 적용한다.

- [1919년 거래소 휴회 전후](https://www.afire.work/research/pastricefuture/#1919-halt-1919-06-02-bars)는 기간 선택의 ‘1919년 3~6월 · 거래소 휴회’로도 열린다. 회색은 휴회 확인 구간이며 원형 표시를 누르면 발행일별 기사를 확인할 수 있다. 1921년 7월~1924년 4월의 복원 기록 462건은 [수집 결과](docs/collection-results.md)에서 출처와 범위를 설명한다.

- 가격 단위는 당시 원(圓)이다. 1원은 100전(錢)으로, 47.95는 47원 95전이다. 별표는 같은 표와 인접 시세를 대조해 단위만 복원한 칸이다. 빈칸과 판독 보류를 0으로 계산하지 않는다.
- 신문별 차트에서 매일신보는 표 머리글의 거래일, 조선신문은 발행일을 쓴다. 경성일보는 표제에 적힌 거래일을 기준으로 선한의 전장 가격을 표시한다. [1927년 6월](https://www.afire.work/research/pastricefuture/#1927-06-01-bars)처럼 1927~1931년에는 매일신보·조선신문 차트에 경성일보 거래일의 제1절을 청록색으로 겹쳐 표시한다. 비교점을 누르면 해당 경성일보 지면으로 이동한다. 비교점은 매일신보·조선신문 계열의 캔들·거래량·CSV와 분리한다. 당한·중한·선한은 결제월 순서다. 날짜가 달라지면 실제 결제월도 바뀔 수 있다.
- 라인·점·캔들은 마지막 관측가를 공통으로 쓴다. [연봉 보기](https://www.afire.work/research/pastricefuture/#1923-12-04-Y)에서 점선은 가격 기준이 달라지거나 여러 기준이 섞인 기간을 나타낸다. 선 위에 새 가격을 만들지 않는다. ‘월물 비교’로 전환하면 매일신보 장입가격과 조선신문 월물별 마지막 판독가를 따로 볼 수 있다. 시가·고가·저가·종가가 원문에 있으면 직접 사용한다. 절별 시세표에서는 전체 절의 절반 이상을 읽고 그 수가 세 절 이상일 때만 캔들을 그린다. [부분 캔들 예시](https://www.afire.work/research/pastricefuture/#1926-02-18-keijo-bars)에서 연하게 채운 몸통과 꼬리는 관측한 첫값·끝값과 범위를 나타낸다. 빠진 절은 추정하지 않는다. 기준 미달이면 마지막 관측가를 점으로 표시한다. 장 전체의 일봉이나 연속 선물 가격으로 해석할 수 없다.
- 월을 고르거나 좌우 방향키로 날짜를 바꾼다. 가격표나 차트에서 날짜를 직접 눌러도 된다. 근거 지면을 클릭해 확대하거나 원문 링크를 연다. [신문 이벤트](docs/events.md)는 발행일에 표시한다. 가격이 없는 날의 기사도 검색할 수 있다. 리플레이에서는 공개 시점을 제한한다.

### 화면과 CSV 대조

매일신보·조선신문 계열의 전체 기간 일봉을 내려받으면 절별 가격, 장입가격, 거래량이 별도 열에 들어간다. 장입가격은 각 월물 행의 ‘장입가격(원)’에서 읽는다. 거래량은 표마다 한 번만 표시한다. 조선신문의 월물별 CSV에서는 선한 행에 기록하며 수량은 표 전체 기준이다. 사료 대조의 ‘거래량 원문 보기’에서 새로 판독한 열을 확인할 수 있다. [거래량 판독과 한계](docs/collection-results.md#거래량-재판독)를 참고한다. 리플레이 중에 내려받은 CSV에는 그 시점까지 화면에 나온 값만 담긴다.

</details>

## 수록 자료와 저장소 구성

세 신문의 기록 6,755건에서 가격 60,143개를 읽고 같은 날의 기록을 대조해 관측치 5,022건으로 정리했다. 거래일을 알 수 없는 기록에는 신문 발행일을 썼다. 오전장 시세가 일부만 남은 날도 있다. [수집 범위와 한계](docs/collection-results.md) · [개발기록 원문](paper/manuscript.md)

| 경로 | 내용 |
| --- | --- |
| [pipeline/](pipeline/) | 신문 수집, 시세표 판독, 신문별 기록 대조와 통합 |
| [records/](records/) | 전사표와 판독값을 고친 기록 |
| [chart-data/](chart-data/) | 웹과 오프라인 차트에 적용한 거래량 정정판 |
| [public/data/](public/data/manifest.json) · [public/evidence/](public/evidence/) | 개발기록 고정판과 가격의 근거가 된 지면 발췌 |
| [src/](src/) | 시세 차트, 기사 검색, 원문 대조 화면 |
| [paper/](paper/README.md) | 개발기록, 분석 코드, 검산용 표와 그림 |

### 다른 신문의 시세표를 읽으려면

[regions.py](pipeline/regions.py)는 지면에서 표를 찾고, [glyphs.py](pipeline/glyphs.py)와 [reader.py](pipeline/reader.py)는 표 안의 숫자를 읽는다. [merge.py](pipeline/merge.py)는 두 신문의 거래일과 절별 가격을 대조한다.

다른 신문에 적용할 때는 표의 위치와 열 간격부터 확인해야 한다. 예를 들어 `regions.templates()`는 매일신보 지면에서 잘라 낸 표본을 쓴다. 새 신문에서 같은 역할을 하는 표본을 고르고, 월물과 숫자가 놓이는 위치에 맞춰 판독 좌표를 조정한다. 원본 지면과 학습용 파일은 [수집 환경](docs/collection-results.md)에서 별도로 준비해야 한다.

## 정적 앱 빌드

차트를 직접 실행할 때는 저장소에 있는 시세 자료와 지면 이미지만 있으면 된다. 원본 수집용 데이터베이스와 위키는 필요 없다. 지면 이미지가 많으므로 최신 버전만 받으려면 다음과 같이 실행한다.

```sh
git clone --depth 1 https://github.com/returnet/pastricefuture.git
cd pastricefuture
npm ci
npm run dev
```

Node 26과 Chrome에서 시험했다. 오프라인 차트와 배포판을 만들고 미리 보려면 다음 명령을 실행한다.

```sh
npm run package
npm run preview -- --host 127.0.0.1 --port 4173
```

`artifacts/midu.html`에는 시세와 지면 이미지, 검색 기능, WASM이 모두 들어 있어 인터넷 연결 없이 열 수 있다. 패키징 후 `npm run test:e2e`로 브라우저 동작을 검사한다. WASM을 다시 빌드할 때는 wasm32-unknown-unknown 대상이 있는 rustc로 `sh engine/build.sh`를 실행한다.

<details>
<summary>전체 지면 검색과 수집용 CSV</summary>

전체 지면 검색과 수집용 CSV에는 원본 지면과 SQLite DB가 필요하다. [수집 환경](docs/collection-results.md)에서 `python -m pipeline.archive`를 실행하면 `artifacts/archive.html`과 `artifacts/midu-data.zip`이 생성된다. 원본과 DB는 저장소에 포함하지 않는다.

</details>

<details>
<summary>자동 검증과 배포 절차</summary>

### 자동 검증과 자료 배포

[Verify](.github/workflows/verify.yml)는 main 푸시와 풀 리퀘스트에서 Python 테스트, 부록 대조와 재현, 정적 앱 패키징과 Chrome 테스트를 실행한다. 원본 지면이 필요한 로컬 색인 테스트는 원본이 없는 환경에서 생략한다.

GitHub Actions에서 Verify를 수동으로 실행하면 검증된 재현 ZIP과 개발기록 PDF가 `paper` 아티팩트에 담긴다. 릴리스에는 같은 커밋을 태그하고 아티팩트 안의 두 파일을 첨부한다. 워크플로는 릴리스를 게시하지 않는다.

### Cloudflare Pages 배포

공개 주소는 [인천 미두 시세록](https://www.afire.work/research/pastricefuture/)이다. PDF는 [고정 주소](https://www.afire.work/research/pastricefuture/incheon-midu.pdf)로 공유한다. 이전 경로는 사이트의 리디렉션 규칙으로 유지한다.

1. 이 저장소에서 `npm run package`와 `npm run test:e2e`를 실행한다. `vite build`만 실행하면 지면 묶음과 검색용 자료가 생성되지 않는다.
2. www.afire.work 저장소의 변경 상태를 확인하고 `dist/` 내용만 `research/pastricefuture/` 아래에 동기화한다. 사이트 루트의 `_headers`가 캐시를 관리하므로 프로젝트의 `_headers`는 복사하지 않는다. 이전 버전에서 사라진 해시 파일은 해당 배포 폴더 안에서만 정리한다.
3. 사이트의 `research/catalog.json`에서 한국어·영어 소개, 출처, 이용 조건, 수정일을 확인한다. `node scripts/check-research-catalog.mjs`, `node scripts/build-sitemap.mjs`를 실행하여 사이트맵에 반영한다. 상세 안내는 프로젝트가 생성하는 [llms.txt](https://www.afire.work/research/pastricefuture/llms.txt)에 있다.
4. Research 목록에서 시세록을 열고 원문을 확대해 본 뒤 다른 달로 이동해 본다. 승인된 공개 배포는 사이트의 `master` 브랜치를 푸시하고 Cloudflare 배포가 완료된 후 실제 사이트의 릴리스 ID와 지면을 다시 대조한다. 오프라인 HTML, 수집용 원본, 프로젝트 소스는 사이트에 포함하지 않는다.

별도 사이트에 직접 업로드하는 경우에만 `artifacts/midu-pages.zip`을 사용한다. [Pages 직접 업로드](https://developers.cloudflare.com/pages/get-started/direct-upload/)의 드래그 앤 드롭 한도는 파일 1,000개, 개당 25 MiB다. [Pages의 파일 응답 방식](https://developers.cloudflare.com/pages/configuration/serving-pages/)에 따르면 Range 요청에도 전체 파일이 반환된다. 큰 파일 하나로 합치면 지면 한 장을 보려고 전체 파일을 내려받게 된다.

- 기본 화면과 경성일보 첫 화면의 가격표, 첫 계약 기록, 기사 발췌는 개별 파일로 둔다. 경성일보 지면은 같은 해 안에서 날짜순으로 묶는다. 나머지 가격표는 계열과 월별로 묶되 월말 잔량이 한도의 3분의 1 미만이면 같은 해 다음 달과 합칠 수 있다. 첫 화면의 월은 따로 둔다. 만기·전환 근거는 연도별로 묶는다. 한 묶음은 최대 640 KiB다. 한 사건의 지면만으로 한도를 넘기면 그 지면은 개별 파일로 둔다.
- `index.html`에 묶음 이름과 위치 정보를 넣어 별도 색인 요청을 생략한다. 필요한 묶음만 받아 검증하고 최근 12개를 재사용한다. 묶음 이름은 내용에 따라 바뀌며 `/assets/`의 장기 캐시 설정을 따른다. 임의의 날짜 한 장만 열면 같은 묶음의 주변 지면도 내려받는다.
- 원본 WebP와 JSON은 `public`에 보존한다. 배포판의 JSON에 있는 이미지 경로는 묶음 안에서 원본을 찾는 식별자이므로 개별 WebP 주소로 바로 열리지 않을 수 있다. 패키징 시 모든 지면을 원래 바이트로 복원하고 해시를 검증한다. 단일 HTML에는 이 개별 지면을 내장한다.
- 시세의 날짜, 가격, 거래량, 결측 상태는 원본 JSON에서 읽는다. 이미지 묶음의 순서로 거래일을 계산하지 않는다. 빌드 시 완성된 색인으로 각 지면을 다시 꺼내 해당 기록의 원본 해시와 대조한다. 브라우저는 색인과 시세의 자료판이 다르면 불러오기를 중단한다. 지면의 해시가 해당 날짜에 기록된 값과 다르면 이미지를 표시하지 않는다.

릴리스 `75b1e30b0bca8518` 기준 단독 배포판은 파일 7,262개를 996개로 줄였다. www.afire.work의 프로젝트 폴더는 995개다. 거래량 근거 4,691칸은 WebP 8개로 묶어 열람 시에만 해당 묶음을 불러온다. 가장 큰 파일은 상단 문서 아이콘으로 여는 [개발기록 PDF](output/pdf/incheon-midu.pdf)다. 웹에서는 링크를 열 때만 불러오며 오프라인 HTML에는 내장한다. 종전 릴리스의 로컬 Chrome 측정에서 초기 화면부터 1919년 12월의 18개 관측일을 거꾸로 열었을 때, 지면과 인물 이미지 요청은 19회에서 7회로 줄었고 이미지 본문은 양쪽 모두 2,597,152바이트였다. 이 측정에는 HTML과 스크립트가 포함되지 않는다.

</details>

## 집계 결과 확인하기

[자료판 75b1e30b0bca8518](https://github.com/returnet/pastricefuture/releases/tag/75b1e30b0bca8518)에서 개발기록 PDF와 검산용 ZIP을 함께 받을 수 있다.

[개발기록 PDF](output/pdf/incheon-midu.pdf)는 시세표를 읽고 대조한 과정을 개인적으로 정리한 글이다. 학술지의 동료 심사를 거치지 않았다. 글에 나오는 Astra6.3은 판독과 집계, 문헌 검색, 초안 작성에 사용한 생성형 AI다. [이전 검토 기록](paper/reviews/README.md)에는 AI 모의 심사와 자체 검산 결과가 들어 있다.

[차트 자료판](chart-data/manifest.json) `59c3f3507fefb093`은 [개발기록 고정판](public/data/manifest.json)에서 거래량 344건을 정정하고 184건을 추가했다. [판독 검증과 신문 간 차이](docs/volume-protocol.md)에 두 자료판의 차이를 정리했다.

저장소 루트에서 Python 3.12로 다음 명령을 실행한다. 표준 라이브러리만 사용한다.

```sh
python3 paper/package.py
```

부록을 원자료와 대조한 뒤 `output/pdf/incheon-midu-replication.zip`을 만든다. 이 파일을 임시 폴더에 풀어 집계표와 요약을 다시 계산하고 저장된 결과와 비교한다. [재현 절차](paper/README.md)

검산은 이미 읽어 옮긴 가격에서 시작한다. 전사한 숫자 자체가 맞는지 확인하려면 신문 지면을 다시 읽어야 한다. [표본 판독표](paper/results/audit.csv)에는 처음 읽은 값과 그 값을 가리고 다시 읽은 값이 함께 남아 있다.

<details>
<summary>판독 사례 · 1927년 1월 22일자 두 신문의 시세표</summary>

1927년 1월 22일자 조선신문과 경성일보에서 선한(결제월이 가장 먼 계약)의 제1절 가격을 둘 다 31원 32전으로 읽었다. 두 표의 맨 아래에서 先限 바로 왼쪽을 세로로 읽어 보면 마지막 글자는 한 획뿐이다. 마지막 一을 二로 잘못 옮긴 것이다. 두 기록을 모두 **31원 31전**으로 바로잡았다.

| [조선신문 · 표본 120](https://www.nl.go.kr/newspaper/detail.do?content_id=CNTS-00099083192) | [경성일보 · 표본 147](https://www.nl.go.kr/newspaper/detail.do?content_id=CNTS-00119923311) |
| --- | --- |
| ![조선신문의 선한 제1절 三一·三一](public/evidence/CNTS-00099083192.webp) | ![경성일보의 선한 제1절과 이웃한 절별 가격](public/evidence/CNTS-00119923311.webp) |

이미지 출처: 국립중앙도서관 · [초판과 가림 재판독 비교](paper/results/audit.csv) · [정정 근거](paper/adjudication.csv)

시세표에는 첫 가격에만 원 단위를 쓰고 그다음부터는 전 단위만 적은 곳이 있다. 이때 원 단위를 잘못 읽으면 뒤의 가격도 같은 만큼 틀린다. [정정 기록](records/price-recheck.csv)에는 이런 경우에 어느 절까지 값을 고쳤는지 남겼다.

</details>

## 다음 연구와 참여 방법

숫자를 검토할 때는 기존 판독값을 가린 채 이미지도 읽을 수 있는 대규모 언어 모델(LLM)에 같은 지면을 여러 차례 보여 주고 결과를 대조한다. 이 과정에 연산 자원이 많이 든다. 다음 검수에서는 숫자를 자주 혼동하는 지면 양식부터 대조하고, 값을 고친 뒤에는 통합 시세와 집계표를 다시 검산할 계획이다.

아직 다른 사람이 독립적으로 검수한 자료는 아니다. 원문과 다르게 옮긴 숫자나 읽기 어려운 칸은 [이슈로 제보할 수 있다](CONTRIBUTING.md). 인천과 오사카의 시세를 비교하려면 어떤 조건을 맞춰야 하는지도 [후속 연구 계획](ROADMAP.md)에 정리했다.

## 원본과 검토 자료

[수집 결과와 재현 절차](docs/collection-results.md)와 [기사 선별 기록](docs/events.md)을 참고한다. 원본 지면은 크기가 커서 로컬에 보존하고, 배포판에는 가격 근거가 되는 부분만 넣는다. 위키의 초기 목록에서 출발한 [수집 계획](MIDU_COLLECTION_PLAN.md), [파이프라인](docs/pipeline.md), [차트](docs/chart.md), [규격](docs/data-contract.md), [첫 시제품 검증](docs/verification.md)은 초기 설계와 개발 이력이다.

## 자료 이용 조건

- 직접 작성한 프로그램 소스와 빌드·검증 스크립트에는 [MIT 라이선스](LICENSE)를 적용한다. 외부 라이브러리는 각 라이선스를 따른다. [배포 고지](public/NOTICE.txt)
- 이 프로젝트에서 작성한 개발기록과 연구 데이터(전사·정정·통합·집계)에는 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ko)을 적용한다. 재사용할 때는 [작성자 정보](CITATION.cff)와 [출처](https://www.afire.work/research/pastricefuture/), 라이선스 링크를 밝히고 수정한 부분을 표시한다. 신문 지면과 기사 메타데이터, 외부 자료는 각각의 이용 조건을 따른다.

- [국립중앙도서관 대한민국 신문아카이브 기사 메타데이터](https://www.nl.go.kr/newspaper/dataset.do)에는 [공공누리 제1유형(출처 표시)](https://www.kogl.or.kr/info/license.do)이 적용된다.
- 고신문 지면은 [도서관의 이용 안내](https://www.nl.go.kr/newspaper/introduce.do)에 따라 **이미지 출처: 국립중앙도서관**으로 표시한다.
- 외부 문헌과 기록물은 각 제공처의 이용 조건을 따른다. [시세록 이용약관](https://www.afire.work/terms/)은 원자료의 라이선스를 대체하지 않는다.
