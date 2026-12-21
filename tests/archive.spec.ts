import { test, expect } from "@playwright/test";
import { pathToFileURL } from "node:url";
import { existsSync } from "node:fs";
test.use({ channel: "chrome" });
test("로컬 지면 색인에서 기사 영역 표시", async ({ page }) => {
  test.skip(
    !existsSync("artifacts/archive.html") || !existsSync(".cache/pages"),
    "원본 저장소가 있는 수집용 Mac 전용",
  );
  await page.goto(pathToFileURL("artifacts/archive.html").href);
  await page.getByRole("searchbox").fill("CNTS-00094086481");
  await expect(page.locator("#stats")).toHaveText("1건 중 지면 연결 1건");
  await page.getByRole("button", { name: "기사 영역 보기" }).click();
  await expect(page.locator("#msg")).toContainText("빨간 선");
  await expect(page.locator("#crop")).toBeVisible();
  await expect(
    page.getByRole("link", { name: "전체 지면 열기" }),
  ).toHaveAttribute("href", /\.cache\/pages\/[a-f0-9]{64}\.jpg/);
});
