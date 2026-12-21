// Palette, Look H theme tokens, source colours and living sky (blue paintings + night stars/moon fallback).
// Replaces parchment/plum G2 tokens with deep navy/blue Look H tokens.

import { solarTimes } from "./astronomy.js";

export const CEDAR_THEME = Object.freeze({
  navy: "#081A3A",
  navyDeep: "#050E24",
  accent: "#3D8BFF",
  hairline: "rgba(255, 255, 255, 0.15)",
  textPrimary: "#FFFFFF",
  textSecondary: "rgba(255, 255, 255, 0.72)",
  ringHigh: "#2BD3E0",
  ringMedium: "#F5C242",
  ringLow: "#F26B5B",
  ringTrack: "rgba(255, 255, 255, 0.15)",
  dayGradientTop: "#3B7BD6",
  dayGradientMid: "#1C4E9F",
  nightGradientTop: "#14295A",
  nightGradientMid: "#0A1736",
  warning: "#C2410C",
  agedReadingOpacity: 0.94,
});

export const SKY_TIMES = Object.freeze(["dawn", "day", "dusk", "night"]);
export const SKY_BLUE_TIMES = Object.freeze(["day", "night"]);
export const SKY_SHAPES = Object.freeze(["wide", "tall"]);
export const SKY_WEATHERS = Object.freeze([
  "clear",
  "partly-cloudy",
  "cloudy",
  "rain",
  "snow",
  "fog",
  "storm",
]);

export function certaintyRingClass(certainty, empty = false) {
  if (empty || typeof certainty !== "number" || !Number.isFinite(certainty)) {
    return "cert-ring-empty";
  }
  if (certainty >= 75) return "cert-ring-high";
  if (certainty >= 50) return "cert-ring-medium";
  return "cert-ring-low";
}

export function g2TierColor(tier) {
  if (tier === "High") return CEDAR_THEME.ringHigh;
  if (tier === "Medium") return CEDAR_THEME.ringMedium;
  if (tier === "Low") return CEDAR_THEME.ringLow;
  return CEDAR_THEME.textSecondary;
}

export function skyBlueTime(time) {
  if (time === "day" || time === "dawn") return "day";
  if (time === "night" || time === "dusk") return "night";
  return null;
}

export function cedarSkyTheme(placeOrOpts, now = new Date()) {
  let night = false;
  if (placeOrOpts && typeof placeOrOpts.night === "boolean") {
    night = placeOrOpts.night;
  } else if (placeOrOpts && typeof placeOrOpts.lat === "number" && typeof placeOrOpts.lon === "number") {
    night = skyBlueTime(skyTimeAt(now, placeOrOpts)) === "night";
  }
  const surface = night ? CEDAR_THEME.navyDeep : CEDAR_THEME.navy;
  return {
    night,
    themeClass: night ? "theme-night" : "theme-day",
    surface,
    navy: CEDAR_THEME.navy,
    navyDeep: CEDAR_THEME.navyDeep,
    ink: CEDAR_THEME.textPrimary,
    secondaryInk: CEDAR_THEME.textSecondary,
    accent: CEDAR_THEME.accent,
    hairline: CEDAR_THEME.hairline,
    warning: CEDAR_THEME.warning,
    agedReadingOpacity: CEDAR_THEME.agedReadingOpacity,
    text() {
      return CEDAR_THEME.textPrimary;
    },
    ring(tier) {
      return g2TierColor(tier);
    },
  };
}

export const PALETTE = {
  card: "#0D244C",
  cardInner: "#081A3A",
  rowOpen: "#123062",
  detail: "#102B58",
  ink: "#081A3A",
  white: "#FFFFFF",
  textSecondary: "rgba(255, 255, 255, 0.72)",
  textBody: "rgba(255, 255, 255, 0.88)",
  link: "#3D8BFF",
  rain: "#8CC8FF",
  nowMarker: "#FFD166",
  warm: "#FFB37A",
  windTint: "#BFE3FF",
  pressureArrow: "#FF5C5C",
  noStationInfo: "#F26B5B",
  tierHigh: "#2BD3E0",
  tierMedium: "#F5C242",
  tierLow: "#F26B5B",
  tierLowText: "#F26B5B",
  heroPanel: "#0A1E44",
  testedBaseline: "#0D244C",
};

export const SOURCE_COLORS = {
  gem_seamless: "#FF5A5F",
  ecmwf_ifs: "#4C8DFF",
  ukmo_seamless: "#3DD68C",
  icon_seamless: "#FFC531",
  ecmwf_aifs025_single: "#9B7BFF",
  gfs_seamless: "#2EC4B6",
  jma_seamless: "#FF8AC8",
  cma_grapes_global: "#FF9F45",
  meteofrance_seamless: "#8FA3BF",
  normal: "#B8C4D4",
  ecmwf_ifs025_ensemble: "#9CC2FF",
  ncep_gefs05: "#8FE3D9",
  gem_global_ensemble: "#FFA3A6",
};

const SPARE_COLORS = ["#E7A6FF", "#A6E36F", "#FFD08A", "#7FD3FF"];

export function sourceColor(id) {
  if (SOURCE_COLORS[id]) return SOURCE_COLORS[id];
  let hash = 5381;
  for (let i = 0; i < id.length; i++) {
    hash = ((hash * 33) + id.charCodeAt(i)) >>> 0;
  }
  return SPARE_COLORS[hash % SPARE_COLORS.length];
}

export function tierColor(tier) {
  if (tier === "High") return PALETTE.tierHigh;
  if (tier === "Medium") return PALETTE.tierMedium;
  if (tier === "Low") return PALETTE.tierLow;
  return PALETTE.textSecondary;
}

export function tierPillColors(tier) {
  if (tier === "High") return { fill: "rgba(43, 211, 224, 0.20)", ink: "#7CEAF2" };
  if (tier === "Medium") return { fill: "rgba(245, 194, 66, 0.22)", ink: "#FCE08A" };
  if (tier === "Low") return { fill: "rgba(242, 107, 91, 0.22)", ink: "#FFA196" };
  return { fill: "rgba(255, 255, 255, 0.14)", ink: "#FFFFFF" };
}

export function fixPillColors(direction) {
  if (direction === "up") return { fill: "rgba(242, 107, 91, 0.22)", ink: "#FFA196" };
  if (direction === "down") return { fill: "rgba(61, 139, 255, 0.24)", ink: "#9BC4FF" };
  return { fill: "rgba(255, 255, 255, 0.14)", ink: "#FFFFFF" };
}

export const DAY_SKY_GRADIENT = `linear-gradient(180deg, ${CEDAR_THEME.dayGradientTop} 0%, ${CEDAR_THEME.dayGradientMid} 55%, ${CEDAR_THEME.navy} 100%)`;
export const NIGHT_SKY_GRADIENT = `linear-gradient(180deg, ${CEDAR_THEME.nightGradientTop} 0%, ${CEDAR_THEME.nightGradientMid} 55%, ${CEDAR_THEME.navyDeep} 100%)`;

export function skyTimeAt(now, place) {
  const sun = solarTimes(now, place.lat, place.lon, place.timeZone);
  if (sun.kind === "alwaysUp") return "day";
  if (sun.kind === "alwaysDown") return "night";
  const before = 45 * 60_000;
  const after = 60 * 60_000;
  const t = now.getTime();
  const rise = sun.sunrise.getTime();
  const set = sun.sunset.getTime();
  if (t >= rise - before && t < rise + after) return "dawn";
  if (t >= rise + after && t < set - before) return "day";
  if (t >= set - before && t < set + after) return "dusk";
  return "night";
}

export function skyWeatherFrom(forecast, now) {
  if (!forecast) return null;
  const dimAfterMs = 3 * 3600_000;
  if (forecast.now && now.getTime() - forecast.now.observedAt.getTime() <= dimAfterMs) {
    const raw = forecast.now.condition?.condition ?? forecast.now.condition?.classRaw;
    const mapped = mapConditionToSky(raw);
    if (mapped) return mapped;
  }
  const current = forecast.hourlyStrip.find(
    (h) => h.time <= now && now.getTime() < h.time.getTime() + Math.max(h.hours, 1) * 3600_000
  );
  return mapConditionToSky(current?.condition);
}

export function mapConditionToSky(cond) {
  if (!cond) return null;
  if (cond === "clear") return "clear";
  if (cond === "partly" || cond === "partly-cloudy") return "partly-cloudy";
  if (cond === "cloudy") return "cloudy";
  if (cond === "rain") return "rain";
  if (cond === "snow" || cond === "mixed") return "snow";
  if (cond === "storm") return "storm";
  if (cond === "fog") return "fog";
  return null;
}

export function skyBlueAssetName(time, weather, shape = "wide") {
  const mappedTime = skyBlueTime(time);
  if (!mappedTime || !weather) return null;
  const mappedWeather = mapConditionToSky(weather);
  if (!mappedWeather) return null;
  const mappedShape = shape === "tall" ? "tall" : "wide";
  return `blue-${mappedTime}-${mappedWeather}-${mappedShape}`;
}

export function skyBlueAssetUrl(time, weather, shape = "wide") {
  const name = skyBlueAssetName(time, weather, shape);
  return name ? `./img/sky/${name}.webp` : null;
}

// Legacy alias kept returning the Look H asset name so callers never load parchment/plum assets.
export function skyPaintingName(time, weather, shape = "wide") {
  return skyBlueAssetName(time, weather, shape);
}

export function skyPaintingUrl(time, weather, shape = "wide") {
  return skyBlueAssetUrl(time, weather, shape);
}

export function buildSkyStyle(time, weather, shape = "wide") {
  const blueTime = skyBlueTime(time) ?? "day";
  const isNight = blueTime === "night";
  const mappedWeather = mapConditionToSky(weather);
  const assetNameWide = skyBlueAssetName(time, mappedWeather, "wide");
  const assetNameTall = skyBlueAssetName(time, mappedWeather, "tall");
  const assetName = shape === "tall" ? assetNameTall : assetNameWide;
  const assetUrlWide = assetNameWide ? `./img/sky/${assetNameWide}.webp` : null;
  const assetUrlTall = assetNameTall ? `./img/sky/${assetNameTall}.webp` : null;
  const assetUrl = shape === "tall" ? assetUrlTall : assetUrlWide;
  const pageBottom = isNight ? CEDAR_THEME.navyDeep : CEDAR_THEME.navy;
  const backgroundCss = isNight ? NIGHT_SKY_GRADIENT : DAY_SKY_GRADIENT;

  return {
    time,
    blueTime,
    isNight,
    weather: mappedWeather,
    assetName,
    assetUrl,
    assetNameWide,
    assetUrlWide,
    assetNameTall,
    assetUrlTall,
    painting: assetName,
    paintingUrl: assetUrl,
    top: isNight ? CEDAR_THEME.nightGradientTop : CEDAR_THEME.dayGradientTop,
    middle: isNight ? CEDAR_THEME.nightGradientMid : CEDAR_THEME.dayGradientMid,
    base: pageBottom,
    pageBottom,
    headerInk: "#FFFFFF",
    headerBackdrop: isNight ? "rgba(5, 14, 36, 0.56)" : "rgba(8, 26, 58, 0.52)",
    cardOpacity: isNight ? 0.68 : 0.76,
    backgroundCss,
  };
}

export const CALM_SKY = buildSkyStyle("day", null);

export function skyStyleFor(forecast, now, living = true, shape = "wide") {
  if (!living) return CALM_SKY;
  if (!forecast) return CALM_SKY;
  const time = skyTimeAt(now, forecast.place);
  const weather = skyWeatherFrom(forecast, now);
  return buildSkyStyle(time, weather, shape);
}

// MARK: Night fallback stars and moon SVG (no code clouds)

const STARS = [
  [22, 18, 1.3], [58, 36, 1], [96, 15, 1.5], [134, 58, 1], [168, 24, 1.3], [198, 68, 0.9], [214, 14, 1.1],
  [262, 26, 1.0], [300, 18, 1.3], [322, 72, 1], [352, 15, 1.2], [381, 38, 1.4], [150, 76, 1], [14, 118, 1.1],
  [376, 144, 1], [44, 156, 0.9], [244, 96, 1.1], [312, 128, 0.9],
];

export function renderNightSkyFallbackSvg(width = 390, layer = "sky") {
  const frameW = 390;
  const scale = Math.min(Math.max(1, width) / frameW, 1.6);
  const totalW = Math.max(1, width) / scale;
  const tiles = Math.ceil(totalW / frameW - 1e-9);
  const mx = totalW * 0.78;
  const my = 62;
  const parts = [];

  for (let t = 0; t < tiles; t++) {
    const ox = t * frameW;
    parts.push(`<g fill="#FFFFFF" opacity="0.85">${STARS.map(
      ([x, y, r]) => `<circle cx="${ox + x}" cy="${y}" r="${r}"/>`
    ).join("")}</g>`);
  }

  parts.push(`<g class="sky-moon-group">
    <circle cx="${mx.toFixed(1)}" cy="${my}" r="48" fill="#C9D6FF" opacity="0.10"/>
    <circle cx="${mx.toFixed(1)}" cy="${my}" r="28" fill="#DCE6FF" opacity="0.18"/>
    <defs><mask id="${layer}-moon-mask">
      <rect x="${(mx - 30).toFixed(1)}" y="${my - 30}" width="60" height="60" fill="white"/>
      <circle cx="${(mx + 8).toFixed(1)}" cy="${my - 9}" r="14" fill="black"/>
    </mask></defs>
    <circle cx="${mx.toFixed(1)}" cy="${my}" r="16" fill="#F6F2DE" mask="url(#${layer}-moon-mask)"/>
  </g>`);

  return `<svg class="sky-layer" viewBox="0 0 ${totalW.toFixed(1)} 340" preserveAspectRatio="xMinYMin meet" aria-hidden="true">${parts.join("")}</svg>`;
}

export function renderSkyLayerSvg(sky, width = 390, layer = "sky") {
  if (!sky) return "";
  const isNight = sky.isNight ?? skyBlueTime(sky.time) === "night";
  if (!isNight) return "";
  return renderNightSkyFallbackSvg(width, layer);
}
