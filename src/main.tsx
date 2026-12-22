import {
  aggregate,
  connected,
  intervals,
  includesDate,
  label,
  rangeOf,
  readInterval,
  type Interval,
  type Bucket,
} from "./interval";
import { haltPeriod, inPeriod, suspension } from "./halt";
import { useState, useEffect, useRef, useMemo } from "react";
import { createRoot } from "react-dom/client";
import {
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Download,
  Expand,
  CalendarDays,
  ChartCandlestick,
  ChartSpline,
  ChartNoAxesColumn,
  ChartScatter,
  BookOpenText,
  Info,
  X,
  Play,
  Pause,
  ArrowUpRight,
  ArrowDownRight,
  ChartLine,
  BookMarked,
  Newspaper,
} from "lucide-react";
import { Plot } from "./Plot";
import { EventList } from "./Events";
import { Archive } from "./Archive";
import {
  asset,
  candle,
  lastSection,
  colors,
  price,
  metric,
  load,
  csv,
  pretty,
  names,
  original,
  type ContractDate,
  type IndependenceEvent,
  type Dataset,
} from "./data";
import "./style.css";
import { ContractDates } from "./ContractDates";
import { Guide } from "./Guide";
import { BanFace } from "./BanFace";
import { BanPanel } from "./BanPanel";
import { IndependencePanel, Taegeuk } from "./Independence";
import { Reader } from "./Reader";
import { stories, storyFor } from "./stories";

function PeriodTable({
  groups,
  unit,
  candles,
  single,
  selected,
  select,
}: {
  groups: Bucket[];
  unit: Interval;
  candles: boolean;
  single: boolean;
  selected: number;
  select: (n: number) => void;
}) {
  return (
    <div
      className={
        "gridtable period-table" +
        (candles ? " ohlc" : single ? " compact" : "")
      }
    >
      <div>
        <span>{unit === "W" ? "주 시작" : intervals[unit]}</span>
        {(candles
          ? ["시", "고", "저", "종"]
          : single
            ? ["가격(원)"]
            : names
        ).map((n) => (
          <span key={n}>{n}</span>
        ))}
      </div>
      {groups.map(({ date, bar, last, ticks, source }, j) => (
        <button
          key={date}
          aria-pressed={j === selected}
          onClick={() => select(j)}
        >
          <span>
            {unit === "W" ? pretty(date).slice(2) : label(date, unit)}
          </span>
          {candles && bar ? (
            [bar.open, bar.high, bar.low, bar.close].map((v, k) => (
              <span key={k}>{price(v)}</span>
            ))
          ) : candles ||
            single ||
            source.reported ||
            source.basis === "average" ? (
            <span className="dot">
              {candles ? "● " : ""}
              {price(last)}
            </span>
          ) : (
            ticks.map((v, k) => <span key={k}>{price(v)}</span>)
          )}
        </button>
      ))}
    </div>
  );
}
function CandleRow({ q }: { q: Dataset["quotes"][number] }) {
  const bar = candle(q),
    point = lastSection(q);
  return bar ? (
    <>
      {[bar.open, bar.high, bar.low, bar.close].map((v, k) => (
        <span key={k}>{price(v)}</span>
      ))}
    </>
  ) : (
    <span className="dot">
      {point ? "● " + point.step + "절 " + price(point.value) : "—"}
    </span>
  );
}
function App({ data }: { data: Dataset }) {
  const { news } = data;
  const [first, chooseFirst] = useState(
    location.hash.includes("keijo") && data.first.length > 0,
  );
  const all = first ? data.first : data.quotes;
  const [unit, setUnit] = useState(() => readInterval(location.hash));
  const daily = unit === "D";
  const periods = useMemo(
    () =>
      Array.from(
        new Set([
          ...all.map((q) => rangeOf(q.date, unit)),
          ...(!first && daily ? [haltPeriod] : []),
        ]),
      ).sort(),
    [all, unit, first],
  );
  const [cursor, setCursor] = useState(
    () =>
      location.hash.match(/\d{4}-\d{2}-\d{2}/)?.[0] ??
      (location.hash.startsWith("#1919-halt")
        ? "1919-06-02"
        : first
          ? all[0].date
          : "1919-12-26"),
  );
  const [period, periodTo] = useState(() => {
    if (location.hash.includes("-all")) return "";
    if (location.hash.startsWith("#1919-halt")) return haltPeriod;
    const initial =
      all.find((q) => q.date === cursor) ??
      all.find((q) => q.date.startsWith(cursor.slice(0, 7)));
    return initial ? rangeOf(initial.date, unit) : periods[0];
  });
  const rows = useMemo(
    () => all.filter((q) => includesDate(q.date, period, unit)),
    [all, period, unit],
  );
  const groups = useMemo(() => aggregate(rows, unit), [rows, unit]);
  const total = groups.length;
  const index = groups.findIndex((g) =>
    g.members.some((q) => q.date === cursor),
  );
  const i = index < 0 ? total - 1 : index;
  const group = groups[i];
  function select(n: number) {
    setCursor(groups[n].source.date);
  }
  const [eventsOn, toggle] = useState(true);
  const [newsDay, newsOn] = useState("");
  const [candles, setCandles] = useState(location.hash.endsWith("-bars"));
  const [reading, read] = useState(() => {
    const slug = location.hash.slice(6);
    return location.hash.startsWith("#read-") &&
      (slug === "words" || stories.some((s) => s.slug === slug))
      ? slug
      : "";
  });
  function openReading(slug: string) {
    setModal("");
    setPlay(false);
    setReplay(false);
    switchTab(false);
    read(slug);
    window.scrollTo(0, 0);
  }
  const [archive, switchTab] = useState(location.hash === "#news");
  const [shown, show] = useState([true, true, true]),
    [points, dots] = useState(false),
    [ma, avg] = useState(false),
    [volume, vol] = useState(true);
  const [replay, setReplay] = useState(false),
    [play, setPlay] = useState(false);
  const [modal, setModal] = useState(""),
    dialog = useRef<HTMLDialogElement>(null);
  const [tab, detail] = useState("근거 지면");
  const byId = useMemo(() => new Map(news.map((a) => [a[0], a])), [news]);
  const row = group.source,
    article = byId.get(row.id)!;
  const bulletin = row.basis === "publication";
  const report = row.reported;
  const singlePrint = report && report[3] === null;
  const reportName = singlePrint
    ? "선한 · 전장 제1절 시가"
    : row.kind === "reopen"
      ? "선한 · 재개일 전장"
      : "전장 · 원문 시세";
  const average = row.basis === "average";
  const closingOnly = rows.every(
    (q) => q.basis === "average" || q.ticks.every((v) => v === null),
  );
  const useVolume = volume && rows.some((q) => q.volume != null);
  function switchSeries(useFirst: boolean, d?: string) {
    const target = useFirst ? data.first : data.quotes;
    const desired = d ?? (useFirst ? target[0].date : "1919-12-26");
    const nextUnit = d ? "D" : unit;
    if (!target.some((q) => q.date === desired)) return;
    setReplay(false);
    setPlay(false);
    chooseFirst(useFirst);
    setUnit(nextUnit);
    periodTo(rangeOf(desired, nextUnit));
    setCursor(desired);
    show([true, true, true]);
    avg(false);
    detail("근거 지면");
  }
  function changeUnit(nextUnit: Interval) {
    if (nextUnit === unit) return;
    const date = index < 0 ? row.date : cursor;
    setPlay(false);
    setReplay(false);
    setUnit(nextUnit);
    setCursor(date);
    periodTo(rangeOf(date, nextUnit));
  }
  const notes = data.notes.filter((n) => n.id === row.id);
  const visibleGroups = useMemo(
    () => (replay ? groups.slice(0, i + 1) : groups),
    [groups, replay, i],
  );
  const visible = useMemo(
    () => (replay ? visibleGroups.flatMap((g) => g.members) : rows),
    [rows, replay, visibleGroups],
  );
  // A delayed issue can report an earlier trading day. Do not show an
  // article as available before all the visible evidence was published.
  const cutoff = replay
    ? visible.reduce((latest, q) => {
        const pub = byId.get(q.id)![1];
        return pub > latest ? pub : latest;
      }, article[1])
    : "9999-12-31";
  const [banKeys, setBanKeys] = useState<string[]>([]);
  const [banOn, setBanOn] = useState(true);
  const sources = useMemo(
    () =>
      replay
        ? data.ban.filter((s) => s.date.length === 10 && s.date <= cutoff)
        : data.ban,
    [data.ban, replay, cutoff],
  );
  function inView(date: string) {
    if (period) return includesDate(date, period, unit);
    return (
      date.slice(0, 7) >= all[0].date.slice(0, 7) &&
      date.slice(0, 7) <= all.at(-1)!.date.slice(0, 7)
    );
  }
  const [contractsOn, setContractsOn] = useState(true);
  const [showEstimates, setShowEstimates] = useState(true);
  const [contractSelection, chooseContracts] = useState<ContractDate[]>([]);
  const publishedContracts = useMemo(
    () =>
      data.contracts.filter((r) =>
        r.estimate
          ? showEstimates && !replay
          : r.proof.every((s) => s.pub <= cutoff),
      ),
    [data.contracts, cutoff, replay, showEstimates],
  );
  const contractMarkers = useMemo(
    () => (contractsOn ? publishedContracts.filter((r) => inView(r.date)) : []),
    [contractsOn, publishedContracts, period, unit, all],
  );
  function openContracts(items: ContractDate[]) {
    setPlay(false);
    chooseContracts(items);
    setModal("contracts");
  }
  const banMarkers = useMemo(
    () => (banOn ? sources.filter((s) => s.timeline && inView(s.date)) : []),
    [banOn, sources, period, unit, all],
  );
  function openBan(keys: string[]) {
    setPlay(false);
    setBanKeys(keys);
    setModal("ban");
  }
  const [historyOn, setHistoryOn] = useState(true);
  const [historySelection, selectHistory] = useState<IndependenceEvent[]>([]);
  const through = replay ? visible.at(-1)!.date : cutoff;
  const movementTimeline = useMemo(
    () => data.independence.filter((e) => e.date <= through),
    [data.independence, through],
  );
  const historyMarkers = useMemo(
    () => (historyOn ? movementTimeline.filter((e) => inView(e.date)) : []),
    [historyOn, movementTimeline, period, unit, all],
  );
  function openIndependence(items: IndependenceEvent[]) {
    setPlay(false);
    selectHistory(items);
    setModal("independence");
  }
  function visitMonth(
    date: string,
    layer: "ban" | "contract" | "independence" = "ban",
  ) {
    if (
      layer === "independence" &&
      date >= suspension.from &&
      date <= suspension.through
    ) {
      setHistoryOn(true);
      switchSeries(false, suspension.reopened);
      periodTo(haltPeriod);
      setModal("");
      return;
    }
    const month = date.slice(0, 7);
    const useFirst =
      layer !== "ban" && data.first.some((q) => q.date === date)
        ? true
        : all.some((q) => q.date.startsWith(month))
          ? first
          : !first;
    const quotes = (useFirst ? data.first : data.quotes).filter((q) =>
      q.date.startsWith(month),
    );
    // A publication can fall on a non-trading day or after the last surviving price.
    const target = quotes.find((q) => q.date >= date) ?? quotes.at(-1);
    if (!target) return;
    switchSeries(useFirst, target.date);
    if (layer === "contract") setContractsOn(true);
    else if (layer === "independence") setHistoryOn(true);
    else setBanOn(true);
    setModal("");
  }
  const periodEvents = useMemo(
    () => data.events.filter((e) => e.date <= cutoff),
    [data.events, cutoff],
  );
  const markers = useMemo(
    () => (eventsOn ? periodEvents.filter((e) => inView(e.date)) : []),
    [eventsOn, periodEvents, period, unit, all],
  );
  function changePeriod(p: string, d?: string, series = all) {
    const nextUnit = d ? "D" : unit;
    const list = series.filter((q) => includesDate(q.date, p, nextUnit));
    if (!list.length) return;
    const target =
      list.find((q) => q.date === (p === haltPeriod ? "1919-06-02" : d)) ??
      list.at(-1)!;
    setPlay(false);
    setReplay(false);
    setUnit(nextUnit);
    periodTo(p);
    setCursor(target.date);
  }
  function eventModal(d: string) {
    setPlay(false);
    newsOn(d);
    setModal("events");
  }
  const barMode = candles;
  const bar = group.bar;
  const last = lastSection(row);
  const single = closingOnly || first;
  const preferred = [2, 1, 0].find((k) => shown[k] && group.ticks[k] !== null);
  const kActive = preferred ?? (shown[2] ? 2 : shown[1] ? 1 : 0);
  const useLast = barMode || single || average || !!report;
  const far = useLast ? group.last : group.ticks[kActive];
  const previous = groups[i - 1];
  const prev =
    previous && connected(previous, group, unit)
      ? daily && barMode && !single && !report && !average
        ? bar
          ? previous.bar?.close
          : null
        : useLast
          ? previous.last
          : previous.ticks[kActive]
      : null;
  const priceOnSheet = useLast ? group.last : row.ticks[kActive];
  const change = prev != null && far != null ? metric([prev, far], 3) : null;
  const day = i.toString();
  useEffect(() => {
    history.replaceState(
      null,
      "",
      reading
        ? "#read-" + reading
        : archive
          ? "#news"
          : (period === haltPeriod ? "#1919-halt-" : "#") +
            (index < 0 ? row.date : cursor) +
            (first ? "-keijo" : "") +
            (daily ? "" : "-" + unit) +
            (!period && unit !== "Y" ? "-all" : "") +
            (candles ? "-bars" : ""),
    );
  }, [row, archive, reading, candles, first, period, unit, cursor, index]);
  useEffect(() => {
    if (modal) dialog.current?.showModal();
    else dialog.current?.close();
  }, [modal]);
  useEffect(() => {
    if (!play) return;
    if (i === total - 1) {
      setPlay(false);
      return;
    }
    const id = setTimeout(() => select(i + 1), 1350);
    return () => clearTimeout(id);
  }, [i, play, total]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (
        modal ||
        archive ||
        reading ||
        e.altKey ||
        e.metaKey ||
        e.ctrlKey ||
        e.target instanceof HTMLInputElement ||
        e.target instanceof HTMLSelectElement
      )
        return;
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
        e.preventDefault();
        setPlay(false);
        select(
          Math.max(
            0,
            Math.min(total - 1, i + (e.key === "ArrowLeft" ? -1 : 1)),
          ),
        );
      }
    };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [i, archive, reading, modal, total, groups]);
  function download() {
    if (!daily) {
      csv("인천미두_" + intervals[unit], [
        [
          "기간 시작",
          "첫 관측일",
          "마지막 관측일",
          "관측일 수",
          "시",
          "고",
          "저",
          "종",
          "마지막 판독값",
          "당한 마지막 값",
          "중한 마지막 값",
          "선한 또는 대표 마지막 값",
          "확인 거래량 합계",
          "부분 관측",
          "기준 혼합",
          "마지막 관측 지면",
        ],
        ...visibleGroups.map((g) => [
          g.date,
          g.members[0].date,
          g.source.date,
          g.members.length,
          ...(g.bar
            ? [g.bar.open, g.bar.high, g.bar.low, g.bar.close].map(price)
            : [null, null, null, null]),
          price(g.last),
          ...g.ticks.map((v) => (v === null ? null : price(v))),
          g.volume,
          g.partial ? "예" : "",
          g.mixed ? "예" : "",
          original(g.source.id),
        ]),
      ]);
      return;
    }
    if (first) {
      csv("경성일보_선한_제1절", [
        ["거래일", "발행일", "선한 제1절(원)", "상태", "출처"],
        ...visible.map((q) => [
          q.date,
          byId.get(q.id)![1],
          price(q.ticks[2]),
          q.quality,
          original(q.id),
        ]),
      ]);
      return;
    }
    if (
      visible.some((q) => q.sessions || q.reported || q.basis === "average")
    ) {
      const cols = Array.from(
        { length: 10 },
        (_, i) => String(i + 1) + "절(원)",
      );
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
          "판독상태",
          "출처",
        ],
        ...visible.flatMap((q) => {
          const ref = byId.get(q.id)!;
          const make = (
            s: (number | null)[],
            kind: string,
            states?: string[],
          ) => [
            q.basis === "publication" ? "발행일" : "거래일",
            q.date,
            ref[1],
            ref[2],
            kind,
            ...cols.map((_, k) => (s[k] != null ? price(s[k]) : null)),
            ...(q.reported ?? [null, null, null, null]).map((v) =>
              v === null ? null : price(v),
            ),
            states?.join(" ") || q.quality,
            original(q.id),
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
              ),
            ];
          if (q.sessions) return q.sessions.map((s, j) => make(s, names[j]));
          if (q.basis === "average") return [make(q.sections, "평균가격")];
          return [
            make(q.sections, "공정가격", q.status?.slice(3)),
            ...q.ticks.map((x, j) =>
              make(
                [x],
                names[j] + " 장입가격(단일값)",
                q.status?.slice(j, j + 1),
              ),
            ),
          ];
        }),
      ]);
      return;
    }
    if (barMode) {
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
          "시",
          "고",
          "저",
          "종",
          "보조점 절",
          "보조점 가격",
          "판독 상태",
          "단위 문맥 복원",
          "지면 출처",
        ],
        ...visible.map((q) => {
          const b = candle(q),
            point = b ? null : lastSection(q);
          return [
            q.date,
            byId.get(q.id)![1],
            ...q.sections.map((n) => (n === null ? null : price(n))),
            ...(q.sections.length === 5 ? [null] : []),
            ...(b
              ? [b.open, b.high, b.low, b.close].map(price)
              : [null, null, null, null]),
            point?.step ?? null,
            point?.value != null ? price(point.value) : null,
            q.quality,
            q.status
              ?.slice(3)
              .map((v, j) => (v === "unit_context" ? j + 1 + "절" : ""))
              .filter(Boolean)
              .join(" ") ?? "",
            original(q.id),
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
        ...q.ticks.map((v) => (v == null ? null : price(v))),
        q.volume,
        q.quality +
          (q.status?.slice(0, 3).includes("unit_context")
            ? " · 단위 문맥 복원"
            : ""),
        original(q.id),
      ]),
    ]);
  }
  function nav(n: number) {
    setPlay(false);
    select(n);
  }
  function charts(n: number) {
    nav(n);
    read("");
    switchTab(false);
    window.scrollTo(0, 0);
  }
  function timeline() {
    setReplay(!replay);
    setPlay(!replay);
    select(replay ? total - 1 : 0);
  }
  const control = (
    <div className="step">
      <button
        aria-label={
          !daily
            ? "이전 " + intervals[unit]
            : bulletin
              ? "이전 발행일"
              : "이전 거래일"
        }
        disabled={i === 0}
        onClick={() => nav(i - 1)}
      >
        <ChevronLeft />
      </button>
      <strong>
        {label(group.date, unit)}
        {unit === "W" ? " 주" : ""}
      </strong>
      <button
        aria-label={
          !daily
            ? "다음 " + intervals[unit]
            : bulletin
              ? "다음 발행일"
              : "다음 거래일"
        }
        disabled={i === total - 1}
        onClick={() => nav(i + 1)}
      >
        <ChevronRight />
      </button>
    </div>
  );
  return (
    <>
      <header>
        <div className="brand">
          <img src={asset("/seal.svg")} alt="" />
          인천 미두 시세록
        </div>
        <nav>
          <button
            className={!archive && !reading ? "on" : ""}
            onClick={() => charts(i)}
          >
            <ChartLine />
            시세 차트
          </button>
          <button
            className={archive ? "on" : ""}
            onClick={() => {
              read("");
              switchTab(true);
              setPlay(false);
              setReplay(false);
            }}
          >
            <Newspaper />
            기사 색인
          </button>
          <button onClick={() => eventModal("")}>
            <BookOpenText />
            신문 이벤트
          </button>
          <button
            className={reading ? "on" : ""}
            onClick={() =>
              openReading(reading || storyFor(row.id)?.slug || stories[0].slug)
            }
          >
            <BookMarked />
            미두 읽기
          </button>
        </nav>
        <div className="actions">
          <button
            onClick={() => {
              setPlay(false);
              setModal("about");
            }}
            title="자료 안내"
          >
            <Info />
            <span>자료 안내</span>
          </button>
          {!archive && !reading && (
            <button
              className="dark"
              onClick={download}
              aria-label="시세 CSV 저장"
            >
              <Download />
              <span>CSV 저장</span>
            </button>
          )}
        </div>
      </header>
      {reading ? (
        <Reader
          data={data}
          slug={reading}
          choose={openReading}
          chart={(q) => {
            const useFirst = q.basis === "first";
            switchSeries(useFirst, q.date);
            if (q.kind === "reopen")
              changePeriod(haltPeriod, q.date, data.quotes);
            setCandles(!useFirst && q.kind !== "issue");
            dots(false);
            toggle(true);
            read("");
            window.scrollTo(0, 0);
          }}
        />
      ) : archive ? (
        <Archive
          data={data}
          open={(n) => {
            const item = [...data.quotes, ...data.first][n];
            switchSeries(item.basis === "first", item.date);
            switchTab(false);
            window.scrollTo(0, 0);
          }}
        />
      ) : (
        <main className="desk">
          <section className="market">
            <div className="heading">
              <div>
                <div className="eyebrow">
                  {row.market ?? "仁川期米"} <span /> {article[2]} ·{" "}
                  {bulletin ? "발행일" : "거래일"}
                </div>
                <div className="title">
                  <h1>인천 미두</h1>
                  <span>
                    {!daily
                      ? intervals[unit] +
                        " · " +
                        (first
                          ? "선한 1절"
                          : barMode
                            ? "전장 관측가"
                            : useLast
                              ? "마지막 판독가"
                              : names[kActive] + " 마지막 값")
                      : report
                        ? reportName
                        : first
                          ? "선한 · 전장 1절"
                          : average
                            ? "전장 평균가격 · " +
                              (last ? last.step + "절" : "미기재")
                            : closingOnly
                              ? "전장 마지막 판독가"
                              : barMode
                                ? (bulletin ? "선한 · " : "전장 공정가격 · ") +
                                  (last ? last.step + "절" : "미기재")
                                : names[kActive] +
                                  (bulletin ? " 마지막 판독가" : " 장입가격")}
                  </span>
                  <button
                    aria-label="가격 설명"
                    onClick={() => {
                      setPlay(false);
                      setModal("about");
                    }}
                  >
                    <Info size={15} />
                  </button>
                </div>
                <div className="quote">
                  <strong>{price(far)}</strong>원{" "}
                  {change != null && (
                    <span className={change >= 0 ? "rise" : "fall"}>
                      {change >= 0 ? <ArrowUpRight /> : <ArrowDownRight />}
                      {change >= 0 ? "+" : ""}
                      {((far! - prev!) / 1000).toFixed(2)} (
                      {change >= 0 ? "+" : ""}
                      {change.toFixed(2)}%)
                    </span>
                  )}
                </div>
              </div>
              <div className="rightDate">
                {control}
                <small>
                  {change == null
                    ? "비교값 없음"
                    : daily
                      ? "직전 관측일 대비"
                      : "직전 " + intervals[unit] + " 대비"}{" "}
                  · 전장
                </small>
              </div>
            </div>
            {data.first.length > 0 && (
              <div className="feeds">
                <button
                  aria-pressed={!first}
                  onClick={() => {
                    if (first) switchSeries(false);
                  }}
                >
                  매일신보 · 조선신문
                </button>
                <button
                  aria-pressed={first}
                  onClick={() => {
                    if (!first) switchSeries(true);
                  }}
                >
                  경성일보 · 1절
                </button>
                <div className="feed-layers">
                  <button
                    className="ban-open"
                    aria-haspopup="dialog"
                    onClick={() => openBan([])}
                  >
                    <BanFace /> 미두왕
                  </button>
                  <button
                    className="ind-open"
                    aria-haspopup="dialog"
                    onClick={() => openIndependence([])}
                  >
                    <Taegeuk /> 독립운동
                  </button>
                  <button
                    className="contract-open"
                    aria-haspopup="dialog"
                    onClick={() => openContracts([])}
                  >
                    <CalendarDays />
                    만기·전환
                  </button>
                </div>
              </div>
            )}
            <div className="range">
              <div className="intervals" role="group" aria-label="차트 주기">
                {(Object.keys(intervals) as Interval[]).map((k) => (
                  <button
                    key={k}
                    aria-pressed={unit === k}
                    title={intervals[k]}
                    aria-label={k + " · " + intervals[k]}
                    onClick={() => changeUnit(k)}
                  >
                    {k}
                  </button>
                ))}
              </div>
              {unit === "Y" ? (
                <span className="year-range">전체 기간</span>
              ) : (
                <>
                  <button
                    aria-label={daily ? "이전 월" : "이전 연도"}
                    disabled={periods.indexOf(period) <= 0}
                    onClick={() =>
                      changePeriod(periods[periods.indexOf(period) - 1])
                    }
                  >
                    <ChevronLeft />
                  </button>
                  <select
                    aria-label="차트 조회 기간"
                    value={period}
                    onChange={(e) => changePeriod(e.target.value)}
                  >
                    {!daily
                      ? periods.map((p) => (
                          <option value={p} key={p}>
                            {p}년{unit === "W" ? " · 주별" : " · 월별"}
                          </option>
                        ))
                      : [false, true].map((b) => (
                          <optgroup
                            key={String(b)}
                            label={
                              b
                                ? "조선신문 · 발행일"
                                : first
                                  ? "경성일보 · 거래일"
                                  : "매일신보 · 거래일"
                            }
                          >
                            {periods
                              .filter((p) =>
                                all.some(
                                  (q) =>
                                    inPeriod(q.date, p) &&
                                    (q.basis === "publication") === b,
                                ),
                              )
                              .map((p) => (
                                <option key={p} value={p}>
                                  {p === haltPeriod
                                    ? "1919년 3~6월 · 거래소 휴회"
                                    : p.replace("-", "년 ") + "월"}
                                </option>
                              ))}
                          </optgroup>
                        ))}
                    <option value="">전체 기간</option>
                  </select>
                  <button
                    aria-label={daily ? "다음 월" : "다음 연도"}
                    disabled={!period || period === periods.at(-1)}
                    onClick={() =>
                      changePeriod(periods[periods.indexOf(period) + 1])
                    }
                  >
                    <ChevronRight />
                  </button>
                </>
              )}
              <button
                className="event-switch"
                aria-pressed={eventsOn}
                onClick={() => toggle(!eventsOn)}
              >
                <i />
                이벤트 {eventsOn ? markers.length : "끔"}
              </button>
              <button className="all-events" onClick={() => eventModal("")}>
                목록
              </button>
            </div>
            <div className="tools">
              <div className="segment">
                <button
                  title="라인 차트"
                  aria-label="라인 차트"
                  aria-pressed={!points && !barMode}
                  onClick={() => {
                    dots(false);
                    setCandles(false);
                  }}
                >
                  <ChartLine />
                </button>
                <button
                  aria-label="캔들 차트"
                  title={
                    daily
                      ? "전장 절별 가격 캔들"
                      : intervals[unit] + " 관측 가격 캔들"
                  }
                  aria-pressed={barMode}
                  onClick={() => {
                    setCandles(true);
                    dots(false);
                  }}
                >
                  <ChartCandlestick />
                </button>
                <button
                  aria-label="점 차트"
                  title="점 차트"
                  aria-pressed={points}
                  onClick={() => {
                    dots(true);
                    setCandles(false);
                  }}
                >
                  <ChartScatter />
                </button>
              </div>
              <button
                aria-pressed={ma}
                disabled={!barMode && !shown[2]}
                onClick={() => avg(!ma)}
                title={
                  !daily
                    ? "연속된 " + intervals[unit] + " 3개의 이동평균"
                    : barMode
                      ? "완전한 3개 관측일의 마지막 절 이동평균"
                      : "선한 장입가격 3개 관측치 이동평균"
                }
              >
                <ChartSpline />
                이동평균
              </button>
              <button
                aria-pressed={useVolume}
                disabled={!rows.some((q) => q.volume !== null)}
                onClick={() => vol(!volume)}
              >
                <ChartNoAxesColumn />
                거래량
              </button>
              <button
                className="replay"
                aria-pressed={replay}
                onClick={timeline}
              >
                <Play size={15} />
                {replay ? "재생 종료" : "리플레이"}
              </button>
            </div>
            {!daily && (
              <div className="bucket-info">
                <strong>{intervals[unit]}</strong>{" "}
                {pretty(group.members[0].date)} – {pretty(row.date)} · 관측{" "}
                {group.members.length}일
                {group.partial && (
                  <span>{first ? "제1절만 집계" : "일부 관측"}</span>
                )}
                {group.mixed && <span>복수 기준</span>}
              </div>
            )}
            {(daily && (first || singlePrint)) ||
            (!barMode && (single || average || report)) ? (
              <div className="legend bars">
                <span>
                  {report
                    ? singlePrint
                      ? "선한 제1절 시가"
                      : "전장 종가"
                    : first
                      ? "선한 제1절"
                      : average
                        ? "평균가격 마지막 판독값"
                        : "공정가격 마지막 판독값"}{" "}
                  <b>{price(far)}원</b>
                </span>
              </div>
            ) : barMode ? (
              <div className="legend bars">
                {bar ? (
                  <>
                    {["시", "고", "저", "종"].map((s, k) => (
                      <span key={s}>
                        {s}{" "}
                        <b>
                          {price([bar.open, bar.high, bar.low, bar.close][k])}
                        </b>
                      </span>
                    ))}
                  </>
                ) : (
                  <span>
                    {!daily
                      ? "마지막 판독가 " + price(group.last) + "원"
                      : last
                        ? "제" +
                          last.step +
                          "절 " +
                          price(last.value) +
                          "원 · 일부 절 판독 보류"
                        : "판독값 없음"}
                  </span>
                )}
                <small>
                  <i /> {daily ? "일부 판독" : "단일·불완전 관측"}
                </small>
                {ma && <small>MA 3</small>}
              </div>
            ) : (
              <div className="legend">
                {[2, 1, 0].map((k) => (
                  <button
                    key={k}
                    aria-pressed={shown[k]}
                    onClick={() => {
                      if (shown[k] && shown.filter(Boolean).length === 1)
                        return;
                      show(shown.map((v, j) => (j === k ? !v : v)));
                      if (k === 2) avg(false);
                    }}
                  >
                    <i style={{ background: shown[k] ? colors[k] : "#ccc" }} />
                    {names[k]}{" "}
                    <b title={group.tickDates[k]}>{price(group.ticks[k])}</b>
                  </button>
                ))}
                {ma && <small>선한 MA 3</small>}
              </div>
            )}
            <Plot
              period={period}
              unit={unit}
              key={String(first) + period + unit}
              single={closingOnly || first}
              contracts={contractMarkers}
              openContracts={openContracts}
              ban={banMarkers}
              openBan={openBan}
              independence={historyMarkers}
              openIndependence={openIndependence}
              events={markers}
              openNews={eventModal}
              candles={barMode}
              replay={replay}
              rows={visibleGroups}
              chosen={i}
              shown={shown}
              points={points}
              volume={useVolume}
              ma={ma}
              select={nav}
            />
            <div className="timebar">
              {replay ? (
                <>
                  <button
                    aria-label={play ? "일시 정지" : "재생"}
                    onClick={() => {
                      if (i === total - 1) select(0);
                      setPlay(!play);
                    }}
                  >
                    {play ? <Pause /> : <Play />}
                  </button>
                  <b>발행 {pretty(cutoff)}</b>
                </>
              ) : (
                <span>
                  {daily
                    ? pretty(rows[0].date).slice(period ? 5 : 0)
                    : label(groups[0].date, unit)}
                </span>
              )}
              <input
                aria-label={daily ? "관측일 선택" : intervals[unit] + " 선택"}
                type="range"
                value={day}
                min="0"
                max={total - 1}
                onChange={(e) => nav(+e.target.value)}
              />
              <span>
                {replay
                  ? i + 1 + " / " + total
                  : daily
                    ? pretty(rows.at(-1)!.date).slice(period ? 5 : 0)
                    : label(groups.at(-1)!.date, unit)}
              </span>
            </div>
            <div className="footnote flexnote">
              <small className="eventkey">
                <span>미</span> 미두·쌀 <span>경</span> 경제 <span>사</span>{" "}
                사회·생활
                {historyMarkers.length > 0 && (
                  <>
                    <Taegeuk />
                    독립운동
                  </>
                )}
                {banMarkers.length > 0 && (
                  <>
                    <BanFace />
                    미두왕
                  </>
                )}
              </small>
              <div>
                <span>관측 {visible.length}일</span>
                {!period &&
                  !first &&
                  "매일신보는 거래일, 조선신문은 발행일 기준입니다. "}
                {!daily ? (
                  <>
                    {intervals[unit]} {visibleGroups.length}개 ·{" "}
                    {unit === "W" && "월요일 시작 · "}
                    {barMode
                      ? "확인된 값의 처음·최고·최저·마지막 가격입니다. 한 날의 불완전한 자료는 점으로 표시합니다."
                      : "기간 안에서 마지막으로 판독한 값을 표시합니다."}{" "}
                    거래량은 확인분만 합산합니다. 월물·기준이 바뀔 수 있어 연속
                    계약의 수익률과 다릅니다.
                  </>
                ) : period === haltPeriod && !replay ? (
                  "3월 20일 휴회 확인 · 6월 2일 거래 재개. 회색은 거래가 중단된 구간입니다. 원형 표시를 누르면 해당 발행일 기사가 열립니다."
                ) : report ? (
                  singlePrint ? (
                    bulletin ? (
                      "조선신문 발행일 기준입니다. 선한 제1절의 시가만 판독해 점으로 표시합니다."
                    ) : (
                      "전장 기사에서 확인한 선한 제1절 시가입니다."
                    )
                  ) : (
                    "신문의 시가·고가·저가·종가를 직접 판독한 전장 시세입니다. 라인은 종가를 표시합니다."
                  )
                ) : first ? (
                  "표제에 적힌 거래일의 선한 제1절 가격입니다. 캔들 모드에서는 점으로 표시합니다."
                ) : average ? (
                  "해당 월물의 전장 1~5절 평균가격입니다. 장입가격과 구분해 표시합니다."
                ) : closingOnly ? (
                  "월물별 장입가격을 읽기 어려운 기간입니다. 마지막으로 판독한 절의 공정가격을 표시합니다."
                ) : bulletin ? (
                  "발행일 기준입니다. 라인은 월물별 마지막 판독가, 캔들은 선한의 전장 절별 가격입니다."
                ) : barMode ? (
                  "각 지면에 실린 전장 5절 또는 6절의 공정가격을 요약했습니다. 일부 절이 빠진 날은 마지막으로 읽힌 가격을 점으로 표시합니다."
                ) : (
                  "월물별 장입가격입니다. 월 경계와 판독 공백에서 선을 끊습니다."
                )}
              </div>
            </div>
          </section>
          <aside>
            <div className="sidehead">
              <h2>
                <BookOpenText />
                사료 대조
              </h2>
              <button
                className="draft"
                onClick={() => {
                  setPlay(false);
                  setModal("about");
                }}
              >
                {row.quality === "machine" ? "자동 판독 · 미검수" : "초벌 판독"}
              </button>
            </div>
            <div className="sidetabs">
              {["근거 지면", "가격표"].map((t) => (
                <button
                  className={tab === t ? "on" : ""}
                  key={t}
                  onClick={() => detail(t)}
                >
                  {t}
                </button>
              ))}
            </div>
            {!daily && (
              <details key={group.date} className="bucket-sources">
                <summary>
                  일별 근거 {group.members.length}건 · {pretty(row.date)} 기준
                </summary>
                <div>
                  {group.members.map((q) => (
                    <button
                      key={q.id}
                      onClick={() => switchSeries(first, q.date)}
                    >
                      {pretty(q.date)} · 일봉 보기
                    </button>
                  ))}
                </div>
              </details>
            )}
            {tab === "근거 지면" ? (
              <div className="proof">
                <div className="paper">
                  <strong>{article[2]}</strong>
                  <span>
                    {pretty(article[1])} 발행 · {article[3].split(" ")[0]}
                  </span>
                </div>
                <button
                  className="scan"
                  aria-label="지면 확대"
                  onClick={() => {
                    setPlay(false);
                    setModal("image");
                  }}
                >
                  <img
                    alt={row.date + " 가격표 원문"}
                    key={row.id}
                    src={asset("/" + row.image)}
                  />
                  <span>
                    <Expand size={17} />
                  </span>
                </button>
                <small className="credit">이미지 출처: 국립중앙도서관</small>
                <div className="reading">
                  <div className="date">
                    <strong>
                      {pretty(row.date)} {bulletin ? "발행" : "전장"}
                    </strong>
                    <span>
                      {report
                        ? singlePrint
                          ? "先限 · 寄"
                          : "初付 · 高價 · 低價 · 止價"
                        : first
                          ? "先限"
                          : average
                            ? "平均價格"
                            : closingOnly
                              ? "公定價格"
                              : bulletin
                                ? barMode
                                  ? "先限"
                                  : "월물별"
                                : barMode
                                  ? "公定價格"
                                  : "帳入價格"}
                    </span>
                  </div>
                  {report
                    ? report.map((v, j) =>
                        v === null ? null : (
                          <div key={j}>
                            {["시가", "고가", "저가", "종가"][j]}
                            <span>
                              {singlePrint
                                ? "선한 제1절"
                                : row.kind === "reopen"
                                  ? "시황 기사"
                                  : "전장 표"}
                            </span>
                            <b>{price(v)}원</b>
                          </div>
                        ),
                      )
                    : barMode || closingOnly || average || first
                      ? row.sections.map((v, k) => (
                          <div key={k}>
                            제{k + 1}절
                            <span title={row.readings?.[k + 3] ?? undefined}>
                              {v === null
                                ? "판독 보류"
                                : !bar && k + 1 === last?.step
                                  ? "● 차트 표시"
                                  : ""}
                              {row.status?.[k + 3] === "unit_context"
                                ? " 단위 복원 *"
                                : ""}
                            </span>
                            <b>
                              {price(v)}
                              {v == null ? "" : "원"}
                            </b>
                          </div>
                        ))
                      : [0, 1, 2].map((k) => (
                          <div key={k}>
                            <i style={{ background: colors[k] }} />
                            {names[k]}
                            <span title={row.readings?.[k] ?? undefined}>
                              {row.raw[k] || "미기재"}
                              {row.status?.[k] === "unit_context" ? " *" : ""}
                            </span>
                            <b>
                              {price(row.ticks[k])}
                              {row.ticks[k] != null ? "원" : ""}
                            </b>
                          </div>
                        ))}
                  <div>
                    <span>거래량</span>
                    <b>{row.volume?.toLocaleString() ?? "—"} 석</b>
                  </div>
                </div>
                {row.sessions && (
                  <details className="extra-series">
                    <summary>월물별 절 가격 전체 보기</summary>
                    <table>
                      <thead>
                        <tr>
                          <th>절</th>
                          {names.map((n) => (
                            <th key={n}>{n}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {row.sections.map((_, j) => (
                          <tr key={j}>
                            <td>{j + 1}</td>
                            {row.sessions!.map((s, k) => (
                              <td key={k}>{price(s[j])}</td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </details>
                )}
                {row.other && (
                  <a
                    className="source"
                    href={original(row.other)}
                    target="_blank"
                    rel="noreferrer"
                  >
                    {pretty(row.trade!)} 경성일보 대조 <ExternalLink />
                  </a>
                )}
                <p className="unitnote">
                  당시 1원(圓) = 100전(錢)
                  {priceOnSheet !== null
                    ? " · " +
                      Math.floor(priceOnSheet / 1000) +
                      "원 " +
                      Math.round((priceOnSheet % 1000) / 10) +
                      "전"
                    : ""}
                </p>
                {row.status?.includes("unit_context") && (
                  <p className="unitnote">
                    * 일부 단위를 같은 표와 전후 시세로 복원했습니다.
                  </p>
                )}
                <a
                  className="source"
                  target="_blank"
                  rel="noreferrer"
                  href={original(row.id)}
                >
                  신문아카이브 원문 열기 <ExternalLink />
                </a>
                {!replay && storyFor(row.id) && (
                  <button
                    className="read-here"
                    onClick={() => openReading(storyFor(row.id)!.slug)}
                  >
                    <BookMarked /> {storyFor(row.id)!.short} 읽기
                  </button>
                )}
                {notes.length > 0 && (
                  <div className="notes">
                    <strong>같은 지면의 시황 · {pretty(notes[0].date)}</strong>
                    {notes.map((n) => (
                      <p key={n.section + n.contract}>
                        {n.section} {n.contract} ·{" "}
                        {n.ticks === null
                          ? "거래 불성립"
                          : price(n.ticks) + "원"}{" "}
                        <small>{n.raw}</small>
                      </p>
                    ))}
                  </div>
                )}
              </div>
            ) : !daily ? (
              <PeriodTable
                groups={visibleGroups}
                unit={unit}
                candles={candles}
                single={single}
                selected={i}
                select={nav}
              />
            ) : (
              <div
                className={
                  first || (!barMode && closingOnly)
                    ? "gridtable compact"
                    : barMode
                      ? "gridtable ohlc"
                      : "gridtable"
                }
              >
                <div>
                  <span>{bulletin ? "발행일" : "거래일"}</span>
                  {(first || (!barMode && closingOnly)
                    ? ["가격(원)"]
                    : barMode
                      ? ["시", "고", "저", "종"]
                      : names
                  ).map((n) => (
                    <span key={n}>{n}</span>
                  ))}
                </div>
                {visible.map((q, j) => (
                  <button
                    aria-pressed={i === j}
                    key={q.date}
                    onClick={() => nav(j)}
                  >
                    <span>{pretty(q.date).slice(period ? 5 : 2)}</span>
                    {first || (!barMode && closingOnly) ? (
                      <span className="dot">
                        {price(lastSection(q)?.value ?? null)}
                      </span>
                    ) : !barMode && q.reported ? (
                      <span className="dot">
                        {price(lastSection(q)?.value ?? null)}원
                      </span>
                    ) : barMode ? (
                      <CandleRow q={q} />
                    ) : (
                      q.ticks.map((v, k) => <span key={k}>{price(v)}</span>)
                    )}
                  </button>
                ))}
                <small>단위 원 · 미기재와 판독 보류는 빈 값으로 표시</small>
              </div>
            )}
          </aside>
        </main>
      )}
      <footer>
        <span>
          국립중앙도서관 대한민국 신문아카이브 · 데이터{" "}
          {data.release.slice(0, 8)}
        </span>
        <a href="https://www.tradingview.com/" target="_blank" rel="noreferrer">
          TradingView Lightweight Charts™ Copyright (с) 2025 TradingView, Inc.
        </a>
      </footer>
      <dialog
        className={
          modal === "independence"
            ? "ind-dialog"
            : modal === "contracts"
              ? "contract-dialog"
              : modal === "ban"
                ? "ban-dialog"
                : modal === "about"
                  ? "guide-dialog"
                  : undefined
        }
        aria-label={
          modal === "independence"
            ? "독립운동과 그날의 신문"
            : modal === "contracts"
              ? "만기와 월물 전환"
              : modal === "ban"
                ? "미두왕 반복창"
                : modal === "about"
                  ? "자료 안내"
                  : undefined
        }
        ref={dialog}
        onClose={() => setModal("")}
        onClick={(e) => {
          if (e.target === e.currentTarget) e.currentTarget.close();
        }}
      >
        <div className="modalhead">
          <strong>
            {modal === "independence" ? (
              <>
                <Taegeuk />
                독립운동과 그날의 신문
              </>
            ) : modal === "contracts" ? (
              "만기와 월물 전환"
            ) : modal === "ban" ? (
              <>
                <BanFace /> 미두왕 · 반복창
              </>
            ) : modal === "about" ? (
              "자료 안내"
            ) : modal === "events" ? (
              newsDay ? (
                label(newsDay, unit) +
                (daily ? "" : " " + intervals[unit]) +
                " 발행 기사"
              ) : (
                "신문 이벤트"
              )
            ) : (
              pretty(row.date) + " · " + article[2] + " 지면"
            )}
          </strong>
          <button aria-label="닫기" onClick={() => setModal("")}>
            <X />
          </button>
        </div>
        {modal === "independence" ? (
          <IndependencePanel
            events={movementTimeline}
            selected={historySelection}
            enabled={historyOn}
            toggle={setHistoryOn}
            prices={[...data.quotes, ...data.first].filter(
              (q) => byId.get(q.id)![1] <= cutoff,
            )}
            go={replay ? undefined : (date) => visitMonth(date, "independence")}
          />
        ) : modal === "contracts" ? (
          <ContractDates
            records={publishedContracts}
            selected={contractSelection.filter((r) =>
              publishedContracts.includes(r),
            )}
            enabled={contractsOn}
            toggle={setContractsOn}
            showEstimates={showEstimates}
            toggleEstimates={replay ? undefined : setShowEstimates}
            visit={replay ? undefined : (date) => visitMonth(date, "contract")}
          />
        ) : modal === "ban" ? (
          <BanPanel
            sources={sources}
            selected={banKeys}
            enabled={banOn}
            toggle={setBanOn}
            go={replay ? undefined : visitMonth}
          />
        ) : modal === "events" ? (
          <EventList
            unit={unit}
            events={newsDay ? markers : periodEvents}
            readStory={replay ? undefined : openReading}
            rows={replay ? visible : all}
            day={newsDay}
            go={(d) => {
              read("");
              changePeriod(
                d >= "1919-03-20" && d <= "1919-06-04"
                  ? haltPeriod
                  : d.slice(0, 7),
                d,
              );
              setModal("");
              switchTab(false);
              detail("근거 지면");
            }}
          />
        ) : modal === "about" ? (
          <Guide
            cutoff={cutoff}
            example={data.first.find((q) => q.id === "CNTS-00120385458")}
            visit={
              replay
                ? undefined
                : (date) => {
                    switchSeries(true, date);
                    setModal("");
                    switchTab(false);
                    read("");
                    window.scrollTo(0, 0);
                  }
            }
          >
            <h3>무엇을 보여주나요?</h3>
            <p>
              신문에서 복원한 쌀 선물 가격입니다. 매일신보는 표의 거래일,
              조선신문은 발행일을 가로축에 씁니다. 조선신문의 朝取期米는 표의
              원래 시장명으로 표시하며 계약의 연속성을 가정하지 않습니다. 당시
              1원(圓)은 100전(錢)입니다. 당한·중한·선한은 원문 순서대로 가까운
              월물부터 표시합니다. 각 날짜의 실제 결제월은 아직 대조 중입니다.
              D·W·M·Y는 차트의 집계 주기이고, 만기는 개별 계약이 끝나는
              시점입니다.
            </p>
            <p>
              매일신보의 라인과 점 차트는 월물별 장입가격입니다. 조선신문은
              월물별로 마지막에 판독한 절의 가격을 표시하며 선한 열의 모든 절을
              읽었을 때만 캔들을 표시합니다. 매일신보의 캔들은 원문에 월물이
              명시되지 않은 전장 공정가격을 요약합니다. 시·종은 첫 절과 마지막
              절, 고·저는 표에 실린 다섯 또는 여섯 값의 최댓값과 최솟값입니다.
              일부만 읽힌 날에는 마지막으로 읽힌 절의 가격 하나만 점으로
              표시합니다. 일봉 종가로 해석하지 마세요. 거래량은 표 전체의
              ‘出來高’를 석 단위로 옮겼습니다.
            </p>
            <p>
              전장 시가·고가·저가·종가가 명시된 자료는 원문 네 값을 사용합니다.
              1919년 3월 20일부터 6월 1일까지는 휴회가 확인된 구간으로 회색
              표시합니다. 매일신보의 초기 평균가격 표는 원래 절 순서로
              표시합니다. 경성일보는 표제에서 거래일을 확인할 수 있는 선한
              제1절만 별도 계열로 표시합니다. 선한의 가장 먼 결제월은 날짜에
              따라 바뀝니다.
            </p>
            <h3>차트 주기</h3>
            <p>
              D는 관측일, W는 월요일부터 일요일까지의 주, M은 달력 월, Y는 연도
              단위입니다. 연말에 걸친 주는 목요일이 속한 해에서 찾을 수
              있습니다. 주·월·연봉의 시·고·저·종은 판독된 전장 가격 중
              처음·최고·최저·마지막 값입니다. 경성일보는 매일의 제1절 값만
              집계합니다. 기준이 섞인 기간은 ‘복수 기준’으로 표시합니다. ‘일별
              근거’를 열면 개별 지면으로 돌아갈 수 있습니다.
            </p>
            <h3>어떻게 읽나요?</h3>
            <p>
              점을 클릭하거나 좌우 키로 날짜를 선택하세요. 선은 관측된 날짜만
              이어 주고, 누락된 월물 값은 연결하지 않습니다. 이동평균은 선한
              장입가격 또는 캔들의 마지막 절 가격에 연속 3개 관측값을
              사용합니다. 리플레이는 선택한 주기마다 한 칸씩 진행하며, 공개된
              지면의 가장 늦은 발행일까지 기사를 보여줍니다.
            </p>
            <h3>초벌 판독</h3>
            <p>
              자동 판독값은 독립 검수 전입니다. 원과 전 표기가 깨진 곳은 인접
              시세와 열을 대조해 단위만 복원하고 별표로 표시합니다. 자동
              판독에서 □는 값 누락 또는 검토 대상입니다. □는 판독 보류, ……는
              원문 점선입니다. 같은 지면의 시황 기사와 표는 거래일이 다를 수
              있습니다. 기사 색인은 시세 관련 후보입니다.
            </p>
            <a
              href="https://www.nl.go.kr/newspaper/dataset.do"
              target="_blank"
              rel="noreferrer"
            >
              국립중앙도서관 대한민국 신문아카이브 · 공공누리 제1유형
            </a>
          </Guide>
        ) : modal === "image" ? (
          <div className="full">
            <img
              key={row.id}
              src={asset("/" + row.image)}
              alt="가격표 원문 확대"
            />
            <small>이미지 출처: 국립중앙도서관</small>
          </div>
        ) : null}
      </dialog>
    </>
  );
}
const root = createRoot(document.getElementById("root")!);
root.render(<p className="loading">시세 자료를 불러오는 중입니다.</p>);
load()
  .then((data) => root.render(<App data={data} />))
  .catch((err) =>
    root.render(
      <div className="loading">
        {String(err)}{" "}
        <button onClick={() => location.reload()}>다시 시도</button>
      </div>,
    ),
  );
