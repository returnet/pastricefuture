import { expect, test, type Locator, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import type { Quote, ContractDate } from "../src/data";

const site = "http://127.0.0.1:4173/";
const manifest = JSON.parse(readFileSync("chart-data/manifest.json", "utf8"));
const data = (key: string) =>
  JSON.parse(
    readFileSync(
      (key === "contracts" ? "public/data/" : "chart-data/") +
        manifest.files[key].path,
      "utf8",
    ),
  );
const quotes: Quote[] = data("quotes");
const first: Quote[] = data("first");
const contracts: ContractDate[] = data("contracts");
const btn = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });
const packs = /\/assets\/plates-[0-9a-f]{24}\.bin$/;

async function matches(img: Locator, hash: string) {
  await expect
    .poll(() =>
      img.evaluate(async (el: HTMLImageElement) => {
        if (!el.naturalWidth) return "";
        const data = await (await fetch(el.currentSrc)).arrayBuffer();
        return Array.from(
          new Uint8Array(await crypto.subtle.digest("SHA-256", data)),
          (n) => n.toString(16).padStart(2, "0"),
        ).join("");
      }),
    )
    .toBe(hash);
}

test.use({ channel: "chrome" });
test.beforeEach(async ({ page }) => {
  page.on("pageerror", (error) => {
    throw error;
  });
});

test("첫 화면 원본 유지, 월 안에서 이동·확대 시 묶음 재사용", async ({
  page,
}) => {
  const requests: string[] = [];
  page.on("request", (req) => {
    if (packs.test(req.url())) requests.push(req.url());
  });
  await page.goto(site);
  const scan = page.locator(".scan img");
  await expect(scan).toHaveAttribute("src", /CNTS-00094086917.webp$/);
  expect(requests).toHaveLength(0);
  await btn(page, "D · 일봉").click();
  const month = quotes.filter((q) => q.date.startsWith("1919-12")).reverse();
  for (const row of month.slice(1)) {
    await page.keyboard.press("ArrowLeft");
    await expect(scan).toHaveAttribute("alt", row.date + " 가격표 원문");
    await matches(scan, row.imageSha);
  }
  expect(requests.length).toBeGreaterThan(0);
  expect(requests.length).toBeLessThanOrEqual(6);
  const count = requests.length;
  await btn(page, "지면 확대").click();
  await matches(page.locator("dialog img"), month.at(-1)!.imageSha);
  await btn(page, "닫기").click();
  await page.keyboard.press("ArrowRight");
  await matches(scan, month.at(-2)!.imageSha);
  expect(requests).toHaveLength(count);
});

test("경성일보와 계약별 발췌는 원본과 일치하고 닫힌 기록은 받지 않는다", async ({
  page,
}) => {
  const urls: string[] = [];
  page.on("request", (req) => {
    if (packs.test(req.url())) urls.push(req.url());
  });
  const date = "1927-03-01";
  await page.goto(site + "#" + date + "-keijo");
  await matches(
    page.locator(".scan img"),
    first.find((r) => r.date === date)!.imageSha,
  );
  expect(urls).toHaveLength(1);
  await btn(page, "만기·전환").click();
  await page.getByLabel("만기·전환 연도").selectOption("1927");
  await page.getByLabel("예상일 포함").uncheck();
  const details = page.locator(".contract-body details");
  const record = details.filter({ hasText: "1927.03.01" });
  await expect(record).not.toHaveAttribute("open", "");
  await matches(
    details.first().locator("img").first(),
    contracts.find((r) => r.date === "1927-02-01")!.proof[0].imageSha,
  );
  const before = urls.length;
  await record.locator("summary").click();
  const expected = contracts.find((r) => r.date === date)!.proof;
  for (const [i, proof] of expected.entries())
    await matches(record.locator("img").nth(i), proof.imageSha);
  expect(urls.length).toBeLessThanOrEqual(before + 1);
  expect(urls.length).toBeLessThanOrEqual(4);
  expect(new Set(urls).size).toBe(urls.length);
});

test("손상된 전체 응답을 캐시에 넣지 않고 한 번 다시 받는다", async ({
  page,
}) => {
  let count = 0;
  await page.route(packs, (route) => {
    expect(route.request().headers().range).toBeUndefined();
    count++;
    return count === 1
      ? route.fulfill({ status: 200, body: "broken" })
      : route.continue();
  });
  await page.goto(site + "#1919-12-01");
  await matches(
    page.locator(".scan img"),
    quotes.find((r) => r.date === "1919-12-01")!.imageSha,
  );
  expect(count).toBe(2);
});

test("시세와 다른 릴리스의 지면 색인은 표시하지 않는다", async ({ page }) => {
  await page.route(site, async (route) => {
    const response = await route.fetch();
    const html = (await response.text()).replace(
      '"release":"' + manifest.releaseId + '"',
      '"release":"stale"',
    );
    await route.fulfill({ response, body: html });
  });
  await page.goto(site);
  await expect(page.locator(".loading")).toContainText(
    "지면 색인의 버전이 다릅니다",
  );
  await expect(page.locator(".scan img")).toHaveCount(0);
});

test("묶음 자체가 정상이어도 다른 날짜의 가격표는 표시하지 않는다", async ({
  page,
}) => {
  const date = "1919-12-01";
  const index = quotes.findIndex((q) => q.date === date);
  await page.route(site, async (route) => {
    const response = await route.fetch();
    const html = (await response.text()).replace(
      /(<script type="application\/json" id="plate-index">)(.*?)(<\/script>)/,
      (_, open, raw, close) => {
        const plan = JSON.parse(raw);
        const pack = plan.packs.find(([start]: [number]) => start === index);
        // Offset the index by one. The file and image are both valid,
        // but this would assign the next session's WebP to December 1.
        pack[0]--;
        return open + JSON.stringify(plan) + close;
      },
    );
    await route.fulfill({ response, body: html });
  });
  await page.goto(site + "#" + date);
  await expect(page.locator(".step")).toContainText("1919.12.01");
  await expect(page.locator(".scan [role=alert]")).toContainText(
    "지면을 불러오지 못했습니다",
  );
  await expect(page.locator(".scan img")).toHaveCount(0);
});

test("Research 하위 경로에서 JS·WASM·가격표와 지면 묶음 로드", async ({
  page,
}) => {
  const prefix = "/research/pastricefuture/";
  const requested: string[] = [];
  await page.route(site + "**", async (route) => {
    const url = new URL(route.request().url());
    requested.push(url.pathname);
    if (!url.pathname.startsWith(prefix)) return route.abort();
    const response = await route.fetch({
      url: new URL(url.pathname.slice(prefix.length), site).href,
    });
    await route.fulfill({ response });
  });
  const target = new URL(prefix, site).href;
  await page.goto(target);
  await expect(page.locator("header .paper-link")).toHaveJSProperty(
    "href",
    target + "incheon-midu.pdf",
  );
  await btn(page, "D · 일봉").click();
  await expect(page.locator(".quote strong")).toHaveText("48.10");
  await expect(page.locator(".scan img")).toHaveJSProperty("naturalWidth", 615);
  await page.keyboard.press("ArrowLeft");
  await matches(
    page.locator(".scan img"),
    quotes.find((r) => r.date === "1919-12-24")!.imageSha,
  );
  expect(requested.every((path) => path.startsWith(prefix))).toBeTruthy();
  for (const suffix of [
    ".js",
    ".css",
    ".wasm",
    "manifest.json",
    ".webp",
    ".bin",
  ])
    expect(requested.some((path) => path.endsWith(suffix))).toBeTruthy();
});

test("스크립트를 끈 첫 응답에도 설명·인용 정보·배포 데이터 링크가 있다", async ({
  browser,
}) => {
  const page = await browser.newPage({ javaScriptEnabled: false });
  try {
    await page.goto(site);
    const url = "https://www.afire.work/research/pastricefuture/";
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute(
      "href",
      url,
    );
    await expect(page.locator('meta[property="og:url"]')).toHaveAttribute(
      "content",
      url,
    );
    for (const tag of ['property="og:image"', 'name="twitter:image"'])
      await expect(page.locator(`meta[${tag}]`)).toHaveAttribute(
        "content",
        url + "midu-chart.jpg",
      );
    await expect(page.locator(".research-note")).toContainText(
      "1918.09.07 – 1939.10.02",
    );
    const graph = JSON.parse(
      (await page.locator('script[type="application/ld+json"]').textContent())!,
    );
    const dataset = graph["@graph"].find(
      (item: { "@type": string }) => item["@type"] === "Dataset",
    );
    expect(dataset.version).toBe(manifest.releaseId);
    expect(dataset.temporalCoverage).toBe("1918-09-07/1939-10-02");
    expect(
      dataset.distribution.map(
        (item: { contentUrl: string }) => item.contentUrl,
      ),
    ).toEqual(
      ["merged", "quotes", "first"].map(
        (name) => url + "data/" + manifest.files[name].path,
      ),
    );
  } finally {
    await page.close();
  }
});

test("근거 지면의 출처 요약과 라이선스 팝업이 같은 이용 조건을 안내한다", async ({
  page,
}) => {
  await page.goto(site);
  const credit = page.locator(".proof .source-credit");
  await expect(credit).toBeVisible();
  await expect(
    credit.getByRole("link", { name: "이미지 출처: 국립중앙도서관" }),
  ).toHaveAttribute("href", "https://www.nl.go.kr/newspaper/introduce.do");
  await expect(
    credit.getByRole("link", { name: /기사 메타데이터.*공공누리 제1유형/ }),
  ).toHaveAttribute("href", "https://www.nl.go.kr/newspaper/dataset.do");
  const text = "데이터 활용은 각 원출처의 이용 정책을 따릅니다.";
  await expect(credit).toContainText(text);
  await expect(btn(page, "미두 읽기")).toHaveCount(0);
  await expect(page.locator(".source-policy")).not.toBeVisible();
  const before = page.url();
  await btn(page, "라이선스").click();
  const dialog = page.getByRole("dialog", { name: "출처 및 라이선스" });
  await expect(dialog.locator(".source-policy")).toBeVisible();
  await expect(dialog.locator(".source-policy a")).toHaveCount(4);
  await expect(dialog.locator("footer")).toContainText(
    "TradingView Lightweight Charts",
  );
  await expect(page.locator(".source-policy")).toContainText(text);
  await page.keyboard.press("Escape");
  await expect(dialog).not.toBeVisible();
  await expect(page).toHaveURL(before);
  await btn(page, "라이선스").click();
  await expect(dialog).toContainText(text);
  await btn(page, "닫기").click();
  await btn(page, "기사 색인").click();
  await expect(page.locator(".archive .source-credit")).toContainText(
    "공공누리 제1유형",
  );
});

test("조선신문 발행일과 경성일보 비교점의 거래일·가격을 분리한다", async ({
  page,
}) => {
  await page.goto(site + "#1927-05-31-bars");
  await btn(page, "매일신보 · 조선신문").click();
  const key = page.locator(".opening-key");
  const dots = first.filter((q) => q.date.startsWith("1927-06"));
  await expect(key).toContainText(dots.length + "점");
  await expect(page.locator(".legend")).toContainText(
    "시 34.79고 34.79저 34.64종 34.67",
  );
  await matches(
    page.locator(".scan img"),
    quotes.find((r) => r.date === "1927-06-01")!.imageSha,
  );
  await key.click();
  await expect(key).toHaveAttribute("aria-pressed", "false");
  await key.click();
  await expect(key).toHaveAttribute("aria-pressed", "true");
  // Inspect a painted marker, including dates with no primary quote.
  await page.evaluate(() => window.scrollTo(0, 0));
  await expect(page.locator(".plot")).toBeInViewport();
  const marker = () =>
    page.locator(".plot canvas").evaluateAll((elements) => {
      for (const el of elements as HTMLCanvasElement[]) {
        const ctx = el.getContext("2d");
        if (!ctx || !el.width || !el.height) continue;
        const { data } = ctx.getImageData(0, 0, el.width, el.height);
        const box = el.getBoundingClientRect();
        let left = el.width,
          y = 0;
        for (let i = 0; i < data.length; i += 4) {
          const x = (i / 4) % el.width;
          if (
            x < left &&
            data[i] === 22 &&
            data[i + 1] === 117 &&
            data[i + 2] === 110 &&
            data[i + 3] === 255
          ) {
            left = x;
            y = Math.floor(i / 4 / el.width);
          }
        }
        if (left < el.width)
          return {
            x: box.x + (left * box.width) / el.width + 3,
            y: box.y + (y * box.height) / el.height,
          };
      }
      return null;
    });
  await expect.poll(marker).not.toBeNull();
  const point = (await marker())!;
  await page.mouse.click(point.x, point.y);
  await expect(page.locator(".eyebrow")).toContainText("경성일보 · 거래일");
  await expect(page.locator(".step")).toContainText(
    dots[0].date.replaceAll("-", "."),
  );
  await matches(page.locator(".scan img"), dots[0].imageSha);
  await expect(key).toHaveCount(0);
  await page.goto(site + "#1927-05-31-keijo-bars");
  await page.reload();
  await btn(page, "경성일보 · 전장").click();
  await expect(page.locator(".legend")).toContainText(
    "시 34.79고 34.79저 34.64종 34.67",
  );
  const download = page.waitForEvent("download");
  await btn(page, "시세 CSV 저장").click();
  const csv = readFileSync(await (await download).path(), "utf8");
  expect(csv).toContain(
    '"1927-05-31","1927-06-01","34.79","34.75","34.70","34.64"',
  );
});

test("창에 맞춰 차트가 커지고 지표와 사료는 따로 스크롤된다", async ({
  page,
}) => {
  await page.goto(site + "#1919-12-26-Y-bars");
  const plot = page.locator(".plot");
  await expect(plot).toBeVisible();
  for (const [width, height] of [
    [1920, 1080],
    [1440, 900],
    [1366, 768],
    [1280, 720],
    [1024, 768],
    [810, 720],
  ]) {
    await page.setViewportSize({ width, height });
    const layout = await page.evaluate(() => {
      const rect = (s: string) =>
        document.querySelector(s)!.getBoundingClientRect();
      return {
        size: [
          document.documentElement.scrollWidth,
          document.documentElement.scrollHeight,
        ],
        left: rect(".plot").left,
        right: rect(".desk").right,
        bottom: rect(".desk").bottom,
        plot: rect(".plot").height,
      };
    });
    expect(layout.size, JSON.stringify(layout)).toEqual([width, height]);
    expect(layout.left).toBe(0);
    expect(layout.right).toBe(width);
    expect(layout.bottom).toBeCloseTo(height, 0);
    expect(layout.plot).toBeGreaterThanOrEqual(340);
    if (width === 1920) expect(layout.plot).toBeGreaterThan(690);
  }
  await page.setViewportSize({ width: 1024, height: 768 });
  const tools = page.getByRole("region", { name: "차트 지표" });
  const paper = page.getByRole("region", { name: "근거 지면 내용" });
  const before = await plot.boundingBox();
  await tools.hover();
  await page.mouse.wheel(0, 220);
  await expect
    .poll(() => tools.evaluate((el) => el.scrollLeft))
    .toBeGreaterThan(0);
  await paper.hover();
  await page.mouse.wheel(0, 350);
  await expect
    .poll(() => paper.evaluate((el) => el.scrollTop))
    .toBeGreaterThan(0);
  await expect.poll(() => plot.boundingBox()).toEqual(before);
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
  await btn(page, "가격표").click();
  await expect(page.getByRole("region", { name: "가격표 내용" })).toBeVisible();
  await page.setViewportSize({ width: 1280, height: 520 });
  expect((await plot.boundingBox())!.height).toBeGreaterThanOrEqual(340);
});

test("작은 화면에서 라이선스 열기와 닫기가 차트 날짜를 유지한다", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 740 });
  await page.goto(site + "#1926-02-18-keijo-bars");
  await btn(page, "라이선스").click();
  const panel = page.getByRole("dialog", { name: "출처 및 라이선스" });
  await expect(panel).toContainText("이미지 출처: 국립중앙도서관");
  expect(
    await panel.evaluate((el) => el.scrollWidth <= el.clientWidth),
  ).toBeTruthy();
  await btn(page, "닫기").click();
  await expect(page.locator(".step")).toContainText("1926.02.18");
  await expect(page.locator(".legend")).toContainText("부분 5/10절");
});

test("거래량 지면을 요청할 때만 받고 거래일과 발행일을 분리", async ({
  page,
}) => {
  const sheets: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("/data/volume-")) sheets.push(r.url());
  });
  await page.goto(site + "#1928-05-31-bars");
  await btn(page, "매일신보 · 조선신문").click();
  await expect(page.locator(".volLabel")).toContainText("13,500 석");
  expect(sheets).toHaveLength(0);
  await page.locator(".volume-proof summary").click();
  const canvas = page.getByRole("img", { name: "해당 지면의 거래량 열" });
  await expect
    .poll(() =>
      canvas.evaluate(
        (c: HTMLCanvasElement) =>
          c.getContext("2d")!.getImageData(24, 50, 1, 1).data[3],
      ),
    )
    .toBe(255);
  expect(sheets).toHaveLength(1);
  await page.goto(site + "#1928-06-01-keijo-bars");
  await page.reload();
  await btn(page, "경성일보 · 전장").click();
  // 6월 2일자 경성일보의 6월 1일 거래량은 一七와 二七 판독이 갈렸다.
  await expect(page.locator(".volLabel")).toContainText("거래량 미확인");
  await page.locator(".volume-proof summary").click();
  await expect(page.locator(".volume-proof")).toContainText("거래량 판독 보류");
  const saved = page.waitForEvent("download");
  await btn(page, "시세 CSV 저장").click();
  const [head, ...rows] = readFileSync(await (await saved).path(), "utf8")
    .replace(/^\uFEFF/, "")
    .split("\r\n")
    .map((r) => r.slice(1, -1).split('","'));
  expect(
    rows.find((r) => r[0] === "1928-06-01")![head.indexOf("거래량(석)")],
  ).toBe("");
  expect(
    rows.find((r) => r[0] === "1928-06-02")![head.indexOf("거래량(석)")],
  ).toBe("30300");
  await btn(page, "M · 월봉").click();
  const days = first.filter((q) => q.date.startsWith("1928-06"));
  const volumes = days.flatMap((q) => (q.volume == null ? [] : [q.volume]));
  await expect(page.locator(".volLabel")).toContainText(
    volumes.reduce((a, b) => a + b, 0).toLocaleString("en-US") +
      " 석 · " +
      volumes.length +
      "/" +
      days.length +
      "일",
  );
});

test("통합이 기본이며 거래일과 발행일을 따라 두 원문을 전환", async ({
  page,
}) => {
  await page.goto(site);
  await expect(btn(page, "통합")).toHaveAttribute("aria-pressed", "true");
  await page.goto(site + "#1928-05-31-merged-bars");
  await page.reload();
  await expect(page.locator(".reading")).toContainText("조선신문 보완");
  await expect(page.locator(".volLabel")).toContainText("13,500 석");
  const paper = page.locator(".scan img");
  await matches(paper, first.find((q) => q.date === "1928-05-31")!.imageSha);
  await btn(page, "조선신문").click();
  await matches(paper, quotes.find((q) => q.date === "1928-06-01")!.imageSha);
  await expect(page.locator(".paper")).toContainText("1928.06.01 발행");
  await page.locator(".comparison summary").click();
  await expect(page.locator(".comparison tbody tr").nth(9)).toContainText(
    "10—27.5027.50",
  );
  await btn(page, "매일신보 · 조선신문").click();
  await expect(page).toHaveURL(/#1928-06-01-bars$/);
  await btn(page, "통합").click();
  await expect(page).toHaveURL(/#1928-05-31-bars$/);
  await btn(page, "M · 월봉").click();
  await page.reload();
  await expect(page).toHaveURL(/#1928-05-31-M-bars$/);
  await expect(page.locator(".intervals [aria-pressed=true]")).toHaveText("M");
});

test("원지면 대조로 정정한 가격점과 전장 캔들", async ({ page }) => {
  await page.goto(site + "#1927-01-21-merged-bars");
  await expect(page.locator(".quote")).toContainText("31.31");
  await expect(page.locator(".volLabel")).toContainText("미확인");
  await page.goto(site + "#1935-07-24-merged-bars");
  await page.reload();
  for (const price of ["시 29.32", "고 29.53", "저 29.32", "종 29.41"])
    await expect(page.locator(".legend.bars")).toContainText(price);
  await expect(page.locator(".volLabel")).toContainText("54,500 석");
});

test("거래량 충돌 보류와 일별 통합 CSV 원자료 전수 비교", async ({ page }) => {
  await page.goto(site + "#1926-06-23-merged-bars");
  await expect(page.locator(".volLabel")).toContainText("미확인");
  await expect(page.locator(".proof")).toContainText("불일치 · 합산 제외");
  await expect(page.locator(".volume-proof")).toHaveCount(2);
  await page.getByLabel("차트 조회 기간").selectOption("");
  const download = page.waitForEvent("download");
  await btn(page, "시세 CSV 저장").click();
  const [head, ...rows] = readFileSync(await (await download).path(), "utf8")
    .replace(/^\uFEFF/, "")
    .split("\r\n")
    .map((r) => r.slice(1, -1).split('","'));
  const merged = data("merged");
  expect(rows.length).toEqual(merged.length);
  const vol = head.indexOf("거래량(석)");
  expect(rows.map((r) => [r[1], r[vol], ...r.slice(5, 15)])).toEqual(
    merged.map((q: Quote) => [
      q.date,
      String(q.volume ?? ""),
      ...Array.from({ length: 10 }, (_, j) =>
        q.sections[j] == null ? "" : (q.sections[j]! / 1000).toFixed(2),
      ),
    ]),
  );
});

test("신문 선택은 현재 화면에서만 유지하고 모든 재접속은 통합으로 시작", async ({
  page,
  context,
}) => {
  await page.goto(site + "#1928-05-31-keijo-M-bars");
  const active = page.locator(".feeds > button[aria-pressed=true]");
  await expect(active).toHaveText("통합");
  await expect(page).toHaveURL(/#1928-05-31-M-bars$/);
  const stored = () =>
    page.evaluate(() => [
      JSON.stringify(localStorage),
      JSON.stringify(sessionStorage),
      document.cookie,
    ]);
  const cookies = await context.cookies();
  for (const paper of ["경성일보 · 전장", "매일신보 · 조선신문"]) {
    const initial = await stored();
    await btn(page, paper).click();
    expect(await stored()).toEqual(initial);
    await expect(active).toHaveText(paper);
    await btn(page, "라인 차트").click();
    await expect(active).toHaveText(paper);
    await btn(page, "캔들 차트").click();
    await expect(page).toHaveURL(/#\d{4}-\d{2}-\d{2}-M-bars$/);
    expect(await context.cookies()).toEqual(cookies);
    const fresh = await context.newPage();
    await fresh.goto(page.url());
    await expect(btn(fresh, "통합")).toHaveAttribute("aria-pressed", "true");
    await fresh.close();
    await expect(active).toHaveText(paper);
    await page.reload();
    await expect(active).toHaveText("통합");
    await expect(page.locator(".intervals [aria-pressed=true]")).toHaveText(
      "M",
    );
  }
  await btn(page, "경성일보 · 전장").click();
  await page.evaluate(() =>
    window.dispatchEvent(
      new PageTransitionEvent("pageshow", { persisted: true }),
    ),
  );
  await expect(active).toHaveText("통합");
});

test("첫 방문은 통합 주봉 캔들이며 차트 주기와 종류만 다음 방문에 복원", async ({
  page,
  context,
}) => {
  const view = async (unit: string, mode: string) => {
    await expect(btn(page, "통합")).toHaveAttribute("aria-pressed", "true");
    await expect(page.locator(".intervals [aria-pressed=true]")).toHaveText(
      unit,
    );
    await expect(btn(page, mode)).toHaveAttribute("aria-pressed", "true");
  };
  await page.goto(site);
  await view("W", "캔들 차트");
  expect(await page.evaluate(() => localStorage.length)).toBe(0);
  await btn(page, "경성일보 · 전장").click();
  await btn(page, "M · 월봉").click();
  await btn(page, "라인 차트").click();
  expect(await page.evaluate(() => ({ ...localStorage }))).toEqual({
    "midu.chart.unit": "M",
    "midu.chart.mode": "line",
  });
  expect(await page.evaluate(() => sessionStorage.length)).toBe(0);
  expect(await context.cookies()).toEqual([]);
  await page.goto("about:blank");
  await page.goto(site);
  await view("M", "라인 차트");
  await page.goto("about:blank");
  await page.goto(site + "#1939-10-02-keijo-bars");
  await view("D", "캔들 차트");
  await page.goto("about:blank");
  await page.goto(site);
  await view("M", "라인 차트");
  await btn(page, "Y · 연봉").click();
  await btn(page, "점 차트").click();
  await page.goto("about:blank");
  await page.goto(site);
  await view("Y", "점 차트");
});

test("저장소를 사용할 수 없어도 주봉 캔들과 선택 전환이 동작", async ({
  page,
}) => {
  await page.addInitScript(() =>
    Object.defineProperty(window, "localStorage", {
      get() {
        throw new DOMException("disabled", "SecurityError");
      },
    }),
  );
  await page.goto(site);
  await expect(btn(page, "W · 주봉")).toHaveAttribute("aria-pressed", "true");
  await expect(btn(page, "캔들 차트")).toHaveAttribute("aria-pressed", "true");
  await btn(page, "D · 일봉").click();
  await btn(page, "라인 차트").click();
  await expect(btn(page, "D · 일봉")).toHaveAttribute("aria-pressed", "true");
  await expect(btn(page, "라인 차트")).toHaveAttribute("aria-pressed", "true");
});

test("하단 범례에서만 미두왕과 독립운동을 열고 표식을 끈 뒤에도 다시 연다", async ({
  page,
}) => {
  await page.goto(site);
  await expect(page.locator(".feeds .ban-open, .feeds .ind-open")).toHaveCount(
    0,
  );
  for (const [label, selector] of [
    ["미두왕", ".ban-dialog"],
    ["독립운동", ".ind-dialog"],
  ]) {
    const control = page
      .locator(".eventkey")
      .getByRole("button", { name: label, exact: true });
    await expect(control).toBeVisible();
    await control.click();
    const dialog = page.locator(selector);
    await expect(dialog).toBeVisible();
    await dialog.getByRole("checkbox").uncheck();
    await page.keyboard.press("Escape");
    await expect(dialog).toHaveCount(0);
    await control.focus();
    await page.keyboard.press("Enter");
    await expect(dialog).toBeVisible();
    await dialog.getByRole("checkbox").check();
    await page.keyboard.press("Escape");
  }
});

test("거래량 재검증 후 보류한 원지면은 열람하되 통합에는 판독한 한쪽만 쓴다", async ({
  page,
}) => {
  await page.goto(site + "#1935-05-01-merged-bars");
  await expect(page.locator(".volLabel")).toContainText("44,500 석");
  const proofs = page.locator(".volume-proof");
  await expect(proofs).toHaveCount(2);
  for (const item of await proofs.all()) await item.locator("summary").click();
  await expect(
    proofs.filter({ hasText: "거래량 판독 보류" }).locator("strong"),
  ).toHaveText("—");
  await expect(proofs.filter({ hasText: "44,500" })).toHaveCount(1);
});

test("신규 거래량과 원문 열을 통합 차트에서 함께 표시", async ({ page }) => {
  await page.goto(site + "#1924-06-21-merged-bars");
  await expect(page.locator(".volLabel")).toContainText("117,000 석");
  await page.locator(".volume-proof summary").click();
  await expect(page.locator(".volume-proof strong")).toHaveText("117,000 석");
  await expect
    .poll(() =>
      page
        .locator(".volume-proof canvas")
        .evaluate(
          (canvas: HTMLCanvasElement) =>
            canvas.getContext("2d")!.getImageData(24, 50, 1, 1).data[3],
        ),
    )
    .toBe(255);
});
