import { Comparison, TurnoverEvidence } from "./Comparison";
import { isIssue, type Feed } from "./merged";
import { SourceCredit } from "./SourceCredit";
import { PlateImage } from "./PlateImage";
import {
  aggregate,
  start,
  connected,
  endsEarly,
  lineEdge,
  intervals,
  includesDate,
  label,
  rangeOf,
  readInterval,
  type Interval,
  type Bucket,
} from "./interval";
import { haltPeriod, suspension } from "./halt";
import { useState, useEffect, useLayoutEffect, useRef, useMemo } from "react";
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
  ScrollText,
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
import { downloadQuotes } from "./quoteCsv";
import { Plot } from "./Plot";
import { EventList } from "./Events";
import { Archive } from "./Archive";
import {
  asset,
  markerDate,
  candle,
  partialReading,
  partialInk,
  readSteps,
  lastSection,
  colors,
  price,
  metric,
  load,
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

const chartModes = [
  ["line", "라인 차트", ChartLine],
  ["bars", "캔들 차트", ChartCandlestick],
  ["points", "점 차트", ChartScatter],
] as const;
type ChartMode = (typeof chartModes)[number][0];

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
          ? ["시", "고", "저", "끝"]
          : single
            ? ["가격(원)"]
            : names
        ).map((n) => (
          <span key={n}>{n}</span>
        ))}
      </div>
      {groups.map(({ date, bar, last, ticks, partial }, j) => (
        <button
          key={date}
          data-partial={candles && bar && partial ? "true" : undefined}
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
          ) : candles || single ? (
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
type Panel =
  | { kind: "independence"; items: IndependenceEvent[] }
  | { kind: "contracts"; items: ContractDate[] }
  | { kind: "ban"; keys: string[] }
  | { kind: "events"; day: string }
  | { kind: "image" | "about" | "license" }
  | null;

const panelInfo = {
  independence: ["ind-dialog", "독립운동과 그날의 신문"],
  contracts: ["contract-dialog", "만기와 월물 전환"],
  ban: ["ban-dialog", "미두왕 반복창"],
  about: ["guide-dialog", "자료 안내"],
  license: ["license-dialog", "출처 및 라이선스"],
  events: [],
  image: [],
} as const;

function App({ data }: { data: Dataset }) {
  const { news } = data;
  // Dated links predating the integrated chart keep their original feed.
  const [feed, chooseFeed] = useState<Feed>(() =>
    location.hash.includes("-keijo")
      ? "first"
      : !location.hash || location.hash.includes("-merged")
        ? "merged"
        : "quotes",
  );
  const first = feed === "first";
  const merged = feed === "merged";
  const all = data[feed];
  const [unit, setUnit] = useState(() => readInterval(location.hash));
  const daily = unit === "D";
  const { periods, publicationMonths } = useMemo(() => {
    const periods = new Set<string>();
    const publicationMonths = new Set<string>();
    for (const q of all) {
      const key = rangeOf(q.date, unit);
      periods.add(key);
      if (isIssue(q)) publicationMonths.add(key);
    }
    if (!first && daily) periods.add(haltPeriod);
    return { periods: [...periods].sort(), publicationMonths };
  }, [all, first, unit, daily]);
  const [cursor, setCursor] = useState(
    () =>
      location.hash.match(/\d{4}-\d{2}-\d{2}/)?.[0] ??
      (location.hash.startsWith("#1919-halt")
        ? suspension.reopened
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
  const [mode, setMode] = useState<ChartMode>(
    location.hash.endsWith("-bars")
      ? "bars"
      : location.hash.endsWith("-points")
        ? "points"
        : "line",
  );
  const candles = mode === "bars";
  const [compareMonths, setCompareMonths] = useState(
    location.hash.includes("-delivery"),
  );
  const [reading, read] = useState(() => {
    const slug = location.hash.slice(6);
    return location.hash.startsWith("#read-") &&
      (slug === "words" || stories.some((s) => s.slug === slug))
      ? slug
      : "";
  });
  function openReading(slug: string) {
    setPanel(null);
    setPlay(false);
    setReplay(false);
    switchTab(false);
    read(slug);
    window.scrollTo(0, 0);
  }
  const [archive, switchTab] = useState(location.hash === "#news");
  const [shown, show] = useState([true, true, true]),
    [ma, avg] = useState(false),
    [volume, vol] = useState(true);
  const [replay, setReplay] = useState(false),
    [play, setPlay] = useState(false);
  const [panel, setPanel] = useState<Panel>(null);
  const modal = panel?.kind;
  const [dialogClass, dialogName] = modal ? panelInfo[modal] : [];
  const newsDay = panel?.kind === "events" ? panel.day : "";
  const dialog = useRef<HTMLDialogElement>(null);
  function openPanel(next: Panel) {
    setPlay(false);
    setPanel(next);
  }
  const [tab, detail] = useState("근거 지면");
  const sideScroll = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const pane = sideScroll.current;
    if (!pane || tab !== "가격표") return;
    const selected = pane.querySelector<HTMLElement>(
      '.gridtable [aria-pressed="true"]',
    );
    if (!selected) return;
    const box = pane.getBoundingClientRect();
    const row = selected.getBoundingClientRect();
    if (row.bottom > box.bottom || row.top < box.top + row.height)
      pane.scrollTop +=
        row.top - box.top - (pane.clientHeight - row.height) / 2;
  }, [tab, group, archive, reading]);
  const byId = useMemo(() => new Map(news.map((a) => [a[0], a])), [news]);
  const row = group.source,
    article = byId.get(row.id)!;
  const bulletin = row.basis === "publication";
  const tradeSession = row.basis === "first";
  const [paperId, setPaperId] = useState("");
  const paper =
    row.compare && paperId === row.compare.peer ? row.compare.chosen : row;
  const paperInfo = byId.get(paper.id)!;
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
  const hasVolume = rows.some((q) => q.volume != null);
  const useVolume = volume && hasVolume;
  function switchSeries(nextFeed: Feed, d?: string) {
    const target = data[nextFeed];
    const desired = d ?? (nextFeed === "first" ? target[0].date : "1919-12-26");
    const nextUnit = d ? "D" : unit;
    if (!target.some((q) => q.date === desired)) return;
    setReplay(false);
    setPlay(false);
    chooseFeed(nextFeed);
    setPaperId("");
    setCompareMonths(false);
    setUnit(nextUnit);
    periodTo(rangeOf(desired, nextUnit));
    setCursor(desired);
    show([true, true, true]);
    avg(false);
    detail("근거 지면");
  }
  function changeFeed(next: Feed) {
    if (feed === next) return;
    if (feed === "merged" || next === "merged") {
      // Follow the article ID across the issue/trade date boundary.
      const id = next === "quotes" && row.compare ? row.compare.peer : row.id;
      const target = data[next];
      const same = target.find((q) => q.id === id || q.compare?.peer === id);
      const nearby = target.find(
        (q) =>
          q.date >= row.date && q.date.slice(0, 7) === row.date.slice(0, 7),
      );
      const anchor =
        same ??
        nearby ??
        target
          .filter((q) => q.date.slice(0, 7) === row.date.slice(0, 7))
          .at(-1);
      if (anchor) {
        switchSeries(next, anchor.date);
        setUnit(unit);
        periodTo(!period ? "" : rangeOf(anchor.date, unit));
        return;
      }
    }
    switchSeries(next);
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
  const [banOn, setBanOn] = useState(true);
  const sources = useMemo(
    () =>
      replay
        ? data.ban.filter((s) => s.date.length === 10 && s.date <= cutoff)
        : data.ban,
    [data.ban, replay, cutoff],
  );
  const [contractsOn, setContractsOn] = useState(true);
  const [showEstimates, setShowEstimates] = useState(true);
  const publishedContracts = useMemo(
    () =>
      data.contracts.filter((r) =>
        r.estimate
          ? showEstimates && !replay
          : r.proof.every((s) => s.pub <= cutoff),
      ),
    [data.contracts, cutoff, replay, showEstimates],
  );
  function openContracts(items: ContractDate[]) {
    openPanel({ kind: "contracts", items });
  }
  function openBan(keys: string[]) {
    openPanel({ kind: "ban", keys });
  }
  const [historyOn, setHistoryOn] = useState(true);
  const through = replay ? visible.at(-1)!.date : cutoff;
  const [compare, setCompare] = useState(true);
  // Keep dated opening prints out of issue-day OHLC, volume and CSV.
  const openings = useMemo(() => {
    const points = new Map<string, { date: string; value: number }>();
    if (feed === "quotes")
      for (const q of data.first) {
        if (
          q.date < "1927" ||
          q.date >= "1932" ||
          q.date > through ||
          byId.get(q.id)![1] > cutoff ||
          !includesDate(q.date, period, unit)
        )
          continue;
        points.set(start(q.date, unit), {
          date: q.date,
          value: q.sections[0]! / 1000,
        });
      }
    return points;
  }, [feed, data.first, through, byId, cutoff, period, unit]);
  const movementTimeline = useMemo(
    () => data.independence.filter((e) => e.date <= through),
    [data.independence, through],
  );
  function openIndependence(items: IndependenceEvent[]) {
    openPanel({ kind: "independence", items });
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
      switchSeries(merged ? "merged" : "quotes", suspension.reopened);
      periodTo(haltPeriod);
      setPanel(null);
      return;
    }
    const month = date.slice(0, 7);
    const useFirst =
      layer !== "ban" && data.first.some((q) => q.date === date)
        ? true
        : all.some((q) => q.date.startsWith(month))
          ? first
          : !first;
    const nextFeed =
      merged && all.some((q) => q.date.startsWith(month))
        ? "merged"
        : useFirst
          ? "first"
          : "quotes";
    const quotes = data[nextFeed].filter((q) => q.date.startsWith(month));
    // A publication can fall on a non-trading day or after the last surviving price.
    const target = quotes.find((q) => q.date >= date) ?? quotes.at(-1);
    if (!target) return;
    switchSeries(nextFeed, target.date);
    if (layer === "contract") setContractsOn(true);
    else if (layer === "independence") setHistoryOn(true);
    else setBanOn(true);
    setPanel(null);
  }
  const periodEvents = useMemo(
    () => data.events.filter((e) => e.date <= cutoff),
    [data.events, cutoff],
  );
  const { markers, contractMarkers, historyMarkers, banMarkers } =
    useMemo(() => {
      const from = all[0].date.slice(0, 7);
      const to = all.at(-1)!.date.slice(0, 7);
      function inView({ date }: { date: string }) {
        if (period) return includesDate(date, period, unit);
        const month = date.slice(0, 7);
        return month >= from && month <= to;
      }
      return {
        markers: eventsOn
          ? periodEvents
              .filter((e) => inView({ date: markerDate(e) }))
              .sort((a, b) => markerDate(a).localeCompare(markerDate(b)))
          : [],
        contractMarkers: contractsOn ? publishedContracts.filter(inView) : [],
        historyMarkers: historyOn ? movementTimeline.filter(inView) : [],
        banMarkers: banOn ? sources.filter((s) => s.timeline && inView(s)) : [],
      };
    }, [
      all,
      period,
      unit,
      eventsOn,
      periodEvents,
      contractsOn,
      publishedContracts,
      historyOn,
      movementTimeline,
      banOn,
      sources,
    ]);
  function changePeriod(p: string, d?: string, series = all) {
    const nextUnit = d ? "D" : unit;
    const list = series.filter((q) => includesDate(q.date, p, nextUnit));
    if (!list.length) return;
    const target =
      list.find(
        (q) => q.date === (p === haltPeriod ? suspension.reopened : d),
      ) ?? list.at(-1)!;
    setPlay(false);
    setReplay(false);
    setUnit(nextUnit);
    periodTo(p);
    setCursor(target.date);
  }
  function eventModal(d: string) {
    openPanel({ kind: "events", day: d });
  }
  const bar = group.bar;
  const last = lastSection(row);
  const steps = readSteps(row);
  const portion = daily && bar && group.partial;
  const coverage = portion
    ? steps.length +
      "/" +
      row.sections.length +
      "절 · 제" +
      steps[0] +
      "~" +
      steps.at(-1) +
      "절"
    : "";
  const canCompare =
    !candles &&
    !first &&
    !closingOnly &&
    (!merged || !rows.some((q) => q.basis === "first"));
  const single = !canCompare || !compareMonths;
  const changes =
    single &&
    mode === "line" &&
    visibleGroups.some(
      (g, j) => j > 0 && lineEdge(visibleGroups[j - 1], g, unit) === "change",
    );
  const monthSwitch = canCompare && (
    <button
      className="delivery-toggle"
      aria-pressed={!single}
      onClick={() => {
        setCompareMonths(single);
        show([true, true, true]);
        avg(false);
      }}
    >
      월물 비교
    </button>
  );
  const preferred = [2, 1, 0].find((k) => shown[k] && group.ticks[k] !== null);
  const kActive = preferred ?? (shown[2] ? 2 : shown[1] ? 1 : 0);
  const far = single ? group.last : group.ticks[kActive];
  const previous = groups[i - 1];
  const prev =
    previous && connected(previous, group, unit)
      ? single
        ? previous.last
        : previous.ticks[kActive]
      : null;
  const priceOnSheet = single ? group.last : row.ticks[kActive];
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
            (first ? "-keijo" : merged ? "-merged" : "") +
            (daily ? "" : "-" + unit) +
            (!period && unit !== "Y" ? "-all" : "") +
            (single ? "" : "-delivery") +
            (mode === "line" ? "" : "-" + mode),
    );
  }, [row, archive, reading, mode, feed, period, unit, cursor, index, single]);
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
  // Register navigation before the first evidence image can be painted.
  useLayoutEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (
        modal ||
        archive ||
        reading ||
        e.altKey ||
        e.metaKey ||
        e.ctrlKey ||
        (e.target instanceof Element && e.target.matches(".tools")) ||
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
            aria-haspopup="dialog"
            onClick={() => openPanel({ kind: "license" })}
          >
            <ScrollText />
            라이선스
          </button>
        </nav>
        <div className="actions">
          <button
            onClick={() => {
              openPanel({ kind: "about" });
            }}
            title="자료 안내"
          >
            <Info />
            <span>자료 안내</span>
          </button>
          {!archive && !reading && (
            <button
              className="dark"
              onClick={() =>
                downloadQuotes(unit, visibleGroups, feed, single, byId)
              }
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
            switchSeries(useFirst ? "first" : "quotes", q.date);
            if (q.kind === "reopen")
              changePeriod(haltPeriod, q.date, data.quotes);
            setMode(!useFirst && q.kind !== "issue" ? "bars" : "line");
            toggle(true);
            read("");
            window.scrollTo(0, 0);
          }}
        />
      ) : archive ? (
        <Archive
          data={data}
          open={(item) => {
            switchSeries(
              item.basis === "first" ? "first" : "quotes",
              item.date,
            );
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
                  {row.market ?? "仁川期米"} <span />{" "}
                  {row.compare?.added ? "경성일보·조선신문" : article[2]} ·{" "}
                  {isIssue(row) ? "발행일" : "거래일"}
                </div>
                <div className="title">
                  <h1>인천 미두</h1>
                  <span>
                    {!single
                      ? (daily ? "" : intervals[unit] + " · ") +
                        names[kActive] +
                        (bulletin ? " 마지막 관측가" : " 장입가격")
                      : !daily
                        ? intervals[unit] + " · 마지막 관측가"
                        : report
                          ? reportName
                          : (tradeSession || bulletin
                              ? "선한 · 전장 "
                              : average
                                ? "전장 평균가격 · "
                                : "전장 공정가격 · ") +
                            last!.step +
                            "절"}
                  </span>
                  <button
                    aria-label="가격 설명"
                    onClick={() => {
                      openPanel({ kind: "about" });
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
                {(["merged", "quotes", "first"] as const).map((key) => (
                  <button
                    key={key}
                    aria-pressed={feed === key}
                    onClick={() => changeFeed(key)}
                  >
                    {
                      {
                        merged: "통합",
                        quotes: "매일신보 · 조선신문",
                        first: "경성일보 · 전장",
                      }[key]
                    }
                  </button>
                ))}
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
            <div className="chart-controls">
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
                                merged
                                  ? b
                                    ? "발행일 포함"
                                    : "통합 · 거래일"
                                  : b
                                    ? "조선신문 · 발행일"
                                    : first
                                      ? "경성일보 · 거래일"
                                      : "매일신보 · 거래일"
                              }
                            >
                              {periods
                                .filter((p) => publicationMonths.has(p) === b)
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
              <div
                ref={scrollIndicators}
                className="tools"
                role="region"
                aria-label="차트 지표"
                tabIndex={0}
              >
                <div className="segment">
                  {chartModes.map(([key, name, Icon]) => (
                    <button
                      key={key}
                      title={
                        key === "bars"
                          ? daily
                            ? "전장 절별 가격 캔들"
                            : intervals[unit] + " 관측 가격 캔들"
                          : name
                      }
                      aria-label={name}
                      aria-pressed={mode === key}
                      onClick={() => {
                        setMode(key);
                        if (key === "bars") setCompareMonths(false);
                      }}
                    >
                      <Icon />
                    </button>
                  ))}
                </div>
                <button
                  aria-pressed={ma}
                  disabled={!single && !shown[2]}
                  onClick={() => avg(!ma)}
                  title={
                    !daily
                      ? "연속된 " + intervals[unit] + " 3개의 이동평균"
                      : single
                        ? "마지막 관측가 3개의 이동평균"
                        : "선한 시세 3개의 이동평균"
                  }
                >
                  <ChartSpline />
                  이동평균
                </button>
                <button
                  aria-pressed={useVolume}
                  disabled={!hasVolume}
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
            </div>
            {!daily && (
              <div className="bucket-info">
                <strong>{intervals[unit]}</strong>{" "}
                {pretty(group.members[0].date)} – {pretty(row.date)} · 관측{" "}
                {group.members.length}일
                {group.partial && <span>일부 관측</span>}
                {group.mixed && <span>복수 기준</span>}
              </div>
            )}
            {single && !candles ? (
              <div className="legend primary">
                <span>
                  마지막 관측가 <b>{price(group.last)}원</b>
                </span>
                {portion && (
                  <small className="partial-key">부분 {coverage}</small>
                )}
                {changes && <small className="change-key">기준 변경</small>}
                {ma && <small>MA 3</small>}
                {monthSwitch}
              </div>
            ) : candles ? (
              <div className="legend bars">
                {bar ? (
                  <>
                    {(portion
                      ? ["첫", "고", "저", "끝"]
                      : ["시", "고", "저", "종"]
                    ).map((s, k) => (
                      <span key={s}>
                        {k === 3 && endsEarly(row) && !portion
                          ? "마지막 관측가"
                          : s}{" "}
                        <b>
                          {price([bar.open, bar.high, bar.low, bar.close][k])}
                        </b>
                      </span>
                    ))}
                  </>
                ) : (
                  <span>
                    {!daily
                      ? "마지막 관측가 " + price(group.last) + "원"
                      : singlePrint ||
                          (tradeSession && row.sections.length === 1)
                        ? "선한 제1절 · 마지막 관측가 " +
                          price(group.last) +
                          "원"
                        : last
                          ? "제" +
                            last.step +
                            "절 " +
                            price(last.value) +
                            "원 · 일부 절 판독 보류"
                          : "판독값 없음"}
                  </span>
                )}
                <small
                  className="partial-key"
                  title="연한 빨강은 상승, 연한 파랑은 하락을 나타내는 부분 캔들입니다."
                >
                  <span className="partial-swatches" aria-hidden="true">
                    {[partialInk.up, partialInk.down].map((ink) => (
                      <i
                        key={ink.color}
                        style={{
                          backgroundColor: ink.color,
                          borderColor: ink.borderColor,
                        }}
                      />
                    ))}
                  </span>
                  {portion
                    ? "부분 " + coverage
                    : daily
                      ? "부분 판독"
                      : "일부 관측"}
                </small>
                <small className="point-key">
                  <i /> 관측 부족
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
                {monthSwitch}
              </div>
            )}
            <Plot
              period={period}
              unit={unit}
              key={feed + period + unit}
              single={single}
              openings={single && compare ? openings : undefined}
              openFirst={(d) => switchSeries("first", d)}
              contracts={contractMarkers}
              openContracts={openContracts}
              ban={banMarkers}
              openBan={openBan}
              independence={historyMarkers}
              openIndependence={openIndependence}
              events={markers}
              openNews={eventModal}
              candles={candles}
              replay={replay}
              rows={visibleGroups}
              chosen={i}
              shown={shown}
              points={mode === "points"}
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
                <span className="key-group">
                  <b className="market label" aria-hidden="true">
                    미
                  </b>{" "}
                  미두·쌀
                  <b className="economy" aria-hidden="true">
                    경
                  </b>{" "}
                  경제
                  {banMarkers.length > 0 && (
                    <>
                      <BanFace />
                      미두왕
                    </>
                  )}
                </span>
                <span className="key-group">
                  {historyMarkers.length > 0 && (
                    <>
                      <Taegeuk />
                      독립운동
                    </>
                  )}
                  <b className="society" aria-hidden="true">
                    사
                  </b>{" "}
                  사회·생활
                </span>
              </small>
              <div>
                <span>관측 {visible.length}일</span>
                {single && openings.size > 0 && (
                  <button
                    className="opening-key"
                    aria-pressed={compare}
                    title="1927~1931년 경성일보 거래일 기준 · 점을 누르면 해당 지면으로 이동"
                    onClick={() => setCompare(!compare)}
                  >
                    ● 경성일보 · {daily ? "거래일" : "기간 내 마지막 거래일"}{" "}
                    선한 제1절 {openings.size}점
                  </button>
                )}
                {!period &&
                  feed === "quotes" &&
                  "매일신보는 거래일, 조선신문은 발행일 기준입니다. "}
                {merged &&
                  (isIssue(row)
                    ? "거래일 미확인 · 조선신문 발행일로 표시합니다. "
                    : row.compare?.match === "opening"
                      ? "제1절만 일치한 잠정 연결입니다. "
                      : row.compare?.added
                        ? "두 신문의 선한 전장을 대조했습니다. "
                        : !period
                          ? "통합 · 거래일 미확인 구간은 발행일을 표시합니다. "
                          : "")}
                {!single ? (
                  "월물 비교 · 매일신보 장입가격과 조선신문 월물별 마지막 판독가입니다. 월물이 없는 칸은 비워 둡니다."
                ) : !daily ? (
                  <>
                    {intervals[unit]} {visibleGroups.length}개 ·{" "}
                    {unit === "W" && "월요일 시작 · "}
                    {candles
                      ? "확인된 값의 처음·최고·최저·마지막 가격입니다. 연한 캔들은 일부만 판독한 날이 포함된 기간입니다."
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
                ) : portion ? (
                  "부분 캔들 · " +
                  steps.join("·") +
                  "절만 집계했습니다. 첫값과 끝값은 관측 구간의 양 끝이며 실제 전장 시세의 고점·저점은 다를 수 있습니다."
                ) : tradeSession ? (
                  "거래일 기준 선한 전장입니다. 10절 중 5개 이상 읽으면 캔들로, 나머지는 마지막 관측가를 점으로 표시합니다."
                ) : average ? (
                  "해당 월물의 전장 1~5절 평균가격입니다. 장입가격과 구분해 표시합니다."
                ) : bulletin ? (
                  (isIssue(row) ? "조선신문 발행일" : "조선신문 표제 거래일") +
                  " 기준입니다. 선한 전장의 마지막 관측가를 표시하며, 절반 이상을 판독한 날에 캔들을 만듭니다."
                ) : candles ? (
                  "각 지면에 실린 전장 5절 또는 6절의 공정가격을 요약했습니다. 3개 절 미만이면 마지막 관측가를 점으로 표시합니다."
                ) : (
                  "전장 공정가격의 마지막 관측가입니다. 월물별 장입가격은 ‘월물 비교’에서 확인합니다."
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
                  openPanel({ kind: "about" });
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
            <div
              className="side-scroll"
              ref={sideScroll}
              key={tab}
              role="region"
              aria-label={tab + " 내용"}
              tabIndex={0}
            >
              {!daily && (
                <details key={group.date} className="bucket-sources">
                  <summary>
                    일별 근거 {group.members.length}건 · {pretty(row.date)} 기준
                  </summary>
                  <div>
                    {group.members.map((q) => (
                      <button
                        key={q.id}
                        onClick={() => switchSeries(feed, q.date)}
                      >
                        {pretty(q.date)} · 일봉 보기
                      </button>
                    ))}
                  </div>
                </details>
              )}
              {tab === "근거 지면" ? (
                <div className="proof">
                  {row.compare && (
                    <Comparison
                      key={row.id}
                      row={row}
                      chosen={paper !== row}
                      select={(chosen) =>
                        setPaperId(chosen ? row.compare!.peer : "")
                      }
                    />
                  )}
                  <div className="paper">
                    <strong>{paperInfo[2]}</strong>
                    <span>
                      {pretty(paperInfo[1])} 발행 · {paperInfo[3].split(" ")[0]}
                    </span>
                  </div>
                  <button
                    className="scan"
                    aria-label="지면 확대"
                    onClick={() => {
                      openPanel({ kind: "image" });
                    }}
                  >
                    <PlateImage
                      alt={row.date + " 가격표 원문"}
                      key={paper.id}
                      path={paper.image}
                    />
                    <span>
                      <Expand size={17} />
                    </span>
                  </button>
                  <SourceCredit />
                  <div className="reading">
                    <div className="date">
                      <strong>
                        {pretty(row.date)} {isIssue(row) ? "발행" : "전장"}
                        {row.compare?.added ? " · 통합" : ""}
                      </strong>
                      <span>
                        {report
                          ? singlePrint
                            ? "先限 · 寄"
                            : "初付 · 高價 · 低價 · 止價"
                          : tradeSession
                            ? "先限"
                            : average
                              ? "平均價格"
                              : bulletin
                                ? single
                                  ? "先限"
                                  : "월물별"
                                : single
                                  ? "公定價格"
                                  : "帳入價格"}
                      </span>
                    </div>
                    {report
                      ? report.map((v, j) =>
                          v === null ? null : (
                            <div
                              key={j}
                              aria-current={
                                daily && j === (singlePrint ? 0 : 3)
                              }
                            >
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
                      : single
                        ? row.sections.map((v, k) => (
                            <div
                              key={k}
                              aria-current={daily && k + 1 === last?.step}
                            >
                              제{k + 1}절
                              <span title={row.readings?.[k + 3] ?? undefined}>
                                {row.compare?.disputed?.includes(k + 1)
                                  ? "불일치 보류"
                                  : row.compare?.added?.includes(k + 1)
                                    ? "조선신문 보완"
                                    : v === null
                                      ? "판독 보류"
                                      : !bar && k + 1 === last?.step
                                        ? "● 차트 표시"
                                        : row.recovered?.["2"]?.includes(k + 1)
                                          ? "재판독"
                                          : ""}
                                {v !== null &&
                                  row.abbreviated?.includes(k + 1) &&
                                  " 원 단위 생략"}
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
                            <div
                              key={k}
                              aria-current={
                                daily && k === kActive && row.ticks[k] !== null
                              }
                            >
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
                      <span>{daily ? "거래량" : "확인 거래량 합계"}</span>
                      {!daily && (
                        <span>
                          {group.volumeDays}/{group.members.length}일
                        </span>
                      )}
                      <b>
                        {group.volume == null
                          ? "미확인"
                          : group.volume.toLocaleString() + " 석"}
                      </b>
                    </div>
                  </div>
                  {daily && <TurnoverEvidence key={row.id} row={row} />}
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
                    href={original(paper.id)}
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
                      <strong>
                        같은 지면의 시황 · {pretty(notes[0].date)}
                      </strong>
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
                    !candles && single
                      ? "gridtable compact"
                      : candles
                        ? "gridtable ohlc"
                        : "gridtable"
                  }
                >
                  <div>
                    <span>
                      {merged ? "기준일" : bulletin ? "발행일" : "거래일"}
                    </span>
                    {(!candles && single
                      ? ["가격(원)"]
                      : candles
                        ? ["첫", "고", "저", "끝"]
                        : names
                    ).map((n) => (
                      <span key={n}>{n}</span>
                    ))}
                  </div>
                  {visible.map((q, j) => (
                    <button
                      aria-pressed={i === j}
                      key={q.date}
                      data-partial={
                        candles && visibleGroups[j].bar && partialReading(q)
                          ? "true"
                          : undefined
                      }
                      onClick={() => nav(j)}
                    >
                      <span>{pretty(q.date).slice(period ? 5 : 2)}</span>
                      {!candles && single ? (
                        <span className="dot">
                          {price(lastSection(q)?.value ?? null)}
                        </span>
                      ) : candles ? (
                        <CandleRow q={q} />
                      ) : (
                        q.ticks.map((v, k) => <span key={k}>{price(v)}</span>)
                      )}
                    </button>
                  ))}
                  <small>
                    단위 원 ·{" "}
                    {candles
                      ? "◇ 부분 판독 · ● 관측 부족"
                      : "미기재와 판독 보류는 빈 값으로 표시"}
                  </small>
                </div>
              )}
            </div>
          </aside>
        </main>
      )}
      <dialog
        className={dialogClass}
        aria-label={dialogName}
        ref={dialog}
        onClose={() => setPanel(null)}
        onClick={(e) => {
          if (e.target === e.currentTarget) e.currentTarget.close();
        }}
      >
        <div className="modalhead">
          <strong>
            {panel?.kind === "independence" ? (
              <>
                <Taegeuk />
                {dialogName}
              </>
            ) : panel?.kind === "ban" ? (
              <>
                <BanFace /> 미두왕 · 반복창
              </>
            ) : dialogName ? (
              dialogName
            ) : modal === "events" ? (
              newsDay ? (
                label(newsDay, unit) +
                (daily ? "" : " " + intervals[unit]) +
                (markers.some(
                  (e) => e.chartDate && start(e.chartDate, unit) === newsDay,
                )
                  ? " 관련 기사"
                  : " 발행 기사")
              ) : (
                "신문 이벤트"
              )
            ) : (
              pretty(row.date) + " · " + paperInfo[2] + " 지면"
            )}
          </strong>
          <button aria-label="닫기" onClick={() => setPanel(null)}>
            <X />
          </button>
        </div>
        {panel?.kind === "independence" ? (
          <IndependencePanel
            events={movementTimeline}
            selected={panel.items}
            enabled={historyOn}
            toggle={setHistoryOn}
            prices={[...data.quotes, ...data.first].filter(
              (q) => byId.get(q.id)![1] <= cutoff,
            )}
            go={replay ? undefined : (date) => visitMonth(date, "independence")}
          />
        ) : panel?.kind === "contracts" ? (
          <ContractDates
            records={publishedContracts}
            selected={panel.items.filter((r) => publishedContracts.includes(r))}
            enabled={contractsOn}
            toggle={setContractsOn}
            showEstimates={showEstimates}
            toggleEstimates={replay ? undefined : setShowEstimates}
            visit={replay ? undefined : (date) => visitMonth(date, "contract")}
          />
        ) : panel?.kind === "ban" ? (
          <BanPanel
            sources={sources}
            selected={panel.keys}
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
              setPanel(null);
              switchTab(false);
              detail("근거 지면");
            }}
          />
        ) : modal === "license" ? (
          <div className="license-body">
            <div ref={attachResearchNote} />
            <footer>
              <span>
                국립중앙도서관 대한민국 신문아카이브 · 데이터{" "}
                {data.release.slice(0, 8)}
              </span>
              <a
                href="https://www.tradingview.com/"
                target="_blank"
                rel="noreferrer"
              >
                TradingView Lightweight Charts™ Copyright (с) 2025 TradingView,
                Inc.
              </a>
            </footer>
          </div>
        ) : modal === "about" ? (
          <Guide
            cutoff={cutoff}
            example={data.first.find((q) => q.id === "CNTS-00120385458")}
            visit={
              replay
                ? undefined
                : (date) => {
                    switchSeries("first", date);
                    setPanel(null);
                    switchTab(false);
                    read("");
                    window.scrollTo(0, 0);
                  }
            }
          />
        ) : modal === "image" ? (
          <div className="full">
            <PlateImage
              key={paper.id}
              path={paper.image}
              alt="가격표 원문 확대"
            />
            <SourceCredit kind="image" />
          </div>
        ) : null}
      </dialog>
    </>
  );
}
// Preserve one copy of the static, no-script source and citation information.
const researchNote = document.querySelector<HTMLElement>(".research-note")!;
function attachResearchNote(node: HTMLDivElement | null) {
  if (node) node.append(researchNote);
}
function scrollIndicators(node: HTMLDivElement | null) {
  if (!node) return;
  const wheel = (event: WheelEvent) => {
    if (event.ctrlKey || event.shiftKey || event.deltaX || !event.deltaY)
      return;
    const before = node.scrollLeft;
    node.scrollLeft += event.deltaY * (event.deltaMode === 1 ? 16 : 1);
    if (node.scrollLeft !== before) event.preventDefault();
  };
  node.addEventListener("wheel", wheel, { passive: false });
  return () => node.removeEventListener("wheel", wheel);
}
const root = createRoot(document.getElementById("root")!);
root.render(<p className="loading">시세 자료를 불러오는 중입니다.</p>);
load()
  .then((data) => {
    researchNote.remove();
    root.render(<App data={data} />);
  })
  .catch((err) =>
    root.render(
      <div className="loading">
        {String(err)}{" "}
        <button onClick={() => location.reload()}>다시 시도</button>
      </div>,
    ),
  );
