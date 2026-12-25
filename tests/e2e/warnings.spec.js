import { alerts, forecast, warning } from "./data.js";
import { DOWN, expect, test } from "./site.js";

const kitimat = "/kitimat.json";

test("an active warning shows and its sheet opens and closes", async ({ site }) => {
  site.files[kitimat] = forecast({ alerts: alerts([warning("SNOWFALL WARNING", { text: "SAMPLE full text of the warning." })]) });
  await site.open();
  const banner = site.alerts.getByRole("button", { name: "SAMPLE SNOWFALL WARNING" });
  for (const close of ["Close", "Done"]) {
    await banner.click();
    await expect(site.sheet.getByText("SAMPLE full text of the warning.")).toBeVisible();
    await site.sheet.getByRole("button", { name: close }).click();
    await expect(site.sheet).toBeHidden();
  }
  await expect(banner).toBeVisible();
});

test("a warning that ends while its sheet is open closes it, and the other one stays", async ({ site }) => {
  site.files[kitimat] = forecast({ alerts: alerts([warning("WIND WARNING", { expires: 3 }), warning("RAIN WARNING")]) });
  await site.open();
  await site.alerts.getByRole("button", { name: "SAMPLE WIND WARNING" }).click();
  await site.minutes(2);
  await expect(site.sheet.getByText("SAMPLE WIND WARNING")).toBeVisible();
  await site.minutes(1);
  await expect(site.sheet).toBeHidden();
  await expect(site.alerts.getByRole("button", { name: "SAMPLE WIND WARNING" })).toHaveCount(0);
  await site.alerts.getByRole("button", { name: "SAMPLE RAIN WARNING" }).click();
  await expect(site.sheet.getByText("SAMPLE RAIN WARNING")).toBeVisible();
});

test("a null alerts field says not checked @desktop", async ({ site }) => {
  site.files[kitimat] = forecast({ alerts: null });
  await site.open();
  await expect(site.alerts).toContainText("not checked");
});

// docs/JSON_SCHEMA.md: the field is left out only where Environment Canada has no page, such as Yuma.
test("a place Environment Canada does not cover shows no alerts notice @desktop", async ({ site }) => {
  site.files[kitimat] = forecast({ alerts: undefined });
  await site.open();
  await expect(site.reading("2°C")).toBeVisible();
  await expect(site.alerts).toHaveCount(0);
});

test("a check that grows old while the page is open says so @desktop", async ({ site }) => {
  await site.open();
  await expect(site.reading("2°C")).toBeVisible();
  await expect(site.alerts).toHaveCount(0); // checked, nothing in effect
  site.files[kitimat] = DOWN;
  await site.minutes(90);
  await expect(site.alerts).toContainText("not checked since");
});

test("a warning in a newer file shows without a reload", async ({ site }) => {
  await site.open();
  await expect(site.reading("2°C")).toBeVisible();
  await expect(site.alerts).toHaveCount(0);
  await site.publish(kitimat, forecast({ issued: 5, alerts: alerts([warning("STORM WARNING", { issued: 4 })], { checked: 5 }) }));
  await expect(site.alerts.getByRole("button", { name: "SAMPLE STORM WARNING" })).toBeVisible();
});

test("each warning card takes its Environment Canada colour", async ({ site }) => {
  const names = { yellow: "rgb(245, 197, 66)", orange: "rgb(240, 138, 60)", red: "rgb(255, 98, 89)", none: "rgb(201, 214, 234)" };
  site.files[kitimat] = forecast({ alerts: alerts(Object.keys(names).map((c) => ({ ...warning(`${c.toUpperCase()} CARD`), colour: c === "none" ? null : c }))) });
  await site.open();
  for (const [name, colour] of Object.entries(names)) {
    await expect(site.alerts.getByRole("button", { name: `SAMPLE ${name.toUpperCase()} CARD` })).toHaveCSS("border-top-color", colour);
  }
});
