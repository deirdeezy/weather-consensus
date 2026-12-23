import test from "node:test";
import assert from "node:assert/strict";
import { drawMind, sourceShare, startMind } from "../../web/js/mind.js";

test("Each source colours a share of the mind equal to its weight", () => {
  const weights = [0.35, 0.3, 0.2, 0.1, 0.05];
  const counts = weights.map(() => 0);
  for (let i = 0; i < 1000; i++) counts[sourceShare(i, weights)] += 1;
  counts.forEach((n, k) => assert.ok(Math.abs(n / 1000 - weights[k]) < 0.01, `${k}: ${n}`));
  // Shared with the Swift test, so both platforms colour the same links.
  assert.deepEqual([...Array(12).keys()].map((i) => sourceShare(i, weights)), [0, 3, 1, 0, 2, 1, 0, 1, 0, 3, 1, 0]);
  assert.deepEqual([0, 1, 2].map((i) => sourceShare(i, [0, 0])), [0, 1, 0]); // no weights yet: take turns
});

test("Nothing breaks on a page with no mind", () => {
  startMind(null);
  startMind({ querySelector: () => null });
  assert.equal(typeof drawMind, "function");
});
