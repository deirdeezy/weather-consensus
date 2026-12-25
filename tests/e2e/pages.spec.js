import { request as httpRequest } from "node:http";
import { alerts, forecast, marine, marineWarning, warning } from "./data.js";
import { expect, MARINE, test } from "./site.js";

/**
 * Nothing is wider than the window. The page clips what sticks out, so the document alone would always pass:
 * every box around `locator` is measured too.
 */
async function expectNoSidewaysScroll(locator) {
  const tooWide = await locator.evaluate((node) => {
    const found = [];
    for (let box = node; box; box = box.parentElement) {
      if (box.scrollWidth > Math.min(box.clientWidth, window.innerWidth) + 1 && getComputedStyle(box).display !== "inline") {
        found.push(`${box.localName}: ${box.scrollWidth} px in ${box.clientWidth} px`);
      }
    }
    return found;
  });
  expect(tooWide).toEqual([]);
}

test.beforeEach(({ site }) => {
  const long = "WARNING WITH A LONG NAME - HEAVY SNOW, FREEZING RAIN AND STRONG OUTFLOW WINDS";
  site.files["/kitimat.json"] = forecast({ alerts: alerts([warning(long)]) });
  site.files[MARINE] = marine({ official: { events: [marineWarning(long)] } });
});

test("Weather loads and fits the window", async ({ page, site }) => {
  await site.open();
  await expect(site.heading("Kitimat")).toBeVisible();
  await expect(page).toHaveTitle(/^Kitimat/);
  for (const name of ["Next 24 hours", "Hour by hour", "14-day forecast"]) {
    await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  }
  await expectNoSidewaysScroll(site.heading("Kitimat"));
});

test("Consensus loads and fits the window", async ({ page, site }) => {
  await site.open();
  await site.show("consensus");
  await expect(page.getByRole("tablist", { name: "Choose a forecast day" })).toBeVisible();
  await expect(page.getByText(/^Tested on .* of real Kitimat weather$/i)).toBeVisible(); // its own download
  await expectNoSidewaysScroll(site.heading("Kitimat"));
});

test("Marine loads and fits the window", async ({ page, site }) => {
  await site.open();
  await site.show("marine");
  await expect(site.marineWarnings).toBeVisible();
  await expect(page.getByRole("img", { name: "Wind by hour" }).first()).toBeVisible();
  await expect(page).toHaveTitle(/^Douglas Channel/);
  await expectNoSidewaysScroll(site.heading("Douglas Channel"));
});

test("Places lists every place and fits the window", async ({ page, site }) => {
  await site.open();
  await site.showPlaces();
  const last = page.getByRole("button", { name: "Lakelse Lake", exact: true });
  await expect(last).toBeVisible();
  await expect(page.getByRole("searchbox", { name: "Search for a town or city" })).toBeVisible();
  await expectNoSidewaysScroll(last);
});

test("Settings opens, fits the window and closes", async ({ page, site }) => {
  await site.open();
  await page.getByRole("button", { name: "Settings" }).click();
  await expect(site.sheet.getByRole("group", { name: "Temperature" })).toBeVisible();
  await expectNoSidewaysScroll(site.sheet.getByRole("group", { name: "Temperature" }));
  await site.sheet.getByRole("button", { name: "Close" }).click();
  await expect(site.sheet).toBeHidden();
});

test("the test server gives nothing from outside web/ @desktop", async ({ baseURL }) => {
  // Sent raw: a browser would tidy the dots away first.
  const status = (path) =>
    new Promise((resolve, reject) => {
      const { hostname, port } = new URL(baseURL);
      httpRequest({ hostname, port, path }, (response) => resolve(response.resume().statusCode)).on("error", reject).end();
    });
  expect(await status("/app/index.html")).toBe(200);
  for (const path of ["/app/../README.md", "/app/..%2fREADME.md", "/app/%2e%2e/README.md", "/app//etc/passwd", "/README.md", "/app/%00", "/app/%"]) {
    expect(await status(path), path).toBeGreaterThanOrEqual(400);
  }
});
