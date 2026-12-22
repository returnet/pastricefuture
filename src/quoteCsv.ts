import { type Feed, isIssue, matchLabel, turnoverLabel } from "./merged";
import {
  candle,
  partialReading,
  readSteps,
  type Quote,
  csv,
  lastSection,
  names,
  original,
  price,
  type Article,
} from "./data";
import { intervals, type Bucket, type Interval } from "./interval";

const format = (value: number | null | undefined) =>
  value == null ? null : price(value);
const ohlc = (bar: Bucket["bar"]) =>
  bar
    ? [bar.open, bar.high, bar.low, bar.close].map(price)
    : [null, null, null, null];

const coverageLabels = ["차트 표시", "판독 절 번호"];
function coverage(q: Quote) {
  return [
    candle(q) ? (partialReading(q) ? "부분 캔들" : "전체 캔들") : "점",
    readSteps(q).join(" "),
  ];
}

export function downloadQuotes(
  unit: Interval,
  visibleGroups: Bucket[],
  feed: Feed,
  primary: boolean,
  byId: Map<string, Article>,
) {
  if (unit !== "D") {
    csv("인천미두_" + intervals[unit], [
      [
        "기간 시작",
        "첫 관측일",
        "마지막 관측일",
        "관측일 수",
        "첫 관측가",
        "관측 최고",
        "관측 최저",
        "끝(마지막 관측가)",
        "마지막 관측가",
        "당한 마지막 값",
        "중한 마지막 값",
        "선한 마지막 값",
        "확인 거래량 합계",
        "부분 관측",
        "기준 혼합",
        "마지막 관측 지면",
        "거래량 확인일 수",
      ],
      ...visibleGroups.map((g) => [
        g.date,
        g.members[0].date,
        g.source.date,
        g.members.length,
        ...ohlc(g.bar),
        price(g.last),
        ...g.ticks.map(format),
        g.volume,
        g.partial ? "예" : "",
        g.mixed ? "예" : "",
        original(g.source.id),
        g.volumeDays,
      ]),
    ]);
    return;
  }
  const visible = visibleGroups.map((g) => g.source);
  if (feed === "merged") {
    csv("인천미두_통합", [
      [
        "기준",
        "날짜",
        "발행일",
        "신문",
        "가격 기준",
        ...Array.from({ length: 10 }, (_, i) => i + 1 + "절(원)"),
        "첫 관측가",
        "관측 최고",
        "관측 최저",
        "끝(마지막 관측가)",
        "마지막 관측가",
        "거래량(석)",
        ...coverageLabels,
        "주 지면",
        "대조 지면",
        "대조 결과",
        "조선신문 보완 절",
        "불일치 보류 절",
        "거래량 근거",
        "당한(원)",
        "중한(원)",
        "선한(원)",
      ],
      ...visible.map((q) => {
        const pair = q.compare;
        const ref = byId.get(q.id)!;
        return [
          isIssue(q) ? "발행일" : "거래일",
          q.date,
          ref[1],
          pair?.added ? "경성일보·조선신문" : ref[2],
          q.reported
            ? q.reported[1] === null && q.reported[3] !== null
              ? "고가 보류 · 관측 최고는 시가와 종가 중 큰 값"
              : "원문 시세"
            : q.basis === "average"
              ? "평균가격"
              : q.sessions || q.basis === "first"
                ? "선한 전장"
                : "공정가격",
          ...Array.from({ length: 10 }, (_, i) => format(q.sections[i])),
          ...ohlc(candle(q)),
          price(lastSection(q)?.value ?? null),
          q.volume,
          ...coverage(q),
          original(q.id),
          pair ? original(pair.peer) : "",
          matchLabel(q),
          pair?.added?.join(" ") ?? "",
          pair?.disputed?.join(" ") ?? "",
          turnoverLabel(q) || (q.volume === null ? "" : ref[2]),
          ...(q.basis === "first" ? [null, null, null] : q.ticks.map(format)),
        ];
      }),
    ]);
    return;
  }
  if (feed === "first") {
    csv("경성일보_선한_전장", [
      [
        "거래일",
        "발행일",
        ...Array.from({ length: 10 }, (_, i) => "선한 제" + (i + 1) + "절(원)"),
        "첫 관측가",
        "관측 최고",
        "관측 최저",
        "마지막 관측가",
        "원 단위 생략 절",
        "제1절 상태",
        "출처",
        ...coverageLabels,
        "거래량(석)",
      ],
      ...visible.map((q) => [
        q.date,
        byId.get(q.id)![1],
        ...Array.from({ length: 10 }, (_, i) => format(q.sections[i])),
        ...ohlc(candle(q)),
        q.abbreviated?.join(" ") ?? "",
        q.quality,
        original(q.id),
        ...coverage(q),
        q.volume,
      ]),
    ]);
    return;
  }
  if (visible.some((q) => q.sessions || q.reported || q.basis === "average")) {
    const cols = Array.from({ length: 10 }, (_, i) => String(i + 1) + "절(원)");
    csv("미두_전장_관측값", [
      [
        "기준",
        "날짜",
        "발행일",
        "신문",
        "계열",
        ...cols,
        "시가",
        "고가",
        "저가",
        "종가",
        "장입가격(원)",
        "거래량(석)",
        "판독상태",
        "출처",
        ...coverageLabels,
        "차트 첫 관측가",
        "차트 관측 최고",
        "차트 관측 최저",
        "차트 마지막 관측가",
      ],
      ...visible.flatMap((q) => {
        const ref = byId.get(q.id)!;
        const make = (
          s: (number | null)[],
          kind: string,
          states?: string[],
          settlement: number | null = null,
          volume: number | null = null,
        ) => [
          q.basis === "publication" ? "발행일" : "거래일",
          q.date,
          ref[1],
          ref[2],
          kind,
          ...cols.map((_, k) => format(s[k])),
          ...(q.reported ?? [null, null, null, null]).map(format),
          format(settlement),
          // Daily volume belongs to the whole table, not each delivery month.
          volume,
          states?.join(" ") || q.quality,
          original(q.id),
          ...(q.reported ||
          s === q.sections ||
          (q.sessions && s === q.sessions[2])
            ? [...coverage(q), ...ohlc(candle(q))]
            : [null, null, null, null, null, null]),
        ];
        if (q.reported)
          return [
            make(
              [],
              q.reported[3] === null
                ? "선한 제1절 시가"
                : q.kind === "reopen"
                  ? "선한 전장"
                  : "전장 원문 시세",
              undefined,
              null,
              q.volume,
            ),
          ];
        if (q.sessions)
          return q.sessions.map((s, j) =>
            make(s, names[j], undefined, null, j === 2 ? q.volume : null),
          );
        if (q.basis === "average")
          return [make(q.sections, "평균가격", undefined, null, q.volume)];
        return [
          make(q.sections, "공정가격", q.status?.slice(3), null, q.volume),
          ...q.ticks.map((x, j) =>
            make(
              [],
              names[j] + " 장입가격(단일값)",
              q.status?.slice(j, j + 1),
              x,
            ),
          ),
        ];
      }),
    ]);
    return;
  }
  if (primary) {
    csv("인천미두_전장_초벌", [
      [
        "표 기준일",
        "발행일",
        "1절",
        "2절",
        "3절",
        "4절",
        "5절",
        "6절",
        "첫 관측가",
        "관측 최고",
        "관측 최저",
        "마지막 관측가",
        "보조점 절",
        "보조점 가격",
        "판독 상태",
        "단위 문맥 복원",
        "지면 출처",
        ...coverageLabels,
        "거래량(석)",
      ],
      ...visible.map((q) => {
        const b = candle(q),
          point = b ? null : lastSection(q);
        return [
          q.date,
          byId.get(q.id)![1],
          ...q.sections.map(format),
          ...(q.sections.length === 5 ? [null] : []),
          ...ohlc(b),
          point?.step ?? null,
          format(point?.value),
          q.quality,
          q.status
            ?.slice(3)
            .map((v, j) => (v === "unit_context" ? j + 1 + "절" : ""))
            .filter(Boolean)
            .join(" ") ?? "",
          original(q.id),
          ...coverage(q),
          q.volume,
        ];
      }),
    ]);
    return;
  }

  csv("인천미두_장입가격_초벌", [
    [
      "표 기준일",
      "발행일",
      "당한(원)",
      "중한(원)",
      "선한(원)",
      "거래량(석)",
      "상태",
      "지면 출처",
    ],
    ...visible.map((q) => [
      q.date,
      byId.get(q.id)![1],
      ...q.ticks.map(format),
      q.volume,
      q.quality +
        (q.status?.slice(0, 3).includes("unit_context")
          ? " · 단위 문맥 복원"
          : ""),
      original(q.id),
    ]),
  ]);
}
