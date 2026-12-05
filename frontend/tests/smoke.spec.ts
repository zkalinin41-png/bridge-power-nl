import { expect, test } from "@playwright/test";

test("streams a run, cancels another, and keeps areas consistent", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("empty")).toBeVisible();
  await expect(page.getByTestId("empty")).not.toContainText("fixture");
  await expect(page.getByLabel("Annual kWh")).toHaveValue("");
  await page.screenshot({ path: "../docs/after/empty-dark.png" });
  await page.getByTestId("theme-toggle").click();
  await page.screenshot({ path: "../docs/after/empty-light.png" });
  await page.getByTestId("theme-toggle").click();

  await page.getByTestId("sample-1015").click();
  await expect(page.getByTestId("steps")).toContainText("Resolved postcode 1015");
  await expect(page.getByTestId("cancel")).toBeVisible();
  await page.screenshot({ path: "../docs/after/running-dark.png" });
  await expect(page.getByTestId("headline")).toContainText("shortest bridge", { timeout: 15_000 });
  await expect(page.getByTestId("result")).toContainText("15.23 MW");
  await expect(page.getByTestId("result")).not.toContainText("queue_mw");
  await expect(page.getByTestId("result")).not.toContainText("Rood");
  await page.screenshot({ path: "../docs/after/result-dark.png", fullPage: true });
  await page.getByTestId("theme-toggle").click();
  await page.screenshot({ path: "../docs/after/result-light.png", fullPage: true });
  await page.getByTestId("theme-toggle").click();
  await page.screenshot({ path: "../docs/screenshot.png" });

  await expect(page.getByTestId("leads")).toContainText("3511");
  await expect(page.getByTestId("areas")).toContainText("3511");
  await expect(page.getByTestId("chart")).toContainText("Unknown");
  await expect(page.getByTestId("chart")).toContainText("> 36 mo");

  await page.getByLabel("Location").fill("1012");
  await page.getByLabel("Peak kW").fill("200");
  await page.getByTestId("send").click();
  await expect(page.getByTestId("cancel")).toBeVisible();
  await page.getByTestId("cancel").click();
  await expect(page.getByTestId("cancelled")).toBeVisible();
});
