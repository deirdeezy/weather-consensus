// Next 24 hours: each part of the day shows its Consensus strength ring, by the same rule as the hourly rings.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { decodeForecast } from "../../web/js/decode.js";
import { buildSkyStyle } from "../../web/js/sky.js";
import { DEFAULT_SETTINGS, unitsFromSettings } from "../../web/js/settings.js";
import { agreementForPart, splitDayParts, upcomingHours } from "../../web/js/format.js";
import { renderWeatherPage } from "../../web/js/render.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const FILE = "ios/WeatherConsensusTests/Fixtures/fixture-sample-agreement-kitimat-2026-11-28T0557Z.json";

test("each part of the next 24 hours shows its own strength ring, and tapping it opens that part", () => {
  const now = new Date("2026-11-28T05:57:00Z");
  const forecast = decodeForecast(JSON.parse(fs.readFileSync(path.join(ROOT, FILE), "utf8")));
  const units = unitsFromSettings(DEFAULT_SETTINGS);
  const state = { forecast, now, loading: false, settings: DEFAULT_SETTINGS, agreementDetails: [] };
  const html = renderWeatherPage(state, buildSkyStyle(forecast, now));
  const card = html.slice(html.indexOf('class="next24-list"'), html.indexOf('aria-label="Hour by hour"'));

  const parts = splitDayParts(upcomingHours(forecast.hourlyStrip, now), forecast.place, units.rain);
  const expected = parts.map((p) => agreementForPart(p, forecast.place.timeZone, forecast.sources)).filter(Boolean);
  assert.ok(expected.length > 0);
  const shown = [...card.matchAll(/data-ag-key="ag-(\d+)" aria-label="Consensus strength (\d+) percent/g)];
  assert.deepEqual(shown.map((m) => Number(m[2])), expected.map((d) => d.percent));
  assert.deepEqual(shown.map((m) => state.agreementDetails[Number(m[1])].title), expected.map((d) => d.title));
});
