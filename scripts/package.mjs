// Build both editions from the same validated Vite output.
import {
  closeSync,
  mkdirSync,
  mkdtempSync,
  openSync,
  renameSync,
  rmSync,
  statSync,
  writeFileSync,
} from "node:fs";
import { resolve } from "node:path";
import { execFileSync } from "node:child_process";
import {
  fileLimit,
  hash,
  packLimit,
  packName,
  plates,
  read,
  tag,
  siteFiles,
} from "./plates.mjs";

const dest = resolve("artifacts");

const { files, largest } = siteFiles();
if (files.length > fileLimit) throw Error("Pages dashboard file limit");

const mime = {
  webp: "image/webp",
  svg: "image/svg+xml",
  json: "application/json",
  wasm: "application/wasm",
};
const dataUrl = (name, data) =>
  "data:" + mime[name.split(".").at(-1)] + ";base64," + data.toString("base64");
const refs = plates().flatMap((feed) =>
  feed.flatMap((row) => row.proof ?? [row]),
);
const images = new Map(refs.map((r) => [r.image, r.imageSha]));
const index = read("index.html").toString();
const from = index.indexOf(tag);
const to = index.indexOf("</script>", from);
if (from < 0 || to < 0)
  throw Error("Missing plate index. Run npm run build first.");
const layout = JSON.parse(index.slice(from + tag.length, to));
// Offline keeps individual resources. Verify every offset against the canonical
// WebP hash and strip the Pages-only index before embedding the original paths.
function writeAsset(fd, name, data) {
  if (images.has(name) && hash(data) !== images.get(name)) throw Error(name);
  images.delete(name);
  writeFileSync(
    fd,
    '<script type="application/octet-stream" id="asset:' +
      encodeURI("/" + name) +
      '">' +
      dataUrl(name, data) +
      "</script>\n",
  );
}
for (const [id, source] of Object.entries(
  JSON.parse(read("clippings/sources.json")),
))
  images.set("clippings/" + id + ".webp", source.imageSha);

// A single string containing all clippings would exceed V8's string limit
// as the collection grows. Write each non-executable resource independently.
const escapeScript = (text) => text.replace(/<\/script/gi, "<\\/script");
const html = (index.slice(0, from) + index.slice(to + "</script>".length))
  .replace("/seal.svg", dataUrl("seal.svg", read("seal.svg")))
  .replace(
    /<script type="module" crossorigin src="\/(assets\/[^"]+\.js)"><\/script>/,
    (_, p) =>
      '<!--resources--><script type="module">' +
      escapeScript(read(p).toString()) +
      "</script>",
  )
  .replace(
    /<link rel="stylesheet" crossorigin href="\/(assets\/[^"]+\.css)">/,
    (_, p) => "<style>" + read(p) + "</style>",
  )
  .replace(
    "</body>",
    () =>
      '<script type="text/plain" id="licenses">' +
      escapeScript(
        read("NOTICE.txt") + "\n" + read("lightweight-charts-LICENSE.txt"),
      ) +
      "</script></body>",
  );
const parts = html.split("<!--resources-->");
if (parts.length !== 2 || !html.includes("<style>"))
  throw Error("bundle failed");

mkdirSync(dest, { recursive: true });
const temp = mkdtempSync(dest + "/.package-");
try {
  const fd = openSync(temp + "/midu.html", "w");
  try {
    writeFileSync(fd, parts[0]);
    for (const name of files) {
      if (!mime[name.split(".").at(-1)]) continue;
      writeAsset(fd, name, read(name));
    }
    for (const [start, key, ...lengths] of layout) {
      const pack = read(packName(key));
      if (pack.length > packLimit || hash(pack).slice(0, 24) !== key)
        throw Error(packName(key));
      let offset = 0;
      for (const [i, length] of lengths.entries()) {
        const { image } = refs[start + i];
        if (!images.has(image)) throw Error("Duplicate plate: " + image);
        writeAsset(fd, image, pack.subarray(offset, offset + length));
        offset += length;
      }
      if (offset !== pack.length) throw Error("Invalid pack length: " + key);
    }
    if (images.size) throw Error("Missing image " + images.keys().next().value);
    writeFileSync(fd, parts[1]);
  } finally {
    closeSync(fd);
  }
  execFileSync("zip", ["-q", "-r", temp + "/midu-pages.zip", "."], {
    cwd: "dist",
  });
  for (const file of ["midu.html", "midu-pages.zip"])
    renameSync(temp + "/" + file, dest + "/" + file);
} finally {
  rmSync(temp, { recursive: true, force: true });
}
console.log(
  files.length,
  "Pages files, largest",
  largest,
  "bytes, single HTML",
  statSync(dest + "/midu.html").size,
);
