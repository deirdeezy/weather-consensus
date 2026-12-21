import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { decodeForecast, decodeBacktest, decodeMarine } from "../../web/js/decode.js";
import {
  DEFAULT_SETTINGS,
  loadSettings,
  saveSettings,
  normalizeSettings,
  unitsFromSettings,
} from "../../web/js/settings.js";
import {
  NBSP,
  MISSING,
  MINUS,
  formatTemp,
  formatShortTemp,
  formatPrecip,
  formatRowPrecip,
  formatWind,
  formatPressure,
  chanceLabel,
  certaintyBand,
  certaintyExplainer,
  certaintyDotsSentence,
  certaintyOddsSentence,
  fogIsCurrent,
} from "../../web/js/format.js";
import { skyStyleFor, CALM_SKY, renderSkyLayerSvg } from "../../web/js/sky.js";
import { renderWeatherPage, renderCreditsFooter } from "../../web/js/render.js";
import {
  renderConsensusPage,
  renderTestedCard,
  trackMissValue,
  trackFixPill,
  trackHabitSentence,
} from "../../web/js/consensus.js";
import {
  DOUGLAS_CHANNEL,
  marineKnots,
  marineStrengthForKnots,
  marineGustCaution,
  marineWarningsVerified,
  peakKnotsInLines,
  renderMarinePage,
  renderMarineWindChartSvg,
  renderMarineDetailsBody,
} from "../../web/js/marine.js";
import {
  renderSettingsSheet,
  filterFaqGroups,
  FAQ_GROUPS,
  WEB_PRIVACY_SECTIONS,
} from "../../web/js/settings-views.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");

function readJson(relPath) {
  return JSON.parse(fs.readFileSync(path.join(ROOT, relPath), "utf8"));
}

function makeMemoryStorage() {
  const map = new Map();
  return {
    getItem(k) { return map.has(k) ? map.get(k) : null; },
    setItem(k, v) { map.set(k, String(v)); },
    removeItem(k) { map.delete(k); },
    keys() { return [...map.keys()]; },
  };
}

function stripTags(html) {
  return html.replace(/<[^>]+>/g, " ");
}

// MARK: 1. Unit conversion (matches ios/WeatherConsensusTests/SettingsTests.swift)

test("unit conversion matches Swift ValueText and SettingsTests", () => {
  // Celsius unchanged
  assert.equal(formatTemp(6.3), `6.3${NBSP}°C`);
  assert.equal(formatTemp(6.3, "celsius"), `6.3${NBSP}°C`);
  assert.equal(formatShortTemp(6.3, "celsius"), "6°");

  // Fahrenheit whole degrees
  assert.equal(formatShortTemp(6.3, "fahrenheit"), "43°");
  assert.equal(formatShortTemp(2.4, "fahrenheit"), "36°");
  assert.equal(formatShortTemp(-1.3, "fahrenheit"), "30°");
  assert.equal(formatShortTemp(0, "fahrenheit"), "32°");
  assert.equal(formatShortTemp(-20, "fahrenheit"), `${MINUS}4°`);
  assert.equal(formatShortTemp(-40, "fahrenheit"), `${MINUS}40°`);
  assert.equal(formatShortTemp(null, "fahrenheit"), MISSING);

  // Half away from zero and never -0
  assert.equal(formatTemp(1.25, "fahrenheit"), `34.3${NBSP}°F`);
  assert.equal(formatShortTemp(1.25, "fahrenheit"), "34°");
  assert.equal(formatShortTemp(2.5, "fahrenheit"), "37°");
  assert.equal(formatTemp(-17.8, "fahrenheit"), `0.0${NBSP}°F`);
  assert.equal(formatShortTemp(-17.8, "fahrenheit"), "0°");
  assert.equal(formatTemp(-40, "fahrenheit"), `${MINUS}40.0${NBSP}°F`);
  assert.equal(formatTemp(null, "fahrenheit"), MISSING);

  // Inches exact values
  assert.equal(formatPrecip(21.2, "inches"), `0.83${NBSP}in`);
  assert.equal(formatPrecip(25.4, "inches"), `1.00${NBSP}in`);
  assert.equal(formatPrecip(0, "inches"), `0.00${NBSP}in`);
  assert.equal(formatPrecip(0.1, "inches"), `<0.01${NBSP}in`);
  assert.equal(formatPrecip(0.3, "inches"), `0.01${NBSP}in`);
  assert.equal(formatPrecip(1, "inches"), `0.04${NBSP}in`);
  assert.equal(formatPrecip(null, "inches"), MISSING);
  assert.equal(formatPrecip(21.2, "millimetres"), `21.2${NBSP}mm`);

  // Row precipitation
  assert.equal(formatRowPrecip(0.3, "millimetres"), `<1${NBSP}mm`);
  assert.equal(formatRowPrecip(0.3, "inches"), `0.01${NBSP}in`);
  assert.equal(formatRowPrecip(0.96, "inches"), `0.04${NBSP}in`);
  assert.equal(formatRowPrecip(0.1, "inches"), `<0.01${NBSP}in`);
  assert.equal(formatRowPrecip(21.2, "inches"), `0.83${NBSP}in`);
  assert.equal(formatRowPrecip(0, "inches"), "Dry");
  assert.equal(formatRowPrecip(null, "inches"), MISSING);

  // Wind and pressure
  assert.equal(formatWind(30, "kilometresPerHour"), `30${NBSP}km/h`);
  assert.equal(formatWind(30, "milesPerHour"), `19${NBSP}mph`);
  assert.equal(formatPressure(100.2, "kilopascals"), `100.2${NBSP}kPa`);
  assert.equal(formatPressure(100.2, "inchesOfMercury"), `29.59${NBSP}inHg`);

  // Chance label & Certainty band in chosen unit only
  assert.equal(chanceLabel("millimetres"), `Chance of 1${NBSP}mm+`);
  assert.equal(chanceLabel("inches"), `Chance of 0.04${NBSP}in or more`);
  assert.equal(certaintyBand("celsius"), `2${NBSP}°C`);
  assert.equal(certaintyBand("fahrenheit"), `3.6${NBSP}°F`);
  assert.ok(certaintyExplainer("fahrenheit").endsWith(`within 3.6${NBSP}°F of our number.`));
  assert.ok(!certaintyExplainer("fahrenheit").includes("°C"));

  const kitimat = decodeForecast(readJson("ios/WeatherConsensusTests/Fixtures/fixture-kitimat-2026-11-25T0407Z.json"));
  const day1 = kitimat.days[0];
  assert.equal(
    certaintyOddsSentence(day1, "fahrenheit"),
    `Odds that Wednesday's high lands within 3.6${NBSP}°F of 43°.`
  );
  assert.equal(
    certaintyDotsSentence(day1, "fahrenheit"),
    `Out of 10 days like this, about 9 land within 3.6${NBSP}°F of our forecast high.`
  );

  // Track record differences (x 1.8, no +32)
  assert.equal(trackMissValue(1.0, "high", { temperature: "fahrenheit", rain: "inches" }), "1.8");
  assert.equal(trackMissValue(3.0, "rain", { temperature: "fahrenheit", rain: "inches" }), "0.12");
  assert.equal(trackFixPill(1.0, "celsius"), `${MINUS}1.0°`);
  assert.equal(trackFixPill(-1.0, "fahrenheit"), "+1.8°");
  assert.equal(trackHabitSentence(0.6, "high", "celsius"), `Highs run 0.6${NBSP}°C warm here`);
  assert.equal(trackHabitSentence(-1.0, "low", "fahrenheit"), `Lows run 1.8${NBSP}°F cold here`);
});

// MARK: 2. Settings persistence

test("settings defaults, persistence and invalid value fallback", () => {
  const storage = makeMemoryStorage();
  const initial = loadSettings(storage);
  assert.deepEqual(initial, DEFAULT_SETTINGS);
  assert.deepEqual(unitsFromSettings(initial), {
    temperature: "celsius",
    rain: "millimetres",
    wind: "kilometresPerHour",
    pressure: "kilopascals",
  });

  saveSettings(
    {
      temperatureUnit: "fahrenheit",
      rainUnit: "inches",
      windUnit: "milesPerHour",
      pressureUnit: "inchesOfMercury",
      livingSky: false,
    },
    storage
  );
  const reloaded = loadSettings(storage);
  assert.equal(reloaded.temperatureUnit, "fahrenheit");
  assert.equal(reloaded.rainUnit, "inches");
  assert.equal(reloaded.windUnit, "milesPerHour");
  assert.equal(reloaded.pressureUnit, "inchesOfMercury");
  assert.equal(reloaded.livingSky, false);

  // Unreadable values fall back to defaults
  const clean = normalizeSettings({
    temperatureUnit: "kelvin",
    rainUnit: 42,
    windUnit: "knots",
    pressureUnit: "hPa",
    livingSky: "yes",
  });
  assert.deepEqual(clean, DEFAULT_SETTINGS);
});

// MARK: 3. Consensus page & TestedCard

test("Consensus page renders station-checked, track-record, backtest and no-station fixtures cleanly", () => {
  const trRaw = readJson("ios/WeatherConsensusTests/Fixtures/fixture-kitimat-track-record-2026-11-27T0049Z.json");
  const btRaw = readJson("ios/WeatherConsensusTests/Fixtures/fixture-backtest-kitimat.json");
  const forecast = decodeForecast(trRaw);
  const backtest = decodeBacktest(btRaw);
  assert.ok(forecast.trackRecord?.archive?.sources?.length > 0);
  assert.ok(backtest && backtest.leads.length === 7);

  const now = new Date("2026-11-27T20:00:00Z");
  const sky = skyStyleFor(forecast, now, true);
  const html = renderConsensusPage(
    {
      forecast,
      backtest,
      now,
      loading: false,
      settings: DEFAULT_SETTINGS,
      trackVar: "high",
      trackLead: 1,
      trackBasis: "archive",
      habitVar: "high",
    },
    sky
  );
  assert.ok(html.includes("Many forecasts in."));
  assert.ok(html.includes("We check their homework"));
  assert.ok(html.includes("We fix their habits"));
  assert.ok(html.includes("We weight by track record"));
  assert.ok(html.includes("We tell you how sure we are"));
  assert.ok(html.includes("TESTED ON 10 MONTHS OF REAL KITIMAT WEATHER"));
  assert.ok(html.includes("29% closer than ECMWF alone on day 1 highs, and 32% on lows."));
  assert.ok(html.includes("Closer than every single source on highs and lows, at every range from 1 to 7 days."));
  assert.ok(!html.includes("\u2014"), "Consensus HTML must not contain em dashes");
  assert.ok(!/\bblends?\b|\bblended\b/i.test(stripTags(html)), "Consensus text must not say blend");

  // Fahrenheit conversion on TestedCard
  const testedF = renderTestedCard(backtest, "Kitimat", forecast.sources, { temperature: "fahrenheit", rain: "inches" });
  assert.ok(testedF.includes("1.8°"));

  // Consensus-only (no station) fixture
  const lakelse = decodeForecast(readJson("ios/WeatherConsensus/PreviewContent/preview-lakelse-lake-2026-12-01T1505Z.json"));
  const noStHtml = renderConsensusPage(
    { forecast: lakelse, backtest: null, now: new Date("2026-12-01T16:00:00Z"), loading: false, settings: DEFAULT_SETTINGS },
    sky
  );
  assert.ok(noStHtml.includes("plain average"));
  assert.ok(noStHtml.includes("No station here"));
  assert.ok(!noStHtml.includes("\u2014"));
  assert.ok(!/\bblends?\b|\bblended\b/i.test(stripTags(noStHtml)));
});

// MARK: 4. Marine page & Marine details

test("Marine charts adjust label density while keeping the plot and type heights fixed", () => {
  const hours = Array.from({ length: 24 }, (_, hour) => ({
    time: new Date(Date.UTC(2026, 11, 12, hour)), wind: 12, direction: 90,
  }));
  for (const [width, labels] of [[260, 8], [377, 12], [580, 24]]) {
    const chart = renderMarineWindChartSvg(hours, "UTC", [], width);
    assert.ok(chart.includes(`viewBox="0 0 ${width} 196"`));
    assert.equal(chart.match(/font-size="12"/g).length, labels);
  }
});

test("Marine page decodes and renders fixtures, wind levels, warnings safety rule and details", () => {
  for (const rel of [
    "ios/WeatherConsensusTests/Fixtures/fixture-marine-douglas-channel.json",
    "ios/WeatherConsensus/PreviewContent/preview-marine-douglas-channel-2026-12-03T2122Z.json",
  ]) {
    const raw = readJson(rel);
    const doc = decodeMarine(raw, DOUGLAS_CHANNEL);
    assert.equal(doc.area, "douglas-channel");
    assert.ok(doc.model.hours.length > 0);

    const now = new Date(doc.published.getTime() + 5 * 60_000);
    const sky = skyStyleFor(null, now, true);
    const html = renderMarinePage(
      {
        marineDoc: doc,
        marineLoading: false,
        marineExtendedOpen: true,
        marineSpecies: "chinook",
        now,
        settings: DEFAULT_SETTINGS,
      },
      sky
    );
    assert.ok(html.includes("Douglas Channel"));
    assert.ok(html.includes("Right now"));
    assert.ok(html.includes("ECCC forecast"));
    assert.ok(html.includes("Next 24 hours"));
    assert.ok(html.includes("Next days"));
    assert.ok(html.includes("Trip planner"));
    assert.ok(html.includes("Tides"));
    assert.ok(html.includes("Fishing"));
    assert.ok(html.includes("Trip planning only. Not for navigation"));
    assert.ok(!html.includes("\u2014"));
    assert.ok(!/\bblends?\b|\bblended\b/i.test(stripTags(html)));

    const details = renderMarineDetailsBody(DOUGLAS_CHANNEL, doc);
    assert.ok(details.includes("Wind levels"));
    assert.ok(details.includes("Model details"));
    assert.ok(details.includes("Sources and licences"));
    assert.ok(!details.includes("\u2014"));

    // Stale warning check (> 90 min) triggers grey not-checked banner
    const staleNow = new Date(doc.official.checked.getTime() + 120 * 60_000);
    assert.equal(marineWarningsVerified(doc.official, staleNow), false);
    const staleHtml = renderMarinePage(
      { marineDoc: doc, marineLoading: false, now: staleNow, settings: DEFAULT_SETTINGS },
      sky
    );
    assert.ok(staleHtml.includes("Warnings may be in effect"));
  }

  // Marine wind helpers
  assert.equal(marineKnots(37.04), 20);
  assert.equal(marineStrengthForKnots(19).id, "lightToModerate");
  assert.equal(marineStrengthForKnots(20).id, "strong");
  assert.equal(marineStrengthForKnots(34).id, "gale");
  assert.equal(marineGustCaution(45, 15)?.id, "strong");
  assert.equal(marineGustCaution(18, 10), null);
  assert.equal(peakKnotsInLines(["Wind southeast 15 knots increasing to gales 35 to 45 this evening."]), 45);
});

test("the source pill keeps both links and a real space before Open-Meteo.com", () => {
  const forecast = decodeForecast(readJson("ios/WeatherConsensusTests/Fixtures/fixture-kitimat-normals-fog-2026-11-29T1616Z.json"));
  const html = renderCreditsFooter(forecast);
  assert.doesNotMatch(html, /credits-list|<li[ >]|Weather data by|Contains information/);
  assert.match(html, /data-action="open-credits"/);
  assert.match(html, /href="https:\/\/open-meteo.com\/"/);
  assert.match(html, /9 models via <a /);
  assert.match(html.replace(/<[^>]+>/g, "").replace(/\s+/g, " "), /9 models via Open-Meteo\.com/);
});

test("a provider name with a nonbreaking hyphen displays with the ordinary Inter hyphen", () => {
  const forecast = decodeForecast(readJson("ios/WeatherConsensusTests/Fixtures/fixture-kitimat-normals-fog-2026-11-29T1616Z.json"));
  forecast.credits[0].text = "Weather data by Open\u2011Meteo.com";
  const sheet = renderSettingsSheet({ forecast, settingsStack: ["root", "credits"] });
  assert.match(sheet, /Weather data by Open-Meteo\.com/);
  assert.doesNotMatch(sheet, /\u2011/);
});

test("Data and credits preserves all four published Kitimat statements and licence links", () => {
  const raw = readJson("ios/WeatherConsensusTests/Fixtures/fixture-kitimat-normals-fog-2026-11-29T1616Z.json");
  // The November fixture predates the fourth statement in publish.py.
  raw.credits.push({
    text: "Forecasts are a consensus of Open-Meteo model data. Temperatures are bias-corrected where station history supports it. Forecast data including UK Met Office inputs are shared under CC BY-SA 4.0.",
    licence: "CC BY-SA 4.0", licence_url: "https://creativecommons.org/licenses/by-sa/4.0/",
    url: "https://open-meteo.com/en/docs/ukmo-api",
  });
  const forecast = decodeForecast(raw);
  const html = renderSettingsSheet({ forecast, settingsStack: ["root", "credits"] });
  const statements = html.split("LICENCE STATEMENTS")[1];
  assert.equal(statements.match(/class="credit-stmt"/g).length, 4);
  for (const credit of raw.credits) {
    assert.ok(statements.includes(credit.text));
    assert.ok(statements.includes(credit.licence_url));
  }
  assert.doesNotMatch(html, /\u2011/);
});

test("Weather has ridges behind the reading and ends at the pill", () => {
  const forecast = decodeForecast(readJson("ios/WeatherConsensusTests/Fixtures/fixture-kitimat-normals-fog-2026-11-29T1616Z.json"));
  const html = renderWeatherPage({ forecast, now: new Date("2026-11-29T16:30:00Z") }, CALM_SKY);
  assert.ok(html.includes('class="now-ridges"'));
  assert.ok(!html.includes("brand-signoff"));
  assert.ok(html.indexOf("humidity-bar") < html.indexOf("Dew point"));
});

// MARK: 5. Settings, About, FAQ, Privacy, Credits, Acknowledgements, Inter licence

test("Settings, About, FAQ, Privacy, Credits, Acknowledgements and Inter licence render cleanly", () => {
  const forecast = decodeForecast(readJson("ios/WeatherConsensusTests/Fixtures/fixture-kitimat-normals-fog-2026-11-29T1616Z.json"));
  const interText = fs.readFileSync(path.join(ROOT, "web/fonts/Inter-OFL.txt"), "utf8");
  const baseState = {
    forecast,
    now: new Date("2026-11-29T17:00:00Z"),
    settings: DEFAULT_SETTINGS,
    faqQuery: "",
    faqExpanded: "different",
    interLicenceText: interText,
  };

  const pages = ["root", "about", "faq", "privacy", "credits", "acknowledgements", "interLicence"];
  for (const page of pages) {
    const html = renderSettingsSheet({ ...baseState, settingsStack: page === "root" ? ["root"] : ["root", page] });
    assert.ok(html.includes("settings-sheet"), `page ${page} must render settings-sheet`);
    assert.ok(!html.includes("\u2014"), `page ${page} must not contain em dashes`);
    if (page !== "interLicence") {
      assert.ok(!/\bblends?\b|\bblended\b/i.test(stripTags(html)), `page ${page} must not say blend`);
    }
  }

  const rootHtml = renderSettingsSheet({ ...baseState, settingsStack: ["root"] });
  assert.ok(rootHtml.includes("Place search and location"));
  assert.ok(rootHtml.includes("Station-checked"));
  assert.ok(!rootHtml.includes("NOTIFICATIONS"));
  assert.equal(rootHtml.match(/data-action="open-consensus-from-settings"/g).length, 2);

  // Web icon credit in Licences and credits
  const creditsHtml = renderSettingsSheet({ ...baseState, settingsStack: ["root", "credits"] });
  assert.ok(creditsHtml.includes("Original minimal inline SVG icons authored for Cedar Sky (MIT licence)"));

  // Web Privacy honesty checks
  const privacyText = WEB_PRIVACY_SECTIONS.flatMap((s) => s.paragraphs).join(" ");
  assert.ok(privacyText.includes("no accounts, ads, cookies, analytics or tracking"));
  assert.ok(privacyText.includes("local storage"));
  assert.ok(privacyText.includes("Older unstarred areas are deleted when a newer one is saved"));
  assert.ok(privacyText.includes("GitHub Pages"));
  assert.ok(!privacyText.includes("["));
  assert.ok(privacyText.includes("operator and a contact email will be listed here before release"));
  assert.ok(privacyText.includes("12 months"));
  assert.ok(!privacyText.includes("Apple Maps"));
  assert.ok(!privacyText.includes("iCloud"));
  assert.ok(!privacyText.toLowerCase().includes("published"));

  // FAQ count & search
  assert.equal(FAQ_GROUPS.flatMap((g) => g.items).length, 16);
  assert.ok(filterFaqGroups("Certainty").length >= 1);
  assert.equal(filterFaqGroups("zzzz-no-match-zzzz").length, 0);
});

// MARK: 6. Part 1 fixes: living sky, fog freshness, imperial Weather page

test("living sky changes with time of day and weather, and turns calm when off", () => {
  const beta = decodeForecast(readJson("ios/WeatherConsensusTests/Fixtures/fixture-kitimat-beta-2026-11-28T0557Z.json"));
  const nightSky = skyStyleFor(beta, new Date("2026-11-28T06:00:00Z"), true);
  const daySky = skyStyleFor(beta, new Date("2026-11-28T20:00:00Z"), true);
  assert.equal(nightSky.time, "night");
  assert.equal(daySky.time, "day");
  assert.notEqual(nightSky.backgroundCss, daySky.backgroundCss);

  // Off -> CALM_SKY at every hour, no weather shapes
  const offSky = skyStyleFor(beta, new Date("2026-11-28T06:00:00Z"), false);
  assert.deepEqual(offSky, CALM_SKY);
  assert.equal(renderSkyLayerSvg(offSky), "");

  // Weather shapes render when weather is present
  assert.ok(renderSkyLayerSvg({ time: "day", weather: "rain" }).includes("sky-rain-a"));
  assert.ok(renderSkyLayerSvg({ time: "day", weather: "snow" }).includes("sky-snow-a"));
  assert.ok(renderSkyLayerSvg({ time: "night", weather: "clear" }).includes("sky-moon-mask"));
});

test("the main sky repeats at the Mac scale cap and the Settings moon has its own mask", () => {
  const clouds = { time: "night", weather: "cloudy" };
  for (const [width, count] of [[390, 1], [624, 1], [625, 2], [1120, 2], [1920, 4]]) {
    assert.equal(renderSkyLayerSvg(clouds, width).match(/sky-clouds-a/g).length, count);
  }
  assert.match(renderSkyLayerSvg(clouds, 1120), /viewBox="0 0 700 520"/);
  const moon = renderSkyLayerSvg({ time: "night", weather: "clear" }, 390, "settings");
  assert.match(moon, /id="settings-moon-mask"/);
  assert.match(moon, /url\(#settings-moon-mask\)/);
});

test("fog credit under Next 24 hours only appears when fog is current", () => {
  const fogRaw = readJson("ios/WeatherConsensusTests/Fixtures/fixture-sample-fog-kitimat-2026-11-29T1616Z.json");
  const forecast = decodeForecast(fogRaw);
  const freshNow = new Date(forecast.fog.issuedAt.getTime() + 60 * 60_000);
  const staleNow = new Date(forecast.fog.issuedAt.getTime() + 30 * 3600_000);
  assert.equal(fogIsCurrent(forecast.fog, freshNow), true);
  assert.equal(fogIsCurrent(forecast.fog, staleNow), false);

  const sky = skyStyleFor(forecast, staleNow, true);
  const staleHtml = renderWeatherPage(
    { forecast, now: staleNow, loading: false, settings: DEFAULT_SETTINGS, agreementDetails: [] },
    sky
  );
  assert.ok(!staleHtml.includes("next-day-fog-credit"), "stale fog must not show ECCC fog credit line");
});

test("Weather page renders cleanly with imperial units", () => {
  const beta = decodeForecast(readJson("ios/WeatherConsensusTests/Fixtures/fixture-kitimat-beta-2026-11-28T0557Z.json"));
  const now = new Date("2026-11-28T06:30:00Z");
  const sky = skyStyleFor(beta, now, true);
  const imperial = {
    temperatureUnit: "fahrenheit",
    rainUnit: "inches",
    windUnit: "milesPerHour",
    pressureUnit: "inchesOfMercury",
    livingSky: true,
  };
  const html = renderWeatherPage(
    { forecast: beta, now, loading: false, expandedDay: beta.days[0].day, settings: imperial, agreementDetails: [] },
    sky
  );
  assert.ok(html.includes("°F"));
  assert.ok(html.includes(`${NBSP}in`));
  assert.ok(html.includes("inHg"));
  assert.ok(html.includes(`3.6${NBSP}°F`));
  assert.ok(html.includes(`Chance of 0.04${NBSP}in or more`));
  assert.ok(!html.includes("\u2014"));
});
