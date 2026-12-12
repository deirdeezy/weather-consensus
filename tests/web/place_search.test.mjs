import test from "node:test";
import assert from "node:assert/strict";
import {cell, nearbyPlace, locationController} from "../../web/js/location.js";
import {searchState, searchTowns} from "../../web/js/search.js";

const places = [{id: "kitimat", name: "Kitimat", lat: 54.0536, lon: -128.6336}];
test("privacy cell matches Swift including negative ties, widening longitude and poles", () => {
  assert.deepEqual(cell("Current location", 54.0536, -128.6336, "UTC"), {
    id: "point-5405n-12864w", name: "Current location", lat: 54.05, lon: -128.64, timeZone: "UTC"});
  assert.equal(cell("Test", -1.125, -2.125).lat, -1.13);
  assert.equal(cell("Test", -1.125, -2.125).lon, -2.13);
  assert.equal(cell("Test", 90, 179.9).lon, 0);
  assert.equal(cell("Test", 91, 3), null);
  assert.equal(cell("Test", null, 3), null);
});
test("nearest published place uses the Mac locality rectangle before ranking", () => {
  const point = cell("Test", 54.08, -128.65);
  assert.equal(nearbyPlace(point, [...places, {...point, id: "closer"}]).id, "closer");
  assert.equal(nearbyPlace({...point, lat: 52}, places), null);
});
test("typing filters saved points and published places locally; empty query offers no search", () => {
  const choices = [...places, cell("Tokyo", 35.68, 139.69, "Asia/Tokyo")];
  assert.equal(searchState(" ", choices).canSearch, false);
  assert.equal(searchState(" kiT ", choices).matches[0].id, "kitimat");
  assert.equal(searchState("tok", choices).matches[0].name, "Tokyo");
  assert.equal(searchState("missing", choices).noLocalMatches, true);
});
test("town search sends only text, language and count; matches published town and keeps worldwide results", async () => {
  const response = await searchTowns(" Town ", places, "fr", async (url, options) => {
    assert.equal(options.credentials, "omit");
    assert.deepEqual(Object.fromEntries(new URL(url).searchParams), {name: "Town", language: "fr", count: "8"});
    return Response.json({results: [
      {name: "Kitimat", latitude: 54.06, longitude: -128.63, timezone: "America/Vancouver"},
      {name: "Tokyo", latitude: 35.68, longitude: 139.69, timezone: "Asia/Tokyo", country: "Japan"},
      {name: "Tokyo", latitude: 35.68, longitude: 139.69, timezone: "Asia/Tokyo", country: "Japan"}]});
  });
  assert.equal(response.towns.length, 2);
  assert.equal(response.towns[0].id, "kitimat");
  assert.equal(response.towns[1].timeZone, "Asia/Tokyo");
});
test("empty query, no towns, and search failure", async () => {
  assert.deepEqual(await searchTowns(" ", [], "en", () => assert.fail()), {towns: [], note: null});
  assert.equal((await searchTowns("town", [], "en", async () => Response.json({}))).note, "No towns found.");
  assert.equal((await searchTowns("town", [], "en", async () => new Response(null, {status: 500}))).note,
    "Open-Meteo search is unavailable. Try again.");
});
test("Follow me requires opt-in, coalesces focus and handles denial and cancellation", () => {
  let ms = 1000, fixes = [], success, failure, calls = 0;
  const geo = {getCurrentPosition(ok, fail) { calls++; success = ok; failure = fail; }};
  const c = locationController({geo, clock: () => ms, catalogue: () => places, selected: p => fixes.push(p), changed() {}});
  c.focus(); assert.equal(calls, 0);
  c.toggle(true); c.focus(); assert.equal(calls, 1);
  const fix = () => success({coords: {latitude: 54.0536, longitude: -128.6336}, timestamp: ms});
  fix(); assert.equal(fixes[0].id, "kitimat");
  ms += 899999; c.focus(); assert.equal(calls, 1);
  ms++; c.focus(); assert.equal(calls, 2);
  c.toggle(false); fix(); assert.equal(fixes.length, 1);
  c.once(); failure({code: 1});
  assert.equal(c.following, false);
  assert.match(c.note, /^Location access is off/);
});

test("an unpublished location uses a known rounded cell's time zone without passing on the fix", () => {
  const stored = cell("Previously saved town", 35.683, 139.693, "Asia/Tokyo");
  let selected;
  const geo = {getCurrentPosition(ok) {
    ok({timestamp: 1000, coords: {latitude: 35.68312, longitude: 139.69311, altitude: 23, accuracy: 7}});
  }};
  const c = locationController({geo, clock: () => 1000, catalogue: () => [...places, stored],
    selected: p => { selected = p; }, changed() {}});
  c.once();
  assert.deepEqual(selected, {...stored, name: "Current location"});
});
