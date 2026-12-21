import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
test.use({ channel: "chrome" });
test.beforeEach(async ({ page }) => {
  page.on("pageerror", (e) => {
    throw e;
  });
  await page.goto("http://127.0.0.1:4173/");
  await expect(page.locator("h1")).toHaveText("인천 미두");
});
test("가격점, 5절 캔들 및 저장", async ({ page }) => {
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await click("캔들 차트");
  await expect(page.getByText("시 48.28")).toBeVisible();
  await click("가격표");
  await expect(page.locator(".dot")).toHaveCount(2);
  await click("12.03 ● 5절 50.71");
  await click("근거 지면");
  await expect(page.locator(".reading")).toContainText("판독 보류");
  await expect(page.locator(".paper")).toContainText("1919.12.04");
  await click("지면 확대");
  await expect(page.locator("dialog img")).toBeVisible();
  await click("닫기");
  const save = page.waitForEvent("download");
  await click("시세 CSV 저장");
  const text = readFileSync(await (await save).path(), "utf8");
  expect(text.split("\r\n")).toHaveLength(19);
  expect(text.split("\r\n")[3]).toContain('"","","","","5","50.71"');
  await click("라인 차트");
  await expect(page.locator(".quote")).toContainText("50.86");
});
test("리플레이 발행일 격리 및 차트 제어", async ({ page }) => {
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await click("이동평균");
  await click("점 차트");
  await click("거래량");
  await click("확대");
  await click("전체 보기");
  await click("리플레이");
  await click("일시 정지");
  await expect(page.locator(".quote")).toContainText("50.78");
  await expect(page.locator(".timebar")).toContainText("1919.12.02");
  await click("가격표");
  await expect(page.locator(".gridtable button")).toHaveCount(1);
  await click("재생 종료");
  await expect(page.locator(".gridtable button")).toHaveCount(18);
});
test("기사와 지면 왕복", async ({ page }) => {
  await page.getByText("기사 색인", { exact: true }).click();
  await page.getByRole("textbox").fill("1919-12-20");
  await expect(page.locator(".result")).toHaveCount(1);
  await page.getByRole("button", { name: "차트", exact: true }).click();
  await expect(page.locator(".step")).toContainText("1919.12.19");
  await expect(page.locator(".notes")).toContainText("1919.12.18");
  await expect(page.locator(".source")).toHaveAttribute(
    "href",
    /CNTS-00094086481$/,
  );
});
test("휴대폰 화면과 작은 화면", async ({ page }) => {
  for (const width of [390, 320]) {
    await page.setViewportSize({ width, height: 844 });
    await expect(page.locator(".pin")).toBeVisible();
    expect(
      await page.evaluate(() => document.body.scrollWidth),
    ).toBeLessThanOrEqual(width);
    await page.getByRole("button", { name: "캔들 차트" }).click();
    await expect(page.getByText("시 48.28")).toBeVisible();
  }
});
test("손상된 데이터는 표시하지 않는다", async ({ page }) => {
  await page.route("**/quotes.*.json", (r) => r.fulfill({ body: "[]" }));
  await page.reload();
  await expect(page.getByText(/무결성 검사 실패/)).toBeVisible();
});

test("단일 HTML 오프라인 실행", async ({ page, context }) => {
  const { pathToFileURL } = await import("node:url");
  await context.setOffline(true);
  await page.goto(pathToFileURL("artifacts/midu.html").href);
  await expect(page.locator("h1")).toHaveText("인천 미두");
  await page.getByRole("button", { name: "캔들 차트" }).click();
  await expect(page.getByText("시 48.28")).toBeVisible();
  await expect
    .poll(() =>
      page
        .locator(".scan img")
        .evaluate((image: HTMLImageElement) => image.naturalWidth),
    )
    .toBe(615);
});
