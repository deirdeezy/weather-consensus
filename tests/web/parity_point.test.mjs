import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { splitReply, forecastURL, climateDaily, loadSources } from "../../web/js/point/core.js";
import { feelsLike } from "../../web/js/point/hourly.js";
import { skyHours } from "../../web/js/point/days.js";
import { buildDocument } from "../../web/js/point/document.js";
import { decodeForecast } from "../../web/js/decode.js";

const dir = new URL("../fixtures/parity/", import.meta.url);
const read = file => JSON.parse(readFileSync(new URL(file, dir)));
const stems = readdirSync(dir).filter(f => f.endsWith(".json") && !f.endsWith(".meta.json") && !f.endsWith(".expected.json"))
  .map(f => f.slice(0, -5));
assert.ok(stems.length >= 3);
// Swift permits a one-decimal rounding step for precipitation (different summation orders).
// Compare every key, array slot and null; other numeric fields use a stricter tolerance.
function compare(actual, expected, path = "") {
  if (typeof expected === "number") {
    const tolerance = /\.precip_(mm|rest_mm)(\.|$)/.test(path) ? 0.1 + 1e-9 : 1e-9;
    assert.ok(typeof actual === "number" && Math.abs(actual - expected) <= tolerance,
      `${path}: ${actual} vs ${expected}`);
  } else if (expected !== null && typeof expected === "object") {
    assert.equal(Array.isArray(actual), Array.isArray(expected), path);
    assert.deepEqual(Object.keys(actual).sort(), Object.keys(expected).sort(), path);
    for (const key of Object.keys(expected)) compare(actual[key], expected[key], path + "." + key);
  } else assert.equal(actual, expected, path);
}

for (const stem of stems) {
  const meta = read(stem + ".meta.json");
  const reply = read(stem + ".json");
  const split = splitReply(reply);
  const issued = Date.parse(meta.issued_at);
  const point = { id: "point", name: meta.name ?? "Smithers", lat: +meta.lat, lon: +meta.lon,
    timeZone: meta.timezone ?? "America/Vancouver" };
  const expected = part => read(stem + "." + part + ".expected.json");
  const build = k => buildDocument(split, point, reply.elevation, meta.runs, issued, { skyK: k });
  test(stem + " request and all model series", () => {
    assert.deepEqual({ url: forecastURL(meta.lat, meta.lon, meta.issue_date, point.timeZone), sources: split }, expected("request"));
  });
  test(stem + " climate days, both rain windows", () => {
    const actual = Object.fromEntries(Object.entries(split).map(([id, series]) =>
      [id, { default: climateDaily(series, false, point.timeZone), hour_ending: climateDaily(series, true, point.timeZone) }]));
    compare(actual, expected("daily"));
  });
  test(stem + " daily forecast", () => {
    const { days, sources, newest_run_at } = build();
    compare({ sources, newest_run_at, days: days.map(({condition, snow_share, sky_breaks, ...day}) => day) }, expected("days"));
  });
  test(stem + " hourly, blocks and today", () => {
    const { hourly, blocks, today } = build();
    compare({ hourly, blocks, today }, expected("hourly"));
  });
  test(stem + " conditions and daylight", () => {
    const doc = build(meta.sky_breaks_k);
    const fields = ({day, date, condition, snow_share, sky_breaks}) =>
      ({day, date, condition, ...(snow_share != null && {snow_share}), ...(sky_breaks && { sky_breaks })});
    const sources = loadSources(split, meta.runs, issued);
    const sky = doc.days.map(({day, date}) => ({day, date, ...skyHours(sources, date, point)}));
    compare({ hourly: doc.hourly.condition, blocks: doc.blocks.condition, today: doc.today.condition,
      days: doc.days.map(fields), days_without_k: build().days.map(fields), sky }, expected("conditions"));
  });
  test(stem + " complete published shape and app credits", () => {
    const doc = build(meta.sky_breaks_k);
    const python = expected("document");
    assert.ok(Array.isArray(python.credits));
    const decoded = decodeForecast(doc);
    assert.equal(decoded.days.length, 14);
    assert.equal(decoded.hourlyStrip.length, 64);
    const open = {text: "Weather data by Open-Meteo.com", licence: "CC BY 4.0", url: "https://open-meteo.com/",
      licence_url: "https://creativecommons.org/licenses/by/4.0/"};
    const summary = "Point forecasts average Open-Meteo model data in this app.";
    const uk = {text: summary + " Forecast data including UK Met Office inputs are shared under CC BY-SA 4.0.",
      licence: "CC BY-SA 4.0", url: "https://open-meteo.com/en/docs/ukmo-api",
      licence_url: "https://creativecommons.org/licenses/by-sa/4.0/"};
    const hasUk = decoded.sources.some(s => s.id === "ukmo_seamless");
    assert.deepEqual(doc.credits, [open, hasUk ? uk : {...open, text: summary}]);
    compare({...doc, credits: []}, {...python, credits: []});
  });
}

test("wind chill and humidex match the Swift boundary cases", () => {
  assert.ok(Math.abs(feelsLike(-5, 20, 70) + 11.55140381207343) < 1e-6);
  assert.ok(Math.abs(feelsLike(10, 5, 50) - 9.755) < 0.02); // owner, 30 Nov 2026: 10 °C or below
  assert.ok(Math.abs(feelsLike(10, 5, 50, true) - 9.755115709161835) < 0.02); // the US range reaches 10 °C (50 °F)
  assert.ok(Math.abs(feelsLike(5, 4.9, 50) - feelsLike(5, 5, 50)) < 0.05); // light wind joins up
  assert.equal(feelsLike(15, 20, 50), 15);
  assert.ok(Math.abs(feelsLike(30, 10, 70) - 41.21748180480476) < 1e-6);
  assert.equal(feelsLike(25, 10, 10), 25);
});
