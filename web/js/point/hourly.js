import { HOUR, addDays, hoursOf, issueDate, startOf, iso, mean, median, sum, round, phase, skyClass } from "./core.js";
import { feels } from "../feels.js";
import { isUS } from "../region.js";

export const feelsLike = (t, wind, rh, us = false) => feels(t, wind, {rh, us})?.value ?? null;

function vectorDir(sources, ms) {
  let u = 0, v = 0;
  for (const s of sources) {
    const dir = s.value("wind_direction_10m", ms), speed = s.value("wind_speed_10m", ms);
    if (dir == null || speed == null) continue;
    u -= speed * Math.sin(dir * Math.PI / 180);
    v -= speed * Math.cos(dir * Math.PI / 180);
  }
  if (Math.abs(u) < 1e-9 && Math.abs(v) < 1e-9) return null;
  return round((Math.atan2(-u, -v)*180/Math.PI + 360) % 360) % 360;
}

export function hourValues(sources, ms) {
  const column = key => sources.map(s => s.value(key, ms)).filter(Number.isFinite);
  const temps = column("temperature_2m"), rain = column("precipitation");
  const weight = 1 / temps.length;
  // Mirror the upstream operations before rounding: temperature normalizes its weights twice.
  const temp = temps.length ? sum(temps.map(t => t * weight)) / sum(temps.map(() => weight)) : null;
  return {ms, temp, precip: rain.length ? sum(rain.map(p => p * (1 / rain.length))) : null,
    cloud: median(column("cloud_cover")), rh: median(column("relative_humidity_2m")),
    wind: median(column("wind_speed_10m")), dir: vectorDir(sources, ms)};
}

export function precipitationVotes(sources, times, threshold) {
  let used = 0, wet = 0;
  const shares = [];
  for (const s of sources) {
    const withRain = times.filter(t => s.value("precipitation", t) != null);
    if (!withRain.length) continue;
    used++;
    const total = sum(withRain.map(t => s.value("precipitation", t)));
    if (total < threshold) continue;
    wet++;
    const snow = withRain.map(t => s.value("snowfall", t)).filter(Number.isFinite);
    if (snow.length) shares.push(Math.min(1, sum(snow) / 0.7 / total));
  }
  return {chance: used ? wet / used : null, share: median(shares)};
}

function nudger(sources, now) {
  const obs = Date.parse(now?.observed_at);
  if (now?.temp == null || !Number.isFinite(obs)) return t => t;
  const h = Math.floor(obs / HOUR) * HOUR;
  const a = hourValues(sources, h).temp, b = hourValues(sources, h + HOUR).temp;
  if (a == null && b == null) return t => t;
  const forecast = a != null && b != null ? a + (b-a)*Math.floor((obs-h)/60_000)/60 : a ?? b;
  return (t, ms) => t == null ? null : t + (now.temp - forecast)*Math.exp(-Math.max(0, ms-obs)/(6*HOUR));
}

const percent = v => v == null ? null : round(100*v);

function entry(sources, values, nudge, us) {
  const times = values.map(v => v.ms), step = times.length;
  const temp = mean(values.map(v => nudge(v.temp, v.ms)).filter(Number.isFinite));
  const published = round(temp, 1);
  const by_source = {};
  for (const s of sources) {
    const temps = times.map(t => nudge(s.value("temperature_2m", t), t));
    const rain = times.map(t => s.value("precipitation", t));
    const srcTemp = temps.every(Number.isFinite) ? round(mean(temps), 1) : null;
    const srcRain = rain.every(Number.isFinite) ? round(Math.max(0, sum(rain)), 1) : null;
    if (srcTemp != null || srcRain != null) by_source[s.id] = {temp: srcTemp, precip_mm: srcRain};
  }
  const srcTemps = Object.values(by_source).map(s => s.temp).filter(Number.isFinite);
  const near = srcTemps.filter(t => round(Math.abs(t - published), 6) <= 2).length;
  const mid = values[Math.floor(step/2)];
  const cloud = median(values.map(v => v.cloud));
  const {chance, share} = precipitationVotes(sources, times, 0.2);
  const rain = values.map(v => v.precip);
  return {time: iso(times[0]), temp: published, condition: chance >= 0.5 ? phase(share, temp) : skyClass(cloud),
    feels_like: round(feelsLike(temp, mid.wind, mid.rh, us), 1), precip_chance: percent(chance),
    precip_mm: rain.every(Number.isFinite) ? round(Math.max(0, sum(rain)), 1) : null,
    cloud_pct: round(cloud), wind_kmh: round(mid.wind), wind_dir_deg: mid.dir,
    agreement: published != null && srcTemps.length >= 3 ? Math.min(99, Math.round(100*near/srcTemps.length)) : null, by_source};
}

function columns(rows, step_h) {
  const series = {from: rows[0].time, step_h, method: "plain_average_beta_v1", verified: false};
  for (const key of Object.keys(rows[0])) {
    if (key !== "by_source") series[key] = rows.map(row => row[key]);
  }
  series.by_source = {};
  for (const id of new Set(rows.flatMap(r => Object.keys(r.by_source)))) {
    series.by_source[id] = {temp: rows.map(r => r.by_source[id]?.temp ?? null),
      precip_mm: rows.map(r => r.by_source[id]?.precip_mm ?? null)};
  }
  return series;
}

/** The last whole hour the station's so-far values reach (hourly.observed_through). */
function observedThrough(obs) {
  const at = Date.parse(obs?.values_from?.hourly_at ?? obs?.observed_at ?? "");
  return Number.isFinite(at) ? Math.floor((at + 600_000) / HOUR) * HOUR : null;
}

function todayBlock(sources, issued, now, nudge, timeZone) {
  const date = issueDate(issued, timeZone), start = startOf(date, timeZone), end = startOf(addDays(date, 1), timeZone);
  const hour = Math.floor(issued/HOUR)*HOUR;
  const values = hoursOf(date, timeZone).map(t => hourValues(sources, t));
  const temps = values.map(v => nudge(v.temp, v.ms)).filter(Number.isFinite);
  const rest = values.filter(v => v.ms >= hour);
  const obs = now?.so_far_since === iso(start) ? now : null;
  const soFar = obs?.precip_so_far_mm ?? null, seen = soFar == null ? null : observedThrough(obs);
  // Both are hour-ending: only the hours after the station's last one, up to the day's end, so none counts twice.
  const unseen = seen == null ? rest : Array.from({length: Math.max(0, (end - seen) / HOUR)},
    (_, i) => hourValues(sources, seen + (i+1)*HOUR));
  const rain = unseen.map(v => v.precip).filter(Number.isFinite);
  const remaining = rain.length ? Math.max(0, sum(rain)) : null;
  function extreme(field, choose) {
    const observed = obs?.[field];
    const all = [...temps, observed].filter(Number.isFinite);
    if (!all.length) return [null, null];
    const v = choose(...all);
    return [round(v, 1), observed === v ? "observed" : "forecast"];
  }
  const [high, high_from] = extreme("high_so_far", Math.max);
  const [low, low_from] = extreme("low_so_far", Math.min);
  const {chance, share} = precipitationVotes(sources, values.filter(v => v.ms >= issued).map(v => v.ms), 1);
  const cloud = median(sources.map(s => median(rest.map(v => s.value("cloud_cover", v.ms)))));
  return {date, hours: {from: iso(start), to: iso(end)},
    high, high_from, low, low_from, precip_so_far_mm: soFar, precip_rest_mm: round(remaining, 1),
    precip_mm: soFar == null && remaining == null ? null : round((soFar ?? 0) + (remaining ?? 0), 1),
    precip_chance_rest: percent(chance), condition: chance >= 0.5 ? phase(share, temps.length ? Math.max(...temps) : null) : skyClass(cloud),
    verified: false};
}

export function buildHourly(sources, issued, now, timeZone) {
  const us = isUS(timeZone);
  issued = Math.floor(issued / 1000) * 1000;
  const base = Math.floor(issued/HOUR)*HOUR;
  const nudge = nudger(sources, now);
  const values = Array.from({length: 96}, (_, i) => hourValues(sources, base + i*HOUR));
  const hours = values.slice(0, 48).map(v => entry(sources, [v], nudge, us));
  const blocks = [];
  for (let i = 48; i < 96; i += 3) blocks.push(entry(sources, values.slice(i, i+3), nudge, us));
  return {hourly: columns(hours, 1), blocks: columns(blocks, 3), today: todayBlock(sources, issued, now, nudge, timeZone)};
}
