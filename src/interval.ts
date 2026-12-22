import { isIssue } from "./merged";
import {
  candle,
  lastSection,
  partialReading,
  pretty,
  type Quote,
} from "./data";
import { inPeriod, suspension } from "./halt";

export const intervals = { D: "일봉", W: "주봉", M: "월봉", Y: "연봉" };
export type Interval = keyof typeof intervals;
export function readInterval(hash: string): Interval {
  return (
    (hash.match(
      /^#\d{4}-\d{2}-\d{2}(?:-keijo|-merged)?-([WMY])(?:-|$)/,
    )?.[1] as Interval) ?? "D"
  );
}
function shift(day: string, days: number) {
  const d = new Date(day + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}
export function start(day: string, unit: Interval) {
  switch (unit) {
    case "D":
      return day;
    case "W":
      return shift(day, -((new Date(day + "T00:00:00Z").getUTCDay() + 6) % 7));
    case "M":
      return day.slice(0, 7) + "-01";
    case "Y":
      return day.slice(0, 4) + "-01-01";
  }
}
// A cross-year week belongs to the ISO year of its Thursday.
export function rangeOf(day: string, unit: Interval) {
  if (unit === "D") return day.slice(0, 7);
  if (unit === "Y") return "";
  return (unit === "W" ? shift(start(day, unit), 3) : day).slice(0, 4);
}
export function includesDate(day: string, range: string, unit: Interval) {
  return (
    !range ||
    (unit === "D" ? inPeriod(day, range) : rangeOf(day, unit) === range)
  );
}
export function label(date: string, unit: Interval) {
  if (unit === "Y") return date.slice(0, 4);
  if (unit === "M") return pretty(date.slice(0, 7));
  return pretty(date);
}
function next(date: string, unit: Interval) {
  if (unit === "W") return shift(date, 7);
  if (unit === "M") return start(shift(date, 32), "M");
  if (unit === "Y") return String(Number(date.slice(0, 4)) + 1) + "-01-01";
  return shift(date, 1);
}
export function slots(from: string, to: string, unit: Interval) {
  const dates: string[] = [];
  for (let d = from; d <= to; d = next(d, unit)) dates.push(d);
  return dates;
}

function priceBasis(q: Quote) {
  return q.basis === "publication" && !isIssue(q) ? "first" : q.basis;
}

function summarize(date: string, members: Quote[], unit: Interval) {
  const source = members.at(-1)!;
  const last = lastSection(source)?.value ?? null;
  const daily = unit === "D";
  let bar = candle(source);
  let volume: number | null = null;
  let volumeDays = 0;
  let partial = false;
  const ticks: (number | null)[] = [null, null, null];
  const tickDates: string[] = [];
  let open: number | undefined,
    high = -Infinity,
    low = Infinity;
  let mixed = false;
  let previousBasis = priceBasis(members[0]);
  for (const q of members) {
    if (q.volume != null) {
      volume = (volume ?? 0) + q.volume;
      volumeDays++;
    }
    if (previousBasis !== priceBasis(q)) {
      previousBasis = priceBasis(q);
      mixed = true;
      ticks.fill(null);
      tickDates.length = 0;
    }
    if (partialReading(q)) partial = true;
    if (!daily) {
      for (const v of q.reported ?? q.sections) {
        if (v === null) continue;
        open ??= v;
        high = Math.max(high, v);
        low = Math.min(low, v);
      }
    }
    // Keep a separate last reading for each displayed maturity, without
    // carrying any price over an interval or a change of quotation basis.
    for (const k of [0, 1, 2]) {
      // A representative price is not a quoted delivery month.
      const value = q.basis === "first" ? null : q.ticks[k];
      if (value != null) {
        ticks[k] = value;
        tickDates[k] = q.date;
      }
    }
  }
  if (!daily && members.length > 1 && open !== undefined && last !== null)
    bar = { open, high, low, close: last };
  const basis = priceBasis(source);
  return {
    date,
    members,
    source,
    last,
    bar,
    volume,
    volumeDays,
    ticks,
    tickDates,
    partial,
    mixed,
    basis,
  };
}
export type Bucket = ReturnType<typeof summarize>;
export function groupByPeriod<T extends { date: string }>(
  rows: T[],
  unit: Interval,
  dateOf: (item: T) => string = (q) => q.date,
) {
  const groups = new Map<string, T[]>();
  for (const q of rows) {
    const key = start(dateOf(q), unit);
    const group = groups.get(key);
    if (group) group.push(q);
    else groups.set(key, [q]);
  }
  return groups;
}
export function aggregate(rows: Quote[], unit: Interval) {
  return Array.from(groupByPeriod(rows, unit), ([date, members]) =>
    summarize(date, members, unit),
  );
}
// Line endpoints are observations. A dashed edge does not authorize a
// return or a moving average across incompatible measurement bases.
export function lineEdge(a: Bucket, b: Bucket, unit: Interval) {
  if (unit === "D") {
    if (a.date < suspension.from && b.date >= suspension.reopened) return "gap";
    if (
      a.date.slice(0, 7) !== b.date.slice(0, 7) &&
      next(a.date, unit) !== b.date
    )
      return "gap";
  } else if (next(a.date, unit) !== b.date) return "gap";
  return a.basis !== b.basis || a.mixed || b.mixed ? "change" : "solid";
}
export function connected(a: Bucket, b: Bucket, unit: Interval) {
  return lineEdge(a, b, unit) === "solid";
}

export function endsEarly(q: Quote) {
  return (
    (q.reported ?? q.sections).at(-1) === null ||
    (q.basis === "first" && q.sections.length === 1)
  );
}
