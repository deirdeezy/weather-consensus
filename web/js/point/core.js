// Open-Meteo request, model pool and the place's own day, shared by the point stages.
import { isBC, isUS } from "../region.js";

export const HOUR = 3_600_000;
export const DAY = 24 * HOUR;
export const iso = ms => new Date(Math.floor(ms / 1000) * 1000).toISOString().replace(".000Z", "Z");

// The day a place's high, low and rain belong to. Mirrors wxc.placeday (sources there) and ClimateDay.swift;
// tests/fixtures/region/days.json keeps the three equal.
// BC: ECCC's climate day, 06 UTC to 06 UTC. US: midnight to midnight local standard time, all year.
// Everywhere else: the place's calendar day, 23 or 25 hours long when its clocks change.
const offsets = new Map(), starts = new Map();
function offset(timeZone, ms) {
  if (!offsets.has(timeZone)) offsets.set(timeZone, new Intl.DateTimeFormat("en-US", {timeZone, hourCycle: "h23",
    year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric", second: "numeric"}));
  const p = Object.fromEntries(offsets.get(timeZone).formatToParts(ms).map(({type, value}) => [type, +value]));
  return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second) - Math.floor(ms / 1000) * 1000;
}
const standard = new Map();
function standardOffset(timeZone, year) {
  const key = timeZone + year;
  if (!standard.has(key)) standard.set(key, Math.min(offset(timeZone, Date.UTC(year, 0, 1)), offset(timeZone, Date.UTC(year, 6, 1))));
  return standard.get(key);
}
export function issueDate(ms, timeZone) {
  const shift = !timeZone || isBC(timeZone) ? -6 * HOUR
    : isUS(timeZone) ? standardOffset(timeZone, new Date(ms).getUTCFullYear()) : offset(timeZone, ms);
  return iso(ms + shift).slice(0, 10);
}
export const addDays = (date, n) => iso(Date.parse(date + "T00:00Z") + n * DAY).slice(0, 10);
/** The first whole UTC hour of that day. Zones run from UTC-12 to UTC+14. */
export function startOf(date, timeZone) {
  const key = date + timeZone;
  if (!starts.has(key)) {
    let t = Date.parse(date + "T00:00Z") - 15 * HOUR;
    while (issueDate(t, timeZone) < date) t += HOUR;
    starts.set(key, t);
  }
  return starts.get(key);
}
export const dayStart = (ms, timeZone) => startOf(issueDate(ms, timeZone), timeZone);
export function hoursOf(date, timeZone) {
  const start = startOf(date, timeZone);
  return Array.from({length: (startOf(addDays(date, 1), timeZone) - start) / HOUR}, (_, i) => start + i * HOUR);
}
export const dayDescription = timeZone => !timeZone || isBC(timeZone)
  ? "the climate day, 06 UTC to 06 UTC, the same 24 hours as the day's high, low and precipitation"
  : `the place's own day, midnight to midnight ${isUS(timeZone) ? "local standard time" : "local time"}, the same hours as the day's high, low and precipitation`;
export const sum = xs => xs.reduce((a, b) => a + b, 0);
export const mean = xs => xs.length ? sum(xs) / xs.length : null;
export function median(values) {
  const xs = values.filter(Number.isFinite).sort((a, b) => a - b);
  const mid = Math.floor(xs.length / 2);
  return xs.length ? (xs.length % 2 ? xs[mid] : (xs[mid - 1] + xs[mid]) / 2) : null;
}

// toFixed rounds the binary input directly. Exact decimal ties representable as a
// double have an odd numerator over 2^(places+1); choose the even final digit.
export function round(x, places = 0) {
  if (!Number.isFinite(x)) return null;
  const fixed = Math.abs(x).toFixed(places);
  const numerator = Math.abs(x) * 2 ** (places + 1);
  const oddTie = Number.isSafeInteger(numerator) && numerator % 2 === 1;
  let v = Number(fixed);
  if (oddTie && Number(fixed.at(-1)) % 2) v = (Math.round(v * 10 ** places) - 1) / 10 ** places;
  return (Math.sign(x) * v) || 0;
}
export const variables = ["temperature_2m", "precipitation", "cloud_cover", "snowfall",
  "relative_humidity_2m", "wind_speed_10m", "wind_direction_10m"];
// Internal id, request spelling, label and model-update paths (PointForecast.metaPaths).
export const models = [
  ["ecmwf_ifs", "ecmwf_ifs", "ECMWF IFS", ["ecmwf_ifs"]],
  ["ecmwf_aifs025_single", "ecmwf_aifs025_single", "ECMWF AIFS", ["ecmwf_aifs025_single"]],
  ["gfs_seamless", "ncep_gfs_seamless", "NOAA GFS", ["ncep_gfs013", "ncep_gfs025", "ncep_rrfs_north_america"]],
  ["gem_seamless", "cmc_gem_seamless", "ECCC GEM (HRDPS near term)", ["cmc_gem_gdps_15km", "cmc_gem_rdps_10km", "cmc_gem_hrdps"]],
  ["icon_seamless", "dwd_icon_seamless", "DWD ICON", ["dwd_icon", "dwd_icon_global_native"]],
  ["ukmo_seamless", "ukmo_seamless", "UK Met Office", ["ukmo_global_deterministic_10km"]],
  ["jma_seamless", "jma_seamless", "JMA", ["jma_gsm"]],
  ["cma_grapes_global", "cma_grapes_global", "CMA", ["cma_grapes_global"]],
  ["meteofrance_seamless", "meteofrance_seamless", "Meteo-France", ["meteofrance_arpege_world025"]],
];

export function forecastURL(latitude, longitude, date, timeZone) {
  const hour = day => iso(startOf(day, timeZone)).slice(0, 16);
  const query = new URLSearchParams({ latitude, longitude, hourly: variables.join(","),
    models: models.map(m => m[1]).join(","), start_hour: hour(date), end_hour: hour(addDays(date, 15)), timezone: "GMT" });
  return "https://api.open-meteo.com/v1/forecast?" + query;
}

export function splitReply({ hourly }) {
  if (!Array.isArray(hourly?.time) || !hourly.time.every(t => typeof t === "string")) throw Error("Invalid hourly times");
  const result = {};
  for (const [id, model] of models) {
    if (!hourly["temperature_2m_" + model]?.some(Number.isFinite)) continue;
    const series = { time: hourly.time };
    for (const variable of variables) {
      const values = hourly[variable + "_" + model] ?? Array(hourly.time.length).fill(null);
      if (!Array.isArray(values) || !values.every(v => v === null || Number.isFinite(v))) throw Error("Invalid hourly values");
      series[variable] = values;
    }
    result[id] = series;
  }
  return result;
}

export function climateDaily(series, hourEnding = false, timeZone) {
  const groups = new Map();
  function group(date) {
    if (!groups.has(date)) groups.set(date, { temps: [], rain: [] });
    return groups.get(date);
  }
  series.time.forEach((time, i) => {
    const ms = Date.parse(time.slice(0, 16) + "Z");
    if (!Number.isFinite(ms)) return;
    const t = group(issueDate(ms, timeZone));
    if (Number.isFinite(series.temperature_2m[i])) t.temps.push(series.temperature_2m[i]);
    if (series.precipitation) {
      const p = group(issueDate(ms - (hourEnding ? HOUR : 0), timeZone));
      if (Number.isFinite(series.precipitation[i])) p.rain.push(series.precipitation[i]);
    }
  });
  return [...groups.keys()].sort().map(date => {
    const {temps, rain} = groups.get(date);
    return {date, tmax: temps.length >= 22 ? Math.max(...temps) : null,
      tmin: temps.length >= 22 ? Math.min(...temps) : null, pcp: rain.length >= 22 ? sum(rain) : null};
  });
}

export function loadSources(split, runs, issued) {
  const sources = Object.entries(split).map(([id, series]) => {
    const indices = new Map(series.time.map((t, i) => [Date.parse(t.slice(0, 13) + ":00Z"), i]));
    return {id, series, run: runs[id] ?? Math.floor(issued / 1000),
      value: (variable, ms) => series[variable][indices.get(ms)] ?? null};
  });
  const newest = Math.max(...sources.map(s => s.run));
  return sources.filter(s => newest - s.run <= DAY / 1000);
}

export function phase(share, temp) {
  if (share != null) return share >= 0.8 ? "snow" : share <= 0.2 ? "rain" : "mixed";
  return temp == null ? null : temp <= 0 ? "snow" : temp >= 2 ? "rain" : "mixed";
}
export const skyClass = cloud => cloud == null ? null : cloud < 30 ? "clear" : cloud <= 70 ? "partly" : "cloudy";
