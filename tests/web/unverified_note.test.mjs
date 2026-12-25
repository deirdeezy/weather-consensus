import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { decodeForecast } from "../../web/js/decode.js";
import { DEFAULT_SETTINGS } from "../../web/js/settings.js";
import { CALM_SKY } from "../../web/js/sky.js";
import { renderWeatherPage, renderModal, UNVERIFIED_INFO_NOTE } from "../../web/js/render.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const WEB_DIR = path.join(ROOT, "web");

const ACTION_TO_MODAL = {
  "open-no-station-info": "no-station",
  "open-town-blend-info": "town-blend",
  "open-now-info": "now-info",
  "open-model-now-info": "model-now-info",
  "open-next-day-info": "next-day-info",
  "open-hourly-info": "hourly-info",
  "open-certainty-info": "certainty-info",
  "open-marine-days-info": "marine-days-info",
};

function loadBetaForecast() {
  const raw = JSON.parse(
    fs.readFileSync(
      path.join(ROOT, "ios/WeatherConsensus/PreviewContent/preview-beta-kitimat-2026-11-28T0557Z.json"),
      "utf8"
    )
  );
  return decodeForecast(raw);
}

function renderedInfoModalTypes(html) {
  const matches = [...html.matchAll(/data-action="(open-[a-z-]+-info)"/g)];
  return [...new Set(matches.map((m) => ACTION_TO_MODAL[m[1]]).filter(Boolean))];
}

function modalsWithNote(forecast, now, page, modalTypes) {
  return modalTypes.filter((type) => {
    const html = renderModal({
      page,
      forecast,
      now,
      settings: DEFAULT_SETTINGS,
      modal: { type },
    });
    return html.includes(UNVERIFIED_INFO_NOTE);
  });
}

test("UNVERIFIED_INFO_NOTE is defined in one place in web/", () => {
  const hits = [];
  for (const entry of fs.readdirSync(path.join(WEB_DIR, "js"), { withFileTypes: true })) {
    if (!entry.isFile() || !entry.name.endsWith(".js")) continue;
    const content = fs.readFileSync(path.join(WEB_DIR, "js", entry.name), "utf8");
    const count = content.split(UNVERIFIED_INFO_NOTE).length - 1;
    if (count > 0) hits.push([entry.name, count]);
  }
  assert.deepEqual(hits, [["render.js", 1]]);
});

test("Weather page with Next 24 hours shows the note only in the Next 24 hours popup", () => {
  const forecast = loadBetaForecast();
  const now = new Date(forecast.now.observedAt.getTime() + 30 * 60_000);
  const state = {
    page: "weather",
    forecast,
    now,
    settings: DEFAULT_SETTINGS,
    expandedDay: null,
    showingSaved: false,
  };
  const html = renderWeatherPage(state, CALM_SKY);
  const modalTypes = renderedInfoModalTypes(html);
  assert.ok(modalTypes.includes("next-day-info"));
  assert.ok(modalTypes.includes("hourly-info"));
  assert.ok(modalTypes.includes("certainty-info"));
  assert.deepEqual(modalsWithNote(forecast, now, "weather", modalTypes), ["next-day-info"]);
});

test("Weather page without Next 24 hours falls back to Hour by hour when present", () => {
  const forecast = loadBetaForecast();
  forecast.hourlyStrip = forecast.hourlyStrip.filter((h) => h.hours === 3);
  const now = new Date(forecast.hourlyStrip[0].time.getTime() + 30 * 60_000);
  const html = renderWeatherPage(
    {
      page: "weather",
      forecast,
      now,
      settings: DEFAULT_SETTINGS,
      expandedDay: null,
      showingSaved: false,
    },
    CALM_SKY
  );
  const modalTypes = renderedInfoModalTypes(html);
  assert.ok(!modalTypes.includes("next-day-info"));
  assert.ok(modalTypes.includes("hourly-info"));
  assert.deepEqual(modalsWithNote(forecast, now, "weather", modalTypes), ["hourly-info"]);
});

test("Weather page without Next 24 hours or Hour by hour falls back to 14-day forecast", () => {
  for (const isPointForecast of [false, true]) {
    const forecast = loadBetaForecast();
    forecast.hourlyStrip = [];
    forecast.isPointForecast = isPointForecast;
    if (isPointForecast) {
      forecast.now = null;
      forecast.place.consensusOnly = true;
    }
    const now = new Date("2026-11-28T06:27:00Z");
    const html = renderWeatherPage(
      {
        page: "weather",
        forecast,
        now,
        settings: DEFAULT_SETTINGS,
        expandedDay: null,
        showingSaved: false,
      },
      CALM_SKY
    );
    const modalTypes = renderedInfoModalTypes(html);
    assert.ok(!modalTypes.includes("next-day-info"));
    assert.ok(!modalTypes.includes("hourly-info"));
    assert.ok(modalTypes.includes("certainty-info"));
    assert.deepEqual(modalsWithNote(forecast, now, "weather", modalTypes), ["certainty-info"]);
  }
});

test("Consensus and Marine pages never show the unverified note in any popup", () => {
  const forecast = loadBetaForecast();
  const now = new Date(forecast.now.observedAt.getTime() + 30 * 60_000);
  const allModalTypes = Object.values(ACTION_TO_MODAL);
  assert.deepEqual(modalsWithNote(forecast, now, "consensus", allModalTypes), []);
  assert.deepEqual(modalsWithNote(forecast, now, "marine", allModalTypes), []);
});
