// The PDF and its replication kit still use public/data. Only the chart
// replaces the three turnover-bearing feeds and adds one evidence sheet.
import { copyFileSync, readFileSync, readdirSync, unlinkSync } from "node:fs";
import { join } from "node:path";

export function chartData() {
  const base = JSON.parse(readFileSync("public/data/manifest.json"));
  const current = JSON.parse(readFileSync("chart-data/manifest.json"));
  const feeds = ["quotes", "first", "merged"];
  const sheets = readdirSync("chart-data").filter((name) =>
    /^volume-[a-f0-9]{16}\.webp$/.test(name),
  );
  if (sheets.length !== 1) throw Error("Expected one additional volume sheet");
  const names = ["manifest.json", ...sheets];
  for (const key of feeds) {
    for (const manifest of [base, current]) {
      const { path, sha256 } = manifest.files[key];
      if (
        !/^[a-f0-9]{64}$/.test(sha256) ||
        path !== key + "." + sha256.slice(0, 16) + ".json"
      )
        throw Error("Invalid feed path " + path);
    }
    names.push(current.files[key].path);
  }
  const files = new Map(names.map((n) => ["/data/" + n, "chart-data/" + n]));
  return {
    name: "chart-data",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const path = files.get(req.url.split("?")[0]);
        if (!path) return next();
        res.setHeader(
          "Content-Type",
          path.endsWith(".webp") ? "image/webp" : "application/json",
        );
        res.end(readFileSync(path));
      });
    },
    writeBundle({ dir }) {
      const target = join(dir, "data");
      for (const key of feeds) unlinkSync(join(target, base.files[key].path));
      for (const name of names)
        copyFileSync("chart-data/" + name, join(target, name));
    },
  };
}
