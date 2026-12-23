// The readings under the hero: four instruments, and a panel with the sun's path and the moon.
// Mirrors ReadingsPanel.swift. Every number comes from the file; a forecast wind always says so.

import { solarTimes, sunProgress, moonPhase } from "./astronomy.js";
import {
  MISSING, compassPoint, currentHourEntry, formatClock, formatPrecip, formatPressure, formatShortTemp, formatSnowDepth,
  formatSinceTime, formatWindNumber, localHourOf, nowWindNote, windWhole,
} from "./format.js";
import { localDateOf } from "./decode.js";
import { esc } from "./render.js";

const UNIT = "#C9D6EA";
const FACE = "rgba(12,24,56,.65)";

/** "0.8 mm" to its number and unit. */
function split(text) {
  const [number, unit = ""] = text.split(/[\s\u00A0]+/);
  return { number, unit };
}

const label = (text, y, size, weight = 700, fill = "#FFFFFF") =>
  `<text x="40" y="${y}" text-anchor="middle" font-size="${size}" font-weight="${weight}" fill="${fill}">${esc(text)}</text>`;
const dial = (inner) => `<svg class="instrument-dial" viewBox="0 0 80 80" aria-hidden="true">${inner}</svg>`;

/** New snow, for when snow alone fell. */
const snowText = (cm, rainUnit) => (cm === 0 ? `0\u00A0${rainUnit === "inches" ? "in" : "cm"}` : formatSnowDepth(cm, rainUnit));

/** How full the rain glass is: 10 mm or more in the hour fills it. */
export function waterLevel(mm) {
  return mm > 0 ? Math.min(1, Math.sqrt(mm / 10)) : 0;
}

/** The dial's share for a pressure, 98 to 104 kPa as on the old dial. */
export function pressureShare(kPa) {
  return Math.min(1, Math.max(0, (kPa - 98) / 6));
}

/** "4.8 mm today", or "0.2 mm since 11 PM" in the evening once the station's day has just restarted. */
export function rainFact(obs, now, timeZone, rainUnit) {
  if (obs.precipSoFarMM == null || !obs.soFarSince) return null;
  const amount = obs.snowSoFarCM != null ? snowText(obs.snowSoFarCM, rainUnit) : formatPrecip(obs.precipSoFarMM, rainUnit);
  const restarted =
    localDateOf(obs.soFarSince, timeZone)?.raw === localDateOf(now, timeZone)?.raw && localHourOf(obs.soFarSince, timeZone) >= 12;
  return restarted ? `${amount} since ${formatSinceTime(obs.soFarSince, now, timeZone)}` : `${amount} today`;
}

/** The station's wind, or this hour's forecast wind, always marked as a forecast. */
export function windReading(obs, hour, windUnit) {
  const measured = obs.windKMH != null;
  const kmh = measured ? obs.windKMH : (hour?.windKMH ?? null);
  if (kmh == null) return { value: null, calm: false, to: null, fact: null, forecast: false };
  const whole = windWhole(kmh, windUnit);
  const calm = whole === 0;
  const from = calm ? null : ((measured ? obs.windDirDeg : hour.windDirDeg) ?? null);
  const point = from == null ? null : compassPoint(from);
  const fact = measured
    ? nowWindNote(obs, windUnit)?.replace(/^From /, "") ?? null
    : point ? `Forecast, ${point}` : "Forecast";
  return { value: formatWindNumber(whole, windUnit), calm, to: from == null ? null : (from + 180) % 360, fact, forecast: !measured };
}

/** Flakes above the drift: x, share of the space above it, size. */
const FLAKES = [[19, 0.62, 1.5], [29, 0.24, 1.2], [42, 0.1, 1.5], [54, 0.3, 1.2], [63, 0.58, 1.6]];

/** Snow alone: cm, with a drift and flakes in place of the water. */
function snowDial(cm, rainUnit) {
  const { number, unit } = split(snowText(cm, rainUnit));
  const level = waterLevel(cm);
  const top = 74 - 68 * level;
  const y = (offset) => (top + offset).toFixed(1);
  const back = `M0 ${y(5)}C20 ${y(6)} 34 ${y(-7)} 54 ${y(-7)}S74 ${y(-1)} 80 ${y(1)}`; // two drifts, one behind the other
  const front = `M0 ${y(-2)}C12 ${y(-4)} 26 ${y(3)} 40 ${y(6)}S68 ${y(9)} 80 ${y(5)}`;
  const flakes = FLAKES.map(([x, f, r]) => `<circle cx="${x}" cy="${(7 + (top - 9) * f).toFixed(1)}" r="${r}"/>`).join("");
  const snow = level
    ? `<g clip-path="url(#rain-glass)"><path d="${back}V80H0z" fill="#6E8FCB"/><path d="${front}V80H0z" fill="url(#snow-drift)"/>
      <g fill="none" stroke="url(#snow-crest)" stroke-width="2.6"><path d="${back}"/><path d="${front}"/></g>
      ${level < 0.9 ? `<g fill="#fff" opacity=".85">${flakes}</g>` : ""}</g>` : "";
  return dial(`<defs><clipPath id="rain-glass"><circle cx="40" cy="40" r="34"/></clipPath>
    <linearGradient id="snow-drift" x2="0" y2="1"><stop stop-color="#9DB8E8"/><stop offset=".45" stop-color="#6485C6"/><stop offset="1" stop-color="#4668B0"/></linearGradient>
    <linearGradient id="snow-crest" gradientUnits="userSpaceOnUse" x1="6" x2="74"><stop stop-color="#fff"/><stop offset=".3" stop-color="#fff" stop-opacity=".12"/><stop offset=".7" stop-color="#fff" stop-opacity=".12"/><stop offset="1" stop-color="#fff"/></linearGradient></defs>
    <circle cx="40" cy="40" r="36.5" fill="${FACE}" stroke="rgba(255,255,255,.24)" stroke-width="2.5"/>${snow}
    <g class="snow-amount">${label(number, unit ? 41 : 46, number.length > 4 ? 17 : 20)}${unit ? label(unit, 54, 11, 600, "#FFFFFF") : ""}</g>`);
}

function rainDial(mm, rainUnit) {
  const { number, unit } = split(formatPrecip(mm, rainUnit));
  const level = waterLevel(mm);
  const top = 74 - 68 * level;
  const water = level
    ? `<path clip-path="url(#rain-glass)" d="M0 ${top.toFixed(1)}q10-5 20 0t20 0t20 0t20 0V80H0z" fill="url(#rain-water)"/>`
    : "";
  return dial(`<defs><clipPath id="rain-glass"><circle cx="40" cy="40" r="34"/></clipPath>
    <linearGradient id="rain-water" x2="0" y2="1"><stop stop-color="#4DA6FF"/><stop offset="1" stop-color="#1B62C9"/></linearGradient></defs>
    <circle cx="40" cy="40" r="36.5" fill="${FACE}" stroke="rgba(255,255,255,.24)" stroke-width="2.5"/>${water}
    ${label(number, unit ? 39 : 46, number.length > 4 ? 17 : 20)}${unit ? label(unit, 52, 11, 600, UNIT) : ""}`);
}

const TICKS = Array.from({ length: 24 }, (_, i) => {
  const main = i % 6 === 0;
  return `<path d="M40 7v${main ? 7 : 3.5}" stroke="rgba(255,255,255,${main ? 0.85 : 0.32})" stroke-width="1.7" transform="rotate(${i * 15} 40 40)"/>`;
}).join("");

function windDial(wind) {
  const { number, unit } = wind.value ? split(wind.value) : { number: MISSING, unit: "" };
  const text = !wind.value ? label(number, 46, 20) : wind.calm ? label("Calm", 45.5, 16) : label(number, 43, 20) + label(unit, 55, 10.5, 600, UNIT);
  const arrow = wind.to == null ? "" : `<path d="M40 3.500l-5 9q5-2.200 10 0z" fill="#5FE3D0" transform="rotate(${Math.round(wind.to)} 40 40)"/>`;
  return dial(`<circle cx="40" cy="40" r="37" fill="${FACE}" stroke="rgba(255,255,255,.2)" stroke-width="1.5"/>${TICKS}${arrow}${text}`);
}

function percentDial(percent) {
  const share = percent == null ? 0 : Math.min(100, Math.max(0, percent)) / 100;
  const fill = share
    ? `<circle cx="40" cy="40" r="35" fill="none" stroke="#8FB8FF" stroke-width="6" stroke-linecap="${share === 1 ? "butt" : "round"}" pathLength="100" stroke-dasharray="${(share * 100).toFixed(1)} 101" transform="rotate(-90 40 40)"/>`
    : "";
  return dial(`<circle cx="40" cy="40" r="35" fill="${FACE}" stroke="rgba(255,255,255,.15)" stroke-width="6"/>${fill}${label(percent == null ? MISSING : `${percent}%`, 46.5, 19)}`);
}

function pressureDial(kPa, tendency, pressureUnit) {
  const { number, unit } = split(formatPressure(kPa, pressureUnit));
  const arc = "M15.3 64.7A35 35 0 1 1 64.7 64.7";
  const share = kPa == null ? 0 : pressureShare(kPa);
  const fill = share
    ? `<path d="${arc}" fill="none" stroke="#C49BFF" stroke-width="6" stroke-linecap="round" pathLength="100" stroke-dasharray="${(share * 100).toFixed(1)} 101"/>`
    : "";
  const arrow = tendency === "falling" ? "M40 61v11M35.500 67.500l4.500 4.500 4.500-4.500"
    : tendency === "rising" ? "M40 72v-11M35.500 65.500l4.500-4.500 4.500 4.500" : null;
  return dial(`<circle cx="40" cy="40" r="38" fill="${FACE}"/><path d="${arc}" fill="none" stroke="rgba(255,255,255,.16)" stroke-width="6" stroke-linecap="round"/>${fill}
    ${label(number, unit ? 43 : 46, 17.5)}${unit ? label(unit, 55, 10.5, 600, UNIT) : ""}
    ${arrow ? `<path d="${arrow}" fill="none" stroke="#C49BFF" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>` : ""}`);
}

/** "7 h 22 min" between sunrise and sunset. */
export function dayLengthText(sun) {
  const minutes = Math.round((sun.sunset.getTime() - sun.sunrise.getTime()) / 60_000);
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

function sunPath(sun, now, timeZone) {
  if (sun.kind !== "normal") {
    return `<div class="sun-all-day">${sun.kind === "alwaysUp" ? "Sun stays up" : "Sun stays down"}</div>`;
  }
  const t = sunProgress(sun, now);
  let where;
  if (t != null) {
    const x = (1 - t) ** 2 * 66 + 2 * t * (1 - t) * 164 + t * t * 262;
    const y = (1 - t) ** 2 * 74 + 2 * t * (1 - t) * -42 + t * t * 74;
    const at = `cx="${x.toFixed(1)}" cy="${y.toFixed(1)}"`;
    where = `<g class="sun-up"><circle ${at} r="15" fill="#FFC247" opacity=".22"/><circle ${at} r="8.5" fill="#FFC247"/></g>`;
  } else {
    const after = now > sun.sunset;
    where = `<g class="${after ? "sun-after-sunset" : "sun-before-sunrise"}"${after ? "" : ' transform="translate(328 0) scale(-1 1)"'}>
      <path d="M270 74.500Q300 75 314 90" fill="none" stroke="rgba(255,255,255,.4)" stroke-width="2" stroke-dasharray=".1 6" stroke-linecap="round"/>
      <circle cx="315" cy="93" r="7" fill="#0C1838" stroke="#FFC247" stroke-width="2.200"/></g>`;
  }
  const text = (s, x, y, size, weight, fill) =>
    `<text x="${x}" y="${y}" text-anchor="middle" font-size="${size}" font-weight="${weight}" fill="${fill}">${esc(s)}</text>`;
  const dim = "#A9B7D3";
  const rise = formatClock(sun.sunrise, timeZone);
  const set = formatClock(sun.sunset, timeZone);
  const length = dayLengthText(sun);
  return `<svg class="sun-path" viewBox="0 0 328 126" role="img" aria-label="Sunrise ${esc(rise)}, sunset ${esc(set)}, ${esc(length)} of daylight">
    <defs><linearGradient id="sun-path-line"><stop stop-color="#FFC247"/><stop offset="1" stop-color="#FF8A5C"/></linearGradient></defs>
    <path d="M10 74H318" stroke="rgba(255,255,255,.25)" stroke-width="1.200"/>
    <path d="M66 74Q164 -42 262 74" fill="none" stroke="url(#sun-path-line)" stroke-width="3.200" stroke-linecap="round" stroke-dasharray=".1 7.500"/>
    <circle cx="66" cy="74" r="5" fill="#FFC247"/><circle cx="262" cy="74" r="5" fill="#FF8A5C"/>${where}
    ${text(length, 164, 50, 14, 700, "#FFFFFF")}${text("of daylight", 164, 66, 12, 500, dim)}
    ${text("Sunrise", 66, 98, 12.5, 500, dim)}${text(rise, 66, 117, 16, 700, "#FFFFFF")}
    ${text("Sunset", 262, 98, 12.5, 500, dim)}${text(set, 262, 117, 16, 700, "#FFFFFF")}</svg>`;
}

/** The moon as it looks tonight: lit on the right while it grows, on the left while it shrinks. */
export function moonDiscSvg(moon) {
  const f = moon.illuminated;
  const waxing = moon.elongation < 180;
  const lit = f < 0.005 ? ""
    : f > 0.995 ? '<circle cx="20" cy="20" r="18"/>'
    : `<path d="M20 2A18 18 0 0 1 20 38A${(18 * Math.abs(1 - 2 * f)).toFixed(2)} 18 0 0 ${f > 0.5 ? 1 : 0} 20 2Z"${waxing ? "" : ' transform="translate(40 0) scale(-1 1)"'}/>`;
  // The painting (backend/scripts/draw_moon.py), faint where the sun does not reach, with a soft edge to the shadow.
  const face = (more) => `<image href="img/moon.webp" x="2" y="2" width="36" height="36" ${more}/>`;
  return `<svg class="moon-disc" viewBox="0 0 40 40" aria-hidden="true">
    <defs><filter id="moon-soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation=".55"/></filter><mask id="moon-lit" maskUnits="userSpaceOnUse" x="0" y="0" width="40" height="40"><g fill="#fff" filter="url(#moon-soft)">${lit.replace('r="18"', 'r="20"')}</g></mask></defs>
    <circle cx="20" cy="20" r="17.900" fill="#121C38"/>${face('opacity=".16"')}
    ${lit ? face('mask="url(#moon-lit)"') : ""}
  </svg>`;
}

const instrument = (title, svg, value, fact) =>
  `<div class="instrument" role="img" aria-label="${esc([title, value, fact].filter(Boolean).join(", "))}">
      ${svg}<span class="instrument-title">${esc(title)}</span>${fact ? `<span class="instrument-fact">${esc(fact)}</span>` : ""}
    </div>`;
const windInstrument = (wind) => instrument("Wind", windDial(wind), wind.calm ? "Calm" : (wind.value ?? MISSING), wind.fact);

/** Rain or mixed in mm; snow alone in cm (owner, 23 Dec 2026). */
const amountInstrument = (title, mm, snowCM, rainUnit, fact) => snowCM != null
  ? instrument(title, snowDial(snowCM, rainUnit), `Snow, ${snowText(snowCM, rainUnit)}`, fact)
  : instrument(title, rainDial(mm, rainUnit), formatPrecip(mm, rainUnit), fact);

/** What the station measured. */
function measuredInstruments(obs, hour, now, tz, units) {
  const humidity = obs.humidity == null ? null : Math.round(obs.humidity);
  const tendency = obs.pressureTendency?.toLowerCase() ?? null;
  const trend = tendency ? tendency.charAt(0).toUpperCase() + tendency.slice(1) : null;
  return [
    amountInstrument("Last hour", obs.precip1hMM, obs.snow1hCM, units.rain, rainFact(obs, now, tz, units.rain)),
    windInstrument(windReading(obs, hour, units.wind)),
    instrument("Humidity", percentDial(humidity), humidity == null ? MISSING : `${humidity}%`, obs.dewPoint == null ? null : `Dew point ${formatShortTemp(obs.dewPoint, units.temperature)}`),
    instrument("Pressure", pressureDial(obs.pressureKPA, tendency, units.pressure), formatPressure(obs.pressureKPA, units.pressure), trend),
  ];
}

/** No station reading: this hour's forecast on the same dials, each one marked as a forecast. */
function forecastInstruments(hour, units) {
  const percent = (v) => (v == null ? MISSING : `${v}%`);
  return [
    amountInstrument("This hour", hour.precipMM, hour.condition === "snow" ? hour.snowCM : null, units.rain, "Forecast"),
    windInstrument(windReading({ windKMH: null }, hour, units.wind)),
    instrument("Rain or snow", percentDial(hour.precipChance), percent(hour.precipChance), "Forecast chance"),
    instrument("Cloud", percentDial(hour.cloudPct), percent(hour.cloudPct), "Forecast"),
  ];
}

export function renderReadingsPanel(forecast, now, units, { dimmed = false } = {}) {
  const tz = forecast.place.timeZone;
  const sun = solarTimes(now, forecast.place.lat, forecast.place.lon, tz);
  const moon = moonPhase(now);
  const hour = currentHourEntry(forecast.hourlyStrip, now);
  const measured = forecast.now != null;
  const instruments = measured ? measuredInstruments(forecast.now, hour, now, tz, units) : hour ? forecastInstruments(hour, units) : [];

  return `<section class="now-readings-strip${dimmed ? " is-dimmed" : ""}" aria-label="${measured ? "Current readings" : "This hour’s forecast"}">
    ${instruments.length ? `<div class="readings-panel instruments">${instruments.join("")}</div>` : ""}
    <div class="readings-panel sky-panel">
      ${sunPath(sun, now, tz)}
      <div class="moon-block" role="img" aria-label="Moon: ${esc(moon.name)}, ${esc(moon.litText)}">
        ${moonDiscSvg(moon)}<span class="instrument-title">${esc(moon.name)}</span><span class="instrument-fact">${esc(moon.litText)}</span>
      </div>
    </div>
  </section>`;
}
