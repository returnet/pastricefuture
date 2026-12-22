import { test, expect, type Page } from "@playwright/test";
import { pathToFileURL } from "node:url";
import { readFileSync } from "node:fs";

const site = "http://127.0.0.1:4173/";
const click = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true }).click();
test.use({ channel: "chrome" });
test.beforeEach(async ({ page }) => {
  page.on("pageerror", (e) => {
    throw e;
  });
});

test("일·주·월·연 관측값, 거래량과 날짜 복귀", async ({ page }) => {
  await page.goto(site + "#1919-12-26-bars");
  const legend = page.locator(".legend");
  await expect(legend).toContainText("시 48.28");
  await click(page, "W · 주봉");
  await expect(page.locator(".step")).toContainText("1919.12.22");
  await expect(page.locator(".bucket-info")).toContainText("관측 2일");
  await expect(legend).toContainText("시 47.54고 48.28저 47.43종 48.10");
  await expect(page.locator(".volLabel")).toContainText("373,800");
  await click(page, "M · 월봉");
  await expect(page.locator(".step")).toContainText("1919.12");
  await expect(legend).toContainText("시 50.61고 51.59저 46.23종 48.10");
  await expect(page.locator(".volLabel")).toContainText("5,536,700");
  await expect(page.locator(".halt-shade")).toBeVisible();
  await click(page, "라인 차트");
  await expect(legend).toContainText("마지막 관측가 48.10");
  await click(page, "월물 비교");
  await expect(legend).toContainText("선한 47.95");
  await click(page, "점 차트");
  await expect(page.getByLabel("월봉 점 차트")).toBeVisible();
  await click(page, "캔들 차트");
  await click(page, "Y · 연봉");
  await expect(legend).toContainText("시 34.60고 51.59저 31.76종 48.10");
  await expect(page.locator(".bucket-info")).toContainText("관측 182일");
  await expect(page.locator(".halt-shade")).toHaveCount(0);
  await page.reload();
  await expect(page.locator(".intervals [aria-pressed=true]")).toHaveText("Y");
  await click(page, "D · 일봉");
  await expect(page.locator(".step")).toContainText("1919.12.26");
});

test("발행일별 기사를 기간 단위로 열고 날짜별 지면으로 이동", async ({
  page,
}) => {
  await page.goto(site + "#1921-01-17-M-bars");
  await click(page, "1921.02 월봉 · 2건");
  await expect(page.locator(".modalhead")).toContainText(
    "1921.02 월봉 발행 기사",
  );
  await expect(page.locator("dialog time")).toHaveText([
    "1921.02.14",
    "1921.02.28",
  ]);
  await click(page, "닫기");
  await page.locator('.ban-row [data-day="1921-01-01"]').click();
  await expect(page.locator(".ban-source[open]")).toHaveCount(3);
  await click(page, "닫기");
  await click(page, "Y · 연봉");
  await click(page, "가격표");
  await expect(
    page.locator(".period-table button[aria-pressed=true]"),
  ).toContainText("192122.9537.7019.1031.24");
  await expect(page.locator(".period-table")).toContainText("1928");
  await page.locator(".bucket-sources summary").click();
  await click(page, "1921.01.15 · 일봉 보기");
  await expect(page.locator(".step")).toContainText("1921.01.15");
  await expect(page.locator(".intervals [aria-pressed=true]")).toHaveText("D");
});

test("주봉 리플레이는 공개한 기간만 표시하고 내보낸다", async ({ page }) => {
  await page.goto(site + "#1920-12-11-W-bars");
  await click(page, "리플레이");
  await click(page, "일시 정지");
  await click(page, "가격표");
  await expect(page.locator(".period-table button")).toHaveCount(1);
  await expect(page.locator(".ban-row button")).toHaveCount(0);
  const download = page.waitForEvent("download");
  await click(page, "시세 CSV 저장");
  const csv = readFileSync(await (await download).path(), "utf8");
  expect(csv.split("\r\n")).toHaveLength(2);
  await click(page, "재생 종료");
  await click(page, "M · 월봉");
  await page.getByLabel("차트 조회 기간").selectOption("1923");
  await expect(
    page.locator(".period-table button[aria-pressed=true] .dot"),
  ).toHaveText("● 28.29");
});

test("경성일보 단일값과 오프라인 월봉·연봉, 작은 화면", async ({
  page,
  context,
}) => {
  await context.setOffline(true);
  await page.setViewportSize({ width: 320, height: 780 });
  await page.goto(
    pathToFileURL("artifacts/midu.html").href + "#1939-10-02-keijo-M-bars",
  );
  await click(page, "경성일보 · 전장");
  await expect(page.locator(".legend")).toContainText("마지막 관측가 35.90");
  await page.getByLabel("차트 조회 기간").selectOption("1926");
  await click(page, "가격표");
  await page.locator(".period-table button").first().click();
  await expect(page.locator(".legend")).toContainText(
    "시 33.58고 33.58저 33.34마지막 관측가 33.34",
  );
  for (const name of ["W · 주봉", "Y · 연봉", "D · 일봉", "M · 월봉"]) {
    await click(page, name);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(320);
    await expect(page.locator(".pin")).toBeVisible();
  }
});

test("통합 및 두 신문 계열의 모든 주·월·연봉 CSV를 원자료와 대조", async ({
  page,
}) => {
  const files = JSON.parse(
    readFileSync("public/data/manifest.json", "utf8"),
  ).files;
  await page.goto(site + "#1919-12-26-bars");
  for (const source of ["quotes", "first", "merged"]) {
    if (source === "quotes") await click(page, "매일신보 · 조선신문");
    if (source === "merged") await click(page, "통합");
    if (source === "first") await click(page, "경성일보 · 전장");
    const raw: import("../src/data").Quote[] = JSON.parse(
      readFileSync("public/data/" + files[source].path, "utf8"),
    );
    for (const unit of ["W · 주봉", "M · 월봉", "Y · 연봉"]) {
      await click(page, unit);
      if (!unit.startsWith("Y"))
        await page.getByLabel("차트 조회 기간").selectOption("");
      const download = page.waitForEvent("download");
      await click(page, "시세 CSV 저장");
      const csv = readFileSync(await (await download).path(), "utf8");
      const records = csv
        .split("\r\n")
        .slice(1)
        .map((row) => row.slice(1, -1).split('","'));
      const expected: string[][] = [];
      let i = 0;
      while (i < raw.length) {
        const from = raw[i].date;
        const d = new Date(from);
        if (unit.startsWith("W"))
          d.setUTCDate(d.getUTCDate() - (d.getUTCDay() || 7) + 1);
        else d.setUTCMonth(unit.startsWith("Y") ? 0 : d.getUTCMonth(), 1);
        const start = d.toISOString().slice(0, 10);
        if (unit.startsWith("W")) d.setUTCDate(d.getUTCDate() + 7);
        else d.setUTCMonth(d.getUTCMonth() + (unit.startsWith("M") ? 1 : 12));
        const end = d.toISOString().slice(0, 10);
        const j = i;
        while (i < raw.length && raw[i].date < end) i++;
        const rows = raw.slice(j, i);
        const values = rows
          .flatMap((q) => q.reported ?? q.sections)
          .filter((v): v is number => v !== null);
        const volumes = rows.flatMap((q) =>
          q.volume === null ? [] : [q.volume],
        );
        const dot =
          rows.length === 1 &&
          (values.length === 1 ||
            values.length < 3 ||
            2 * values.length < (rows[0].reported ?? rows[0].sections).length);
        const price = (v: number) => (v / 1000).toFixed(2);
        expected.push([
          start,
          from,
          rows.at(-1)!.date,
          String(rows.length),
          ...(dot
            ? ["", "", "", ""]
            : [
                values[0],
                Math.max(...values),
                Math.min(...values),
                values.at(-1)!,
              ].map(price)),
          price(values.at(-1)!),
          volumes.length ? String(volumes.reduce((a, b) => a + b)) : "",
        ]);
      }
      expect(
        records.map((r) => [...r.slice(0, 9), r[12]]),
        source + " " + unit,
      ).toEqual(expected);
    }
  }
});

test("차트 범례를 두 묶음으로 유지하고 현재 가격 행과 거래량을 읽을 수 있다", async ({
  page,
}) => {
  await page.goto(site + "#1919-12-26");
  const current = page.locator('.reading [aria-current="true"]');
  await expect(current).toContainText("제5절");
  await expect(current).toContainText("48.10원");
  await click(page, "월물 비교");
  await expect(current).toContainText("선한");
  await expect(current).toContainText("47.95원");
  await click(page, "캔들 차트");
  await expect(current).toContainText("제5절");
  await expect(current).toContainText("48.10원");
  await page.setViewportSize({ width: 320, height: 795 });
  const volume = page.locator(".volLabel");
  await expect(volume).toBeVisible();
  const volumeTop = (await volume.boundingBox())!.y;
  const lastMarker = await page
    .locator(".marks button:visible")
    .evaluateAll((buttons) =>
      Math.max(...buttons.map((b) => b.getBoundingClientRect().bottom)),
    );
  expect(lastMarker).toBeLessThan(volumeTop);
  await click(page, "Y · 연봉");
  const keys = page.locator(".eventkey .key-group");
  await expect(keys).toHaveCount(2);
  await expect(keys.first()).toHaveText(/미두·쌀.*경제.*미두왕/);
  await expect(keys.last()).toHaveText(/독립운동.*사회·생활/);
  for (const width of [320, 390, 820, 1280]) {
    await page.setViewportSize({ width, height: 845 });
    const layout = await keys.evaluateAll((groups) =>
      groups.map((group) => {
        const box = group.getBoundingClientRect();
        return { height: box.height, right: box.right, top: box.top };
      }),
    );
    expect(layout.every((g) => g.height <= 21 && g.right <= width)).toBe(true);
    if (width === 320) expect(layout[1].top).toBeGreaterThan(layout[0].top);
    if (width === 1280) expect(layout[1].top).toBe(layout[0].top);
  }
});

test("연도 기준이 바뀌는 선과 캔들은 같은 관측가로 끝난다", async ({
  page,
}) => {
  await page.goto(site + "#1923-12-04-Y");
  await click(page, "매일신보 · 조선신문");
  await expect(page.locator(".change-key")).toHaveText("기준 변경");
  await expect(page.locator(".legend")).toContainText("마지막 관측가 28.29원");
  const file = JSON.parse(readFileSync("public/data/manifest.json", "utf8"))
    .files.quotes.path;
  const data: import("../src/data").Quote[] = JSON.parse(
    readFileSync("public/data/" + file, "utf8"),
  );
  const years = new Map<string, string>();
  for (const row of data) {
    const values = (row.reported ?? row.sections).filter(
      (v): v is number => v !== null,
    );
    years.set(row.date.slice(0, 4), (values.at(-1)! / 1000).toFixed(2));
  }
  await click(page, "가격표");
  const table = page.locator(".period-table button");
  await expect(table).toHaveCount(years.size);
  const compare = async () =>
    expect(
      await table.evaluateAll((els) =>
        els.map((el) => [
          el.firstElementChild!.textContent,
          el.lastElementChild!.textContent,
        ]),
      ),
    ).toEqual(Array.from(years));
  await compare();
  await click(page, "캔들 차트");
  await expect(page.locator(".legend")).toContainText("마지막 관측가 28.29");
  await compare();
  await click(page, "점 차트");
  await compare();
  await click(page, "라인 차트");
  await click(page, "월물 비교");
  await expect(page.locator(".change-key")).toHaveCount(0);
  await expect(page.locator(".legend")).toContainText("선한 —");
  await expect(page.getByRole("button", { name: "월물 비교" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await page.reload();
  await expect(
    page.getByRole("button", { name: "통합", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".intervals [aria-pressed=true]")).toHaveText("Y");
  await click(page, "캔들 차트");
  await expect(page.locator(".quote strong")).toHaveText("28.29");
});

test("경성일보 5/10절은 부분 캔들, 4/10절은 점으로 남기고 CSV에도 원래 빈칸을 지킨다", async ({
  page,
}) => {
  await page.goto(site + "#1926-02-18-keijo-bars");
  await click(page, "경성일보 · 전장");
  await expect(page.locator(".legend")).toContainText(
    "첫 33.44고 33.54저 33.44끝 33.48",
  );
  await expect(page.locator(".partial-key")).toContainText(
    "부분 5/10절 · 제1~8절",
  );
  await expect(page.locator(".footnote")).toContainText("1·2·6·7·8절");
  const save = page.waitForEvent("download");
  await click(page, "시세 CSV 저장");
  const text = readFileSync(await (await save).path(), "utf8");
  const row = text
    .split("\r\n")
    .find((line) => line.startsWith('"1926-02-18"'))!;
  expect(row).toContain(
    '"33.44","33.49","","","","33.54","33.49","33.48","","","33.44","33.54","33.44","33.48"',
  );
  expect(row).toContain('"부분 캔들","1 2 6 7 8"');
  await click(page, "라인 차트");
  await expect(page.locator(".quote strong")).toHaveText("33.48");
  await click(page, "캔들 차트");
  await page.getByLabel("차트 조회 기간").selectOption("1926-03");
  await click(page, "가격표");
  await page.getByRole("button", { name: /^03.01 / }).click();
  await expect(page.locator(".legend")).toContainText("제10절 33.40원");
  await expect(
    page.locator('.gridtable [aria-pressed="true"] .dot'),
  ).toBeVisible();
});

test("첫 절이 빠져도 확인한 3/5절의 양 끝과 범위만 그린다", async ({
  page,
}) => {
  await page.goto(site + "#1918-12-02-bars");
  await expect(page.locator(".legend")).toContainText(
    "첫 29.01고 29.87저 29.01끝 29.86",
  );
  await expect(page.locator(".partial-key")).toContainText(
    "부분 3/5절 · 제3~5절",
  );
  await expect(page.locator(".reading")).toContainText("제1절판독 보류");
  await click(page, "가격표");
  await expect(
    page.locator('.gridtable [aria-pressed="true"]'),
  ).toHaveAttribute("data-partial", "true");
  await click(page, "라인 차트");
  await expect(page.locator(".quote strong")).toHaveText("29.86");
});

test("부분 판독 캔들은 상승과 하락 모두 연하게 채우고 완전 판독 색은 유지한다", async ({
  page,
}) => {
  await page.goto(site + "#1924-05-08-bars");
  await expect(page.locator(".partial-key")).toContainText("부분 9/10절");
  await expect(page.locator(".partial-swatches i")).toHaveCount(2);
  // The May issue has both directions with 10/10 and 5–9/10 sections.
  // Count interior pixels rather than sampling the border or wick.
  await expect
    .poll(() =>
      page.locator(".plot canvas").evaluateAll((elements) => {
        const palette = [0xdfa69c, 0xa4bad9, 0xb7372a, 0x3164ad];
        const counts = [0, 0, 0, 0];
        for (const el of elements as HTMLCanvasElement[]) {
          const ctx = el.getContext("2d");
          if (!ctx || !el.width || !el.height) continue;
          const pixels = ctx.getImageData(0, 0, el.width, el.height).data;
          for (let i = 0; i < pixels.length; i += 4) {
            const index = palette.indexOf(
              (pixels[i] << 16) | (pixels[i + 1] << 8) | pixels[i + 2],
            );
            if (index >= 0 && pixels[i + 3] === 255) counts[index]++;
          }
        }
        return Math.min(...counts);
      }),
    )
    .toBeGreaterThan(100);
  await expect(page.locator(".quote strong")).toHaveText("31.40");
});

test("전장 고가가 저가보다 낮으면 고가는 비우고 세 값으로 부분 캔들을 표시한다", async ({
  page,
}) => {
  await page.goto(site + "#1921-09-01-merged-bars");
  await expect(page.locator(".legend.bars")).toContainText("관측 최고 29.75");
  await expect(page.locator(".legend.bars")).toContainText("3/4 · 고가 보류");
  await expect(page.locator(".reading")).toContainText("저가와 모순 · 보류");
  await expect(page.locator(".reading")).not.toContainText("30.15원");
});
