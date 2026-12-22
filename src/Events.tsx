import { start, type Interval } from "./interval";
import { storyFor } from "./stories";
import { useState } from "react";
import { ExternalLink, ChartLine, Search } from "lucide-react";
import { markerDate, pretty, type NewsEvent, type Quote } from "./data";
export const categories = {
  market: "미두·쌀",
  economy: "경제",
  society: "사회·생활",
};
export function EventList({
  unit,
  events,
  rows,
  go,
  readStory,
  day,
}: {
  events: NewsEvent[];
  rows: Quote[];
  go: (date: string) => void;
  readStory?: (slug: string) => void;
  day: string;
  unit: Interval;
}) {
  const [q, query] = useState(""),
    [year, choose] = useState(""),
    [kind, pick] = useState("");
  const showHalt =
    rows.some((r) => r.date === "1919-03-17") &&
    rows.some((r) => r.date >= "1919-06-03");
  const prices = new Set(rows.map((r) => r.date));
  const shown = events.filter(
    (e) =>
      (!kind || kind === e.category) &&
      e.date.startsWith(year) &&
      (!day || start(markerDate(e), unit) === day) &&
      [e.title, e.original, e.summary, e.paper, e.date]
        .join(" ")
        .normalize("NFKC")
        .includes(q.trim().normalize("NFKC")),
  );
  return (
    <section className="event-list">
      {!day && (
        <>
          <div className="filters">
            <label>
              <Search />
              <input
                aria-label="이벤트 검색"
                placeholder="사건·신문·날짜"
                value={q}
                onChange={(e) => query(e.target.value)}
              />
            </label>
            <select
              value={year}
              aria-label="이벤트 연도"
              onChange={(e) => choose(e.target.value)}
            >
              <option value="">전체 연도</option>
              {Array.from(new Set(events.map((e) => e.date.slice(0, 4)))).map(
                (y) => (
                  <option key={y}>{y}</option>
                ),
              )}
            </select>
          </div>
          <div className="kind">
            {Object.entries({ all: "전체", ...categories }).map(([k, n]) => (
              <button
                key={k}
                aria-pressed={(kind || "all") === k}
                onClick={() => pick(k === "all" ? "" : k)}
              >
                {n}
              </button>
            ))}
          </div>
        </>
      )}
      <p className="hint">
        {day && shown.some((e) => e.chartDate) ? (
          "시장 전환을 다룬 기사를 차트의 마지막 시세일에 연결했습니다. 각 기사에 적힌 날짜는 발행일입니다."
        ) : (
          <>
            발행일 기준 {shown.length}건 · 본문을 확인한 기사는 따로
            표시했습니다.
          </>
        )}
      </p>
      {shown.map((e) => (
        <article key={e.id}>
          <div>
            <span className={"label " + e.category}>
              {categories[e.category]}
            </span>
            <time>{pretty(e.date)}</time> · {e.paper} {e.position}{" "}
            {e.basis === "article" && "· 본문 확인"}
          </div>
          <h3>{e.title}</h3>
          <p>{e.summary}</p>
          <div className="orig">{e.original}</div>
          <div className="event-links">
            <a href={e.url} target="_blank" rel="noreferrer">
              원문 열기 <ExternalLink />
            </a>
            {readStory && storyFor(e.id) && (
              <button onClick={() => readStory(storyFor(e.id)!.slug)}>
                관련 글 읽기
              </button>
            )}
            {e.chartDate && prices.has(e.chartDate) ? (
              <button onClick={() => go(markerDate(e))}>
                <ChartLine />
                마지막 시세 보기
              </button>
            ) : showHalt && e.date >= "1919-03-20" && e.date <= "1919-06-04" ? (
              <button onClick={() => go(e.date)}>
                <ChartLine />
                휴회 구간 보기
              </button>
            ) : prices.has(e.date) ? (
              <button onClick={() => go(e.date)}>
                <ChartLine />
                같은 날짜 시세
              </button>
            ) : (
              <small>해당 날짜의 시세 미수록</small>
            )}
          </div>
        </article>
      ))}
    </section>
  );
}
