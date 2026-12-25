import { alerts, forecast, warning } from "./data.js";
import { expect, test } from "./site.js";

const kitimat = "/kitimat.json";

test("the once-a-minute redraw keeps keyboard focus and typing @desktop", async ({ page, site }) => {
  await site.open();
  const button = page.getByRole("button", { name: "About this observation" });
  await expect(page.getByText(/:20\s[ap]\.?m/i).first()).toBeVisible();
  await button.focus();
  await site.minutes(1);
  await expect(page.getByText(/:21\s[ap]\.?m/i).first()).toBeVisible(); // it did redraw
  await expect(button).toBeFocused();

  const search = page.getByRole("searchbox", { name: "Search for a town or city" });
  await search.focus();
  await page.keyboard.type("Trrace");
  for (let i = 0; i < 5; i++) await page.keyboard.press("ArrowLeft");
  await site.minutes(1);
  await page.keyboard.type("e");
  await expect(search).toHaveValue("Terrace");
});

test("a sheet takes the focus, holds it and gives it back @desktop", async ({ page, site }) => {
  site.files[kitimat] = forecast({ alerts: alerts([warning("WIND WARNING")]) });
  await site.open();
  const banner = site.alerts.getByRole("button", { name: "SAMPLE WIND WARNING" });
  await banner.focus();
  await page.keyboard.press("Enter");
  await expect(site.sheet.getByRole("button", { name: "Close" })).toBeFocused();
  const reached = new Set();
  for (let i = 0; i < 8; i++) {
    await page.keyboard.press("Tab");
    reached.add(await page.evaluate(() => {
      const node = document.activeElement;
      return node.closest('[role="dialog"]') ? "sheet" : node === document.body ? "none" : `behind: ${node.outerHTML.slice(0, 80)}`;
    }));
  }
  reached.delete("none"); // past the last control the browser starts over
  expect([...reached]).toEqual(["sheet"]);

  await site.sheet.getByRole("button", { name: "Done" }).focus();
  await site.minutes(1);
  await expect(site.sheet.getByRole("button", { name: "Done" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(site.sheet).toBeHidden();
  await expect(banner).toBeFocused();
});

for (const [what, file] of [
  ["an older file", forecast({ issued: -120, temp: 30 })],
  ["another place's file", forecast({ id: "terrace", name: "Terrace", issued: 5, temp: 30 })],
]) {
  test(`${what} never replaces the forecast on screen @desktop`, async ({ site }) => {
    await site.open();
    await expect(site.reading("2°C")).toBeVisible();
    await site.publish(kitimat, file);
    await site.minutes(1);
    await expect(site.heading("Kitimat")).toBeVisible();
    await expect(site.reading("2°C")).toBeVisible();
    // Nor after a reload, from the copy kept in the browser.
    await site.reload(kitimat);
    await expect(site.reading("2°C")).toBeVisible();
    // A good newer file is still taken.
    await site.publish(kitimat, forecast({ issued: 15, temp: 5 }));
    await expect(site.reading("5°C")).toBeVisible();
  });
}
