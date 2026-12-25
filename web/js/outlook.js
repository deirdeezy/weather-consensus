// The three outlook sections in columns: Next 24 hours, Hour by hour, 14 days.
// Each column reads top to bottom (sky, temperature, chance, rain and snow) over one
// wave whose height follows the amount: white for snow, blue for rain.

import { conditionIconSvg, uiIcon } from "../icons/weather-icons.js";
import { isNight } from "./astronomy.js";
import {
  MISSING, NBSP, roundHalfAway, formatShortTemp, formatPercent, formatHour, formatWeekday, formatDayMonth,
  formatPrecip, formatSnowDepth, hourlyRate, localHourOf,
} from "./format.js";

/** Water (mm, or cm of snow at 10 to 1) that fills the wave to the top. */
export const FILL_TOP = { hour: 6, day: 60 };
const TRACE = 0.05;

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

const line = (pts) => pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join("");

/** The wave: when rain or snow falls and how hard, in one line across every column.
 *  Same numbers as ios/ForecastShared/Screens/PrecipDrift.swift; keep the two in step. `parts`: waters by column (four parts of the day hold their hours, an hour or a day holds itself). */
export function driftMarks(parts, full = FILL_TOP.hour) {
  return parts.flatMap((hours, i) => hours.map(({ rainMM, snowMM }, j) => {
    const total = rainMM + snowMM;
    const top = fillLevel(total, full);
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

/** White snow lying on blue rain. Empty when it is dry throughout. `id` keeps two waves on a page apart. */
export function driftSvg(parts, { id = "drift", full = FILL_TOP.hour } = {}) {
  const marks = driftMarks(parts, full);
  if (marks.every((m) => m.top === 0)) return "";
  const width = parts.length * 100;
  const h = DRIFT_HEIGHT;
  const at = driftHeights(marks);
  const steps = parts.length * (parts.length > 4 ? 12 : 32);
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
    <defs>${paint(`${id}-snow`, peak(all), "#FFFFFF", "#A9C4EE")}${paint(`${id}-rain`, peak(low), "#5AA9FF", "#1D55B8")}
      <clipPath id="${id}-clip"><path d="${line(all)}${close}"/></clipPath></defs>
    <path d="${line(all)}${close}" fill="url(#${id}-snow)"/>
    <g clip-path="url(#${id}-clip)">${glints}</g>
    <path d="${line(low)}${close}" fill="url(#${id}-rain)"/>
    <path d="${crest}" fill="none" stroke="#BFE0FF" stroke-opacity=".9" stroke-width="1.2" vector-effect="non-scaling-stroke"/>
  </svg>`;
}

const safe = (text) => text.replace("<", "&lt;");

/** The snow and rain lines of a column, "Dry", or a dash when the amount is unknown. */
function amountLines(text, total) {
  const one = (kind, icon, value) => (value ? `<span class="ol-${kind}" role="img" aria-label="${safe(value)} of ${kind}">${icon}${safe(value)}</span>` : "");
  const lines = text ? one("snow", uiIcon("snowflake", 12), text.snow) + one("rain", uiIcon("drop", 11), text.rain) : "";
  return `<span class="ol-amounts">${lines || `<span class="ol-dry">${total == null ? MISSING : "Dry"}</span>`}</span>`;
}

function chance(percent) {
  return `<span class="ol-chance">${percent == null || percent < 10 ? "" : `${uiIcon("rain-cloud", 14)}${formatPercent(percent)}`}</span>`;
}

/** Columns that scroll sideways where they do not fit, over one wave. */
function section({ kind, title, header, columns, waters, full, rings = true, foot = "" }) {
  const wave = driftSvg(waters.map((w) => [w]), { id: kind, full });
  return `<section class="h-section ol-card ol-${kind}${wave ? "" : " is-dry"}${rings ? "" : " no-rings"}" aria-label="${title}">
    ${header}
    <div class="ol-scroll"><div class="ol-track" style="--n:${columns.length}">
      <div class="ol-cols">${columns.join("")}</div>
      ${wave}
    </div></div>
    ${foot}
  </section>`;
}

/** An hour's snow and rain in tenths. Null when dry or unknown. */
export function hourAmounts({ rainMM, snowMM }, unit) {
  if (!(rainMM + snowMM > 0)) return null;
  return { snow: snowMM > 0 ? snowText(snowMM, unit) : null, rain: rainMM > 0 ? rainText(rainMM, unit) : null };
}

/** The part of the day an hour is in: 0 night, 1 morning, 2 afternoon, 3 evening. */
const slotOf = (time, timeZone) => Math.floor((localHourOf(time, timeZone) ?? 0) / 6);

/** Hour by hour. `ring` gives an hour's Consensus strength button, or "". */
export function renderHours(hours, { place, units, ring = () => "", info = "" }) {
  if (!hours.length) return "";
  const waters = hours.map((h) => splitWater(h.precipMM, snowShareOf(h), h.snowCM));
  const rings = hours.map(ring);
  const columns = hours.map((h, i) => `<div class="ol-col" data-slot="${slotOf(h.time, place.timeZone)}">
      <span class="ol-head">${formatHour(h.time, place.timeZone)}</span>
      <span class="ol-icon">${conditionIconSvg(h.condition, { night: isNight(h.time, place), size: 36, cloudPct: h.cloudPct, rate: hourlyRate(h) })}</span>
      <span class="ol-temp">${formatShortTemp(h.temp, units.temperature)}</span>
      <span class="ol-sub">${h.feelsLike == null ? "" : `Feels ${formatShortTemp(h.feelsLike, units.temperature)}`}</span>
      ${chance(h.precipChance)}
      ${amountLines(hourAmounts(waters[i], units.rain), h.precipMM)}
      <span class="ol-gap"></span>
      ${rings.some(Boolean) ? `<span class="ol-ring">${rings[i]}</span>` : ""}
    </div>`);
  // The wave shows how hard, so a 3-hour block counts as its hourly rate.
  const rates = waters.map((w, i) => ({ rainMM: w.rainMM / Math.max(hours[i].hours ?? 1, 1), snowMM: w.snowMM / Math.max(hours[i].hours ?? 1, 1) }));
  return section({
    kind: "hours", title: "Hour by hour", columns, waters: rates, full: FILL_TOP.hour, rings: rings.some(Boolean),
    header: `<div class="section-header"><h2>Hour by hour</h2>${info}</div>`,
  });
}

/** A part's snow and rain in words: whole numbers, and nothing under 1 cm or 1 mm beside more. */
export function partAmounts(part, { rainMM, snowMM }, unit) {
  const sum = rainMM + snowMM;
  if (part.total == null || part.total < TRACE || !(sum > 0)) return null;
  const least = Math.max(rainMM, snowMM) >= 1 ? 1 : TRACE; // half a millimetre of each is not dry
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
    return `<div class="ol-col" data-slot="${p.slot}">
      <span class="ol-head">${p.name}</span>
      <span class="ol-icon">${conditionIconSvg(p.condition, { night: p.night, size: 38, cloudPct: p.peakCloudPct, rate: p.peakRate })}</span>
      <span class="ol-temp">${formatShortTemp(p.temp, units.temperature)}</span>
      <span class="ol-sub">${feels.length ? `Feels ${formatShortTemp(feels.reduce((a, b) => a + b, 0) / feels.length, units.temperature)}` : ""}</span>
      ${chance(p.chance)}
      ${amountLines(text, p.total)}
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

/** A day's water: the published split, or the word, or the temperature. */
export function dayWater(day) {
  const temp = day.high != null && day.low != null ? (day.high + day.low) / 2 : null;
  return splitWater(day.precipMM, snowShareOf({ ...day, temp }), day.snowCM);
}

/** 14 days. A tap opens the day's `panel` under the columns. `ring` and `label` give a day's Certainty and its spoken words. */
export function renderDays(days, { units, ring = () => "", label = () => "", fog = () => "", header = "", icon = () => ({}), tomorrow = null, open = null, panel = "" }) {
  const waters = days.map(dayWater);
  const columns = days.map((d, i) => {
    const leads = d.date.raw === tomorrow;
    const isOpen = d.day !== 0 && d.day === open;
    const empty = d.day === 0 && !d.condition && d.high == null && d.low == null && d.precipMM == null;
    const mist = fog(d);
    const text = partAmounts({ total: d.precipMM }, waters[i], units.rain);
    const spoken = text ? [text.snow && `${text.snow} of snow`, text.rain && `${text.rain} of rain`].filter(Boolean).join(", ")
      : d.precipMM == null ? "amount unknown" : "dry";
    // The issue-date day (day 0) has no panel to open.
    const [tag, attrs] = d.day === 0 ? ["div", 'role="group"']
      : ["button", `type="button" data-action="toggle-day" data-day="${d.day}" aria-expanded="${isOpen}"`];
    return `<${tag} class="ol-col${leads ? " is-tomorrow" : ""}${isOpen ? " is-open" : ""}" ${attrs} aria-label="${label(d, leads, spoken)}">
      <span class="ol-head">${leads ? "Tomorrow" : formatWeekday(d.date)}</span>
      <span class="ol-date">${formatDayMonth(d.date)}</span>
      <span class="ol-icon">${conditionIconSvg(d.condition, { size: 38, sunnyBreaks: d.hasSunnyBreaks, ...icon(d) })}${mist ? `<i class="ol-fog" title="${mist}">${uiIcon("fog", 11)}</i>` : ""}</span>
      <span class="ol-temp">${formatShortTemp(d.high, units.temperature)}</span>
      <span class="ol-low">${formatShortTemp(d.low, units.temperature)}</span>
      ${empty ? '<span class="ol-none">Not available yet</span>' : `${chance(d.precipChance)}
      ${amountLines(text, d.precipMM)}`}
      <span class="ol-gap"></span>
      <span class="ol-ring">${ring(d)}</span>
    </${tag}>`;
  });
  return section({ kind: "days", title: "14-day forecast", header, columns, waters, full: FILL_TOP.day, foot: panel });
}
