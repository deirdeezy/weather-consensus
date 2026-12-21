// Source waves, ForecastHigh band, SourceWeights list and sky painting layers.
// Mirrors ios/ForecastShared/Screens/WaveLayout.swift,
// ios/WeatherConsensus/Screens/SourceWaves.swift and CedarSkyTheme.swift.

import { uiIcon } from "../icons/weather-icons.js";
import { sourceColor } from "./sky.js";
import {
  MISSING,
  formatShortTemp,
  formatPercent,
  formatShare,
  sourceDisplayName,
} from "./format.js";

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

/** Sky painting layer (masthead leading-edge or wave trailing-edge with tint and 25% bottom fade). */
export function renderSkyIllustration(sky, { wave = false } = {}) {
  if (!sky?.paintingUrl) return "";
  return `<div class="sky-painting-layer${wave ? " is-wave" : " is-masthead"}" aria-hidden="true">
    <img src="${escHtml(sky.paintingUrl)}" alt="" class="sky-painting-img" decoding="async">
    ${wave ? '<div class="sky-wave-tint"></div>' : ""}
  </div>`;
}

/** Certainty ring SVG whose stroke adapts via CSS variables for day, night, wave band and modals. */
export function renderCertaintyRingSvg(certainty, tier, size = 34, strokeWidth = 3, empty = false) {
  const r = (size - strokeWidth) / 2;
  const cx = size / 2;
  const c = 2 * Math.PI * r;
  const pct = empty || certainty == null ? 0 : Math.max(0, Math.min(99, certainty));
  const dashOffset = c * (1 - pct / 100);
  const tierVar =
    tier === "High"
      ? "var(--g2-ring-high)"
      : tier === "Medium"
        ? "var(--g2-ring-medium)"
        : tier === "Low"
          ? "var(--g2-ring-low)"
          : "var(--g2-ink)";
  const trackClass = empty ? "cert-ring-track is-empty" : "cert-ring-track";
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" class="cert-ring-svg" aria-hidden="true">
    <circle cx="${cx}" cy="${cx}" r="${r.toFixed(2)}" fill="none" class="${trackClass}" stroke-width="${strokeWidth}"/>
    ${
      pct > 0
        ? `<circle cx="${cx}" cy="${cx}" r="${r.toFixed(2)}" fill="none" stroke="${tierVar}" stroke-width="${strokeWidth}"
             stroke-linecap="round" stroke-dasharray="${c.toFixed(2)}" stroke-dashoffset="${dashOffset.toFixed(2)}"
             transform="rotate(-90 ${cx} ${cx})"/>`
        : ""
    }
  </svg>`;
}

/** Glowing coloured source waves converging on our consensus high. */
export function renderSourceWavesSvg(
  day,
  {
    title = "",
    sources = [],
    placeName = "",
    tempUnit = "celsius",
    noStation = false,
    large = false,
  } = {}
) {
  const layout = waveLayout(day);
  if (!layout) return "";

  const W = 380;
  const H = large ? 166 : 106;
  const w = Math.max(0, W - 22);
  const endX = w + 8;
  const endY = H * layout.meeting;
  const low = (day.certainty ?? 100) < 50;

  let bandHtml = "";
  if (low) {
    const bh = H * layout.bandHeight;
    const by = endY - bh / 2;
    bandHtml = `<rect x="${(endX - 8).toFixed(2)}" y="${by.toFixed(2)}" width="16" height="${bh.toFixed(2)}" rx="8" class="source-wave-band"/>`;
  }

  const curvesHtml = layout.sources
    .map((row, i) => {
      const color = sourceColor(row.id);
      const y = H * layout.curve(row).start.y;
      const lift = (i % 2 === 0 ? -1 : 1) * H * (0.06 + 0.018 * (i % 4));
      const c1x = 8 + w * 0.36;
      const c1y = y + lift;
      const c2x = 8 + w * 0.53;
      const c2y = endY - lift;
      const sw = waveWidth(row.weight);
      const d = `M 8 ${y.toFixed(2)} C ${c1x.toFixed(2)} ${c1y.toFixed(2)}, ${c2x.toFixed(2)} ${c2y.toFixed(2)}, ${endX.toFixed(2)} ${endY.toFixed(2)}`;
      return `<g class="source-wave-item" style="--wave-color:${color}">
        <path d="${d}" pathLength="1" fill="none" stroke="${color}" stroke-width="${sw.toFixed(2)}" stroke-linecap="round" class="source-wave-path"/>
        <circle cx="8" cy="${y.toFixed(2)}" r="2.5" fill="#FFFFFF" stroke="${color}" stroke-width="1.5" class="source-wave-dot"/>
      </g>`;
    })
    .join("");

  const meetingDot = `<circle cx="${endX.toFixed(2)}" cy="${endY.toFixed(2)}" r="4" fill="#FFFFFF" class="source-wave-meeting"/>`;
  const label = waveAccessibleLabel(title, day, layout, {
    sources,
    placeName,
    tempUnit,
    noStation,
  });

  return `<svg class="source-waves-svg${large ? " is-large" : ""}" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="${escHtml(label)}">
    ${bandHtml}
    ${curvesHtml}
    ${meetingDot}
  </svg>`;
}

/** ForecastHigh band: trailing-edge sky painting, source waves, consensus high and Certainty ring. */
export function renderForecastHigh(
  day,
  {
    title,
    spokenTitle = null,
    noStation = false,
    large = false,
    besideReading = false,
    sky = null,
    forecast = null,
    units,
    infoDay = null,
  } = {}
) {
  if (!day || day.high == null) return "";
  const painted = Boolean(sky?.paintingUrl);
  const tempUnit = units?.temperature ?? "celsius";
  const layout = waveLayout(day);
  const emptyRing = noStation || day.certainty == null || day.highScored === false;
  const ringSize = large ? 72 : 59;
  const ringStroke = (8 * ringSize) / 72;
  const ringFont = large ? 18 : 15;
  const ringText = emptyRing ? MISSING : formatPercent(day.certainty);
  const rangeText = waveRangeText(day, tempUnit);
  const dayAttr = infoDay ?? day.day;

  const headingHtml = `<div class="forecast-high-heading sky-scrim-label">
    <span class="forecast-high-title">${escHtml(title)}</span>
    <button type="button" class="info-icon-btn" data-action="open-forecast-high-info" data-day="${escHtml(dayAttr)}" data-title="${escHtml(spokenTitle || title)}" aria-label="${escHtml(title)}">
      ${uiIcon("info", 15)}
    </button>
  </div>`;

  const waveSvg = layout
    ? `<div class="forecast-high-plot">${renderSourceWavesSvg(day, {
        title: spokenTitle || title,
        sources: forecast?.sources ?? [],
        placeName: forecast?.place?.name ?? "",
        tempUnit,
        noStation,
        large,
      })}</div>`
    : "";

  const resultHtml = `<div class="forecast-high-result${large && !besideReading ? " is-stacked" : ""} sky-scrim-label">
    <div class="forecast-high-temp">${escHtml(formatShortTemp(day.high, tempUnit))}</div>
    <div class="forecast-high-ring-col">
      <div class="cons-big-ring" style="width:${ringSize}px;height:${ringSize}px">
        ${renderCertaintyRingSvg(day.certainty, day.certaintyTier, ringSize, ringStroke, emptyRing)}
        <span class="cons-big-ring-text${emptyRing ? " is-empty" : ""}" style="font-size:${ringFont}px">${escHtml(ringText)}</span>
      </div>
      <span class="forecast-high-cert-label">Certainty</span>
    </div>
  </div>`;

  return `<div class="forecast-high-band${large ? " is-large" : ""}${besideReading ? " is-beside" : ""}${painted ? " has-wave-painting" : ""}">
    ${renderSkyIllustration(sky, { wave: true })}
    <div class="forecast-high-inner">
      ${!besideReading ? headingHtml : ""}
      <div class="forecast-high-body">
        ${waveSvg}
        <div class="forecast-high-side">
          ${besideReading ? headingHtml : ""}
          ${resultHtml}
        </div>
      </div>
      ${rangeText ? `<div class="forecast-high-range sky-scrim-label">${escHtml(rangeText)}</div>` : ""}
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
