import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  SKY_BLUE_TIMES,
  SKY_SHAPES,
  SKY_WEATHERS,
  DAY_SKY_GRADIENT,
  NIGHT_SKY_GRADIENT,
  skyBlueTime,
  skyBlueAssetName,
  skyBlueAssetUrl,
  buildSkyStyle,
  renderSkyLayerSvg,
  certaintyRingClass,
} from "../../web/js/sky.js";
import { decodeForecast } from "../../web/js/decode.js";
import { dayRowAmountLabel, NBSP } from "../../web/js/format.js";
import {
  renderCertaintyRingSvg,
  renderPageSky,
  renderWeightedConsensusWaves,
} from "../../web/js/waves.js";
import {
  renderSidebar,
  renderMobileTopBar,
  renderMobileTabBar,
  renderWeatherPage,
  renderModal,
} from "../../web/js/render.js";
import { uiIcon } from "../../web/icons/weather-icons.js";
import { DEFAULT_SETTINGS, unitsFromSettings } from "../../web/js/settings.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");

function makeLookHForecast() {
  const baseTime = Date.parse("2026-12-20T18:00:00Z");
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
    issued_at: "2026-12-20T18:17:00Z",
    issue_date: "2026-12-20",
    fresh_data_at: "2026-12-20T18:15:00Z",
    stale: false,
    stale_after_hours: 6,
    weights_as_of: "2026-12-20",
    units: { temperature: "degC", precipitation: "mm", chance: "percent" },
    sources: [
      { id: "gem_seamless", label: "ECCC GEM" },
      { id: "ecmwf_ifs", label: "ECMWF IFS" },
      { id: "ukmo_seamless", label: "UK Met Office" },
    ],
    now: {
      observed_at: "2026-12-20T18:00:00Z",
      station: { id: "1064324", name: "Kitimat Forest Ave", network: "ECCC" },
      temp: -1.0,
      dew_point: -1.2,
      humidity: 99,
      wind_kmh: 0,
      wind_dir_deg: 0,
      pressure_kpa: 100.7,
      pressure_tendency: "steady",
      precip_1h_mm: 0.0,
      condition: { class: "cloudy", falling: false, cloud_pct: 90 },
    },
    today: {
      date: "2026-12-20",
      high: 0.0,
      low: -4.0,
      precip_mm: 0.0,
      condition: "cloudy",
    },
    hourly: {
      step_h: 1,
      time: Array.from({ length: 16 }, (_, i) => new Date(baseTime + i * 3600_000).toISOString()),
      condition: Array.from({ length: 16 }, () => "partly"),
      temp: Array.from({ length: 16 }, (_, i) => -1 - (i > 6 ? 3 : 0)),
      feels_like: Array.from({ length: 16 }, () => -1),
      precip_chance: Array.from({ length: 16 }, () => 10),
      precip_mm: Array.from({ length: 16 }, () => 0),
      wind_kmh: Array.from({ length: 16 }, () => 4),
      cloud_pct: Array.from({ length: 16 }, () => 45),
      agreement: [89, 78, 67, 82, 74, 58, 44, 80, 76, 65, 55, 48, 42, 40, 38, 35],
      by_source: {
        gem_seamless: { temp: Array.from({ length: 16 }, () => -1.1), precip_mm: Array.from({ length: 16 }, () => 0) },
        ecmwf_ifs: { temp: Array.from({ length: 16 }, () => -0.8), precip_mm: Array.from({ length: 16 }, () => 0) },
        ukmo_seamless: { temp: Array.from({ length: 16 }, () => -1.2), precip_mm: Array.from({ length: 16 }, () => 0) },
      },
    },
    days: [
      {
        day: 1,
        date: "2026-12-21",
        high: -3.0,
        low: -5.0,
        precip_mm: 8.2,
        precip_chance: 80,
        certainty: 87,
        tier: "High",
        condition: "rain",
        weights: [
          { id: "ecmwf_ifs", weight: 0.45 },
          { id: "gem_seamless", weight: 0.35 },
          { id: "ukmo_seamless", weight: 0.20 },
        ],
        high_by_source: [
          { id: "ecmwf_ifs", high: -2.4, weight: 0.45 },
          { id: "gem_seamless", high: -3.2, weight: 0.35 },
          { id: "ukmo_seamless", high: -3.8, weight: 0.20 },
        ],
      },
      {
        day: 2,
        date: "2026-12-22",
        high: 0.0,
        low: -4.0,
        precip_mm: 0.4,
        precip_chance: 25,
        certainty: 63,
        tier: "Medium",
        condition: "cloudy",
        weights: [
          { id: "ecmwf_ifs", weight: 0.5 },
          { id: "gem_seamless", weight: 0.5 },
        ],
        high_by_source: [
          { id: "ecmwf_ifs", high: 0.5, weight: 0.5 },
          { id: "gem_seamless", high: -0.5, weight: 0.5 },
        ],
      },
      {
        day: 3,
        date: "2026-12-23",
        high: -1.0,
        low: -6.0,
        precip_mm: 2.0,
        precip_chance: 70,
        certainty: 42,
        tier: "Low",
        condition: "snow",
        weights: [
          { id: "ecmwf_ifs", weight: 0.5 },
          { id: "gem_seamless", weight: 0.5 },
        ],
        high_by_source: [
          { id: "ecmwf_ifs", high: 0.2, weight: 0.5 },
          { id: "gem_seamless", high: -2.2, weight: 0.5 },
        ],
      },
      {
        day: 4,
        date: "2026-12-24",
        high: -2.0,
        low: -7.0,
        precip_mm: 0.6,
        precip_chance: 40,
        certainty: 55,
        tier: "Medium",
        condition: "snow",
        weights: [
          { id: "ecmwf_ifs", weight: 0.5 },
          { id: "gem_seamless", weight: 0.5 },
        ],
        high_by_source: [
          { id: "ecmwf_ifs", high: -1.5, weight: 0.5 },
          { id: "gem_seamless", high: -2.5, weight: 0.5 },
        ],
      },
    ],
    credits: [
      { text: "Weather data by Open-Meteo.com", licence: "CC BY 4.0", url: "https://open-meteo.com/" },
    ],
  };
}

test("sky asset name rule and dawn/dusk mapping (blue-<time>-<weather>-<shape>)", () => {
  // Dawn maps to day, dusk maps to night
  assert.equal(skyBlueTime("dawn"), "day");
  assert.equal(skyBlueTime("day"), "day");
  assert.equal(skyBlueTime("dusk"), "night");
  assert.equal(skyBlueTime("night"), "night");
  assert.equal(skyBlueTime(null), null);

  assert.equal(skyBlueAssetName("dawn", "clear", "wide"), "blue-day-clear-wide");
  assert.equal(skyBlueAssetName("dawn", "partly", "tall"), "blue-day-partly-cloudy-tall");
  assert.equal(skyBlueAssetName("dusk", "cloudy", "wide"), "blue-night-cloudy-wide");
  assert.equal(skyBlueAssetName("dusk", "rain", "tall"), "blue-night-rain-tall");
  assert.equal(skyBlueAssetName("night", "mixed", "wide"), "blue-night-snow-wide");
  assert.equal(skyBlueAssetName("day", "storm", "wide"), "blue-day-storm-wide");
  assert.equal(skyBlueAssetName("night", "fog", "tall"), "blue-night-fog-tall");
  assert.equal(skyBlueAssetUrl("dusk", "clear", "tall"), "./img/sky/blue-night-clear-tall.webp");
  assert.equal(skyBlueAssetName("day", null, "wide"), null);

  // Full 2 x 7 x 2 matrix
  const allNames = [];
  for (const time of SKY_BLUE_TIMES) {
    for (const weather of SKY_WEATHERS) {
      for (const shape of SKY_SHAPES) {
        allNames.push(skyBlueAssetName(time, weather, shape));
      }
    }
  }
  assert.equal(new Set(allNames).size, 28);

  // Fallback gradients and night-only stars/moon (no code clouds)
  const dayStyle = buildSkyStyle("dawn", "cloudy", "wide");
  assert.equal(dayStyle.blueTime, "day");
  assert.equal(dayStyle.backgroundCss, DAY_SKY_GRADIENT);
  assert.match(dayStyle.backgroundCss, /#3B7BD6/);
  assert.match(dayStyle.backgroundCss, /#1C4E9F 55%/);
  assert.match(dayStyle.backgroundCss, /#081A3A/);
  assert.equal(renderSkyLayerSvg(dayStyle, 1024), "");

  const nightStyle = buildSkyStyle("dusk", "cloudy", "tall");
  assert.equal(nightStyle.blueTime, "night");
  assert.equal(nightStyle.backgroundCss, NIGHT_SKY_GRADIENT);
  assert.match(nightStyle.backgroundCss, /#14295A/);
  assert.match(nightStyle.backgroundCss, /#0A1736 55%/);
  assert.match(nightStyle.backgroundCss, /#050E24/);
  const nightSvg = renderSkyLayerSvg(nightStyle, 390);
  assert.match(nightSvg, /sky-moon-group/);
  assert.doesNotMatch(nightSvg, /sky-clouds/);

  const pageSkyHtml = renderPageSky(nightStyle, 390);
  assert.match(pageSkyHtml, /blue-night-cloudy-wide\.webp/);
  assert.match(pageSkyHtml, /blue-night-cloudy-tall\.webp/);
  assert.match(pageSkyHtml, /sky-moon-group/);
  assert.match(pageSkyHtml, /page-sky-fade/);
});

test("Adaptive consensus waves show three-circle mark, Certainty ring only and info button", () => {
  const forecast = decodeForecast(makeLookHForecast());
  const now = new Date("2026-12-20T18:55:00Z");
  const sky = buildSkyStyle("day", "cloudy", "wide");
  const state = {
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
    expandedDay: null,
    nowTilesExpanded: false,
    now,
  };

  const heroWaves = renderWeightedConsensusWaves(forecast.days[0], {
    title: "Tomorrow’s high",
    noStation: false,
    forecast,
    units: unitsFromSettings(DEFAULT_SETTINGS),
    infoDay: 1,
  });
  assert.match(heroWaves, /source-wave-brand-mark/);
  assert.doesNotMatch(heroWaves, /weighted-consensus-(day|high)/);
  assert.match(heroWaves, /cert-ring-svg cert-ring-high/);
  assert.match(heroWaves, /87%/);
  assert.match(heroWaves, /Certainty/);
  assert.match(heroWaves, /Adaptive consensus/);
  assert.match(heroWaves, /data-action="open-forecast-high-info"/);

  const weatherHtml = renderWeatherPage(state, sky);
  assert.match(weatherHtml, /Adaptive consensus/);
  assert.match(weatherHtml, /data-action="open-forecast-high-info"/);
  assert.doesNotMatch(weatherHtml, /\bSample\b/);
  assert.match(weatherHtml, /models via <a[^>]*>Open-Meteo\.com<\/a>/);

  // Clicking the info button opens the full Tomorrow's high sheet (high, Certainty ring, range line, explanations)
  const sheetHtml = renderModal({
    ...state,
    modal: { type: "forecast-high-info", day: 1, title: "Tomorrow’s high" },
  });
  assert.match(sheetHtml, /−3°/);
  assert.match(sheetHtml, /87%/);
  assert.match(sheetHtml, /cert-ring-high/);
  assert.match(sheetHtml, /87% chance the high is −5° to −1°/);
  assert.match(sheetHtml, /Thicker lines carry more weight/);
});

test("Certainty ring colour classes map 80 -> high, 60 -> medium, 40 -> low and empty for no station", () => {
  assert.equal(certaintyRingClass(80), "cert-ring-high");
  assert.equal(certaintyRingClass(75), "cert-ring-high");
  assert.equal(certaintyRingClass(60), "cert-ring-medium");
  assert.equal(certaintyRingClass(50), "cert-ring-medium");
  assert.equal(certaintyRingClass(40), "cert-ring-low");
  assert.equal(certaintyRingClass(null), "cert-ring-empty");
  assert.equal(certaintyRingClass(80, true), "cert-ring-empty");

  const ring80 = renderCertaintyRingSvg(80, "High", 22, 2.6, false);
  const ring60 = renderCertaintyRingSvg(60, "Medium", 22, 2.6, false);
  const ring40 = renderCertaintyRingSvg(40, "Low", 22, 2.6, false);
  const ringEmpty = renderCertaintyRingSvg(null, null, 22, 2.6, true);

  assert.match(ring80, /class="cert-ring-svg cert-ring-high"/);
  assert.match(ring80, /var\(--h-ring-high\)/);
  assert.match(ring60, /class="cert-ring-svg cert-ring-medium"/);
  assert.match(ring60, /var\(--h-ring-medium\)/);
  assert.match(ring40, /class="cert-ring-svg cert-ring-low"/);
  assert.match(ring40, /var\(--h-ring-low\)/);
  assert.match(ringEmpty, /class="cert-ring-svg cert-ring-empty"/);
  assert.doesNotMatch(ringEmpty, /cert-ring-arc/);

  // Palette tokens exist in CSS
  const css = fs.readFileSync(path.join(ROOT, "web", "css", "app.css"), "utf8");
  assert.match(css, /--h-navy:\s*#081A3A/);
  assert.match(css, /--h-navy-deep:\s*#050E24/);
  assert.match(css, /--h-accent:\s*#3D8BFF/);
  assert.match(css, /--h-ring-high:\s*#2BD3E0/);
  assert.match(css, /--h-ring-medium:\s*#F5C242/);
  assert.match(css, /--h-ring-low:\s*#F26B5B/);
});

test("14-day amount rule enforces rain >= 1 mm and snow >= 1 cm thresholds", () => {
  // Rain threshold: 1 mm
  assert.equal(dayRowAmountLabel({ condition: "rain", precipMM: 0 }), null);
  assert.equal(dayRowAmountLabel({ condition: "rain", precipMM: 0.4 }), null);
  assert.equal(dayRowAmountLabel({ condition: "rain", precipMM: 0.99 }), null);
  assert.equal(dayRowAmountLabel({ condition: "rain", precipMM: 1.0 }), `1${NBSP}mm`);
  assert.equal(dayRowAmountLabel({ condition: "rain", precipMM: 8.2 }), `8${NBSP}mm`);
  assert.equal(dayRowAmountLabel({ condition: "cloudy", precipMM: 1.2 }), `1${NBSP}mm`);

  // Snow threshold: 1 cm (1 mm water equivalent = 1 cm snow depth)
  assert.equal(dayRowAmountLabel({ condition: "snow", precipMM: 0 }), null);
  assert.equal(dayRowAmountLabel({ condition: "snow", precipMM: 0.6 }), null);
  assert.equal(dayRowAmountLabel({ condition: "snow", precipMM: 0.99 }), null);
  assert.equal(dayRowAmountLabel({ condition: "snow", precipMM: 1.0 }), `≈1${NBSP}cm`);
  assert.equal(dayRowAmountLabel({ condition: "snow", precipMM: 4.6 }), `≈5${NBSP}cm`);

  // Mixed precipitation with snowShare
  assert.equal(dayRowAmountLabel({ condition: "mixed", precipMM: 1.4, snowShare: 0.5 }), null);
  assert.equal(dayRowAmountLabel({ condition: "mixed", precipMM: 3.0, snowShare: 0.5 }), `2${NBSP}mm · ≈2${NBSP}cm`);
  assert.equal(dayRowAmountLabel({ condition: "mixed", precipMM: 2.0, snowShare: 0.2 }), `2${NBSP}mm`);

  // Rendered Weather page 14-day rows apply the rule
  const forecast = decodeForecast(makeLookHForecast());
  const now = new Date("2026-12-20T18:55:00Z");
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
      expandedDay: null,
      nowTilesExpanded: false,
      now,
    },
    sky
  );

  // Day 1 (8.2 mm rain) and Day 3 (2.0 cm snow) show inline amounts; Day 2 (0.4 mm) and Day 4 (0.6 cm) do not
  const amountMatches = [...html.matchAll(/<span class="day-cond-amount">([^<]+)<\/span>/g)].map((m) => m[1]);
  assert.deepEqual(amountMatches, [`8${NBSP}mm`, `≈2${NBSP}cm`]);
});

test("nav SVG icons, sidebar tagline, mobile tab bar and noindex/dark meta are present", () => {
  for (const name of ["nav-weather", "nav-radar", "nav-consensus", "nav-marine", "nav-places"]) {
    const svg = uiIcon(name, 18);
    assert.match(svg, /^<svg\b/);
  }

  const credits = fs.readFileSync(path.join(ROOT, "web", "CREDITS.md"), "utf8");
  assert.match(credits, /five navigation icons/i);
  assert.match(credits, /No Apple SF Symbols/);

  const indexHtml = fs.readFileSync(path.join(ROOT, "web", "index.html"), "utf8");
  assert.match(indexHtml, /name="robots"\s+content="noindex, nofollow, noarchive"/);
  assert.match(indexHtml, /name="color-scheme"\s+content="dark"/);

  const sidebar = renderSidebar({ places: [], savedIds: [], searchQuery: "", page: "weather", settings: DEFAULT_SETTINGS });
  assert.match(sidebar, /class="sidebar-tagline">The forecast that keeps score\.<\/div>/);
  assert.ok(sidebar.indexOf("sidebar-tagline") < sidebar.indexOf('data-page="weather"'), "tagline sits under the logo");
  assert.match(sidebar, /data-page="weather"/);
  assert.match(sidebar, /data-page="consensus"/);
  assert.match(sidebar, /data-page="marine"/);

  const topbar = renderMobileTopBar();
  assert.match(topbar, /Cedar Sky/);
  assert.match(topbar, /data-action="open-settings"/);

  const tabbar = renderMobileTabBar("weather");
  assert.match(tabbar, /data-page="weather"/);
  assert.match(tabbar, /data-page="consensus"/);
  assert.match(tabbar, /data-page="marine"/);
  assert.match(tabbar, /data-page="places"/);
});
