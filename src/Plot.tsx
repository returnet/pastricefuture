import { useEffect, useRef } from "react";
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
import { candle, lastSection, colors, metric, type Quote } from "./data";
import { Minus, Plus, RotateCcw, type LucideIcon } from "lucide-react";

const zoomButtons: [LucideIcon, string, number][] = [
  [Minus, "축소", 1.5],
  [Plus, "확대", 0.67],
  [RotateCcw, "전체 보기", 0],
];
const dayLabel = (t: Time) => {
  if (typeof t === "string") return t.slice(5).replace("-", "/");
  if (typeof t === "number")
    return new Date(t * 1000).toISOString().slice(5, 10);
  return t.month + "/" + t.day;
};
type Props = {
  rows: Quote[];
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
  const root = useRef<HTMLDivElement>(null),
    chart = useRef<IChartApi | null>(null),
    pin = useRef<HTMLDivElement>(null);
  const lastRange = useRef<LogicalRange | null>(null);
  const active = useRef(chosen);
  active.current = chosen;
  const selectRef = useRef(select);
  selectRef.current = select;
  function position() {
    const api = chart.current;
    if (!api || !pin.current) return;
    const axis = api.timeScale();
    const x = axis.timeToCoordinate(rows[active.current].date);
    pin.current.style.display =
      x != null && x >= 0 && x < axis.width() ? "block" : "none";
    if (x != null) pin.current.style.left = x + "px";
  }
  useEffect(() => {
    const scale = chart.current?.timeScale();
    const range = scale?.getVisibleLogicalRange();
    if (scale && range && (chosen < range.from || chosen > range.to)) {
      const width = range.to - range.from;
      const start = Math.max(
        -0.5,
        Math.min(chosen - width / 2, rows.length - 0.5 - width),
      );
      scale.setVisibleLogicalRange({ from: start, to: start + width });
    }
    position();
  }, [chosen, rows]);
  useEffect(() => {
    const api = createChart(root.current!, {
      autoSize: true,
      layout: {
        background: { color: "#fff" },
        textColor: "#6a7178",
        fontFamily: "Arial, sans-serif",
        fontSize: 12,
      },
      grid: {
        vertLines: { color: "#eef0f1" },
        horzLines: { color: "#e9ebed" },
      },
      rightPriceScale: {
        borderColor: "#e4e6e7",
        scaleMargins: { top: 0.09, bottom: volume ? 0.31 : 0.13 },
        minimumWidth: 55,
      },
      timeScale: {
        borderColor: "#e4e6e7",
        tickMarkFormatter: dayLabel,
        minBarSpacing: 2,
        fixLeftEdge: true,
        fixRightEdge: true,
      },
      localization: { timeFormatter: dayLabel },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#85898f", style: LineStyle.Dashed },
        horzLine: { color: "#85898f", style: LineStyle.Dashed },
      },
    });
    chart.current = api;
    const baseline = api.addSeries(HistogramSeries, {
      priceScaleId: "vol",
      lastValueVisible: false,
      priceLineVisible: false,
      priceFormat: { type: "volume" },
    });
    baseline
      .priceScale()
      .applyOptions({ scaleMargins: { top: 0.81, bottom: 0 } });
    baseline.setData(
      rows.map((q) =>
        volume && q.volume != null
          ? { time: q.date, value: q.volume, color: "#d6dfe4" }
          : { time: q.date },
      ),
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
          pointMarkersRadius: points ? 4 : 3,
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
        if (v == null) flush();
        else run.push({ time: rows[i].date, value: v / 1000 });
      });
      flush();
    }
    if (candles) {
      const bars = api.addSeries(CandlestickSeries, {
        upColor: colors[2],
        downColor: colors[1],
        wickUpColor: colors[2],
        wickDownColor: colors[1],
        borderVisible: false,
        priceLineVisible: false,
      });
      bars.setData(
        rows.map((row) => {
          const bar = candle(row);
          return bar
            ? {
                time: row.date,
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
          const last = lastSection(row);
          return !candle(row) && last?.value != null
            ? { time: row.date, value: last.value / 1000 }
            : { time: row.date };
        }),
      );
    } else {
      for (const k of [0, 1, 2])
        if (shown[k])
          draw(
            rows.map((q) => q.ticks[k]),
            k,
          );
    }
    if (ma && (candles || shown[2]))
      draw(
        rows.map((_, i) => {
          if (i < 2) return null;
          const mean = metric(
            rows
              .slice(i - 2, i + 1)
              .map((q) => (candles ? candle(q)?.close : q.ticks[2]) ?? NaN),
            0,
          );
          return Number.isFinite(mean) ? mean : null;
        }),
        3,
      );
    const scale = api.timeScale();
    if (lastRange.current && lastRange.current.to <= rows.length && !replay)
      scale.setVisibleLogicalRange(lastRange.current);
    else scale.fitContent();
    scale.subscribeVisibleLogicalRangeChange(position);
    let prevWidth = scale.width();
    scale.subscribeSizeChange((width) => {
      if (width !== prevWidth) {
        prevWidth = width;
        scale.fitContent();
      }
      position();
    });
    api.subscribeClick((p) => {
      if (p.logical != null && rows[Number(p.logical)])
        selectRef.current(Number(p.logical));
    });
    const frame = requestAnimationFrame(position);
    return () => {
      cancelAnimationFrame(frame);
      lastRange.current = replay ? null : scale.getVisibleLogicalRange();
      chart.current = null;
      api.remove();
    };
  }, [rows, shown, points, volume, ma, replay, candles]);
  function zoom(scale: number) {
    const axis = chart.current!.timeScale();
    if (!scale) {
      axis.fitContent();
      return;
    }
    const r = axis.getVisibleLogicalRange();
    if (!r) return;
    const width = Math.min(rows.length, Math.max(2, (r.to - r.from) * scale));
    const start = Math.max(
      -0.5,
      Math.min(rows.length - 0.5 - width, (r.to + r.from - width) / 2),
    );
    axis.setVisibleLogicalRange({ from: start, to: start + width });
  }
  return (
    <div className="plot">
      <div
        className="canvas"
        ref={root}
        aria-label={
          candles ? "전장 공정가격 캔들 차트" : "월물별 장입가격 차트"
        }
      />
      <div className="pin" ref={pin}>
        <span>{dayLabel(rows[chosen].date)}</span>
      </div>
      {volume && (
        <div className="volLabel">
          거래량 <b>{rows[chosen].volume?.toLocaleString() ?? "—"}</b> 석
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
