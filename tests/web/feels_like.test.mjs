import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { feels, feelsLikeNote } from "../../web/js/feels.js";
import { isUS } from "../../web/js/region.js";
import { feelsLikeFrom, feelsLikeLine } from "../../web/js/format.js";
import { feelsLike } from "../../web/js/point/hourly.js";

const read = file => JSON.parse(readFileSync(new URL("../fixtures/" + file, import.meta.url)));
const f = c => c * 1.8 + 32, c = v => (v - 32) / 1.8;

test("feels like does not jump at 25 °C", () => {
  assert.ok(Math.abs(feelsLike(25, 10, 90) - feelsLike(24.9, 10, 90)) < 0.5);
  assert.ok(Math.abs(feelsLikeFrom(20, 10, 19).value - feelsLikeFrom(19.9, 10, 18.9).value) < 0.5);
});

test("every shared case matches the Python rule, in Canada and the US", () => {
  for (const { us, temp, wind_kmh, rh, feels_like } of read("feels_like/cases.json")) {
    const v = feels(temp, wind_kmh, { rh, us }).value;
    assert.ok(Math.abs(v - feels_like) < 1e-5, JSON.stringify({ us, temp, wind_kmh, rh, v, feels_like }));
  }
});

test("the now card and the hours agree from the same dew point", () => {
  for (const us of [false, true]) for (const temp of [-8, 3, 12, 18, 22, 26, 31]) {
    const dew = temp - 2, rh = 100 * Math.exp(17.625 * dew / (243.04 + dew) - 17.625 * temp / (243.04 + temp));
    assert.ok(Math.abs(feels(temp, 12, { dewPoint: dew, us }).value - feels(temp, 12, { rh, us }).value) < 1e-9);
  }
});

test("values the National Weather Service prints", () => {
  assert.equal(Math.round(f(feels(c(0), 15 * 1.609344, { rh: 50, us: true }).value)), -19);
  assert.equal(Math.round(f(feels(c(96), 5, { rh: 65, us: true }).value)), 121);
});

test("an index is named only where it is official", () => {
  const line = (t, wind, dew, zone) => feelsLikeLine(feelsLikeFrom(t, wind, dew, zone));
  assert.match(line(-5, 20, -8, "America/Halifax"), /· wind chill$/);
  assert.match(line(4, 20, 0, "America/Halifax"), /· wind chill$/); // owner, 30 Nov 2026: 10 °C or below
  assert.doesNotMatch(line(12, 20, 0, "America/Halifax"), /·/);
  assert.match(line(4, 20, 0, "America/New_York"), /· wind chill$/);
  assert.match(line(30, 5, 24, "America/Toronto"), /· humidex$/);
  assert.match(line(30, 5, 24, "America/Phoenix"), /· heat index$/);
  assert.doesNotMatch(line(43, 5, 2, "America/Phoenix"), /·/); // very dry heat: the air temperature
  assert.equal(feelsLikeFrom(43, 5, 2, "America/Phoenix").value, 43);
});

test("time zones in the United States", () => {
  const zones = read("region/zones.json");
  for (const z of zones.us) assert.ok(isUS(z), z);
  for (const z of [...zones.not_us, null, undefined]) assert.ok(!isUS(z), String(z));
});

test("the i text names the right service, short and plain", () => {
  assert.match(feelsLikeNote(true), /US National Weather Service/);
  assert.match(feelsLikeNote(false), /Environment Canada/);
  for (const us of [true, false]) assert.doesNotMatch(feelsLikeNote(us), /[—–]|--|blend/);
});
