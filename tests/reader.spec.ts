import { test, expect } from "@playwright/test";
import { pathToFileURL } from "node:url";
import { stories } from "../src/stories";
test.use({ channel: "chrome" });
const site = "http://127.0.0.1:4173/";
test.beforeEach(async ({ page }) => {
  page.on("pageerror", (error) => {
    throw error;
  });
});
test("여덟 편의 지면, 관련 차트와 다시 읽기", async ({ page }) => {
  for (const s of stories) {
    await page.goto(site + "#read-" + s.slug);
    await page.reload();
    await expect(page.locator(".story h2")).toHaveText(s.title);
    await expect
      .poll(() =>
        page
          .locator(".press img")
          .evaluate((el: HTMLImageElement) => el.naturalWidth),
      )
      .toBeGreaterThan(0);
    await page.locator(".chart-jump").click();
    await expect(
      page.getByRole("link", { name: "신문아카이브 원문 열기" }),
    ).toHaveAttribute("href", new RegExp(s.chart + "$"));
    if (s.slug === "reopening")
      await expect(page.locator(".halt-shade")).toBeVisible();
    await page.locator(".read-here").click();
    await expect(page.locator(".story h2")).toHaveText(s.title);
  }
});
test("기사에서 읽기, 신문 원본 확대와 해산식 지면 전환", async ({ page }) => {
  await page.goto(site);
  await page.getByRole("button", { name: "신문 이벤트" }).click();
  await page.getByLabel("이벤트 검색").fill("영구 폐장");
  await page.getByRole("button", { name: "관련 글 읽기" }).click();
  await expect(page.locator(".story")).toContainText("1939.11.08");
  await page.getByRole("button", { name: "해산식 보도" }).click();
  await expect(page.locator("figcaption")).toContainText("1939.11.29");
  await page.getByRole("button", { name: "신문 지면 확대" }).click();
  const dialog = page.getByRole("dialog", { name: "지면 원문" });
  await dialog.getByRole("button", { name: "원본 크기" }).click();
  await expect(dialog.getByRole("button", { name: "화면 맞춤" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).not.toBeVisible();
});
test("모바일 목차, 열 절 대조와 거래금액 계산, 한자 검색", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 780 });
  await page.goto(site + "#read-sessions");
  const picker = page.getByLabel("읽을거리 선택");
  await expect(page.locator(".step-prices b")).toHaveCount(10);
  await expect(page.locator(".step-prices b").first()).toHaveText("33.64");
  await page.getByRole("button", { name: "중한", exact: true }).click();
  await expect(page.locator(".step-prices b").first()).toHaveText("37.64");
  await picker.selectOption("receipt");
  await expect(page.locator("output strong")).toHaveText("10원");
  await page
    .getByRole("slider", { name: "한 석당 가격 차이(전)" })
    .press("End");
  await expect(page.locator("output strong")).toHaveText("1,000원");
  await picker.selectOption("words");
  await page.getByLabel("용어 검색").fill("不出來");
  await expect(page.locator(".wordbook dt")).toHaveCount(1);
  await expect(page.locator(".wordbook dt")).toContainText("거래 불성립");
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
    .toBe(360);
});
test("단일 HTML에서 네트워크 없이 기사를 읽는다", async ({ page, context }) => {
  await context.setOffline(true);
  await page.goto(pathToFileURL("artifacts/midu.html").href + "#read-telegram");
  await expect(page.locator(".story h2")).toContainText("전보");
  await expect
    .poll(() =>
      page
        .locator(".facsimile img")
        .evaluate((el: HTMLImageElement) => el.naturalWidth),
    )
    .toBeGreaterThan(0);
  await page.locator(".chart-jump").click();
  await expect(page.locator(".step")).toContainText("1920.02.23");
});
