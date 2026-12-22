import { test, expect, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import type { ContractDate } from "../src/data";

const site = "http://127.0.0.1:4173/";
const records: ContractDate[] = JSON.parse(
  readFileSync("records/contract-dates.json", "utf8"),
);
const manifest = JSON.parse(readFileSync("public/data/manifest.json", "utf8"));
const estimates: ContractDate[] = JSON.parse(
  readFileSync("public/data/" + manifest.files.estimates.path, "utf8"),
);
const displayed = records
  .concat(estimates)
  .sort((a, b) => a.date.localeCompare(b.date));
const button = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });
test.use({ channel: "chrome" });
test.beforeEach(async ({ page }) => {
  page.on("pageerror", (e) => {
    throw e;
  });
});

test("거래일 기준 전수 대조 · 시세 없는 날과 별도 표식", async ({ page }) => {
  test.setTimeout(45000);
  await page.goto(site);
  await page.getByRole("button", { name: "D · 일봉" }).click();
  await page.setViewportSize({ width: 360, height: 760 });
  await button(page, "만기·전환").click();
  await page.getByLabel("예상일 포함").check();
  await page.keyboard.press("Escape");
  const period = page.getByLabel("차트 조회 기간");
  await expect(period).toHaveValue("1919-12");
  await expect(button(page, "1919-12-01 월물 전환 · 신보")).toBeVisible();
  await period.selectOption("1919-04");
  await expect(page.locator(".contract-row")).toHaveCount(0);
  await page.locator(".event-switch").click();
  for (const month of new Set(displayed.map((r) => r.date.slice(0, 7)))) {
    if (!(await period.locator('option[value="' + month + '"]').count()))
      await button(page, "경성일보 · 전장").click();
    await period.selectOption(month);
    const expected = displayed
      .filter((r) => r.date.startsWith(month))
      .map((r) => r.date);
    await expect
      .poll(() =>
        page
          .locator(".contract-row button")
          .evaluateAll((els) =>
            els.flatMap(
              (el) =>
                el.getAttribute("title")!.match(/\d{4}-\d{2}-\d{2}/g) ?? [],
            ),
          ),
      )
      .toEqual(expected);
  }
});

test("보류를 해제한 1927년 3월 신보와 연도별 확인 범위", async ({ page }) => {
  await page.goto(site + "#1927-03-01-keijo");
  await button(page, "1927-03-01 월물 전환 · 5월물 신보").click();
  const panel = page.locator(".contract-body");
  await expect(panel).toContainText("33원 45전");
  await expect(panel.locator("figure")).toHaveCount(2);
  await expect(panel.locator("figure").first()).toContainText("매일신보");
  await expect(panel.locator("figure").last()).toContainText("경성일보");
  await button(page, "전체 기록").click();
  const counts = panel.locator(".contract-counts").first();
  await expect(counts).toContainText("만기 94일");
  await expect(counts).toContainText("전환 182일");
  await expect(counts).toContainText("둘 다 확인된 달 72개월");
  await page.getByLabel("예상일 포함").check();
  await expect(panel.locator(".contract-counts").last()).toContainText(
    "만기 110일",
  );
  await expect(panel.locator(".contract-counts").last()).toContainText(
    "전환 45일",
  );
  await page.getByLabel("예상일 포함").uncheck();
  await page.getByLabel("만기·전환 연도").selectOption("1927");
  await expect(counts).toContainText("전환 6일");
  await expect(counts).toContainText("둘 다 확인된 달 1개월");
  await page.getByLabel("월물 기록 종류").selectOption("listing");
  await expect(counts).toHaveCount(0);
  await expect(panel.locator("details")).toHaveCount(6);
});

test("만기와 신규 월물의 원지면, 월·연봉과 발행일 공개 제한", async ({
  page,
}) => {
  await page.goto(site + "#1937-07-30-keijo");
  const expiry = button(page, "1937-07-30 만기 · 당한 납회");
  const listing = button(page, "1937-07-01 월물 전환 · 신보");
  await expect(listing).toBeVisible();
  await expiry.click();
  const panel = page.getByRole("dialog", { name: "만기와 월물 전환" });
  await expect(panel).toContainText("1937.07.31 발행");
  await expect(panel.locator("a").first()).toHaveAttribute(
    "href",
    /CNTS-00124448572$/,
  );
  await panel.getByLabel("차트에 표시").uncheck();
  await page.keyboard.press("Escape");
  await expect(expiry).toHaveCount(0);
  await button(page, "만기·전환").click();
  await panel.getByLabel("차트에 표시").check();
  await page.keyboard.press("Escape");
  await button(page, "리플레이").click();
  await button(page, "일시 정지").click();
  await expect(expiry).toHaveCount(0);
  await expect(listing).toBeVisible();
  await button(page, "재생 종료").click();
  for (const unit of ["W · 주봉", "M · 월봉", "Y · 연봉"]) {
    await button(page, unit).click();
    const group = page
      .locator(".contract-row button")
      .filter({ hasText: /건|만기/ })
      .and(page.getByRole("button", { name: /1937-07-30 만기/ }));
    await group.click();
    await expect(panel).toContainText("1937.07.30");
    if (unit !== "W · 주봉") await expect(panel).toContainText("1937.07.01");
    await page.keyboard.press("Escape");
  }
});

test("오프라인에서 출처 열람과 거래일 기준 이동, 실제 가격 수 유지", async ({
  page,
  context,
}) => {
  await context.setOffline(true);
  await page.setViewportSize({ width: 320, height: 780 });
  await page.goto(pathToFileURL("artifacts/midu.html").href);
  await button(page, "만기·전환").click();
  const panel = page.locator(".contract-body");
  await expect(panel.locator("details")).toHaveCount(records.length);
  await page.getByLabel("예상일 포함").check();
  await expect(panel.locator("details")).toHaveCount(displayed.length);
  await page.getByLabel("예상일 포함").uncheck();
  await expect(panel.locator("details")).toHaveCount(records.length);
  await page.getByLabel("만기·전환 연도").selectOption("1924");
  await page.getByLabel("월물 기록 종류").selectOption("listing");
  const sep = panel.locator("details").filter({ hasText: "1924.09.01" });
  await sep.locator("summary").click();
  await expect
    .poll(() =>
      sep
        .locator("img")
        .first()
        .evaluate((e: HTMLImageElement) => e.naturalWidth),
    )
    .toBeGreaterThan(0);
  expect(
    await panel.evaluate((e) => e.scrollWidth - e.clientWidth),
  ).toBeLessThanOrEqual(1);
  await sep.getByRole("button").click();
  await expect(
    page.getByRole("button", { name: /^1924-09-01 월물 전환/ }),
  ).toBeVisible();
  const before = await page.locator(".footnote").textContent();
  await button(page, "만기·전환").click();
  await page.getByLabel("차트에 표시").uncheck();
  await page.keyboard.press("Escape");
  await expect(page.locator(".footnote")).toHaveText(before!);
  await expect(page.locator(".step")).not.toContainText("1924.09.01");
});

test("예상일 구분과 원문 확인일 보존, 리플레이 차단", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 760 });
  await page.goto(site + "#1927-03-01-keijo");
  const confirmed = button(page, "1927-03-01 월물 전환 · 5월물 신보");
  const predicted = button(page, "1927-03-30 예상 만기 · 당한 납회");
  await expect(predicted).toHaveCount(0);
  await button(page, "만기·전환").click();
  await page.getByLabel("예상일 포함").check();
  await page.keyboard.press("Escape");
  await expect(predicted).toHaveText("예상 만기");
  await expect(predicted).toHaveCSS("border-top-style", "dashed");
  await predicted.click();
  const panel = page.locator(".contract-body");
  await expect(panel).toContainText("개장 후보일");
  await expect(panel).toContainText("29일 뒤");
  await expect(panel).toContainText("개장 근거");
  await expect(panel.locator("figure a")).toHaveAttribute(
    "href",
    /CNTS-00099100168$/,
  );
  await button(page, "전체 기록").click();
  await page.getByLabel("예상일 포함").uncheck();
  await expect(button(page, "선택한 표식")).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(confirmed).toBeVisible();
  await expect(predicted).toHaveCount(0);
  await button(page, "만기·전환").click();
  await page.getByLabel("예상일 포함").check();
  await page.keyboard.press("Escape");
  await expect(predicted).toBeVisible();
  await button(page, "M · 월봉").click();
  const mixed = page
    .locator(".contract-row button")
    .filter({ hasText: "예상 포함" })
    .and(page.getByRole("button", { name: /1927-03-30 예상 만기/ }));
  await mixed.click();
  await expect(panel).toContainText("1927.03.01");
  await expect(panel).toContainText("예상 만기");
  await page.keyboard.press("Escape");
  await button(page, "리플레이").click();
  await button(page, "일시 정지").click();
  await expect(page.locator(".contract-row .estimate-label")).toHaveCount(0);
  await button(page, "만기·전환").click();
  await expect(panel).toContainText("발행일 기준");
  await expect(page.getByLabel("예상일 포함")).toHaveCount(0);
  await expect(panel.locator(".estimate-label")).toHaveCount(0);
});
