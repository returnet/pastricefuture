import { test, expect, type Page } from "@playwright/test";
import { pathToFileURL } from "node:url";

test.use({ channel: "chrome" });
const button = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });
test("월물 교체와 실제 인수도 지면에서 선한 차트로 이동", async ({ page }) => {
  await page.goto("http://127.0.0.1:4173/");
  await button(page, "거래 제도").click();
  const guide = page.getByRole("dialog", { name: "거래 제도" });
  await expect(guide).toContainText("시세 산출");
  await button(page, "만기와 실물 인수").click();
  await expect(guide.locator("mark")).toHaveText([
    "10월물",
    "10월물",
    "10월물",
  ]);
  await button(page, "선한 열 추적").click();
  await expect(guide.locator("mark")).toHaveText([
    "10월물",
    "11월물",
    "12월물",
  ]);
  await expect(guide).toContainText("1,900석");
  await expect(guide).toContainText("24원 80전");
  await expect(guide).toContainText("26.11원");
  await guide.getByText("당한 인수도 기사와 선한 가격표 펼치기").click();
  await expect(
    guide.getByRole("link", { name: /조선신문 1928/ }),
  ).toHaveAttribute("href", /CNTS-00099266257$/);
  await button(page, "11월 29일 선한 시세 보기").click();
  await expect(guide).not.toBeVisible();
  await expect(page.locator(".step")).toContainText("1928.11.29");
  await expect(page.locator(".quote")).toContainText("26.11");
  await expect(page.locator(".source").first()).toHaveAttribute(
    "href",
    /CNTS-00120385458$/,
  );
});

test("좁은 화면과 오프라인 거래 제도의 지면 세 건, 비교표, 리플레이", async ({
  page,
  context,
}) => {
  await context.setOffline(true);
  await page.setViewportSize({ width: 320, height: 740 });
  await page.goto(pathToFileURL("artifacts/midu.html").href);
  await button(page, "거래 제도").click();
  const guide = page.getByRole("dialog", { name: "거래 제도" });
  await button(page, "만기와 실물 인수").click();
  for (const summary of await guide.locator("summary").all())
    await summary.click();
  const images = guide.locator("img");
  await expect(images).toHaveCount(3);
  for (const image of await images.all()) {
    await image.scrollIntoViewIfNeeded();
    await expect
      .poll(() => image.evaluate((el: HTMLImageElement) => el.naturalWidth))
      .toBeGreaterThan(0);
  }
  for (const tab of ["만기와 실물 인수", "현대 선물과 비교"]) {
    await button(page, tab).click();
    for (const el of [guide, guide.getByRole("region")]) {
      expect(
        await el.evaluate((e) => e.scrollWidth - e.clientWidth),
      ).toBeLessThanOrEqual(1);
    }
  }
  await expect(guide.getByRole("table")).toContainText("출하증서");
  await expect(guide.getByRole("table")).toContainText("현금으로 결제");
  await expect(guide.getByRole("link", { name: /CBOT/ })).toHaveAttribute(
    "href",
    /17\.pdf$/,
  );
  await page.keyboard.press("Escape");
  await button(page, "리플레이").click();
  await button(page, "일시 정지").click();
  await button(page, "거래 제도").click();
  await button(page, "만기와 실물 인수").click();
  await expect(guide.locator("img")).toHaveCount(0);
  await expect(guide).not.toContainText("26.11원");
});

test("오프라인에서도 라이선스와 인용 안내를 연다", async ({
  page,
  context,
}) => {
  await context.setOffline(true);
  await page.goto(
    pathToFileURL("artifacts/midu.html").href + "#1919-12-26-bars",
  );
  await button(page, "라이선스").click();
  const notice = page.getByRole("dialog", { name: "출처 및 라이선스" });
  await expect(notice).toContainText(
    "데이터 활용은 각 원출처의 이용 정책을 따릅니다.",
  );
  await expect(notice.getByRole("link", { name: "CC BY 4.0" })).toHaveAttribute(
    "href",
    "https://creativecommons.org/licenses/by/4.0/",
  );
  await expect(notice).toContainText("시세 자료 · 1918.09.07 – 1939.10.02");
  await expect(
    notice.getByRole("link", { name: /TradingView Lightweight Charts/ }),
  ).toHaveAttribute("href", "https://www.tradingview.com/");
});
