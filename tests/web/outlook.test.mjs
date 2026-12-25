import test from "node:test";
import assert from "node:assert/strict";
import { dayWater, driftHeights, driftMarks, driftSvg, fillLevel, hourAmounts, partAmounts, rainText, renderDays, renderHours, snowShareOf, snowText, splitWater } from "../../web/js/outlook.js";
import { dayAmount, hourTileAmount } from "../../web/js/format.js";

const NBSP = "\u00a0";

test("Published snow depth is used, and the rest of the water is rain", () => {
  assert.deepEqual(splitWater(10, 0.78, 2.5), { rainMM: 7.5, snowMM: 2.5 });
  assert.deepEqual(splitWater(1.4, 1, 1.3), { rainMM: 0, snowMM: 1.3 });
  assert.deepEqual(splitWater(10, 0.5), { rainMM: 5, snowMM: 5 });
  assert.deepEqual(splitWater(null, 1, 3), { rainMM: 0, snowMM: 0 });
  assert.deepEqual(splitWater(3, null), { rainMM: 0, snowMM: 0 });
});

test("Day and hour amounts use the published depth, older files the 10 to 1 rule", () => {
  const storm = { condition: "snow", precipMM: 47.2, snowShare: 0.83, snowCM: 34.6 };
  assert.equal(dayAmount(storm).text, `≈35${NBSP}cm`);
  assert.equal(dayAmount({ ...storm, snowCM: null }).text, `≈47${NBSP}cm`);
  const mixed = dayAmount({ condition: "mixed", precipMM: 10, snowShare: 0.78, snowCM: 2.7 });
  assert.deepEqual([mixed.text, mixed.snowText], [`7${NBSP}mm`, `≈3${NBSP}cm`]);
  assert.equal(hourTileAmount({ condition: "snow", precipMM: 3.3, snowCM: 1.8 }).text, `≈2${NBSP}cm`);
});

test("Without a share the word decides, then the temperature", () => {
  assert.equal(snowShareOf({ condition: "mixed" }), 0.5);
  assert.equal(snowShareOf({ condition: "cloudy", temp: -1 }), 1);
  assert.equal(snowShareOf({ condition: "cloudy", temp: 2 }), 0);
  assert.equal(snowShareOf({}), null);
});

test("Column fill never passes full; amounts read in both units", () => {
  assert.equal(fillLevel(0, 6), 0);
  assert.equal(fillLevel(1000, 6), 1);
  assert.equal(rainText(2.4), `2.4${NBSP}mm`);
  assert.equal(snowText(34.6), `35${NBSP}cm`);
  assert.equal(snowText(25.4, "inches"), `10.0${NBSP}in`);
});

// The same numbers as ios/WeatherConsensusTests/PrecipDriftTests.swift.
test("The wave under Next 24 hours follows the hours and never passes them", () => {
  const w = (rainMM, snowMM) => ({ rainMM, snowMM });
  const parts = [[w(0, 1.5), w(1.5, 4.5)], [w(1.5, 0), w(0, 0)]];
  const marks = driftMarks(parts);
  assert.deepEqual(marks.map((m) => m.x), [0.25, 0.75, 1.25, 1.75]);
  assert.deepEqual(marks.map((m) => m.top), [0.5, 1, 0.5, 0]);
  assert.deepEqual(marks.map((m) => m.rain), [0, 0.25, 0.5, 0]);
  const at = driftHeights(marks);
  assert.equal(at(0).top, 0.5);
  assert.equal(at(2).top, 0);
  assert.ok(Math.abs(at(0.5).top - 0.75) < 1e-9);
  for (let k = 0; k <= 200; k++) {
    const { top, rain } = at(k / 100);
    assert.ok(top >= 0 && top <= 1 && rain >= 0 && rain <= top);
  }
  assert.match(driftSvg(parts), /drift-rain/);
  assert.equal(driftSvg([[w(0, 0)], [w(0, 0)]]), "");
});

test("A part's amounts read plainly: whole numbers, both kinds, nothing trivial", () => {
  const part = (total) => ({ total });
  assert.deepEqual(partAmounts(part(12), { rainMM: 4, snowMM: 7.6 }), { snow: `≈8${NBSP}cm`, rain: `4${NBSP}mm` });
  assert.equal(partAmounts(part(12.2), { rainMM: 0.4, snowMM: 11.8 }).rain, null);
  assert.equal(partAmounts(part(0.3), { rainMM: 0.3, snowMM: 0 }).rain, `<1${NBSP}mm`);
  assert.equal(partAmounts(part(0), { rainMM: 0, snowMM: 0 }), null);
  assert.equal(partAmounts(part(null), { rainMM: 0, snowMM: 0 }), null);
});

test("Half a millimetre each of snow and rain is not called dry", () => {
  const water = dayWater({ precipMM: 1.1, condition: "cloudy", high: 2.1, low: -0.6 });
  assert.deepEqual(water, { rainMM: 0.55, snowMM: 0.55 });
  assert.deepEqual(partAmounts({ total: 1.1 }, water, "millimetres"), { snow: `≈1${NBSP}cm`, rain: `<1${NBSP}mm` });
});

test("An hour reads in tenths, and nothing at all when it is dry", () => {
  assert.deepEqual(hourAmounts({ rainMM: 0.4, snowMM: 1.26 }), { snow: `1.3${NBSP}cm`, rain: `0.4${NBSP}mm` });
  assert.equal(hourAmounts({ rainMM: 0, snowMM: 0 }), null);
});

const units = { temperature: "celsius", rain: "millimetres" };
const place = { lat: 54, lon: -128.6, timeZone: "America/Vancouver" };

test("Hour by hour: a missing amount is a dash, never Dry, and a 3-hour block's wave is its hourly rate", () => {
  const hour = (i, over) => ({ time: new Date(Date.UTC(2026, 11, 25, 8 + i)), hours: 1, temp: 1, feelsLike: -2, condition: "rain", precipMM: 0, precipChance: 5, ...over });
  const html = renderHours([hour(0, { precipMM: null }), hour(1), hour(2, { precipMM: 1.5, precipChance: 80 })], { place, units });
  assert.deepEqual([...html.matchAll(/class="ol-dry">([^<]+)</g)].map((m) => m[1]), ["–", "Dry"]);
  assert.match(html, /Feels −2°/);
  assert.equal((html.match(/data-slot="0"/g) || []).length, 3); // midnight to 2 AM there
  const wave = (h) => renderHours([h], { place, units }).match(/<svg class="ol-drift"[\s\S]*?<\/svg>/)[0];
  assert.equal(wave(hour(0, { hours: 3, precipMM: 4.5 })), wave(hour(0, { precipMM: 1.5 })));
});

test("14 days: the open day is marked, day 0 cannot open, and two waves never share an id", () => {
  const day = (n, over) => ({ day: n, date: { raw: `2026-12-${24 + n}`, year: 2026, month: 12, day: 24 + n }, high: 2, low: -1, precipMM: 5, precipChance: 80, condition: "snow", snowCM: 5, snowShare: 1, ...over });
  const html = renderDays([day(0, { high: null, low: null, precipMM: null, condition: null }), day(1), day(2)], { units, open: 2, panel: "<p>panel</p>" });
  assert.match(html, /<div class="ol-col" role="group"[\s\S]*Not available yet/);
  assert.doesNotMatch(html, /data-day="0"/);
  assert.match(html, /class="ol-col is-open" type="button" data-action="toggle-day" data-day="2" aria-expanded="true"/);
  assert.match(html, /<p>panel<\/p>\s*<\/section>/);
  const ids = (s) => [...s.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]).filter((v) => /-(snow|rain|clip)$/.test(v));
  assert.deepEqual(ids(html), ["days-snow", "days-rain", "days-clip"]);
});
