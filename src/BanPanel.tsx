import { SourceCredit } from "./SourceCredit";
import { useState } from "react";
import { ChartLine, ChevronDown, ExternalLink, Search } from "lucide-react";
import { asset, pretty, type BanSource } from "./data";
import study from "../docs/ban-bokchang.md?raw";
import { portraitId as photo } from "./BanFace";
import "./ban.css";

const clipping = (key: string) => asset("/clippings/" + key + ".webp");
const normalize = (q: string) =>
  q.normalize("NFKC").toLowerCase().replace(/\s/g, "");
const labels: Record<string, string> = {
  사진: "사진 설명",
  표제: "표제",
  명단: "명단 발췌",
  본문: "본문 발췌",
  좌담: "좌담 발췌",
  소설: "소설 발췌",
};

// The three biographical sections use reference links to the same catalogue.
const chapters = study
  .replaceAll("\r\n", "\n")
  .split("## 조사 범위")[0]
  .split("\n## ")
  .slice(1);
const references = new Map(
  Array.from(study.matchAll(/^\[(.+?)\]: (https:\/\/.+)$/gm), (m) => [
    m[1],
    m[2],
  ]),
);
function Study({ show }: { show: (id: string) => void }) {
  return (
    <div className="ban-study">
      {chapters.map((chapter) => {
        const [heading, ...paragraphs] = chapter.trim().split("\n\n");
        return (
          <section key={heading}>
            <h3>{heading}</h3>
            {paragraphs.map((p) => {
              const [, topic, body] = p.split("**");
              if (!body) return <p key={p}>{p}</p>;
              return (
                <p key={topic}>
                  <strong>{topic}</strong>
                  {body.split(/(\[[^\]]+\]\[[^\]]+\])/g).map((part, i) => {
                    const link = part.match(/^\[(.+?)\]\[(.+?)\]$/);
                    if (!link) return part;
                    const [, title, id] = link;
                    return /^p\d+$/.test(id) ? (
                      <a
                        key={i}
                        href={references.get(id)}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {title} ↗
                      </a>
                    ) : (
                      <button key={i} onClick={() => show(id)}>
                        {title}
                      </button>
                    );
                  })}
                </p>
              );
            })}
          </section>
        );
      })}
    </div>
  );
}

function Source({
  s,
  expand,
  go,
}: {
  s: BanSource;
  expand: boolean;
  go?: (date: string) => void;
}) {
  const linkLabel = s.url.startsWith("https://www.kci.go.kr/")
    ? "논문 정보"
    : s.key === "isi"
      ? "한국어 편역본"
      : [
            "서지 단서",
            "서지·초록",
            "서지·목차",
            "회차 안내",
            "영상 안내",
            "소장 기록",
            "부분 확인",
          ].includes(s.status)
        ? "출처 확인"
        : "원문 열기";
  return (
    <details className="ban-source" open={expand}>
      <summary>
        <span>
          <small>
            <time>{pretty(s.date)}</time> · {s.publisher}
          </small>
          <strong>{s.title}</strong>
        </span>
        {!s.timeline && <em>{s.category}</em>}
        <ChevronDown />
      </summary>
      <div>
        {s.original && <p className="ban-original">원제　{s.original}</p>}
        {s.modern && (
          <div className="ban-modern">
            <b>현대어 번역 · {labels[s.kind!]}</b>
            <p>{s.modern}</p>
          </div>
        )}
        {go && <p className="ban-note">{s.note}</p>}
        {s.timeline && s.key.startsWith("CNTS-") && (
          <details className="ban-clip" open={s.key === photo}>
            <summary>지면 보기 · 국립중앙도서관</summary>
            <img
              loading="lazy"
              src={clipping(s.key)}
              alt={s.title + " 원지면 발췌"}
            />
            <SourceCredit kind="image" />
          </details>
        )}
        <small>
          {s.scope} · {s.status}
        </small>
        <div className="ban-links">
          <a href={s.url} target="_blank" rel="noreferrer">
            {linkLabel}
            <ExternalLink />
          </a>
          {s.key === "isi" && (
            <a
              href={s.url.split("#")[0] + "#page=337"}
              target="_blank"
              rel="noreferrer"
            >
              일본어 전사
              <ExternalLink />
            </a>
          )}
          {s.timeline && go && (
            <button onClick={() => go(s.date)}>
              <ChartLine />
              {pretty(s.date.slice(0, 7))} 차트
            </button>
          )}
        </div>
      </div>
    </details>
  );
}

export function BanPanel({
  sources,
  selected,
  enabled,
  toggle,
  go,
}: {
  sources: BanSource[];
  selected: string[];
  enabled: boolean;
  toggle: (on: boolean) => void;
  go?: (date: string) => void;
}) {
  const [view, setView] = useState(selected.length ? "selected" : "person");
  const [q, search] = useState("");
  const [ref, setRef] = useState("");
  const person = sources.filter((s) => s.timeline);
  const tabs = [
    ...(selected.length ? [["selected", "선택 자료 " + selected.length]] : []),
    ["person", "인물 " + person.length],
    ["all", "전체 " + sources.length],
    ...(go ? [["study", "조사 노트"]] : []),
  ];
  const list =
    view === "selected"
      ? sources.filter((s) => selected.includes(s.key))
      : view === "person"
        ? person
        : sources;
  const results = list.filter((s) =>
    normalize(
      [
        s.key,
        s.date,
        pretty(s.date),
        s.title,
        s.category,
        s.publisher,
        s.original,
        s.scope,
        s.modern,
        go && s.note,
      ].join(" "),
    ).includes(normalize(q)),
  );
  const portrait = sources.find((s) => s.key === photo);
  const chosen = sources.find((s) => s.key === ref);
  return (
    <>
      <div className="ban-controls">
        <div>
          {tabs.map(([id, label]) => (
            <button
              key={id}
              aria-pressed={view === id}
              onClick={() => {
                setView(id);
                search("");
                setRef("");
              }}
            >
              {label}
            </button>
          ))}
        </div>
        {view !== "study" && view !== "selected" && (
          <label>
            <Search />
            <input
              type="search"
              aria-label="미두왕 자료 검색"
              placeholder="이름, 날짜, 신문, 번역문 검색"
              value={q}
              onChange={(e) => search(e.target.value)}
            />
          </label>
        )}
      </div>
      <div className="ban-content" key={view + ref + q}>
        {view === "study" ? (
          chosen ? (
            <>
              <button className="ban-back" onClick={() => setRef("")}>
                ← 조사 노트로
              </button>
              <Source s={chosen} expand go={go} />
            </>
          ) : (
            <Study show={setRef} />
          )
        ) : (
          <>
            {view === "person" && !q && go && (
              <div className="ban-intro">
                {portrait && (
                  <a href={portrait.url} target="_blank" rel="noreferrer">
                    <img
                      src={clipping(photo)}
                      alt="1921년 매일신보에 실린 반복창"
                    />
                  </a>
                )}
                <div>
                  <strong>반복창 潘福昌 · 반지로 潘次郞</strong>
                  <p>
                    1921년 2월, 그가 며칠 장에 나오지 않자 사람들은 안부를
                    물었다. 인천 미두시장의 청년이 어떻게 이름을 얻고 잃었는지
                    발행일 순으로 따라간다.
                  </p>
                </div>
              </div>
            )}
            <p className="ban-hint">
              {go ? "발행일 기준" : "리플레이 · 현재 발행일까지"}{" "}
              {results.length}건 · 현대어는 확인한 대목의 의역입니다.{" "}
              {view === "all"
                ? "가명 후보와 다른 인물, 후대 연구도 포함합니다."
                : "이름만 실린 기록은 동일인 여부에 유의하세요."}
            </p>
            {results.map((s, i) => (
              <Source
                key={s.key}
                s={s}
                go={go}
                expand={i === 0 || view === "selected"}
              />
            ))}
            {!results.length && (
              <p className="ban-empty">
                {q
                  ? "일치하는 자료가 없습니다."
                  : "이 시점까지 공개된 자료가 없습니다."}
              </p>
            )}
          </>
        )}
      </div>
      <div className="ban-footer">
        <label>
          <input
            type="checkbox"
            checked={enabled}
            onChange={(e) => toggle(e.target.checked)}
          />
          차트에 미두왕 표시
        </label>
        <small>인물 사진은 발행일에 표시</small>
      </div>
    </>
  );
}
