import { expect, test, type Locator, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import type { Quote, ContractDate } from "../src/data";

const site = "http://127.0.0.1:4173/";
const manifest = JSON.parse(readFileSync("public/data/manifest.json", "utf8"));
const data = (key: string) =>
  JSON.parse(readFileSync("public/data/" + manifest.files[key].path, "utf8"));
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
  const prefix = "/research/pastricefurture/";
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
    const url = "https://www.afire.work/research/pastricefurture/";
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute(
      "href",
      url,
    );
    await expect(page.locator('meta[property="og:url"]')).toHaveAttribute(
      "content",
      url,
    );
    await expect(page.locator(".research-note")).toContainText("독립 검수 전");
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
      ["quotes", "first"].map(
        (name) => url + "data/" + manifest.files[name].path,
      ),
    );
  } finally {
    await page.close();
  }
});

test("원자료별 이용 조건과 원출처 링크를 펼치지 않아도 확인할 수 있다", async ({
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
  await expect(page.locator(".source-policy")).toBeVisible();
  await expect(page.locator(".source-policy")).toContainText(text);
  await btn(page, "기사 색인").click();
  await expect(page.locator(".archive .source-credit")).toContainText(
    "공공누리 제1유형",
  );
});

test("조선신문 발행일과 경성일보 비교점의 거래일·가격을 분리한다", async ({
  page,
}) => {
  await page.goto(site + "#1927-06-01-bars");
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
