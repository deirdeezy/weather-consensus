import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { decodeForecast } from "../../web/js/decode.js";
import { buildSkyStyle } from "../../web/js/sky.js";
import { DEFAULT_SETTINGS, unitsFromSettings } from "../../web/js/settings.js";
import { uiIcon } from "../../web/icons/weather-icons.js";
import { NBSP, formatAlertTime } from "../../web/js/format.js";
import { renderWeightedConsensusWaves, waveLayout, waveLengths } from "../../web/js/waves.js";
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

test("3. Consensus nav icon is the coloured three-circle consensus mark in sidebar and phone tab bar", () => {
  const icon = uiIcon("nav-consensus", 20);
  assert.equal((icon.match(/<circle\b/g) || []).length, 3);
  assert.match(icon, /cx="406"\s+cy="418"/);
  assert.match(icon, /cx="618"\s+cy="418"/);
  assert.match(icon, /cx="512"\s+cy="602"/);
  // Owner (22 Dec): the tab icon keeps the logo's own colours.
  assert.match(icon, /#FFC531/);
  assert.match(icon, /#FF6B6B/);
  assert.match(icon, /#3FC8F0/);

  const sidebar = renderSidebar({ places: [], savedIds: [], searchQuery: "", page: "consensus", settings: DEFAULT_SETTINGS });
  const tabbar = renderMobileTabBar("consensus");
  assert.ok(sidebar.includes('cx="512" cy="602"'));
  assert.ok(tabbar.includes('cx="512" cy="602"'));
});

test("4. Hour by hour shows time, weather icon, temp, precip (>=30% / >=0.1 mm / cm for snow), smaller ring, and Dry without drop icon", () => {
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
  const items = hourlySec.match(/<div class="hourly-h-item">[\s\S]*?<\/div>/g) || [];
  assert.equal(items.length, 12);

  // Hour 0: dry (10%, 0 mm) -> Dry text only, NO drop icon, has weather icon, temp, compact 26px ring
  assert.match(items[0], /class="cond-icon"/);
  assert.match(items[0], /class="hourly-h-temp">−1°/);
  assert.match(items[0], /class="hourly-h-dry">Dry<\/span>/);
  assert.doesNotMatch(items[0], /class="hourly-h-chance"/);
  assert.doesNotMatch(items[0], /<svg[^>]*>[\s\S]*?<\/svg>\s*Dry\b/);
  assert.match(items[0], /agree-badge is-compact/);
  assert.match(items[0], /width="26" height="26"/);

  // Hour 1: 30% chance, 0.05 mm (< 0.1 mm) -> chance shown, no amount
  assert.match(items[1], /class="hourly-h-chance">30%<\/span>/);
  assert.doesNotMatch(items[1], /class="hourly-h-amount"/);

  // Hour 2: rain, 65%, 1.4 mm
  assert.match(items[2], /class="hourly-h-chance">65%<\/span>/);
  assert.match(items[2], new RegExp(`class="hourly-h-amount">1\\.4${NBSP}mm<\\/span>`));

  // Hour 3: snow, 80%, 2.0 mm -> cm
  assert.match(items[3], /class="hourly-h-chance">80%<\/span>/);
  assert.match(items[3], new RegExp(`class="hourly-h-amount">≈2${NBSP}cm<\\/span>`));

  // Hour 4: snow, 25% (<30%), 0.2 mm (>=0.1 mm) -> cm shown, chance omitted
  assert.doesNotMatch(items[4], /class="hourly-h-chance"/);
  assert.match(items[4], new RegExp(`class="hourly-h-amount">&lt;1${NBSP}cm<\\/span>`));
});

test("The source lines start at staggered points, about half the room on a wide page", () => {
  const day = { high: 1, certainty: 86, highBySource: [0, 2, 1, 1, 5].map((high, i) => ({ id: String(i), high, weight: 0.2 })) };
  // Shared with ios/WeatherConsensusTests/SourceWavesTests.swift.
  assert.deepEqual(waveLengths(waveLayout(day), 900).map((v) => Math.round(v * 10) / 10), [398.8, 483.3, 422.1, 459.9, 445.5]);
  assert.ok(waveLengths(waveLayout(day), 150).every((v) => v > 119 && v <= 150));
});

test("5. The waves feed the thinking mind; the tile has the Certainty ring alone, then the logo, Adaptive consensus and its i", () => {
  const forecast = decodeForecast(makeSampleForecast());
  const html = renderWeightedConsensusWaves(forecast.days[0], {
    title: "Tomorrow’s high",
    noStation: false,
    forecast,
    units: unitsFromSettings(DEFAULT_SETTINGS),
    infoDay: 1,
  });

  // The thinking mind where the lines meet; the three-circle logo is in the tile (owner, 23 Dec)
  assert.match(html, /class="source-wave-brand-mark"/);
  const mind = JSON.parse(html.match(/class="mind-canvas" data-mind="([^"]+)"/)[1].replaceAll("&quot;", '"'));
  assert.equal(mind.waves.length, forecast.days[0].highBySource.length);
  assert.deepEqual(mind.waves.map((w) => w.w), forecast.days[0].highBySource.map((h) => h.weight));
  assert.match(html, /weighted-consensus-logo[^>]*>.*source-wave-brand-mark[\s\S]*Adaptive consensus/);
  // The meeting point sits at the drawing's vertical centre, so it lines up with the Certainty tile.
  const [, top, height] = html.match(/viewBox="0 (-?[\d.]+) \d+ ([\d.]+)"/).map(Number);
  assert.ok(Math.abs(top + height / 2 - mind.y) < 0.02);
  assert.equal((html.match(/<svg/g) || []).length, 4); // waves, ring, logo, i button
  assert.match(html, /#FFC531/);
  assert.match(html, /#FF6B6B/);
  assert.match(html, /#3FC8F0/);

  // Beside it: the Certainty ring with "Certainty"; tomorrow's numbers lead the 14-day forecast (owner, 22 Dec)
  assert.doesNotMatch(html, /weighted-consensus-(day|high)/);
  assert.match(html, /cert-ring-high/);
  assert.match(html, /87%/);
  assert.match(html, /class="weighted-consensus-cert-label">Certainty<\/span>/);

  // Small caption "Adaptive consensus" + i button
  assert.match(html, /class="weighted-consensus-caption"/);
  assert.match(html, /Adaptive consensus/);
  assert.match(html, /data-action="open-forecast-high-info"/);
});

test("6. 14-day rows show weekday with date under it on every row (e.g. Wed over Dec 23)", () => {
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
  const wds = [...html.matchAll(/<span class="day-wd">([^<]+)<\/span>/g)].map((m) => m[1]);
  const dms = [...html.matchAll(/<span class="day-dm">([^<]+)<\/span>/g)].map((m) => m[1]);
  assert.equal(wds.length, 14);
  assert.equal(dms.length, 14);
  assert.equal(wds[0], "Tomorrow");
  assert.equal(dms[0], "Wed, Dec 23");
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
