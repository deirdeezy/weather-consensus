// Local nearest-station selection and ECCC SWOB observation decoding.
import { HOUR, dayStart, iso, sum, round, phase, skyClass } from "./core.js";
import { hourValues, precipitationVotes } from "./hourly.js";

export function distanceKM(a, b) {
  const rad = Math.PI / 180;
  const h = Math.sin((a.lat-b.lat)*rad/2)**2 + Math.cos(a.lat*rad)*Math.cos(b.lat*rad)*Math.sin((a.lon-b.lon)*rad/2)**2;
  return 12742 * Math.asin(Math.sqrt(Math.max(0, Math.min(1, h))));
}

export function nearest(point, stations) {
  let best = null;
  for (const station of stations) {
    if (!Number.isFinite(station?.lat) || !Number.isFinite(station.lon)) continue;
    const km = distanceKM(point, station);
    if (!best || km < best.km || (km === best.km && station.id < best.station.id)) best = {station, km};
  }
  return best;
}

/** The published list has BC stations only, so "any distance" holds only for a place in or beside BC.
 *  Mirrors NearestStation.covers. */
export function covers(point) {
  return point.lat >= 48.2 && point.lat <= 60.1 && point.lon >= -139.1 && point.lon <= -114;
}

const wind2 = "avg_wnd_spd_10m_pst2mts", dir2 = "avg_wnd_dir_10m_pst2mts";
const wind10 = "avg_wnd_spd_10m_pst10mts", dir10 = "avg_wnd_dir_10m_pst10mts";
const gust = "max_wnd_spd_10m_pst10mts";
const fields = ["air_temp", "dwpt_temp", "rel_hum", wind2, dir2, wind10, dir10, gust, "mslp",
  "pres_tend_char_pst3hrs", "pres_tend_amt_pst3hrs", "pcpn_amt_pst1hr", "max_air_temp_pst1hr", "min_air_temp_pst1hr"];
const properties = ["date_tm-value", "clim_id-value", "data_pvdr-value", "_is-minutely_obs-value", ...fields,
  ...fields.map(k => k + "-qa"), "pcpn_amt_pst10mts", "pcpn_amt_pst10mts-data_flag-value", "rnfl_amt_pst1mt",
  "rnfl_amt_pst1mt-qa", "wetblb_temp", "wetblb_temp-data_flag-value"].join(",");

export function swobURL(stationID, now, minute, timeZone) {
  const since = Math.min(dayStart(now, timeZone), now - 13*HOUR);
  return "https://api.weather.gc.ca/collections/swob-realtime/items?" + new URLSearchParams({
    f: "json", "clim_id-value": stationID, "_is-minutely_obs-value": String(minute), datetime: iso(since) + "/..",
    sortby: minute ? "-date_tm-value" : "date_tm-value", limit: minute ? "15" : "100", properties});
}

function num(p, key, requireQA = false) {
  const qa = p?.[key + "-qa"];
  return Number.isFinite(p?.[key]) && (qa === 100 || (!requireQA && qa == null)) ? p[key] : null;
}
function derived(p, key) {
  return p?.[key + "-data_flag-value"] === 1 && Number.isFinite(p[key]) ? p[key] : null;
}
const time = p => Date.parse(p?.["date_tm-value"]);

function measuredPhase(wb, air, tipped) {
  if (wb != null) {
    if (wb >= 2) return "rain";
    if (wb <= 0.5) return tipped ? "mixed" : "snow";
    return tipped ? "rain" : "mixed";
  }
  return air == null ? null : air > 4.5 ? "rain" : air <= 0 ? "snow" : null;
}

function precipNow(minutes, hourly, now) {
  const m = minutes.at(-1);
  if (!m || now - time(m) > HOUR/3) return null;
  const gauge = derived(m, "pcpn_amt_pst10mts");
  const tips = minutes.filter(p => time(p) > time(m) - 600_000).map(p => num(p, "rnfl_amt_pst1mt", true)).filter(Number.isFinite);
  const bucket = tips.length >= 8 ? round(sum(tips), 1) : null;
  const falling = gauge == null && bucket == null ? null : gauge >= 0.1 || bucket >= 0.2;
  const minuteBulb = derived(m, "wetblb_temp");
  const wb = minuteBulb ?? derived(hourly, "wetblb_temp");
  const air = num(m, "air_temp", true) ?? num(hourly, "air_temp");
  return {observed_at: iso(time(m)), falling, phase: falling ? measuredPhase(wb, air, bucket >= 0.2) : null,
    gauge_10min_mm: round(gauge, 1), rain_gauge_10min_mm: bucket, wet_bulb: round(wb, 1),
    wet_bulb_from: minuteBulb != null ? "minute" : wb != null ? "hourly" : null, air_temp: round(air, 1)};
}

function observationCondition(pn, sources, now, basis) {
  const hour = Math.floor(now/HOUR + 0.5)*HOUR;
  const {chance, share} = precipitationVotes(sources, [hour], 0.2);
  const cloud = round(hourValues(sources, hour).cloud);
  const falling = pn?.falling ?? (chance == null ? null : chance >= 0.5);
  if (falling != null) basis.falling = pn?.falling != null ? "measured" : "forecast";
  let precipitation = null;
  if (falling) {
    precipitation = pn?.phase ?? (chance >= 0.5 ? phase(share) : null);
    if (precipitation) basis.phase = pn?.phase ? "measured" : "forecast";
  }
  if (cloud != null) basis.cloud_pct = "forecast";
  const cls = falling ? precipitation : falling === false ? skyClass(cloud) : null;
  if (cls) basis.condition = falling ? basis.phase : "forecast";
  return {class: cls, falling, phase: precipitation, cloud_pct: cloud,
    forecast_hour: sources.length ? iso(hour) : null, method: "median_v0"};
}

function wind(p, requireQA) {
  const speed = num(p, wind2, requireQA);
  return speed != null ? [speed, num(p, dir2)] : [num(p, wind10, requireQA), num(p, dir10)];
}
function tendency(code, change) {
  if (code == null) return null;
  const c = Math.trunc(code);
  if (c === 4 || change === 0) return "steady";
  return c >= 0 && c <= 3 ? "rising" : c >= 5 && c <= 8 ? "falling" : null;
}

/** Wet-bulb, Stull (2011), as wxc.phase.wet_bulb. */
const wetBulb = (t, rh) => t * Math.atan(0.151977 * Math.sqrt(rh + 8.313659)) + Math.atan(t + rh)
  - Math.atan(rh - 1.676331) + 0.00391838 * rh ** 1.5 * Math.atan(0.023101 * rh) - 4.686035;

/** New snow in cm when every wet hour was cold enough for snow alone, else null (wxc.phase.fell_as_snow). */
export function fellAsSnow(records) {
  let cm = null;
  for (const p of records) {
    const mm = num(p, "pcpn_amt_pst1hr"), t = num(p, "air_temp"), rh = num(p, "rel_hum");
    if (mm == null || mm < 0.1) continue;
    const tw = t == null || rh == null ? null : wetBulb(t, rh);
    if (tw == null || tw > 0.5) return null;
    cm = (cm ?? 0) + Math.max(mm - 0.5 * Math.min(Math.max((tw + 0.5) / 1.5, 0), 1), 0);
  }
  return cm;
}

export function buildNow(hourly, minute, point, station, now, sources = []) {
  now = Math.floor(now / 1000) * 1000;
  const records = (raw, isMinute) => (raw?.features ?? []).filter(({properties: p}) =>
    String(p?.["clim_id-value"]) === station.id && (p["_is-minutely_obs-value"] === true) === isMinute &&
    Number.isFinite(time(p)) && (!isMinute || p["data_pvdr-value"] === "MSC"))
    .sort((a, b) => time(a.properties) - time(b.properties));
  const hours = records(hourly, false);
  const latest = hours.at(-1);
  const p = latest?.properties;
  if (p?.["data_pvdr-value"] !== "MSC") return null;
  const minutes = records(minute, true).map(f => f.properties);
  const newest = minutes.at(-1);
  const m = time(newest) > time(p) ? newest : null;
  const values_from = {};
  function pick(key, field) {
    const v = num(m, key, true);
    values_from[field] = v == null ? "hourly" : "minute";
    return v ?? num(p, key);
  }
  const temp = pick("air_temp", "temp"), dew = pick("dwpt_temp", "dew_point");
  const humidity = pick("rel_hum", "humidity"), gustValue = pick(gust, "gust");
  const mw = wind(m, true);
  const [speed, dir] = mw[0] == null ? wind(p, false) : mw;
  values_from.wind = mw[0] == null ? "hourly" : "minute";
  const useMinute = Object.values(values_from).includes("minute");
  values_from.minute_at = useMinute ? iso(time(m)) : null;
  values_from.hourly_at = iso(time(p));
  const start = dayStart(now, point.timeZone);
  const window = hours.map(f => f.properties).filter(h => time(h) > start && time(h) <= now);
  const column = key => window.map(h => num(h, key)).filter(Number.isFinite);
  const highs = column("max_air_temp_pst1hr"), lows = column("min_air_temp_pst1hr"), rain = column("pcpn_amt_pst1hr");
  const due = Math.floor((time(window.at(-1)) - start)/HOUR);
  const complete = window.length && new Set(window.map(time)).size >= due && rain.length === window.length;
  const change = num(p, "pres_tend_amt_pst3hrs"), pressure = num(p, "mslp");
  const [lon, lat] = latest.geometry?.coordinates ?? [];
  const measurements = {temp: round(temp, 1), dew_point: round(dew, 1), humidity: round(humidity), wind_kmh: round(speed, 1),
    wind_dir_deg: dir == null ? null : (round(dir) % 360 + 360) % 360, gust_kmh: round(gustValue, 1),
    pressure_kpa: pressure == null ? null : round(pressure/10, 2), pressure_change_3h_kpa: change == null ? null : round(change/10, 2),
    pressure_tendency: tendency(num(p, "pres_tend_char_pst3hrs"), change), precip_1h_mm: round(num(p, "pcpn_amt_pst1hr"), 1),
    high_so_far: highs.length ? round(Math.max(...highs), 1) : null, low_so_far: lows.length ? round(Math.min(...lows), 1) : null,
    precip_so_far_mm: complete ? round(sum(rain), 1) : null};
  const snowToday = measurements.precip_so_far_mm ? fellAsSnow(window) : null;
  const snowHour = fellAsSnow([p]) ?? (snowToday != null && measurements.precip_1h_mm === 0 ? 0 : null);
  const basis = Object.fromEntries(Object.keys(measurements).filter(k => measurements[k] != null).map(k => [k, "measured"]));
  const precip_now = precipNow(minutes, p, now);
  return {observed_at: iso(time(useMinute ? m : p)), fetched_at: iso(now), source: "ECCC SWOB real-time (MSC GeoMet swob-realtime)",
    station: {network: "ECCC", id: station.id, name: station.name, distance_km: Number.isFinite(lat) && Number.isFinite(lon) ? round(distanceKM(point, {lat, lon}), 1) : null},
    values_from, ...measurements, so_far_since: iso(start), so_far_hours: window.length, precip_now,
    ...(snowToday != null ? {snow_so_far_cm: round(snowToday, 1)} : {}), ...(snowHour != null ? {snow_1h_cm: round(snowHour, 1)} : {}),
    condition: observationCondition(precip_now, sources, now, basis), basis};
}

export function stationLines(station) {
  if (!station) return [];
  const observed = "Observed at " + (station.name || "the station");
  const km = station.distanceKM;
  if (!Number.isFinite(km)) return [observed];
  const digits = km < 10 ? 1 : 0;
  const away = km.toFixed(digits) + " km (" + (km * 0.621371).toFixed(digits) + " mi) away";
  return km > 10 ? [observed, "Nearest station, " + away] : [observed + ", " + away];
}
