# 다음 연구 과제 · Research plan

[시세록](README.md) · [English overview](README.en.md) · [검증 참여](CONTRIBUTING.md)

아래는 앞으로 검증할 질문과 결과를 공개할 때 필요한 근거다. 진행 상황은 자료판별 대조표와 재현 결과로 확인한다.

## 1. 어느 단계에서 오독이 생기는가?

[표본 판독표](paper/results/audit.csv)에서 같은 발행일의 두 신문을 고른다. 가격을 보기 전에 시장명, 전장·후장, 월물과 절의 위치부터 확인한다. 같은 값을 읽었더라도 옆 시장의 열을 고른 경우와 숫자의 한 획을 놓친 경우는 구분한다.

- **다음 산출물** — 위치 오류, 숫자 오류, 단위 생략, 판독 보류를 구분한 독립 검수표. 기존 값을 미리 봤는지와 다른 신문을 참고했는지도 기록한다.
- **검증 방법** — 같은 호에서 나온 이미지가 학습과 평가 양쪽에 들어가지 않도록 나눈다. 검수한 칸 수와 보류 건수를 함께 공개한다. 선별한 의심 사례에서 나온 오류율을 전체 자료에 적용하지 않는다.

## 2. 한 칸의 정정이 차트를 어디까지 바꾸는가?

신문은 앞 절의 원 단위를 뒤에서 생략하기도 한다. 이때 제1절의 오독은 후속 가격과 통합 시세에도 영향을 줄 수 있다. [정정 기록](records/price-recheck.csv)에서 실제 사례를 골라 원자료부터 차트까지 추적한다.

- **다음 산출물** — 기사 ID, 월물, 절을 키로 삼은 자료판 간 변경표와 최소 재현 테스트. 새로 채운 값, 고친 값, 보류로 바꾼 값을 구분한다.
- **검증 방법** — 정정 전후의 신문별 가격, 통합값, 캔들에 포함된 절과 논문 집계표를 대조한다. 변경 이유를 원문과 연결하고 [재현 검사](paper/README.md)를 다시 실행한다.

AI 코딩 도구가 특히 필요한 작업은 반복되는 지면 양식별 테스트 작성과 자료판 간 차이 추적이다. 판독 근거가 부족한 값은 보류하고, AI가 제안한 정정도 원문과 대조한 근거를 남긴다.

## 3. 인천과 오사카의 어떤 가격을 비교할 수 있는가?

[논문 5장](paper/manuscript.md)에서 제안한 후속 연구다. 두 시장의 선한은 각각 가장 먼 월물을 뜻하므로 같은 날짜에도 결제월이 다를 수 있다.

- **다음 산출물** — 거래일, 결제월, 거래 시각, 품종·등급, 단위와 인수도 조건을 양쪽 원문에서 확인할 수 있는 소규모 대조표.
- **검증 방법** — 비교 가능한 쌍과 제외한 쌍을 이유와 함께 공개한다. 발행일만 알려진 행은 거래일이 확인될 때까지 분리한다.

## For collaborators

1. **Independent readings.** Separate errors in locating a table from errors in reading its digits. Record unreadable cells and any prior exposure to the published value.
2. **Correction history.** Trace a changed price through abbreviated quotations, merged observations, chart bars and paper tables. Publish a reproducible comparison between releases.
3. **Incheon and Osaka.** Pilot a small set of contracts matched by trading date, delivery month, session, grade, units and delivery terms. Document exclusions before estimating price differences.
