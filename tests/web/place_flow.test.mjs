// Exercise the real app entry point with DOM event targets, fixture HTTP replies and storage.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { setImmediate as tick } from "node:timers/promises";

const fixture = name => JSON.parse(readFileSync(new URL("../fixtures/" + name + ".json", import.meta.url)));
const raw = fixture("parity/smithers-2026-12-11");
const local = fixture("parity/smithers-2026-12-11.document.expected");
local.place.id = "kitimat";
local.place.name = "Kitimat";

test("search, select, save, reload offline, and choose a published place by location", async () => {
  const values = new Map();
  values.set("wxc_forecast_v1_point-4900n-12300w", "{\"schema_version\":1}");
  const localStorage = {
    getItem: k => values.get(k) ?? null,
    setItem: (k, v) => values.set(k, v),
    removeItem: k => values.delete(k),
    key: i => [...values.keys()][i] ?? null,
    get length() { return values.size; },
  };
  const nodes = new Map(["app", "modal-root", "sky-backdrop"].map(k => [k, {style: {}, dataset: {}, innerHTML: ""}]));
  const app = nodes.get("app");
  const events = {};
  let fixCount = 0, offline = false;
  const calls = [];
  const original = new Map(["document", "window", "navigator", "fetch", "localStorage"].map(k =>
    [k, Object.getOwnPropertyDescriptor(globalThis, k)]));
  function install(key, value) { Object.defineProperty(globalThis, key, {value, configurable: true}); }
  const query = "?now=2026-12-12T00:00:00Z";
  install("window", {location: {search: query}, localStorage, addEventListener() {}});
  install("localStorage", localStorage);
  install("document", {documentElement: {lang: "en", style: {setProperty() {}}}, getElementById: id => nodes.get(id),
    addEventListener: (type, listener) => { events[type] = listener; }});
  install("navigator", {geolocation: {getCurrentPosition(ok) {
    fixCount++;
    ok({coords: {latitude: 54.05367, longitude: -128.63367}, timestamp: Date.now()});
  }}});
  install("fetch", async (url, options) => {
    calls.push(url);
    if (url === "../places.json") return Response.json({places: [{id: "kitimat", name: "Kitimat",
      lat: 54.0536, lon: -128.6336, timezone: "America/Vancouver", station_checked: true}]});
    if (url === "../kitimat.json") return Response.json(local);
    if (url === "../stations/bc.json") return Response.json({version: 1, stations: [
      {id: "1077501", name: "Smithers Airport Auto", lat: 54.824275, lon: -127.189264}]});
    assert.equal(options.credentials, "omit");
    if (offline) throw Error("offline");
    if (url.includes("geocoding-api.")) return Response.json({results: [
      {name: "Smithers", country: "Canada", latitude: 54.78371, longitude: -127.17323, timezone: "America/Vancouver"}]});
    if (url.includes("/data/")) return Response.json({});
    if (url.includes("/swob-realtime/")) return Response.json(fixture("stations/swob-smithers-" +
      (url.includes("obs-value=true") ? "minute" : "hourly")));
    assert.ok(url.startsWith("https://api.open-meteo.com/v1/forecast?latitude=54.78&longitude=-127.18&"));
    return Response.json(raw);
  });
  const click = (action, placeId) => events.click({target: {closest: () => ({dataset: {action, placeId}})}});
  async function until(pattern) {
    for (let i = 0; i < 50; i++) {
      if (pattern.test(app.innerHTML)) return;
      await tick();
    }
    assert.fail("Missing rendered content: " + pattern);
  }
  try {
    await import("../../web/js/app.js?first");
    await until(/<h1>Kitimat<\/h1>/);
    assert.equal(values.has("wxc_forecast_v1_point-4900n-12300w"), false);
    assert.equal(fixCount, 0);
    const modal = nodes.get("modal-root");
    assert.doesNotMatch(app.innerHTML, /beta-pill|\bUnscored\b|\bBeta\b/i);
    click("open-next-day-info");
    assert.match(modal.innerHTML, /Made from the forecast sources\. Not yet checked against station records\./);
    events.keydown({key: "Escape"});
    click("open-hourly-info");
    assert.doesNotMatch(modal.innerHTML, /Made from the forecast sources\. Not yet checked against station records\./);
    events.keydown({key: "Escape"});
    click("open-settings");
    const setPlaces = checked => events.change({target: {dataset: {action: "toggle-places"}, checked}});
    setPlaces(false);
    assert.match(app.innerHTML, /class="search-field" hidden/);
    assert.match(app.innerHTML, /class="sidebar-footer" hidden/);
    assert.equal(JSON.parse(values.get("wxc_settings_v1")).expandedPlaces, false);
    setPlaces(true);
    click("open-places-from-settings");
    assert.equal(modal.innerHTML, "");
    assert.doesNotMatch(app.innerHTML, /class="(search-field|sidebar-footer)" hidden/);
    assert.equal(fixCount, 0);
    const input = {id: "place-search", value: " Smithers "};
    events.input({target: input});
    assert.equal(calls.length, 2);
    await until(/None of your places match/);
    events.keydown({key: "Enter", target: input, preventDefault() {}});
    await until(/Smithers, Canada/);
    const id = "point-5478n-12718w";
    click("select-place", id);
    await until(/<h1>Smithers, Canada<\/h1>/);
    assert.match(app.innerHTML, /Local track record unavailable/);
    assert.doesNotMatch(app.innerHTML, /place-pill-time">Local track record unavailable/);
    assert.match(app.innerHTML, /place-info-btn is-no-station/);
    assert.match(app.innerHTML, /Observed at Smithers Airport Auto, .+? km \(.+? mi\) away/);
    assert.doesNotMatch(app.innerHTML, /Weather data by Open-Meteo.com/);
    click("open-credits");
    assert.match(modal.innerHTML, /Weather data by Open-Meteo.com/);
    click("back-settings");
    events.keydown({key: "Escape"});
    assert.equal(modal.innerHTML, "");
    click("toggle-save", id);
    assert.deepEqual(JSON.parse(values.get("wxc_point_choices_v1")), [
      {id, name: "Smithers, Canada", lat: 54.78, lon: -127.18, timeZone: "America/Vancouver"}]);
    offline = true;
    await import("../../web/js/app.js?reload");
    await until(/<h1>Smithers, Canada<\/h1>/);
    assert.doesNotMatch(app.innerHTML, /Showing the last saved forecast|Could not refresh/);
    assert.equal(fixCount, 0);
    const before = calls.length;
    click("current-location");
    await until(/<h1>Kitimat<\/h1>/);
    assert.equal(fixCount, 1);
    assert.deepEqual(calls.slice(before), ["../kitimat.json"]);
  } finally {
    for (const [key, descriptor] of original) {
      if (descriptor) Object.defineProperty(globalThis, key, descriptor);
      else delete globalThis[key];
    }
  }
});
