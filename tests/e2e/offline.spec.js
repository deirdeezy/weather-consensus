import { DOWN, expect, test } from "./site.js";

const kitimat = "/kitimat.json";

test("an open page that loses its connection says how old the forecast is, then recovers", async ({ page, site }) => {
  await site.open();
  await expect(site.reading("2°C")).toBeVisible();
  await site.offline(true);
  await site.minutes(240);
  const line = page.getByRole("status").filter({ hasText: "Offline. Forecast from" });
  await site.retryUntil(line);
  await expect(page.getByText("Updated 4 hours ago")).toBeVisible();
  await expect(page.getByRole("heading", { name: "14-day forecast" })).toBeVisible();
  await expect(site.alerts).toContainText("not checked since");
  await site.offline(false); // the browser's "online" event, no reload and no clock change
  await expect(line).toHaveCount(0);
});

test("a reload with the data down shows the saved forecast with its age", async ({ page, site }) => {
  await site.open();
  await expect(site.reading("2°C")).toBeVisible();
  site.files["/places.json"] = site.files[kitimat] = DOWN;
  await site.minutes(120);
  await page.reload();
  await expect(site.heading("Kitimat")).toBeVisible();
  await expect(page.getByText("Updated 2 hours ago")).toBeVisible();
  await expect(page.getByRole("heading", { name: "14-day forecast" })).toBeVisible();
});

test("with nothing saved a failed download says so, and Try again works @desktop", async ({ page, site }) => {
  site.files[kitimat] = DOWN;
  await site.open();
  await site.retryUntil(page.getByText("Could not load the forecast."));
  delete site.files[kitimat];
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(site.reading("2°C")).toBeVisible();
});
