import { test, expect, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import type { IndependenceEvent } from "../src/data";

const site = "http://127.0.0.1:4173/";
const events: IndependenceEvent[] = JSON.parse(
  readFileSync("records/independence.json", "utf8"),
);
const btn = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
test.use({ channel: "chrome" });
test.beforeEach(async ({ page }) => {
  page.on("pageerror", (e) => {
    throw e;
  });
});

test("시세가 없는 3·1운동과 휴회 구간에서도 사건일 보존", async ({ page }) => {
  await page.goto(site + "#1919-03-01-bars");
  const pin = page.locator('.ind-row [data-day="1919-03-01"]');
  await expect(pin).toHaveAccessibleName(/3·1운동/);
  const paper = page.locator(".marks button").first();
  expect((await pin.boundingBox())!.y).toBeLessThan(
    (await paper.boundingBox())!.y,
  );
  await pin.click();
  const panel = page.getByRole("dialog", { name: "독립운동과 그날의 신문" });
  await expect(panel).toContainText("쌀값 전망");
  await expect(panel.locator(".ind-market")).toContainText("당일 시세 미수록");
  await expect(panel.locator(".ind-pair a").last()).toHaveAttribute(
    "href",
    /CNTS-00135603875$/,
  );
  await btn(page, "전체 연표").click();
  await page.getByLabel("독립운동 검색").fill("유관순");
  await btn(page, "휴회 구간 차트 보기").click();
  await expect(page.locator(".halt-shade")).toBeVisible();
  await page.getByRole("button", { name: /1919-04-01 유관순/ }).click();
  await expect(panel).toContainText("휴회 중");
  await panel.getByRole("checkbox").uncheck();
  await page.keyboard.press("Escape");
  await expect(page.locator(".ind-row")).toHaveCount(0);
  await expect(paper).toBeVisible();
});

test("작은 화면과 일·주·월·연봉의 독립운동 사건 행", async ({ page }) => {
  test.setTimeout(40000);
  await page.setViewportSize({ width: 320, height: 795 });
  await page.goto(site);
  await page.getByRole("button", { name: "D · 일봉" }).click();
  const picker = page.getByLabel("차트 조회 기간");
  await expect(picker).toHaveValue("1919-12");
  const pins = page.locator(".ind-row button");
  const dates = () =>
    pins.evaluateAll((els) =>
      els.flatMap((el) => el.title.match(/\d{4}-\d{2}-\d{2}/g) ?? []),
    );
  for (const m of new Set(events.map((e) => e.date.slice(0, 7)))) {
    if (!(await picker.locator('option[value="' + m + '"]').count()))
      await btn(page, "경성일보 · 전장").click();
    await picker.selectOption(m);
    await expect
      .poll(dates)
      .toEqual(
        events
          .filter((e) =>
            m === "1919-04"
              ? e.date.startsWith("1919-03") || e.date.startsWith("1919-04")
              : e.date.startsWith(m),
          )
          .map((e) => e.date),
      );
  }
  await picker.selectOption("1932-04");
  await page.locator(".event-switch").click();
  await expect(pins).toHaveCount(1);
  for (const unit of ["W · 주봉", "M · 월봉", "Y · 연봉"]) {
    await btn(page, unit).click();
    await expect.poll(dates).toContain("1932-04-29");
    await page.getByRole("button", { name: /1932-04-29 윤봉길/ }).click();
    await expect(page.locator(".ind-content")).toContainText(
      "평양 전차 승무원",
    );
    await page.keyboard.press("Escape");
  }
});

test("오프라인 연표, 일자별 출처와 당일 시세, 리플레이 시점", async ({
  page,
  context,
}) => {
  await context.setOffline(true);
  await page.goto(pathToFileURL("artifacts/midu.html").href);
  await btn(page, "독립운동").click();
  const dialog = page.locator(".ind-dialog");
  await expect(dialog.locator("details")).toHaveCount(events.length);
  await page.getByLabel("독립운동 검색").fill("윤봉길");
  await expect(dialog.locator("details")).toHaveCount(1);
  await expect(dialog.locator(".ind-market")).toContainText("발행일 기준");
  await expect(dialog.locator(".ind-pair a").last()).toHaveAttribute(
    "href",
    /CNTS-00093675107$/,
  );
  await page.getByLabel("독립운동 검색").fill("봉오동");
  await expect(dialog.locator(".ind-market")).toContainText("32.92원");
  await btn(page, "1920.06 차트 보기").click();
  await expect(page.locator(".step")).toContainText("1920.06.07");
  await btn(page, "리플레이").click();
  await btn(page, "일시 정지").click();
  await btn(page, "독립운동").click();
  await expect(dialog).not.toContainText("윤봉길");
  await expect(dialog).not.toContainText("청산리");
  await expect(dialog.locator(".ind-market button")).toHaveCount(0);
});
