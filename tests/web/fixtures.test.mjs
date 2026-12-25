import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  decodeForecast,
  decodePlacesCatalogue,
  ForecastDecodeError,
} from "../../web/js/decode.js";
import { solarTimes, moonPhase } from "../../web/js/astronomy.js";
import { skyStyleFor } from "../../web/js/sky.js";
import {
  freshnessInfo,
  feelsLikeFrom,
  feelsLikeLine,
  isAlertCheckGood,
  activeAlerts,
  safeEcccUrl,
  daySummarySentence,
  splitDayParts,
  ribbonDryMarks,
} from "../../web/js/format.js";
import { renderWeatherPage, renderModal } from "../../web/js/render.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");

function collectPlaceFixtures(dir) {
  const fullDir = path.join(ROOT, dir);
  const files = fs.readdirSync(fullDir).filter((f) => f.endsWith(".json")).sort();
  const out = [];
  for (const file of files) {
    const raw = JSON.parse(fs.readFileSync(path.join(fullDir, file), "utf8"));
    if (raw && typeof raw === "object" && raw.schema_version === 1 && raw.place && Array.isArray(raw.days)) {
      out.push({ label: `${dir}/${file}`, raw });
    }
  }
  return out;
}

const ALL_FIXTURES = [
  ...collectPlaceFixtures("ios/WeatherConsensusTests/Fixtures"),
  ...collectPlaceFixtures("ios/WeatherConsensus/PreviewContent"),
];

test("discovers published JSON fixtures from Fixtures and PreviewContent", () => {
  assert.ok(ALL_FIXTURES.length >= 15, `expected at least 15 place fixtures, found ${ALL_FIXTURES.length}`);
});

for (const { label, raw } of ALL_FIXTURES) {
  test(`decodes and renders ${label}`, () => {
    const forecast = decodeForecast(raw);
    assert.equal(forecast.schemaVersion, 1);
    assert.ok(forecast.place.id.length > 0);
    assert.ok(forecast.place.name.length > 0);
    assert.ok(forecast.days.length > 0);

    for (const day of forecast.days) {
      if (day.certainty != null) {
        assert.ok(day.certainty >= 0 && day.certainty <= 99, `certainty must be capped at 99: ${day.certainty}`);
      }
    }
    for (const hour of forecast.hourlyStrip) {
      if (hour.agreement != null) {
        assert.ok(hour.agreement >= 0 && hour.agreement <= 99, `agreement must be capped at 99: ${hour.agreement}`);
      }
    }

    const now = new Date(forecast.issuedAt.getTime() + 20 * 60_000);
    const sky = skyStyleFor(forecast, now);
    const state = {
      forecast,
      now,
      loading: false,
      error: null,
      expandedDay: forecast.days[0]?.day ?? null,
      nowTilesExpanded: true,
      agreementDetails: [],
      modal: null,
    };
    const html = renderWeatherPage(state, sky);
    assert.ok(html.includes(forecast.place.name));
    assert.ok(html.includes("14-day forecast"));
    assert.ok(!html.includes("\u2014"), "rendered HTML must not contain em dashes");
    // No user-facing "blend" / "blends" / "blended"
    const visibleText = html.replace(/<[^>]+>/g, " ");
    assert.ok(!/\bblends?\b|\bblended\b/i.test(visibleText), `rendered text must not say blend in ${label}`);
    // No drop icon directly before Dry
    assert.ok(!/<svg[^>]*>[\s\S]*?<\/svg>\s*Dry\b/.test(html), `must not show an icon beside Dry in ${label}`);

    // Verify modals render cleanly too
    for (const modal of [
      { type: "credits" },
      { type: "certainty-info" },
      { type: "day-consensus", day: forecast.days[0].day },
    ]) {
      const mHtml = renderModal({ ...state, modal });
      assert.ok(mHtml.includes("modal-sheet"));
      assert.ok(!mHtml.includes("\u2014"));
    }
  });
}

test("rejects unsupported schema_version", () => {
  assert.throws(
    () => decodeForecast({ schema_version: 2, place: { id: "x", name: "X" }, issued_at: "2026-11-29T00:00:00Z" }),
    (err) => err instanceof ForecastDecodeError && err.code === "unsupportedSchemaVersion"
  );
});

test("decodes places.json catalogue", () => {
  const cat = decodePlacesCatalogue({
    version: 1,
    places: [
      { id: "kitimat", name: "Kitimat", lat: 54.05, lon: -128.63, timezone: "America/Vancouver", station_checked: true },
    ],
  });
  assert.equal(cat.length, 1);
  assert.equal(cat[0].id, "kitimat");
  assert.equal(cat[0].stationChecked, true);
});

test("feels like computes wind chill and humidex", () => {
  const wc = feelsLikeFrom(-2, 20, -4);
  assert.equal(wc.kind, "windChill");
  assert.ok(wc.value < -2);
  assert.ok(feelsLikeLine(wc).includes("wind chill"));

  const hx = feelsLikeFrom(28, 5, 22);
  assert.equal(hx.kind, "humidex");
  assert.ok(hx.value > 28);
  assert.ok(feelsLikeLine(hx).includes("humidex"));

  const air = feelsLikeFrom(15, 10, 6);
  assert.equal(air.kind, "air");
  assert.equal(air.value, 15);
});

test("freshness marks stale data when past stale_after_hours", () => {
  const base = new Date("2026-11-29T12:00:00Z");
  const forecast = {
    issuedAt: base,
    freshDataAt: base,
    stale: false,
    staleAfterHours: 6,
  };
  const fresh = freshnessInfo(forecast, new Date("2026-11-29T14:30:00Z"));
  assert.equal(fresh.isStale, false);
  assert.equal(fresh.headerText, "Updated 2 hours ago");

  const stale = freshnessInfo(forecast, new Date("2026-11-29T20:00:00Z"));
  assert.equal(stale.isStale, true);
  assert.ok(stale.headerText.includes("Updated 8 hours ago"));
  assert.ok(stale.headerText.includes("Waiting for newer data"));
});

test("solarTimes and moonPhase produce sensible values", () => {
  const winter = new Date("2026-11-29T20:00:00Z");
  const sun = solarTimes(winter, 54.0536, -128.6336, "America/Vancouver");
  assert.equal(sun.kind, "normal");
  assert.ok(sun.sunrise < sun.sunset);

  // Total solar eclipse 2024-04-08 was a new moon; total lunar eclipse 2025-03-14 was a full moon
  const newMoon = moonPhase(new Date("2024-04-08T18:18:00Z"));
  assert.equal(newMoon.name, "New moon");
  const fullMoon = moonPhase(new Date("2025-03-14T06:58:00Z"));
  assert.equal(fullMoon.name, "Full moon");
});

test("alerts safety rule rejects stale or incomplete checks and filters non-ECCC URLs", () => {
  const sampleRaw = JSON.parse(
    fs.readFileSync(
      path.join(ROOT, "ios/WeatherConsensus/PreviewContent/preview-sample-alerts-incomplete-kitimat-2026-11-30.json"),
      "utf8"
    )
  );
  const f = decodeForecast(sampleRaw);
  const clock = new Date("2026-11-30T18:20:00Z");
  assert.equal(isAlertCheckGood(f.alerts, clock), false);
  assert.ok(activeAlerts(f.alerts, clock).length >= 1);

  assert.equal(safeEcccUrl("https://weather.gc.ca/en/location/index.html"), "https://weather.gc.ca/en/location/index.html");
  assert.equal(safeEcccUrl("http://weather.gc.ca/en/"), null);
  assert.equal(safeEcccUrl("https://example.com/alert"), null);
});

test("daySummarySentence, splitDayParts and ribbonDryMarks work on beta fixture", () => {
  const raw = JSON.parse(
    fs.readFileSync(
      path.join(ROOT, "ios/WeatherConsensusTests/Fixtures/fixture-sample-agreement-kitimat-2026-11-28T0557Z.json"),
      "utf8"
    )
  );
  const f = decodeForecast(raw);
  const now = new Date("2026-11-28T06:00:00Z");
  const parts = splitDayParts(f.hourlyStrip, f.place);
  assert.equal(parts.length, 4);
  const sentence = daySummarySentence(f.hourlyStrip, f.place.timeZone);
  assert.ok(typeof sentence === "string" && sentence.length > 0);
  const marks = ribbonDryMarks(["none", "none", "none", "light", "none", "none"], null);
  assert.equal(marks.length, 2);
});
