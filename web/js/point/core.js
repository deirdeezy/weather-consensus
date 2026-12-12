// Open-Meteo request, model pool and 06 UTC climate day, shared by the point stages.
export const HOUR = 3_600_000;
export const DAY = 24 * HOUR;
export const iso = ms => new Date(Math.floor(ms / 1000) * 1000).toISOString().replace(".000Z", "Z");
export const issueDate = ms => iso(ms - 6 * HOUR).slice(0, 10);
export const dayStart = ms => Date.parse(issueDate(ms) + "T06:00Z");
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

export function forecastURL(latitude, longitude, date) {
  const end = iso(Date.parse(date + "T00:00Z") + 15 * DAY).slice(0, 10);
  const query = new URLSearchParams({ latitude, longitude, hourly: variables.join(","),
    models: models.map(m => m[1]).join(","), start_hour: date + "T06:00", end_hour: end + "T06:00", timezone: "GMT" });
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

export function climateDaily(series, hourEnding = false) {
  const groups = new Map();
  function group(date) {
    if (!groups.has(date)) groups.set(date, { temps: [], rain: [] });
    return groups.get(date);
  }
  series.time.forEach((time, i) => {
    const ms = Date.parse(time.slice(0, 16) + "Z");
    if (!Number.isFinite(ms)) return;
    const t = group(issueDate(ms));
    if (Number.isFinite(series.temperature_2m[i])) t.temps.push(series.temperature_2m[i]);
    if (series.precipitation) {
      const p = group(issueDate(ms - (hourEnding ? HOUR : 0)));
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
