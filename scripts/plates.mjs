// Offsets refer to the original, hash-checked records, in feed order.
import { createHash } from "node:crypto";
import { readFileSync, readdirSync, statSync } from "node:fs";

export const hash = (bytes) => createHash("sha256").update(bytes).digest("hex");
export const read = (path) => readFileSync("dist/" + path);
export const tag = '<script type="application/json" id="plate-index">';
export const packName = (key) => "assets/plates-" + key + ".bin";
export const packLimit = 640 * 1024;
export const fileLimit = 1000;
export function siteFiles() {
  const files = [];
  let largest = 0;
  for (const path of readdirSync("dist", { recursive: true })) {
    const file = statSync("dist/" + path);
    if (!file.isFile()) continue;
    files.push(path.replaceAll("\\", "/"));
    largest = Math.max(largest, file.size);
  }
  if (largest > 25 * 1024 ** 2)
    throw Error("Cloudflare Pages asset exceeds 25 MiB");
  return { files, largest };
}

export function plates() {
  const original = readFileSync("public/data/manifest.json");
  if (!original.equals(read("data/manifest.json")))
    throw Error("Data manifest differs from original");
  const manifest = JSON.parse(original);
  const data = {};
  for (const [key, meta] of Object.entries(manifest.files)) {
    const raw = read("data/" + meta.path);
    if (hash(raw) !== meta.sha256 || raw.length !== meta.bytes)
      throw Error(meta.path);
    const rows = JSON.parse(raw);
    if (!Array.isArray(rows) || rows.length !== meta.count)
      throw Error(meta.path);
    data[key] = rows;
  }
  const sheets = new Set();
  for (const row of [...data.quotes, ...data.first]) {
    if (!row.volumeProof) continue;
    const [sheet, cell] = row.volumeProof;
    if (
      !Number.isInteger(cell) ||
      cell < 0 ||
      cell >= 600 ||
      (row.volumeMethod === "pending"
        ? row.volume !== null
        : !Number.isSafeInteger(row.volume) || row.volume <= 0)
    )
      throw Error("Invalid volume proof " + row.id);
    sheets.add(sheet);
  }
  for (const key of sheets) {
    if (
      !/^[a-f0-9]{16}$/.test(key) ||
      hash(read("data/volume-" + key + ".webp")).slice(0, 16) !== key
    )
      throw Error("Volume sheet mismatch " + key);
  }
  const feeds = [data.quotes, data.first, data.contracts];
  const refs = feeds.flatMap((feed) =>
    feed.flatMap((row) => row.proof ?? [row]),
  );
  if (new Set(refs.map((r) => r.image)).size !== refs.length)
    throw Error("Duplicate image ID");
  return { feeds, refs, release: manifest.releaseId };
}

export function checkImage({ image, imageSha }, bytes) {
  if (hash(bytes) !== imageSha) throw Error("Image mismatch: " + image);
}

// Read the serialized offsets back from the final HTML. A correct pack hash
// alone cannot detect a plate assigned to the wrong trading day.
export function verifyPacks(index, release, refs, visit) {
  const from = index.indexOf(tag);
  const to = index.indexOf("</script>", from);
  if (from < 0 || to < 0) throw Error("Missing plate index");
  const plan = JSON.parse(index.slice(from + tag.length, to));
  if (plan.release !== release || plan.count !== refs.length)
    throw Error("Plate release mismatch");
  let cursor = 0;
  for (const [start, key, ...lengths] of plan.packs) {
    if (start < cursor || !Number.isInteger(start) || !lengths.length)
      throw Error("Invalid plate order");
    cursor = start;
    const bytes = read(packName(key));
    if (bytes.length > packLimit || hash(bytes).slice(0, 24) !== key)
      throw Error(packName(key));
    let offset = 0;
    for (const length of lengths) {
      const ref = refs[cursor++];
      const image = bytes.subarray(offset, offset + length);
      checkImage(ref, image);
      visit(ref.image, image);
      offset += length;
    }
    if (offset !== bytes.length) throw Error("Invalid pack length: " + key);
  }
  return index.slice(0, from) + index.slice(to + "</script>".length);
}
