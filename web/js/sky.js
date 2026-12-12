// Palette, source colours and simplified CSS living sky.
// Mirrors ios/ForecastShared/Theme/Palette.swift and LivingSky.swift.

import { solarTimes } from "./astronomy.js";

export const PALETTE = {
  card: "#18386B",
  cardInner: "#10294F",
  rowOpen: "#1E4378",
  detail: "#22497F",
  ink: "#0F2A52",
  white: "#FFFFFF",
  textSecondary: "#EEF2F8",
  textBody: "#F2F6FB",
  link: "#FFFFFF",
  rain: "#8CC8FF",
  nowMarker: "#FFD166",
  warm: "#FFB37A",
  windTint: "#BFE3FF",
  pressureArrow: "#FF5C5C",
  noStationInfo: "#F2737B",
  tierHigh: "#3DD68C",
  tierMedium: "#FFC531",
  tierLow: "#FF8A5B",
  tierLowText: "#FFA07A",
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
  if (tier === "High") return { fill: "#E3F6EC", ink: "#155F39" };
  if (tier === "Medium") return { fill: "#FFF3CC", ink: "#6B4A00" };
  if (tier === "Low") return { fill: "#FFE8DC", ink: "#8A3510" };
  return { fill: "#EEF3FA", ink: PALETTE.ink };
}

const SKY_TABLE = {
  dawn: {
    clear:  { top: "#7FA6E6", middle: "#F6BFB0", base: "#FFF3EA", glow: "rgba(255,196,140,0.85)", gx: "14%", gy: "80px" },
    cloudy: { top: "#8899C9", middle: "#E3C3C8", base: "#FBF1EE", glow: "rgba(255,205,170,0.55)", gx: "14%", gy: "80px" },
    rain:   { top: "#5C8DB9", middle: "#BFD3DA", base: "#F2F5F3", glow: "rgba(255,190,170,0.50)", gx: "14%", gy: "80px" },
    snow:   { top: "#A0B3E8", middle: "#EFD2DE", base: "#FCF7FB", glow: "rgba(255,210,190,0.60)", gx: "14%", gy: "80px" },
  },
  day: {
    clear:  { top: "#58A6F0", middle: "#A8D2F7", base: "#EAF3FC", glow: "rgba(255,240,180,0.80)", gx: "67%", gy: "36px" },
    cloudy: { top: "#87A5D6", middle: "#C2D5EC", base: "#EEF3F9", glow: "rgba(255,255,255,0.50)", gx: "67%", gy: "36px" },
    rain:   { top: "#4E93B8", middle: "#9DCFD6", base: "#E7F4F2", glow: "rgba(220,250,245,0.45)", gx: "67%", gy: "36px" },
    snow:   { top: "#9AB6EC", middle: "#D8E3FA", base: "#F6F8FF", glow: "rgba(255,255,255,0.70)", gx: "67%", gy: "36px" },
  },
  dusk: {
    clear:  { top: "#3E4FA6", middle: "#C27FB0", base: "#FFE7D8", glow: "rgba(255,165,110,0.85)", gx: "62%", gy: "90px" },
    cloudy: { top: "#46538F", middle: "#A98AB0", base: "#F5E8E6", glow: "rgba(255,170,130,0.55)", gx: "62%", gy: "90px" },
    rain:   { top: "#2F5A7A", middle: "#719FAF", base: "#E4F0EF", glow: "rgba(255,180,140,0.45)", gx: "62%", gy: "90px" },
    snow:   { top: "#4F5FA6", middle: "#BAA7D7", base: "#F4F0FB", glow: "rgba(255,190,170,0.55)", gx: "62%", gy: "90px" },
  },
  night: {
    clear:  { top: "#060E28", middle: "#11245C", base: "#0D193D", glow: "rgba(170,195,255,0.35)", gx: "66%", gy: "40px" },
    cloudy: { top: "#0D1633", middle: "#1F2D57", base: "#111C3F", glow: "rgba(150,170,230,0.22)", gx: "66%", gy: "40px" },
    rain:   { top: "#091D31", middle: "#174458", base: "#0C2135", glow: "rgba(120,220,230,0.18)", gx: "66%", gy: "40px" },
    snow:   { top: "#131A44", middle: "#2B3A7B", base: "#10183F", glow: "rgba(200,215,255,0.30)", gx: "66%", gy: "40px" },
  },
};

function hexToRgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function relLuminance([r, g, b]) {
  const ch = (c) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b);
}

function contrastRatio(rgbA, rgbB) {
  const la = relLuminance(rgbA);
  const lb = relLuminance(rgbB);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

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
    const c = forecast.now.condition?.condition;
    if (c) return mapConditionToSky(c);
  }
  const current = forecast.hourlyStrip.find(
    (h) => h.time <= now && now.getTime() < h.time.getTime() + Math.max(h.hours, 1) * 3600_000
  );
  return current?.condition ? mapConditionToSky(current.condition) : null;
}

function mapConditionToSky(cond) {
  if (cond === "clear" || cond === "partly") return "clear";
  if (cond === "cloudy") return "cloudy";
  if (cond === "rain") return "rain";
  if (cond === "snow" || cond === "mixed") return "snow";
  return "clear";
}

export function skyStyleFor(forecast, now) {
  const time = forecast ? skyTimeAt(now, forecast.place) : "day";
  const weather = forecast ? skyWeatherFrom(forecast, now) : null;
  const row = SKY_TABLE[time][weather ?? "clear"];

  // Header ink contrast check across top..middle band (matches LivingSky.swift)
  const topRgb = hexToRgb(row.top);
  const midRgb = hexToRgb(row.middle);
  const whiteRgb = [255, 255, 255];
  const inkRgb = hexToRgb(PALETTE.ink);
  let minWhite = 21;
  let minNavy = 21;
  for (let i = 0; i <= 10; i++) {
    const f = i / 10;
    const sample = [
      topRgb[0] + (midRgb[0] - topRgb[0]) * f,
      topRgb[1] + (midRgb[1] - topRgb[1]) * f,
      topRgb[2] + (midRgb[2] - topRgb[2]) * f,
    ];
    minWhite = Math.min(minWhite, contrastRatio(whiteRgb, sample));
    minNavy = Math.min(minNavy, contrastRatio(inkRgb, sample));
  }
  const whiteInk = minWhite >= minNavy;

  return {
    time,
    weather,
    ...row,
    headerInk: whiteInk ? "#FFFFFF" : PALETTE.ink,
    headerBackdrop: whiteInk ? "rgba(15, 42, 82, 0.50)" : "rgba(255, 255, 255, 0.62)",
    cardOpacity: time === "night" ? 0.56 : 0.78,
    backgroundCss: `radial-gradient(ellipse 68% 42% at ${row.gx} ${row.gy}, ${row.glow} 0%, transparent 72%), linear-gradient(180deg, ${row.top} 0%, ${row.middle} 24%, ${row.base} 88%)`,
  };
}
