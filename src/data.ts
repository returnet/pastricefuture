import { mergedSeries, type Comparison } from "./merged";
import { indexPlates, sha256 } from "./plates";
import url from "./metrics.wasm?url";
export type Article = [string, string, string, string, string, string];
export type Quote = {
  compare?: Comparison & { keijo: Quote; chosen: Quote };
  id: string;
  date: string;
  sections: (number | null)[];
  ticks: (number | null)[];
  raw: string[];
  volume: number | null;
  volumeRect?: [number, number, number, number];
  volumeProof?: [sheet: string, index: number];
  volumeMethod?: "paired" | "digits" | "review" | "pending";
  image: string;
  imageSha: string;
  hash: string;
  rect: number[];
  quality: string;
  sessions?: (number | null)[][];
  basis?: "publication" | "average" | "first" | "reported";
  kind?: "table" | "reopen" | "dispatch" | "issue";
  reported?: [number, number | null, number | null, number | null];
  market?: string;
  other?: string;
  trade?: string;
  steps?: number[];
  abbreviated?: number[];
  recovered?: Record<string, number[]>;

  status?: string[];
  readings?: (string | null)[];
};
export type Note = {
  id: string;
  date: string;
  contract: string;
  section: string;
  raw: string;
  ticks: number | null;
  state: string;
  kind: string;
};
// Publication controls replay and citation. A retrospective can point to
// an earlier quote without changing when its article was available.
export const markerDate = (e: NewsEvent) => e.chartDate ?? e.date;
export type NewsEvent = {
  chartDate?: string;
  id: string;
  date: string;
  category: "market" | "economy" | "society";
  paper: string;
  position: string;
  title: string;
  original: string;
  summary: string;
  url: string;
  basis: string;
};
export type IndependenceEvent = {
  date: string;
  title: string;
  category: string;
  place: string;
  summary: string;
  source: string;
  url: string;
  article: {
    id: string;
    pub: string;
    paper: string;
    position: string;
    headline: string;
  };
};
export type BanSource = {
  key: string;
  date: string;
  publisher: string;
  category: string;
  title: string;
  scope: string;
  status: string;
  note: string;
  url: string;
  original: string;
  timeline: boolean;
  modern?: string;
  kind?: string;
};
export type ContractDate = {
  date: string;
  kind: "expiry" | "listing";
  month: number | null;
  note: string;
  estimate?: {
    basis: "price" | "header";
    source: string;
    pub: string;
    paper: string;
    pos: string;
    image?: string;
  };
  proof: {
    id: string;
    paper: string;
    pos: string;
    pub: string;
    image: string;
    imageSha: string;
  }[];
};
export type Dataset = {
  independence: IndependenceEvent[];
  contracts: ContractDate[];
  ban: BanSource[];
  events: NewsEvent[];

  news: Article[];
  first: Quote[];
  merged: Quote[];
  quotes: Quote[];
  notes: Note[];
  release: string;
};
type Metric = (values: number[], mode: number) => number;
export let metric: Metric;
// In the offline edition the browser already holds the bytes in inert script
// nodes. Look up only the requested resource instead of parsing all images.
export const asset = (path: string) =>
  document.getElementById("asset:" + encodeURI(path))?.textContent ??
  "." + path;
export async function load(): Promise<Dataset> {
  const manifest = await (
    await fetch(asset("/data/manifest.json"), { cache: "no-cache" })
  ).json();
  if (manifest.schemaVersion !== "1-preview")
    throw Error("지원하지 않는 데이터 버전입니다.");
  async function part(name: string) {
    const item = manifest.files[name];
    const bytes = await (
      await fetch(asset("/data/" + item.path))
    ).arrayBuffer();
    const hash = await sha256(bytes);
    if (hash !== item.sha256) throw Error("자료 무결성 검사 실패");
    const rows = JSON.parse(new TextDecoder().decode(bytes));
    if (!Array.isArray(rows) || rows.length !== item.count)
      throw Error("자료 건수가 다릅니다.");
    return rows;
  }
  const [
    news,
    quotes,
    notes,
    events,
    first,
    plan,
    ban,
    contracts,
    estimates,
    independence,
    wasm,
  ] = await Promise.all([
    part("news"),
    part("quotes"),
    part("notes"),
    part("events"),
    part("first"),
    part("merged"),
    part("ban"),
    part("contracts"),
    part("estimates"),
    part("independence"),
    WebAssembly.instantiateStreaming(
      fetch(
        location.protocol === "file:"
          ? asset("/assets/" + url.split("/").at(-1))
          : url,
      ),
    ),
  ]);
  const { memory, buffer, calc } = wasm.instance.exports as unknown as {
    memory: WebAssembly.Memory;
    buffer: () => number;
    calc: (s: number, e: number, k: number) => number;
  };
  const values = new Float64Array(memory.buffer, buffer(), 32768);
  metric = (x, k) => {
    values.set(x);
    return calc(0, x.length, k);
  };
  const ids = new Set(news.map((r) => r[0]));
  const valid = (v: unknown) =>
    v === null || (Number.isSafeInteger(v) && Number(v) > 0);
  function validReport(q: Quote) {
    const v = q.reported!;
    if (v.length !== 4 || !v.every(valid) || q.sections.length || !v[0])
      return false;
    const [o, h, l, c] = v;
    if (q.kind === "issue" || q.kind === "dispatch")
      return v.slice(1).every((x) => x === null);
    return (
      l !== null &&
      c !== null &&
      l <= Math.min(o, c) &&
      (h === null ? q.kind === "table" : h >= Math.max(o, c))
    );
  }
  if (
    quotes.some(
      (q, i) =>
        !["draft", "machine", "reviewed"].includes(q.quality) ||
        (q.reported
          ? !validReport(q)
          : !(q.sessions ? [7, 10] : [5, 6]).includes(q.sections.length)) ||
        q.ticks.length !== 3 ||
        ![...q.ticks, ...q.sections].every(valid) ||
        (i && quotes[i - 1].date >= q.date),
    )
  )
    throw Error("잘못된 시세 자료");
  if (
    first.some(
      (r, i) =>
        r.basis !== "first" ||
        ![1, 10].includes(r.sections.length) ||
        !ids.has(r.id) ||
        !r.sections.every(valid) ||
        r.sections[0] == null ||
        r.sections[0] !== r.ticks[2] ||
        (i > 0 && first[i - 1].date >= r.date),
    )
  )
    throw Error("경성일보 자료 오류");
  if (!quotes.length || [...quotes, ...notes].some((q) => !ids.has(q.id)))
    throw Error("시세 근거 누락");
  indexPlates(manifest.releaseId, quotes, first, contracts);
  const priceImages = new Map<string, string>(
    [...quotes, ...first].map((q) => [q.id, q.image]),
  );
  for (const row of estimates as ContractDate[]) {
    if (!row.estimate || row.proof.length || !ids.has(row.estimate.source))
      throw Error("예상일 자료 오류");
    if (row.estimate.basis === "price")
      row.estimate.image = priceImages.get(row.estimate.source);
  }
  return {
    independence,
    news,
    quotes,
    notes,
    events,
    first,
    merged: mergedSeries(plan, quotes, first),
    ban,
    contracts: [...contracts, ...estimates].sort((a, b) =>
      a.date.localeCompare(b.date),
    ),
    release: manifest.releaseId,
  };
}
export function csv(name: string, rows: (string | number | null)[][]) {
  const body = rows
    .map((row) =>
      row
        .map((x) => {
          let value = String(x ?? "");
          if (/^[=+@\-\t\r]/.test(value)) value = "'" + value;
          return '"' + value.replaceAll('"', '""') + '"';
        })
        .join(","),
    )
    .join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(["\uFEFF" + body], { type: "text/csv;charset=utf-8" }),
  );
  a.download = name + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
}
export const original = (id: string) =>
  "https://www.nl.go.kr/newspaper/detail.do?content_id=" + id;
export const pretty = (day: string) => day.replaceAll("-", ".");
export const price = (ticks: number | null) =>
  ticks == null ? "—" : (ticks / 1000).toFixed(2);
export const names = ["당한", "중한", "선한"];
export const colors = ["#b46b12", "#3164ad", "#b7372a"];

// Solid tints keep grid lines from showing through a partially read body.
export const partialInk = {
  up: { color: "#dfa69c", borderColor: "#c36e61", wickColor: "#c36e61" },
  down: { color: "#a4bad9", borderColor: "#698ec1", wickColor: "#698ec1" },
};

export function candle(row: Quote) {
  if (row.basis === "first" && row.sections.length === 1) return null;
  if (row.reported) {
    const [open, high, low, close] = row.reported;
    return low === null || close === null
      ? null
      : { open, high: high ?? Math.max(open, close), low, close };
  }
  const values = row.sections;
  if (
    !(row.sessions || row.basis === "first" ? [7, 10] : [5, 6]).includes(
      values.length,
    )
  )
    throw Error("절 수 오류");
  const prices = values.filter((v): v is number => v !== null);
  if (prices.length < 3 || prices.length * 2 < values.length) return null;
  return {
    open: prices[0],
    high: metric(prices, 2),
    low: metric(prices, 1),
    close: prices[prices.length - 1],
  };
}

export function partialReading(q: Quote) {
  return q.reported
    ? q.reported.includes(null)
    : q.sections.length === 1 || q.sections.includes(null);
}
export function readSteps(q: Quote) {
  return q.sections.flatMap((v, i) => (v === null ? [] : [i + 1]));
}
export function lastSection(row: Quote) {
  if (row.reported)
    return {
      step: row.reported[3] === null ? 1 : 0,
      value: row.reported[3] ?? row.reported[0],
    };
  for (let k = row.sections.length - 1; k >= 0; k--)
    if (row.sections[k] !== null)
      return { step: k + 1, value: row.sections[k] };
  return null;
}
