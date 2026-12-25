import { expect, test } from "./site.js";

test("units change on screen and a reload keeps them", async ({ page, site }) => {
  await site.open();
  await expect(site.reading("2°C")).toBeVisible();
  await expect(page.getByText("mph").first()).toBeHidden();
  const units = ["Temperature, Fahrenheit", "Rain, inches", "Wind, miles per hour", "Pressure, inches of mercury"];
  const openSettings = () => page.getByRole("button", { name: "Settings" }).click();

  await openSettings();
  for (const name of units) {
    const button = site.sheet.getByRole("button", { name });
    await expect(button).toHaveAttribute("aria-pressed", "false");
    await button.click();
    await expect(button).toHaveAttribute("aria-pressed", "true");
  }
  await site.sheet.getByRole("button", { name: "Close" }).click();

  for (const again of [false, true]) {
    if (again) await page.reload();
    await expect(site.reading("36°F")).toBeVisible();
    await expect(page.getByText("mph").first()).toBeVisible();
    await expect(page.getByText("inHg").first()).toBeVisible();
  }
  await openSettings();
  for (const name of units) await expect(site.sheet.getByRole("button", { name })).toHaveAttribute("aria-pressed", "true");
});
