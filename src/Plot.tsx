import { haltedDays } from "./halt";
import { useEffect, useRef, useMemo, useState } from "react";
import {
  createChart,
  CandlestickSeries,
  AreaSeries,
  HistogramSeries,
  LineSeries,
  LineStyle,
  CrosshairMode,
  type Time,
  type IChartApi,
  type LogicalRange,
} from "lightweight-charts";
import { colors, metric, partialInk, markerDate } from "./data";
import {
  connected,
  lineEdge,
  groupByPeriod,
  intervals,
  label,
  slots,
  start,
  type Bucket,
  type Interval,
} from "./interval";
import { BanFace } from "./BanFace";
import { Minus, Plus, RotateCcw, type LucideIcon } from "lucide-react";

const zoomButtons: [LucideIcon, string, number][] = [
  [Minus, "축소", 1.5],
  [Plus, "확대", 0.67],
  [RotateCcw, "전체 보기", 0],
];
const markerPitch = 24;
const dateLabelWidth = 38;
const volumeFraction = 0.16;
function prettyDay(date: string, items: NewsEvent[], unit: Interval) {
  if (unit !== "D")
    return (
      label(date, unit) + " " + intervals[unit] + " · " + items.length + "건"
    );
  return date + " · " + items.map((e) => e.title).join(" / ");
}
const dayLabel = (t: Time, unit: Interval, period: string) => {
  if (unit !== "D") {
    const date =
      typeof t === "string"
        ? t
        : typeof t === "number"
          ? new Date(t * 1000).toISOString().slice(0, 10)
          : [
              t.year,
              String(t.month).padStart(2, "0"),
              String(t.day).padStart(2, "0"),
            ].join("-");
    if (unit === "Y") return date.slice(0, 4);
    if (unit === "M")
      return period
        ? Number(date.slice(5, 7)) + "월"
        : date.slice(2, 7).replace("-", "/");
    return date.slice(period ? 5 : 2).replaceAll("-", "/");
  }
  if (typeof t === "string") return t.slice(5).replace("-", "/");
  if (typeof t === "number")
    return new Date(t * 1000).toISOString().slice(5, 10);
  return t.month + "/" + t.day;
};
import { categories } from "./Events";
import { eventName } from "./ContractDates";
import type {
  BanSource,
  NewsEvent,
  ContractDate,
  IndependenceEvent,
} from "./data";
import { Taegeuk } from "./Independence";
type Cluster<T> = { center: number; x: number; items: T[] };
type Props = {
  independence: IndependenceEvent[];
  openIndependence: (items: IndependenceEvent[]) => void;
  contracts: ContractDate[];
  openContracts: (items: ContractDate[]) => void;
  ban: BanSource[];
  openBan: (keys: string[]) => void;
  period: string;
  single: boolean;
  events: NewsEvent[];
  openNews: (day: string) => void;

  openings?: Map<string, { date: string; value: number }>;
  openFirst: (date: string) => void;
  rows: Bucket[];
  unit: Interval;
  shown: boolean[];
  ma: boolean;
  points: boolean;
  volume: boolean;
  replay: boolean;
  candles: boolean;
  select: (i: number) => void;
  chosen: number;
};
export function Plot({
  independence,
  openIndependence,
  contracts,
  openContracts,
  unit,
  ban,
  openBan,
  period,
  single,
  events,
  openNews,
  openings,
  openFirst,
  rows,
  shown,
  ma,
  points,
  volume,
  replay,
  candles,
  select,
  chosen,
}: Props) {
  const [contractPins, setContractPins] = useState<Cluster<ContractDate>[]>([]);
  const [clusters, setClusters] = useState<Cluster<BanSource>[]>([]);
  const [historyPins, setHistoryPins] = useState<Cluster<IndependenceEvent>[]>(
    [],
  );
  const historyRow = useRef<HTMLDivElement>(null);
  const banRow = useRef<HTMLDivElement>(null);
  const byDay = useMemo(
    () => groupByPeriod(events, unit, markerDate),
    [events, unit],
  );
  const volumeTop = volumeFraction * 100 + "%";
  const markerStyle = { bottom: volume ? `calc(${volumeTop} + 49px)` : "78px" };
  const halt = useMemo(
    () =>
      unit === "Y"
        ? []
        : haltedDays(
            period === "1919-06" ? "1919-06-01" : rows[0].date,
            !replay && period === "1919-03" ? "1919-03-31" : rows.at(-1)!.date,
          )
            .map((d) => start(d, unit))
            .filter((d) => unit === "D" || !rows.some((q) => q.date === d)),
    [period, rows, replay, unit],
  );
  const shade = useRef<HTMLDivElement>(null);
  const dates = useMemo(() => {
    const observed = [
      ...new Set([
        ...rows.map((q) => q.date),
        ...byDay.keys(),
        ...(openings?.keys() ?? []),
        ...contracts.map((r) => start(r.date, unit)),
        ...ban.map((s) => start(s.date, unit)),
        ...independence.map((s) => start(s.date, unit)),
        ...halt,
      ]),
    ].sort();
    return unit === "D" ? observed : slots(observed[0], observed.at(-1)!, unit);
  }, [rows, openings, byDay, contracts, ban, independence, halt, unit]);
  const count = dates.length;
  const selected = dates.indexOf(rows[chosen].date);
  const marks = useRef<HTMLDivElement>(null);
  const handleEvent = useRef(openNews);
  handleEvent.current = openNews;
  const root = useRef<HTMLDivElement>(null),
    chart = useRef<IChartApi | null>(null),
    pin = useRef<HTMLDivElement>(null);
  const lastRange = useRef<{ count: number; range: LogicalRange } | null>(null);
  const active = useRef(chosen);
  active.current = chosen;
  const firstRef = useRef(openFirst);
  firstRef.current = openFirst;
  const selectRef = useRef(select);
  selectRef.current = select;
  function position() {
    const api = chart.current;
    if (!api || !pin.current) return;
    const axis = api.timeScale();
    const x = axis.timeToCoordinate(rows[active.current]?.date ?? rows[0].date);
    if (shade.current && halt.length) {
      const half = axis.options().barSpacing / 2;
      const left = axis.timeToCoordinate(halt[0]);
      const end = axis.timeToCoordinate(halt.at(-1)!);
      const start = Math.max(0, (left ?? 0) - half);
      const width =
        left === null || end === null
          ? 0
          : Math.max(0, Math.min(axis.width(), end + half) - start);
      const el = shade.current;
      el.style.left = start + "px";
      el.style.width = width + "px";
      el.style.height = api.panes()[0].getHeight() + "px";
      el.hidden = width <= 0;
      el.dataset.size = width >= 195 ? "long" : width >= 53 ? "short" : "tiny";
    }
    let occupied = 0;
    const lanes = [-100, -100, -100, -100];
    marks.current?.querySelectorAll("button").forEach((button) => {
      const coord = axis.timeToCoordinate(button.dataset.day!);
      const center = Math.max(13, Math.min(axis.width() - 13, coord ?? 0));
      const lane = lanes.findIndex((right) => center > right);
      const visible =
        coord !== null && coord >= 0 && coord < axis.width() && lane >= 0;
      button.hidden = !visible;
      if (visible) {
        button.style.left = center + "px";
        occupied = Math.max(occupied, lane + 1);
        lanes[lane] = center + 22;
        button.style.bottom = lane * markerPitch + "px";
      }
    });
    const width = axis.width();
    const clamp = (x: number, half: number) =>
      Math.max(half, Math.min(width - half, x));
    function cluster<T extends { date: string }>(
      items: T[],
      radius: number,
      gap: number,
    ) {
      const pins: Cluster<T>[] = [];
      for (const item of items) {
        const x = axis.timeToCoordinate(start(item.date, unit));
        if (x === null || x < 0 || x >= width) continue;
        const center = clamp(x, radius);
        const prev = pins.at(-1);
        if (prev && center - prev.center < gap) prev.items.push(item);
        else pins.push({ center, x, items: [item] });
      }
      return pins;
    }
    if (contracts.length) {
      const radius = contracts.some((r) => r.estimate) ? 42 : 19;
      const pins = cluster(contracts, radius, radius * 2 + 1);
      for (const p of pins) {
        if (p.items.length === 1)
          p.center = clamp(p.x, p.items[0].estimate ? 28 : 16);
      }
      setContractPins(pins);
    }
    function placeRow<T extends { date: string }>(
      row: HTMLDivElement,
      items: T[],
    ) {
      row.style.width = width + "px";
      row.style.transform =
        "translateY(-" + (occupied * markerPitch + 2) + "px)";
      occupied++;
      return cluster(items, 13, 25);
    }
    if (banRow.current) setClusters(placeRow(banRow.current, ban));
    if (historyRow.current)
      setHistoryPins(placeRow(historyRow.current, independence));
    // Fixed-size markers need more clearance on narrow charts where they stack.
    const height = api.panes()[0].getHeight();
    if (height > 0) {
      const scale = api.priceScale("right");
      const margins = scale.options().scaleMargins;
      const clearance = volume ? height * volumeFraction + 48 : 66;
      const bottom = Math.min(
        0.64,
        (clearance + occupied * markerPitch) / height,
      );
      if (Math.abs(margins.bottom - bottom) > 0.001)
        scale.applyOptions({ scaleMargins: { ...margins, bottom } });
    }
    pin.current.style.display =
      x != null && x >= 0 && x < axis.width() ? "block" : "none";
    if (x != null) {
      pin.current.style.left = x + "px";
      pin.current.style.setProperty(
        "--label-offset",
        clamp(x, dateLabelWidth / 2) - x + "px",
      );
    }
  }
  useEffect(() => {
    const scale = chart.current?.timeScale();
    const range = scale?.getVisibleLogicalRange();
    if (scale && range && (selected < range.from || selected > range.to)) {
      const width = range.to - range.from;
      const start = Math.max(
        -0.5,
        Math.min(selected - width / 2, count - 0.5 - width),
      );
      scale.setVisibleLogicalRange({ from: start, to: start + width });
    }
    position();
  }, [chosen, rows, dates]);
  useEffect(() => {
    const api = createChart(root.current!, {
      autoSize: true,
      layout: {
        background: { color: "transparent" },
        textColor: "#5f584c",
        fontFamily: "Arial, sans-serif",
        fontSize: 12,
      },
      grid: {
        vertLines: { color: "#8172531c" },
        horzLines: { color: "#8172532b" },
      },
      rightPriceScale: {
        borderColor: "#dcd3bf",
        scaleMargins: {
          top: contracts.length ? 0.16 : 0.09,
          bottom: volume ? 0.34 : 0.2,
        },
        minimumWidth: 55,
      },
      timeScale: {
        borderColor: "#dcd3bf",
        tickMarkFormatter: (t: Time) => dayLabel(t, unit, period),
        minBarSpacing: 0.1,
        fixLeftEdge: true,
        fixRightEdge: true,
      },
      localization: {
        timeFormatter: (t: Time) => dayLabel(t, unit, period),
        // The reserved volume and event area can extend the axis below zero.
        tickmarksPriceFormatter: (values: number[]) =>
          values.map((v) => (v < 0 ? "" : v.toFixed(2))),
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#908572", style: LineStyle.Dashed },
        horzLine: { color: "#908572", style: LineStyle.Dashed },
      },
    });
    chart.current = api;
    // A dated session can have no drawable price in the selected view.
    // Keep both ends of the calendar visible without adding price observations.
    const calendar = api.addSeries(LineSeries, {
      priceScaleId: "calendar",
      visible: false,
      lastValueVisible: false,
      priceLineVisible: false,
    });
    calendar.setData(
      [...new Set([dates[0], dates.at(-1)!])].map((time) => ({
        time,
        value: 1,
      })),
    );
    const baseline = api.addSeries(HistogramSeries, {
      priceScaleId: "vol",
      lastValueVisible: false,
      priceLineVisible: false,
      priceFormat: { type: "volume" },
    });
    baseline
      .priceScale()
      .applyOptions({ scaleMargins: { top: 1 - volumeFraction, bottom: 0 } });
    const at = new Map(rows.map((q, i) => [q.date, i]));
    baseline.setData(
      dates.map((time) => {
        const idx = at.get(time);
        if (!volume || idx === undefined) return { time };
        const { bar, volume: value } = rows[idx];
        if (value == null) return { time };
        // Match Lightweight Charts' up candle on a flat close, with softer ink.
        const color = bar
          ? (bar.close >= bar.open ? colors[2] : colors[1]) + "88"
          : "#b6b1a5";
        return { time, value, color };
      }),
    );
    // A separate series for each run prevents interpolation across unreadable cells.
    function draw(values: (number | null)[], k: number) {
      let run: { time: string; value: number }[] = [];
      function flush() {
        if (!run.length) return;
        const c = colors[k] ?? "#19826c";
        const style = {
          lineWidth: k === 2 ? (3 as const) : (2 as const),
          priceLineVisible: false,
          lastValueVisible: run.at(-1)?.time === rows.at(-1)?.date && k !== 3,
          pointMarkersVisible: points || k !== 3 || run.length === 1,
          pointMarkersRadius: count > 160 ? 1 : points ? 4 : 3,
          lineVisible: !points && run.length > 1,
          priceFormat: { type: "price" as const, precision: 2, minMove: 0.01 },
        };
        if (k === 2 && !points && run.length > 1)
          api
            .addSeries(AreaSeries, {
              ...style,
              lineColor: c,
              topColor: "rgba(183,55,42,.12)",
              bottomColor: "rgba(183,55,42,.005)",
            })
            .setData(run);
        else
          api
            .addSeries(LineSeries, {
              ...style,
              color: c,
              lineStyle: k === 3 ? LineStyle.Dashed : LineStyle.Solid,
            })
            .setData(run);
        run = [];
      }
      values.forEach((v, i) => {
        if (!points) {
          const edge = i ? lineEdge(rows[i - 1], rows[i], unit) : "gap";
          if (v == null || edge !== "solid") flush();
          const prev = values[i - 1];
          if (
            edge === "change" &&
            single &&
            k === 2 &&
            prev != null &&
            v != null
          ) {
            api
              .addSeries(LineSeries, {
                color: colors[2],
                lineWidth: 2,
                lineStyle: LineStyle.Dashed,
                priceLineVisible: false,
                lastValueVisible: false,
                crosshairMarkerVisible: false,
              })
              .setData([
                { time: rows[i - 1].date, value: prev / 1000 },
                { time: rows[i].date, value: v / 1000 },
              ]);
          }
        }
        if (v != null) run.push({ time: rows[i].date, value: v / 1000 });
      });
      flush();
    }
    if (candles) {
      const bars = api.addSeries(CandlestickSeries, {
        upColor: colors[2],
        downColor: colors[1],
        wickUpColor: colors[2],
        wickDownColor: colors[1],
        borderVisible: true,
        borderUpColor: colors[2],
        borderDownColor: colors[1],
        priceLineVisible: false,
      });
      bars.setData(
        rows.map((row) => {
          const bar = row.bar;
          return bar
            ? {
                time: row.date,
                ...(row.partial
                  ? partialInk[bar.close >= bar.open ? "up" : "down"]
                  : {}),
                open: bar.open / 1000,
                high: bar.high / 1000,
                low: bar.low / 1000,
                close: bar.close / 1000,
              }
            : { time: row.date };
        }),
      );
      const gaps = api.addSeries(LineSeries, {
        color: colors[0],
        lineVisible: false,
        pointMarkersVisible: true,
        pointMarkersRadius: 5,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      gaps.setData(
        rows.map((row) => {
          return !row.bar && row.last != null
            ? { time: row.date, value: row.last / 1000 }
            : { time: row.date };
        }),
      );
    } else if (single) {
      draw(
        rows.map((q) => q.last),
        2,
      );
    } else {
      for (const k of [0, 1, 2])
        if (shown[k])
          draw(
            rows.map((q) => q.ticks[k]),
            k,
          );
    }
    if (ma && (single || shown[2]))
      draw(
        rows.map((_, i) => {
          if (
            i < 2 ||
            !connected(rows[i - 2], rows[i - 1], unit) ||
            !connected(rows[i - 1], rows[i], unit)
          )
            return null;
          const mean = metric(
            rows
              .slice(i - 2, i + 1)
              .map((q) => (single ? q.last : q.ticks[2]) ?? NaN),
            0,
          );
          return Number.isFinite(mean) ? mean : null;
        }),
        3,
      );
    const comparison = openings?.size
      ? api.addSeries(LineSeries, {
          color: "#16756e",
          lineVisible: false,
          pointMarkersVisible: true,
          pointMarkersRadius: count > 160 ? 2 : 4,
          priceLineVisible: false,
          lastValueVisible: false,
        })
      : null;
    if (comparison && openings)
      comparison.setData(
        Array.from(openings, ([time, q]) => ({ time, value: q.value })),
      );
    const scale = api.timeScale();
    if (lastRange.current?.count === count && !replay)
      scale.setVisibleLogicalRange(lastRange.current.range);
    else scale.fitContent();
    scale.subscribeVisibleLogicalRangeChange(position);
    let frame = requestAnimationFrame(position);
    let prevWidth = scale.width();
    scale.subscribeSizeChange((width) => {
      if (width !== prevWidth) {
        prevWidth = width;
        scale.fitContent();
      }
      // fitContent changes coordinates on the chart's next paint.
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(position);
    });
    api.subscribeClick((p) => {
      if (p.logical == null) return;
      const time = dates[Number(p.logical)];
      const opening = openings?.get(time);
      if (opening && comparison && p.point) {
        const y = comparison.priceToCoordinate(opening.value);
        if (y != null && Math.abs(y - p.point.y) <= 7) {
          firstRef.current(opening.date);
          return;
        }
      }
      const idx = at.get(time);
      if (idx !== undefined) selectRef.current(idx);
      else if (byDay.has(time)) handleEvent.current(time);
      else {
        const keys = ban
          .filter((s) => start(s.date, unit) === time)
          .map((s) => s.key);
        const history = independence.filter(
          (e) => start(e.date, unit) === time,
        );
        if (history.length) openIndependence(history);
        else if (keys.length) openBan(keys);
        else {
          const records = contracts.filter((r) => start(r.date, unit) === time);
          if (records.length) openContracts(records);
        }
      }
    });
    return () => {
      cancelAnimationFrame(frame);
      const range = scale.getVisibleLogicalRange();
      lastRange.current = range && !replay ? { count, range } : null;
      chart.current = null;
      api.remove();
    };
  }, [
    rows,
    shown,
    points,
    volume,
    ma,
    replay,
    candles,
    dates,
    openings,
    single,
  ]);
  function zoom(scale: number) {
    const axis = chart.current!.timeScale();
    if (!scale) {
      axis.fitContent();
      return;
    }
    const r = axis.getVisibleLogicalRange();
    if (!r) return;
    const width = Math.min(count, Math.max(2, (r.to - r.from) * scale));
    const start = Math.max(
      -0.5,
      Math.min(count - 0.5 - width, (r.to + r.from - width) / 2),
    );
    axis.setVisibleLogicalRange({ from: start, to: start + width });
  }
  return (
    <div className="plot">
      <div
        className="canvas"
        ref={root}
        aria-label={
          unit === "D"
            ? candles
              ? "전장 관측가 캔들 차트"
              : single
                ? points
                  ? "전장 관측가 점 차트"
                  : "전장 관측가 라인 차트"
                : "월물별 장입가격 차트"
            : intervals[unit] +
              (candles ? " 캔들 차트" : points ? " 점 차트" : " 라인 차트")
        }
      />
      {!!contracts.length && (
        <div className="contract-row" role="group" aria-label="만기·전환 표식">
          {contractPins.map(({ x, center, items }) => {
            const estimated = items.some((r) => r.estimate);
            const kind = items.every((r) => r.kind === items[0].kind)
              ? items[0].kind
              : "mixed";
            const title = items
              .map((r) => r.date + " " + eventName(r))
              .join(" / ");
            return (
              <div key={items[0].date + items[0].kind} className={kind}>
                {unit === "D" && items.length === 1 && (
                  <span className="contract-stem" style={{ left: x }} />
                )}
                <button
                  style={{ left: center }}
                  className={kind + (estimated ? " estimate-label" : "")}
                  title={title}
                  data-day={items[0].date}
                  aria-label={title}
                  aria-haspopup="dialog"
                  onClick={() => openContracts(items)}
                >
                  {items.length === 1 && estimated && "예상 "}
                  {items.length === 1
                    ? kind === "expiry"
                      ? "만기"
                      : "전환"
                    : items.length + "건" + (estimated ? "·예상 포함" : "")}
                </button>
              </div>
            );
          })}
        </div>
      )}
      {!!halt.length && (
        <div
          className="halt-shade"
          ref={shade}
          role="note"
          aria-label="인천 미두시장 휴회 구간"
        >
          <strong>휴회</strong>
          <span>1919.03.20 – 06.01</span>
        </div>
      )}
      <div className="units">원</div>
      {independence.length > 0 && (
        <div
          className="ind-row"
          ref={historyRow}
          role="group"
          aria-label="독립운동 사건"
          style={markerStyle}
        >
          {historyPins.map(({ center, items }) => {
            const label = items.map((e) => e.date + " " + e.title).join(" / ");
            return (
              <button
                key={items[0].date}
                data-day={items[0].date}
                style={{ left: center }}
                title={label}
                aria-label={label}
                aria-haspopup="dialog"
                onClick={() => openIndependence(items)}
              >
                <Taegeuk />
                {items.length > 1 && <sup>{items.length}</sup>}
              </button>
            );
          })}
        </div>
      )}
      {ban.length > 0 && (
        <div
          ref={banRow}
          className="ban-row"
          role="group"
          aria-label="미두왕 발행 기사"
          style={markerStyle}
        >
          {clusters.map(({ center, items }) => {
            const label =
              "미두왕 · " +
              items.map((s) => s.date + " " + s.title).join(" / ") +
              (items.length > 1 ? " (" + items.length + "건)" : "");
            return (
              <button
                key={items[0].key}
                data-day={items[0].date}
                style={{ left: center }}
                title={label}
                aria-label={label}
                aria-haspopup="dialog"
                onClick={() => openBan(items.map((s) => s.key))}
              >
                <BanFace />
              </button>
            );
          })}
        </div>
      )}
      <div className="marks" ref={marks} style={markerStyle}>
        {[...byDay.entries()].map(([date, items]) => (
          <button
            type="button"
            key={date}
            data-day={date}
            className={items[0].category}
            title={prettyDay(date, items, unit)}
            aria-label={prettyDay(date, items, unit)}
            onClick={() => openNews(date)}
          >
            {items.length > 1 ? items.length : categories[items[0].category][0]}
          </button>
        ))}
      </div>
      <div className="pin" ref={pin}>
        <span style={{ width: dateLabelWidth }}>
          {dayLabel(rows[chosen].date, unit, period)}
        </span>
      </div>
      {volume && (
        <div
          className="volLabel"
          style={{ bottom: `calc(${volumeTop} + 25px)` }}
        >
          {unit === "D" ? "거래량" : "확인 거래량 합계"}{" "}
          <b>
            {rows[chosen].volume == null
              ? "미확인"
              : rows[chosen].volume.toLocaleString() + " 석"}
          </b>
          {unit !== "D" &&
            ` · ${rows[chosen].volumeDays}/${rows[chosen].members.length}일`}
        </div>
      )}
      <div className="zoom">
        {zoomButtons.map(([Icon, n, s]) => (
          <button key={n} onClick={() => zoom(s)} title={n} aria-label={n}>
            <Icon size={15} />
          </button>
        ))}
      </div>
    </div>
  );
}
