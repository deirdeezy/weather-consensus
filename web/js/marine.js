// Pure renderers and helpers for the Marine page and Marine details sheet.
// Mirrors ios/WeatherConsensus/Marine/*.swift.

import { brandCirclesSvg, uiIcon, windCompassSvg } from "../icons/weather-icons.js";
import { solarTimes, moonPhase } from "./astronomy.js";
import { PALETTE } from "./sky.js";
import { unitsFromSettings } from "./settings.js";
import {
  NBSP,
  roundHalfAway,
  formatTemp,
  formatPrecip,
  formatWind,
  formatWindNumber,
  windWhole,
  compassPoint,
  formatClock,
  formatHour,
  formatAlertTime,
  localHourOf,
} from "./format.js";
import { localDateOf, localDateAddDays } from "./decode.js";
import { esc } from "./render.js";

export const KMH_PER_KNOT = 1.852;
const MARINE_MISSING = "Unavailable";

export const DOUGLAS_CHANNEL = Object.freeze({
  id: "douglas-channel",
  name: "Douglas Channel",
  placeIDs: ["kitimat", "mk-bay-marina"],
  station: "09140",
  buoy: "46181",
  site: "m0000152",
  timeZone: "America/Vancouver",
  forecastURL: "https://weather.gc.ca/marine/forecast_e.html?mapID=01&siteID=03700",
  tideURL: "https://tides.gc.ca/en/stations/09140",
  warningsURL: "https://weather.gc.ca/marine/forecast_e.html?mapID=01&siteID=03700",
  buoyName: "Nanakwa Shoal",
  tideStationName: "Kitimat",
  daylightName: "MK Bay",
  daylightLat: 53.9806,
  daylightLon: -128.652,
  fishingSubarea: "6-1",
  tideNote:
    "The Kitimat station is at the head of Kitimat Arm, across the upper arm from MK Bay Marina. Times and heights at your launch can differ. Farther down-channel, choose a closer station on tides.gc.ca. Current and slack are not predicted here.",
});

export const MARINE_LINKS = Object.freeze({
  buoy: "https://www.ndbc.noaa.gov/station_page.php?station=46181",
  msc: "https://eccc-msc.github.io/open-data/licence/readme_en/",
  om: "https://creativecommons.org/licenses/by/4.0/",
  openMeteo: "https://open-meteo.com/",
  guide: "https://www.canada.ca/en/environment-climate-change/services/general-marine-weather-information/publications/guide-forecasts.html",
  rules: "https://www.pac.dfo-mpo.gc.ca/fm-gp/rec/tidal-maree/a-s6-eng.html",
  notices: "https://www-ops2.pac.dfo-mpo.gc.ca/fns-sap/index-eng.cfm",
  study: "https://doi.org/10.1186/s40462-017-0094-0",
  troll: "https://www.fisheries.noaa.gov/marine-mammal-protection/ca-or-wa-salmon-troll-fishery-mmpa-list-fisheries",
});

const ALLOWED_MARINE_HOSTS = new Set([
  "weather.gc.ca",
  "www.ndbc.noaa.gov",
  "open-meteo.com",
  "eccc-msc.github.io",
  "tides.gc.ca",
  "www.tides.gc.ca",
  "creativecommons.org",
  "www.pac.dfo-mpo.gc.ca",
  "www-ops2.pac.dfo-mpo.gc.ca",
  "doi.org",
  "www.fisheries.noaa.gov",
  "gml.noaa.gov",
  "science.nasa.gov",
  "open.canada.ca",
  "www.canada.ca",
]);

export function marineAllowedUrl(url) {
  if (typeof url !== "string" || !url) return null;
  try {
    const u = new URL(url);
    if (u.protocol !== "https:") return null;
    if (u.username || u.password) return null;
    if (u.port && u.port !== "443") return null;
    if (!ALLOWED_MARINE_HOSTS.has(u.hostname.toLowerCase())) return null;
    return u.toString();
  } catch {
    return null;
  }
}

export const MARINE_STRENGTHS = [
  { id: "lightToModerate", rank: 0, lowerKnots: 0, name: "Light to moderate", gustName: "Light gusts", range: `Under 20${NBSP}kt`, fill: "#BFE3FF" },
  { id: "strong", rank: 1, lowerKnots: 20, name: "Strong wind", gustName: "Strong gusts", range: `20 to 33${NBSP}kt`, fill: "#F5C542" },
  { id: "gale", rank: 2, lowerKnots: 34, name: "Gale force", gustName: "Gale-force gusts", range: `34 to 47${NBSP}kt`, fill: "#F08A3C" },
  { id: "storm", rank: 3, lowerKnots: 48, name: "Storm force", gustName: "Storm-force gusts", range: `48 to 63${NBSP}kt`, fill: "#FF6B6B" },
  { id: "hurricane", rank: 4, lowerKnots: 64, name: "Hurricane force", gustName: "Hurricane-force gusts", range: `64${NBSP}kt or more`, fill: "#D9A6FF" },
];

export function marineKnots(kmh) {
  if (typeof kmh !== "number" || !Number.isFinite(kmh) || kmh < 0 || kmh > 1000) return null;
  return roundHalfAway(kmh / KMH_PER_KNOT);
}

export function marineStrengthForKnots(knots) {
  if (knots == null) return null;
  if (knots < 20) return MARINE_STRENGTHS[0];
  if (knots <= 33) return MARINE_STRENGTHS[1];
  if (knots <= 47) return MARINE_STRENGTHS[2];
  if (knots <= 63) return MARINE_STRENGTHS[3];
  return MARINE_STRENGTHS[4];
}

export function marineStrengthForKmh(kmh) {
  const k = marineKnots(kmh);
  return k == null ? null : marineStrengthForKnots(k);
}

export function marineGustCaution(gustKmh, windKmh) {
  const gust = marineStrengthForKmh(gustKmh);
  if (!gust || gust.rank < 1) return null;
  const wind = marineStrengthForKmh(windKmh);
  if (wind && wind.rank >= gust.rank) return null;
  return gust;
}

export function marineKnotsText(kmh) {
  const k = marineKnots(kmh);
  return k == null ? MARINE_MISSING : `${k}${NBSP}kt`;
}

export function marineWindArrow(degrees, kmh) {
  const k = marineKnots(kmh);
  if (typeof degrees !== "number" || degrees < 0 || degrees > 360 || !k || k <= 0) return null;
  return (degrees + 180) % 360;
}

export function marineWindText(kmh, direction = null) {
  const k = marineKnots(kmh);
  if (k == null) return MARINE_MISSING;
  const speed = `${k}${NBSP}kt`;
  if (typeof direction === "number" && direction >= 0 && direction <= 360 && k > 0) {
    return `${compassPoint(direction)}${NBSP}${speed}`;
  }
  return speed;
}

export function marineHeight(metres, feet) {
  if (typeof metres !== "number" || !Number.isFinite(metres)) return MARINE_MISSING;
  const v = feet ? metres / 0.3048 : metres;
  const tenths = roundHalfAway(v * 10) / 10;
  return feet ? `${tenths.toFixed(1)}${NBSP}ft` : `${tenths.toFixed(1)}${NBSP}m`;
}

function isRecent(date, now, hours) {
  if (!date) return false;
  const diff = (now.getTime() - date.getTime()) / 1000;
  return diff >= 0 && diff <= hours * 3600;
}

export function marineWarningsVerified(bulletin, now) {
  if (!bulletin) return false;
  return bulletin.complete && isRecent(bulletin.checked, now, 1.5) && isRecent(bulletin.updated, now, 12);
}

export function marineFreshHours(doc, now) {
  if (!doc || !isRecent(doc.published, now, 6)) return [];
  const freshIds = new Set(doc.model.grids.filter((g) => isRecent(g.run, now, 18)).map((g) => g.id));
  return doc.model.hours.filter(
    (h) => h.time.getTime() + 3600_000 > now.getTime() && h.models.length > 0 && h.models.every((m) => freshIds.has(m))
  );
}

export function marineHourAt(doc, date, now) {
  return (
    marineFreshHours(doc, now).find((h) => h.time <= date && date.getTime() < h.time.getTime() + 3600_000) ?? null
  );
}

export function defaultTripLaunch(now) {
  const h = Math.ceil(now.getTime() / 3600_000) * 3600_000;
  return new Date(h);
}

function formatMarineDateTime(date, tz) {
  return new Intl.DateTimeFormat("en-US", {
    timeZone: tz,
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function formatMarineDayName(localDate, now, tz) {
  const today = localDateOf(now, tz);
  if (today && localDate.raw === today.raw) return "Today";
  const tomorrow = today ? localDateAddDays(today, 1) : null;
  if (tomorrow && localDate.raw === tomorrow.raw) return "Tomorrow";
  return new Intl.DateTimeFormat("en-US", { timeZone: "UTC", weekday: "short" }).format(localDate.utcMidnight);
}

function formatRelativeAge(date, now) {
  const mins = Math.max(0, Math.round((now.getTime() - date.getTime()) / 60_000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hrs = Math.round(mins / 60);
  return hrs === 1 ? "1 hr ago" : `${hrs} hr ago`;
}

function tzAbbr(date, tz) {
  try {
    const parts = new Intl.DateTimeFormat("en-US", { timeZone: tz, timeZoneName: "short" }).formatToParts(date);
    return parts.find((p) => p.type === "timeZoneName")?.value || tz;
  } catch {
    return tz;
  }
}

export function peakKnotsInLines(lines) {
  const windWaves = /\bwind\s+waves?\b/gi;
  const windCue = /\b(?:winds?|knots?|kts?|gales?|gusts?|gusting|storm\s+force|hurricane\s+force)\b/i;
  const nonWindTopic = /\b(?:waves?|seas|swells?|visibility|temperatures?|freezing\s+spray|issued)\b|^\s*(?:highs?|lows?)\b/i;
  const clockTime = /\b\d{1,2}:\d{2}\b/g;
  const nonKnotQuantity =
    /\b\d+(?:[./]\d+)?(?:\s*(?:to|or|-)\s*\d+(?:[./]\d+)?)*\s*(?:(?:metres?|meters?|centimetres?|centimeters?|millimetres?|millimeters?|kilometres?|kilometers?|nautical\s+miles?|miles?|feet|foot|degrees?|hours?|hrs?|minutes?|mins?|days?|seconds?|secs?|percent|cm|mm|km|nm|mi|ft|m|a\.?m|p\.?m|utc|pst|pdt|est|edt|mst|mdt|cst|cdt|ast|adt|nst|ndt)(?![a-zA-Z])|°[cf]?|%)/gi;

  let highest = null;
  let inWindContext = false;
  for (const line of lines) {
    const stripped = line.replace(clockTime, " ").replace(nonKnotQuantity, " ");
    const sentences = stripped.split(/(?<!\d)\.(?!\d)|\n/);
    for (const raw of sentences) {
      const normalized = raw.replace(windWaves, " waves ");
      if (windCue.test(normalized)) {
        inWindContext = true;
      } else if (nonWindTopic.test(normalized)) {
        inWindContext = false;
        continue;
      } else if (!inWindContext) {
        continue;
      }
      const nums = (normalized.match(/\d+/g) || []).map(Number).filter((n) => n >= 0 && n <= 200);
      if (nums.length) {
        const m = Math.max(...nums);
        highest = highest == null ? m : Math.max(highest, m);
      }
    }
  }
  return highest;
}

// MARK: Shared Marine UI pieces

function renderStrengthPill(strength, small = false) {
  if (!strength) return "";
  return `<span class="marine-pill${small ? " is-small" : ""}" style="background:${strength.fill}">${esc(strength.name)}</span>`;
}

function renderGustPill(strength, small = false) {
  if (!strength) return "";
  return `<span class="marine-pill${small ? " is-small" : ""}" style="background:${strength.fill}">${uiIcon("wind", small ? 10 : 11)} <span>${esc(strength.gustName)}</span></span>`;
}

function renderLevelPills(windKmh, gustKmh, small = false) {
  const w = marineStrengthForKmh(windKmh);
  const g = marineGustCaution(gustKmh, windKmh);
  if (!w && !g) return "";
  return `<span class="marine-pills-row">${renderStrengthPill(w, small)}${renderGustPill(g, small)}</span>`;
}

function renderMarineSourceLine(title, url, note = null) {
  const safe = marineAllowedUrl(url);
  return `<div class="marine-source-line">
    ${
      safe
        ? `<a class="marine-source-link" href="${esc(safe)}" target="_blank" rel="noopener noreferrer">${esc(title)} ${uiIcon("external", 10)}</a>`
        : `<span class="marine-source-link">${esc(title)}</span>`
    }
    ${note ? `<div class="marine-source-note">${esc(note)}</div>` : ""}
  </div>`;
}

function renderMarineModelCredit() {
  return renderMarineSourceLine("Open-Meteo.com", MARINE_LINKS.openMeteo, "ECCC models, averaged by Cedar Sky");
}

function renderMarineEmpty(text) {
  return `<div class="marine-empty">${brandCirclesSvg(28)}<p>${esc(text)}</p></div>`;
}

function renderMarineCard(title, iconName, { infoAction = null, infoLabel = "" } = {}, bodyHtml) {
  return `<section class="card marine-card">
    <div class="marine-card-head">
      <span class="marine-head-ico" aria-hidden="true">${uiIcon(iconName, 14)}</span>
      <h2>${esc(title)}</h2>
      ${
        infoAction
          ? `<button type="button" class="info-icon-btn" data-action="${infoAction}" aria-label="${esc(infoLabel)}">${uiIcon("info", 15)}</button>`
          : ""
      }
    </div>
    ${bodyHtml}
  </section>`;
}

// MARK: Warnings

function renderMarineWarnings(area, bulletin, now) {
  const events = bulletin?.events ?? [];
  const notChecked = !marineWarningsVerified(bulletin, now);
  if (!events.length && !notChecked) return "";

  const eventsHtml = events
    .map(
      (e) => `<div class="alert-banner is-stacked" style="--alert-level:#F08A3C">
        <div class="alert-banner-head">${uiIcon("alert-triangle", 17)} <span class="alert-banner-title">${esc(e.name)}</span></div>
        <div class="alert-banner-meta">${esc([e.location, e.status].filter(Boolean).join(" · "))}</div>
        <div class="alert-banner-meta">ECCC, checked ${esc(formatAlertTime(bulletin.checked, now, area.timeZone))}</div>
        <a class="alert-banner-link" href="${esc(area.warningsURL)}" target="_blank" rel="noopener noreferrer">Read it on weather.gc.ca</a>
      </div>`
    )
    .join("");

  let notCheckedHtml = "";
  if (notChecked) {
    let line = "Marine warnings not checked";
    if (bulletin) {
      const since = formatAlertTime(bulletin.checked, now, area.timeZone);
      if (!isRecent(bulletin.checked, now, 1.5)) {
        line = now < bulletin.checked ? "Marine warnings not checked" : `Marine warnings not checked since ${since}`;
      } else if (!bulletin.complete) {
        line = `Marine warning check incomplete at ${since}`;
      } else if (!isRecent(bulletin.updated, now, 12)) {
        line =
          now < bulletin.updated
            ? "Marine warnings not checked"
            : `ECCC marine warnings not updated since ${formatAlertTime(bulletin.updated, now, area.timeZone)}`;
      } else {
        line = `Marine warnings not checked since ${since}`;
      }
    }
    notCheckedHtml = `<div class="alert-banner is-stacked is-not-checked" style="--alert-level:rgba(255,255,255,0.5)">
      <div class="alert-banner-head">${uiIcon("alert-circle", 17)} <span class="alert-banner-title">${esc(line)}</span></div>
      <div class="alert-banner-meta">Warnings may be in effect. Check ECCC before you go out.</div>
      <a class="alert-banner-link" href="${esc(area.warningsURL)}" target="_blank" rel="noopener noreferrer">Check marine warnings on weather.gc.ca</a>
    </div>`;
  }

  return `<section class="alerts-section" aria-label="Marine warnings">${eventsHtml}${notCheckedHtml}</section>`;
}

// MARK: Right now (buoy)

function renderMarineNowCard(area, buoy, now, units) {
  let inner = "";
  if (!buoy) {
    inner = renderMarineEmpty("No buoy reading in the latest marine file.");
  } else {
    const header = `<div class="marine-buoy-meta">
      <div class="marine-buoy-name">${esc(area.buoyName)} buoy</div>
      <div class="marine-buoy-time">Measured ${esc(formatAlertTime(buoy.observed, now, area.timeZone))} · ${esc(formatRelativeAge(buoy.observed, now))}</div>
    </div>`;

    if (!isRecent(buoy.observed, now, 3)) {
      inner = `${header}${renderMarineEmpty("Reading is over 3 hours old, so its values are hidden. They may no longer be true.")}`;
    } else {
      const wind = buoy.windMS != null ? buoy.windMS * 3.6 : null;
      const gust = buoy.gustMS != null ? buoy.gustMS * 3.6 : null;
      const arrow = marineWindArrow(buoy.direction, wind);
      const feet = units.rain === "inches";
      const noteParts = [];
      if (buoy.direction != null && arrow != null) noteParts.push(`From ${compassPoint(buoy.direction)}`);
      if (gust != null) noteParts.push(`gusts ${marineKnotsText(gust)}`);
      const altTempUnit = units.temperature === "celsius" ? "fahrenheit" : "celsius";

      inner = `${header}
        <div class="marine-tile marine-wind-tile">
          <div class="marine-tile-body">
            <div class="marine-tile-head"><span class="marine-tile-ico">${uiIcon("wind", 12)}</span><span>Wind</span></div>
            <div class="marine-tile-val-row">
              <span class="marine-tile-val is-big">${esc(marineKnotsText(wind))}</span>
              ${renderLevelPills(wind, gust, true)}
            </div>
            ${noteParts.length ? `<div class="marine-tile-note">${esc(noteParts.join(" · "))}</div>` : ""}
            <div class="marine-tile-note">${esc(wind != null ? formatWind(wind, units.wind) : MARINE_MISSING)}</div>
          </div>
          <div class="marine-tile-compass">${windCompassSvg(arrow)}</div>
        </div>
        <div class="marine-two-tiles">
          <div class="marine-tile">
            <div class="marine-tile-head"><span class="marine-tile-ico">${uiIcon("waves", 12)}</span><span>Waves</span></div>
            <div class="marine-tile-val">${esc(marineHeight(buoy.waves, feet))}</div>
            <div class="marine-tile-note">Significant height</div>
            ${buoy.waves != null ? `<div class="marine-tile-note">${esc(marineHeight(buoy.waves, !feet))}</div>` : ""}
          </div>
          <div class="marine-tile">
            <div class="marine-tile-head"><span class="marine-tile-ico">${uiIcon("thermometer", 12)}</span><span>Water</span></div>
            <div class="marine-tile-val">${esc(buoy.water != null ? formatTemp(buoy.water, units.temperature) : MARINE_MISSING)}</div>
            <div class="marine-tile-note">Sea surface</div>
            ${buoy.water != null ? `<div class="marine-tile-note">${esc(formatTemp(buoy.water, altTempUnit))}</div>` : ""}
          </div>
        </div>`;
    }
  }

  return renderMarineCard(
    "Right now",
    "radio",
    {},
    `${inner}${renderMarineSourceLine(`ECCC buoy ${area.buoy} via NOAA NDBC`, MARINE_LINKS.buoy)}`
  );
}

// MARK: ECCC forecast

function formatExtendedLine(line) {
  const days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
  const first = line.split(" ")[0];
  if (days.includes(first)) {
    const rest = line.slice(first.length).trim();
    return `<strong>${esc(first)}</strong> ${esc(rest)}`;
  }
  return esc(line);
}

function renderMarineOfficialCard(area, bulletin, now, extendedOpen) {
  let inner = "";
  if (!bulletin || !bulletin.products.length) {
    inner = renderMarineEmpty("ECCC forecast unavailable in the latest marine file.");
  } else {
    inner = bulletin.products
      .map((p) => {
        const isExt = p.kind === "extendedForecast";
        const fresh = isRecent(p.issued, now, isExt ? 36 : 12);
        const title = isExt ? "Next 3 days" : p.kind === "waveForecast" ? "Waves" : null;
        const peak = fresh && p.kind !== "waveForecast" ? peakKnotsInLines(p.lines) : null;
        const headHtml = `<div class="marine-prod-head">
          ${title ? `<div class="marine-prod-title">${esc(title)}</div>` : ""}
          ${
            peak != null
              ? `<div class="marine-prod-peak">
                  <span class="${title ? "is-sm" : "is-lg"}">Wind up to ${peak}${NBSP}kt</span>
                  ${renderStrengthPill(marineStrengthForKnots(peak), Boolean(title))}
                </div>`
              : ""
          }
          <div class="marine-prod-meta">${esc(p.location)} · issued ${esc(formatAlertTime(p.issued, now, area.timeZone))}</div>
        </div>`;

        const bodyHtml = fresh
          ? `<div class="marine-prod-lines">
              ${p.lines
                .map((line, idx) => {
                  if (isExt) return `<p>${formatExtendedLine(line)}</p>`;
                  if (idx === 0 && line.length < 40) return `<p class="marine-prod-lead">${esc(line)}</p>`;
                  return `<p>${esc(line)}</p>`;
                })
                .join("")}
            </div>`
          : renderMarineEmpty("This forecast is out of date. Check the full forecast on weather.gc.ca.");

        if (isExt) {
          return `<div class="marine-ext-block">
            <button type="button" class="marine-ext-toggle" data-action="toggle-marine-extended" aria-expanded="${extendedOpen ? "true" : "false"}">
              ${headHtml}
              <span class="marine-ext-chev">${uiIcon(extendedOpen ? "chevron-up" : "chevron-down", 16)}</span>
            </button>
            ${extendedOpen ? bodyHtml : ""}
          </div>`;
        }
        return `<div class="marine-prod-block">${headHtml}${bodyHtml}</div>`;
      })
      .join("");
  }

  return renderMarineCard(
    "ECCC forecast",
    "summary",
    {},
    `${inner}${renderMarineSourceLine("Full forecast on weather.gc.ca", area.forecastURL, "Data Source: Environment and Climate Change Canada")}`
  );
}

// MARK: Wind chart SVG (mirrors MarineWindChart.swift)

export function renderMarineWindChartSvg(hours, timeZone, markers = [], width = 377) {
  if (!hours.length) return "";
  const gutter = 30;
  const W = Math.max(gutter + hours.length, width);
  const arrowY = 9;
  const ktY = 31;
  const plotTop = 38;
  const plotH = 116;
  const plotBot = plotTop + plotH;
  const rainTop = plotBot + 6;
  const rainH = 16;
  const timeY = rainTop + rainH + 14;
  const H = timeY + 6;

  const n = hours.length;
  const col = (W - gutter) / n;
  const step = Math.max(1, Math.ceil(22 / col));
  const peak = Math.max(
    0,
    ...hours.flatMap((h) => [marineKnots(h.wind) ?? 0, marineKnots(h.gust) ?? 0])
  );
  const wanted = peak + 3;
  const scaleTop = wanted <= 25 ? 25 : wanted <= 50 ? Math.ceil(wanted / 5) * 5 : Math.ceil(wanted / 10) * 10;
  const gridStep = scaleTop <= 30 ? 5 : scaleTop <= 60 ? 10 : 20;

  const inset = 8;
  const yOf = (kt) => plotTop + inset + (plotH - 2 * inset) * (1 - kt / scaleTop);
  const xOf = (i) => gutter + col * (i + 0.5);

  const gradientID = markers.length > 1 ? "trip" : "hours";
  const svgParts = [];

  // Direction arrows & knot labels
  svgParts.push(`<text x="0" y="${ktY}" fill="#EEF2F8" font-size="10" font-weight="600">kt</text>`);
  for (let i = 0; i < n; i++) {
    if (i % step !== 0) continue;
    const h = hours[i];
    const x = xOf(i);
    const deg = marineWindArrow(h.direction, h.wind);
    if (deg != null) {
      svgParts.push(`<g transform="translate(${x.toFixed(1)} ${arrowY}) rotate(${deg.toFixed(0)})">
        <path d="M0 5 L0 -5 M-3 -2 L0 -5 L3 -2" fill="none" stroke="${PALETTE.windTint}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
      </g>`);
    }
    const k = marineKnots(h.wind);
    if (k != null) {
      const st = marineStrengthForKnots(k);
      const fill = st.rank > 0 ? st.fill : "#FFFFFF";
      svgParts.push(`<text x="${x.toFixed(1)}" y="${ktY}" text-anchor="middle" fill="${fill}" font-size="12" font-weight="700">${k}</text>`);
    }
  }

  // Horizontal grid lines
  for (let k = 0; k <= scaleTop; k += gridStep) {
    const y = yOf(k);
    svgParts.push(`<line x1="${gutter}" y1="${y.toFixed(1)}" x2="${W}" y2="${y.toFixed(1)}" stroke="rgba(255,255,255,${k === 0 ? 0.35 : 0.12})" stroke-width="1"/>`);
    svgParts.push(`<text x="${gutter - 5}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" fill="#EEF2F8" font-size="10" font-weight="600">${k}</text>`);
  }

  // ECCC wind level bands & dashed lines (Strong 20 kt, Gale 34 kt, etc.)
  for (const level of MARINE_STRENGTHS) {
    if (level.rank === 0 || level.lowerKnots >= scaleTop) continue;
    const ly = yOf(level.lowerKnots);
    const next = MARINE_STRENGTHS[level.rank + 1];
    const nextKt = next ? Math.min(next.lowerKnots, scaleTop) : scaleTop;
    const topY = yOf(nextKt);
    svgParts.push(`<rect x="${gutter}" y="${topY.toFixed(1)}" width="${W - gutter}" height="${Math.max(0, ly - topY).toFixed(1)}" fill="${level.fill}" opacity="0.10"/>`);
    svgParts.push(`<line x1="${gutter}" y1="${ly.toFixed(1)}" x2="${W}" y2="${ly.toFixed(1)}" stroke="${level.fill}" stroke-opacity="0.9" stroke-width="1.2" stroke-dasharray="4 3"/>`);
    svgParts.push(`<rect x="${W - 76}" y="${(ly + 2).toFixed(1)}" width="74" height="14" rx="4" fill="#081A3A" opacity="0.9"/>`);
    svgParts.push(`<text x="${W - 39}" y="${(ly + 12).toFixed(1)}" text-anchor="middle" fill="${level.fill}" font-size="10" font-weight="700">${esc(level.name)}</text>`);
  }

  // Wind filled area & line
  const windPts = [];
  for (let i = 0; i < n; i++) {
    if (hours[i].wind != null) {
      windPts.push({ x: xOf(i), y: yOf(hours[i].wind / KMH_PER_KNOT) });
    }
  }
  if (windPts.length >= 2) {
    const lineD = windPts.map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");
    const baseY = yOf(0).toFixed(1);
    const areaD = `M ${windPts[0].x.toFixed(1)} ${baseY} ${windPts.map((p) => `L ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ")} L ${windPts[windPts.length - 1].x.toFixed(1)} ${baseY} Z`;
    svgParts.push(`<defs><linearGradient id="mwind-grad-${gradientID}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${PALETTE.windTint}" stop-opacity="0.38"/><stop offset="100%" stop-color="${PALETTE.windTint}" stop-opacity="0.06"/></linearGradient></defs>`);
    svgParts.push(`<path d="${areaD}" fill="url(#mwind-grad-${gradientID})"/>`);
    svgParts.push(`<path d="${lineD}" fill="none" stroke="${PALETTE.windTint}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>`);
  } else if (windPts.length === 1) {
    svgParts.push(`<circle cx="${windPts[0].x.toFixed(1)}" cy="${windPts[0].y.toFixed(1)}" r="3.5" fill="${PALETTE.windTint}"/>`);
  }

  // Gust dashed line + dots
  const gustPts = [];
  for (let i = 0; i < n; i++) {
    if (hours[i].gust != null) {
      gustPts.push({ x: xOf(i), y: yOf(hours[i].gust / KMH_PER_KNOT) });
    }
  }
  if (gustPts.length >= 2) {
    const gustD = gustPts.map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");
    svgParts.push(`<path d="${gustD}" fill="none" stroke="${PALETTE.warm}" stroke-width="1.8" stroke-dasharray="5 3" stroke-linecap="round"/>`);
  }
  if (col >= 10) {
    for (const p of gustPts) {
      svgParts.push(`<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="2" fill="${PALETTE.warm}"/>`);
    }
  }

  // Markers (Now / Launch / Return)
  const startMs = hours[0].time.getTime();
  markers.forEach((m, idx) => {
    const hrsFromStart = (m.date.getTime() - startMs) / 3600_000;
    const mx = Math.min(W, Math.max(gutter, gutter + col * (hrsFromStart + 0.5)));
    const color = m.colour || "#FFFFFF";
    const toLeft = markers.length > 1 && idx === markers.length - 1;
    const bw = Math.max(32, m.label.length * 6.5 + 10);
    const bx = Math.min(W - bw, Math.max(gutter, toLeft ? mx - bw - 2 : mx + 2));
    const by = yOf(scaleTop) + 2;
    svgParts.push(`<line x1="${mx.toFixed(1)}" y1="${yOf(scaleTop).toFixed(1)}" x2="${mx.toFixed(1)}" y2="${yOf(0).toFixed(1)}" stroke="${color}" stroke-width="1.5"/>`);
    svgParts.push(`<rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${bw.toFixed(1)}" height="15" rx="7.5" fill="${color}"/>`);
    svgParts.push(`<text x="${(bx + bw / 2).toFixed(1)}" y="${(by + 11).toFixed(1)}" text-anchor="middle" fill="#081A3A" font-size="10" font-weight="800">${esc(m.label)}</text>`);
  });

  // Rain bars
  svgParts.push(`<text x="0" y="${rainTop + rainH - 3}" fill="#EEF2F8" font-size="10" font-weight="600">Rain</text>`);
  for (let i = 0; i < n; i++) {
    const mm = hours[i].rain;
    if (mm != null && mm >= 0.1) {
      const bw = Math.min(col * 0.55, 9);
      const bh = Math.max(3, (rainH * Math.min(mm, 4)) / 4);
      svgParts.push(`<rect x="${(xOf(i) - bw / 2).toFixed(1)}" y="${(rainTop + rainH - bh).toFixed(1)}" width="${bw.toFixed(1)}" height="${bh.toFixed(1)}" rx="1.5" fill="${PALETTE.rain}"/>`);
    }
  }

  // Time axis
  const labelWidth = 44;
  const every = [1, 2, 3, 4, 6, 12, 24].find((e) => e * col >= labelWidth + 6) ?? 24;
  for (let i = 0; i < n; i++) {
    const hr = localHourOf(hours[i].time, timeZone);
    if (hr % every === 0) {
      const x = Math.min(W - labelWidth / 2, Math.max(gutter + labelWidth / 2, xOf(i)));
      svgParts.push(`<text x="${x.toFixed(1)}" y="${timeY}" text-anchor="middle" fill="#F2F6FB" font-size="11" font-weight="600">${esc(formatHour(hours[i].time, timeZone))}</text>`);
    }
  }

  return `<svg class="marine-wind-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Wind by hour">${svgParts.join("")}</svg>`;
}

function renderChartKey() {
  return `<div class="marine-chart-key" aria-hidden="true">
    <span><i class="key-line" style="background:${PALETTE.windTint}"></i>Wind</span>
    <span><i class="key-dash" style="border-color:${PALETTE.warm}"></i>Gusts</span>
    <span><i class="key-bar" style="background:${PALETTE.rain}"></i>Rain</span>
    <span>${uiIcon("arrow-up", 11)} Blows toward</span>
  </div>`;
}

// MARK: Next hours card

function renderMarineHoursCard(area, doc, hours, now, units, chart) {
  const shown = hours.slice(0, 24);
  let inner = "";
  if (!shown.length) {
    inner = renderMarineEmpty("Model hours unavailable or out of date.");
  } else {
    const winds = shown.map((h) => h.wind).filter((v) => v != null);
    const gusts = shown.map((h) => h.gust).filter((v) => v != null);
    const minW = winds.length ? Math.min(...winds) : null;
    const maxW = winds.length ? Math.max(...winds) : null;
    const maxG = gusts.length ? Math.max(...gusts) : null;
    const loKt = marineKnots(minW);
    const hiKt = marineKnots(maxW);
    const rangeStr =
      loKt == null || hiKt == null ? "Wind unavailable" : loKt === hiKt ? `Wind ${hiKt}${NBSP}kt` : `Wind ${loKt} to ${hiKt}${NBSP}kt`;
    const subParts = [];
    if (maxG != null) subParts.push(`Gusts to ${marineKnotsText(maxG)}`);
    if (minW != null && maxW != null) {
      const loU = windWhole(minW, units.wind);
      const hiU = windWhole(maxW, units.wind);
      subParts.push(loU === hiU ? formatWindNumber(hiU, units.wind) : `${loU} to ${formatWindNumber(hiU, units.wind)}`);
    }
    const rainAmounts = shown.map((h) => h.rain).filter((v) => v != null);
    let rainLine = "Rain amounts unavailable.";
    if (rainAmounts.length) {
      const total = rainAmounts.reduce((a, b) => a + b, 0);
      rainLine =
        total < 0.1 ? "No rain in the model for these hours." : `Rain ${formatPrecip(total, units.rain)} over these hours.`;
    }

    inner = `<div class="marine-range-summary">
        <div class="marine-range-head">
          <span class="marine-range-val">${esc(rangeStr)}</span>
          ${renderLevelPills(maxW, maxG)}
        </div>
        ${subParts.length ? `<div class="marine-range-sub">${esc(subParts.join(" · "))}</div>` : ""}
      </div>
      ${chart(shown, area.timeZone, [{ date: now, label: "Now", colour: PALETTE.nowMarker }])}
      ${renderChartKey()}
      <div class="marine-rain-line">${esc(rainLine)}</div>
      <div class="marine-note">Model wind at the ${esc(area.buoyName)} grid point. Shore terrain can change it.</div>`;
  }
  const updatedHtml = doc
    ? `<div class="marine-note">Model file updated ${esc(formatAlertTime(doc.published, now, area.timeZone))}</div>`
    : "";

  return renderMarineCard(
    "Next 24 hours",
    "wind",
    {},
    `${inner}${updatedHtml}${renderMarineModelCredit()}`
  );
}

// MARK: Next days card

function groupMarineDays(hours, tz) {
  const map = new Map();
  for (const h of hours) {
    const ld = localDateOf(h.time, tz);
    if (!ld) continue;
    if (!map.has(ld.raw)) map.set(ld.raw, { date: ld, hours: [] });
    map.get(ld.raw).hours.push(h);
  }
  return [...map.values()].map((g) => {
    const winds = g.hours.map((h) => h.wind).filter((v) => v != null);
    const gusts = g.hours.map((h) => h.gust).filter((v) => v != null);
    const rains = g.hours.map((h) => h.rain).filter((v) => v != null);
    const lowWind = winds.length ? Math.min(...winds) : null;
    const highWind = winds.length ? Math.max(...winds) : null;
    const highGust = gusts.length ? Math.max(...gusts) : null;
    const rain = rains.length ? rains.reduce((a, b) => a + b, 0) : null;
    const windiest = g.hours.reduce((best, h) => (h.wind != null && (best == null || h.wind > best.wind) ? h : best), null);
    return {
      date: g.date,
      hours: g.hours,
      lowWind,
      highWind,
      highGust,
      rain,
      strength: marineStrengthForKmh(highWind),
      direction: windiest?.direction ?? null,
      first: g.hours[0].time,
      last: g.hours[g.hours.length - 1].time,
    };
  });
}

function renderMarineDaysCard(area, hours, now, units) {
  const days = groupMarineDays(hours, area.timeZone);
  const scale = Math.max(30, ...days.map((d) => (marineKnots(d.highGust) ?? 0) + 4));

  let inner = "";
  if (!days.length) {
    inner = renderMarineEmpty("Model outlook unavailable or out of date.");
  } else {
    inner = `<div class="marine-days-list">
      ${days
        .map((d) => {
          const firstH = localHourOf(d.first, area.timeZone);
          const lastH = localHourOf(d.last, area.timeZone);
          let partial = null;
          if (firstH !== 0 && lastH !== 23) partial = `${formatHour(d.first, area.timeZone)} to ${formatHour(d.last, area.timeZone)}`;
          else if (firstH !== 0) partial = `From ${formatHour(d.first, area.timeZone)}`;
          else if (lastH !== 23) partial = `Until ${formatHour(d.last, area.timeZone)}`;

          const arrow = marineWindArrow(d.direction, d.highWind);
          const loK = marineKnots(d.lowWind);
          const hiK = marineKnots(d.highWind);
          const rangeText =
            loK == null || hiK == null ? MARINE_MISSING : loK === hiK ? `${hiK}${NBSP}kt` : `${loK} to ${hiK}${NBSP}kt`;

          const lowPct = Math.min(100, ((d.lowWind ?? 0) / KMH_PER_KNOT / scale) * 100);
          const highPct = Math.min(100, ((d.highWind ?? 0) / KMH_PER_KNOT / scale) * 100);
          const barW = Math.max(highPct - lowPct, 3);
          const gustPct = d.highGust != null ? Math.min(98, (d.highGust / KMH_PER_KNOT / scale) * 100) : null;
          const strongPct = (20 / scale) * 100;
          const barColor = d.strength?.fill ?? PALETTE.windTint;
          const gKt = marineKnots(d.highGust);

          return `<div class="marine-day-row">
            <div class="marine-day-name-col">
              <div class="marine-day-name">${esc(formatMarineDayName(d.date, now, area.timeZone))}</div>
              ${partial ? `<div class="marine-day-part">${esc(partial)}</div>` : ""}
            </div>
            <div class="marine-day-arrow" aria-hidden="true">
              ${
                arrow != null
                  ? `<span style="display:inline-flex;transform:rotate(${arrow.toFixed(0)}deg)">${uiIcon("arrow-up", 14)}</span>`
                  : `<span class="marine-calm-dot"></span>`
              }
            </div>
            <div class="marine-day-main">
              <div class="marine-day-top">
                <span class="marine-day-range">${esc(rangeText)}</span>
                ${renderLevelPills(d.highWind, d.highGust, true)}
              </div>
              <div class="marine-range-bar" aria-hidden="true">
                <span class="marine-range-strong" style="left:${strongPct.toFixed(1)}%"></span>
                <span class="marine-range-fill" style="left:${Math.min(lowPct, 97).toFixed(1)}%;width:${barW.toFixed(1)}%;background:${barColor}"></span>
                ${gustPct != null ? `<span class="marine-range-gust" style="left:${gustPct.toFixed(1)}%"></span>` : ""}
              </div>
              <div class="marine-day-sub">
                ${gKt != null ? `<span class="marine-gust-text">Gusts ${gKt}${NBSP}kt</span>` : ""}
                ${d.rain != null && d.rain >= 0.1 ? `<span class="marine-rain-badge">${uiIcon("drop", 10)} ${esc(formatPrecip(d.rain, units.rain))}</span>` : ""}
              </div>
            </div>
          </div>`;
        })
        .join("")}
    </div>`;
  }

  return renderMarineCard(
    "Next days",
    "calendar",
    { infoAction: "open-marine-days-info", infoLabel: "How to read the wind bars" },
    `${inner}${renderMarineModelCredit()}`
  );
}

// MARK: Trip planner

function toLocalInputValue(date, tz) {
  const parts = {};
  for (const p of new Intl.DateTimeFormat("en-CA", {
    timeZone: tz,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(date)) {
    if (p.type !== "literal") parts[p.type] = p.value;
  }
  const hr = String(Number(parts.hour) % 24).padStart(2, "0");
  return `${parts.year}-${parts.month}-${parts.day}T${hr}:${parts.minute}`;
}

/** The moment a datetime-local value means on the area's clock, whatever zone the viewer is in. Null if unreadable. */
export function fromLocalInputValue(value, tz) {
  const wall = Date.parse(`${value}Z`);
  if (!Number.isFinite(wall)) return null;
  const offset = (t) => Date.parse(`${toLocalInputValue(new Date(t), tz)}Z`) - Math.floor(t / 60_000) * 60_000;
  const t = wall - offset(wall);
  if (!Number.isFinite(t)) return null; // a year still being typed, such as 0002
  return new Date(wall - offset(t));
}

function renderMarineTripCard(area, doc, now, launch, back, chart) {
  const valid = back > launch;
  const freshHours = marineFreshHours(doc, now);
  const tripHours = valid
    ? freshHours.filter((h) => h.time <= back && h.time.getTime() + 3600_000 > launch.getTime())
    : [];
  const peak = tripHours.reduce((b, h) => (h.wind != null && (b == null || h.wind > b.wind) ? h : b), null);
  const maxGust = tripHours.reduce((m, h) => (h.gust != null && (m == null || h.gust > m) ? h.gust : m), null);

  const pickersHtml = `<div class="marine-trip-pickers">
    <label class="marine-picker-row">
      <span>Launch</span>
      <input type="datetime-local" class="marine-dt-input" data-trip-field="launch" value="${esc(toLocalInputValue(launch, area.timeZone))}">
    </label>
    <div class="row-divider"></div>
    <label class="marine-picker-row">
      <span>Return</span>
      <input type="datetime-local" class="marine-dt-input" data-trip-field="back" value="${esc(toLocalInputValue(back, area.timeZone))}">
    </label>
  </div>`;

  let bodyHtml = "";
  if (!valid) {
    bodyHtml = renderMarineEmpty("Choose a return time after the launch.");
  } else {
    const launchH = marineHourAt(doc, launch, now);
    const backH = marineHourAt(doc, back, now);
    const endTile = (title, dt, h) => `<div class="marine-tile">
      <div class="marine-tile-head"><span class="marine-tile-ico">${uiIcon("clock", 12)}</span><span>${esc(title)}</span></div>
      <div class="marine-tile-val">${esc(marineWindText(h?.wind, h?.direction))}</div>
      ${renderLevelPills(h?.wind, h?.gust, true)}
      <div class="marine-tile-note">${esc(formatAlertTime(dt, now, area.timeZone))}</div>
      <div class="marine-tile-note">${esc(h?.gust == null ? "No model hour" : `Gusts ${marineKnotsText(h.gust)}`)}</div>
    </div>`;

    const peakHtml = peak
      ? `<div class="marine-trip-peak">
          <div class="marine-trip-peak-cap">Strongest model wind</div>
          <div class="marine-range-head">
            <span class="marine-range-val">${esc(marineWindText(peak.wind, peak.direction))}</span>
            ${renderLevelPills(peak.wind, maxGust)}
          </div>
          <div class="marine-range-sub">${esc(formatAlertTime(peak.time, now, area.timeZone))}${maxGust != null ? ` · gusts to ${esc(marineKnotsText(maxGust))} in this trip` : ""}</div>
        </div>`
      : "";

    const chartHtml = tripHours.length
      ? `${chart(tripHours, area.timeZone, [
          { date: launch, label: "Launch", colour: "#FFFFFF" },
          { date: back, label: "Return", colour: "#FFFFFF" },
        ])}${renderChartKey()}`
      : renderMarineEmpty("No model wind for these times.");

    const hasWarn = doc?.official && marineWarningsVerified(doc.official, now) && doc.official.events.length > 0;
    const warnNote = hasWarn
      ? `<div class="marine-trip-warn">${uiIcon("alert-triangle", 14)} <span>ECCC lists a marine warning. See the top of this tab.</span></div>`
      : `<div class="marine-note">Recheck ECCC's forecast and warnings before each leg.</div>`;

    bodyHtml = `<div class="marine-two-tiles">${endTile("At launch", launch, launchH)}${endTile("At return", back, backH)}</div>
      ${peakHtml}
      ${chartHtml}
      ${warnNote}`;
  }

  return renderMarineCard(
    "Trip planner",
    "sailboat",
    {},
    `${pickersHtml}${bodyHtml}${renderMarineModelCredit()}`
  );
}

// MARK: Tides & Fishing

function renderMarineTideCard(area) {
  return renderMarineCard(
    "Tides",
    "waves",
    {},
    `<div class="marine-tide-head">
      <div class="marine-tide-station">${esc(area.tideStationName)} · CHS station ${esc(area.station)}</div>
      <div class="marine-note">Heights above Chart Datum</div>
    </div>
    <a class="marine-tide-cta" href="${esc(area.tideURL)}" target="_blank" rel="noopener noreferrer">
      ${uiIcon("chart-line", 18)}
      <div class="marine-tide-cta-copy">
        <div class="marine-tide-cta-title">Open the official tide prediction</div>
        <div class="marine-tide-cta-sub">Highs, lows and the curve on tides.gc.ca</div>
      </div>
      ${uiIcon("external", 14)}
    </a>
    <p class="marine-note">Tide times and heights come from the Canadian Hydrographic Service. This app links to them and does not copy them.</p>
    <p class="marine-note">${esc(area.tideNote)}</p>`
  );
}

function renderMarineFishingCard(area, buoy, day, now, units, species) {
  const chinook = species !== "coho";
  const sun = solarTimes(day, area.daylightLat, area.daylightLon, area.timeZone);
  const moon = moonPhase(day);
  const freshWater = Boolean(buoy && buoy.water != null && isRecent(buoy.observed, now, 3));
  const launchLd = localDateOf(day, area.timeZone);
  const dayLabel = launchLd ? formatMarineDayName(launchLd, now, area.timeZone) : "Today";

  return renderMarineCard(
    "Fishing",
    "fish",
    {},
    `<div class="marine-note">For ${esc(dayLabel)}, the launch day</div>
    <div class="marine-two-tiles">
      <div class="marine-tile">
        <div class="marine-tile-head"><span class="marine-tile-ico">${uiIcon("sunrise", 12)}</span><span>${sun.kind === "normal" ? "Sunrise" : "Daylight"}</span></div>
        <div class="marine-tile-val">${esc(sun.kind === "normal" ? formatClock(sun.sunrise, area.timeZone) : MARINE_MISSING)}</div>
        ${sun.kind === "normal" ? `<div class="marine-tile-note">Sunset ${esc(formatClock(sun.sunset, area.timeZone))}</div><div class="marine-tile-note">At ${esc(area.daylightName)}</div>` : ""}
      </div>
      <div class="marine-tile">
        <div class="marine-tile-head"><span class="marine-tile-ico">${uiIcon("sun-small", 12)}</span><span>Moon</span></div>
        <div class="marine-tile-val is-sm">${esc(moon.name)}</div>
        <div class="marine-tile-note">${esc(moon.litText)}</div>
      </div>
      <div class="marine-tile">
        <div class="marine-tile-head"><span class="marine-tile-ico">${uiIcon("thermometer", 12)}</span><span>Water</span></div>
        <div class="marine-tile-val">${esc(freshWater ? formatTemp(buoy.water, units.temperature) : "Not recent")}</div>
        <div class="marine-tile-note">${esc(freshWater ? `${area.buoyName} buoy` : "No reading in 3 hours")}</div>
      </div>
      <div class="marine-tile">
        <div class="marine-tile-head"><span class="marine-tile-ico">${uiIcon("map", 12)}</span><span>DFO subarea</span></div>
        <div class="marine-tile-val">${esc(area.fishingSubarea)}</div>
        <div class="marine-tile-note">Kitimat Arm and MK Bay</div>
      </div>
    </div>
    <div class="marine-species-block">
      <div class="marine-species-head">What to try</div>
      <div class="choice-segments" role="group" aria-label="Species">
        <button type="button" class="choice-seg-btn${chinook ? " is-active" : ""}" data-action="set-marine-species" data-val="chinook" aria-pressed="${chinook ? "true" : "false"}">Chinook</button>
        <button type="button" class="choice-seg-btn${!chinook ? " is-active" : ""}" data-action="set-marine-species" data-val="coho" aria-pressed="${!chinook ? "true" : "false"}">Coho</button>
      </div>
      <div class="marine-species-box">
        <div class="marine-species-depth">
          <div class="marine-species-ft">${chinook ? "142 ft" : "31 ft"}</div>
          <div class="marine-note">${chinook ? "43.4 m" : "9.4 m"}</div>
        </div>
        <div class="marine-species-copy">
          <div class="marine-species-lead">${chinook ? "Average depth of tagged Chinook in Pacific studies." : "Average depth of tagged coho in Pacific studies."}</div>
          <div class="marine-species-tip">${chinook ? "Look for bait schools in deeper open water. Vary the depth as you troll." : "Look for bait schools in the upper water column. Try trolling a lure through feeding fish."}</div>
        </div>
      </div>
      <p class="marine-note">Adult fish in summer and autumn research across Pacific waters. Local depth and timing vary.</p>
      ${renderMarineSourceLine("Movement Ecology", MARINE_LINKS.study, "Pacific salmon depth study")}
      ${renderMarineSourceLine("NOAA Fisheries", MARINE_LINKS.troll, "Pacific salmon trolling")}
    </div>
    <div class="marine-link-rows">
      <a class="marine-link-row" href="${esc(MARINE_LINKS.rules)}" target="_blank" rel="noopener noreferrer">
        ${uiIcon("list", 15)} <span>DFO · Area 6 rules and subarea map</span> ${uiIcon("external", 12)}
      </a>
      <a class="marine-link-row" href="${esc(MARINE_LINKS.notices)}" target="_blank" rel="noopener noreferrer">
        ${uiIcon("bell", 15)} <span>DFO · Fishery notices</span> ${uiIcon("external", 12)}
      </a>
    </div>
    <p class="marine-note">Check the rules for each spot and any in-season notice before you fish.</p>`
  );
}

// MARK: Marine Details Modal (mirrors MarineDetails.swift)

function marineModelName(id) {
  if (id === "gem_hrdps_continental") return "ECCC HRDPS (high resolution)";
  if (id === "gem_regional") return "ECCC RDPS (regional)";
  return id;
}

export function renderMarineDetailsBody(area, doc) {
  const windFixNote = doc?.model?.windFix?.adjusted
    ? "Model winds are adjusted to what buoy 46181 at Nanakwa Shoal has measured, because the raw HRDPS and RDPS winds read low in this channel, most of all in strong wind."
    : "Model winds are not adjusted in this file and may read low in strong wind.";

  const gridsHtml = (doc?.model?.grids ?? [])
    .map(
      (g) => `<div class="marine-grid-tile">
        <div class="marine-grid-name">${esc(marineModelName(g.id))}</div>
        <div>Grid point ${g.lat.toFixed(3)}, ${g.lon.toFixed(3)}</div>
        <div>Model run ${esc(formatMarineDateTime(g.run, area.timeZone))}</div>
      </div>`
    )
    .join("");

  const clocksHtml = doc
    ? `<div class="marine-note">
        <div>Marine forecast updated ${esc(formatMarineDateTime(doc.published, area.timeZone))}</div>
        ${doc.official ? `<div>ECCC page updated ${esc(formatMarineDateTime(doc.official.updated, area.timeZone))}, checked ${esc(formatMarineDateTime(doc.official.checked, area.timeZone))}</div>` : ""}
        <div>Model hours are hidden when the file is over 6 hours old or a model run is over 18 hours old. Buoy values are hidden after 3 hours.</div>
      </div>`
    : `<div class="marine-note">No marine file yet.</div>`;

  const creditsHtml = (doc?.credits ?? [])
    .map((c) => {
      const main = marineAllowedUrl(c.url)
        ? renderMarineSourceLine(c.text, c.url)
        : `<div class="marine-note">${esc(c.text)}</div>`;
      const lic = c.licence && marineAllowedUrl(c.licence)
        ? renderMarineSourceLine("Source terms", c.licence)
        : "";
      return `${main}${lic}`;
    })
    .join("");

  return `<div class="marine-details-stack">
    <div class="marine-detail-section">
      <h4>Wind levels</h4>
      <div class="marine-levels-list">
        ${MARINE_STRENGTHS.map(
          (s) => `<div class="marine-level-row">${renderStrengthPill(s)}<span>${esc(s.range)}</span></div>`
        ).join("")}
      </div>
      <p class="modal-muted">ECCC sets these levels by the mean wind, not gusts. It sets no knot boundary between light and moderate winds, so everything under 20 kt is one band here. When gusts reach 20 kt or more and a higher level than the wind, a gust pill such as Gale-force gusts appears beside the wind level. A level is a word for the wind, not advice to go out.</p>
      ${renderMarineSourceLine("ECCC · Guide to marine weather forecasts", MARINE_LINKS.guide, "Marine Alerting Program")}
    </div>
    <div class="marine-detail-section">
      <h4>Model details</h4>
      <p>Next hours, Next days and the trip planner average two ECCC models, served by Open-Meteo, hour by hour at the grid point nearest the ${esc(area.buoyName)} buoy. Shore terrain can change the real wind.</p>
      <p>${esc(windFixNote)}</p>
      ${gridsHtml}
      ${clocksHtml}
      ${renderMarineModelCredit()}
    </div>
    <div class="marine-detail-section">
      <h4>Sources and licences</h4>
      ${creditsHtml}
      ${renderMarineSourceLine("Data Source: Environment and Climate Change Canada", MARINE_LINKS.msc)}
      ${renderMarineSourceLine("Open-Meteo · CC BY 4.0", MARINE_LINKS.om)}
    </div>
    <p class="modal-strong">Trip planning only. Not for navigation: use official charts, forecasts and warnings.</p>
  </div>`;
}

// MARK: Full Marine Page

export function renderMarinePage(state, sky, chart = renderMarineWindChartSvg) {
  const area = DOUGLAS_CHANNEL;
  const doc = state.marineDoc ?? null;
  const now = state.now;
  const units = unitsFromSettings(state.settings);
  const launch = state.marineLaunch ?? defaultTripLaunch(now);
  const back = state.marineBack ?? new Date(launch.getTime() + 4 * 3600_000);
  const hours = marineFreshHours(doc, now);

  let bannerHtml = "";
  if (state.marineLoading && !doc) {
    bannerHtml = `<div class="marine-banner">${brandCirclesSvg(24)} <span>Loading marine data</span></div>`;
  } else if (!doc) {
    bannerHtml = `<section class="card">${renderMarineEmpty("Marine data unavailable. The official links below still work.")}</section>`;
  }

  return `<div class="marine-page">
    <header class="marine-header">
      <div class="place-pill" style="color:${sky.headerInk};background:${sky.headerBackdrop}">
        <div class="place-pill-text"><h1>${esc(area.name)}</h1></div>
      </div>
      <button type="button" class="place-info-btn" style="color:${sky.headerInk};background:${sky.headerBackdrop}" data-action="open-marine-details" aria-label="Marine sources and details">
        ${uiIcon("info-bold", 20)}
      </button>
    </header>
    ${bannerHtml}
    ${renderMarineWarnings(area, doc?.official ?? null, now)}
    <div class="marine-columns">
      <div class="marine-col">
        ${renderMarineNowCard(area, doc?.buoy ?? null, now, units)}
        ${renderMarineOfficialCard(area, doc?.official ?? null, now, Boolean(state.marineExtendedOpen))}
        ${renderMarineHoursCard(area, doc, hours, now, units, chart)}
      </div>
      <div class="marine-col">
        ${renderMarineDaysCard(area, hours, now, units)}
        ${renderMarineTripCard(area, doc, now, launch, back, chart)}
        ${renderMarineTideCard(area)}
        ${renderMarineFishingCard(area, doc?.buoy ?? null, launch, now, units, state.marineSpecies)}
      </div>
    </div>
    <div class="marine-banner marine-footer-banner">
      <div class="marine-footer-warn">${uiIcon("alert-circle", 15)} <span>Trip planning only. Not for navigation: use official charts, forecasts and warnings.</span></div>
      <div class="marine-note">Times are ${esc(area.tideStationName)} local time (${esc(tzAbbr(now, area.timeZone))}).</div>
    </div>
  </div>`;
}
