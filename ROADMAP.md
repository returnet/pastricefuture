# 다음 연구 과제 · Research plan

[시세록](README.md) · [English overview](README.en.md) · [검증 참여](CONTRIBUTING.md)

## 1. 표를 잘못 찾았을 때와 숫자를 잘못 읽었을 때

옆 시장의 시세를 인천 시세로 옮긴 경우와 숫자 한 획을 놓친 경우는 고치는 방법이 다르다. [표본 판독표](paper/results/audit.csv)에서 같은 날 발행된 두 신문을 골라 시장명과 전장·후장 구분, 월물, 절의 위치부터 다시 확인한다.

독립 검수표에는 위치를 잘못 짚었는지, 숫자를 잘못 읽었는지, 인쇄할 때 단위를 생략했는지 구분해 적는다. 판독을 보류한 칸도 따로 센다. 검수자가 기존 판독값을 미리 봤거나 다른 신문을 참고했다면 그 사실도 기록한다.

같은 호의 지면은 학습용과 평가용 중 한쪽에만 넣는다. 검수한 칸 수와 보류한 칸 수를 함께 밝힌다. 오독이 의심돼 골라낸 표본의 오류율을 전체 자료에 적용하지 않는다.

## 2. 첫 가격을 고치면 뒤의 몇 칸까지 달라질까?

[정정 기록](records/price-recheck.csv)에서 경성일보 1929년 9월 3일자를 보면 선한 제1절 가격을 22원 35전에서 21원 35전으로 고쳤다. 제2절부터 제5절까지는 전 단위만 인쇄돼 있어 네 칸 모두 1원씩 낮춰야 했다.

앞으로는 기사 ID와 월물, 절을 기준으로 두 자료판을 대조해 새로 채운 칸, 고친 칸, 판독을 보류한 칸을 구분한다. 신문별 가격을 고친 뒤에는 통합 시세와 캔들에 쓰인 절, 개발기록 집계표에서 무엇이 달라졌는지 확인하고 [재현 검사](paper/README.md)를 다시 실행한다.

AI 코딩 도구로 지면 양식마다 같은 오류가 되풀이되는지 검사하는 테스트를 작성할 계획이다. AI가 제안한 값도 원문과 대조해 정정 근거를 남긴다. 근거가 부족하면 판독을 보류한다.

## 3. 인천과 오사카의 선한은 같은 월물인가?

두 시장에서 모두 선한이라고 부른 계약도 결제월은 다를 수 있다. 각 시장에서 결제월이 가장 먼 계약을 선한으로 불렀기 때문이다.

[개발기록 5장](paper/manuscript.md)에서 제안한 대로 우선 두 시장의 시세표 몇 건을 골라 거래일과 결제월, 거래 시각, 품종·등급, 단위, 인수도 조건을 대조한다. 발행일만 아는 자료는 거래일을 확인할 때까지 따로 둔다. 대조표에는 비교에 쓴 기록과 제외한 기록을 모두 싣고 그 이유를 밝힌다.

## For collaborators

1. **Independent readings.** Separate errors in locating a table from errors in reading its digits. Record unreadable cells and any prior exposure to the published value.
2. **Correction history.** Trace a changed price through abbreviated quotations, merged observations, chart bars and summary tables. Publish a reproducible comparison between releases.
3. **Incheon and Osaka.** Pilot a small set of contracts matched by trading date, delivery month, session, grade, units and delivery terms. Document exclusions before estimating price differences.
