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
  const manifest = JSON.parse(read("data/manifest.json"));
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
  return [data.quotes, data.first, data.contracts];
}

export function checkImage({ image, imageSha }, bytes) {
  if (hash(bytes) !== imageSha) throw Error("Image mismatch: " + image);
}
