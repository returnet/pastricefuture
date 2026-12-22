import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import type { Page } from "@playwright/test";

async function checkPaper(page: Page) {
  const link = page.getByRole("link", { name: "개발기록 PDF 열기 (새 탭)" });
  await expect(link).toBeVisible();
  await expect(link).toHaveAttribute("target", "_blank");
  const digest = await link.evaluate(async (el: HTMLAnchorElement) => {
    const response = await fetch(el.href);
    const bytes = await response.arrayBuffer();
    const hash = await crypto.subtle.digest("SHA-256", bytes);
    return [
      response.headers.get("content-type")?.split(";")[0],
      Array.from(new Uint8Array(hash), (v) =>
        v.toString(16).padStart(2, "0"),
      ).join(""),
    ];
  });
  expect(digest).toEqual([
    "application/pdf",
    createHash("sha256")
      .update(readFileSync("output/pdf/incheon-midu.pdf"))
      .digest("hex"),
  ]);
}
test.use({ channel: "chrome" });
test.beforeEach(async ({ page }) => {
  page.on("pageerror", (e) => {
    throw e;
  });
  await page.goto("http://127.0.0.1:4173/#1919-12-26");
  await expect(page.locator("h1")).toHaveText("인천 미두");
});
test("상단 오른쪽 개발기록 링크와 PDF 원본", async ({ page }) => {
  await checkPaper(page);
  const popup = page.waitForEvent("popup");
  await page.locator("header .actions > a:last-child").click();
  await expect(await popup).toHaveURL(/\.pdf$/);
});
test("가격점, 5절 캔들 및 저장", async ({ page }) => {
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await click("캔들 차트");
  await expect(page.getByText("시 48.28")).toBeVisible();
  await click("가격표");
  await expect(page.locator(".dot")).toHaveCount(0);
  await page.getByRole("button", { name: /^12.03 / }).click();
  await click("근거 지면");
  await expect(page.locator(".reading")).toContainText("51.03");
  await expect(page.locator(".paper")).toContainText("1919.12.04");
  await click("지면 확대");
  await expect(page.locator("dialog img")).toBeVisible();
  await click("닫기");
  const save = page.waitForEvent("download");
  await click("시세 CSV 저장");
  const text = readFileSync(await (await save).path(), "utf8");
  expect(text.split("\r\n")).toHaveLength(19);
  expect(text.split("\r\n")[3]).toContain('"50.98","51.03","50.71","50.71"');
  await click("라인 차트");
  await expect(page.locator(".quote")).toContainText("50.71");
  await page.getByRole("button", { name: "월물 비교", exact: true }).click();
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
  await expect(page.locator(".quote")).toContainText("50.89");
  await expect(page.locator(".timebar")).toContainText("1919.12.02");
  await click("가격표");
  await expect(page.locator(".gridtable button")).toHaveCount(1);
  await click("재생 종료");
  await expect(page.locator(".gridtable button")).toHaveCount(18);
});
test("기사와 지면 왕복", async ({ page }) => {
  await page.getByText("기사 색인", { exact: true }).click();
  await page.getByRole("textbox").fill("1919-12-20");
  await expect(page.locator(".result").first()).toBeVisible();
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
  await checkPaper(page);
  await page.getByRole("button", { name: "D · 일봉" }).click();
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

test("거래 없는 발행일 이벤트와 시간 제한", async ({ page }) => {
  const date = page.getByRole("button", { name: /1919-12-05 ·/ });
  await date.click();
  await expect(page.locator("dialog article")).toHaveCount(2);
  await expect(page.locator("dialog")).toContainText("석유값");
  await expect(page.locator("dialog")).toContainText("해당 날짜의 시세 미수록");
  await page.getByRole("button", { name: "닫기" }).click();
  await page.getByRole("button", { name: "리플레이" }).click();
  await page.getByRole("button", { name: "일시 정지" }).click();
  await expect(date).toHaveCount(0);
  await page.getByRole("button", { name: "신문 이벤트" }).click();
  await expect(page.locator("dialog")).not.toContainText("미두시장 영구 폐장");
});
test("기사 검색과 판독값 대조, 6절과 10절", async ({ page }) => {
  const picker = page.getByLabel("차트 조회 기간");
  await picker.selectOption("1921-01");
  await page.getByRole("button", { name: "캔들 차트" }).click();
  await expect(page.locator(".reading")).toContainText("제6절");
  await page.getByRole("button", { name: "가격표", exact: true }).click();
  await expect(page.locator('.gridtable [data-partial="true"]')).toHaveCount(5);
  await expect(page.locator(".dot")).toHaveCount(0);
  await page.getByRole("button", { name: "근거 지면" }).click();
  await page.getByRole("button", { name: "매일신보 · 조선신문" }).click();
  await picker.selectOption("1925-09");
  await expect(page.locator(".eyebrow")).toContainText("발행일");
  await page.getByRole("button", { name: "가격표", exact: true }).click();
  await page.getByRole("button", { name: /^09.15 / }).click();
  await page.getByRole("button", { name: "근거 지면" }).click();
  await expect(page.locator(".reading")).toContainText("제10절");
  await expect(page.locator(".proof")).toContainText("경성일보 대조");
  await expect(page.locator(".quote")).toContainText("33.69");
  await page.getByRole("button", { name: "신문 이벤트" }).click();
  await page.getByLabel("이벤트 검색").fill("손기정");
  await expect(page.locator("dialog article").first()).toBeVisible();
});

test("초기 평균가격, 선한 제1절, 발행일, 전체 기간 전환", async ({ page }) => {
  const picker = page.getByLabel("차트 조회 기간");
  await picker.selectOption("1918-10");
  await expect(page.locator(".title")).toContainText("평균가격");
  await expect(page.locator(".reading")).toContainText("平均價格");
  await page.getByRole("button", { name: "경성일보 · 전장" }).click();
  await picker.selectOption("1927-05");
  await expect(page.locator(".eyebrow")).toContainText("경성일보");
  await expect(page.locator(".step")).toContainText("1927.05.31");
  await expect(page.locator(".quote")).toContainText("34.67");
  await expect(page.locator(".reading")).toContainText("34.79");
  await page.getByRole("button", { name: "캔들 차트" }).click();
  await page.reload();
  await expect(page.locator(".quote")).toContainText("34.67");
  await expect(page.locator(".reading")).toContainText("34.79");
  await page.getByRole("button", { name: "매일신보 · 조선신문" }).click();
  await expect(page.locator(".step")).toContainText("1927.06.01");
  await picker.selectOption("");
  await expect(page.locator(".footnote")).toContainText("조선신문 발행일");
  await page.getByRole("button", { name: "라인 차트" }).click();
  await page.getByRole("button", { name: "확대", exact: true }).click();
  await page.getByRole("button", { name: "전체 보기" }).click();
  await picker.selectOption("1925-09");
  await page.getByRole("button", { name: "월물 비교", exact: true }).click();
  await expect(page.locator(".reading")).toContainText("월물별");
});

test("재판독한 제2절을 포함한 완전 캔들과 원·전 복원", async ({ page }) => {
  await page.goto("http://127.0.0.1:4173/#1920-04-27-bars");
  await page.reload();
  await expect(page.locator(".step")).toContainText("1920.04.27");
  await expect(page.locator(".reading")).toContainText("제2절36.89원");
  await expect(page.locator('.reading [aria-current="true"]')).toContainText(
    "단위 복원 *",
  );
  await expect(page.locator(".legend")).toContainText(
    "시 37.26고 37.26저 36.67종 36.83",
  );
  await expect(page.locator(".proof")).toContainText("36원 83전");
  await expect(page.locator(".proof")).toContainText("같은 표와 전후 시세");
});

test("거래가 없는 구간을 지어내지 않는 마지막 경성일보 시세", async ({
  page,
}) => {
  await page.getByRole("button", { name: "경성일보 · 전장" }).click();
  await page.getByLabel("차트 조회 기간").selectOption("1939-10");
  await expect(page.locator(".step")).toContainText("1939.10.02");
  await expect(page.locator(".quote")).toContainText("35.90");
  await page.getByRole("button", { name: "캔들 차트" }).click();
  await expect(page.locator(".reading")).toContainText("제1절");
  await expect(page.locator(".quote")).toContainText("35.90");
});

test("거래소 휴회 음영, 발행일 기사와 6월 2일 재개", async ({ page }) => {
  const picker = page.getByLabel("차트 조회 기간");
  await picker.selectOption("1919-04");
  const shade = page.locator(".halt-shade");
  await expect(shade).toBeVisible();
  await expect(shade).toContainText("1919.03.20");
  const m = page.getByRole("button", {
    name: /1919-03-31 · 인천취인소의 대파탄/,
  });
  await m.click();
  await expect(page.locator("dialog")).toContainText("社說");
  await page.getByRole("button", { name: "닫기" }).click();
  await page.getByRole("button", { name: "캔들 차트" }).click();
  await expect(shade).toBeVisible();
  await page.getByRole("button", { name: "가격표", exact: true }).click();
  await page.getByRole("button", { name: /^06.02 / }).click();
  await expect(page.locator(".quote")).toContainText("38.12");
  await expect(page.locator(".legend")).toContainText("고 39.50");
  await page.reload();
  await expect(shade).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(m).toBeVisible();
  await picker.selectOption("1922-04");
  await expect(shade).toHaveCount(0);
  await expect(page.locator(".reading")).toContainText("시가");
  await picker.selectOption("1924-01");
  await expect(page.locator(".eyebrow")).toContainText("발행일");
  await expect(page.locator(".reading")).toContainText("선한 제1절");
});

test("전체 일봉 CSV에서 장입가격·절별 가격·거래량을 분리", async ({ page }) => {
  await page.getByRole("button", { name: "매일신보 · 조선신문" }).click();
  await page.getByRole("button", { name: "점 차트", exact: true }).click();
  await page.getByLabel("차트 조회 기간").selectOption("");
  await expect(page).toHaveURL(/-all-points$/);
  await page.reload();
  await page.getByRole("button", { name: "매일신보 · 조선신문" }).click();
  await expect(
    page.getByRole("button", { name: "점 차트", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  const saved = page.waitForEvent("download");
  await page.getByRole("button", { name: "시세 CSV 저장" }).click();
  const [head, ...rows] = readFileSync(await (await saved).path(), "utf8")
    .replace(/^\uFEFF/, "")
    .split("\r\n")
    .map((line) => line.slice(1, -1).split('","'));
  const day = rows.filter((cols) => cols[1] === "1919-12-26");
  const column = (name: string) => day.map((row) => row[head.indexOf(name)]);
  expect(column("1절(원)")).toEqual(["48.28", "", "", ""]);
  expect(column("장입가격(원)")).toEqual(["", "", "47.20", "47.95"]);
  expect(column("거래량(석)")).toEqual(["192500", "", "", ""]);
  const manifest = JSON.parse(
    readFileSync("public/data/manifest.json", "utf8"),
  );
  const raw: import("../src/data").Quote[] = JSON.parse(
    readFileSync("public/data/" + manifest.files.quotes.path, "utf8"),
  );
  const volumes = raw.flatMap((q) =>
    q.volume === null ? [] : [String(q.volume)],
  );
  expect(
    rows.map((r) => r[head.indexOf("거래량(석)")]).filter(Boolean),
  ).toEqual(volumes);
});
