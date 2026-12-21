import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { decodeForecast } from "../../web/js/decode.js";
import { DEFAULT_SETTINGS } from "../../web/js/settings.js";
import { NBSP, fogHintReadingLine, FOG_HINT_EXPLAINER } from "../../web/js/format.js";
import { skyStyleFor } from "../../web/js/sky.js";
import { renderWeatherPage, renderModal } from "../../web/js/render.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const FIXTURE_PATH = path.join(
  ROOT,
  "ios/WeatherConsensusTests/Fixtures/fixture-sample-fog-kitimat-2026-11-29T1616Z.json"
);

// 29 Nov 2026 16:30 UTC (morning in America/Vancouver), matching the sample fog fixture's "Today" morning mention.
const NOW = new Date("2026-11-29T16:30:00Z");

const SAMPLE_HINT = {
  basis: "station",
  humidity: 98,
  spread_c: 0.5,
  wind_kmh: 2.0,
  observed_at: "2026-11-29T16:15:00Z",
  rule: "D2, docs/ALGORITHM.md",
};

function makeForecast({ withHint = false, withEccc = false, mistOnly = false, whileFalling = false, conditionClass = null } = {}) {
  const raw = JSON.parse(fs.readFileSync(FIXTURE_PATH, "utf8"));
  if (withHint) {
    raw.now.fog_hint = whileFalling ? { ...SAMPLE_HINT, while_falling: true } : { ...SAMPLE_HINT };
  } else {
    delete raw.now.fog_hint;
  }
  if (conditionClass) {
    raw.now.condition = {
      class: conditionClass,
      falling: conditionClass === "rain" || conditionClass === "snow" || conditionClass === "mixed",
      phase: conditionClass === "rain" || conditionClass === "snow" || conditionClass === "mixed" ? conditionClass : null,
      cloud_pct: 100,
      method: "median_v0",
    };
  }
  if (!withEccc) {
    delete raw.fog;
  } else if (mistOnly) {
    for (const m of raw.fog.mentions) {
      m.kind = "mist";
      m.text = "Mist dissipating in the morning.";
    }
  }
  return decodeForecast(raw);
}

function makeState(forecast, overrides = {}) {
  return {
    forecast,
    now: NOW,
    loading: false,
    settings: DEFAULT_SETTINGS,
    expandedDay: null,
    nowTilesExpanded: false,
    agreementDetails: [],
    modal: null,
    ...overrides,
  };
}

function stripTags(html) {
  return html.replace(/<[^>]+>/g, " ");
}

test("decodeForecast decodes now.fog_hint when present and tolerates absence or malformed object", () => {
  const withHint = makeForecast({ withHint: true });
  assert.deepEqual(withHint.now.fogHint, {
    basis: "station",
    humidity: 98,
    spreadC: 0.5,
    windKMH: 2.0,
    observedAt: new Date("2026-11-29T16:15:00Z"),
    rule: "D2, docs/ALGORITHM.md",
    whileFalling: false,
  });

  const wetHint = makeForecast({ withHint: true, whileFalling: true, conditionClass: "rain" });
  assert.equal(wetHint.now.fogHint.whileFalling, true);
  assert.equal(wetHint.now.condition.condition, "rain");

  const withoutHint = makeForecast({ withHint: false });
  assert.equal(withoutHint.now.fogHint, null);

  const raw = JSON.parse(fs.readFileSync(FIXTURE_PATH, "utf8"));
  raw.now.fog_hint = { basis: "station", humidity: "high" };
  assert.equal(decodeForecast(raw).now.fogHint, null);
});

test("now card Possible fog chip shows for hint only, ECCC only, both, and hides for neither", () => {
  const cases = [
    { name: "hint only", opts: { withHint: true, withEccc: false }, want: true },
    { name: "ECCC only", opts: { withHint: false, withEccc: true }, want: true },
    { name: "ECCC mist only still says Possible fog on now card", opts: { withHint: false, withEccc: true, mistOnly: true }, want: true },
    { name: "both", opts: { withHint: true, withEccc: true }, want: true },
    { name: "neither", opts: { withHint: false, withEccc: false }, want: false },
  ];

  for (const c of cases) {
    const forecast = makeForecast(c.opts);
    const sky = skyStyleFor(forecast, NOW, true);
    const html = renderWeatherPage(makeState(forecast), sky);
    const hasChip = /class="fog-chip[ "]/.test(html);
    assert.equal(hasChip, c.want, `${c.name}: expected chip=${c.want}`);
    if (c.want) {
      assert.match(html, /class="fog-chip[^"]*"[^>]*>[\s\S]*?<span>Possible fog<\/span>/, c.name);
    }
    if (c.opts.mistOnly) {
      // G2: day parts show Environment Canada's mist sentence, as the app's Next 24 hours does.
      assert.match(html, /class="timeline-fog"[^>]*>[^<]*[Mm]ist/);
    }
  }
});

test("fog-now modal renders station section, ECCC section, or both in order with user units", () => {
  // Station hint only (no ECCC fog block)
  const hintOnly = makeForecast({ withHint: true, withEccc: false });
  const hintModal = renderModal(makeState(hintOnly, { modal: { type: "fog-now" } }));
  assert.ok(hintModal.includes("Possible fog"));
  assert.ok(hintModal.includes("Station reading"));
  assert.ok(hintModal.includes(`Humidity 98%, air and dew point 0.5${NBSP}°C apart, wind 2${NBSP}km/h.`));
  assert.ok(hintModal.includes(FOG_HINT_EXPLAINER));
  assert.ok(!hintModal.includes("Environment and Climate Change Canada"));
  assert.ok(!hintModal.includes("\u2014"));
  assert.ok(!hintModal.includes("--"));
  assert.ok(!/\bblends?\b|\bblended\b/i.test(stripTags(hintModal)));

  // Imperial units: spread converts as difference (0.5 * 1.8 = 0.9 °F), wind converts to mph (10 km/h -> 6 mph)
  assert.equal(
    fogHintReadingLine({ humidity: 98, spreadC: 0.5, windKMH: 10.0 }, { temperature: "fahrenheit", wind: "milesPerHour" }),
    `Humidity 98%, air and dew point 0.9${NBSP}°F apart, wind 6${NBSP}mph.`
  );
  const imperialModal = renderModal(
    makeState(hintOnly, {
      modal: { type: "fog-now" },
      settings: { ...DEFAULT_SETTINGS, temperatureUnit: "fahrenheit", windUnit: "milesPerHour" },
    })
  );
  assert.ok(imperialModal.includes(`0.9${NBSP}°F apart, wind 1${NBSP}mph.`));

  // ECCC forecast only (no station hint)
  const ecccOnly = makeForecast({ withHint: false, withEccc: true });
  const ecccModal = renderModal(makeState(ecccOnly, { modal: { type: "fog-now" } }));
  assert.ok(ecccModal.includes("Possible fog"));
  assert.ok(!ecccModal.includes("Station reading"));
  assert.ok(ecccModal.includes("Today: Fog patches dissipating near noon."));
  assert.ok(ecccModal.includes("Data Source: Environment and Climate Change Canada"));

  // Both present: Station reading comes before ECCC forecast
  const both = makeForecast({ withHint: true, withEccc: true });
  const bothModal = renderModal(makeState(both, { modal: { type: "fog-now" } }));
  const stationIdx = bothModal.indexOf("Station reading");
  const ecccIdx = bothModal.indexOf("Today: Fog patches dissipating near noon.");
  assert.ok(stationIdx > 0 && ecccIdx > stationIdx, "station reading should appear before ECCC forecast");
  assert.ok(bothModal.includes("Data Source: Environment and Climate Change Canada"));

  // Neither present: modal stays empty
  const neither = makeForecast({ withHint: false, withEccc: false });
  assert.equal(renderModal(makeState(neither, { modal: { type: "fog-now" } })), "");
});

test("Possible fog chip and popup show during rain, snow and mixed with visibility note when while_falling is true", () => {
  for (const cond of ["rain", "snow", "mixed"]) {
    const forecast = makeForecast({ withHint: true, withEccc: false, whileFalling: true, conditionClass: cond });
    const sky = skyStyleFor(forecast, NOW, true);
    const html = renderWeatherPage(makeState(forecast), sky);
    assert.match(html, /class="fog-chip[^"]*"[^>]*>[\s\S]*?<span>Possible fog<\/span>/, `chip visible in ${cond}`);

    const modal = renderModal(makeState(forecast, { modal: { type: "fog-now" } }));
    assert.ok(
      modal.includes(
        `Humidity 98%, air and dew point 0.5${NBSP}°C apart, wind 2${NBSP}km/h. Rain or snow can also cut visibility.`
      ),
      `station line includes visibility note in ${cond}`
    );
    assert.ok(!modal.includes("\u2014"));
    assert.ok(!modal.includes("--"));
    assert.ok(!/\bblends?\b|\bblended\b/i.test(stripTags(modal)));
  }

  // Dry hint does not include the rain/snow visibility note.
  const dry = makeForecast({ withHint: true, withEccc: false, whileFalling: false });
  const dryModal = renderModal(makeState(dry, { modal: { type: "fog-now" } }));
  assert.ok(!dryModal.includes("Rain or snow can also cut visibility."));
});
