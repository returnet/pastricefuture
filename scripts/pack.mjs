import { discovery } from "./discovery.mjs";
// Cloudflare Pages returns the full file for Range requests. Keep groups
// small, chronological and independent across years, feeds and contracts.
import { unlinkSync, writeFileSync } from "node:fs";
import {
  checkImage,
  verifyPacks,
  fileLimit,
  hash,
  packLimit,
  packName,
  plates,
  read,
  tag,
  siteFiles,
} from "./plates.mjs";

const layout = [];
const packed = new Set();
const html = discovery(read("index.html").toString());
if (!html.includes("</body>") || html.includes(tag))
  throw Error("Expected fresh Vite output");
const { files, largest } = siteFiles();
const { feeds, refs, release } = plates();
let index = 0;
for (const [feed, rows] of feeds.entries()) {
  let group = [],
    size = 0,
    period = "";
  function flush() {
    if (!group.length) return;
    const bytes = Buffer.concat(group);
    const key = hash(bytes).slice(0, 24);
    writeFileSync("dist/" + packName(key), bytes);
    layout.push([index - group.length, key, ...group.map((b) => b.length)]);
    group = [];
    size = 0;
  }
  for (const [i, row] of rows.entries()) {
    const images = row.proof ?? [row];
    const buffers = images.map((image) => {
      const bytes = read(image.image);
      checkImage(image, bytes);
      return bytes;
    });
    const length = buffers.reduce((n, b) => n + b.length, 0);
    // First screen, feed switch and the first contract panel need a single
    // image immediately. Keep those files directly addressable.
    const direct =
      row.date === "1919-12-26" ||
      (feed !== 0 && i === 0) ||
      length > packLimit;
    // A calendar month is the daily chart's unit of navigation. Sparse
    // contract evidence is grouped by year, never across a single event.
    const next = row.date.slice(0, row.proof ? 4 : 7);
    // Wider Keijo evidence uses full packs within each year. For the other
    // series carry only small month-end remainders across months.
    // Keep the initial month isolated for repeat visits.
    const boundary =
      period !== next &&
      ((feed !== 1 && size >= packLimit / 3) ||
        period.slice(0, 4) !== next.slice(0, 4) ||
        period === "1919-12" ||
        next === "1919-12");
    if (direct || boundary || size + length > packLimit) flush();
    if (!direct) {
      for (const { image } of images) {
        if (
          !/^(evidence|contract-dates)\/[\w-]+\.webp$/.test(image) ||
          packed.has(image)
        )
          throw Error(image);
        packed.add(image);
      }
      group.push(...buffers);
      size += length;
    }
    index += images.length;
    period = next;
  }
  flush();
}
const count = files.length - packed.size + layout.length;
if (count > fileLimit)
  throw Error("Pages dashboard limit: " + count + " files");
writeFileSync(
  "dist/index.html",
  html.replace(
    "</body>",
    tag +
      JSON.stringify({ release, count: index, packs: layout }) +
      "</script>\n</body>",
  ),
);
const remaining = new Set(packed);
verifyPacks(read("index.html").toString(), release, refs, (name) => {
  if (!remaining.delete(name)) throw Error("Unexpected plate: " + name);
});
if (remaining.size)
  throw Error("Missing plate: " + remaining.values().next().value);
for (const image of packed) unlinkSync("dist/" + image);
console.log(
  `Pages: ${files.length} → ${count} files, ${packed.size} images in ${layout.length} packs, largest file ${largest} bytes`,
);
