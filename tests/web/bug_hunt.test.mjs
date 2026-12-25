// Bugs found by reading the website beside the iPhone and Mac app (24 Dec 2026). SAMPLE values, no live service.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { setImmediate as tick } from "node:timers/promises";
import { decodeForecast, decodeMarine, decodePlacesCatalogue, upcomingDaysFor } from "../../web/js/decode.js";
import { activeAlerts, alertNotCheckedTitle, fogMentionsForDate, freshnessInfo, isAlertCheckGood } from "../../web/js/format.js";
import { DOUGLAS_CHANNEL } from "../../web/js/marine.js";
import { renderWeatherPage } from "../../web/js/render.js";
import { skyStyleFor } from "../../web/js/sky.js";
import { DEFAULT_SETTINGS } from "../../web/js/settings.js";

const TZ = "America/Vancouver";
const HOUR = 3600_000;
const iso = (ms) => new Date(ms).toISOString().replace(".000Z", "Z");

/** A SAMPLE place file issued at `issued`, days from `first` on. */
function sample({ id = "kitimat", name = "Kitimat", issued = "2026-12-23T20:12:00Z", first = "2026-12-24", count = 14, zone = TZ, high = 5, ...rest } = {}) {
  const day0 = Date.parse(first + "T00:00:00Z");
  return {
    schema_version: 1,
    place: { id, name, lat: 54.05, lon: -128.63, timezone: zone, truth_station: { network: "ECCC", id: "1", name: "SAMPLE" } },
    issued_at: issued,
    issue_date: iso(day0 - 24 * HOUR).slice(0, 10),
    stale_after_hours: 6,
    sources: [{ id: "gem_seamless", label: "SAMPLE" }],
    days: Array.from({ length: count }, (_, i) => ({
      day: i + 1, date: iso(day0 + i * 24 * HOUR).slice(0, 10), high: high + i, low: i, precip_mm: 0, precip_chance: 0,
      certainty: 80, tier: "High", weights: [{ id: "gem_seamless", weight: 1 }], condition: "cloudy",
    })),
    credits: [],
    ...rest,
  };
}
const event = (description, more = {}) => ({ type: "warning", description, issued_at: "2026-12-23T19:00:00Z", expires_at: "2026-12-25T19:00:00Z", url: "https://weather.gc.ca/", ...more });
const alerts = (at, events = [], more = {}) => ({
  checked_at: at, file_sent_at: at, stale_after_minutes: 90, stale: false, check_verified: true, check_problem: null, site_name: "SAMPLE", events, ...more,
});
const page = (doc, now) => {
  const forecast = decodeForecast(doc);
  const at = new Date(now);
  return renderWeatherPage({ forecast, now: at, settings: DEFAULT_SETTINGS }, skyStyleFor(forecast, at));
};

// MARK: Rules

test("alert check: ECCC's file counts for 2 hours and clocks may differ by 5 minutes, as in the app and backend", () => {
  const now = Date.parse("2026-12-23T20:20:00Z");
  const good = (more) => isAlertCheckGood(decodeForecast(sample({ alerts: alerts(iso(now - 600_000), [], more) })).alerts, new Date(now));
  assert.equal(good({ file_sent_at: iso(now - 120 * 60_000) }), true);
  assert.equal(good({ file_sent_at: iso(now - 121 * 60_000) }), false);
  assert.equal(good({ checked_at: iso(now + 5 * 60_000) }), true);
  assert.equal(good({ checked_at: iso(now + 6 * 60_000) }), false);
  assert.match(page(sample({ alerts: alerts(iso(now - 600_000), [], { file_sent_at: iso(now - 150 * 60_000) }) }), now), /Alerts not checked since/);
});

test("alert check: a problem named by the backend is never a clear", () => {
  const now = "2026-12-23T20:20:00Z";
  const read = decodeForecast(sample({ alerts: alerts(now, [], { check_problem: "SAMPLE problem" }) })).alerts;
  assert.equal(isAlertCheckGood(read, new Date(now)), false);
  assert.equal(alertNotCheckedTitle(read, new Date(now), TZ), "Alerts check incomplete");
});

test("an alerts block that cannot be read says not checked; an older file without one says nothing", () => {
  const now = "2026-12-23T20:20:00Z";
  for (const bad of [null, "SAMPLE", [], 7]) assert.match(page(sample({ alerts: bad }), now), /Alerts not checked yet/);
  assert.doesNotMatch(page(sample(), now), /not checked/);
});

test("marine warnings that cannot all be read refuse the file instead of passing as none", () => {
  const doc = (events) => ({
    version: 1, published: 1_800_000_000, area: DOUGLAS_CHANNEL.id,
    tides: { station: DOUGLAS_CHANNEL.station, mode: "linkOnly", datum: "Chart Datum" },
    official: { site: DOUGLAS_CHANNEL.site, updated: 1_800_000_000, checked: 1_800_000_000, complete: true, products: [], events },
  });
  const gale = { name: "Gale warning", location: "SAMPLE", status: "IN EFFECT" };
  assert.equal(decodeMarine(doc([gale]), DOUGLAS_CHANNEL).official.events.length, 1);
  for (const bad of [null, { 0: gale }, ["Gale warning"], [{ ...gale, status: null }]]) {
    assert.throws(() => decodeMarine(doc(bad), DOUGLAS_CHANNEL), /could not be read/);
  }
});

test("the days list starts tomorrow and never falls back to days that have passed", () => {
  const forecast = decodeForecast(sample({ count: 3 }));
  const dates = (now) => upcomingDaysFor(forecast, new Date(now)).map((d) => d.date.raw);
  assert.deepEqual(dates("2026-12-23T20:20:00Z"), ["2026-12-24", "2026-12-25", "2026-12-26"]);
  assert.deepEqual(dates("2026-12-24T12:00:00Z"), ["2026-12-25", "2026-12-26"]); // the 24th is today now
  assert.deepEqual(dates("2027-01-05T12:00:00Z"), []);
});

test("a file written late in the evening keeps tomorrow, from its own current day", () => {
  // Days change at 06 UTC: at 11 PM on Dec 30 (UTC-7) or 10 PM (UTC-8) the file's current day is already the 31st.
  const late = sample({ issued: "2026-12-31T06:12:00Z", first: "2027-01-01", today: { date: "2026-12-31", high: 3, low: -2, precip_mm: 4, precip_chance_rest: 90, condition: "rain" } });
  const now = "2026-12-31T06:20:00Z";
  const [day] = upcomingDaysFor(decodeForecast(late), new Date(now));
  assert.deepEqual([day.day, day.date.raw, day.high, day.low, day.precipChance, day.certainty], [0, "2026-12-31", 3, -2, null, null]);
  const html = page(late, now);
  assert.match(html, /<div class="ol-col is-tomorrow" role="group" aria-label="Tomorrow, /);
  assert.doesNotMatch(html, /data-day="0"/);
  delete late.today;
  assert.match(page(late, now), /Not available yet/);
});

test("Hour by hour covers 24 hours when an old file has only 3-hour blocks left", () => {
  const start = Date.parse("2026-12-24T00:00:00Z");
  const series = (from, step, n) => ({ step_h: step, time: Array.from({ length: n }, (_, i) => iso(from + i * step * HOUR)), temp: Array(n).fill(4), condition: Array(n).fill("cloudy") });
  const doc = sample({ hourly: series(start, 1, 48), blocks: series(start + 48 * HOUR, 3, 16) });
  const count = (now) => page(doc, now).match(/aria-label="Hour by hour"[\s\S]*?<\/section>/)[0].match(/class="ol-col"/g).length;
  assert.equal(count(start + 10 * 60_000), 24);
  assert.equal(count(start + 50 * HOUR), 8);
});

test("a time zone the browser does not know falls back instead of stopping the page", () => {
  const own = Intl.DateTimeFormat().resolvedOptions().timeZone;
  assert.equal(decodeForecast(sample({ zone: "Mars/Olympus" })).place.timeZone, own);
  assert.match(page(sample({ zone: "Mars/Olympus" }), "2026-12-23T20:20:00Z"), /<h1>Kitimat<\/h1>/);
  assert.equal(decodePlacesCatalogue({ places: [{ id: "a", name: "A", timezone: "Mars/Olympus" }] })[0].timeZone, own);
});

test("a searched place says when it was fetched, not that the forecast was updated then", () => {
  const text = (id, hours) => freshnessInfo(decodeForecast(sample({ id })), new Date(Date.parse("2026-12-23T20:12:00Z") + hours * HOUR)).updatedText;
  assert.equal(text("point-5478n-12718w", 0), "Fetched less than an hour ago · model run time unknown");
  assert.equal(text("point-5478n-12718w", 1), "Fetched 1 hour ago · model run time unknown");
  assert.equal(text("point-5478n-12718w", 3), "Fetched 3 hours ago · model run time unknown");
  assert.equal(text("kitimat", 3), "Updated 3 hours ago");
});

test("a fog sentence shows on its own day's row only", () => {
  const fog = { issued_at: "2026-12-23T20:00:00Z", mentions: [{ date: "2026-12-24", period: "night", period_name: "Thursday night", kind: "fog patches", text: "SAMPLE",
    parts: [{ date: "2026-12-24", part: "evening" }, { date: "2026-12-25", part: "night" }], from: "2026-12-25T01:00:00Z", to: "2026-12-25T13:00:00Z" }] };
  const forecast = decodeForecast(sample({ fog }));
  const on = (i) => fogMentionsForDate(forecast.fog, forecast.days[i].date, new Date("2026-12-23T21:00:00Z")).length;
  assert.deepEqual([on(0), on(1)], [1, 0]);
});

test("Certainty never shows where no station checks the high", () => {
  const doc = sample();
  doc.days[1].scored = { high: false };
  assert.deepEqual(decodeForecast(doc).days.slice(0, 2).map((d) => [d.certainty, d.certaintyTier]), [[80, "High"], [null, null]]);
  doc.place.consensus_only = true;
  assert.ok(decodeForecast(doc).days.every((d) => d.certainty === null && d.certaintyTier === null));
});

// MARK: The page itself, with a stand-in DOM, clock and network

let opened = 0;
async function openApp(t, { now, files, storage = {}, query = "" }) {
  t.mock.timers.enable({ apis: ["Date"], now: Date.parse(now) });
  const values = new Map(Object.entries(storage).map(([k, v]) => [k, JSON.stringify(v)]));
  const localStorage = {
    getItem: (k) => values.get(k) ?? null, setItem: (k, v) => values.set(k, v), removeItem: (k) => values.delete(k),
    key: (i) => [...values.keys()][i] ?? null, get length() { return values.size; },
  };
  const node = () => ({ style: {}, dataset: {}, innerHTML: "" });
  const nodes = { app: node(), "modal-root": node(), "sky-backdrop": node() };
  const events = {}, windowEvents = {}, intervals = [], calls = [];
  const fakes = {
    window: { location: { search: query }, localStorage, innerWidth: 1024, addEventListener: (k, f) => { windowEvents[k] = f; }, setInterval: (f) => intervals.push(f) },
    localStorage,
    document: { visibilityState: "visible", documentElement: { lang: "en", style: { setProperty() {} } }, getElementById: (id) => nodes[id],
      querySelector: () => null, querySelectorAll: () => [], addEventListener: (k, f) => { events[k] = f; } },
    navigator: {},
    fetch: async (url) => {
      calls.push(url);
      const body = files[url];
      return body === undefined ? new Response("", { status: 404 }) : Response.json(body);
    },
  };
  for (const [key, value] of Object.entries(fakes)) {
    const old = Object.getOwnPropertyDescriptor(globalThis, key);
    Object.defineProperty(globalThis, key, { value, configurable: true, writable: true });
    t.after(() => old ? Object.defineProperty(globalThis, key, old) : delete globalThis[key]);
  }
  const settle = async () => { for (let i = 0; i < 30; i++) await tick(); };
  await import(`../../web/js/app.js?bug-hunt-${++opened}`);
  await settle();
  return {
    app: nodes.app, modal: nodes["modal-root"], document: fakes.document, events, calls, settle,
    stored: (k) => JSON.parse(values.get(k) ?? "null"),
    click: (action, data = {}) => events.click({ target: { closest: () => ({ dataset: { action, ...data } }) } }),
    async minutes(n) {
      for (let i = 0; i < n; i++) { t.mock.timers.setTime(Date.now() + 60_000); intervals.forEach((f) => f()); await settle(); }
    },
  };
}
const catalogue = { places: [["kitimat", "Kitimat"], ["terrace", "Terrace"]].map(([id, name]) => ({ id, name, lat: 54, lon: -128, timezone: TZ })) };

test("an open tab picks up a new warning by itself, and a hidden one does when it is shown again", async (t) => {
  const files = { "../places.json": catalogue, "../kitimat.json": sample({ alerts: alerts("2026-12-23T20:12:00Z") }) };
  const web = await openApp(t, { now: "2026-12-23T20:20:00Z", files });
  assert.doesNotMatch(web.app.innerHTML, /alert-banner/);
  files["../kitimat.json"] = sample({ issued: "2026-12-23T20:25:00Z", alerts: alerts("2026-12-23T20:25:00Z", [event("RED WARNING - SAMPLE STORM")]) });
  await web.minutes(11);
  assert.match(web.app.innerHTML, /RED WARNING - SAMPLE STORM/);
  assert.ok(web.calls.filter((u) => u === "../kitimat.json").length <= 3);

  web.document.visibilityState = "hidden";
  files["../kitimat.json"] = sample({ issued: "2026-12-23T21:12:00Z", alerts: alerts("2026-12-23T21:12:00Z", [event("RED WARNING - SAMPLE SURGE")]) });
  const before = web.calls.length;
  await web.minutes(50);
  assert.equal(web.calls.length, before);
  web.document.visibilityState = "visible";
  web.events.visibilitychange();
  await web.settle();
  assert.match(web.app.innerHTML, /RED WARNING - SAMPLE SURGE/);
});

test("the Marine page picks up a new warning while open and after a failed first load", async (t) => {
  const doc = (published, events) => ({
    version: 1, published, area: DOUGLAS_CHANNEL.id, tides: { station: DOUGLAS_CHANNEL.station, mode: "linkOnly", datum: "Chart Datum" },
    official: { site: DOUGLAS_CHANNEL.site, updated: published, checked: published, complete: true, products: [], events },
  });
  const at = Date.parse("2026-12-23T20:12:00Z") / 1000;
  const url = `../marine/${DOUGLAS_CHANNEL.id}.json`;
  const files = { "../places.json": catalogue, "../kitimat.json": sample() };
  const web = await openApp(t, { now: "2026-12-23T20:20:00Z", files, query: "?page=marine" });
  assert.match(web.app.innerHTML, /Marine data unavailable/);
  files[url] = doc(at, []);
  await web.minutes(2);
  assert.doesNotMatch(web.app.innerHTML, /Marine data unavailable/);
  files[url] = doc(at + 1200, [{ name: "Gale warning", location: "SAMPLE", status: "IN EFFECT" }]);
  await web.minutes(11);
  assert.match(web.app.innerHTML, /Gale warning/);
});

test("an open alert closes when it ends and never turns into another alert", async (t) => {
  const first = event("YELLOW WARNING - SAMPLE WIND", { expires_at: "2026-12-23T20:22:00Z" });
  const second = event("ORANGE WARNING - SAMPLE RAIN");
  const files = { "../places.json": catalogue, "../kitimat.json": sample({ alerts: alerts("2026-12-23T20:12:00Z", [first, second]) }) };
  const web = await openApp(t, { now: "2026-12-23T20:20:00Z", files });
  const id = activeAlerts(decodeForecast(files["../kitimat.json"]).alerts, new Date())[0].id;
  web.click("open-alert", { alertIndex: "0", alertId: id });
  assert.match(web.modal.innerHTML, /SAMPLE WIND/);
  await web.minutes(3);
  assert.equal(web.modal.innerHTML, "");
});

test("saved places survive a place list that cannot be fetched", async (t) => {
  const files = { "../terrace.json": sample({ id: "terrace", name: "Terrace" }), "../kitimat.json": sample() };
  const storage = { wxc_saved_places_v1: ["kitimat", "terrace", 7, "../x"], wxc_selected_place_v1: "terrace" };
  const web = await openApp(t, { now: "2026-12-23T20:20:00Z", files, storage });
  assert.match(web.app.innerHTML, /<h1>Terrace<\/h1>/);
  assert.equal(web.stored("wxc_selected_place_v1"), "terrace");
  web.click("toggle-save", { placeId: "kitimat" });
  assert.deepEqual(web.stored("wxc_saved_places_v1"), ["terrace"]);
});

test("the last place list is used when a new one cannot be fetched", async (t) => {
  const files = { "../places.json": catalogue, "../kitimat.json": sample() };
  const web = await openApp(t, { now: "2026-12-23T20:20:00Z", files });
  assert.deepEqual(web.stored("wxc_places_v1"), catalogue);
  t.mock.timers.reset();
  const again = await openApp(t, { now: "2026-12-23T20:30:00Z", files: { "../kitimat.json": sample() }, storage: { wxc_places_v1: catalogue } });
  assert.match(again.app.innerHTML, /data-place-id="terrace"/);
});

test("an older copy or another place's file never replaces the forecast on screen", async (t) => {
  const shown = sample({ issued: "2026-12-23T20:12:00Z", high: 9 });
  const key = "wxc_published_v1_kitimat";
  const old = await openApp(t, { now: "2026-12-23T20:20:00Z", files: { "../places.json": catalogue, "../kitimat.json": sample({ issued: "2026-12-23T14:12:00Z" }) }, storage: { [key]: shown } });
  assert.equal(old.stored(key).issued_at, "2026-12-23T20:12:00Z");
  t.mock.timers.reset();
  const other = await openApp(t, { now: "2026-12-23T20:20:00Z", files: { "../places.json": catalogue, "../kitimat.json": sample({ id: "terrace", name: "Terrace", issued: "2026-12-23T20:15:00Z" }) }, storage: { [key]: shown } });
  assert.match(other.app.innerHTML, /<h1>Kitimat<\/h1>/);
  assert.equal(other.stored(key).place.id, "kitimat");
});

test("trip times are the channel's clock wherever the viewer is, across a clock change too", async (t) => {
  const web = await openApp(t, { now: "2026-07-01T18:20:00Z", files: { "../places.json": catalogue, "../kitimat.json": sample() }, query: "?page=marine" });
  const fields = () => [...web.app.innerHTML.matchAll(/data-trip-field="\w+" value="([^"]+)"/g)].map((m) => m[1]);
  assert.deepEqual(fields(), ["2026-07-01T12:00", "2026-07-01T16:00"]);
  await web.minutes(45);
  assert.deepEqual(fields(), ["2026-07-01T13:00", "2026-07-01T17:00"]); // moves on with the clock until chosen
  const zone = process.env.TZ;
  t.after(() => { if (zone === undefined) delete process.env.TZ; else process.env.TZ = zone; });
  process.env.TZ = "America/Toronto";
  web.events.change({ target: { dataset: { tripField: "launch" }, value: "2026-07-02T06:00" } });
  assert.deepEqual(fields(), ["2026-07-02T06:00", "2026-07-02T10:00"]);
  // The night clocks went forward on 8 March 2026.
  web.events.change({ target: { dataset: { tripField: "launch" }, value: "2026-03-08T04:00" } });
  assert.equal(fields()[0], "2026-03-08T04:00");
});

test("a redraw keeps keyboard focus; a sheet takes it, holds it and gives it back", async (t) => {
  const web = await openApp(t, { now: "2026-12-23T20:20:00Z", files: { "../places.json": catalogue, "../kitimat.json": sample() } });
  const focused = [];
  const button = (action) => ({ localName: "button", attributes: [{ name: "data-action", value: action }], focus() { focused.push(action); web.document.activeElement = this; } });
  const opener = button("open-hourly-info"), close = button("close-modal");
  web.document.querySelectorAll = (selector) => selector.includes("open-hourly-info") ? [opener] : selector.includes("close-modal") ? [close] : [];
  web.modal.querySelector = () => close;
  web.document.activeElement = opener;
  await web.minutes(1);
  assert.deepEqual(focused, ["open-hourly-info"]);
  web.click("open-hourly-info");
  assert.equal(focused.at(-1), "close-modal");
  assert.equal(web.app.inert, true);
  web.events.keydown({ key: "Escape" });
  assert.equal(focused.at(-1), "open-hourly-info");
  assert.equal(web.app.inert, false);
});
