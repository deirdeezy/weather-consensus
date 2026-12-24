// The three outlook sections in columns: Hour by hour, Next 24 hours, 14 days.
// Each column reads top to bottom (sky, temperature, chance, rain and snow) and
// ends in a fill whose height follows the amount: white for snow, blue for rain.

import { conditionIconSvg, uiIcon } from "../icons/weather-icons.js";
import { isNight } from "./astronomy.js";
import {
  MISSING, NBSP, roundHalfAway, formatShortTemp, formatPercent, formatHour, formatWeekday, formatDayMonth,
  formatPrecip, formatSnowDepth,
} from "./format.js";

export const FILL_HEIGHT = 74;
/** Water (mm, or cm of snow at 10 to 1) that fills a column to the top. */
export const FILL_TOP = { hour: 6, day: 60 };
const TRACE = 0.05;
const RAIN = "#4C9BF5";
const SNOW = "#F4F8FF";

/** Share of the water that falls as snow. Without a published share: the word, then the
 *  same temperature rule the backend uses (0 °C or colder snow, 2 °C or warmer rain). */
export function snowShareOf({ snowShare = null, condition = null, temp = null }) {
  if (snowShare != null && snowShare >= 0 && snowShare <= 1) return snowShare;
  if (condition === "snow") return 1;
  if (condition === "rain") return 0;
  if (condition === "mixed") return 0.5;
  if (temp == null) return null;
  return temp <= 0 ? 1 : temp >= 2 ? 0 : 0.5;
}

/** {rainMM, snowMM}: both in millimetres of water. With a published snow depth (cm, 10 to 1,
 *  less melting), that is the snow and the rest is rain. */
export function splitWater(mm, share, snowCM = null) {
  if (mm == null || !Number.isFinite(mm)) return { rainMM: 0, snowMM: 0 };
  const cut = (v) => (v < TRACE ? 0 : v);
  if (snowCM != null) {
    // On a snow hour or day a little melting is not worth calling rain.
    const rain = mm - snowCM;
    return { rainMM: share >= 0.8 && rain < 0.15 * mm ? 0 : cut(rain), snowMM: cut(snowCM) };
  }
  if (share == null) return { rainMM: 0, snowMM: 0 };
  return { rainMM: cut(mm * (1 - share)), snowMM: cut(mm * share) };
}

/** Square root, so light snow still shows and a storm still stands out. */
export function fillLevel(mm, top) {
  return mm > 0 ? Math.min(1, Math.sqrt(mm / top)) : 0;
}

const tenths = (v) => (roundHalfAway(v * 10) / 10).toFixed(1);

export function rainText(mm, unit = "millimetres") {
  if (unit === "inches") {
    const inches = mm / 25.4;
    return inches < 0.01 ? `<0.01${NBSP}in` : `${inches.toFixed(2)}${NBSP}in`;
  }
  return mm < 10 ? `${tenths(mm)}${NBSP}mm` : `${roundHalfAway(mm)}${NBSP}mm`;
}

export function snowText(waterMM, unit = "millimetres") {
  if (unit === "inches") {
    const inches = waterMM / 2.54;
    return inches < 0.05 ? `<0.1${NBSP}in` : `${tenths(inches)}${NBSP}in`;
  }
  return waterMM < 10 ? `${tenths(waterMM)}${NBSP}cm` : `${roundHalfAway(waterMM)}${NBSP}cm`;
}

/** One smooth surface through the centre of every column. */
function surface(levels, height, ripple) {
  const w = 100;
  const pts = [];
  const steps = 8;
  const n = levels.length;
  const at = (x) => {
    const p = Math.min(Math.max(x - 0.5, 0), n - 1);
    const i = Math.floor(p);
    const j = Math.min(i + 1, n - 1);
    const t = p - i;
    const s = t * t * (3 - 2 * t);
    return levels[i] * (1 - s) + levels[j] * s;
  };
  for (let k = 0; k <= n * steps; k++) {
    const x = k / steps;
    const v = at(x);
    const wave = v > 0.02 ? Math.sin(x * Math.PI * 2) * ripple * Math.min(1, v * 4) : 0;
    pts.push([x * w, height - Math.max(0, Math.min(height, v * height + wave))]);
  }
  return pts;
}

const line = (pts) => pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join("");

/** Rain at the bottom, snow on top of it. */
export function fillSvg(waters, top) {
  const h = FILL_HEIGHT;
  const width = waters.length * 100;
  const total = waters.map((w) => fillLevel(w.rainMM + w.snowMM, top));
  const rain = waters.map((w, i) => (w.rainMM + w.snowMM ? (total[i] * w.rainMM) / (w.rainMM + w.snowMM) : 0));
  const all = surface(total, h - 4, 1.6).map(([x, y]) => [x, y + 4]);
  const low = surface(rain, h - 4, 1.2).map(([x, y]) => [x, y + 4]);
  const close = `L${width} ${h}L0 ${h}Z`;
  return `<svg class="ol-fill" viewBox="0 0 ${width} ${h}" preserveAspectRatio="none" aria-hidden="true">
    <path d="${line(all)}${close}" fill="${SNOW}"/>
    <path d="${line(low)}${close}" fill="${RAIN}"/>
  </svg>`;
}

/** The wave under Next 24 hours: when rain or snow falls and how hard, hour by hour, in one line across the day.
 *  Same numbers as ios/ForecastShared/Screens/PrecipDrift.swift; keep the two in step. `parts`: waters by hour, by column. */
export function driftMarks(parts) {
  return parts.flatMap((hours, i) => hours.map(({ rainMM, snowMM }, j) => {
    const total = rainMM + snowMM;
    const top = fillLevel(total, FILL_TOP.hour);
    return { x: i + (j + 0.5) / hours.length, top, rain: total > 0 ? (top * rainMM) / total : 0 };
  }));
}

/** Slopes for a smooth curve through the hours that never passes above or below them (monotone cubic). */
function slopes(x, y) {
  const steep = x.slice(1).map((v, i) => (y[i + 1] - y[i]) / (v - x[i]));
  return x.map((_, i) => (i > 0 && i < x.length - 1 && steep[i - 1] * steep[i] > 0
    ? (2 * steep[i - 1] * steep[i]) / (steep[i - 1] + steep[i]) : 0));
}

/** Heights at any x, curved between the hours and level past the first and the last. */
export function driftHeights(marks) {
  const xs = marks.map((m) => m.x);
  const topSlopes = slopes(xs, marks.map((m) => m.top));
  const rainSlopes = slopes(xs, marks.map((m) => m.rain));
  return (x) => {
    const first = marks[0];
    const last = marks.at(-1);
    if (!first) return { top: 0, rain: 0 };
    if (x <= first.x) return { top: first.top, rain: first.rain };
    if (x >= last.x) return { top: last.top, rain: last.rain };
    const j = marks.findIndex((m) => m.x >= x);
    const [a, b] = [marks[j - 1], marks[j]];
    const gap = b.x - a.x;
    const t = (x - a.x) / gap;
    const u = 1 - t;
    const curve = (from, to, s) => from * u * u * (1 + 2 * t) + to * t * t * (3 - 2 * t) + gap * (s[j - 1] * u * u * t - s[j] * t * t * u);
    const top = curve(a.top, b.top, topSlopes);
    return { top, rain: Math.min(top, curve(a.rain, b.rain, rainSlopes)) };
  };
}

const DRIFT_HEIGHT = 66;

/** White snow lying on blue rain. Empty when the whole day is dry. */
export function driftSvg(parts) {
  const marks = driftMarks(parts);
  if (marks.every((m) => m.top === 0)) return "";
  const width = parts.length * 100;
  const h = DRIFT_HEIGHT;
  const at = driftHeights(marks);
  const steps = parts.length * 32;
  const points = (key) => Array.from({ length: steps + 1 }, (_, k) => [(k / steps) * width, h - at((k / steps) * parts.length)[key] * (h - 5)]);
  const all = points("top");
  const low = points("rain");
  const close = `L${width} ${h}L0 ${h}Z`;
  const peak = (pts) => Math.min(h - 1, ...pts.map((p) => p[1])).toFixed(1);
  const paint = (id, y, from, to) => `<linearGradient id="${id}" gradientUnits="userSpaceOnUse" x1="0" y1="${y}" x2="0" y2="${h}"><stop stop-color="${from}"/><stop offset="1" stop-color="${to}"/></linearGradient>`;
  const glints = Array.from({ length: width / 5 }, (_, i) => {
    const r = i % 3 ? 0.7 : 1.1;
    return `<circle cx="${(((i * 0.618034) % 1) * width).toFixed(1)}" cy="${(((i * 0.754878) % 1) * h).toFixed(1)}" r="${r}" fill="${i % 2 ? "rgba(127, 163, 220, .55)" : "#FFFFFF"}"/>`;
  }).join("");
  let pen = false;
  const crest = low.map(([x, y]) => {
    if (y > h - 0.5) { pen = false; return ""; }
    const step = `${pen ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`;
    pen = true;
    return step;
  }).join("");
  return `<svg class="ol-drift" viewBox="0 0 ${width} ${h}" preserveAspectRatio="none" aria-hidden="true">
    <defs>${paint("drift-snow", peak(all), "#FFFFFF", "#A9C4EE")}${paint("drift-rain", peak(low), "#5AA9FF", "#1D55B8")}
      <clipPath id="drift-clip"><path d="${line(all)}${close}"/></clipPath></defs>
    <path d="${line(all)}${close}" fill="url(#drift-snow)"/>
    <g clip-path="url(#drift-clip)">${glints}</g>
    <path d="${line(low)}${close}" fill="url(#drift-rain)"/>
    <path d="${crest}" fill="none" stroke="#BFE0FF" stroke-opacity=".9" stroke-width="1.2" vector-effect="non-scaling-stroke"/>
  </svg>`;
}

/** Hours show tenths. Longer spans show whole numbers, and nothing under 1 cm or 1 mm. */
function amounts({ rainMM, snowMM }, unit, whole = false) {
  const rows = [];
  if (whole && unit !== "inches") {
    const least = rainMM + snowMM >= 1 ? 1 : TRACE;
    const text = (v, name) => (v < 1 ? `<1${NBSP}${name}` : `${roundHalfAway(v)}${NBSP}${name}`);
    if (snowMM >= least) rows.push(`<span class="ol-snow">${uiIcon("snowflake", 12)}${text(snowMM, "cm")}</span>`);
    if (rainMM >= least) rows.push(`<span class="ol-rain">${uiIcon("drop", 11)}${text(rainMM, "mm")}</span>`);
    return `<span class="ol-amounts">${rows.join("")}</span>`;
  }
  if (snowMM) rows.push(`<span class="ol-snow">${uiIcon("snowflake", 12)}${snowText(snowMM, unit)}</span>`);
  if (rainMM) rows.push(`<span class="ol-rain">${uiIcon("drop", 11)}${rainText(rainMM, unit)}</span>`);
  return `<span class="ol-amounts">${rows.join("")}</span>`;
}

function chance(percent) {
  return `<span class="ol-chance">${percent == null || percent < 10 ? "" : `${uiIcon("rain-cloud", 14)}${formatPercent(percent)}`}</span>`;
}

function section({ kind, title, info, note, rings, columns, waters, top }) {
  return `<section class="h-section ol-card ol-${kind}" aria-label="${title}">
    <div class="section-header"><h2>${title}</h2>${info}</div>
    <div class="ol-scroll"><div class="ol-track" style="--n:${columns.length}">
      <div class="ol-cols">${columns.join("")}</div>
      ${fillSvg(waters, top)}
      <div class="ol-rings">${waters.map((w) => `<span>${w.ring ?? ""}</span>`).join("")}</div>
    </div></div>
    <p class="ol-note"><span>${note}</span><span class="ol-ring-name">Rings: ${rings}</span></p>
  </section>`;
}

export function renderHours(hours, { place, units, ring = () => "", info = "", note = "" }) {
  if (!hours.length) return "";
  const waters = hours.map((h) => ({ ...splitWater(h.precipMM, snowShareOf(h), h.snowCM), ring: ring(h) }));
  const columns = hours.map((h, i) => `<div class="ol-col">
      <span class="ol-head">${formatHour(h.time, place.timeZone)}</span>
      <span class="ol-icon">${conditionIconSvg(h.condition, { night: isNight(h.time, place), size: 36, cloudPct: h.cloudPct, rate: h.precipMM })}</span>
      <span class="ol-temp">${formatShortTemp(h.temp, units.temperature)}</span>
      <span class="ol-sub">${h.feelsLike == null ? "" : `Feels ${formatShortTemp(h.feelsLike, units.temperature)}`}</span>
      ${chance(h.precipChance)}
      ${amounts(waters[i], units.rain)}
    </div>`);
  return section({ kind: "hours", title: "Hour by hour", rings: "Consensus strength", info, note, columns, waters, top: FILL_TOP.hour });
}

/** A part's snow and rain in words: whole numbers, and nothing under 1 cm or 1 mm beside more. */
export function partAmounts(part, { rainMM, snowMM }, unit) {
  const sum = rainMM + snowMM;
  if (part.total == null || part.total < TRACE || !(sum > 0)) return null;
  const least = sum >= 1 ? 1 : TRACE;
  const rain = unit === "inches" ? formatPrecip(rainMM, unit) : rainMM < 1 ? `<1${NBSP}mm` : `${roundHalfAway(rainMM)}${NBSP}mm`;
  return { snow: snowMM >= least ? formatSnowDepth(snowMM, unit) : null, rain: rainMM >= least ? rain : null };
}

/** Next 24 hours: four parts of the day over one wave. `ring` gives a part's Consensus strength button, or "". */
export function renderParts(parts, { units, ring = () => "", info = "", foot = "" }) {
  if (!parts.length) return "";
  const waters = parts.map((p) => p.hours.map((h) => splitWater(h.precipMM, snowShareOf(h), h.snowCM)));
  const rings = parts.map(ring);
  const columns = parts.map((p, i) => {
    const feels = p.hours.map((h) => h.feelsLike).filter((v) => v != null);
    const water = waters[i].reduce((a, b) => ({ rainMM: a.rainMM + b.rainMM, snowMM: a.snowMM + b.snowMM }), { rainMM: 0, snowMM: 0 });
    const text = partAmounts(p, water, units.rain);
    const amount = text
      ? `${text.snow ? `<span class="ol-snow" role="img" aria-label="${text.snow.replace("<", "&lt;")} of snow">${uiIcon("snowflake", 12)}${text.snow.replace("<", "&lt;")}</span>` : ""}${text.rain ? `<span class="ol-rain" role="img" aria-label="${text.rain.replace("<", "&lt;")} of rain">${uiIcon("drop", 11)}${text.rain.replace("<", "&lt;")}</span>` : ""}`
      : `<span class="ol-dry">${p.total == null ? MISSING : "Dry"}</span>`;
    return `<div class="ol-col" data-slot="${p.slot}">
      <span class="ol-head">${p.name}</span>
      <span class="ol-icon">${conditionIconSvg(p.condition, { night: p.night, size: 38, cloudPct: p.peakCloudPct, rate: p.peakRate })}</span>
      <span class="ol-temp">${formatShortTemp(p.temp, units.temperature)}</span>
      <span class="ol-sub">${feels.length ? `Feels ${formatShortTemp(feels.reduce((a, b) => a + b, 0) / feels.length, units.temperature)}` : ""}</span>
      ${chance(p.chance)}
      <span class="ol-amounts">${amount}</span>
    </div>`;
  });
  return `<section class="h-section next-day-card" aria-label="Next 24 hours">
    <div class="section-header"><h2>Next 24 hours</h2>${info}</div>
    <div class="ol-panel" style="--n:${parts.length}">
      <div class="ol-tints" aria-hidden="true">${parts.map((p) => `<i data-slot="${p.slot}"></i>`).join("")}</div>
      <div class="ol-cols">${columns.join("")}</div>
      ${driftSvg(waters)}
      ${rings.some(Boolean) ? `<div class="ol-rings">${rings.map((r) => `<span>${r}</span>`).join("")}</div>` : ""}
    </div>
    ${foot}
  </section>`;
}

export function renderDays(days, { units, ring = () => "", info = "", note = "", tomorrow = null }) {
  if (!days.length) return "";
  const waters = days.map((d) => {
    const temp = d.high != null && d.low != null ? (d.high + d.low) / 2 : null;
    return { ...splitWater(d.precipMM, snowShareOf({ ...d, temp }), d.snowCM), ring: ring(d) };
  });
  const columns = days.map((d, i) => `<button type="button" class="ol-col" data-action="toggle-day" data-day="${d.day}">
      <span class="ol-head">${d.date.raw === tomorrow ? "Tomorrow" : formatWeekday(d.date)}</span>
      <span class="ol-date">${formatDayMonth(d.date)}</span>
      <span class="ol-icon">${conditionIconSvg(d.condition, { size: 38, sunnyBreaks: d.hasSunnyBreaks })}</span>
      <span class="ol-temp">${formatShortTemp(d.high, units.temperature)}</span>
      <span class="ol-low">${formatShortTemp(d.low, units.temperature) ?? MISSING}</span>
      ${chance(d.precipChance)}
      ${amounts(waters[i], units.rain, true)}
    </button>`);
  return section({ kind: "days", title: "14 days", rings: "Certainty", info, note, columns, waters, top: FILL_TOP.day });
}

/** "Snow until 4 AM, then rain and snow. Heaviest around 4 PM." from the next 24 hours. */
export function hoursSentence(hours, timeZone) {
  const next = hours.slice(0, 24);
  const wet = (h) => ["snow", "rain", "mixed"].includes(h.condition) && (h.precipMM ?? 0) >= 0.1;
  const words = { snow: "snow", rain: "rain", mixed: "rain and snow" };
  if (!next.length) return "";
  const kind = (h) => (wet(h) ? h.condition : "dry");
  const runs = [];
  for (const h of next) {
    if (!runs.length || runs.at(-1).kind !== kind(h)) runs.push({ kind: kind(h), from: h });
  }
  if (runs.length === 1 && runs[0].kind === "dry") return "No rain or snow in the next 24 hours.";
  const say = (r) => (r.kind === "dry" ? "dry" : words[r.kind]);
  const cap = (s) => s[0].toUpperCase() + s.slice(1);
  const clock = (h) => formatHour(h.time, timeZone);
  const first = runs[1]
    ? `${cap(say(runs[0]))} until ${clock(runs[1].from)}, then ${say(runs[1])}.`
    : `${cap(say(runs[0]))} for the next 24 hours.`;
  const peak = next.reduce((a, b) => ((b.precipMM ?? 0) > (a.precipMM ?? 0) ? b : a));
  return (peak.precipMM ?? 0) >= 1 ? `${first} Heaviest around ${clock(peak)}.` : first;
}
