// Formatting, freshness, feels-like, day parts, summary line, rain ribbon,
// Consensus strength, alerts and certainty copy.
// Supports all UnitChoice units (Celsius/Fahrenheit, mm/in, km/h/mph, kPa/inHg).
// Writing rules: no em dashes, never "blend" in user-facing text, "Consensus strength".

import { localDateOf, localDateAddDays, capPercent, PRECIP_CONDITIONS } from "./decode.js";
import { isNight } from "./astronomy.js";

export const NBSP = "\u00A0";
export const MISSING = "\u2013"; // en dash (same as Swift ValueText.missing)
export const MINUS = "\u2212";   // typographic minus

export const KM_PER_MILE = 1.609344;
export const KPA_PER_INHG = 3.386389;

function signed(str) {
  return str.replace(/-/g, MINUS);
}

// Half away from zero, matching Swift Double.rounded() (.toNearestOrAwayFromZero).
export function roundHalfAway(n) {
  if (typeof n !== "number" || !Number.isFinite(n) || n === 0) return 0;
  const r = Math.sign(n) * Math.floor(Math.abs(n) + 0.5);
  return r === 0 ? 0 : r;
}

export function celsiusToFahrenheit(c) {
  return (c * 9) / 5 + 32;
}

export function convertTemp(c, tempUnit = "celsius") {
  return tempUnit === "fahrenheit" ? celsiusToFahrenheit(c) : c;
}

export function formatTemp(c, tempUnit = "celsius") {
  if (typeof c !== "number" || !Number.isFinite(c)) return MISSING;
  const tenths = roundHalfAway(convertTemp(c, tempUnit) * 10) / 10;
  const val = tenths === 0 ? 0 : tenths;
  const symbol = tempUnit === "fahrenheit" ? "°F" : "°C";
  return `${signed(val.toFixed(1))}${NBSP}${symbol}`;
}

export function formatShortTemp(c, tempUnit = "celsius") {
  if (typeof c !== "number" || !Number.isFinite(c)) return MISSING;
  const whole = roundHalfAway(convertTemp(c, tempUnit));
  const val = whole === 0 ? 0 : whole;
  return `${signed(String(val))}°`;
}

export function formatBigTemp(c, tempUnit = "celsius") {
  const s = formatShortTemp(c, tempUnit);
  return s.endsWith("°") ? s.slice(0, -1) : s;
}

function hundredthsIn(mm) {
  return roundHalfAway((mm / 25.4) * 100);
}

export function formatPrecip(mm, rainUnit = "millimetres") {
  if (typeof mm !== "number" || !Number.isFinite(mm)) return MISSING;
  if (rainUnit === "inches") {
    const h = hundredthsIn(mm);
    if (mm > 0 && h === 0) return `<0.01${NBSP}in`;
    return `${(h / 100).toFixed(2)}${NBSP}in`;
  }
  const tenths = roundHalfAway(mm * 10) / 10;
  return `${(tenths === 0 ? 0 : tenths).toFixed(1)}${NBSP}mm`;
}

export function formatRowPrecip(mm, rainUnit = "millimetres") {
  if (typeof mm !== "number" || !Number.isFinite(mm)) return MISSING;
  if (mm === 0) return "Dry";
  if (rainUnit === "inches") {
    const h = hundredthsIn(mm);
    if (h === 0) return `<0.01${NBSP}in`;
    return `${(h / 100).toFixed(2)}${NBSP}in`;
  }
  if (mm < 1) return `<1${NBSP}mm`;
  return `${roundHalfAway(mm)}${NBSP}mm`;
}

export function formatSnowDepth(waterMM, rainUnit = "millimetres") {
  if (typeof waterMM !== "number" || !Number.isFinite(waterMM)) return MISSING;
  if (rainUnit === "inches") {
    const inches = waterMM / 2.54;
    if (inches < 0.05) return `<0.1${NBSP}in`;
    const tenths = roundHalfAway(inches * 10) / 10;
    return `≈${tenths.toFixed(1)}${NBSP}in`;
  }
  if (waterMM < 0.5) return `<1${NBSP}cm`;
  return `≈${roundHalfAway(waterMM)}${NBSP}cm`;
}

export function chanceLabel(rainUnit = "millimetres") {
  return rainUnit === "inches" ? `Chance of 0.04${NBSP}in or more` : `Chance of 1${NBSP}mm+`;
}

export function formatPercent(val) {
  if (typeof val !== "number" || !Number.isFinite(val)) return MISSING;
  return `${roundHalfAway(val)}%`;
}

export function formatShare(weight) {
  const pct = weight * 100;
  if (pct > 0 && pct < 1) return "<1%";
  return `${roundHalfAway(pct)}%`;
}

export function windWhole(kmh, windUnit = "kilometresPerHour") {
  return roundHalfAway(windUnit === "milesPerHour" ? kmh / KM_PER_MILE : kmh);
}

export function formatWindNumber(whole, windUnit = "kilometresPerHour") {
  return `${whole}${NBSP}${windUnit === "milesPerHour" ? "mph" : "km/h"}`;
}

export function formatWind(kmh, windUnit = "kilometresPerHour") {
  if (typeof kmh !== "number" || !Number.isFinite(kmh)) return MISSING;
  return formatWindNumber(windWhole(kmh, windUnit), windUnit);
}

export function formatPressure(kPa, pressureUnit = "kilopascals") {
  if (typeof kPa !== "number" || !Number.isFinite(kPa)) return MISSING;
  if (pressureUnit === "inchesOfMercury") {
    const h = roundHalfAway((kPa / KPA_PER_INHG) * 100) / 100;
    return `${h.toFixed(2)}${NBSP}inHg`;
  }
  const t = roundHalfAway(kPa * 10) / 10;
  return `${t.toFixed(1)}${NBSP}kPa`;
}

export function certaintyBand(tempUnit = "celsius") {
  return tempUnit === "fahrenheit" ? `3.6${NBSP}°F` : `2${NBSP}°C`;
}

export function certaintyExplainer(tempUnit = "celsius") {
  return `Where we have station records, models that have done better count more. The ring is the chance the high lands within ${certaintyBand(tempUnit)} of our number.`;
}

export function certaintyDotsSentence(day, tempUnit = "celsius") {
  if (day?.certainty == null) return "Certainty not available";
  return `Out of 10 days like this, about ${filledDots(day.certainty)} land within ${certaintyBand(tempUnit)} of our forecast high.`;
}

export function certaintyOddsSentence(day, tempUnit = "celsius") {
  return `Odds that ${formatFullWeekday(day.date)}'s high lands within ${certaintyBand(tempUnit)} of ${formatShortTemp(day.high, tempUnit)}.`;
}

const COMPASS_POINTS = [
  "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
  "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW",
];

export function compassPoint(deg) {
  if (typeof deg !== "number" || !Number.isFinite(deg)) return "";
  let d = deg % 360;
  if (d < 0) d += 360;
  return COMPASS_POINTS[Math.round(d / 22.5) % 16];
}

export function conditionWord(condition, sunnyBreaks = false) {
  if (condition === "cloudy" && sunnyBreaks) return "Cloudy with sunny breaks";
  switch (condition) {
    case "clear": return "Clear";
    case "partly": return "Partly cloudy";
    case "cloudy": return "Cloudy";
    case "rain": return "Rain";
    case "snow": return "Snow";
    case "mixed": return "Rain and snow";
    default: return "";
  }
}

export function formatWeekday(localDate) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "UTC", weekday: "short" }).format(localDate.utcMidnight);
}

export function formatNarrowWeekday(localDate) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "UTC", weekday: "narrow" }).format(localDate.utcMidnight);
}

export function formatFullWeekday(localDate) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "UTC", weekday: "long" }).format(localDate.utcMidnight);
}

export function formatDayMonth(localDate) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "UTC", day: "numeric", month: "short" }).format(localDate.utcMidnight);
}

export function formatDateShort(localDate) {
  return `${formatWeekday(localDate)}, ${formatDayMonth(localDate)}`;
}

export function formatDayMonthYear(localDate) {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "UTC",
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(localDate.utcMidnight);
}

export function formatSpokenDate(localDate) {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "UTC",
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(localDate.utcMidnight);
}

export function formatClock(date, timeZone) {
  return new Intl.DateTimeFormat("en-US", {
    timeZone: timeZone || "UTC",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

export function formatHour(date, timeZone) {
  return new Intl.DateTimeFormat("en-US", {
    timeZone: timeZone || "UTC",
    hour: "numeric",
  }).format(date);
}

export function formatPlaceDateTime(date, timeZone) {
  return new Intl.DateTimeFormat("en-US", {
    timeZone: timeZone || "UTC",
    weekday: "long",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

export function localHourOf(date, timeZone) {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: timeZone || "UTC",
    hour: "numeric",
    hourCycle: "h23",
  }).formatToParts(date);
  const h = parts.find((p) => p.type === "hour")?.value;
  return h == null ? 0 : Number(h) % 24;
}

export function localMinuteOf(date, timeZone) {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: timeZone || "UTC",
    minute: "numeric",
  }).formatToParts(date);
  const m = parts.find((p) => p.type === "minute")?.value;
  return m == null ? 0 : Number(m);
}

export function formatSinceTime(since, now, timeZone) {
  const min = localMinuteOf(since, timeZone);
  const time = min === 0 ? formatHour(since, timeZone) : formatClock(since, timeZone);
  const sinceLocal = localDateOf(since, timeZone);
  const nowLocal = localDateOf(now, timeZone);
  const yesterday = nowLocal ? localDateAddDays(nowLocal, -1) : null;
  if (yesterday && sinceLocal && sinceLocal.raw === yesterday.raw && localHourOf(since, timeZone) >= 18) {
    return `${time} last night`;
  }
  return time;
}

// MARK: Freshness

export function freshnessInfo(forecast, now) {
  const limitMs = forecast.staleAfterHours * 3600_000;
  const updatedAt = forecast.freshDataAt ?? forecast.issuedAt;
  const hoursSinceUpdate = Math.max(0, Math.floor((now.getTime() - updatedAt.getTime()) / 3600_000));
  const sinceIssued = now.getTime() - forecast.issuedAt.getTime();
  let tooOld = sinceIssued > limitMs;
  if (forecast.freshDataAt && now.getTime() - forecast.freshDataAt.getTime() > limitMs) {
    tooOld = true;
  }
  const isStale = forecast.stale || tooOld;
  let updatedText;
  if (forecast.isPointForecast) {
    // The time is when this browser fetched it; Open-Meteo does not say which model run it is.
    const age = hoursSinceUpdate === 0 ? "less than an hour" : hoursSinceUpdate === 1 ? "1 hour" : `${hoursSinceUpdate} hours`;
    updatedText = `Fetched ${age} ago · model run time unknown`;
  } else if (hoursSinceUpdate === 0) {
    updatedText = "Updated less than an hour ago";
  } else if (hoursSinceUpdate === 1) {
    updatedText = "Updated 1 hour ago";
  } else {
    updatedText = `Updated ${hoursSinceUpdate} hours ago`;
  }
  const headerText = isStale
    ? `${updatedText}. Waiting for newer data; it loads on its own.`
    : updatedText;
  return { updatedAt, hoursSinceUpdate, isStale, updatedText, headerText };
}

// MARK: Observation age & Feels like

export function observationAge(observedAt, now) {
  const seconds = Math.max(0, (now.getTime() - observedAt.getTime()) / 1000);
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(seconds / 3600);
  let state = "fresh";
  if (seconds > 12 * 3600) state = "hidden";
  else if (seconds > 3 * 3600) state = "dimmed";
  return { seconds, minutes, hours, state };
}

export function feelsLikeFrom(temp, windKMH, dewPoint) {
  if (typeof temp !== "number" || !Number.isFinite(temp)) return null;
  if (temp <= 10 && typeof windKMH === "number" && windKMH >= 5) {
    const v = Math.pow(windKMH, 0.16);
    const wc = 13.12 + 0.6215 * temp - 11.37 * v + 0.3965 * temp * v;
    return { kind: "windChill", value: Math.min(wc, temp) };
  }
  if (temp >= 20 && typeof dewPoint === "number") {
    const e = 6.11 * Math.exp(5417.753 * (1 / 273.15 - 1 / (dewPoint + 273.15)));
    const h = temp + 0.5555 * (e - 10.0);
    if (h - temp >= 1.0) return { kind: "humidex", value: h };
  }
  return { kind: "air", value: temp };
}

export function feelsLikeLine(feels, tempUnit = "celsius") {
  const val = formatShortTemp(feels?.value, tempUnit);
  if (feels?.kind === "windChill") return `Feels like ${val} · wind chill`;
  if (feels?.kind === "humidex") return `Feels like ${val} · humidex`;
  return `Feels like ${val}`;
}

export function nowLabelLines(obs, age) {
  const name = obs.station?.name || "the station";
  if (age.state === "fresh") {
    if (age.minutes < 1) return [`Observed at ${name}, just now`];
    if (age.minutes < 60) return [`Observed at ${name}, ${age.minutes}${NBSP}min ago`];
    return [`Observed at ${name}, ${age.hours}${NBSP}h ago`];
  }
  return [`Observed at ${name}`, `Last observation ${age.hours}${NBSP}h ago`];
}

export function nowWindValue(obs, windUnit = "kilometresPerHour") {
  if (obs.windKMH == null) return MISSING;
  if (windWhole(obs.windKMH, windUnit) === 0) return "Calm";
  return formatWind(obs.windKMH, windUnit);
}

export function nowWindNote(obs, windUnit = "kilometresPerHour") {
  const wWhole = obs.windKMH == null ? 0 : windWhole(obs.windKMH, windUnit);
  const calm = obs.windKMH == null || wWhole === 0;
  const from = !calm && obs.windDirDeg != null ? `From ${compassPoint(obs.windDirDeg)}` : null;
  const gWhole = obs.gustKMH == null ? null : windWhole(obs.gustKMH, windUnit);
  const gust = gWhole != null && gWhole > wWhole ? `gusts ${gWhole}` : null;
  if (from && gust) return `${from} · ${gust}`;
  if (from) return from;
  if (gust) return gust.charAt(0).toUpperCase() + gust.slice(1);
  return null;
}

export function nowArrowDegrees(obs) {
  if (obs.windKMH == null || Math.round(obs.windKMH) === 0 || obs.windDirDeg == null) return null;
  // Wind blows FROM windDirDeg; arrow points where it blows TO (+180 deg)
  return (obs.windDirDeg + 180) % 360;
}

export function nowInfoLines(obs, now, age, hasTodayForecast, timeZone) {
  const lines = [...nowLabelLines(obs, age)];
  if (age.state !== "hidden" && obs.isBlended && obs.blend?.stationCount) {
    const count = obs.blend.stationCount;
    const newest = observationAge(obs.blend.newestAt ?? obs.observedAt, now).minutes;
    const oldest = observationAge(obs.blend.oldestAt ?? obs.observedAt, now).minutes;
    let ages;
    if (oldest < 1) ages = "just now";
    else if (newest === oldest) ages = `${oldest}${NBSP}min old`;
    else if (oldest < 120) ages = `${newest} to ${oldest}${NBSP}min old`;
    else ages = `${newest}${NBSP}min to ${Math.floor(oldest / 60)}${NBSP}h old`;
    lines.push(
      count === 1
        ? `Temperature from 1 nearby station, ${ages}`
        : `Temperature from ${count} nearby stations, ${ages}`
    );
  }
  const since = obs.soFarSince ? formatSinceTime(obs.soFarSince, now, timeZone) : null;
  if (hasTodayForecast) {
    lines.push(
      since
        ? `Today's high and low combine what the station has measured since ${since} with the forecast for the rest of the day.`
        : "Today's high and low combine what the station has measured so far with the forecast for the rest of the day."
    );
  } else if (since && (obs.highSoFar != null || obs.lowSoFar != null)) {
    lines.push(`The high and low are what the station has measured since ${since}.`);
  }
  return lines;
}

// MARK: Hourly, Day Parts, Day Summary & Rain Ribbon

export const LIGHT_RAIN_MAX = 2.5;
export const HEAVY_RAIN_MIN = 7.6;

export function hourlyRate(entry) {
  if (entry.precipMM == null) return null;
  return entry.precipMM / Math.max(entry.hours, 1);
}

export function upcomingHours(strip, now) {
  return strip.filter((h) => h.time.getTime() + Math.max(h.hours, 1) * 3600_000 > now.getTime());
}

export function currentHourEntry(strip, now) {
  return (
    strip.find(
      (h) => h.time <= now && now.getTime() < h.time.getTime() + Math.max(h.hours, 1) * 3600_000
    ) ?? null
  );
}

function summaryKind(wet) {
  const snow = wet.filter((h) => h.condition === "snow").length;
  if (wet.some((h) => h.condition === "mixed") || (snow > 0 && snow < wet.length)) return "mixed";
  return wet.length > 0 && snow === wet.length ? "snow" : "rain";
}

function summaryKindWords(wet) {
  const k = summaryKind(wet);
  if (k === "mixed") return "Rain and snow";
  if (k === "snow") return "Snow";
  const peak = Math.max(0, ...wet.map((h) => hourlyRate(h) ?? 0));
  if (peak >= HEAVY_RAIN_MIN) return "Heavy rain at times";
  if (peak > LIGHT_RAIN_MAX) return "Rain";
  return "Light rain";
}

function summarySky(hours) {
  const clouds = hours.map((h) => h.cloudPct).filter((v) => v != null);
  if (clouds.length === 0) return "cloud unknown";
  const mean = clouds.reduce((a, b) => a + b, 0) / clouds.length;
  if (mean >= 70) return "cloudy";
  if (mean >= 30) return "partly cloudy";
  return "clear";
}

export function daySummarySentence(upcoming, timeZone, rainUnit = "millimetres") {
  const next = upcoming.filter((h) => h.hours === 1).slice(0, 12);
  if (next.length === 0) return null;
  const known = (arr) => arr.every((h) => h.precipMM != null && h.precipChance != null);
  const wetIndices = [];
  for (let i = 0; i < next.length; i++) {
    if ((next[i].precipChance ?? 0) >= 30 && (next[i].precipMM ?? 0) >= 0.05) {
      wetIndices.push(i);
    }
  }
  if (wetIndices.length === 0) {
    if (next.length < 12 || !known(next)) return null;
    return `Dry for the next 12 hours, ${summarySky(next)}.`;
  }
  const firstI = wetIndices[0];
  const lastI = wetIndices[wetIndices.length - 1];
  const wet = wetIndices.map((i) => next[i]);
  const start = formatHour(next[firstI].time, timeZone);
  const end = formatHour(new Date(next[lastI].time.getTime() + 3600_000), timeZone);
  const continuous = wetIndices.length === lastI - firstI + 1;
  const isSnow = wet.every((h) => h.condition === "snow");
  const total = wet.reduce((sum, h) => sum + ((isSnow ? snowDepthCM(h) : h.precipMM) ?? 0), 0);
  const kind = summaryKindWords(wet);
  let amount;
  if (isSnow) {
    if (rainUnit === "inches") {
      const inches = total / 2.54;
      amount = inches < 0.1 ? `under 0.1${NBSP}in` : `about ${(roundHalfAway(inches * 10) / 10).toFixed(1)}${NBSP}in`;
    } else {
      amount = total < 1 ? `under 1${NBSP}cm` : `about ${roundHalfAway(total)}${NBSP}cm`;
    }
  } else if (rainUnit === "inches") {
    const h = hundredthsIn(total);
    amount = h === 0 ? `under 0.01${NBSP}in` : `about ${(h / 100).toFixed(2)}${NBSP}in`;
  } else {
    amount = total < 1 ? `under 1${NBSP}mm` : `about ${roundHalfAway(total)}${NBSP}mm`;
  }
  let text = continuous
    ? `${kind} from ${start} to ${end}, ${amount}.`
    : `${kind} on and off from ${start} to ${end}, ${amount}.`;
  if (lastI < next.length - 1 && known(next.slice(lastI + 1))) {
    text += ` Then dry, ${summarySky(next.slice(lastI + 1))}.`;
  }
  return text;
}

const PART_NAMES = ["Night", "Morning", "Afternoon", "Evening"];
export const PART_SKY_GRADIENTS = [
  ["#0A1430", "#1A2B57"], // Night
  ["#2D5A9E", "#E9A46B"], // Morning
  ["#3B7BD0", "#9CCBFF"], // Afternoon
  ["#27306B", "#D9785E"], // Evening
];
export const PART_WATER_GRADIENTS = [
  ["rgba(111,193,255,0.9)", "rgba(47,111,214,0.95)"],
  ["#0E3282", "#0B296B"],
  ["#12409A", "#0E3279"],
  ["#08205A", "#081E53"],
];

export function splitDayParts(upcoming, place, rainUnit = "millimetres") {
  const tz = place.timeZone;
  const groups = [];
  for (const h of upcoming) {
    if (h.hours !== 1) continue;
    const ld = localDateOf(h.time, tz);
    const slot = Math.floor(localHourOf(h.time, tz) / 6);
    const id = `${ld.raw}-${slot}`;
    let grp = groups.find((g) => g.id === id);
    if (!grp) {
      grp = { id, slot, date: ld, name: PART_NAMES[slot] || "Evening", hours: [] };
      groups.push(grp);
    }
    grp.hours.push(h);
  }
  return groups.slice(0, 4).map((p) => {
    const temps = p.hours.map((h) => h.temp).filter((v) => v != null);
    const temp = temps.length ? temps.reduce((a, b) => a + b, 0) / temps.length : null;
    const amounts = p.hours.map((h) => h.precipMM).filter((v) => v != null);
    const total = amounts.length === p.hours.length && p.hours.length > 0 ? amounts.reduce((a, b) => a + b, 0) : null;
    const chances = p.hours.map((h) => h.precipChance).filter((v) => v != null);
    const chance = chances.length ? Math.max(...chances) : null;
    const wetHours = p.hours.filter((h) => PRECIP_CONDITIONS.has(h.condition) && (h.precipMM ?? 0) >= 0.1);
    let condition = null;
    if (wetHours.length > 0) {
      condition = summaryKind(wetHours);
    } else {
      const counts = new Map();
      for (const h of p.hours) {
        if (h.condition) counts.set(h.condition, (counts.get(h.condition) ?? 0) + 1);
      }
      let best = null;
      let bestCount = 0;
      for (const [k, v] of counts) {
        if (v > bestCount) {
          best = k;
          bestCount = v;
        }
      }
      condition = best;
    }
    const kindHours =
      wetHours.length > 0
        ? wetHours
        : condition && PRECIP_CONDITIONS.has(condition)
          ? p.hours.filter((h) => h.condition === condition)
          : [];
    const word = !condition
      ? null
      : PRECIP_CONDITIONS.has(condition)
        ? summaryKindWords(kindHours)
        : conditionWord(condition);
    const rates = (kindHours.length ? kindHours : p.hours).map(hourlyRate).filter((v) => v != null);
    const peakRate = rates.length ? Math.max(...rates) : null;
    const clouds = p.hours.map((h) => h.cloudPct).filter((v) => v != null);
    const peakCloudPct = clouds.length ? Math.max(...clouds) : null;
    const midHour = p.hours[Math.floor(p.hours.length / 2)];
    const night = midHour ? isNight(midHour.time, place) : false;
    const isSnow = condition === "snow";
    const waterHeight = total != null && total >= 0.05 ? Math.max((Math.sqrt(Math.min(total, 40)) / Math.sqrt(40)) * 96, 4) : 0;
    let amountText = MISSING;
    if (total != null) {
      if (total < 0.05) amountText = "Dry";
      else if (isSnow) {
        amountText =
          rainUnit === "inches"
            ? `≈${(roundHalfAway((total / 2.54) * 10) / 10).toFixed(1)}${NBSP}in`
            : `≈${Math.max(roundHalfAway(total), 1)}${NBSP}cm`;
      } else {
        amountText = formatPrecip(total, rainUnit);
      }
    }
    return {
      ...p,
      temp,
      total,
      chance,
      condition,
      word,
      peakRate,
      peakCloudPct,
      night,
      isSnow,
      waterHeight,
      amountText,
    };
  });
}

export function groupHourlyByDay(entries, place, now) {
  const tz = place.timeZone;
  const today = localDateOf(now, tz);
  const tomorrow = today ? localDateAddDays(today, 1) : null;
  const out = [];
  for (const entry of entries) {
    const ld = localDateOf(entry.time, tz);
    const key = `${ld.raw}-${entry.hours}`;
    const last = out[out.length - 1];
    if (last && last.id === key) {
      last.entries.push(entry);
    } else {
      let baseName;
      if (today && ld.raw === today.raw) baseName = "Today";
      else if (tomorrow && ld.raw === tomorrow.raw) baseName = "Tomorrow";
      else baseName = `${formatWeekday(ld)} ${ld.day}`;
      const shortTitle = entry.hours > 1 ? `${baseName} · 3 h steps` : baseName;
      out.push({ id: key, shortTitle, entries: [entry] });
    }
  }
  return out;
}

export function hourTileAmount(entry, rainUnit = "millimetres") {
  const mm = entry.precipMM;
  if (mm == null || mm < 0.05) return null;
  const wet = PRECIP_CONDITIONS.has(entry.condition) || (entry.precipChance ?? 0) >= 30;
  if (!wet) return null;
  if (entry.condition === "snow") {
    return { kind: "snow", text: formatSnowDepth(snowDepthCM(entry), rainUnit) };
  }
  if (entry.condition === "mixed") {
    return { kind: "mixed", text: formatPrecip(mm, rainUnit) };
  }
  return { kind: "rain", text: formatPrecip(mm, rainUnit) };
}

export function ribbonBand(entry) {
  const rate = hourlyRate(entry);
  if (rate == null) return "unknown";
  if (rate < 0.05) return "none";
  if (entry.condition === "snow") return "snow";
  if (entry.condition === "mixed") return "mixed";
  if (rate >= HEAVY_RAIN_MIN) return "heavy";
  if (rate > LIGHT_RAIN_MAX) return "moderate";
  return "light";
}

export function ribbonBandColor(band) {
  switch (band) {
    case "light": return "#8CD3FF";
    case "moderate": return "#4E9BFF";
    case "heavy": return "#B794FF";
    case "snow": return "#FFFFFF";
    case "mixed": return "#D3D8FF";
    default: return "transparent";
  }
}

export function ribbonLevel(rate) {
  if (rate < 0.05) return 0;
  return Math.sqrt(Math.min(rate, 6.0) / 6.0);
}

export function ribbonDryMarks(bands, keepClear = null, every = 5) {
  const allDry = bands.length > 0 && bands.every((b) => b === "none");
  const dry = bands.map((b, idx) => b === "none" && idx !== keepClear);
  const out = [];
  let i = 0;
  while (i < dry.length) {
    if (!dry[i]) {
      i += 1;
      continue;
    }
    let j = i;
    while (j + 1 < dry.length && dry[j + 1]) j += 1;
    const len = j - i + 1;
    if (len >= 2 || (allDry && keepClear == null)) {
      const chunks = Math.ceil(len / every);
      const size = len / chunks;
      for (let c = 0; c < chunks; c++) {
        out.push(i + size * (c + 0.5) - 0.5);
      }
    }
    i = j + 1;
  }
  return out;
}

export function ribbonSpell(entries, timeZone, rainUnit = "millimetres") {
  const wet = entries.filter((h) => (h.precipMM ?? 0) >= 0.05);
  if (wet.length === 0) {
    if (!entries.every((h) => h.precipMM != null)) return MISSING;
    return "Dry";
  }
  const first = wet[0];
  const last = wet[wet.length - 1];
  const total = wet.reduce((s, h) => s + (h.precipMM ?? 0), 0);
  const peak = Math.max(0, ...wet.map((h) => hourlyRate(h) ?? 0));
  const snow = wet.every((h) => h.condition === "snow");
  let kind = "light";
  if (snow) kind = "snow";
  else if (peak >= HEAVY_RAIN_MIN) kind = "heavy at times";
  else if (peak > LIGHT_RAIN_MAX) kind = "moderate at times";
  return `${formatHour(first.time, timeZone)} to ${formatHour(last.time, timeZone)} · about ${formatPrecip(total, rainUnit)}, ${kind}`;
}

// MARK: Consensus strength (Agreement)

function tenth(x) {
  return Math.round(x * 10) / 10;
}

function isWithin2C(temp, published) {
  return Math.round(Math.abs(temp - published) * 1_000_000) / 1_000_000 <= 2.0;
}

export function shortSourceName(label) {
  const idx = label.indexOf(" (");
  return idx >= 0 ? label.slice(0, idx).trim() : label;
}

export function agreementTier(percent) {
  if (percent >= 75) return "High";
  if (percent >= 50) return "Medium";
  return "Low";
}

function buildAgreementModels(valuesById, published, sources) {
  const order = new Map(sources.map((s, i) => [s.id, i]));
  const labelMap = new Map(sources.map((s) => [s.id, shortSourceName(s.label)]));
  return Object.keys(valuesById)
    .sort((a, b) => (order.get(a) ?? 9999) - (order.get(b) ?? 9999) || a.localeCompare(b))
    .map((id) => {
      const v = valuesById[id];
      const within = v?.temp != null && published != null ? isWithin2C(v.temp, published) : null;
      return {
        id,
        label: labelMap.get(id) ?? id,
        temp: v?.temp ?? null,
        precipMM: v?.precipMM ?? null,
        within,
      };
    });
}

export function agreementForHour(entry, timeZone, sources) {
  if (entry.agreement == null) return null;
  const published = entry.temp != null ? tenth(entry.temp) : null;
  const wd = new Intl.DateTimeFormat("en-US", { timeZone, weekday: "short", hour: "numeric" }).format(entry.time);
  const title =
    entry.hours > 1
      ? `${wd} to ${formatHour(new Date(entry.time.getTime() + entry.hours * 3600_000), timeZone)}`
      : wd;
  const models = buildAgreementModels(entry.bySource, published, sources);
  return {
    title,
    percent: capPercent(entry.agreement),
    published,
    publishedPrecipMM: entry.precipMM,
    models,
  };
}

export function agreementForPart(part, timeZone, sources) {
  if (!part.hours.length) return null;
  const temps = part.hours.map((h) => h.temp).filter((v) => v != null);
  const published = temps.length ? tenth(temps.reduce((a, b) => a + b, 0) / temps.length) : null;
  const allIds = new Set();
  for (const h of part.hours) {
    for (const id of Object.keys(h.bySource)) allIds.add(id);
  }
  const merged = {};
  for (const id of allIds) {
    const vals = part.hours.map((h) => h.bySource[id]).filter(Boolean);
    if (vals.length !== part.hours.length) continue;
    const t = vals.map((v) => v.temp).filter((v) => v != null);
    const p = vals.map((v) => v.precipMM).filter((v) => v != null);
    merged[id] = {
      temp: t.length === part.hours.length ? tenth(t.reduce((a, b) => a + b, 0) / t.length) : null,
      precipMM: p.length === part.hours.length ? tenth(p.reduce((a, b) => a + b, 0)) : null,
    };
  }
  const models = buildAgreementModels(merged, published, sources);
  const validTemps = models.map((m) => m.temp).filter((v) => v != null);
  if (published == null || validTemps.length < 3) return null;
  const near = validTemps.filter((t) => isWithin2C(t, published)).length;
  const percent = capPercent(Math.floor((100 * near) / validTemps.length + 0.5));
  const rain = part.hours.map((h) => h.precipMM).filter((v) => v != null);
  const first = part.hours[0];
  const last = part.hours[part.hours.length - 1];
  const range = `${formatHour(first.time, timeZone)} to ${formatHour(new Date(last.time.getTime() + 3600_000), timeZone)}`;
  return {
    title: `${part.name}, ${range}`,
    percent,
    published,
    publishedPrecipMM: rain.length === part.hours.length ? tenth(rain.reduce((a, b) => a + b, 0)) : null,
    models,
  };
}

export function agreementVerdictLine(detail, tempUnit = "celsius") {
  const tier = agreementTier(detail.percent);
  const verdict =
    tier === "High"
      ? "Sources agree closely."
      : tier === "Medium"
        ? "Sources agree in part, so some change is possible."
        : "Sources disagree, so expect changes.";
  const counted = detail.models.filter((m) => m.temp != null).length;
  const within = detail.models.filter((m) => m.within === true).length;
  if (counted < 3) return verdict;
  return `${within} of ${counted} sources within ${certaintyBand(tempUnit)} of our number. ${verdict}`;
}

// MARK: Day row precipitation and Certainty copy

/** Snow depth in cm for a day or hour: the published depth, which allows for melting, or in
 *  older files the snow water at 10 to 1. */
export function snowDepthCM(item, share = 1) {
  return item.snowCM ?? item.precipMM * share;
}

export function dayAmount(day, rainUnit = "millimetres") {
  const mm = day.precipMM;
  if (mm == null) return { kind: "unknown", text: MISSING, snowText: null };
  if (mm === 0) return { kind: "dry", text: "Dry", snowText: null };
  if (day.condition === "snow") {
    return { kind: "snow", text: formatSnowDepth(snowDepthCM(day), rainUnit), snowText: null };
  }
  if (day.condition === "mixed" && day.snowShare != null && day.snowShare >= 0 && day.snowShare <= 1) {
    const snowCM = snowDepthCM(day, day.snowShare);
    const rainMM = Math.max(0, mm - snowCM);
    return {
      kind: "mixed",
      text: formatRowPrecip(rainMM, rainUnit),
      snowText: formatSnowDepth(snowCM, rainUnit),
    };
  }
  if (day.condition === "mixed") {
    return { kind: "mixed", text: formatRowPrecip(mm, rainUnit), snowText: null };
  }
  return { kind: "rain", text: formatRowPrecip(mm, rainUnit), snowText: null };
}

/** 14-day row inline amount rule: shown only when rain >= 1 mm or snow >= 1 cm. */
export function dayRowAmountLabel(day, rainUnit = "millimetres") {
  if (!day || typeof day.precipMM !== "number" || !Number.isFinite(day.precipMM) || day.precipMM <= 0) {
    return null;
  }
  const mm = day.precipMM;
  if (day.condition === "snow") {
    // 1 mm water equivalent = 1 cm snow depth (10:1 ratio used across Cedar Sky).
    const snowCM = snowDepthCM(day);
    return snowCM < 1 ? null : formatSnowDepth(snowCM, rainUnit);
  }
  if (day.condition === "mixed" && day.snowShare != null && day.snowShare >= 0 && day.snowShare <= 1) {
    const snowCM = snowDepthCM(day, day.snowShare);
    const rainMM = Math.max(0, mm - snowCM);
    const parts = [];
    if (rainMM >= 1) parts.push(formatRowPrecip(rainMM, rainUnit));
    if (snowCM >= 1) parts.push(formatSnowDepth(snowCM, rainUnit));
    return parts.length ? parts.join(" · ") : null;
  }
  if (mm < 1) return null;
  return formatRowPrecip(mm, rainUnit);
}

export function filledDots(certainty) {
  if (certainty == null) return 0;
  return Math.min(10, Math.max(0, Math.round(certainty / 10)));
}

export function lastScoredDay(forecast) {
  if (forecast.place.consensusOnly) return null;
  if (!forecast.days.some((d) => !d.highScored)) return null;
  const scored = forecast.days.filter((d) => d.highScored).map((d) => d.day);
  return scored.length ? Math.max(...scored) : null;
}

export function hoursForDay(localDate, strip, timeZone, now) {
  const list = now ? upcomingHours(strip, now) : strip;
  return list.filter((h) => localDateOf(h.time, timeZone)?.raw === localDate.raw);
}

export function dayConsensusHeading(day, noStation) {
  const weighted = day.weights.filter((w) => w.weight > 0);
  const models = weighted.filter((w) => w.id !== "normal").length;
  const withNormal = weighted.some((w) => w.id === "normal");
  if (noStation || !day.highScored) {
    return (models === 1 ? "How 1 model was used" : `How ${models} models were combined`).toUpperCase();
  }
  if (models === 1 && !withNormal) return "HOW 1 SOURCE REACHED CONSENSUS";
  if (models === 1 && withNormal) return "HOW 1 SOURCE AND THE NORMAL REACHED CONSENSUS";
  if (withNormal) return `HOW ${models} SOURCES AND THE NORMAL REACHED CONSENSUS`;
  return `HOW ${models} SOURCES REACHED CONSENSUS`;
}

function normalComparePart(value, normal, tempUnit) {
  if (value == null || normal == null) return null;
  const tenths = (c) => roundHalfAway(convertTemp(c, tempUnit) * 10);
  const diff = tenths(value) - tenths(normal);
  if (Math.abs(diff) < 5) return "near normal";
  const amount = `${(Math.abs(diff) / 10).toFixed(1)}°`;
  return diff > 0 ? `${amount} above normal` : `${amount} below normal`;
}

export function normalCompareLine(day, tempUnit = "celsius") {
  if (!day.normal) return null;
  const high = normalComparePart(day.high, day.normal.high, tempUnit);
  const low = normalComparePart(day.low, day.normal.low, tempUnit);
  if (!high || !low) return null;
  return `High ${high} · low ${low}`;
}

// MARK: Alerts (safety rules from EcccAlerts.swift)

// The apps' and the backend's limits (EcccAlerts.swift; citypage.py FUTURE_SKEW_S and ALERTS_FILE_MAX_AGE_MIN).
const FUTURE_SKEW_MS = 5 * 60_000;
const FILE_MAX_AGE_MS = 120 * 60_000;

export function safeEcccUrl(text) {
  if (typeof text !== "string" || !text || text.length > 2048) return null;
  try {
    const u = new URL(text);
    if (u.protocol !== "https:") return null;
    if (u.username || u.password) return null;
    if (u.port && u.port !== "443") return null;
    const host = u.hostname.toLowerCase();
    if (host === "weather.gc.ca" || host.endsWith(".weather.gc.ca")) return u.toString();
    return null;
  } catch {
    return null;
  }
}

export function activeAlerts(alerts, now) {
  if (!alerts) return [];
  return alerts.events.filter((e) => {
    if (!e.description?.trim()) return false;
    if (e.type?.trim().toLowerCase() === "ended") return false;
    if (e.expiresAt && e.expiresAt <= now) return false;
    return true;
  });
}

export function isAlertCheckGood(alerts, now) {
  if (!alerts) return false;
  if (!alerts.checkVerified || alerts.checkProblem != null || alerts.fileStale || alerts.unreadableEvents > 0) return false;
  if (alerts.staleAfterMinutes <= 0 || !alerts.checkedAt || !alerts.fileSentAt) return false;
  const checkAge = now.getTime() - alerts.checkedAt.getTime();
  if (checkAge > alerts.staleAfterMinutes * 60_000 || checkAge < -FUTURE_SKEW_MS) return false;
  const fileAge = now.getTime() - alerts.fileSentAt.getTime();
  if (fileAge > FILE_MAX_AGE_MS || fileAge < -FUTURE_SKEW_MS) return false;
  return true;
}

export function alertLevelStyle(colour) {
  const c = colour?.trim().toLowerCase();
  if (c === "yellow") return { fill: "#F5C542", accent: "#F5C542", text: "#1A1A1A" };
  if (c === "orange") return { fill: "#F08A3C", accent: "#F08A3C", text: "#1A1A1A" };
  if (c === "red") return { fill: "#B3261E", accent: "#FF6259", text: "#FFFFFF" };
  return { fill: "#3D4F6B", accent: "#C9D6EA", text: "#FFFFFF" };
}

export function formatAlertTime(date, now, timeZone) {
  const dLocal = localDateOf(date, timeZone);
  const nLocal = localDateOf(now, timeZone);
  if (dLocal && nLocal && dLocal.raw === nLocal.raw) {
    return formatClock(date, timeZone);
  }
  return new Intl.DateTimeFormat("en-US", {
    timeZone: timeZone || "UTC",
    weekday: "short",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

export function alertNotCheckedTitle(alerts, now, timeZone) {
  const recentClock =
    alerts.staleAfterMinutes > 0 &&
    alerts.checkedAt &&
    now.getTime() - alerts.checkedAt.getTime() <= alerts.staleAfterMinutes * 60_000 &&
    now.getTime() - alerts.checkedAt.getTime() >= -FUTURE_SKEW_MS;
  if (recentClock && (!alerts.checkVerified || alerts.unreadableEvents > 0)) {
    return "Alerts check incomplete";
  }
  if (!alerts.checkedAt) return "Alerts not checked yet";
  const checkAge = now.getTime() - alerts.checkedAt.getTime();
  if (alerts.staleAfterMinutes <= 0 || checkAge < -FUTURE_SKEW_MS) return "Alerts check incomplete";
  if (checkAge <= alerts.staleAfterMinutes * 60_000) {
    if (alerts.fileSentAt && now.getTime() - alerts.fileSentAt.getTime() > FILE_MAX_AGE_MS) {
      return `Alerts not checked since ${formatAlertTime(alerts.fileSentAt, now, timeZone)}`;
    }
    return "Alerts check incomplete";
  }
  return `Alerts not checked since ${formatAlertTime(alerts.checkedAt, now, timeZone)}`;
}

// MARK: Fog helpers (mirrors FogForecast.swift)

const SLOT_PART_NAMES = ["night", "morning", "afternoon", "evening"];
const FOG_MAX_AGE_MS = 24 * 3600_000;

export function fogIsCurrent(fog, now) {
  if (!fog || !fog.issuedAt) return false;
  return now.getTime() - fog.issuedAt.getTime() <= FOG_MAX_AGE_MS;
}

export function fogMentionsForSlot(fog, localDate, slot, now) {
  if (!fog || !localDate || !fogIsCurrent(fog, now)) return [];
  const partName = SLOT_PART_NAMES[slot] ?? "evening";
  return fog.mentions.filter((m) => {
    if (m.to && m.to <= now) return false;
    return m.parts.some((p) => p.date.raw === localDate.raw && p.part === partName);
  });
}

export function fogMentionsForDate(fog, localDate, now) {
  if (!fog || !localDate || !fogIsCurrent(fog, now)) return [];
  return fog.mentions.filter((m) => {
    if (m.to && m.to <= now) return false;
    return m.date?.raw === localDate.raw;
  });
}

export function fogActiveAlerts(fog, now) {
  if (!fog || !fogIsCurrent(fog, now)) return [];
  return fog.alerts.filter((a) => {
    if (!a.description?.trim()) return false;
    return !a.expiresAt || a.expiresAt > now;
  });
}

export function fogShortLabel(mentions) {
  if (mentions.length > 0 && mentions.every((m) => m.kind?.toLowerCase() === "mist")) return "Mist";
  return "Fog";
}

export const FOG_HINT_EXPLAINER =
  "When the station reads like this, fog was there about 3 times in 4 in our tests at Terrace airport. It misses about half of fog, so no tag does not mean no fog.";

export function formatTempDiff(deltaC, tempUnit = "celsius") {
  if (typeof deltaC !== "number" || !Number.isFinite(deltaC)) return MISSING;
  const scaled = tempUnit === "fahrenheit" ? deltaC * 1.8 : deltaC;
  const tenths = roundHalfAway(Math.abs(scaled) * 10) / 10;
  const val = tenths === 0 ? 0 : tenths;
  const symbol = tempUnit === "fahrenheit" ? "°F" : "°C";
  return `${val.toFixed(1)}${NBSP}${symbol}`;
}

export function fogHintReadingLine(hint, units) {
  const tempUnit = units?.temperature ?? "celsius";
  const windUnit = units?.wind ?? "kilometresPerHour";
  const base = `Humidity ${formatPercent(hint.humidity)}, air and dew point ${formatTempDiff(hint.spreadC, tempUnit)} apart, wind ${formatWind(hint.windKMH, windUnit)}.`;
  return hint.whileFalling ? `${base} Rain or snow can also cut visibility.` : base;
}

export function footerMiddle(modelCount) {
  if (modelCount === 0) return " · via ";
  if (modelCount === 1) return " · 1 model via ";
  return ` · ${modelCount} models via `;
}

export function sourceDisplayName(id, sources, placeName = "") {
  switch (id) {
    case "gem_seamless": return "Env. Canada";
    case "ecmwf_ifs": return "ECMWF";
    case "ecmwf_aifs025_single": return "ECMWF AI";
    case "gfs_seamless": return "NOAA GFS";
    case "icon_seamless": return "DWD ICON";
    case "ukmo_seamless": return "UK Met Office";
    case "jma_seamless": return "Japan JMA";
    case "cma_grapes_global": return "China CMA";
    case "meteofrance_seamless": return "Météo-France";
    case "normal": return `${placeName} normal (1991 to 2020)`.trim();
    default: {
      const found = sources?.find((s) => s.id === id);
      return found?.label || id;
    }
  }
}
