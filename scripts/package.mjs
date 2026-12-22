// Turn the same tested dist into a no-server edition and a Pages upload.
import {
  readFileSync,
  writeFileSync,
  readdirSync,
  mkdirSync,
  statSync,
  rmSync,
} from "node:fs";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
const dest = "artifacts";
mkdirSync(dest, { recursive: true });
const read = (name) => readFileSync("dist/" + name);
const files = readdirSync("dist", { recursive: true }).filter((n) =>
  statSync("dist/" + n).isFile(),
);
if (files.length > 20000 || files.some((n) => read(n).length > 25 * 1024 ** 2))
  throw Error("Pages limits");
const enc = {
  webp: "image/webp",
  svg: "image/svg+xml",
  json: "application/json",
  wasm: "application/wasm",
};
const offline = {};
const manifest = JSON.parse(read("data/manifest.json"));
const hash = (buf) => createHash("sha256").update(buf).digest("hex");
for (const [key, { path, sha256 }] of Object.entries(manifest.files)) {
  const data = read("data/" + path);
  if (hash(data) !== sha256) throw Error(path);
  if (key === "contracts")
    for (const row of JSON.parse(data))
      for (const proof of row.proof)
        if (hash(read(proof.image)) !== proof.imageSha)
          throw Error(proof.image);
  if (key === "quotes" || key === "first")
    for (const q of JSON.parse(data))
      if (hash(read(q.image)) !== q.imageSha) throw Error(q.id);
}
for (const [id, source] of Object.entries(
  JSON.parse(read("clippings/sources.json")),
)) {
  if (hash(read("clippings/" + id + ".webp")) !== source.imageSha)
    throw Error("Newspaper clipping mismatch " + id);
}
for (const f of files) {
  const ext = f.split(".").at(-1);
  if (enc[ext])
    offline["/" + f] =
      "data:" + enc[ext] + ";base64," + read(f).toString("base64");
}
const escapeScript = (text) => text.replace(/<\/script/gi, "<\\/script");
const html = read("index.html")
  .toString()
  .replace("/seal.svg", offline["/seal.svg"])
  .replace(
    /<script type="module" crossorigin src="\/(assets\/[^"]+\.js)"><\/script>/,
    (_, p) =>
      '<script id="embedded" type="application/json">' +
      JSON.stringify(offline) +
      '</script><script type="module">' +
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
if (!html.includes('id="embedded"') || !html.includes("<style>"))
  throw Error("bundle failed");
writeFileSync(dest + "/midu.html", html);
rmSync(dest + "/midu-pages.zip", { force: true });
execFileSync("zip", ["-q", "-r", "../" + dest + "/midu-pages.zip", "."], {
  cwd: "dist",
});
console.log(
  files.length,
  "Pages files, largest",
  Math.max(...files.map((f) => read(f).length)),
  "bytes, single HTML",
  Buffer.byteLength(html),
);
