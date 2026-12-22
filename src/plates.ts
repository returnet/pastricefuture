// Only the Pages build has a pack index. Development and the single HTML
// keep using the original WebP paths.
type Plate = { image: string; imageSha: string };
export type Slice = { url: string; start: number; end: number; sha: string };
const slices = new Map<string, Slice>();
export const plateFor = (name: string) => slices.get(name);

export function indexPlates(
  release: string,
  quotes: Plate[],
  first: Plate[],
  contracts: { proof: Plate[] }[],
) {
  const raw = document.getElementById("plate-index")?.textContent;
  if (!raw) return;
  const images = [...quotes, ...first, ...contracts.flatMap((r) => r.proof)];
  const plan: {
    release: string;
    count: number;
    packs: [number, string, ...number[]][];
  } = JSON.parse(raw);
  if (plan.release !== release || plan.count !== images.length)
    throw Error("시세와 지면 색인의 버전이 다릅니다. 새로고침해 주세요.");
  for (const [index, key, ...lengths] of plan.packs) {
    let start = 0;
    const url = "./assets/plates-" + key + ".bin";
    for (const [i, length] of lengths.entries()) {
      const { image, imageSha } = images[index + i];
      slices.set(image, { url, start, end: start + length, sha: imageSha });
      start += length;
    }
  }
}

export async function sha256(data: BufferSource) {
  const bytes = new Uint8Array(await crypto.subtle.digest("SHA-256", data));
  return Array.from(bytes, (n) => n.toString(16).padStart(2, "0")).join("");
}

// Adjacent dates and zoom views share both pending and completed downloads.
const recent = new Map<string, ArrayBuffer>();
const pending = new Map<
  string,
  { response: Promise<ArrayBuffer>; abort: AbortController; users: number }
>();
const limit = 12;

async function fetchPack(
  url: string,
  signal: AbortSignal,
  retry = false,
): Promise<ArrayBuffer> {
  try {
    const response = await fetch(url, {
      signal,
      cache: retry ? "reload" : "default",
    });
    if (!response.ok) throw Error("HTTP " + response.status);
    const data = await response.arrayBuffer();
    const digest = await sha256(data);
    if (!url.endsWith(digest.slice(0, 24) + ".bin"))
      throw Error("지면 묶음 무결성 검사 실패");
    return data;
  } catch (error) {
    if (signal.aborted || retry) throw error;
    return fetchPack(url, signal, true);
  }
}

async function getPack(url: string, signal: AbortSignal) {
  const cached = recent.get(url);
  if (cached) {
    recent.delete(url);
    recent.set(url, cached);
    return cached;
  }
  let job = pending.get(url);
  if (!job) {
    const abort = new AbortController();
    const response = fetchPack(url, abort.signal)
      .then((data) => {
        recent.set(url, data);
        if (recent.size > limit) recent.delete(recent.keys().next().value!);
        return data;
      })
      .finally(() => {
        if (pending.get(url)?.abort === abort) pending.delete(url);
      });
    job = { response, abort, users: 0 };
    pending.set(url, job);
  }
  job.users++;
  const unsubscribe = () => {
    job.users--;
    // The next day's component may be about to subscribe to this pack.
    queueMicrotask(() => {
      if (!job.users && pending.get(url) === job) {
        pending.delete(url);
        job.abort.abort();
      }
    });
  };
  signal.addEventListener("abort", unsubscribe, { once: true });
  try {
    return await job.response;
  } finally {
    // Mounted images should not keep an evicted pack alive.
    signal.removeEventListener("abort", unsubscribe);
  }
}

export async function readPlate(
  { url, start, end, sha }: Slice,
  signal: AbortSignal,
) {
  const data = await getPack(url, signal);
  signal.throwIfAborted();
  const bytes = new Uint8Array(data, start, end - start);
  if ((await sha256(bytes)) !== sha) throw Error("지면 무결성 검사 실패");
  return new Blob([bytes], { type: "image/webp" });
}
