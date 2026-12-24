// Sunrise, sunset and moon phase calculations.
// Mirrors ios/ForecastShared/Theme/SolarTimes.swift (NOAA solar equations and Meeus moon series).

import { localDateOf } from "./decode.js";

const DEG = Math.PI / 180;

export function solarTimes(date, latitude, longitude, timeZone) {
  const local = localDateOf(date, timeZone);
  if (!local) return { kind: "alwaysUp", sunrise: null, sunset: null };

  const utcMidnight = local.utcMidnight;
  const yearStart = Date.UTC(local.year, 0, 1);
  const nextYearStart = Date.UTC(local.year + 1, 0, 1);
  const daysInYear = Math.round((nextYearStart - yearStart) / 86_400_000);
  const dayOfYear = Math.floor((utcMidnight.getTime() - yearStart) / 86_400_000) + 1;

  const gamma = ((2 * Math.PI) / daysInYear) * (dayOfYear - 1);
  const eqTime =
    229.18 *
    (0.000075 +
      0.001868 * Math.cos(gamma) -
      0.032077 * Math.sin(gamma) -
      0.014615 * Math.cos(2 * gamma) -
      0.040849 * Math.sin(2 * gamma));
  const decl =
    0.006918 -
    0.399912 * Math.cos(gamma) +
    0.070257 * Math.sin(gamma) -
    0.006758 * Math.cos(2 * gamma) +
    0.000907 * Math.sin(2 * gamma) -
    0.002697 * Math.cos(3 * gamma) +
    0.00148 * Math.sin(3 * gamma);

  const lat = latitude * DEG;
  const zenith = 90.833 * DEG;
  const cosHA = Math.cos(zenith) / (Math.cos(lat) * Math.cos(decl)) - Math.tan(lat) * Math.tan(decl);
  if (cosHA > 1) return { kind: "alwaysDown", sunrise: null, sunset: null };
  if (cosHA < -1) return { kind: "alwaysUp", sunrise: null, sunset: null };

  const haDegrees = Math.acos(cosHA) / DEG;
  const riseMinutes = 720 - 4 * (longitude + haDegrees) - eqTime;
  const setMinutes = 720 - 4 * (longitude - haDegrees) - eqTime;
  // Samoa, Tonga and Kiritimati keep dates a day ahead of their longitude: move solar noon to the local day.
  const day = 86_400_000;
  const middle = utcMidnight.getTime() + ((riseMinutes + setMinutes) / 2) * 60_000;
  const wall = Object.fromEntries(new Intl.DateTimeFormat("en-CA", { timeZone: timeZone || "UTC", hourCycle: "h23", year: "numeric",
    month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).formatToParts(middle).map((p) => [p.type, Number(p.value)]));
  const localNoon = utcMidnight.getTime() + day / 2;
  const shift = Math.round((localNoon - Date.UTC(wall.year, wall.month - 1, wall.day, wall.hour, wall.minute)) / day) * day;
  return {
    kind: "normal",
    sunrise: new Date(utcMidnight.getTime() + riseMinutes * 60_000 + shift),
    sunset: new Date(utcMidnight.getTime() + setMinutes * 60_000 + shift),
  };
}

export function isNight(date, place) {
  const sun = solarTimes(date, place.lat, place.lon, place.timeZone);
  if (sun.kind === "alwaysUp") return false;
  if (sun.kind === "alwaysDown") return true;
  return date < sun.sunrise || date >= sun.sunset;
}

export function sunProgress(solar, now) {
  if (solar.kind !== "normal" || !solar.sunrise || !solar.sunset) return null;
  const span = solar.sunset.getTime() - solar.sunrise.getTime();
  if (span <= 0) return null;
  const elapsed = now.getTime() - solar.sunrise.getTime();
  if (elapsed < 0 || elapsed > span) return null;
  return elapsed / span;
}

const MOON_PHASE_NAMES = [
  "New moon",
  "Waxing crescent",
  "First quarter",
  "Waxing gibbous",
  "Full moon",
  "Waning gibbous",
  "Last quarter",
  "Waning crescent",
];

export function moonPhase(date) {
  const n = date.getTime() / 86_400_000 + 2_440_587.5 - 2_451_545.0;
  const t = n / 36_525;
  const sind = (d) => Math.sin(d * DEG);
  const l = 280.46 + 0.9856474 * n;
  const g = 357.528 + 0.9856003 * n;
  const sun = l + 1.915 * sind(g) + 0.02 * sind(2 * g);
  const moon =
    218.32 +
    481_267.881 * t +
    6.29 * sind(134.9 + 477_198.85 * t) -
    1.27 * sind(259.2 - 413_335.38 * t) +
    0.66 * sind(235.7 + 890_534.23 * t) +
    0.21 * sind(269.9 + 954_397.7 * t) -
    0.19 * sind(357.5 + 35_999.05 * t) -
    0.11 * sind(186.6 + 966_404.05 * t);
  let e = (moon - sun) % 360;
  if (e < 0) e += 360;
  const illuminated = (1 - Math.cos(e * DEG)) / 2;
  const idx = Math.floor(((e + 22.5) % 360) / 45) % 8;
  return {
    elongation: e,
    illuminated,
    phaseIndex: idx,
    name: MOON_PHASE_NAMES[idx],
    litText: `${Math.round(illuminated * 100)}% lit`,
  };
}
