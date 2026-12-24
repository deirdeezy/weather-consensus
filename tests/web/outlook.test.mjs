import test from "node:test";
import assert from "node:assert/strict";
import { driftHeights, driftMarks, driftSvg, fillLevel, partAmounts, rainText, snowShareOf, snowText, splitWater } from "../../web/js/outlook.js";
import { dayAmount, dayRowAmountLabel, hourTileAmount } from "../../web/js/format.js";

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
  assert.equal(dayRowAmountLabel(storm), `≈35${NBSP}cm`);
  assert.equal(dayAmount({ ...storm, snowCM: null }).text, `≈47${NBSP}cm`);
  assert.equal(dayRowAmountLabel({ ...storm, snowCM: 0.4 }), null);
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
