import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createPointService, requestJSON, fetchRuns} from "../../web/js/point/network.js";

const read = path => JSON.parse(readFileSync(new URL("../fixtures/" + path + ".json", import.meta.url)));
const reply = read("parity/smithers-2026-12-11");
const now = Date.parse("2026-12-12T00:00Z");
const point = {name: "Smithers", lat: 54.78371, lon: -127.17323, timeZone: "America/Vancouver"};
for (const [status, after, delay] of [[429, "2", 2000], [503, null, 5000], [500, "-1", 5000], [429, "60", 60000],
  [429, "61", null], [400, null, null]]) {
  test("retry HTTP " + status + " with Retry-After " + after, async () => {
    const waits = []; let calls = 0;
    const result = requestJSON("fixture", async () => ++calls === 1
      ? new Response(null, {status, headers: after == null ? {} : {"Retry-After": after}}) : Response.json({ok: true}),
      async ms => waits.push(ms));
    if (delay == null) await assert.rejects(result);
    else assert.deepEqual(await result, {ok: true});
    assert.deepEqual(waits, delay == null ? [] : [delay]);
    assert.equal(calls, delay == null ? 1 : 2);
  });
}
test("metadata peaks at four reads, uses newest component and fills missing model runs", async () => {
  let active = 0, peak = 0, count = 0;
  const runs = await fetchRuns(async url => {
    count++; peak = Math.max(peak, ++active);
    await new Promise(resolve => setImmediate(resolve));
    active--;
    if (url.includes("/ncep_gfs013/")) return Response.json({last_run_initialisation_time: 700, last_run_availability_time: 800});
    if (url.includes("/ncep_gfs025/")) return Response.json({last_run_initialisation_time: 710, last_run_availability_time: 800});
    return new Response(null, {status: 503});
  }, now);
  assert.equal(count, 14);
  assert.equal(peak, 4);
  assert.deepEqual(Object.values(runs), Array(9).fill(710));
  assert.deepEqual(Object.values(await fetchRuns(async () => Response.json({}), now)), Array(9).fill(now/1000));
});

function setup() {
  const requests = [], store = new Map(), modes = {};
  const storage = {
    getItem: k => store.get(k),
    setItem: (k, v) => store.set(k, v),
    removeItem: k => store.delete(k),
    key: i => [...store.keys()][i] ?? null,
    get length() { return store.size; },
  };
  const fetcher = async (url, options) => {
    requests.push(url);
    assert.equal(options.credentials, "omit");
    if (url === "../stations/bc.json") return Response.json({version: 1,
      stations: [{id: "1077501", name: "Smithers", lat: 54.824275, lon: -127.189264}]});
    if (url.includes("/data/")) return Response.json({});
    if (url.includes("/swob-realtime/")) {
      if (modes.noStation) return new Response(null, {status: 404});
      return Response.json(read("stations/swob-smithers-" + (url.includes("obs-value=true") ? "minute" : "hourly")));
    }
    if (modes.refused) return new Response(null, {status: 429});
    if (modes.corrupt) return new Response("{");
    assert.ok(url.startsWith("https://api.open-meteo.com/v1/forecast?latitude=54.78&longitude=-127.18&"));
    return Response.json(reply);
  };
  return {requests, store, modes, service: createPointService({fetcher, storage, sleep: async () => {}})};
}
test("full load rounds before fetch, caches per station for ten minutes and uses the town time zone", async () => {
  const {service, requests} = setup();
  const first = await service.load(point, now);
  assert.equal(first.document.place.timezone, point.timeZone);
  assert.equal(first.document.now.station.id, "1077501");
  for (const delta of [599999, 600000]) await service.load(point, now+delta);
  assert.equal(requests.filter(url => url.includes("/swob-realtime/")).length, 4);
  assert.equal(requests.filter(url => url === "../stations/bc.json").length, 1);
});
test("refusal and malformed JSON retain the last good document for this cell only", async () => {
  const {service, store, modes, requests} = setup();
  const good = await service.load(point, now);
  const contents = [...store];
  modes.refused = true;
  assert.deepEqual(await service.load(point, now+1), {...good, saved: true});
  assert.equal(requests.filter(url => url.includes("/v1/forecast")).length, 3);
  modes.refused = false; modes.corrupt = true;
  assert.deepEqual(await service.load(point, now+2), {...good, saved: true});
  await assert.rejects(service.load({...point, lat: 49}, now+2));
  assert.deepEqual([...store], contents);
});
test("station unavailable still produces the point forecast", async () => {
  const {service, modes} = setup();
  modes.noStation = true;
  const {document} = await service.load(point, now);
  assert.equal(document.now, undefined);
  assert.equal(document.days.length, 14);
});

test("hourly and minute station queries carry the station, fields and UTC window only", async () => {
  const {service, requests} = setup();
  await service.load(point, now);
  const urls = requests.filter(url => url.includes("/swob-realtime/")).map(raw => new URL(raw));
  assert.equal(urls.length, 2);
  for (const [i, url] of urls.entries()) {
    assert.deepEqual([...url.searchParams.keys()],
      ["f", "clim_id-value", "_is-minutely_obs-value", "datetime", "sortby", "limit", "properties"]);
    assert.equal(url.searchParams.get("clim_id-value"), "1077501");
    assert.equal(url.searchParams.get("_is-minutely_obs-value"), String(Boolean(i)));
    assert.equal(url.searchParams.get("datetime"), "2026-12-11T06:00:00Z/..");
    assert.equal(url.searchParams.get("sortby"), i ? "-date_tm-value" : "date_tm-value");
    assert.equal(url.searchParams.get("limit"), i ? "15" : "100");
    assert.ok(url.searchParams.get("properties").split(",").includes("wetblb_temp-data_flag-value"));
  }
});
test("an older load cannot replace a newer saved forecast for the same cell", async () => {
  const {service} = setup();
  const newer = await service.load(point, now + 15*60_000);
  const older = await service.load(point, now);
  assert.deepEqual(older, {...newer, saved: true});
});
test("prune deletes older point forecasts while keeping kept points and other keys", () => {
  const {service, store} = setup();
  store.set("wxc_forecast_v1_point-5478n-12718w", "{}");
  store.set("wxc_forecast_v1_point-5576n-12024w", "{}");
  store.set("wxc_bc_stations_v1", "{}");
  service.prune(new Set(["point-5478n-12718w"]));
  assert.deepEqual([...store.keys()].sort(), ["wxc_bc_stations_v1", "wxc_forecast_v1_point-5478n-12718w"]);
});
