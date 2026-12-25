import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { HOUR, climateDaily, dayStart, forecastURL, hoursOf, issueDate, iso } from "../../web/js/point/core.js";

const cases = JSON.parse(readFileSync(new URL("../fixtures/region/days.json", import.meta.url)));

test("a place's day is its own, on both daylight-saving changes too", () => {
  for (const { zone, at, date, start, hours } of cases) {
    const ms = Date.parse(at);
    assert.equal(issueDate(ms, zone), date, `${zone} ${at}`);
    assert.equal(dayStart(ms, zone), Date.parse(start), `${zone} ${at}`);
    assert.equal(hoursOf(date, zone).length, hours, `${zone} ${at}`);
  }
});

test("a high counts on the day it happens", () => {
  // London, 6 AM on 4 July: was counted on the 3rd. Honolulu, 9 PM on 25 December: was counted on the 26th.
  for (const [zone, peak, day] of [["Europe/London", "2026-07-04T05:00Z", "2026-07-04"], ["Pacific/Honolulu", "2026-12-26T07:00Z", "2026-12-25"]]) {
    const first = Date.parse(peak) - 36 * HOUR;
    const time = Array.from({ length: 96 }, (_, i) => iso(first + i * HOUR).slice(0, 16));
    const rows = climateDaily({ time, temperature_2m: time.map(t => t + "Z" === peak ? 20 : 5) }, false, zone);
    assert.deepEqual(rows.filter(r => r.tmax === 20).map(r => r.date), [day], zone);
  }
});

test("the request asks for the place's own days", () => {
  const q = new URL(forecastURL("51.51", "-0.13", "2026-10-23", "Europe/London")).searchParams;
  assert.equal(q.get("start_hour"), "2026-10-22T23:00");
  assert.equal(q.get("end_hour"), "2026-11-07T00:00");
});
