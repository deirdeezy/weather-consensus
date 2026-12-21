import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { solarTimes } from "../../web/js/astronomy.js";
import {
  CEDAR_THEME,
  SKY_TIMES,
  SKY_WEATHERS,
  CALM_SKY,
  skyTimeAt,
  skyBlueTime,
  cedarSkyTheme,
  mapConditionToSky,
  skyPaintingName,
  buildSkyStyle,
  skyStyleFor,
} from "../../web/js/sky.js";
import { decodeForecast, parseLocalDate } from "../../web/js/decode.js";
import {
  waveLayout,
  waveWidth,
  waveRangeText,
  renderPageSky,
  renderSourceWavesSvg,
  renderForecastHigh,
} from "../../web/js/waves.js";
import {
  UNVERIFIED_INFO_NOTE,
  unverifiedNoteModalType,
  renderSidebar,
  renderMobileTopBar,
  renderPageSwitcher,
  renderWeatherPage,
  renderModal,
} from "../../web/js/render.js";
import { renderConsensusPage } from "../../web/js/consensus.js";
import { renderSettingsSheet } from "../../web/js/settings-views.js";
import { DEFAULT_SETTINGS, unitsFromSettings } from "../../web/js/settings.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");

function makeWaveDay({ high = 1, certainty = 86, values = [0, 2] } = {}) {
  const highBySource =
    values == null
      ? null
      : values.map((val, idx) => ({
          id: idx === 0 ? "gem_seamless" : idx === 1 ? "ecmwf_ifs" : `src_${idx}`,
          high: val,
          weight: idx === 0 ? 0.2 : 0.8,
        }));
  return {
    day: 1,
    date: parseLocalDate("2026-12-21"),
    high,
    low: null,
    precipMM: null,
    precipChance: null,
    certainty,
    certaintyTier: certainty == null ? null : certainty >= 75 ? "High" : certainty >= 50 ? "Medium" : "Low",
    weights: highBySource ? highBySource.map((s) => ({ id: s.id, weight: s.weight })) : [],
    highScored: certainty != null,
    highBySource,
  };
}

function makeRawForecast({ withHourly = true, withNow = true, condition = "rain" } = {}) {
  const baseTime = Date.parse("2026-12-20T18:00:00Z");
  const hourly = withHourly
    ? {
        step_h: 1,
        time: Array.from({ length: 24 }, (_, i) => new Date(baseTime + i * 3600_000).toISOString()),
        condition: Array.from({ length: 24 }, () => condition),
        temp: Array.from({ length: 24 }, (_, i) => 2 + (i % 4) * 0.5),
        feels_like: Array.from({ length: 24 }, () => 0.5),
        precip_chance: Array.from({ length: 24 }, () => 60),
        precip_mm: Array.from({ length: 24 }, () => 0.8),
        wind_kmh: Array.from({ length: 24 }, () => 12),
        cloud_pct: Array.from({ length: 24 }, () => 85),
        agreement: Array.from({ length: 24 }, () => 82),
        by_source: {
          gem_seamless: { temp: Array.from({ length: 24 }, () => 2.1), precip_mm: Array.from({ length: 24 }, () => 0.9) },
          ecmwf_ifs: { temp: Array.from({ length: 24 }, () => 2.4), precip_mm: Array.from({ length: 24 }, () => 0.7) },
          ukmo_seamless: { temp: Array.from({ length: 24 }, () => 1.8), precip_mm: Array.from({ length: 24 }, () => 0.8) },
        },
      }
    : undefined;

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
    now: withNow
      ? {
          observed_at: "2026-12-20T18:00:00Z",
          station: { id: "1064324", name: "Kitimat Forest Ave", network: "ECCC" },
          temp: 3.2,
          dew_point: 1.8,
          humidity: 91,
          wind_kmh: 9,
          wind_dir_deg: 180,
          pressure_kpa: 100.8,
          pressure_tendency: "steady",
          precip_1h_mm: 0.4,
          condition: condition ? { class: condition, falling: condition === "rain", cloud_pct: 90 } : null,
        }
      : undefined,
    today: {
      date: "2026-12-20",
      high: 4.1,
      low: 0.8,
      precip_mm: 6.2,
      condition: condition || null,
    },
    hourly,
    days: [
      {
        day: 1,
        date: "2026-12-21",
        high: 3.4,
        low: -0.6,
        precip_mm: 8.2,
        precip_chance: 80,
        certainty: 86,
        tier: "High",
        condition: "rain",
        weights: [
          { id: "ecmwf_ifs", weight: 0.45 },
          { id: "gem_seamless", weight: 0.35 },
          { id: "ukmo_seamless", weight: 0.20 },
        ],
        high_by_source: [
          { id: "ecmwf_ifs", high: 3.8, weight: 0.45 },
          { id: "gem_seamless", high: 3.1, weight: 0.35 },
          { id: "ukmo_seamless", high: 2.9, weight: 0.20 },
        ],
      },
      {
        day: 2,
        date: "2026-12-22",
        high: 2.0,
        low: -2.0,
        precip_mm: 0,
        precip_chance: 15,
        certainty: 62,
        tier: "Medium",
        condition: "partly",
        weights: [
          { id: "ecmwf_ifs", weight: 0.5 },
          { id: "gem_seamless", weight: 0.5 },
        ],
        high_by_source: [
          { id: "ecmwf_ifs", high: 2.6, weight: 0.5 },
          { id: "gem_seamless", high: 1.4, weight: 0.5 },
        ],
      },
    ],
    credits: [
      { text: "Weather data by Open-Meteo.com", licence: "CC BY 4.0", url: "https://open-meteo.com/" },
    ],
  };
}

test("SkyTime day and night boundaries match Look H theme tokens", () => {
  const place = {
    id: "sample",
    name: "Sample",
    lat: 54,
    lon: -128,
    timeZone: "America/Vancouver",
  };
  const refDate = new Date(1_798_000_000 * 1000);
  const sun = solarTimes(refDate, place.lat, place.lon, place.timeZone);
  assert.equal(sun.kind, "normal");
  const rise = sun.sunrise.getTime();
  const set = sun.sunset.getTime();

  // 45 min + 1 s before sunrise -> night (navyDeep)
  assert.equal(skyTimeAt(new Date(rise - 2701_000), place), "night");
  const beforeDawn = cedarSkyTheme(place, new Date(rise - 2701_000));
  assert.equal(beforeDawn.night, true);
  assert.equal(beforeDawn.themeClass, "theme-night");
  assert.equal(beforeDawn.surface, CEDAR_THEME.navyDeep);
  assert.equal(beforeDawn.ink, "#FFFFFF");
  assert.equal(beforeDawn.accent, "#3D8BFF");
  assert.equal(beforeDawn.ring("High"), "#2BD3E0");
  assert.equal(beforeDawn.ring("Medium"), "#F5C242");
  assert.equal(beforeDawn.ring("Low"), "#F26B5B");

  // Dawn and day -> day (navy); dusk and night -> night (navyDeep)
  for (const [ts, expectedSky, expectedNight] of [
    [rise - 2700_000, "dawn", false],
    [rise, "dawn", false],
    [rise + 3600_000, "day", false],
    [set - 2700_000, "dusk", true],
    [set, "dusk", true],
    [set + 3599_000, "dusk", true],
    [set + 3600_000, "night", true],
  ]) {
    const d = new Date(ts);
    assert.equal(skyTimeAt(d, place), expectedSky);
    assert.equal(skyBlueTime(expectedSky), expectedNight ? "night" : "day");
    const t = cedarSkyTheme(place, d);
    assert.equal(t.night, expectedNight);
    assert.equal(t.themeClass, expectedNight ? "theme-night" : "theme-day");
    assert.equal(t.surface, expectedNight ? CEDAR_THEME.navyDeep : CEDAR_THEME.navy);
    assert.equal(t.ink, "#FFFFFF");
    assert.equal(t.accent, "#3D8BFF");
    assert.equal(t.ring("High"), "#2BD3E0");
    assert.equal(t.ring("Medium"), "#F5C242");
    assert.equal(t.ring("Low"), "#F26B5B");
  }

  // Missing place defaults to day navy
  assert.equal(cedarSkyTheme(null, refDate).night, false);
  assert.equal(cedarSkyTheme(null, refDate).surface, CEDAR_THEME.navy);
});

test("painting name rule maps to blue-<time>-<weather>-<shape> and leaves legacy sky-* files untouched", () => {
  const names = [];
  for (const time of SKY_TIMES) {
    for (const weather of SKY_WEATHERS) {
      const expectedTime = time === "dawn" || time === "day" ? "day" : "night";
      const name = skyPaintingName(time, weather, "wide");
      assert.equal(name, `blue-${expectedTime}-${weather}-wide`);
      names.push(name);
      const legacyPath = path.join(ROOT, "web", "img", "sky", `sky-${time}-${weather}.webp`);
      assert.ok(fs.existsSync(legacyPath), `Legacy sky painting asset should remain in place: ${legacyPath}`);
    }
  }
  assert.equal(new Set(names).size, 14);

  // Condition mapping specifics
  assert.equal(skyPaintingName("night", "partly", "tall"), "blue-night-partly-cloudy-tall");
  assert.equal(buildSkyStyle("night", "partly", "tall").painting, "blue-night-partly-cloudy-tall");
  assert.equal(mapConditionToSky("mixed"), "snow");
  assert.equal(skyPaintingName("day", "mixed", "wide"), "blue-day-snow-wide");
  assert.equal(skyPaintingName("dusk", "storm", "wide"), "blue-night-storm-wide");
  assert.equal(skyPaintingName("dawn", "fog", "tall"), "blue-day-fog-tall");

  // No condition or living sky off -> no painting
  assert.equal(CALM_SKY.painting, null);
  assert.equal(CALM_SKY.paintingUrl, null);
  assert.equal(skyPaintingName("day", null), null);
  const noCondForecast = decodeForecast(makeRawForecast({ withHourly: false, withNow: true, condition: null }));
  const now = new Date("2026-12-20T18:30:00Z");
  assert.equal(skyStyleFor(noCondForecast, now, true).painting, null);
  const rainForecast = decodeForecast(makeRawForecast({ condition: "rain" }));
  assert.equal(skyStyleFor(rainForecast, now, false).painting, null);
});

test("wave geometry matches every case in SourceWavesTests.swift", () => {
  const tight = waveLayout(makeWaveDay({ high: 1, values: [1, 1] }));
  assert.ok(tight);
  assert.ok(tight.span >= 4);
  assert.ok(Math.abs(tight.meeting - 0.5) < 1e-9);

  const wide = waveLayout(makeWaveDay({ certainty: 39, values: [-12, 0, 1, 7] }));
  assert.ok(wide);
  assert.ok(wide.y(7) > 0 && wide.y(-12) < 1);
  assert.ok(wide.y(7) < wide.y(1));
  assert.equal(wide.meeting, wide.y(1));
  assert.ok(Math.abs(wide.bandHeight * wide.span - 4) < 1e-9);
  for (const src of wide.sources) {
    assert.ok(Math.abs(wide.curve(src).end.y - wide.meeting) < 1e-9);
    assert.ok(Math.abs(wide.curve(src).start.y - wide.y(src.high)) < 1e-9);
  }

  assert.equal(waveWidth(0.02), 1);
  assert.equal(waveWidth(0.35), 5);
  assert.ok(Math.abs(waveWidth(0.185) - 3) < 0.001);

  // Range uses original Celsius before rounding
  assert.equal(waveRangeText(makeWaveDay(), "celsius"), "86% chance the high is −1° to 3°");
  assert.equal(waveRangeText(makeWaveDay({ high: -0.5 }), "celsius"), "86% chance the high is −3° to 2°");
  assert.equal(waveRangeText(makeWaveDay({ high: 0.4 }), "fahrenheit"), "86% chance the high is 29° to 36°");
  assert.equal(waveRangeText(makeWaveDay({ certainty: null }), "celsius"), null);

  // Fallbacks and decoding
  assert.equal(waveLayout(makeWaveDay({ values: null })), null);
  assert.equal(waveLayout(makeWaveDay({ values: [] })), null);
  assert.equal(waveLayout(makeWaveDay({ values: [1] })), null);
  assert.equal(waveLayout(makeWaveDay({ high: null })), null);
  assert.deepEqual(
    waveLayout(makeWaveDay({ certainty: null })).sources.map((s) => s.weight),
    [0.5, 0.5]
  );

  // Decoding high_by_source from JSON
  const decoded = decodeForecast(makeRawForecast());
  assert.equal(decoded.days[0].highBySource.length, 3);
  const rawNullHigh = makeRawForecast();
  rawNullHigh.days[0].high = null;
  const decodedNullHigh = decodeForecast(rawNullHigh);
  assert.equal(decodedNullHigh.days[0].highBySource, null);
});

test("SourceWaves SVG is accessible with role=img, source highs and weights, and Look H page sky", () => {
  const forecast = decodeForecast(makeRawForecast());
  const day = forecast.days[0];
  const sky = buildSkyStyle("day", "rain");
  const svg = renderSourceWavesSvg(day, {
    title: "Tomorrow’s high",
    sources: forecast.sources,
    placeName: forecast.place.name,
    tempUnit: "celsius",
  });
  assert.match(svg, /role="img"/);
  assert.match(svg, /aria-label="[^"]*ECMWF 4°, 45%[^"]*Env\. Canada 3°, 35%[^"]*UK Met Office 3°, 20%/);

  const pageSkyHtml = renderPageSky(sky, 1280);
  assert.match(pageSkyHtml, /blue-day-rain-wide\.webp/);
  assert.match(pageSkyHtml, /blue-day-rain-tall\.webp/);
  assert.match(pageSkyHtml, /page-sky-fade/);
  assert.doesNotMatch(pageSkyHtml, /sky-day-rain\.webp/);

  const band = renderForecastHigh(day, {
    title: "Tomorrow’s high",
    noStation: false,
    large: true,
    forecast,
    units: unitsFromSettings(DEFAULT_SETTINGS),
  });
  assert.doesNotMatch(band, /sky-painting-layer/);
  assert.match(band, /cert-ring-high/);
});

test("unchecked-forecast note appears at most once per Weather page (behind an i) and never on Consensus or Marine", () => {
  const now = new Date("2026-12-20T18:30:00Z");
  const units = unitsFromSettings(DEFAULT_SETTINGS);
  const modalTypes = [
    "now-info",
    "model-now-info",
    "next-day-info",
    "hourly-info",
    "certainty-info",
    "forecast-high-info",
    "source-weights-info",
  ];

  // Variant 1: full forecast with hourly -> note only in next-day-info (behind Next 24 hours i), as on iPhone
  const full = decodeForecast(makeRawForecast({ withHourly: true }));
  assert.equal(unverifiedNoteModalType(full, now, units), "next-day-info");
  const state = {
    places: [full.place],
    savedIds: ["kitimat"],
    selectedId: "kitimat",
    searchQuery: "",
    page: "weather",
    settings: DEFAULT_SETTINGS,
    forecast: full,
    backtest: null,
    loading: false,
    error: null,
    expandedDay: 1,
    nowTilesExpanded: true,
    now,
  };
  const sky = skyStyleFor(full, now, true);
  const weatherHtml = renderWeatherPage(state, sky);
  assert.equal(weatherHtml.includes(UNVERIFIED_INFO_NOTE), false);

  let noteHits = 0;
  for (const type of modalTypes) {
    const html = renderModal({ ...state, modal: { type, day: 1, title: "Tomorrow" } });
    const count = html.split(UNVERIFIED_INFO_NOTE).length - 1;
    noteHits += count;
  }
  assert.equal(noteHits, 1);

  // Variant 2: forecast without hourly strip -> note only in certainty-info
  const noHourly = decodeForecast(makeRawForecast({ withHourly: false }));
  assert.equal(unverifiedNoteModalType(noHourly, now, units), "certainty-info");
  let noHourlyHits = 0;
  for (const type of modalTypes) {
    const html = renderModal({ ...state, forecast: noHourly, modal: { type, day: 1, title: "Day 1 high" } });
    noHourlyHits += html.split(UNVERIFIED_INFO_NOTE).length - 1;
  }
  assert.equal(noHourlyHits, 1);

  // Consensus and Marine never show the note
  for (const page of ["consensus", "marine"]) {
    let otherHits = 0;
    for (const type of modalTypes) {
      const html = renderModal({ ...state, page, modal: { type, day: 1, title: "Tomorrow" } });
      otherHits += html.split(UNVERIFIED_INFO_NOTE).length - 1;
    }
    assert.equal(otherHits, 0);
  }
  const consensusHtml = renderConsensusPage({ ...state, page: "consensus" }, sky);
  assert.equal(consensusHtml.includes(UNVERIFIED_INFO_NOTE), false);
});

test("no rendered element has class or text Beta, and credits include sky paintings", () => {
  const now = new Date("2026-12-20T18:30:00Z");
  const forecast = decodeForecast(makeRawForecast({ withHourly: true }));
  const sky = skyStyleFor(forecast, now, true);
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
    expandedDay: 1,
    nowTilesExpanded: true,
    consensusSelectedDate: "2026-12-21",
    consensusSourcesExpanded: true,
    now,
  };

  const chunks = [
    renderSidebar(state),
    renderMobileTopBar(state),
    renderPageSwitcher("weather"),
    renderWeatherPage(state, sky),
    renderConsensusPage({ ...state, page: "consensus" }, sky),
    renderModal({ ...state, modal: { type: "now-info" } }),
    renderModal({ ...state, modal: { type: "model-now-info" } }),
    renderModal({ ...state, modal: { type: "next-day-info" } }),
    renderModal({ ...state, modal: { type: "hourly-info" } }),
    renderModal({ ...state, modal: { type: "certainty-info" } }),
    renderModal({ ...state, modal: { type: "forecast-high-info", day: 1, title: "Tomorrow" } }),
    renderModal({ ...state, modal: { type: "source-weights-info" } }),
    renderModal({ ...state, modal: { type: "day-consensus", day: 1 } }),
    renderModal({ ...state, modal: { type: "credits" } }),
    ...["root", "about", "faq", "privacy", "credits", "acknowledgements"].map((p) =>
      renderSettingsSheet({ ...state, settingsStack: ["root", p] }, sky)
    ),
  ];

  for (const html of chunks) {
    assert.doesNotMatch(html, /\bbeta\b/i);
  }

  // Verify noindex and sky painting credits
  const indexHtml = fs.readFileSync(path.join(ROOT, "web", "index.html"), "utf8");
  assert.match(indexHtml, /name="robots"\s+content="noindex/);

  const creditsMd = fs.readFileSync(path.join(ROOT, "web", "CREDITS.md"), "utf8");
  assert.match(creditsMd, /Sky paintings made for Cedar Sky/);

  const creditsSheet = renderSettingsSheet({ ...state, settingsStack: ["root", "credits"] }, sky);
  assert.match(creditsSheet, /Sky paintings made for Cedar Sky/);
});
