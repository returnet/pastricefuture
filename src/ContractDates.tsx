import { useState } from "react";
import { ChartLine, ExternalLink } from "lucide-react";
import { asset, original, pretty, type ContractDate } from "./data";
import "./contracts.css";

export const eventName = (r: ContractDate) =>
  r.kind === "expiry"
    ? "만기 · 당한 납회"
    : "월물 전환 · " + (r.month ? r.month + "월물 " : "") + "신보";

export function ContractDates({
  records,
  selected,
  enabled,
  toggle,
  visit,
}: {
  records: ContractDate[];
  selected: ContractDate[];
  enabled: boolean;
  toggle: (enabled: boolean) => void;
  visit?: (date: string) => void;
}) {
  const [all, setAll] = useState(!selected.length);
  const [filter, setFilter] = useState("");
  const [year, setYear] = useState("");
  const list = all
    ? records.filter(
        (r) => (!filter || r.kind === filter) && r.date.startsWith(year),
      )
    : selected;
  const years = Array.from(new Set(records.map((r) => r.date.slice(0, 4))));
  return (
    <>
      <div className="contract-tools">
        {selected.length > 0 && (
          <button onClick={() => setAll(!all)}>
            {all ? "선택한 표식" : "전체 기록"}
          </button>
        )}
        {all && (
          <>
            <select
              aria-label="만기·전환 연도"
              value={year}
              onChange={(e) => setYear(e.target.value)}
            >
              <option value="">전체 연도</option>
              {years.map((y) => (
                <option key={y}>{y}</option>
              ))}
            </select>
            <select
              aria-label="월물 기록 종류"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              <option value="">전체 종류</option>
              <option value="expiry">만기</option>
              <option value="listing">월물 전환</option>
            </select>
          </>
        )}
        <label>
          <input
            type="checkbox"
            checked={enabled}
            onChange={(e) => toggle(e.target.checked)}
          />
          차트에 표시
        </label>
      </div>
      <div className="contract-body" key={String(all) + year + filter}>
        <p>
          <b>만기</b>는 가장 가까운 월물의 마지막 거래일입니다. <b>전환</b>은 새
          월물이 거래를 시작한 날입니다. 실물 인도일과 개인의 롤오버 날짜는
          별개입니다.
        </p>
        <small>
          거래일 기준 {list.length}건 · 근거가 없는 날짜는 비워 두었습니다.
          조선신문 시세는 발행일에 표시되어 표식과 어긋날 수 있습니다. 숫자는
          묶인 기록 수입니다.
        </small>
        {list.map((r, i) => (
          <details
            key={r.date + r.kind}
            open={i === 0 || (!all && list.length <= 2)}
          >
            <summary>
              <time>{pretty(r.date)}</time>
              <strong className={r.kind}>{eventName(r)}</strong>
            </summary>
            <p>{r.note}</p>
            {r.proof.map((s, j) => (
              <figure key={s.image}>
                <figcaption>
                  <a href={original(s.id)} target="_blank" rel="noreferrer">
                    {s.paper} {pretty(s.pub)} 발행 · {s.pos} <ExternalLink />
                  </a>
                </figcaption>
                <img
                  loading="lazy"
                  src={asset("/" + s.image)}
                  alt={
                    pretty(r.date) +
                    " " +
                    eventName(r) +
                    " 근거 지면 " +
                    (j + 1)
                  }
                />
              </figure>
            ))}
            {visit && (
              <button onClick={() => visit(r.date)}>
                <ChartLine />
                {pretty(r.date.slice(0, 7))} 차트 보기
              </button>
            )}
          </details>
        ))}
        <small>원지면 제공 · 국립중앙도서관 대한민국 신문아카이브</small>
      </div>
    </>
  );
}
