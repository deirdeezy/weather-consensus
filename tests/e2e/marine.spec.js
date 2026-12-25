import { marine, marineWarning } from "./data.js";
import { DOWN, expect, MARINE, STALLED, test } from "./site.js";

const unavailable = "Marine data unavailable";
const gale = marineWarning("GALE WARNING");
const storm = marineWarning("STORM WARNING");

test("the forecast and a warning show", async ({ site }) => {
  site.files[MARINE] = marine({ official: { events: [gale] } });
  await site.openMarine();
  await expect(site.marineWarnings).toContainText("SAMPLE GALE WARNING");
  await expect(site.card("ECCC forecast")).toContainText("Wind northeasterly outflow 15 to 25 knots");
  await expect(site.card("Next 24 hours").getByRole("img", { name: "Wind by hour" })).toBeVisible();
});

for (const [what, events] of [["missing", undefined], ["null", null], ["unreadable", [{ name: "SAMPLE" }]]]) {
  test(`a file with its warnings ${what} is refused, not shown as clear @desktop`, async ({ page, site }) => {
    site.files[MARINE] = marine({ official: { events } });
    await site.openMarine();
    await expect(page.getByText(unavailable)).toBeVisible();
    await expect(site.marineWarnings).toContainText("Marine warnings not checked");
  });
}

test("a damaged newer file does not remove the warning on screen @desktop", async ({ site }) => {
  site.files[MARINE] = marine({ official: { events: [gale] } });
  await site.openMarine();
  await expect(site.marineWarnings).toContainText("SAMPLE GALE WARNING");
  await site.publish(MARINE, marine({ later: 60, official: { events: null } }));
  await site.minutes(1);
  await expect(site.marineWarnings).toContainText("SAMPLE GALE WARNING");
});

test("a failed first load recovers by itself @desktop", async ({ page, site }) => {
  site.files[MARINE] = DOWN;
  await site.openMarine();
  await expect(page.getByText(unavailable)).toBeVisible();
  await expect(site.marineWarnings).toContainText("Marine warnings not checked");
  delete site.files[MARINE];
  await site.minutes(1);
  await expect(site.card("ECCC forecast")).toContainText("Wind northeasterly outflow");
  await expect(page.getByText(unavailable)).toHaveCount(0);
  await expect(site.marineWarnings).toHaveCount(0);
});

test("a new warning shows while the page stays open", async ({ page, site }) => {
  await site.openMarine();
  await expect(page.getByText("Model file updated")).toBeVisible();
  await expect(site.marineWarnings).toHaveCount(0);
  await site.publish(MARINE, marine({ later: 60, official: { events: [storm] } }));
  await expect(site.marineWarnings).toContainText("SAMPLE STORM WARNING");
});

test("a stalled download does not stop later checks for warnings @desktop", async ({ page, site }) => {
  await site.openMarine();
  await expect(page.getByText("Model file updated")).toBeVisible();
  site.files[MARINE] = STALLED;
  await site.minutes(10);
  await expect.poll(() => site.timesAsked(MARINE)).toBe(2);
  site.files[MARINE] = marine({ later: 60, official: { events: [storm] } });
  await site.minutes(20);
  await site.minutes(1);
  await expect(site.marineWarnings).toContainText("SAMPLE STORM WARNING", { timeout: 1500 });
});

test("Marine loads when the weather file is failing @desktop", async ({ page, site }) => {
  site.files["/kitimat.json"] = DOWN;
  await site.open("?page=marine");
  await expect.poll(() => site.asked).toContain("/kitimat.json");
  await expect(page.getByText("Model file updated")).toBeVisible({ timeout: 1500 });
});

test("a trip date typed on the keyboard is kept while the page redraws around it @desktop", async ({ page, site }) => {
  await site.openMarine();
  await expect(page.getByText("Model file updated")).toBeVisible();
  // The computer decides whether the year or the month comes first: see what a spare field does.
  const spare = await page.evaluateHandle(() => {
    const input = Object.assign(document.createElement("input"), { type: "datetime-local", value: "2026-11-30T00:00" });
    document.body.append(input);
    input.focus();
    return input;
  });
  await page.keyboard.type("1202");
  const yearFirst = await spare.evaluate((input) => {
    input.remove();
    return input.value.startsWith("1202");
  });

  const launch = page.getByLabel("Launch");
  await expect(launch).toHaveValue(/^2026-11-30T/);
  await launch.focus();
  if (yearFirst) {
    await page.keyboard.type("2026"); // passes through the years 2, 20 and 202
    await page.keyboard.press("ArrowRight");
  }
  await page.keyboard.type("1202");
  await expect(launch).toHaveValue(/^2026-12-02T/);
  await site.publish(MARINE, marine({ later: 60, official: { events: [storm] } }));
  await expect(site.marineWarnings).toContainText("SAMPLE STORM WARNING");
  await expect(launch).toBeFocused();
  await expect(launch).toHaveValue(/^2026-12-02T/);
});

test.describe("a viewer in Toronto", () => {
  test.use({ timezoneId: "America/Toronto" });

  test("a trip time is read on the channel's clock @desktop", async ({ page, site }) => {
    // SAMPLE wind: hour 0 has 0 kt, hour 1 has 1 kt and so on, so the wind shown names the hour used.
    const doc = marine();
    doc.model.hours.forEach((hour, i) => Object.assign(hour, { wind: i * 1.852, gust: null, direction: null }));
    site.files[MARINE] = doc;
    await site.openMarine();
    await expect(page.getByText("Model file updated")).toBeVisible();
    // The browser's own time zone table says which hour 6 AM is, so the test holds whatever the rules in BC are.
    const hour = await page.evaluate(
      (times) => times.findIndex((t) => new Date(t * 1000).toLocaleString("sv-SE", { timeZone: "America/Vancouver" }) === "2026-12-01 06:00:00"),
      doc.model.hours.map((item) => item.time),
    );
    expect(hour).toBeGreaterThan(0);
    await page.getByLabel("Launch").fill("2026-12-01T06:00");
    await expect(site.card("Trip planner")).toContainText(new RegExp(`At launch\\s*${hour}\\skt`));
    await expect(page.getByLabel("Launch")).toHaveValue("2026-12-01T06:00");
  });
});
