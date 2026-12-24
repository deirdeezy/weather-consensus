// Searched places far from BC: the same two rules as ios/WeatherConsensusTests/SafetyFixTests.swift.
import test from "node:test";
import assert from "node:assert/strict";
import { localDateOf } from "../../web/js/decode.js";
import { solarTimes } from "../../web/js/astronomy.js";
import { covers } from "../../web/js/point/stations.js";

test("sun times fall on the place's own day, also where the date runs ahead of the longitude", () => {
  const places = [["Apia", -13.83, -171.76, "Pacific/Apia"], ["Nuku'alofa", -21.14, -175.2, "Pacific/Tongatapu"],
    ["Kiritimati", 1.87, -157.43, "Pacific/Kiritimati"], ["Suva", -18.14, 178.44, "Pacific/Fiji"],
    ["London", 51.51, -0.13, "Europe/London"], ["Kitimat", 54.05, -128.63, "America/Vancouver"]];
  for (const [name, lat, lon, zone] of places) {
    for (let hour = 0; hour < 24 * 400; hour += 25) {
      const at = new Date(Date.UTC(2026, 11, 20) + hour * 3600_000);
      const sun = solarTimes(at, lat, lon, zone);
      for (const time of [sun.sunrise, sun.sunset]) {
        assert.equal(localDateOf(time, zone).raw, localDateOf(at, zone).raw, `${name} ${at.toISOString()}`);
      }
      assert.ok(sun.sunrise < sun.sunset);
    }
  }
});

test("a town outside BC gets no BC station; anywhere in BC still does", () => {
  for (const [lat, lon] of [[51.51, -0.13], [-13.83, -171.76], [62.45, -114.37], [43.65, -79.38]]) assert.equal(covers({ lat, lon }), false);
  for (const [lat, lon] of [[54.78, -127.17], [48.43, -123.37], [59.99, -133], [49, -114.5]]) assert.equal(covers({ lat, lon }), true);
});
