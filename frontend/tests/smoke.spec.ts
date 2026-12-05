import { expect, test } from "@playwright/test";

test("boundary, palette, trace, grid, and sources", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("boundary")).toContainText("Cannot");
  await page.keyboard.press("Control+k");
  await expect(page.getByTestId("command-input")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByLabel("Location").fill("1015");
  await page.getByLabel("Peak kW").fill("400");
  await page.getByLabel("Annual kWh").fill("1200000");
  await page.getByTestId("run-button").click();
  await expect(page.getByText("Indicative", { exact: true }).first()).toBeVisible();
  await expect(page.getByTestId("trace-panel")).toContainText("size_options");
  await expect(page.getByText("2029").first()).toBeVisible();
  await page.screenshot({ path: "../docs/screenshot.png", fullPage: true });
  await page.getByRole("link", { name: "Radar" }).click();
  await page.getByRole("cell", { name: "1015" }).click();
  await expect(page.getByTestId("dossier")).toContainText("Indicative");
  await page.getByRole("link", { name: "Grid data" }).click();
  await expect(page.getByTestId("area-detail")).toContainText("fixture");
  await page.getByRole("link", { name: "Data sources" }).click();
  await expect(page.getByTestId("sources-panel")).toContainText("netcongestie-nl");
  await page.getByTestId("theme-toggle").click();
  await expect(page.locator("html")).toHaveClass(/dark/);
});
