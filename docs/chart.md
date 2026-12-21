# 인터랙티브 차트 구현 계획

## 한 페이지 구성

Vite + React + TypeScript로 단일 index.html을 만들고 JS·CSS·WASM·데이터 파일을 같은 출처에 둔다. 브라우저에서 읽는 파일 이외에 API 서버와 계정은 필요 없다. [Lightweight Charts 5.4](https://tradingview.github.io/lightweight-charts/docs)는 Canvas 확대·이동·십자선·시계열 표시를 담당한다. [확장 API](https://tradingview.github.io/lightweight-charts/docs/plugins/intro)로 근거 마커와 그리기를 확장한다. 공개 화면에 TradingView 링크와 NOTICE를 표시한다.

- 상단에서 시장과 시점, 표시 방식을 선택한다. 중앙은 가격과 출처 밀도, 우측은 선택일의 시황·기사와 원문이다. 좁은 화면은 같은 순서로 세로 배치한다. 범례와 축 단위, 키보드 이동, 터치 확대, 표 형식 다운로드를 지원한다.
- 날짜는 BusinessDay로 전달한다. 장·절은 선택일 상세에 두며 가상의 시각을 만들지 않는다. 계약 경계와 공백은 선을 끊는다. 출처별 가격, 거래량, 기사 건수를 구분한다. 확인된 OHLC가 없으면 일봉 생성을 막는다.
- Rust를 wasm32-unknown-unknown으로 컴파일하고 작은 숫자 함수는 직접 호출한다. 가격 대비 변동, 이동평균, 기간 집계에 쓴다. 타입 배열 전체를 계산할 때는 Web Worker로 옮긴다. 원자료 정수는 유지하고 축 표시만 소수로 변환한다.

| 순서 | 기능 | 합격 기준 |
|---|---|---|
| C1 | 실제 색인 및 검수 자료 불러오기, 일자 이동, 근거 구절·원문 | 데이터 버전 검사, 1919년 날짜와 공백 보존, 기사 링크 왕복 |
| C2 | 월물 비교, 관측점, 기간 선택, 확대·초기화, 지표, CSV | 터치·마우스·키보드, 결측 때 지표 중단, 원문과 화면 숫자 대조 |
| C3 | 확인된 일봉과 주·월 집계, 추세선·수평선, 여러 지표 창, 로컬 저장 | 계약별 집계, 수식 고정 표본, 좌표 재투영과 삭제·복원 |
| C4 | 발행일 기준 리플레이와 기사 검색 | 미래 자료·기사 수·정정 정보 누출 검사, 재생과 중지 |
| C5 | Pages 미리보기와 운영 검증 | 실제 WASM MIME, 캐시 갱신, 데스크톱과 모바일 확인 |

## 품질 목표와 배포

가격이 드문 시기에는 실제 발행량을 별도 축으로 탐색한다. 임의 가격을 채우지 않는다. 실데이터와 합성 테스트를 분리한다. 1만 점 테스트에서 드래그 중 프레임 간격 95백분위 33ms 이내와 데스크톱 첫 조작 2초 이내를 목표로 측정한다. 오류 시 복구 방법을 화면에 표시한다.

로컬 빌드 결과 dist만 [Pages Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/)에 보낼 수 있게 한다. [무료 플랜 한도](https://developers.cloudflare.com/pages/platform/limits/) 20,000파일·파일당 25 MiB를 빌드에서 점검한다. [헤더](https://developers.cloudflare.com/pages/configuration/headers/)로 해시 파일만 장기 캐시하고 HTML과 목록은 재검증한다. 공개 전에는 이미지 출처, 데이터 검수 상태, 실행 환경의 비밀값 미포함을 검사한다.
