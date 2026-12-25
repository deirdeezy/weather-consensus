import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { renderModal, renderWeatherPage } from "../../web/js/render.js";
import { decodeForecast } from "../../web/js/decode.js";
import { skyStyleFor } from "../../web/js/sky.js";
import { DEFAULT_SETTINGS } from "../../web/js/settings.js";
import { activeAlerts, isAlertCheckGood } from "../../web/js/format.js";
import { createUsWarnings, readUsWarnings } from "../../web/js/us-warnings.js";

const fixture = name => JSON.parse(fs.readFileSync(new URL(`../fixtures/nws/${name}.json`, import.meta.url), "utf8"));
const now = new Date("2026-12-25T18:00:00Z");
const escaped = text => text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#39;");
const reply = (body, status = 200) => ({ ok: status === 200, status, json: async () => body });

const base = JSON.parse(fs.readFileSync(new URL("../fixtures/parity/sample-new-york-spring.document.expected.json", import.meta.url), "utf8"));
/** The sample document as a place elsewhere: only the place's name, id and time zone change. */
function place(timezone, name = "Sample town") {
  const doc = decodeForecast({ ...base, place: { ...base.place, name, timezone } });
  assert.equal(doc.alerts, null);
  return doc;
}
const page = (forecast, at = now) => renderWeatherPage({ forecast, now: at, loading: false, settings: DEFAULT_SETTINGS, agreementDetails: [] }, skyStyleFor(forecast, at));

const NOT_COVERED = "Warnings are not covered here yet";
const ALL_CLEAR = /no (active |current )?(warnings|alerts)|all clear|nothing in effect/i;

test("a place without warnings coverage says so, with the reason behind the i button", () => {
  for (const zone of ["Europe/London", "America/Halifax", "America/Vancouver", "Asia/Tokyo"]) {
    const html = page(place(zone));
    assert.ok(html.includes(NOT_COVERED), zone);
    assert.ok(html.includes('data-action="open-warnings-info"'), zone);
    assert.doesNotMatch(html, ALL_CLEAR);
  }
  const modal = renderModal({ modal: { type: "warnings-info" }, forecast: place("Europe/London"), now, settings: DEFAULT_SETTINGS });
  assert.match(modal, /official weather service/);
});

test("the US replies are read as the shared list says, with every word as issued", () => {
  const expected = fixture("expected");
  for (const [name, events] of Object.entries(expected)) {
    const raw = fixture(name);
    const alerts = readUsWarnings(raw, now);
    const iso = d => d && d.toISOString().replace(".000", "");
    assert.deepEqual(alerts.events.map(e => ({
      id: e.id, colour: e.colour, issued_at: iso(e.issuedAt), ends_at: iso(e.endsAt), expires_at: iso(e.expiresAt),
    })), events, name);
    for (const e of alerts.events) {
      const p = raw.features.find(f => f.properties.id === e.id).properties;
      assert.deepEqual([e.description, e.headline, e.text, e.instruction, e.office, e.area, e.severity],
        [p.event, p.headline, p.description, p.instruction, p.senderName, p.areaDesc, p.severity]);
    }
    assert.ok(isAlertCheckGood(alerts, now), name);
  }
});

test("a US warning's card has its name, office and issue time, tinted by severity", () => {
  const forecast = place("America/New_York");
  forecast.alerts = readUsWarnings(fixture("southern-erie-ny"), now);
  const html = page(forecast);
  assert.ok(html.includes("Lake Effect Snow Warning") && html.includes("Lakeshore Flood Advisory"));
  assert.ok(html.includes("NWS Buffalo NY, issued 4:32 AM"), "source and issue time");
  assert.ok(html.includes("Until Sat 7:00 AM"));
  assert.ok(html.includes("--alert-level:#FF6259"), "Extreme is red");
  assert.ok(html.includes("--alert-level:#C9D6EA"), "Minor has no colour");
  assert.ok(!html.includes(NOT_COVERED) && !/Environment Canada/.test(html));
});

test("a warning with no end time does not claim one", () => {
  const forecast = place("America/Phoenix");
  forecast.alerts = readUsWarnings(fixture("phoenix-az"), now);
  const html = page(forecast);
  assert.ok(html.includes("Air Quality Alert"));
  assert.ok(!/Until /.test(html.slice(html.indexOf("alerts-section"), html.indexOf("</section>", html.indexOf("alerts-section")))));
});

test("the details show the full text, unchanged", () => {
  for (const name of ["southern-erie-ny", "lake-tahoe-ca", "phoenix-az"]) {
    const forecast = place("America/New_York");
    forecast.alerts = readUsWarnings(fixture(name), now);
    for (const e of activeAlerts(forecast.alerts, now)) {
      const html = renderModal({ modal: { type: "alert", id: e.id }, forecast, now, settings: DEFAULT_SETTINGS });
      for (const words of [e.description, e.headline, e.text, e.instruction, e.office, e.area].filter(Boolean)) {
        assert.ok(html.includes(escaped(words)), `${name}: ${words.slice(0, 60)}`);
      }
      assert.ok(html.includes("US National Weather Service"));
      assert.ok(!/Environment Canada/.test(html));
    }
  }
});

test("a good reply with nothing in effect adds no all-clear line", () => {
  const forecast = place("America/New_York");
  forecast.alerts = readUsWarnings(fixture("none-new-york"), now);
  const html = page(forecast);
  assert.doesNotMatch(html, ALL_CLEAR);
  assert.ok(!html.includes(NOT_COVERED));
  assert.ok(!html.includes("alert-not-checked"));
});

test("a failed, refused, unreadable or old check says it could not check", async () => {
  const point = { id: "point-x", lat: 42.7, lon: -78.7 };
  const bad = [
    async () => { throw new TypeError("offline"); },
    async () => reply({}, 503),
    async () => reply(fixture("refused-outside-us"), 400),
    async () => reply({ title: "not a list" }),
    async () => { return { ok: true, status: 200, json: async () => { throw new SyntaxError("cut short"); } }; },
  ];
  for (const fetcher of bad) {
    const warnings = createUsWarnings({ fetcher });
    await warnings.check(point, now);
    const forecast = place("America/New_York");
    forecast.alerts = warnings.current(point.id);
    assert.ok(!isAlertCheckGood(forecast.alerts, now));
    const html = page(forecast);
    assert.ok(html.includes("Could not check US warnings"));
    assert.ok(html.includes("Warnings may be in effect."));
    assert.doesNotMatch(html, ALL_CLEAR);
  }
  // Half an hour after a good check with nothing in effect.
  const forecast = place("America/New_York");
  forecast.alerts = readUsWarnings(fixture("none-new-york"), now);
  assert.ok(!page(forecast, new Date(now.getTime() + 30 * 60_000)).includes("Could not check"));
  assert.ok(page(forecast, new Date(now.getTime() + 31 * 60_000)).includes("Could not check US warnings since 1:00 PM"));
  // The service answers, but its own list is old.
  forecast.alerts = readUsWarnings({ ...fixture("none-new-york"), updated: "2026-12-25T12:00:00+00:00" }, now);
  assert.ok(page(forecast).includes("Could not check US warnings"));
  forecast.alerts = readUsWarnings({ ...fixture("none-new-york"), updated: undefined }, now);
  assert.ok(page(forecast).includes("Could not check US warnings"));
});

test("before the first answer the page says it is checking", () => {
  const forecast = place("America/New_York");
  forecast.alerts = createUsWarnings({ fetcher: async () => reply({}) }).current("point-x");
  const html = page(forecast);
  assert.ok(html.includes("Checking US warnings"));
  assert.doesNotMatch(html, ALL_CLEAR);
});

test("a failed check keeps the warnings already read and says it could not check", async () => {
  let answer = async () => reply(fixture("southern-erie-ny"));
  const warnings = createUsWarnings({ fetcher: (...a) => answer(...a) });
  const point = { id: "point-x", lat: 42.7, lon: -78.7 };
  await warnings.check(point, now);
  answer = async () => { throw new TypeError("offline"); };
  await warnings.check(point, new Date(now.getTime() + 600_000));
  const forecast = place("America/New_York");
  forecast.alerts = warnings.current(point.id);
  const html = page(forecast, new Date(now.getTime() + 600_000));
  assert.ok(html.includes("Lake Effect Snow Warning"));
  assert.ok(html.includes("Could not check US warnings since 1:00 PM"));
  // Another place never shows these.
  assert.equal(warnings.current("point-y").events.length, 0);
});

test("one damaged warning keeps the others and is not hidden", () => {
  const raw = fixture("southern-erie-ny");
  raw.features[1] = { ...raw.features[1], properties: { ...raw.features[1].properties, event: null } };
  const forecast = place("America/New_York");
  forecast.alerts = readUsWarnings(raw, now);
  const html = page(forecast);
  assert.ok(html.includes("Lake Effect Snow Warning"));
  assert.ok(html.includes("Some US warnings could not be read"));
});

test("tests, exercises and cancelled messages are not shown as warnings", () => {
  const raw = fixture("southern-erie-ny");
  raw.features = raw.features.map((f, i) => ({ ...f, properties: { ...f.properties, ...(i ? { messageType: "Cancel" } : { status: "Test" }) } }));
  assert.equal(readUsWarnings(raw, now).events.length, 0);
});

test("one plain request per check: the point, no key, no cookies, no referrer", async () => {
  const calls = [];
  const warnings = createUsWarnings({ fetcher: async (url, options) => { calls.push([url, options]); return reply(fixture("none-new-york")); } });
  const point = { id: "yuma", lat: 32.6927, lon: -114.6277 };
  await warnings.check(point, now);
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], "https://api.weather.gov/alerts/active?point=32.6927,-114.6277&status=actual");
  assert.equal(calls[0][1].credentials, "omit");
  assert.equal(calls[0][1].referrerPolicy, "no-referrer");
  // Asked again after 10 minutes, or a minute after a failure.
  assert.equal(warnings.due(point.id, new Date(now.getTime() + 9 * 60_000)), false);
  assert.equal(warnings.due(point.id, new Date(now.getTime() + 10 * 60_000)), true);
  assert.equal(warnings.due("other", now), true);
  const failing = createUsWarnings({ fetcher: async () => reply({}, 500) });
  await failing.check(point, now);
  assert.equal(failing.due(point.id, new Date(now.getTime() + 59_000)), false);
  assert.equal(failing.due(point.id, new Date(now.getTime() + 60_000)), true);
});
