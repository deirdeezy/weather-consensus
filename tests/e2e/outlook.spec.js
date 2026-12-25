import { expect, test } from "./site.js";

test("a day opens under the 14 days, keeps the sideways place and closes again", async ({ page, site }) => {
  await site.open("?place=kitimat");
  await expect.poll(() => site.asked).toContain("/backtest/kitimat.json"); // the last download that redraws the page
  await expect(site.reading("2°C")).toBeVisible();
  const days = site.card("14-day forecast").locator('[data-action="toggle-day"]');
  const day = days.nth(5);
  await expect(async () => day.scrollIntoViewIfNeeded({ timeout: 500 })).toPass();
  const left = (node) => node.getBoundingClientRect().left;
  const before = await day.evaluate(left);
  await day.click();
  await expect(day).toHaveAttribute("aria-expanded", "true");
  expect(Math.abs((await day.evaluate(left)) - before)).toBeLessThan(2);
  await expect(page.getByRole("heading", { name: /^[A-Z][a-z]+day, / })).toBeVisible();
  await days.nth(4).click(); // one day at a time
  await expect(day).toHaveAttribute("aria-expanded", "false");
  await days.nth(4).click();
  await expect(page.getByRole("heading", { name: /^[A-Z][a-z]+day, / })).toHaveCount(0);
});
