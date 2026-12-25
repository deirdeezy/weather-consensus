import { forecast, townForecast, townSearch } from "./data.js";
import { DOWN, expect, STALLED, test } from "./site.js";

test("a place from the list changes the heading, title and forecast, and a reload keeps it", async ({ page, site }) => {
  await site.open();
  await expect(site.reading("2°C")).toBeVisible();
  await site.choose("Terrace");
  for (const again of [false, true]) {
    if (again) await page.reload();
    await expect(site.heading("Terrace")).toBeVisible();
    await expect(page).toHaveTitle(/^Terrace/);
    await expect(site.reading("14°C")).toBeVisible();
  }
});

test("a town from search changes the heading, title and forecast, and a reload keeps it", async ({ page, site }) => {
  site.outside = [
    ["geocoding-api.open-meteo.com", () => townSearch],
    ["api.open-meteo.com", (url) => (url.includes("/v1/forecast") ? townForecast(url) : {})],
  ];
  await site.open();
  await expect(site.reading("2°C")).toBeVisible();
  await site.showPlaces();
  await page.getByRole("searchbox", { name: "Search for a town or city" }).fill("Samplev");
  await page.keyboard.press("Enter");
  const town = "Sampleville, Alberta, Canada";
  await page.getByRole("button", { name: town, exact: true }).click();
  for (const again of [false, true]) {
    if (again) await page.reload();
    await expect(site.heading(town)).toBeVisible();
    await expect(page).toHaveTitle(/^Sampleville/);
    await expect(page.getByText("High 7°").first()).toBeVisible();
  }
});

test("Back leaves the site, as places and pages add no history, and Forward returns to the chosen place @desktop", async ({ page, site }) => {
  await page.goto("about:blank");
  await site.open();
  const steps = await page.evaluate(() => history.length);
  await site.choose("Terrace");
  await expect(site.reading("14°C")).toBeVisible();
  await site.show("consensus");
  await expect(page.getByRole("tablist", { name: "Choose a forecast day" })).toBeVisible();
  expect(await page.evaluate(() => history.length)).toBe(steps);
  await page.goBack();
  await expect(page).toHaveURL("about:blank");
  await page.goForward();
  await expect(site.heading("Terrace")).toBeVisible();
});

test("a slow answer for the last place never replaces the one chosen after it @desktop", async ({ page, site }) => {
  await site.open();
  await expect(site.reading("2°C")).toBeVisible();
  let release;
  const held = new Promise((resolve) => { release = resolve; });
  await page.route("**/terrace.json", async (route) => {
    await held;
    await route.fulfill({ json: forecast({ id: "terrace", name: "Terrace", temp: 14 }) }).catch(() => {}); // already given up
  });
  await site.choose("Terrace");
  await expect(page.getByText("Loading forecast")).toBeVisible();
  await site.choose("Lakelse Lake");
  await expect(site.reading("21°C")).toBeVisible();
  release();
  await site.minutes(1);
  await expect(site.heading("Lakelse Lake")).toBeVisible();
  await expect(site.reading("21°C")).toBeVisible();
});

test("saved places stay when places.json cannot be downloaded @desktop", async ({ page, site }) => {
  await site.open();
  await site.showPlaces();
  await page.getByRole("button", { name: "Save Terrace" }).click();
  site.files["/places.json"] = DOWN;
  await page.reload();
  await expect(site.reading("2°C")).toBeVisible();
  await site.showPlaces();
  await expect(page.getByRole("button", { name: "Remove Terrace from saved places" })).toBeVisible();

  // Also in a browser that has no copy of the list yet. A change made meanwhile must not drop Terrace.
  await page.evaluate(() => localStorage.removeItem("wxc_places_v1"));
  await page.reload();
  await expect(site.reading("2°C")).toBeVisible();
  await site.showPlaces();
  await page.getByRole("button", { name: "Remove Kitimat from saved places" }).click();
  delete site.files["/places.json"];
  await page.reload();
  await expect(site.reading("2°C")).toBeVisible();
  await site.showPlaces();
  await expect(page.getByRole("button", { name: "Remove Terrace from saved places" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Save Kitimat" })).toBeVisible();
});

test("the saved forecast shows while places.json is stalled @desktop", async ({ page, site }) => {
  await site.open();
  await expect(site.reading("2°C")).toBeVisible();
  site.files["/places.json"] = STALLED;
  await page.reload();
  await expect.poll(() => site.timesAsked("/places.json")).toBe(2);
  await site.minutes(1);
  await expect(site.reading("2°C")).toBeVisible({ timeout: 1500 });
});
