import { HOUR, forecastURL, issueDate, loadSources, models, splitReply } from "./core.js";
import { cell } from "../location.js";
import { buildNow, covers, nearest, swobURL } from "./stations.js";
import { buildDocument } from "./document.js";

const options = {credentials: "omit", referrerPolicy: "no-referrer"};
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

async function get(fetcher, url, signal) {
  const timeout = AbortSignal.timeout(25_000);
  return fetcher(url, {...options, signal: signal ? AbortSignal.any([timeout, signal]) : timeout});
}

export async function requestJSON(url, fetcher, sleep, signal) {
  for (let attempt = 0; ; attempt++) {
    signal?.throwIfAborted();
    const res = await get(fetcher, url, signal);
    if (res.status === 200) return res.json();
    const retryable = res.status === 429 || (res.status >= 500 && res.status <= 599);
    const header = res.headers.get("Retry-After")?.trim();
    const seconds = header ? Number(header) : NaN;
    if (attempt || !retryable || (Number.isFinite(seconds) && seconds > 60)) throw Error("HTTP " + res.status);
    await sleep((Number.isFinite(seconds) && seconds >= 0 ? seconds : 5)*1000);
  }
}

export async function fetchRuns(fetcher, now, signal) {
  const jobs = models.flatMap(([id, , , paths]) => paths.map(path => [id, path]));
  const fetched = {};
  async function worker() {
    while (jobs.length && !signal?.aborted) {
      const [id, path] = jobs.shift();
      try {
        const res = await get(fetcher, "https://api.open-meteo.com/data/" + path + "/static/meta.json", signal);
        if (res.status !== 200) continue;
        const meta = await res.json();
        if (Number.isFinite(meta.last_run_initialisation_time) && Number.isFinite(meta.last_run_availability_time)) {
          fetched[id] = Math.max(fetched[id] ?? -Infinity, Math.trunc(meta.last_run_initialisation_time));
        }
      } catch { /* A failed metadata read inherits the newest successful run. */ }
    }
  }
  await Promise.all(Array.from({length: 4}, worker));
  const runs = Object.values(fetched);
  const fallback = runs.length ? Math.max(...runs) : Math.floor(now/1000);
  return Object.fromEntries(models.map(([id]) => [id, fetched[id] ?? fallback]));
}

export function createPointService({fetcher = fetch, storage, sleep = wait} = {}) {
  const observations = new Map();
  let listCache;
  let lastLoadError = null;
  let metadataDone = Promise.resolve();
  function modelRuns(now, signal) {
    // A superseded forecast may still be unwinding its reads when the next one starts.
    const batch = metadataDone.then(() => fetchRuns(fetcher, now, signal));
    metadataDone = batch.catch(() => {});
    return batch;
  }
  function read(key) {
    try { return JSON.parse(storage?.getItem(key) ?? "null"); } catch { return null; }
  }
  function write(key, value) {
    try { storage?.setItem(key, JSON.stringify(value)); } catch { /* Storage can be full or disabled. */ }
  }
  async function stationList(now, signal) {
    const key = "wxc_bc_stations_v1";
    listCache ??= read(key);
    if (listCache && now >= listCache.time && now-listCache.time <= 6*HOUR) return listCache.stations;
    try {
      const res = await get(fetcher, "../stations/bc.json", signal);
      if (res.ok) {
        const {version, stations} = await res.json();
        if (version === 1 && Array.isArray(stations) && stations.length &&
            stations.every(s => typeof s?.id === "string" && typeof s.name === "string" && Number.isFinite(s.lat) && Number.isFinite(s.lon))) {
          listCache = {time: now, stations};
          write(key, listCache);
        }
      }
    } catch { /* Fall back to the saved catalogue. */ }
    return listCache?.stations ?? [];
  }

  async function stationNow(station, point, now, active, signal) {
    try {
      let raw = observations.get(station.id);
      const fresh = raw && now >= raw.time && now-raw.time < 600_000;
      if (!fresh) {
        const hourly = await requestJSON(swobURL(station.id, now, false, point.timeZone), fetcher, sleep, signal);
        const minute = await requestJSON(swobURL(station.id, now, true, point.timeZone), fetcher, sleep, signal).catch(() => null);
        raw = {hourly, minute, time: now};
      }
      const block = buildNow(raw.hourly, raw.minute, point, station, now, active);
      if (block && !fresh) observations.set(station.id, raw);
      return block;
    } catch { return null; }
  }

  function cached(point) {
    const doc = read("wxc_forecast_v1_" + point.id);
    if (doc?.schema_version !== 1 || doc.place?.id !== point.id || !Number.isFinite(Date.parse(doc.issued_at))) return null;
    doc.place.name = point.name;
    doc.place.timezone = point.timeZone;
    return doc;
  }

  async function load(choice, now = Date.now(), parentSignal) {
    const controller = new AbortController();
    const signal = parentSignal ? AbortSignal.any([parentSignal, controller.signal]) : controller.signal;
    const point = cell(choice.name, choice.lat, choice.lon, choice.timeZone);
    if (!point) throw Error("Invalid forecast point");
    const key = "wxc_forecast_v1_" + point.id;
    const url = forecastURL(point.lat.toFixed(2), point.lon.toFixed(2), issueDate(now, point.timeZone), point.timeZone);
    try {
      const [reply, runs, stations] = await Promise.all([requestJSON(url, fetcher, sleep, signal),
        modelRuns(now, signal), stationList(now, signal)]);
      const split = splitReply(reply);
      if (!Object.keys(split).length) throw Error("No model values available");
      const station = covers(point) ? nearest(point, stations)?.station : null;
      const observation = station ? await stationNow(station, point, now, loadSources(split, runs, now), signal) : null;
      signal?.throwIfAborted();
      const document = buildDocument(split, point, reply.elevation, runs, now, {now: observation});
      const previous = cached(point);
      if (previous && Date.parse(previous.issued_at) > Date.parse(document.issued_at)) return {document: previous, saved: true};
      write(key, document);
      lastLoadError = null;
      return {document, saved: false};
    } catch (error) {
      signal?.throwIfAborted();
      lastLoadError = error?.message || String(error);
      const document = cached(point);
      if (!document) throw error;
      return {document, saved: true};
    } finally {
      controller.abort();
    }
  }
  const FORECAST_PREFIX = "wxc_forecast_v1_point-";

  function prune(keepIds = new Set()) {
    if (!storage || typeof storage.removeItem !== "function") return;
    const keep = new Set([...keepIds].map(id => "wxc_forecast_v1_" + id));
    const toRemove = [];
    if (typeof storage.length === "number" && typeof storage.key === "function") {
      for (let i = 0; i < storage.length; i++) {
        const k = storage.key(i);
        if (k && k.startsWith(FORECAST_PREFIX) && !keep.has(k)) toRemove.push(k);
      }
    }
    for (const k of toRemove) {
      try { storage.removeItem(k); } catch { /* Storage disabled. */ }
    }
  }

  return {cached, load, prune, lastError: () => lastLoadError};
}
