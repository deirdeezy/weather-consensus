// Source waves, ForecastHigh band, SourceWeights list and Look H sky layer.
// Mirrors ios/ForecastShared/Screens/WaveLayout.swift and Look H Weather/Consensus views.

import { uiIcon } from "../icons/weather-icons.js";
import {
  sourceColor,
  certaintyRingClass,
  renderNightSkyFallbackSvg,
  DAY_SKY_GRADIENT,
  NIGHT_SKY_GRADIENT,
} from "./sky.js";
import {
  MISSING,
  formatShortTemp,
  formatPercent,
  formatShare,
  sourceDisplayName,
} from "./format.js";

export { certaintyRingClass };
export const WAVE_TOLERANCE = 2.0;

function escHtml(str) {
  if (str == null) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/** Stroke width in px for a source weight (2% floor -> 1 px, 35% cap -> 5 px). */
export function waveWidth(weight) {
  return 1 + 4 * Math.min(1, Math.max(0, (weight - 0.02) / (0.35 - 0.02)));
}

/** Normalised chart coordinates. Temperature always increases upwards (smaller y). */
export function waveLayout(day) {
  if (
    !day ||
    typeof day.high !== "number" ||
    !Number.isFinite(day.high) ||
    !Array.isArray(day.highBySource) ||
    day.highBySource.length <= 1
  ) {
    return null;
  }
  const high = day.high;
  const rows = day.highBySource;
  const sources =
    day.certainty == null
      ? rows.map((r) => ({ id: r.id, high: r.high, weight: 1 / rows.length }))
      : rows.map((r) => ({ id: r.id, high: r.high, weight: r.weight }));

  const highs = rows.map((r) => r.high);
  const bottom = Math.min(high - WAVE_TOLERANCE, ...highs);
  const ceiling = Math.max(high + WAVE_TOLERANCE, ...highs);
  const padding = (ceiling - bottom) * 0.12;
  const top = ceiling + padding;
  const span = ceiling - bottom + 2 * padding;

  const y = (value) => (top - value) / span;
  const meeting = y(high);
  const bandHeight = (2 * WAVE_TOLERANCE) / span;
  const curve = (row) => ({
    start: { x: 0, y: y(row.high) },
    end: { x: 1, y: meeting },
  });

  return {
    sources,
    high,
    top,
    span,
    meeting,
    bandHeight,
    y,
    curve,
  };
}

/** "86% chance the high is −1° to 3°" using original Celsius before rounding. */
export function waveRangeText(day, tempUnit = "celsius") {
  if (!day || typeof day.high !== "number" || !Number.isFinite(day.high) || day.certainty == null) {
    return null;
  }
  const low = formatShortTemp(day.high - WAVE_TOLERANCE, tempUnit);
  const upper = formatShortTemp(day.high + WAVE_TOLERANCE, tempUnit);
  return `${formatPercent(day.certainty)} chance the high is ${low} to ${upper}`;
}

/** Accessible label listing the consensus high, every source's high and weight, and Certainty. */
export function waveAccessibleLabel(
  title,
  day,
  layout,
  { sources = [], placeName = "", tempUnit = "celsius", noStation = false } = {}
) {
  const value = formatShortTemp(day?.high, tempUnit);
  const parts = [title ? `${title} ${value}` : value];
  if (layout && layout.sources.length) {
    const highs = layout.sources.map((s) => s.high);
    const lower = formatShortTemp(Math.min(...highs), tempUnit);
    const upper = formatShortTemp(Math.max(...highs), tempUnit);
    const list = layout.sources.map((s) => {
      const name = sourceDisplayName(s.id, sources, placeName);
      return `${name} ${formatShortTemp(s.high, tempUnit)}, ${formatShare(s.weight)}`;
    });
    parts.push(`${layout.sources.length} sources, from ${lower} to ${upper}: ${list.join("; ")}`);
  }
  if (noStation || day?.certainty == null || day?.highScored === false) {
    parts.push("Certainty not measured");
  } else {
    const tier = day.certaintyTier ? `, ${day.certaintyTier} tier` : "";
    parts.push(`Certainty ${formatPercent(day.certainty)}${tier}`);
  }
  return parts.join(". ");
}

/** Top-of-page blue sky layer that scrolls with the page and fades smoothly into navy / navyDeep. */
export function renderPageSky(sky, width = 1024) {
  const isNight = Boolean(sky?.isNight);
  const fallbackBg = sky?.backgroundCss || (isNight ? NIGHT_SKY_GRADIENT : DAY_SKY_GRADIENT);
  const wideUrl = sky?.assetUrlWide || null;
  const tallUrl = sky?.assetUrlTall || null;
  const assetAttr = sky?.assetNameWide || sky?.assetName || "";

  const pictureHtml =
    wideUrl && tallUrl
      ? `<picture class="page-sky-picture">
          <source media="(min-width: 768px)" srcset="${escHtml(wideUrl)}">
          <img src="${escHtml(tallUrl)}" alt="" class="page-sky-img" decoding="async">
        </picture>`
      : "";

  const nightSvg = isNight
    ? `<div class="page-sky-night-svg">${renderNightSkyFallbackSvg(width, "page-sky")}</div>`
    : "";

  return `<div class="page-sky${isNight ? " is-night" : " is-day"}${pictureHtml ? "" : " no-painting"}" style="background:${fallbackBg}" data-sky-asset="${escHtml(assetAttr)}" aria-hidden="true">
    ${nightSvg}
    ${pictureHtml}
    <div class="page-sky-fade"></div>
  </div>`;
}

/** Legacy helper kept as a no-op on Weather/Consensus cards since the sky sits at the top of the page. */
export function renderSkyIllustration() {
  return "";
}

/** Certainty ring SVG with explicit tier colour class (cert-ring-high / medium / low / empty). */
export function renderCertaintyRingSvg(certainty, tier, size = 34, strokeWidth = 3, empty = false) {
  const r = (size - strokeWidth) / 2;
  const cx = size / 2;
  const c = 2 * Math.PI * r;
  const isEmpty = empty || certainty == null || !Number.isFinite(certainty);
  const pct = isEmpty ? 0 : Math.max(0, Math.min(99, certainty));
  const dashOffset = c * (1 - pct / 100);
  const ringClass = certaintyRingClass(certainty, isEmpty);
  const resolvedTier =
    tier || (pct >= 75 ? "High" : pct >= 50 ? "Medium" : "Low");
  const tierVar =
    ringClass === "cert-ring-high" || resolvedTier === "High"
      ? "var(--h-ring-high)"
      : ringClass === "cert-ring-medium" || resolvedTier === "Medium"
        ? "var(--h-ring-medium)"
        : ringClass === "cert-ring-low" || resolvedTier === "Low"
          ? "var(--h-ring-low)"
          : "var(--h-text-secondary)";
  const trackClass = isEmpty ? "cert-ring-track is-empty" : "cert-ring-track";
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" class="cert-ring-svg ${ringClass}" aria-hidden="true">
    <circle cx="${cx}" cy="${cx}" r="${r.toFixed(2)}" fill="none" class="${trackClass}" stroke-width="${strokeWidth}"/>
    ${
      pct > 0
        ? `<circle cx="${cx}" cy="${cx}" r="${r.toFixed(2)}" fill="none" class="cert-ring-arc" stroke="${tierVar}" stroke-width="${strokeWidth}"
             stroke-linecap="round" stroke-dasharray="${c.toFixed(2)}" stroke-dashoffset="${dashOffset.toFixed(2)}"
             transform="rotate(-90 ${cx} ${cx})"/>`
        : ""
    }
  </svg>`;
}

/** The three-circle logo, drawn on a 1024 grid centred on 512, 510. */
/**
 * Where each line starts beside the thinking mind, as a distance before the globe with `room` to its left. They
 * use all of it (owner, 25 Dec 2026), and no two neighbours start together (23 Dec), by 100 points at most.
 * Same rule as `WaveLayout.lengths` in the apps.
 */
export function waveLengths(layout, room) {
  const spread = Math.min(0.2 * room, 100);
  const ys = layout.sources.map((row) => layout.curve(row).start.y);
  const lengths = [];
  ys.map((_, i) => i).sort((a, b) => ys[a] - ys[b] || a - b) // top to bottom
    .forEach((i, place) => { lengths[i] = room - spread * ((0.5 + place * 0.618034) % 1); });
  return lengths;
}

const consensusLogo = (attributes = "") => `<g class="source-wave-brand-mark" ${attributes} style="isolation: isolate" aria-hidden="true">
          <circle cx="406" cy="418" r="196" fill="#FFC531" style="mix-blend-mode: screen"/>
          <circle cx="618" cy="418" r="196" fill="#FF6B6B" style="mix-blend-mode: screen"/>
          <circle cx="512" cy="602" r="196" fill="#3FC8F0" style="mix-blend-mode: screen"/>
        </g>`;

let wavePaintCount = 0; // gradient ids stay unique when a page draws several charts

/** Glowing coloured source waves converging on the thinking mind (`brandMark`, js/mind.js) or the three-circle mark. */
export function renderSourceWavesSvg(
  day,
  {
    title = "",
    sources = [],
    placeName = "",
    tempUnit = "celsius",
    noStation = false,
    large = false,
    brandMark = false,
    compact = false,
    width = 0,
  } = {}
) {
  const layout = waveLayout(day);
  if (!layout) return "";

  // Drawn close to its on-screen size, so strokes, dots and the mark keep the app's weight on a phone.
  // On a wide page the lines run the whole way across at the app's own size (`width`: the room measured there).
  const wide = brandMark && !compact && width >= 200;
  const W = wide ? width : brandMark ? (compact ? 210 : 330) : 380;
  const H = wide ? 166 : brandMark ? (compact ? 82 : 140) : large ? 156 : 96;
  const mark = brandMark ? (compact ? 52 : wide ? 80 : 60) : 36; // the mind, or the consensus logo
  const markPad = mark / 2 + (brandMark ? 5 : 8);
  const rightPad = brandMark ? markPad : 26;
  const w = Math.max(0, W - rightPad);
  const endX = brandMark ? W - markPad : w + 10;
  const endY = H * layout.meeting;
  // Beside the Certainty tile the drawing is as tall above the logo as below it, so the two centres line up.
  const reach = Math.max(endY, H - endY, markPad);
  const top = brandMark ? endY - reach : 0;
  const height = brandMark ? reach * 2 : H;
  const low = (day.certainty ?? 100) < 50;

  let bandHtml = "";
  if (low) {
    const bh = H * layout.bandHeight;
    const by = endY - bh / 2;
    bandHtml = `<rect x="${(endX - 8).toFixed(2)}" y="${by.toFixed(2)}" width="16" height="${bh.toFixed(2)}" rx="8" class="source-wave-band"/>`;
  }

  const tipX = brandMark ? endX - mark / 2 : endX; // lines stop at the globe's edge
  const lengths = brandMark ? waveLengths(layout, Math.max(0, tipX - 8)) : null;
  const live = []; // each line's path, colour and weight, for the pulses
  const paintId = `wave-${++wavePaintCount}`;
  const paints = [];
  const curvesHtml = layout.sources
    .map((row, i) => {
      const color = sourceColor(row.id);
      const y = H * layout.curve(row).start.y;
      const lift = (i % 2 === 0 ? -1 : 1) * H * (0.06 + 0.018 * (i % 4));
      const x = lengths ? tipX - lengths[i] : 8;
      const reachX = lengths ? endX - x : w;
      const c1x = x + reachX * 0.36;
      const c1y = y + lift;
      const c2x = x + reachX * 0.53;
      const c2y = endY - lift;
      const sw = waveWidth(row.weight);
      const d = `M ${x.toFixed(2)} ${y.toFixed(2)} C ${c1x.toFixed(2)} ${c1y.toFixed(2)}, ${c2x.toFixed(2)} ${c2y.toFixed(2)}, ${tipX.toFixed(2)} ${endY.toFixed(2)}`;
      live.push({ p: [x, y, c1x, c1y, c2x, c2y, tipX, endY].map((v) => Number(v.toFixed(2))), c: color, w: row.weight });
      // Source colour running to white where the lines meet, as in the app.
      paints.push(`<linearGradient id="${paintId}-${i}" gradientUnits="userSpaceOnUse" x1="${x.toFixed(2)}" y1="0" x2="${tipX.toFixed(2)}" y2="0"><stop offset="0" stop-color="${color}"/><stop offset="0.5" stop-color="${color}" stop-opacity="0.92"/><stop offset="1" stop-color="#FFFFFF"/></linearGradient>`);
      return `<g class="source-wave-item" style="--wave-color:${color}">
        <path d="${d}" pathLength="1" fill="none" stroke="url(#${paintId}-${i})" stroke-width="${(sw * 0.72).toFixed(2)}" stroke-linecap="round" class="source-wave-path"/>
        <circle cx="${x.toFixed(2)}" cy="${y.toFixed(2)}" r="2.7" fill="#FFFFFF" stroke="${color}" stroke-width="1.5" class="source-wave-dot"/>
      </g>`;
    })
    .join("");

  // Beside the Certainty tile the lines feed the thinking mind (the logo is in the tile); elsewhere they meet in the logo.
  const meetingMark = brandMark ? "" : `<g class="source-wave-meeting-group source-wave-brand-group" transform="translate(${endX.toFixed(2)} ${endY.toFixed(2)})">
        <circle cx="0" cy="0" r="${(mark * 0.8).toFixed(1)}" fill="url(#${paintId}-glow)" class="source-wave-halo"/>
        ${consensusLogo(`transform="scale(${(mark / 604).toFixed(4)}) translate(-512 -510)"`)}
      </g>`;
  const mind = { x: Number(endX.toFixed(2)), y: Number(endY.toFixed(2)), r: mark / 2, width: W, top: Number(top.toFixed(2)), waves: live };
  const mindCanvas = brandMark ? `<canvas class="mind-canvas" data-mind="${escHtml(JSON.stringify(mind))}" aria-hidden="true"></canvas>` : "";

  const label = waveAccessibleLabel(title, day, layout, {
    sources,
    placeName,
    tempUnit,
    noStation,
  });

  return `<svg class="source-waves-svg${large ? " is-large" : ""}${brandMark ? " has-brand-mark" : ""}" viewBox="0 ${top.toFixed(2)} ${W} ${height.toFixed(2)}" preserveAspectRatio="${brandMark ? "xMaxYMid" : "xMidYMid"} meet" role="img" aria-label="${escHtml(label)}">
    <defs>${paints.join("")}<radialGradient id="${paintId}-glow"><stop offset="0.35" stop-color="#FFFFFF" stop-opacity="0.55"/><stop offset="0.65" stop-color="#DCEBFF" stop-opacity="0.2"/><stop offset="1" stop-color="#DCEBFF" stop-opacity="0"/></radialGradient></defs>
    ${bandHtml}
    ${curvesHtml}
    ${meetingMark}
  </svg>${mindCanvas}`;
}

/** Weather page hero waves: converging lines meeting at the three-circle mark,
 * beside the Certainty ring for tomorrow's high (its numbers lead the 14-day forecast), with a small "Adaptive consensus" caption + i button. */
export function renderWeightedConsensusWaves(
  day,
  {
    title = "Tomorrow’s high",
    noStation = false,
    forecast = null,
    units,
    infoDay = null,
    compact = false,
    onPlot = null, // given a function (width) that draws the lines for the room they really have
  } = {}
) {
  if (!day || day.high == null) return "";
  const layout = waveLayout(day);
  if (!layout) return "";
  const tempUnit = units?.temperature ?? "celsius";
  const dayAttr = infoDay ?? day.day;
  const emptyRing = noStation || day.certainty == null || day.highScored === false;
  const ringText = emptyRing ? MISSING : formatPercent(day.certainty);

  const plot = (width) => renderSourceWavesSvg(day, {
          title,
          sources: forecast?.sources ?? [],
          placeName: forecast?.place?.name ?? "",
          tempUnit,
          noStation,
          large: true,
          brandMark: true,
          compact,
          width,
        });
  onPlot?.(plot);
  return `<div class="weighted-consensus-band">
    <div class="weighted-consensus-main">
      <div class="weighted-consensus-plot wave-plot">
        ${plot(0)}
      </div>
      <div class="weighted-consensus-summary">
        <div class="weighted-consensus-cert">
          <div class="weighted-consensus-ring">
            ${renderCertaintyRingSvg(day.certainty, day.certaintyTier, 48, 4, emptyRing)}
            <span class="weighted-consensus-ring-text${emptyRing ? " is-empty" : ""}">${escHtml(ringText)}</span>
          </div>
          <span class="weighted-consensus-cert-label">Certainty</span>
        </div>
        <div class="weighted-consensus-caption">
          <svg class="weighted-consensus-logo" width="22" height="22" viewBox="205 215 614 590" aria-hidden="true">${consensusLogo()}</svg>
          <span class="weighted-consensus-label">Adaptive consensus</span>
          <button type="button" class="info-icon-btn weighted-consensus-info" data-action="open-forecast-high-info" data-day="${escHtml(dayAttr)}" data-title="${escHtml(title)}" aria-label="About adaptive consensus">
            ${uiIcon("info", 14)}
          </button>
        </div>
      </div>
    </div>
  </div>`;
}

/** ForecastHigh band used on Consensus page and expanded Day detail panel. */
export function renderForecastHigh(
  day,
  {
    title,
    spokenTitle = null,
    noStation = false,
    large = false,
    besideReading = false,
    forecast = null,
    units,
    infoDay = null,
    onPlot = null, // given a function (width) that draws the lines for the room they really have
  } = {}
) {
  if (!day || day.high == null) return "";
  const tempUnit = units?.temperature ?? "celsius";
  const layout = waveLayout(day);
  const emptyRing = noStation || day.certainty == null || day.highScored === false;
  const ringSize = large ? 72 : 59;
  const ringStroke = (8 * ringSize) / 72;
  const ringFont = large ? 18 : 15;
  const ringText = emptyRing ? MISSING : formatPercent(day.certainty);
  const rangeText = waveRangeText(day, tempUnit);
  const dayAttr = infoDay ?? day.day;

  const headingHtml = `<div class="forecast-high-heading">
    <span class="forecast-high-title">${escHtml(title)}</span>
    <button type="button" class="info-icon-btn" data-action="open-forecast-high-info" data-day="${escHtml(dayAttr)}" data-title="${escHtml(spokenTitle || title)}" aria-label="${escHtml(title)}">
      ${uiIcon("info", 15)}
    </button>
  </div>`;

  // The live globe, as the owner asked on 25 Dec 2026; the three-circle logo no longer marks where the lines meet.
  const plot = (width) => renderSourceWavesSvg(day, {
    title: spokenTitle || title,
    sources: forecast?.sources ?? [],
    placeName: forecast?.place?.name ?? "",
    tempUnit,
    noStation,
    large,
    brandMark: true,
    width: width >= 420 ? width : 0, // on a phone the drawing's own shape fits
  });
  if (layout) onPlot?.(plot);
  const waveSvg = layout ? `<div class="forecast-high-plot wave-plot">${plot(0)}</div>` : "";

  const resultHtml = `<div class="forecast-high-result${large && !besideReading ? " is-stacked" : ""}">
    <div class="forecast-high-temp">${escHtml(formatShortTemp(day.high, tempUnit))}</div>
    <div class="forecast-high-ring-col">
      <div class="cons-big-ring" style="width:${ringSize}px;height:${ringSize}px">
        ${renderCertaintyRingSvg(day.certainty, day.certaintyTier, ringSize, ringStroke, emptyRing)}
        <span class="cons-big-ring-text${emptyRing ? " is-empty" : ""}" style="font-size:${ringFont}px">${escHtml(ringText)}</span>
      </div>
      <span class="forecast-high-cert-label">Certainty</span>
    </div>
  </div>`;

  return `<div class="forecast-high-band${large ? " is-large" : ""}${besideReading ? " is-beside" : ""}">
    <div class="forecast-high-inner">
      ${!besideReading ? headingHtml : ""}
      <div class="forecast-high-body">
        ${waveSvg}
        <div class="forecast-high-side">
          ${besideReading ? headingHtml : ""}
          ${resultHtml}
        </div>
      </div>
      ${rangeText ? `<div class="forecast-high-range">${escHtml(rangeText)}</div>` : ""}
    </div>
  </div>`;
}

/** SourceWeights list: each source's name, corrected high, coloured weight bar and share. */
export function renderSourceWeights(
  day,
  {
    sources = [],
    placeName = "",
    units,
    collapsible = false,
    expanded = false,
    toggleAction = "toggle-consensus-sources",
  } = {}
) {
  if (!day?.weights?.length) return "";
  const tempUnit = units?.temperature ?? "celsius";
  const showAll = expanded || !collapsible;
  const shown = showAll ? day.weights : day.weights.slice(0, 5);
  const highMap = new Map((day.highBySource ?? []).map((h) => [h.id, h.high]));

  const rowsHtml = shown
    .map((item) => {
      const name = sourceDisplayName(item.id, sources, placeName);
      const correctedHigh = highMap.has(item.id) ? highMap.get(item.id) : null;
      const pct = Math.min(100, Math.max(0, item.weight * 100));
      return `<div class="source-wt-row">
        <div class="source-wt-left">
          <span class="source-wt-name">${escHtml(name)}</span>
          ${correctedHigh != null ? `<span class="source-wt-temp">${escHtml(formatShortTemp(correctedHigh, tempUnit))}</span>` : ""}
        </div>
        <div class="source-wt-right">
          <div class="source-wt-bar-track" aria-hidden="true">
            <div class="source-wt-bar-fill" style="width:${pct.toFixed(1)}%;background:${sourceColor(item.id)}"></div>
          </div>
          <span class="source-wt-share">${escHtml(formatShare(item.weight))}</span>
        </div>
      </div>`;
    })
    .join("");

  const toggleBtn =
    collapsible && day.weights.length > 5
      ? `<button type="button" class="source-wt-toggle" data-action="${escHtml(toggleAction)}" aria-expanded="${expanded ? "true" : "false"}">
          <span>${expanded ? "Show less" : `Show all ${day.weights.length} sources`}</span>
          ${uiIcon(expanded ? "chevron-up" : "chevron-down", 15)}
        </button>`
      : "";

  return `<div class="source-weights-section">
    <div class="source-weights-head">
      <h3>Source weights</h3>
      <button type="button" class="info-icon-btn" data-action="open-source-weights-info" aria-label="About source weights">
        ${uiIcon("info", 15)}
      </button>
    </div>
    <div class="source-weights-rows">${rowsHtml}</div>
    ${toggleBtn}
  </div>`;
}
