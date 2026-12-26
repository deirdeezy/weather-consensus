import test from "node:test";
import { orbitSeat } from "../../web/js/orbit.js";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { decodeForecast } from "../../web/js/decode.js";
import { buildSkyStyle } from "../../web/js/sky.js";
import { DEFAULT_SETTINGS, unitsFromSettings } from "../../web/js/settings.js";
import { uiIcon } from "../../web/icons/weather-icons.js";
import { NBSP, formatAlertTime } from "../../web/js/format.js";
import { renderCertaintyTile, renderForecastHigh, waveLayout, waveLengths } from "../../web/js/waves.js";
import {
  renderSidebar,
  renderMobileTopBar,
  renderMobileTabBar,
  renderWeatherPage,
  renderModal,
} from "../../web/js/render.js";
import { renderSettingsSheet } from "../../web/js/settings-views.js";
import {
  RETRY_DELAYS_MS,
  OFFLINE_AGE_MS,
  retryQuietly,
  offlineStatusLine,
  createRefreshTriggers,
} from "../../web/js/refresh.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");

function makeSampleForecast({ withAlertText = true } = {}) {
  const baseTime = Date.parse("2026-12-22T18:00:00Z");
  const alertEvent = {
    type: "warning",
    priority: "high",
    colour: "yellow",
    description: "YELLOW WARNING - SNOWFALL",
    issued_at: "2026-12-22T15:00:00Z",
    expires_at: "2026-12-23T15:00:00Z",
    url: "https://weather.gc.ca/warnings/report_e.html?bc24",
  };
  if (withAlertText) {
    alertEvent.text = "Snowfall with total amounts of 15 to 25 cm.\n\nWhere:\nInland sections.";
    alertEvent.impact = "moderate";
    alertEvent.confidence = "high";
    alertEvent.area = "North Coast - inland sections";
  }

  return {
    schema_version: 1,
    place: {
      id: "kitimat",
      name: "Kitimat",
      lat: 54.0536,
      lon: -128.6336,
      elevation_m: 17,
      timezone: "America/Vancouver",
      truth_station: { network: "ECCC", id: "1064324", name: "Kitimat Forest Ave" },
      consensus_only: false,
    },
    issued_at: "2026-12-22T18:17:00Z",
    issue_date: "2026-12-22",
    fresh_data_at: "2026-12-22T18:15:00Z",
    stale: false,
    stale_after_hours: 6,
    weights_as_of: "2026-12-22",
    units: { temperature: "degC", precipitation: "mm", chance: "percent" },
    sources: [
      { id: "gem_seamless", label: "ECCC GEM" },
      { id: "ecmwf_ifs", label: "ECMWF IFS" },
      { id: "ukmo_seamless", label: "UK Met Office" },
    ],
    now: {
      observed_at: "2026-12-22T18:00:00Z",
      station: { id: "1064324", name: "Kitimat Forest Ave", network: "ECCC" },
      temp: -1.0,
      dew_point: -1.5,
      humidity: 95,
      wind_kmh: 5,
      wind_dir_deg: 180,
      pressure_kpa: 101.2,
      pressure_tendency: "steady",
      precip_1h_mm: 0.0,
      condition: { class: "cloudy", falling: false, cloud_pct: 90 },
    },
    today: {
      date: "2026-12-22",
      high: 0.0,
      low: -4.0,
      precip_mm: 0.0,
      condition: "cloudy",
    },
    hourly: {
      step_h: 1,
      time: Array.from({ length: 12 }, (_, i) => new Date(baseTime + i * 3600_000).toISOString()),
      // Hour 0: dry (10%, 0 mm)
      // Hour 1: 30% chance, 0.05 mm (< 0.1 mm -> chance only)
      // Hour 2: rain, 65% chance, 1.4 mm
      // Hour 3: snow, 80% chance, 2.0 mm (-> ≈2 cm)
      // Hour 4: trace snow, 25% chance (< 30%), 0.2 mm (>= 0.1 mm -> <1 cm, no chance %)
      condition: ["cloudy", "partly", "rain", "snow", "snow", "clear", "clear", "clear", "clear", "clear", "clear", "clear"],
      temp: [-1, 0, 1, -2, -3, -3, -4, -4, -5, -5, -5, -6],
      feels_like: [-2, -1, 0, -4, -5, -5, -6, -6, -7, -7, -7, -8],
      precip_chance: [10, 30, 65, 80, 25, 0, 0, 0, 0, 0, 0, 0],
      precip_mm: [0.0, 0.05, 1.4, 2.0, 0.2, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
      wind_kmh: Array(12).fill(5),
      cloud_pct: Array(12).fill(60),
      agreement: Array(12).fill(82),
      by_source: {
        gem_seamless: { temp: Array(12).fill(-1), precip_mm: Array(12).fill(0) },
        ecmwf_ifs: { temp: Array(12).fill(-1), precip_mm: Array(12).fill(0) },
        ukmo_seamless: { temp: Array(12).fill(-1), precip_mm: Array(12).fill(0) },
      },
    },
    days: Array.from({ length: 14 }, (_, idx) => {
      const d = new Date(Date.UTC(2026, 11, 23 + idx));
      const isoDate = d.toISOString().slice(0, 10);
      return {
        day: idx + 1,
        date: isoDate,
        high: -2.0 + idx * 0.2,
        low: -6.0,
        precip_mm: idx === 0 ? 5.0 : 0.0,
        precip_chance: idx === 0 ? 80 : 10,
        certainty: 87,
        tier: "High",
        condition: idx === 0 ? "snow" : "cloudy",
        weights: [
          { id: "ecmwf_ifs", weight: 0.45 },
          { id: "gem_seamless", weight: 0.35 },
          { id: "ukmo_seamless", weight: 0.20 },
        ],
        high_by_source: [
          { id: "ecmwf_ifs", high: -1.5, weight: 0.45 },
          { id: "gem_seamless", high: -2.2, weight: 0.35 },
          { id: "ukmo_seamless", high: -2.8, weight: 0.20 },
        ],
      };
    }),
    alerts: {
      source: "Environment and Climate Change Canada",
      credit: "Data Source: Environment and Climate Change Canada",
      licence_url: "https://eccc-msc.github.io/open-data/licence/readme_en/",
      product: "public city page alerts",
      site: "s0000756",
      site_name: "Kitimat",
      page_url: "https://weather.gc.ca/en/location/index.html?coords=54.054,-128.634",
      checked_at: "2026-12-22T18:10:00Z",
      file_sent_at: "2026-12-22T18:00:00Z",
      stale_after_minutes: 90,
      stale: false,
      check_verified: true,
      check_problem: null,
      note: "Repeated as sent.",
      events: [alertEvent],
      ended: [],
    },
    credits: [
      { text: "Weather data by Open-Meteo.com", licence: "CC BY 4.0", url: "https://open-meteo.com/" },
    ],
  };
}

test("1. Header About row / app menu uses the Cedar Sky app icon, not the three circles", () => {
  const settingsRoot = renderSettingsSheet({
    forecast: decodeForecast(makeSampleForecast()),
    settings: DEFAULT_SETTINGS,
    settingsStack: ["root"],
    now: new Date("2026-12-22T18:20:00Z"),
  });
  const brandCard = settingsRoot.match(/<button[^>]*class="set-brand-card"[\s\S]*?<\/button>/)?.[0];
  assert.ok(brandCard, "Settings About brand card should exist");
  assert.match(brandCard, /src="\.\/brand\/app-icon\.svg"/);
  assert.doesNotMatch(brandCard, /brand-circles/);
});

test("2. Quiet retries (2 s, 5 s, 15 s), visibilitychange/online triggers, >3h offline line, and Settings/About last error", async () => {
  assert.deepEqual([...RETRY_DELAYS_MS], [2000, 5000, 15000]);
  assert.equal(OFFLINE_AGE_MS, 3 * 3600_000);

  // Fails 2 times, succeeds on retry 2 (after 2s and 5s)
  const waited = [];
  let calls = 0;
  const result = await retryQuietly(
    async () => {
      calls += 1;
      if (calls < 3) throw new Error("HTTP 503");
      return "ok";
    },
    { sleep: async (ms) => waited.push(ms) }
  );
  assert.equal(result, "ok");
  assert.deepEqual(waited, [2000, 5000]);

  // Exhausts all 3 retries with delays 2s, 5s, 15s
  const allWaits = [];
  const errors = [];
  await assert.rejects(
    retryQuietly(
      async () => {
        throw new Error("offline");
      },
      {
        sleep: async (ms) => allWaits.push(ms),
        onAttemptError: (err, attempt) => errors.push([attempt, err.message]),
      }
    ),
    /offline/
  );
  assert.deepEqual(allWaits, [2000, 5000, 15000]);
  assert.equal(errors.length, 4);

  // visibilitychange and online re-trigger quiet refresh
  const listeners = { doc: {}, win: {} };
  const doc = {
    visibilityState: "hidden",
    addEventListener: (t, fn) => { listeners.doc[t] = fn; },
    removeEventListener: (t) => { delete listeners.doc[t]; },
  };
  const win = {
    addEventListener: (t, fn) => { listeners.win[t] = fn; },
    removeEventListener: (t) => { delete listeners.win[t]; },
  };
  const triggers = [];
  const dispose = createRefreshTriggers({ onTrigger: (src) => triggers.push(src), doc, win });
  listeners.doc.visibilitychange(); // hidden -> ignored
  assert.deepEqual(triggers, []);
  doc.visibilityState = "visible";
  listeners.doc.visibilitychange();
  listeners.win.online();
  assert.deepEqual(triggers, ["visibilitychange", "online"]);
  dispose();

  // Offline status line only when failing AND over 3 hours old
  const forecast = decodeForecast(makeSampleForecast());
  const freshAt = forecast.freshDataAt.getTime();
  assert.equal(offlineStatusLine(forecast, new Date(freshAt + 3 * 3600_000), true, "America/Vancouver"), null);
  assert.equal(offlineStatusLine(forecast, new Date(freshAt + 4 * 3600_000), false, "America/Vancouver"), null);
  const over3h = new Date(freshAt + 3 * 3600_000 + 1000);
  const expectedTime = formatAlertTime(forecast.freshDataAt, over3h, "America/Vancouver");
  const line = offlineStatusLine(forecast, over3h, true, "America/Vancouver");
  assert.equal(line, `Offline. Forecast from ${expectedTime}.`);

  // Weather page: no "Could not refresh" or "Showing the last saved forecast" for passing errors
  const sky = buildSkyStyle("day", "cloudy", "wide");
  const baseState = {
    places: [forecast.place],
    savedIds: ["kitimat"],
    selectedId: "kitimat",
    searchQuery: "",
    page: "weather",
    settings: DEFAULT_SETTINGS,
    forecast,
    backtest: null,
    loading: false,
    error: null,
    showingSaved: true,
    refreshFailed: true,
    lastError: { message: "HTTP 503", at: new Date("2026-12-22T18:30:00Z") },
    now: new Date(freshAt + 2 * 3600_000), // 2 hours old: no offline message
  };
  const recentFailHtml = renderWeatherPage(baseState, sky);
  assert.doesNotMatch(recentFailHtml, /Could not refresh|Showing the last saved forecast|Offline\. Forecast from/);

  const fourHoursLater = new Date(freshAt + 4 * 3600_000);
  const oldFailHtml = renderWeatherPage({ ...baseState, now: fourHoursLater }, sky);
  const expectedOldTime = formatAlertTime(forecast.freshDataAt, fourHoursLater, "America/Vancouver");
  assert.ok(oldFailHtml.includes(`Offline. Forecast from ${expectedOldTime}.`));

  // Last error shown in a small line at bottom of Settings and About
  for (const stack of [["root"], ["root", "about"]]) {
    const html = renderSettingsSheet({ ...baseState, settingsStack: stack }, sky);
    assert.match(html, /class="set-error-note">Last error: HTTP 503/);
  }
  const cleanSettings = renderSettingsSheet({ ...baseState, lastError: null, settingsStack: ["root"] }, sky);
  assert.doesNotMatch(cleanSettings, /set-error-note/);
});

test("3. The Consensus tab carries the live globe, coloured by tomorrow's sources", () => {
  const sidebar = renderSidebar({ places: [], savedIds: [], searchQuery: "", page: "consensus", settings: DEFAULT_SETTINGS });
  const tabbar = renderMobileTabBar("consensus", [{ c: "#FFC531", w: 0.6 }, { c: "#3FC8F0", w: 0.4 }]);
  for (const html of [sidebar, tabbar]) {
    assert.equal((html.match(/<canvas class="mind-icon"/g) || []).length, 1);
    assert.doesNotMatch(html, /cx="512" cy="602"/); // no three-circle mark
  }
  assert.match(tabbar, /#FFC531/);
});

test("4. Hour by hour: each hour has its icon, temperature, chance, snow and rain, and ring, over one wave; Dry has no drop", () => {
  const forecast = decodeForecast(makeSampleForecast());
  const now = new Date("2026-12-22T18:05:00Z");
  const sky = buildSkyStyle("day", "cloudy", "wide");
  const html = renderWeatherPage(
    {
      places: [forecast.place],
      savedIds: ["kitimat"],
      selectedId: "kitimat",
      searchQuery: "",
      page: "weather",
      settings: DEFAULT_SETTINGS,
      forecast,
      backtest: null,
      loading: false,
      error: null,
      now,
    },
    sky
  );
  const hourlySec = html.match(/<section[^>]*aria-label="Hour by hour"[\s\S]*?<\/section>/)?.[0];
  assert.ok(hourlySec);
  const items = hourlySec.split('<div class="ol-col"').slice(1);
  assert.equal(items.length, 12); // all the sample has

  // Hour 0: dry (10%, 0 mm) -> "Dry" as text only, with a weather icon, temperature and ring
  assert.match(items[0], /class="cond-icon"/);
  assert.match(items[0], /class="ol-temp">−1°/);
  assert.match(items[0], /class="ol-dry">Dry<\/span>/);
  assert.doesNotMatch(items[0], /class="ol-(rain|snow)"/);
  assert.match(items[0], /data-action="open-agreement"/);

  // Hour 2: rain, 65%, 1.4 mm. Hour 3: snow, 80%, 2.0 cm. Hour 4: snow, 25%, 0.2 cm.
  assert.match(items[1], /class="ol-chance">[\s\S]*?30%<\/span>/);
  assert.match(items[2], new RegExp(`65%<\\/span>[\\s\\S]*aria-label="1\\.4${NBSP}mm of rain"`));
  assert.match(items[3], new RegExp(`80%<\\/span>[\\s\\S]*aria-label="2\\.0${NBSP}cm of snow"`));
  assert.match(items[4], new RegExp(`25%<\\/span>[\\s\\S]*aria-label="0\\.2${NBSP}cm of snow"`));

  // One wave under all of them
  assert.equal((hourlySec.match(/class="ol-drift"/g) || []).length, 1);
});

test("The source lines start at staggered points, about half the room on a wide page", () => {
  const day = { high: 1, certainty: 86, highBySource: [0, 2, 1, 1, 5].map((high, i) => ({ id: String(i), high, weight: 0.2 })) };
  // Shared with ios/WeatherConsensusTests/SourceWavesTests.swift.
  assert.deepEqual(waveLengths(waveLayout(day), 900).map((v) => Math.round(v * 10) / 10), [802.8, 888.2, 826.4, 864.6, 850.0]);
  assert.ok(waveLengths(waveLayout(day), 150).every((v) => v > 119 && v <= 150));
});

test("5. The Certainty tile: logo and Adaptive Consensus on top, the sources circling the live globe with the number inside", () => {
  const forecast = decodeForecast(makeSampleForecast());
  const day = forecast.days[0];
  const units = unitsFromSettings(DEFAULT_SETTINGS);
  const html = renderCertaintyTile(day, { forecast, units, infoDay: 1 });

  assert.match(html, /certainty-tile-logo[\s\S]*Adaptive Consensus[\s\S]*data-action="open-forecast-high-info"[\s\S]*certainty-orbit/);
  const orbit = html.match(/data-share="(\d+)" data-key="[^"]+" data-sources="([^"]+)"/);
  assert.equal(orbit[1], "87");
  assert.deepEqual(JSON.parse(orbit[2].replaceAll("&quot;", '"')).map((s) => s.w), day.highBySource.map((h) => h.weight));
  assert.doesNotMatch(html, /source-waves-svg|mind-canvas/); // no lines on the main page (owner, 25 Dec 2026)
  // The picture is a canvas, so the words are on it for a screen reader.
  assert.match(html, /role="img" aria-label="Tomorrow’s high[^"]*Certainty 87%/);

  // Never 100, and no number where nothing was measured.
  assert.match(renderCertaintyTile({ ...day, certainty: 100 }, { forecast, units }), /data-share="99"/);
  assert.match(renderCertaintyTile({ ...day, certainty: null }, { forecast, units }), /data-share=""/);
});

test("5a. Every source has its own seat on the ring, evenly spaced, with the two heaviest well apart", () => {
  for (let count = 1; count <= 14; count++) {
    const seats = Array.from({ length: count }, (_, i) => orbitSeat(i, count));
    assert.deepEqual([...seats].sort((a, b) => a - b).map((s) => Math.round(s * count)), [...Array(count).keys()]);
    if (count < 5) continue;
    const gap = Math.abs(seats[1] - seats[0]);
    assert.ok(Math.min(gap, 1 - gap) >= 0.15, `${count} sources: ${gap}`);
  }
  // Shared with ios/WeatherConsensusTests/SourceWavesTests.swift.
  assert.deepEqual([...Array(9).keys()].map((i) => Math.round(orbitSeat(i, 9) * 9)), [0, 4, 8, 3, 7, 2, 6, 1, 5]);
  assert.deepEqual([...Array(6).keys()].map((i) => Math.round(orbitSeat(i, 6) * 6)), [0, 1, 2, 3, 4, 5]);
});

test("5b. The Consensus chart runs its lines into the live globe, not the logo", () => {
  const forecast = decodeForecast(makeSampleForecast());
  const day = forecast.days[0];
  let draw = null;
  const html = renderForecastHigh(day, { title: "Tomorrow’s high", large: true, forecast, units: unitsFromSettings(DEFAULT_SETTINGS), onPlot: (d) => { draw = d; } });
  for (const drawing of [html, draw(900)]) {
    assert.doesNotMatch(drawing, /source-wave-brand-mark/);
    const mind = JSON.parse(drawing.match(/class="mind-canvas" data-mind="([^"]+)"/)[1].replaceAll("&quot;", '"'));
    assert.deepEqual(mind.waves.map((w) => w.w), day.highBySource.map((h) => h.weight));
    const [, top, height] = drawing.match(/source-waves-svg[^>]*viewBox="0 (-?[\d.]+) \d+ ([\d.]+)"/).map(Number);
    assert.ok(Math.abs(top + height / 2 - mind.y) < 0.02);
  }
  assert.match(draw(900), /viewBox="0 -?[\d.]+ 900 /);
});

test("6. 14 days show the weekday with the date under it on every column (e.g. Wed over Dec 23)", () => {
  const forecast = decodeForecast(makeSampleForecast());
  const now = new Date("2026-12-22T18:05:00Z");
  const sky = buildSkyStyle("day", "cloudy", "wide");
  const html = renderWeatherPage(
    {
      places: [forecast.place],
      savedIds: ["kitimat"],
      selectedId: "kitimat",
      searchQuery: "",
      page: "weather",
      settings: DEFAULT_SETTINGS,
      forecast,
      backtest: null,
      loading: false,
      error: null,
      now,
    },
    sky
  );
  const wds = [...html.matchAll(/<span class="ol-head">([^<]+)<\/span>\s*<span class="ol-date">/g)].map((m) => m[1]);
  const dms = [...html.matchAll(/<span class="ol-date">([^<]+)<\/span>/g)].map((m) => m[1]);
  assert.equal(wds.length, 14);
  assert.equal(dms.length, 14);
  assert.equal(wds[0], "Tomorrow");
  assert.equal(dms[0], "Dec 23");
  assert.equal(wds[1], "Thu");
  assert.equal(dms[1], "Dec 24");
  assert.equal((html.match(/is-tomorrow/g) || []).length, 1);
});

test("7. Alert sheet shows full pre-wrap text with impact, confidence and area when present; unchanged without text", () => {
  const now = new Date("2026-12-22T18:20:00Z");
  const withText = decodeForecast(makeSampleForecast({ withAlertText: true }));
  const modalWithText = renderModal({
    forecast: withText,
    settings: DEFAULT_SETTINGS,
    now,
    modal: { type: "alert", index: 0 },
  });
  assert.match(modalWithText, /class="alert-detail-text">Snowfall with total amounts of 15 to 25 cm\.\n\nWhere:\nInland sections\.<\/div>/);
  assert.match(modalWithText, />Impact<\/span><span>moderate<\/span>/);
  assert.match(modalWithText, />Confidence<\/span><span>high<\/span>/);
  assert.match(modalWithText, />Area<\/span><span>North Coast - inland sections<\/span>/);
  assert.match(modalWithText, /alert-detail-link-secondary/);
  assert.match(modalWithText, /weather\.gc\.ca/);
  assert.doesNotMatch(modalWithText, /city page gives this headline/);

  // CSS sets white-space: pre-wrap on .alert-detail-text
  const css = fs.readFileSync(path.join(ROOT, "web", "css", "app.css"), "utf8");
  assert.match(css, /\.alert-detail-text\s*\{[^}]*white-space:\s*pre-wrap/s);

  // Without text: unchanged
  const withoutText = decodeForecast(makeSampleForecast({ withAlertText: false }));
  const modalWithoutText = renderModal({
    forecast: withoutText,
    settings: DEFAULT_SETTINGS,
    now,
    modal: { type: "alert", index: 0 },
  });
  assert.doesNotMatch(modalWithoutText, /alert-detail-text/);
  assert.doesNotMatch(modalWithoutText, />Impact<\/span>/);
  assert.match(modalWithoutText, /Environment Canada's city page gives this headline/);
  assert.match(modalWithoutText, /Read the full alert on weather\.gc\.ca/);
});

test("Wave-end fade-in keeps the glow discs faint (a 100% opacity end value painted them solid white over the logo)", () => {
  const css = fs.readFileSync(path.join(ROOT, "web", "css", "app.css"), "utf8");
  const frames = css.match(/@keyframes h-wave-appear \{[\s\S]*?\n\}/)[0];
  assert.doesNotMatch(frames, /opacity: 1/);
});
