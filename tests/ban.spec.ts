import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import type { BanSource } from "../src/data";

test.use({ channel: "chrome" });
const site = "http://127.0.0.1:4173/";
const manifest = JSON.parse(readFileSync("public/data/manifest.json", "utf8"));
const sources: BanSource[] = JSON.parse(
  readFileSync("public/data/" + manifest.files.ban.path, "utf8"),
);
test.beforeEach(async ({ page }) => {
  page.on("pageerror", (error) => {
    throw error;
  });
});

test("같은 날짜에 정렬한 두 행과 각각의 표시 설정", async ({ page }) => {
  await page.goto(site + "#1921-01-15-bars");
  const face = page.locator('.ban-row [data-day="1921-01-16"]');
  const news = page.locator('.marks [data-day="1921-01-16"]');
  await expect(face).toHaveAccessibleName(/\(2건\)$/);
  await expect(face.locator(".ban-face")).toHaveCSS(
    "background-image",
    /CNTS-00094117692.webp/,
  );
  await expect(face.locator(".ban-face")).toHaveCSS("border-radius", "50%");
  const a = (await face.boundingBox())!,
    b = (await news.boundingBox())!;
  expect([a.width, a.height]).toEqual([b.width, b.height]);
  expect(a.y + a.height).toBeLessThan(b.y);
  expect(Math.abs(a.x + a.width / 2 - b.x - b.width / 2)).toBeLessThan(1);
  await face.click();
  const dialog = page.getByRole("dialog", { name: "미두왕 반복창" });
  await expect(dialog.locator(".ban-source[open]")).toHaveCount(2);
  await expect(dialog.locator(".ban-modern").first()).toContainText(
    "본명은 반복창",
  );
  await expect(dialog.locator(".ban-links a").first()).toHaveAttribute(
    "href",
    /CNTS-00094117691$/,
  );
  await dialog.getByRole("checkbox").uncheck();
  await page.keyboard.press("Escape");
  await expect(face).toHaveCount(0);
  await news.click();
  await expect(page.locator(".event-list")).toContainText("26세 청년");
  await page.keyboard.press("Escape");
  await page.locator(".ban-open").click();
  await dialog.getByRole("checkbox").check();
  await page.keyboard.press("Escape");
  await page.locator(".event-switch").click();
  await expect(face).toBeVisible();
  await expect(news).toHaveCount(0);
  await expect(page.locator(".step")).toContainText("1921.01.15");
});

test("자료 전체의 출처, 조사 노트, 마지막 시세 이후의 부고", async ({
  page,
}) => {
  await page.goto(site);
  await page.locator(".ban-open").click();
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await button("전체 96").click();
  const links = page.locator(".ban-links a:first-child");
  expect(
    await links.evaluateAll((a) => a.map((el) => el.getAttribute("href"))),
  ).toEqual(sources.map((s) => s.url));
  await expect(page.locator(".ban-modern")).toHaveCount(59);
  await page.getByLabel("미두왕 자료 검색").fill("김복텬");
  await expect(page.locator(".ban-source em").first()).toHaveText("가명 후보");
  await button("조사 노트").click();
  await button("조간 4면").click();
  await expect(page.locator(".ban-modern")).toContainText("지난 13일");
  await button("1939.10 차트").click();
  await expect(page.locator(".step")).toContainText("1939.10.02");
  await expect(page.locator(".quote")).toContainText("35.90");
  await expect(page.locator(".ban-row button")).toHaveCount(2);
  await page.locator('.ban-row [data-day="1939-10-23"]').click();
  await expect(page.locator(".ban-modern")).toContainText("지난 18일");
  await page.keyboard.press("Escape");
  await button("리플레이").click();
  await expect(page.locator(".ban-row")).toHaveCount(0);
  await page.locator(".ban-open").click();
  await expect(page.locator("dialog")).not.toContainText("1939.10.17");
  await expect(button("조사 노트")).toHaveCount(0);
});

test("작은 화면에서 28개 발행일 전체와 확대·축소 후의 묶음", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 740 });
  await page.goto(site);
  await page.getByRole("button", { name: "D · 일봉" }).click();
  const picker = page.getByLabel("차트 조회 기간");
  await expect(picker).toHaveValue("1919-12");
  const direct = sources.filter((s) => s.timeline);
  const months = [...new Set(direct.map((s) => s.date.slice(0, 7)))];
  for (const m of months) {
    if (!(await picker.locator('option[value="' + m + '"]').count()))
      await page.getByRole("button", { name: "경성일보 · 전장" }).click();
    await picker.selectOption(m);
    const expected = direct
      .filter((s) => s.date.startsWith(m))
      .map((s) => s.date);
    await expect
      .poll(() =>
        page
          .locator(".ban-row button")
          .evaluateAll((els) =>
            els.flatMap((el) => el.title.match(/\d{4}-\d{2}-\d{2}/g) ?? []),
          ),
      )
      .toEqual(expected);
  }
  await page.getByRole("button", { name: "매일신보 · 조선신문" }).click();
  // Sparse December has enough space for three distinct dates, including
  // the three papers on the 14th. September has two crowded dates.
  await picker.selectOption("1923-12");
  await expect(
    page.locator('.ban-row [data-day="1923-12-14"]'),
  ).toHaveAccessibleName(/\(3건\)$/);
  await expect(page.locator(".ban-row button")).toHaveCount(3);
  await picker.selectOption("1922-09");
  await page.getByRole("button", { name: "확대", exact: true }).click();
  await page.getByRole("button", { name: "전체 보기" }).click();
  await expect(page.locator(".ban-row button").first()).toHaveAccessibleName(
    /\(2건\)$/,
  );
  await page.locator(".ban-row button").first().click();
  await expect(page.locator(".ban-source[open]")).toHaveCount(2);
  await expect(page.locator(".ban-content")).toBeVisible();
  for (const el of [page.locator("body"), page.locator(".ban-content")])
    expect(await el.evaluate((e) => e.scrollWidth)).toBeLessThanOrEqual(320);
});

test("오프라인 단일 파일의 세 신문과 원지면", async ({ page, context }) => {
  await context.setOffline(true);
  await page.goto(
    pathToFileURL("artifacts/midu.html").href + "#1923-05-26-bars",
  );
  await expect(page.locator(".ban-row .ban-face")).toHaveCSS(
    "background-image",
    /data:image\/webp/,
  );
  await page.locator('.ban-row [data-day="1923-05-26"]').click();
  await expect(page.locator(".ban-modern")).toHaveCount(3);
  await page.locator(".ban-clip summary").click();
  await expect
    .poll(() =>
      page
        .locator(".ban-clip img")
        .evaluate((im: HTMLImageElement) => im.naturalWidth),
    )
    .toBeGreaterThan(0);
});
