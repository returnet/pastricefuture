import { chromium } from "@playwright/test";
import { pathToFileURL, fileURLToPath } from "node:url";
import { writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { execFileSync } from "node:child_process";
const root = fileURLToPath(new URL("..", import.meta.url));
process.chdir(root);
const python = process.env.PAPER_PYTHON || ".cache/paper/env/bin/python";
const b = await chromium.launch({ channel: "chrome" });
try {
  const p = await b.newPage({
    viewport: { width: 1100, height: 1330 },
    deviceScaleFactor: 2.5,
  });
  const go = async (file) => {
    await p.goto(pathToFileURL(resolve(file)).href);
    await p.evaluate(() => document.fonts.ready);
  };
  execFileSync(python, ["paper/figures.py"]);
  for (const id of [
    "heads",
    "coverage",
    "medians",
    "sections",
    "september",
    "ban",
    "halt",
  ]) {
    await go(".cache/paper/" + id + ".html");
    await p.locator("svg").screenshot({ path: "paper/figures/" + id + ".png" });
  }
  execFileSync(python, ["paper/layout.py"], { stdio: "inherit" });
  await go("output/pdf/incheon-midu.html");
  await p.emulateMedia({ media: "print" });
  const dims = await p.evaluate(() =>
    [...document.querySelectorAll(".page")].map((s, i) => {
      const r = s.querySelector(".content"),
        h = s.querySelector("footer").getBoundingClientRect().y;
      const remain = () => h - r.getBoundingClientRect().bottom;
      let size = parseFloat(getComputedStyle(r).fontSize) * 0.75;
      const initial = Math.round(remain());
      while (remain() < 25 && size > 9) {
        size -= 0.1;
        r.style.fontSize = size + "pt";
      }
      return [i + 1, initial, Math.round(size * 10) / 10, Math.round(remain())];
    }),
  );
  console.log(dims.map((d) => d.join("/")).join(" "));
  if (dims.some((d) => d[3] < 12)) throw Error("Insufficient bottom margin");
  writeFileSync("output/pdf/incheon-midu.html", await p.content());
  await p.pdf({
    path: "output/pdf/incheon-midu.pdf",
    printBackground: true,
    preferCSSPageSize: true,
    tagged: true,
    outline: true,
  });
  execFileSync(python, ["paper/metadata.py"]);
} finally {
  await b.close();
}
