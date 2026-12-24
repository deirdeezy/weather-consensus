import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {nearest, buildNow} from "../../web/js/point/stations.js";
import {splitReply, loadSources} from "../../web/js/point/core.js";
import {buildDocument} from "../../web/js/point/document.js";

const read = path => JSON.parse(readFileSync(new URL("../fixtures/" + path + ".json", import.meta.url)));
const stations = new Map();
for (const {geometry, properties: p} of read("stations/swob-stations-west").features) {
  if (p.province_territory !== "British Columbia" || p.data_provider !== "MSC") continue;
  const [lon, lat] = geometry.coordinates;
  stations.set(p.msc_id, {id: p.msc_id, name: p.name, lat, lon});
}
const points = read("stations/stations.nearest.expected");
assert.equal(stations.size, points.station_count);
for (const p of points.points) test("nearest station for " + p.name, () => {
  const {station, km} = nearest(p, stations.values());
  assert.equal(station.id, p.station_id);
  assert.equal(station.name.toLowerCase(), p.station_name.toLowerCase());
  assert.ok(Math.abs(km - p.distance_km) <= 0.001);
  assert.equal(km <= 10, p.within_max_km);
});
const issued = Date.parse("2026-12-12T00:00Z");
const meta = read("parity/smithers-2026-12-11.meta");
const reply = read("parity/smithers-2026-12-11");
const split = splitReply(reply);
const sources = loadSources(split, meta.runs, issued);
function observation(tag, point) {
  const station = tag === "smithers" ? {id: "1077501", name: "SMITHERS AIRPORT AUTO"} : {id: "1064324", name: "KITIMAT FOREST AVE"};
  return buildNow(read("stations/swob-" + tag + "-hourly"), read("stations/swob-" + tag + "-minute"),
    point, station, issued, tag === "smithers" ? sources : []);
}
for (const [tag, lat, lon] of [["smithers", 54.78, -127.17], ["kitimat", 54.05, -128.63]]) {
  test(tag + " complete SWOB observation", () => {
    assert.deepEqual(observation(tag, {lat, lon}), read("stations/" + tag + ".now.expected"));
  });
}
test("only a nearby station nudges hourly temperatures, both observations get credit", () => {
  for (const lat of [54.78, 54.52]) {
    const point = {id: "point", name: "Test", lat, lon: -127.17, timeZone: "America/Vancouver"};
    const build = now => buildDocument(split, point, reply.elevation, meta.runs, issued, {now});
    const doc = build(observation("smithers", point));
    assert.ok(doc.credits.some(c => c.licence === "ECCC Data Servers End-use Licence"));
    assert.equal(doc.hourly.temp[0] !== build().hourly.temp[0], lat === 54.78);
  }
});
test("today adds the station's rain so far to the hours after its last one (SAMPLE rain)", () => {
  const wet = read("parity/smithers-2026-12-11");
  for (const key of Object.keys(wet.hourly)) {
    if (key.startsWith("precipitation")) wet.hourly[key] = wet.hourly[key].map((_, i) => (i % 24 + 1) / 5);
  }
  const point = {id: "point", name: "Test", lat: 54.78, lon: -127.17, timeZone: "America/Vancouver"};
  const {today} = buildDocument(splitReply(wet), point, reply.elevation, meta.runs, issued, {now: observation("smithers", point)});
  assert.deepEqual(today, read("stations/smithers.today.expected"));
});
