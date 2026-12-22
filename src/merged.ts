import type { Quote } from "./data";

export type Feed = "quotes" | "first" | "merged";
export type Comparison = {
  peer: string;
  match: "aligned" | "opening" | "date" | "price";
  added?: number[];
  disputed?: number[];
  turnover?: "both" | "chosen" | "keijo" | "conflict" | "reread";
};
type Projection = Pick<Quote, "id" | "date" | "sections" | "volume"> &
  Partial<Comparison> & { axis: "trade" | "publication" };

// The release already contains the reconciled values. Only join provenance here.
export function mergedSeries(
  plan: Projection[],
  quotes: Quote[],
  first: Quote[],
) {
  const originals = new Map([...quotes, ...first].map((q) => [q.id, q]));
  if (!plan.length) throw Error("통합 시세가 없습니다.");
  return plan.map((p, i): Quote => {
    const base = originals.get(p.id);
    const peer = p.peer ? originals.get(p.peer) : undefined;
    if (
      !base ||
      (i && plan[i - 1].date >= p.date) ||
      (p.peer &&
        (!peer ||
          peer.basis !== "publication" ||
          base.basis !== "first" ||
          !p.match)) ||
      (base.basis !== "publication" && p.date !== base.date)
    )
      throw Error("통합 시세의 날짜 또는 근거가 다릅니다.");
    const row: Quote = {
      ...base,
      date: p.date,
      sections: p.sections,
      volume: p.volume,
    };
    if (base.basis === "publication" && p.axis === "trade") row.trade = p.date;
    if (isIssue(row) !== (p.axis === "publication"))
      throw Error("통합 시세의 날짜 기준이 다릅니다.");
    if (peer && p.match)
      row.compare = {
        added: p.added,
        disputed: p.disputed,
        turnover: p.turnover,
        match: p.match,
        peer: peer.id,
        keijo: base,
        chosen: peer,
      };
    return row;
  });
}

export function isIssue(q: Quote) {
  return q.basis === "publication" && q.date !== q.trade;
}

export function matchLabel(q: Quote) {
  const pair = q.compare;
  if (!pair) return "";
  return {
    aligned: "절별 대조",
    opening: "제1절 일치",
    date: "표제 날짜 불일치 · 경성일보만 사용",
    price: "가격 대조 보류 · 경성일보만 사용",
  }[pair.match];
}
export function turnoverLabel(q: Quote) {
  const result = q.compare?.turnover;
  return result
    ? {
        both: "두 신문 일치",
        chosen: "조선신문",
        keijo: "경성일보",
        conflict: "불일치 · 합산 제외",
        reread: "원문 재판독 일치",
      }[result]
    : "";
}
