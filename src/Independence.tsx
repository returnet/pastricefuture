import { useMemo, useState } from "react";
import { ChartLine, ExternalLink, Search } from "lucide-react";
import {
  lastSection,
  original,
  pretty,
  price,
  type IndependenceEvent,
  type Quote,
} from "./data";
import { suspension } from "./halt";
import "./independence.css";

export function Taegeuk() {
  return (
    <svg viewBox="-16 -16 32 32" aria-hidden="true" className="taegeuk">
      <circle r="15.25" fill="#f7efdb" stroke="#95876a" />
      <g transform="rotate(33.7)">
        <circle r="7.6" fill="#3f5b74" />
        <path
          d="M-7.6 0a7.6 7.6 0 0 1 15.2 0a3.8 3.8 0 0 0-7.6 0a3.8 3.8 0 0 1-7.6 0"
          fill="#a54836"
        />
        <path
          stroke="#433d32"
          strokeWidth="1.2"
          d="M-9.4 -4v8m-2 -8v8m-2 -8v8M9.4 -4v3.5m0 1v3.5m2 -8v3.5m0 1v3.5m2 -8v3.5m0 1v3.5"
        />
      </g>
      <path
        transform="rotate(-33.7)"
        stroke="#433d32"
        strokeWidth="1.2"
        d="M-9.4 -4v8m-2 -8v3.5m0 1v3.5m-2 -8v8M9.4 -4v3.5m0 1v3.5m2 -8v8m2 -8v3.5m0 1v3.5"
      />
    </svg>
  );
}

function MarketDay({ day, quote }: { day: string; quote?: Quote }) {
  if (day >= suspension.from && day <= suspension.through)
    return <p>인천 미두시장 휴회 중 · 당일 시세 없음</p>;
  const last = quote && lastSection(quote);
  if (!quote || !last)
    return <p>이날의 거래일 기준 시세는 수록되지 않았습니다.</p>;
  if (quote.basis === "publication" && !quote.trade)
    return (
      <p>
        거래일 미확인 · 조선신문 발행일 기준 선한 제{last.step}절{" "}
        <b>{price(last.value)}원</b>
      </p>
    );
  const label =
    quote.basis === "first"
      ? "선한 제" + last.step + "절"
      : quote.basis === "average"
        ? "전장 제" + last.step + "절 평균가격"
        : quote.reported
          ? last.step
            ? "전장 시가"
            : "전장 종가"
          : "전장 제" + last.step + "절 공정가격";
  return (
    <p>
      인천 미두 · {label} <b>{price(last.value)}원</b>
    </p>
  );
}

export function IndependencePanel({
  events,
  selected,
  enabled,
  toggle,
  prices,
  go,
}: {
  events: IndependenceEvent[];
  selected: IndependenceEvent[];
  enabled: boolean;
  toggle: (value: boolean) => void;
  prices: Quote[];
  go?: (day: string) => void;
}) {
  const [all, setAll] = useState(!selected.length);
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");
  const byDate = useMemo(() => {
    const table = new Map<string, Quote>();
    for (const q of prices) {
      const day = q.trade ?? q.date;
      if (
        lastSection(q) &&
        (!table.has(day) || q.basis !== "publication" || q.trade)
      )
        table.set(day, q);
    }
    return table;
  }, [prices]);
  const search = query.trim().replaceAll(/[.·\s-]/g, "");
  const list = all
    ? events.filter(
        (e) =>
          (!kind || kind === e.category) &&
          [e.date, e.title, e.place, e.summary, e.article.headline].some((v) =>
            v.replaceAll(/[.·\s-]/g, "").includes(search),
          ),
      )
    : selected;
  return (
    <>
      <div className="ind-tools">
        {selected.length > 0 && (
          <button onClick={() => setAll(!all)}>
            {all ? "선택한 사건" : "전체 연표"}
          </button>
        )}
        <label>
          <input
            type="checkbox"
            checked={enabled}
            onChange={(e) => toggle(e.target.checked)}
          />
          차트에 표시
        </label>
        {all && (
          <div>
            <label>
              <Search size={16} />
              <input
                type="search"
                placeholder="인물·사건·날짜"
                aria-label="독립운동 검색"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </label>
            <select
              aria-label="독립운동 분야"
              value={kind}
              onChange={(e) => setKind(e.target.value)}
            >
              <option value="">전체 분야</option>
              {[...new Set(events.map((e) => e.category))].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </div>
        )}
      </div>
      <section className="ind-content" key={String(all) + kind + query}>
        <small>
          사건일 기준 {list.length}건 · 같은 날 발행된 신문의 경제·민생 기사
          제목을 현대어로 풀었습니다. 두 기록의 시점이 같아도 인과관계는 알 수
          없습니다.
        </small>
        {list.map((e, i) => (
          <details key={e.date + e.title} open={!all || i === 0}>
            <summary>
              <time>{pretty(e.date)}</time> <strong>{e.title}</strong>
            </summary>
            <div className="ind-pair">
              <section>
                <b>
                  {e.category} · {e.place}
                </b>
                <p>{e.summary}</p>
                <a href={e.url} target="_blank" rel="noreferrer">
                  {e.source} <ExternalLink size={13} />
                </a>
              </section>
              <section>
                <b>같은 날의 신문 · {e.article.paper}</b>
                <h4>{e.article.headline}</h4>
                <a
                  href={original(e.article.id)}
                  target="_blank"
                  rel="noreferrer"
                >
                  {pretty(e.article.pub)} 발행 · {e.article.position}{" "}
                  <ExternalLink size={13} />
                </a>
              </section>
            </div>
            <div className="ind-market">
              <MarketDay day={e.date} quote={byDate.get(e.date)} />
              {go && (
                <button onClick={() => go(e.date)}>
                  <ChartLine size={15} />{" "}
                  {e.date >= suspension.from && e.date <= suspension.through
                    ? "휴회 구간"
                    : pretty(e.date.slice(0, 7))}{" "}
                  차트 보기
                </button>
              )}
            </div>
          </details>
        ))}
      </section>
    </>
  );
}
