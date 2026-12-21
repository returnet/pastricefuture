import { useState, useMemo } from "react";
import {
  Search,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  ChartNoAxesCombined,
} from "lucide-react";
import { type Dataset, original, pretty, csv } from "./data";
export function Archive({
  data,
  open,
}: {
  data: Dataset;
  open: (index: number) => void;
}) {
  const [search, query] = useState(""),
    [year, chooseYear] = useState(""),
    [paper, choosePaper] = useState(""),
    [page, move] = useState(0);
  const items = useMemo(
    () =>
      data.news.filter(
        (a) =>
          (!paper || a[2] === paper) &&
          a[1].startsWith(year) &&
          a
            .join(" ")
            .normalize("NFKC")
            .includes(search.trim().normalize("NFKC")),
      ),
    [year, paper, search, data],
  );
  const map = new Map(data.quotes.map((q, i) => [q.id, i]));
  const pages = Math.max(1, Math.ceil(items.length / 15));
  return (
    <main className="archive">
      <h1>신문 기사 색인</h1>
      <p>
        표제에서 찾은 시세 관련 후보입니다. 발행일과 실제 거래일은 다를 수
        있습니다.
      </p>
      <div className="filters">
        <label>
          <Search size={18} />
          <input
            placeholder="기사명, 분류, 날짜 검색"
            aria-label="기사 검색"
            value={search}
            onChange={(e) => {
              query(e.target.value);
              move(0);
            }}
          />
        </label>
        <select
          aria-label="발행연도"
          value={year}
          onChange={(e) => {
            chooseYear(e.target.value);
            move(0);
          }}
        >
          <option value="">전체 연도</option>
          {[...new Set(data.news.map((a) => a[1].slice(0, 4)))].map((y) => (
            <option key={y}>{y}</option>
          ))}
        </select>
        <select
          aria-label="신문"
          value={paper}
          onChange={(e) => {
            choosePaper(e.target.value);
            move(0);
          }}
        >
          <option value="">모든 신문</option>
          {[...new Set(data.news.map((a) => a[2]))].map((p) => (
            <option key={p}>{p}</option>
          ))}
        </select>
        <button
          disabled={!items.length}
          onClick={() =>
            csv("미두_기사후보", [
              ["ID", "발행일", "신문", "지면", "제목", "분류", "원문"],
              ...items.map((a) => [...a, original(a[0])]),
            ])
          }
        >
          검색 결과 CSV
        </button>
      </div>
      <div className="page">
        <strong>기사 후보 {items.length.toLocaleString()}건</strong>
        <div>
          <button
            aria-label="이전 페이지"
            disabled={!page}
            onClick={() => move(page - 1)}
          >
            <ChevronLeft />
          </button>
          {page + 1} / {pages}
          <button
            aria-label="다음 페이지"
            disabled={page + 1 >= pages}
            onClick={() => move(page + 1)}
          >
            <ChevronRight />
          </button>
        </div>
      </div>
      {items.slice(page * 15, page * 15 + 15).map((a) => (
        <div className="result" key={a[0]}>
          <time>{pretty(a[1])}</time>
          <span>
            {a[2]} · {a[3]}
          </span>
          <a target="_blank" rel="noreferrer" href={original(a[0])}>
            {a[4]} <ExternalLink size={14} />
          </a>
          {map.has(a[0]) ? (
            <button onClick={() => open(map.get(a[0])!)}>
              <ChartNoAxesCombined size={16} /> 차트
            </button>
          ) : (
            <small>{a[5]}</small>
          )}
        </div>
      ))}
      {!items.length && <p>검색 조건과 일치하는 기사가 없습니다.</p>}
    </main>
  );
}
