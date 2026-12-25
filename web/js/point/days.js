import { DAY, HOUR, iso, sum, mean, median, round, addDays, hoursOf, issueDate, climateDaily, models, phase, skyClass } from "./core.js";
import { isBC } from "../region.js";

function solarElevation(ms, lat, lon) {
  const date = new Date(ms);
  const year = Date.UTC(date.getUTCFullYear(), 0, 1);
  const hour = date.getUTCHours() + date.getUTCMinutes() / 60;
  const g = 2 * Math.PI / 365 * (Math.floor((ms - year) / DAY) + (hour - 12) / 24);
  const { sin, cos, acos, PI } = Math;
  const eq = 229.18 * (0.000075 + 0.001868*cos(g) - 0.032077*sin(g) - 0.014615*cos(2*g) - 0.040849*sin(2*g));
  const dec = 0.006918 - 0.399912*cos(g) + 0.070257*sin(g) - 0.006758*cos(2*g) + 0.000907*sin(2*g)
    - 0.002697*cos(3*g) + 0.00148*sin(3*g);
  const ha = ((hour*60 + eq + 4*lon)/4 - 180) * PI/180;
  const la = lat * PI/180;
  return 90 - acos(Math.min(1, Math.max(-1, sin(la)*sin(dec) + cos(la)*cos(dec)*cos(ha)))) * 180/PI;
}

export function skyHours(sources, date, {lat, lon, timeZone}) {
  const midnight = Date.parse(date + "T00:00Z");
  const from = start => Array.from({length: 24}, (_, i) => start + i * HOUR);
  const lit = hours => hours.filter(t => solarElevation(t + 300_000, lat, lon) >= 5);
  const daylight = lit(!timeZone || isBC(timeZone) ? from(midnight + 8 * HOUR) : hoursOf(date, timeZone)); // BC: standard time
  const means = sources.map(s => daylight.map(t => s.value("cloud_cover", t)).filter(Number.isFinite))
    .filter(xs => xs.length && xs.length * 2 >= daylight.length).map(mean);
  return {daylit_hours: lit(from(midnight)).map(t => new Date(t).getUTCHours()), local_day_hours: daylight.map(t => iso(t).slice(0, 16)),
    breaks_n: means.filter(v => v <= 70).length, breaks_used: means.length};
}

function dayCondition(sources, hours, chance, high, low) {
  const clouds = [], shares = [];
  for (const s of sources) {
    const values = key => hours.map(t => s.value(key, t)).filter(Number.isFinite);
    const cloud = values("cloud_cover"), rain = values("precipitation"), snow = values("snowfall");
    if (cloud.length >= 20) clouds.push(mean(cloud));
    if (rain.length >= 20 && snow.length >= 20 && sum(rain) >= 1) shares.push(Math.min(1, sum(snow) / 0.7 / sum(rain)));
  }
  const share = chance >= 50 ? median(shares) : null;
  return {condition: chance >= 50 ? phase(share, high != null && low != null ? (high + low) / 2 : null) : skyClass(median(clouds)),
    ...(share != null && {snow_share: round(share, 2)})};
}

export function buildDays(active, issued, point, skyK) {
  const daily = active.map(s => ({id: s.id, rows: new Map(climateDaily(s.series, false, point.timeZone).map(r => [r.date, r]))}));
  const shown = new Set();
  const days = Array.from({length: 14}, (_, i) => {
    const day = i + 1, date = addDays(issueDate(issued, point.timeZone), day);
    const rows = daily.map(s => ({id: s.id, ...s.rows.get(date)}));
    const highs = rows.filter(r => Number.isFinite(r.tmax)), lows = rows.map(r => r.tmin).filter(Number.isFinite);
    const rain = rows.map(r => r.pcp).filter(Number.isFinite);
    const high = round(mean(highs.map(r => r.tmax)), 1), low = round(mean(lows), 1);
    const chance = rain.length ? round(100 * round(rain.filter(p => p >= 1).length / rain.length, 6)) : null;
    const conditions = dayCondition(active, hoursOf(date, point.timeZone), chance, high, low);
    if (day <= 3 && conditions.condition === "cloudy" && skyK?.[day] != null) {
      const counts = skyHours(active, date, point);
      if (counts.breaks_used >= 5 && counts.breaks_n >= skyK[day]) conditions.sky_breaks = true;
    }
    highs.forEach(r => shown.add(r.id));
    return {day, date, high, low, precip_mm: rain.length ? round(Math.max(0, mean(rain)), 1) : null,
      precip_chance: chance, certainty: null, tier: null, weights: highs.map(r => ({id: r.id, weight: round(1 / highs.length, 3)})),
      source_counts: {high: highs.length, low: lows.length, precip: rain.length},
      by_source: rows.filter(r => [r.tmax, r.tmin, r.pcp].some(Number.isFinite)).map(r => ({id: r.id, high: round(r.tmax, 1),
        low: round(r.tmin, 1), precip_mm: r.pcp == null ? null : round(Math.max(0, r.pcp), 1)})), ...conditions};
  });
  return {days, sources: models.filter(([id]) => shown.has(id)).map(([id, , label]) => ({id, label})),
    newest_run_at: active.length ? iso(Math.max(...active.map(s => s.run)) * 1000) : null};
}
