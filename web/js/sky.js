// Palette, G2 theme tokens, source colours and living sky (paintings + weather layer).
// Mirrors ios/ForecastShared/Theme/CedarSkyTheme.swift, Palette.swift, LivingSky.swift and SkyView.swift.

import { solarTimes } from "./astronomy.js";

export const CEDAR_THEME = Object.freeze({
  paper: "#F6EEDF",
  plum: "#2E1730",
  cedar: "#0F3B2E",
  nightAccent: "#F2B79A",
  warning: "#C2410C",
  dayWaveTint: "#12343B",
  nightWaveTint: "#2E1730",
  dayWaveOpacity: 0.30,
  nightWaveOpacity: 0.35,
  agedReadingOpacity: 0.94,
});

export const SKY_TIMES = Object.freeze(["dawn", "day", "dusk", "night"]);
export const SKY_WEATHERS = Object.freeze([
  "clear",
  "partly-cloudy",
  "cloudy",
  "rain",
  "snow",
  "fog",
  "storm",
]);

export function g2TierColor(tier, night = false) {
  if (tier === "High") return night ? "#47E596" : "#008555";
  if (tier === "Medium") return night ? "#FFC44A" : "#B46500";
  if (tier === "Low") return night ? "#FF646E" : "#CC313F";
  return night ? CEDAR_THEME.paper : CEDAR_THEME.cedar;
}

export function cedarSkyTheme(placeOrOpts, now = new Date()) {
  let night = false;
  if (placeOrOpts && typeof placeOrOpts.night === "boolean") {
    night = placeOrOpts.night;
  } else if (placeOrOpts && typeof placeOrOpts.lat === "number" && typeof placeOrOpts.lon === "number") {
    night = skyTimeAt(now, placeOrOpts) === "night";
  }
  const surface = night ? CEDAR_THEME.plum : CEDAR_THEME.paper;
  const ink = night ? CEDAR_THEME.paper : CEDAR_THEME.cedar;
  const accent = night ? CEDAR_THEME.nightAccent : CEDAR_THEME.cedar;
  const waveTint = night ? CEDAR_THEME.nightWaveTint : CEDAR_THEME.dayWaveTint;
  const waveOpacity = night ? CEDAR_THEME.nightWaveOpacity : CEDAR_THEME.dayWaveOpacity;
  return {
    night,
    themeClass: night ? "theme-night" : "theme-day",
    surface,
    ink,
    accent,
    warning: CEDAR_THEME.warning,
    waveTint,
    waveOpacity,
    agedReadingOpacity: CEDAR_THEME.agedReadingOpacity,
    text(wave) {
      return wave ? CEDAR_THEME.paper : ink;
    },
    ring(tier) {
      return g2TierColor(tier, night);
    },
  };
}

export const PALETTE = {
  card: "#13403F",
  cardInner: "#0C2C2D",
  rowOpen: "#184B4A",
  detail: "#1C5250",
  ink: "#0A2A2B",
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
  heroPanel: "#0D3030",
  testedBaseline: "#103738",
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

export function fixPillColors(direction) {
  if (direction === "up") return { fill: "#FFE8DC", ink: "#8A3510" };
  if (direction === "down") return { fill: "#E4EEFB", ink: "#174EA8" };
  return { fill: "#EEF3FA", ink: PALETTE.ink };
}

export const SKY_TABLE = {
  dawn: {
    clear:  { top: "#7FA6E6", middle: "#F6BFB0", base: "#FFF3EA", glow: "rgba(255,196,140,0.85)", gx: "14%", gy: "80px" },
    cloudy: { top: "#8899C9", middle: "#E3C3C8", base: "#FBF1EE", glow: "rgba(255,205,170,0.55)", gx: "14%", gy: "80px" },
    rain:   { top: "#5C8DB9", middle: "#BFD3DA", base: "#F2F5F3", glow: "rgba(255,190,170,0.50)", gx: "14%", gy: "80px" },
    snow:   { top: "#A0B3E8", middle: "#EFD2DE", base: "#FCF7FB", glow: "rgba(255,210,190,0.60)", gx: "14%", gy: "80px" },
    storm:  { top: "#4D4B9C", middle: "#C28CB4", base: "#F7EBF0", glow: "rgba(255,185,120,0.70)", gx: "86%", gy: "70px" },
    fog:    { top: "#C3C7DD", middle: "#F1DBD5", base: "#FBF6F1", glow: "rgba(255,225,190,0.70)", gx: "50%", gy: "60px" },
  },
  day: {
    clear:  { top: "#58A6F0", middle: "#A8D2F7", base: "#EAF3FC", glow: "rgba(255,240,180,0.80)", gx: "67%", gy: "36px" },
    cloudy: { top: "#87A5D6", middle: "#C2D5EC", base: "#EEF3F9", glow: "rgba(255,255,255,0.50)", gx: "67%", gy: "36px" },
    rain:   { top: "#4E93B8", middle: "#9DCFD6", base: "#E7F4F2", glow: "rgba(220,250,245,0.45)", gx: "67%", gy: "36px" },
    snow:   { top: "#9AB6EC", middle: "#D8E3FA", base: "#F6F8FF", glow: "rgba(255,255,255,0.70)", gx: "67%", gy: "36px" },
    storm:  { top: "#4A4A9E", middle: "#8D7CC9", base: "#F0EBFB", glow: "rgba(255,190,120,0.65)", gx: "86%", gy: "70px" },
    fog:    { top: "#B7C5DA", middle: "#E3E3EC", base: "#F8F5F2", glow: "rgba(255,245,200,0.75)", gx: "60%", gy: "50px" },
  },
  dusk: {
    clear:  { top: "#3E4FA6", middle: "#C27FB0", base: "#FFE7D8", glow: "rgba(255,165,110,0.85)", gx: "62%", gy: "90px" },
    cloudy: { top: "#46538F", middle: "#A98AB0", base: "#F5E8E6", glow: "rgba(255,170,130,0.55)", gx: "62%", gy: "90px" },
    rain:   { top: "#2F5A7A", middle: "#719FAF", base: "#E4F0EF", glow: "rgba(255,180,140,0.45)", gx: "62%", gy: "90px" },
    snow:   { top: "#4F5FA6", middle: "#BAA7D7", base: "#F4F0FB", glow: "rgba(255,190,170,0.55)", gx: "62%", gy: "90px" },
    storm:  { top: "#2D2A6E", middle: "#7A5AA6", base: "#EEE5F6", glow: "rgba(255,170,100,0.70)", gx: "86%", gy: "70px" },
    fog:    { top: "#6E7396", middle: "#CFB9C5", base: "#F7EFEC", glow: "rgba(255,190,150,0.60)", gx: "60%", gy: "70px" },
  },
  night: {
    clear:  { top: "#060E28", middle: "#11245C", base: "#0D193D", glow: "rgba(170,195,255,0.35)", gx: "66%", gy: "40px" },
    cloudy: { top: "#0D1633", middle: "#1F2D57", base: "#111C3F", glow: "rgba(150,170,230,0.22)", gx: "66%", gy: "40px" },
    rain:   { top: "#091D31", middle: "#174458", base: "#0C2135", glow: "rgba(120,220,230,0.18)", gx: "66%", gy: "40px" },
    snow:   { top: "#131A44", middle: "#2B3A7B", base: "#10183F", glow: "rgba(200,215,255,0.30)", gx: "66%", gy: "40px" },
    storm:  { top: "#110C31", middle: "#2E1F62", base: "#110E34", glow: "rgba(255,160,90,0.35)", gx: "86%", gy: "70px" },
    fog:    { top: "#1A2040", middle: "#353D66", base: "#141A38", glow: "rgba(210,215,240,0.22)", gx: "60%", gy: "50px" },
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

export function skyPaintingName(time, weather) {
  if (!time || !weather || !SKY_TIMES.includes(time)) return null;
  const mapped = mapConditionToSky(weather);
  if (!mapped) return null;
  return `sky-${time}-${mapped}`;
}

export function skyPaintingUrl(time, weather) {
  const name = skyPaintingName(time, weather);
  return name ? `./img/sky/${name}.webp` : null;
}

export function buildSkyStyle(time, weather) {
  const mappedWeather = mapConditionToSky(weather);
  const tableKey = mappedWeather === "partly-cloudy" ? "clear" : (mappedWeather ?? "clear");
  const row = SKY_TABLE[time]?.[tableKey] ?? SKY_TABLE.day.clear;
  const painting = skyPaintingName(time, mappedWeather);
  const paintingUrl = painting ? `./img/sky/${painting}.webp` : null;

  // Header ink contrast check across top..middle band (matches LivingSky.swift)
  const topRgb = hexToRgb(row.top);
  const midRgb = hexToRgb(row.middle);
  const whiteRgb = [255, 255, 255];
  const inkRgb = hexToRgb(PALETTE.ink);
  let minWhite = 21;
  let minInk = 21;
  for (let i = 0; i <= 10; i++) {
    const f = i / 10;
    const sample = [
      topRgb[0] + (midRgb[0] - topRgb[0]) * f,
      topRgb[1] + (midRgb[1] - topRgb[1]) * f,
      topRgb[2] + (midRgb[2] - topRgb[2]) * f,
    ];
    minWhite = Math.min(minWhite, contrastRatio(whiteRgb, sample));
    minInk = Math.min(minInk, contrastRatio(inkRgb, sample));
  }
  const whiteInk = minWhite >= minInk;

  return {
    time,
    weather: mappedWeather,
    painting,
    paintingUrl,
    ...row,
    headerInk: whiteInk ? "#FFFFFF" : PALETTE.ink,
    headerBackdrop: whiteInk ? "rgba(10, 42, 43, 0.50)" : "rgba(255, 255, 255, 0.62)",
    cardOpacity: time === "night" ? 0.5 : 0.76,
    // Matches SkyView.swift: top at 0, middle at 170 pt, base at 640 pt, plus radial glow.
    backgroundCss: `radial-gradient(210px 210px at ${row.gx} ${row.gy}, ${row.glow} 0%, transparent 100%), linear-gradient(180deg, ${row.top} 0px, ${row.middle} 170px, ${row.base} 640px)`,
  };
}

export const CALM_SKY = buildSkyStyle("day", null);

export function skyStyleFor(forecast, now, living = true) {
  if (!living) return CALM_SKY;
  if (!forecast) return CALM_SKY;
  const time = skyTimeAt(now, forecast.place);
  const weather = skyWeatherFrom(forecast, now);
  return buildSkyStyle(time, weather);
}

// MARK: Living sky weather layer SVG (mirrors SkyView.swift SkyLayer)

const STARS = [
  [22, 12, 1.3], [58, 30, 1], [96, 9, 1.5], [134, 52, 1], [168, 18, 1.3], [198, 62, 0.9], [214, 8, 1.1],
  [300, 12, 1.3], [322, 66, 1], [352, 9, 1.2], [381, 32, 1.4], [150, 70, 1], [8, 118, 1.1], [383, 150, 1],
  [7, 232, 1], [384, 300, 1.2], [9, 380, 0.9], [381, 440, 1],
];
const FEW_STARS = [[58, 30, 1], [168, 18, 1.3], [322, 66, 1], [381, 32, 1.3]];
const CLOUDS = [[-30, 96, 180], [236, 84, 174]];
const BIG_CLOUDS = [[110, 66, 150], [-40, 48, 152], [290, 40, 130]];
const DROPS = [
  [30, 10], [80, 40], [130, 4], [176, 30], [224, 12], [270, 44], [318, 20], [362, 50], [8, 90], [384, 100],
  [54, 70], [200, 70], [110, 60], [296, 74], [6, 170], [386, 200], [8, 260], [384, 300], [6, 360], [386, 420],
  [150, 24], [344, 8],
];
const FLAKES = [
  [24, 14, 2.6], [70, 44, 2], [118, 8, 3], [160, 36, 2.2], [206, 60, 2.6], [240, 16, 2], [288, 40, 3],
  [332, 10, 2.2], [372, 54, 2.6], [98, 74, 2], [260, 78, 2.2], [150, 66, 1.8], [8, 110, 2.2], [384, 140, 2.6],
  [6, 210, 2], [384, 260, 2.4], [8, 330, 2.6], [382, 390, 2],
];
const FOG_BANDS = [
  [-60, 26, 300, 16], [140, 54, 320, 14], [-40, 86, 280, 14], [170, 118, 300, 12], [-50, 150, 260, 12],
];

function cloudSvg(x, y, w, fill, opacity) {
  return `<g fill="${fill}" opacity="${opacity}">
    <rect x="${x}" y="${y - 22}" width="${w}" height="22" rx="11"/>
    <ellipse cx="${(x + w * 0.29).toFixed(1)}" cy="${(y - 24).toFixed(1)}" rx="${(w * 0.17).toFixed(1)}" ry="20"/>
    <ellipse cx="${(x + w * 0.54).toFixed(1)}" cy="${(y - 31).toFixed(1)}" rx="${(w * 0.20).toFixed(1)}" ry="25"/>
    <ellipse cx="${(x + w * 0.77).toFixed(1)}" cy="${(y - 22).toFixed(1)}" rx="${(w * 0.15).toFixed(1)}" ry="18"/>
  </g>`;
}

export function renderSkyLayerSvg(sky, width = 390, layer = "sky") {
  if (!sky || !sky.weather) return "";
  const night = sky.time === "night";
  const w = sky.weather;
  const o = { sun: 0, moon: 0, stars: 0, fewStars: 0, clouds: 0, bigClouds: 0, rain: 0, snow: 0, fog: 0 };
  if (w === "clear" || w === "partly-cloudy") {
    if (night) { o.moon = 1; o.stars = 1; } else { o.sun = 1; o.clouds = 0.5; }
  } else if (w === "cloudy") {
    o.clouds = night ? 0.22 : 0.7; o.bigClouds = night ? 0.18 : 0.6;
    if (night) o.fewStars = 0.8;
  } else if (w === "rain") {
    o.clouds = night ? 0.16 : 0.45; o.bigClouds = night ? 0.12 : 0.35; o.rain = night ? 0.45 : 0.6;
  } else if (w === "snow") {
    o.clouds = night ? 0.16 : 0.55; o.bigClouds = night ? 0.12 : 0.4; o.snow = night ? 0.9 : 1;
  } else if (w === "storm") {
    o.clouds = night ? 0.14 : 0.3; o.bigClouds = night ? 0.14 : 0.32; o.rain = night ? 0.4 : 0.55;
  } else if (w === "fog") {
    o.fog = 1;
    if (night) o.moon = 0.35; else o.sun = 0.5;
  }

  // SkyTiling: cap the main window scale, repeat from the left, and draw the lights once.
  const frameW = 390;
  const scale = Math.min(Math.max(1, width) / frameW, 1.6);
  const totalW = Math.max(1, width) / scale;
  const tiles = Math.ceil(totalW / frameW - 1e-9);
  const sunPos = sky.time === "dawn" ? [206, 44] : sky.time === "dusk" ? [246, 48] : [262, 38];
  const sunFill = sky.time === "dawn" ? "#FFD3A0" : sky.time === "dusk" ? "#FFB487" : "#FFE27A";
  const cloudFill = night ? "#B9C6EE" : w === "storm" ? "#F3EEFF" : "#FFFFFF";
  const rainColor = night ? "#9FE3EA" : "#FFFFFF";

  // Position sun/moon once at ~67% across the full width (matching SkyTiling.sunShift).
  const sunX = (totalW * 262) / frameW - (262 - sunPos[0]);
  const parts = [];

  if (o.sun > 0) {
    parts.push(`<g opacity="${o.sun}">
      <circle cx="${sunX.toFixed(1)}" cy="${sunPos[1]}" r="48" fill="#FFF6D6" opacity="0.30"/>
      <circle cx="${sunX.toFixed(1)}" cy="${sunPos[1]}" r="32" fill="#FFF3C8" opacity="0.45"/>
      <circle cx="${sunX.toFixed(1)}" cy="${sunPos[1]}" r="20" fill="${sunFill}"/>
    </g>`);
  }
  if (o.moon > 0) {
    const mx = sunX - 6;
    parts.push(`<g opacity="${o.moon}">
      <circle cx="${mx.toFixed(1)}" cy="44" r="42" fill="#C9D6FF" opacity="0.12"/>
      <defs><mask id="${layer}-moon-mask">
        <rect x="${(mx - 30).toFixed(1)}" y="10" width="60" height="60" fill="white"/>
        <circle cx="${(mx + 4).toFixed(1)}" cy="32" r="14" fill="black"/>
      </mask></defs>
      <circle cx="${(mx - 5).toFixed(1)}" cy="41" r="15" fill="#FFF0C2" mask="url(#${layer}-moon-mask)"/>
    </g>`);
  }

  for (let t = 0; t < tiles; t++) {
    const ox = t * frameW;
    if (o.stars > 0) {
      parts.push(`<g fill="#FFFFFF" opacity="${o.stars}">${STARS.map(
        ([x, y, r]) => `<circle cx="${ox + x}" cy="${y}" r="${r}"/>`
      ).join("")}</g>`);
    }
    if (o.fewStars > 0) {
      parts.push(`<g fill="#FFFFFF" opacity="${o.fewStars}">${FEW_STARS.map(
        ([x, y, r]) => `<circle cx="${ox + x}" cy="${y}" r="${r}"/>`
      ).join("")}</g>`);
    }
    if (o.clouds > 0) {
      parts.push(`<g class="sky-clouds-a">${CLOUDS.map(
        ([x, y, cw]) => cloudSvg(ox + x, y, cw, cloudFill, o.clouds)
      ).join("")}</g>`);
    }
    if (o.bigClouds > 0) {
      parts.push(`<g class="sky-clouds-b">${BIG_CLOUDS.map(
        ([x, y, cw]) => cloudSvg(ox + x, y, cw, cloudFill, o.bigClouds)
      ).join("")}</g>`);
    }
    if (o.rain > 0) {
      const streaksA = DROPS.map(
        ([x, y]) => `M ${ox + x} ${y} l -3 10`
      ).join(" ");
      const streaksB = DROPS.map(
        ([x, y]) => `M ${ox + x + 16} ${y + 26} l -3 10`
      ).join(" ");
      parts.push(`<g stroke="${rainColor}" stroke-width="2" stroke-linecap="round" opacity="${o.rain}">
        <path class="sky-rain-a" d="${streaksA}"/>
        <path class="sky-rain-b" d="${streaksB}"/>
      </g>`);
    }
    if (o.snow > 0) {
      parts.push(`<g fill="#FFFFFF" opacity="${o.snow}">
        <g class="sky-snow-a">${FLAKES.map(([x, y, r]) => `<circle cx="${ox + x}" cy="${y}" r="${r}"/>`).join("")}</g>
        <g class="sky-snow-b">${FLAKES.map(([x, y, r]) => `<circle cx="${ox + x + 20}" cy="${y + 34}" r="${r}"/>`).join("")}</g>
      </g>`);
    }
    if (o.fog > 0) {
      const fogFill = night ? "rgba(205,212,240,0.16)" : "rgba(255,255,255,0.50)";
      parts.push(`<g class="sky-fog" fill="${fogFill}" opacity="${o.fog}">${FOG_BANDS.map(
        ([x, y, bw, bh]) => `<rect x="${ox + x}" y="${y}" width="${bw}" height="${bh}" rx="${bh / 2}"/>`
      ).join("")}</g>`);
    }
  }

  return `<svg class="sky-layer" viewBox="0 0 ${totalW} 520" preserveAspectRatio="xMinYMin meet" aria-hidden="true">${parts.join("")}</svg>`;
}
