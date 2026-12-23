// The readings panels: honest wind, rain so far, dials, the sun's place and the moon's shape.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { decodeForecast } from "../../web/js/decode.js";
import { DEFAULT_SETTINGS, unitsFromSettings } from "../../web/js/settings.js";
import { NBSP } from "../../web/js/format.js";
import { pressureShare, rainFact, renderReadingsPanel, waterLevel, windReading } from "../../web/js/readings.js";
import { drawMoon, moonPixels, sunlight } from "../../web/js/moon.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const file = JSON.parse(fs.readFileSync(path.join(ROOT, "ios/WeatherConsensusTests/Fixtures/fixture-sample-agreement-kitimat-2026-11-28T0557Z.json"), "utf8"));
const units = unitsFromSettings(DEFAULT_SETTINGS);
const TZ = "America/Vancouver";
const kmh = "kilometresPerHour";

test("water and pressure dials follow the values", () => {
  assert.equal(waterLevel(0), 0);
  assert.equal(waterLevel(null), 0);
  assert.ok(Math.abs(waterLevel(0.8) - 0.283) < 0.001);
  assert.equal(waterLevel(10), 1);
  assert.equal(waterLevel(50), 1);
  assert.equal(pressureShare(98), 0);
  assert.equal(pressureShare(101), 0.5);
  assert.equal(pressureShare(110), 1);
});

test("a forecast wind always says Forecast, a measured one never does", () => {
  const hour = { windKMH: 3, windDirDeg: 45 };
  assert.deepEqual(windReading({ windKMH: null }, hour, kmh), { value: `3${NBSP}km/h`, calm: false, to: 225, fact: "Forecast, NE", forecast: true });
  assert.equal(windReading({ windKMH: null }, { windKMH: 0, windDirDeg: 45 }, kmh).fact, "Forecast");
  assert.equal(windReading({ windKMH: null }, null, kmh).value, null);
  const measured = windReading({ windKMH: 12, windDirDeg: 180, gustKMH: 25 }, hour, kmh);
  assert.equal(measured.fact, "S · gusts 25");
  assert.equal(measured.to, 0);
  const calm = windReading({ windKMH: 0, windDirDeg: 180 }, hour, kmh);
  assert.ok(calm.calm && calm.to === null && calm.fact === null && !calm.forecast);
});

test("the forecast hour keeps its wind direction", () => {
  const raw = structuredClone(file);
  raw.hourly.wind_kmh = raw.hourly.time.map(() => 9);
  raw.hourly.wind_dir_deg = raw.hourly.time.map(() => 45);
  assert.equal(decodeForecast(raw).hourlyStrip[0].windDirDeg, 45);
});

test("rain so far says since when the station's day has just restarted", () => {
  const since = new Date("2026-12-23T06:00:00Z"); // 11 PM on Dec 22 in Kitimat
  assert.equal(rainFact({ precipSoFarMM: 0.2, soFarSince: since }, new Date("2026-12-23T06:30:00Z"), TZ, "millimetres"), `0.2${NBSP}mm since 11 PM`);
  assert.equal(rainFact({ precipSoFarMM: 4.8, soFarSince: since }, new Date("2026-12-23T20:00:00Z"), TZ, "millimetres"), `4.8${NBSP}mm today`);
  assert.equal(rainFact({ precipSoFarMM: null, soFarSince: since }, since, TZ, "millimetres"), null);
});

test("the sun is on its path by day, below the line after sunset and before sunrise", () => {
  const at = (iso) => renderReadingsPanel(decodeForecast(file), new Date(iso), units);
  assert.match(at("2026-11-28T20:00:00Z"), /class="sun-up"/);
  assert.match(at("2026-11-28T05:57:00Z"), /class="sun-after-sunset"/);
  assert.match(at("2026-11-28T12:00:00Z"), /class="sun-before-sunrise"/);
  const north = structuredClone(file);
  north.place.lat = 78;
  const polar = renderReadingsPanel(decodeForecast(north), new Date("2026-11-28T20:00:00Z"), units);
  assert.match(polar, /Sun stays down/);
  assert.doesNotMatch(polar, /Sunrise/);
});

test("the moon is lit on the right while growing and on the left while shrinking", () => {
  const edge = Math.sqrt(1 - 0.95 ** 2);
  assert.deepEqual([sunlight(0.95, edge, 66), sunlight(-0.95, edge, 66)], [1, 0]);
  assert.deepEqual([sunlight(0.95, edge, 294), sunlight(-0.95, edge, 294)], [0, 1]);
  assert.equal(sunlight(0, 1, 180), 1);
  assert.equal(sunlight(0, 1, 0), 0);
});

test("the moon turns: the ground moves right, comes back after one turn, and the phase stays put", () => {
  const width = 360, height = 180, map = new Uint8Array(width * height).fill(200);
  for (let row = 0; row < height; row++) map.fill(0, row * width + 175, row * width + 186); // one dark stripe, facing us
  const pixels = moonPixels(100, 90, width, height);
  const frame = (turn) => { const out = new Uint8ClampedArray(100 * 100 * 4); drawMoon(out, pixels, map, width, turn); return out; };
  const red = (out, x) => out[(50 * 100 + x) * 4];
  const [start, eighth, whole] = [frame(0), frame(1 / 8), frame(1)];
  assert.deepEqual(whole, start);
  assert.ok(red(start, 53) < red(start, 85) - 60, "the stripe starts in the middle");
  assert.ok(red(eighth, 85) < red(eighth, 60) - 60, "an eighth of a turn later it is on the right");
  assert.ok(red(eighth, 20) < 70 && red(start, 20) < 70, "the dark half stays dark");
});

test("a place with no reading shows this hour's forecast, and every dial says so", () => {
  const raw = structuredClone(file);
  delete raw.now;
  const html = renderReadingsPanel(decodeForecast(raw), new Date(file.hourly.time[0]), units);
  const labels = [...html.matchAll(/class="instrument" role="img" aria-label="([^"]+)"/g)].map((m) => m[1]);
  assert.equal(labels.length, 4);
  for (const label of labels) assert.match(label, /Forecast/);
  assert.doesNotMatch(html, /Last hour|Humidity|Pressure/);
  assert.match(html, /Sunrise/);
});

test("snow alone shows cm and a drift, rain keeps mm and water", () => {
  const raw = structuredClone(file);
  Object.assign(raw.now, { precip_1h_mm: 2.8, precip_so_far_mm: 14.5, snow_1h_cm: 2.8, snow_so_far_cm: 14.5 });
  const at = new Date(raw.now.observed_at);
  const snow = renderReadingsPanel(decodeForecast(raw), at, units);
  assert.match(snow, new RegExp(`aria-label="Last hour, Snow, ≈3${NBSP}cm, ≈15${NBSP}cm today"`));
  assert.match(snow, /snow-drift/);
  delete raw.now.snow_1h_cm;
  const rain = renderReadingsPanel(decodeForecast(raw), at, units);
  assert.match(rain, new RegExp(`aria-label="Last hour, 2.8${NBSP}mm, ≈15${NBSP}cm today"`));
  assert.doesNotMatch(rain, /snow-drift/);
});
