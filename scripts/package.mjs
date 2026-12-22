// Build both editions from the same validated Vite output.
import {
  closeSync,
  mkdirSync,
  mkdtempSync,
  openSync,
  readFileSync,
  readdirSync,
  renameSync,
  rmSync,
  statSync,
  writeFileSync,
} from "node:fs";
import { resolve, relative } from "node:path";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";

const dest = resolve("artifacts");
const read = (name) => readFileSync("dist/" + name);
const files = readdirSync("dist", { recursive: true, withFileTypes: true })
  .filter((file) => file.isFile())
  .map((file) =>
    relative("dist", resolve(file.parentPath, file.name)).replaceAll("\\", "/"),
  );
const largest = Math.max(...files.map((name) => statSync("dist/" + name).size));
if (files.length > 20000 || largest > 25 * 1024 ** 2)
  throw Error("Pages limits");

const mime = {
  webp: "image/webp",
  svg: "image/svg+xml",
  json: "application/json",
  wasm: "application/wasm",
};
const dataUrl = (name, data) =>
  "data:" + mime[name.split(".").at(-1)] + ";base64," + data.toString("base64");
const hash = (buf) => createHash("sha256").update(buf).digest("hex");
const images = new Map();
const manifest = JSON.parse(read("data/manifest.json"));
for (const [key, { path, sha256, count, bytes }] of Object.entries(
  manifest.files,
)) {
  const data = read("data/" + path);
  if (hash(data) !== sha256 || data.length !== bytes) throw Error(path);
  const rows = JSON.parse(data);
  if (!Array.isArray(rows) || rows.length !== count) throw Error(path);
  const proofs =
    key === "contracts"
      ? rows.flatMap((r) => r.proof)
      : key === "quotes" || key === "first"
        ? rows
        : [];
  for (const { image, imageSha } of proofs) {
    if (images.has(image) && images.get(image) !== imageSha) throw Error(image);
    images.set(image, imageSha);
  }
}
for (const [id, source] of Object.entries(
  JSON.parse(read("clippings/sources.json")),
))
  images.set("clippings/" + id + ".webp", source.imageSha);

// A single string containing all clippings would exceed V8's string limit
// as the collection grows. Write each non-executable resource independently.
const escapeScript = (text) => text.replace(/<\/script/gi, "<\\/script");
const html = read("index.html")
  .toString()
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
      const data = read(name);
      if (images.has(name) && hash(data) !== images.get(name))
        throw Error(name);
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
