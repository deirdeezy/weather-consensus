// Inline SVG icons authored for Cedar Sky (MIT licence, see web/CREDITS.md).
// No SF Symbols are used. Weather colours follow ios/ForecastShared/Screens/ConditionViews.swift:
// sun #FFC531, moon #FFE08A, cloud #E3ECF7, greyCloud #B9C6D8, drop #6FB8FF, flakes #FFFFFF.

export const ICON_COLORS = {
  sun: "#FFC531",
  moon: "#FFE08A",
  cloud: "#E3ECF7",
  greyCloud: "#B9C6D8",
  drop: "#6FB8FF",
  white: "#FFFFFF",
};

const CLOUD_PATH =
  "M18.5 18.5H6.8a4.3 4.3 0 0 1-.4-8.58A5.7 5.7 0 0 1 17.4 8.2a3.8 3.8 0 0 1 1.1 10.3z";

export function brandCirclesSvg(size = 38) {
  return `<svg width="${size}" height="${size}" viewBox="210 208 604 604" aria-hidden="true" class="brand-circles">
    <g style="isolation: isolate">
      <circle cx="406" cy="418" r="196" fill="#FFC531" style="mix-blend-mode: screen"/>
      <circle cx="618" cy="418" r="196" fill="#FF6B6B" style="mix-blend-mode: screen"/>
      <circle cx="512" cy="602" r="196" fill="#3FC8F0" style="mix-blend-mode: screen"/>
    </g>
  </svg>`;
}

export function consensusRingsSvg(size = 18) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 28 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
    <circle cx="9" cy="9" r="6"/>
    <circle cx="19" cy="9" r="6"/>
    <circle cx="14" cy="16" r="6"/>
  </svg>`;
}

export function uiIcon(name, size = 16, className = "") {
  const cls = className ? ` class="${className}"` : "";
  const strokeWidth = { "arrow-up": 2.6, "arrow-down": 2.6, "snowflake": 2.1, "check": 2.6, "menu": 2.2, "arrow-right": 2.4, "percent": 2.2 }[name] ?? 2;
  const common = `width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${strokeWidth}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"${cls}`;
  switch (name) {
    case "pin":
      return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"${cls}><path d="M21.8 2.2Q22.6 3 22 4.6L14.3 21Q13.2 23.5 12 21L10 14 3 12Q0.5 10.8 3 9.7L19.4 2Q21 1.4 21.8 2.2Z"/></svg>`;
    case "pin-circle":
      return `<svg ${common}><circle cx="12" cy="12" r="9"/><polygon points="10.5 13.5 9 18 17 7 6 12 10.5 13.5" fill="currentColor" stroke="none"/></svg>`;
    case "pin-circle-filled":
      return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"${cls}><circle cx="12" cy="12" r="10"/><polygon points="10.8 13.2 9.4 17.2 16.5 7.5 6.8 11.8 10.8 13.2" fill="#0A2A2B"/></svg>`;
    case "search":
      return `<svg ${common}><circle cx="11" cy="11" r="7"/><line x1="20" y1="20" x2="16.2" y2="16.2"/></svg>`;
    case "x-circle":
      return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"${cls}><circle cx="12" cy="12" r="10" opacity="0.25"/><path d="M15 9l-6 6M9 9l6 6" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>`;
    case "info":
      return `<svg ${common}><circle cx="12" cy="12" r="9.5"/><line x1="12" y1="11" x2="12" y2="16.5"/><circle cx="12" cy="7.5" r="0.9" fill="currentColor" stroke="none"/></svg>`;
    case "info-bold":
      return `<svg ${common}><circle cx="12" cy="2.6" r="2.3" fill="currentColor" stroke="none"/><path d="M7.5 10h5v12M7 22h10" stroke-width="3"/></svg>`;
    case "info-filled":
      return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true"${cls}><circle cx="12" cy="12" r="10" fill="currentColor"/><rect x="11" y="10.5" width="2" height="6.2" rx="1" fill="#0A2A2B"/><circle cx="12" cy="7.4" r="1.2" fill="#0A2A2B"/></svg>`;
    case "clock":
      return `<svg ${common}><circle cx="12" cy="12" r="9.5"/><polyline points="12 7 12 12 15.5 14"/></svg>`;
    case "chevron-down":
      return `<svg ${common}><polyline points="6 9 12 15 18 9"/></svg>`;
    case "chevron-up":
      return `<svg ${common}><polyline points="6 15 12 9 18 15"/></svg>`;
    case "chevron-right":
      return `<svg ${common}><polyline points="9 6 15 12 9 18"/></svg>`;
    case "arrow-up":
      return `<svg ${common}><line x1="12" y1="19" x2="12" y2="5"/><polyline points="6 11 12 5 18 11"/></svg>`;
    case "arrow-down":
      return `<svg ${common}><line x1="12" y1="5" x2="12" y2="19"/><polyline points="6 13 12 19 18 13"/></svg>`;
    case "drop":
      return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"${cls}><path d="M12 2.5C12 2.5 5.5 10.2 5.5 14.8a6.5 6.5 0 0 0 13 0C18.5 10.2 12 2.5 12 2.5z"/></svg>`;
    case "snowflake":
      return `<svg ${common}><line x1="12" y1="3" x2="12" y2="21"/><line x1="4.2" y1="7.5" x2="19.8" y2="16.5"/><line x1="19.8" y1="7.5" x2="4.2" y2="16.5"/><polyline points="9.5 5 12 7.5 14.5 5"/><polyline points="9.5 19 12 16.5 14.5 19"/></svg>`;
    case "wind":
      return `<svg ${common}><path d="M3 8h11a2.5 2.5 0 1 0-2.4-3.2"/><path d="M3 13h15a2.5 2.5 0 1 1-2.4 3.2"/><path d="M3 18h8a2 2 0 1 1-1.9 2.6"/></svg>`;
    case "sun-small":
      return `<svg ${common}><circle cx="12" cy="12" r="4" fill="currentColor"/><line x1="12" y1="2.5" x2="12" y2="5"/><line x1="12" y1="19" x2="12" y2="21.5"/><line x1="2.5" y1="12" x2="5" y2="12"/><line x1="19" y1="12" x2="21.5" y2="12"/><line x1="5.3" y1="5.3" x2="7.1" y2="7.1"/><line x1="16.9" y1="16.9" x2="18.7" y2="18.7"/><line x1="18.7" y1="5.3" x2="16.9" y2="7.1"/><line x1="7.1" y1="16.9" x2="5.3" y2="18.7"/></svg>`;
    case "sunrise":
      return `<svg ${common}><path d="M12 3v5M8.5 6.5L12 3l3.5 3.5"/><path d="M5 17a7 7 0 0 1 14 0"/><line x1="2.5" y1="17" x2="21.5" y2="17"/></svg>`;
    case "sunset":
      return `<svg ${common}><path d="M12 8V3M8.5 4.5L12 8l3.5-3.5"/><path d="M5 17a7 7 0 0 1 14 0"/><line x1="2.5" y1="17" x2="21.5" y2="17"/></svg>`;
    case "gauge":
      return `<svg ${common}><path d="M5 17a8 8 0 1 1 14 0"/><line x1="12" y1="14" x2="16" y2="9"/><circle cx="12" cy="14" r="1.5" fill="currentColor"/></svg>`;
    case "rain-cloud":
      return `<svg ${common}><path d="M17.5 14.5H7.2a3.7 3.7 0 0 1-.4-7.38A5 5 0 0 1 16.5 5.6a3.3 3.3 0 0 1 1 8.9z"/><line x1="9" y1="18" x2="8" y2="21"/><line x1="13" y1="18" x2="12" y2="21"/><line x1="17" y1="18" x2="16" y2="21"/></svg>`;
    case "fog":
      return `<svg ${common}><path d="M17.5 13H7.2a3.5 3.5 0 0 1-.3-7A4.8 4.8 0 0 1 16.3 4.8a3.2 3.2 0 0 1 1.2 8.2z" fill="currentColor" stroke="none"/><line x1="4" y1="16.5" x2="20" y2="16.5"/><line x1="6" y1="20" x2="18" y2="20"/></svg>`;
    case "alert-triangle":
      return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"${cls}><path d="M10.3 3.6L2.1 18.2A2 2 0 0 0 3.8 21h16.4a2 2 0 0 0 1.7-2.8L13.7 3.6a2 2 0 0 0-3.4 0z"/><rect x="11" y="9" width="2" height="5.5" rx="1" fill="#1A1A1A" class="alert-cutout"/><circle cx="12" cy="17.2" r="1.2" fill="#1A1A1A" class="alert-cutout"/></svg>`;
    case "alert-circle":
      return `<svg ${common}><circle cx="12" cy="12" r="9.5"/><line x1="12" y1="8" x2="12" y2="13"/><circle cx="12" cy="16.5" r="0.9" fill="currentColor" stroke="none"/></svg>`;
    case "summary":
      return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"${cls}><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3h11A2.5 2.5 0 0 1 20 5.5v9a2.5 2.5 0 0 1-2.5 2.5H9l-4.5 3.5V17A2.5 2.5 0 0 1 4 14.5v-9z"/><rect x="7.5" y="7.5" width="9" height="1.8" rx="0.9" fill="#0A2A2B"/><rect x="7.5" y="11" width="6.5" height="1.8" rx="0.9" fill="#0A2A2B"/></svg>`;
    case "check":
      return `<svg ${common}><polyline points="5 12.5 10 17.5 19 7"/></svg>`;
    case "waves":
      return `<svg ${common}><path d="M2 8c2-2 4-2 6 0s4 2 6 0 4-2 6 0"/><path d="M2 14c2-2 4-2 6 0s4 2 6 0 4-2 6 0"/><path d="M2 20c2-2 4-2 6 0s4 2 6 0 4-2 6 0"/></svg>`;
    case "nav-weather":
      return `<svg ${common}><path d="M17.5 18H7a4.5 4.5 0 0 1-.4-8.98A5.5 5.5 0 0 1 17.2 7.8a3.8 3.8 0 0 1 .3 10.2z"/></svg>`;
    case "nav-radar":
      return `<svg ${common}><circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="1" fill="currentColor" stroke="none"/><line x1="12" y1="2" x2="12" y2="5.5"/><line x1="12" y1="18.5" x2="12" y2="22"/><line x1="2" y1="12" x2="5.5" y2="12"/><line x1="18.5" y1="12" x2="22" y2="12"/></svg>`;
    case "nav-consensus":
      return `<svg width="${size}" height="${size}" viewBox="210 208 604 604" aria-hidden="true"${cls}><g style="isolation: isolate"><circle cx="406" cy="418" r="196" fill="#FFC531" style="mix-blend-mode: screen"/><circle cx="618" cy="418" r="196" fill="#FF6B6B" style="mix-blend-mode: screen"/><circle cx="512" cy="602" r="196" fill="#3FC8F0" style="mix-blend-mode: screen"/></g></svg>`;
    case "nav-marine":
      return `<svg ${common}><path d="M2.5 8c2-2 4-2 6 0s4 2 6 0 4-2 6 0"/><path d="M2.5 13c2-2 4-2 6 0s4 2 6 0 4-2 6 0"/><path d="M2.5 18c2-2 4-2 6 0s4 2 6 0 4-2 6 0"/></svg>`;
    case "nav-places":
      return `<svg ${common}><path d="M12 21s-6.5-5.4-6.5-10.5a6.5 6.5 0 1 1 13 0C18.5 15.6 12 21 12 21z"/><circle cx="12" cy="10.5" r="2.3"/></svg>`;
    case "weather-tab":
      return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"${cls}><circle cx="15.5" cy="8.5" r="4" opacity="0.75"/><path d="M16.5 18.5H6.5a3.8 3.8 0 0 1-.4-7.56A5.2 5.2 0 0 1 16.2 9.5a3.4 3.4 0 0 1 .3 9z"/></svg>`;
    case "external":
      return `<svg ${common}><path d="M4 20 20 4M6 4h14v14" stroke-width="3"/></svg>`;
    case "star":
      return `<svg ${common}><polygon points="12 3 14.8 8.8 21 9.7 16.5 14 17.6 20.2 12 17.3 6.4 20.2 7.5 14 3 9.7 9.2 8.8 12 3"/></svg>`;
    case "star-filled":
      return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"${cls}><polygon points="12 3 14.8 8.8 21 9.7 16.5 14 17.6 20.2 12 17.3 6.4 20.2 7.5 14 3 9.7 9.2 8.8 12 3"/></svg>`;
    case "feedback":
      return `<svg ${common}><path d="M8 4h8a6 6 0 0 1 6 6v2a6 6 0 0 1-6 6h-5l-6 4v-5a6 6 0 0 1-3-5v-2a6 6 0 0 1 6-6Z"/><path d="M8 10h8M8 14h5"/></svg>`;
    case "close":
      return `<svg ${common}><line x1="6" y1="6" x2="18" y2="18"/><line x1="18" y1="6" x2="6" y2="18"/></svg>`;
    case "menu":
      return `<svg ${common}><line x1="4" y1="7" x2="20" y2="7"/><line x1="4" y1="12" x2="20" y2="12"/><line x1="4" y1="17" x2="20" y2="17"/></svg>`;
    case "chevron-left":
      return `<svg ${common}><polyline points="15 6 9 12 15 18"/></svg>`;
    case "arrow-right":
      return `<svg ${common}><line x1="5" y1="12" x2="19" y2="12"/><polyline points="13 6 19 12 13 18"/></svg>`;
    case "bell":
      return `<svg ${common}><path d="M18 8a6 6 0 1 0-12 0c0 7-3 8-3 8h18s-3-1-3-8"/><path d="M13.7 20a2 2 0 0 1-3.4 0"/></svg>`;
    case "shield":
      return `<svg ${common}><path d="M12 3l7 3v5c0 4.5-3 8.2-7 10-4-1.8-7-5.5-7-10V6l7-3z"/><polyline points="9 12 11 14 15 10"/></svg>`;
    case "help":
      return `<svg ${common}><circle cx="12" cy="12" r="9.5"/><path d="M9.5 9.2a2.6 2.6 0 0 1 5 .8c0 1.8-2.5 2.2-2.5 3.8"/><circle cx="12" cy="17.2" r="0.9" fill="currentColor" stroke="none"/></svg>`;
    case "book":
      return `<svg ${common}><path d="M5 4.5A2.5 2.5 0 0 1 7.5 2H19v18H7.5A2.5 2.5 0 0 0 5 22V4.5z"/><line x1="9" y1="7" x2="15" y2="7"/><line x1="9" y1="11" x2="14" y2="11"/></svg>`;
    case "hand":
      return `<svg ${common}><path d="M18 11V6a1.5 1.5 0 0 0-3 0v4"/><path d="M15 10V4.5a1.5 1.5 0 0 0-3 0V10"/><path d="M12 10V5.5a1.5 1.5 0 0 0-3 0V12"/><path d="M9 12V8.5a1.5 1.5 0 0 0-3 0V15a6 6 0 0 0 12 0v-4a1.5 1.5 0 0 0-3 0"/></svg>`;
    case "nosign":
      return `<svg ${common}><circle cx="12" cy="12" r="9"/><line x1="5.6" y1="5.6" x2="18.4" y2="18.4"/></svg>`;
    case "eye-slash":
      return `<svg ${common}><path d="M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6z"/><line x1="4" y1="4" x2="20" y2="20"/></svg>`;
    case "user":
      return `<svg ${common}><circle cx="12" cy="8" r="4"/><path d="M5 20a7 7 0 0 1 14 0"/></svg>`;
    case "chart-bar":
      return `<svg ${common}><rect x="4" y="13" width="3.5" height="7" rx="1"/><rect x="10.25" y="8" width="3.5" height="12" rx="1"/><rect x="16.5" y="4" width="3.5" height="16" rx="1"/></svg>`;
    case "calendar":
      return `<svg ${common}><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><line x1="3.5" y1="10" x2="20.5" y2="10"/><line x1="8" y1="3" x2="8" y2="7"/><line x1="16" y1="3" x2="16" y2="7"/></svg>`;
    case "sailboat":
      return `<svg ${common}><path d="M12 3v12"/><path d="M12 4l6.5 11H12"/><path d="M12 7L6.5 15H12"/><path d="M4 18h16l-2 3H6l-2-3z"/></svg>`;
    case "fish":
      return `<svg ${common}><path d="M4 12c3-4 8-5 13-2l3-2.5v9L17 14c-5 3-10 2-13-2z"/><circle cx="9" cy="11.5" r="0.9" fill="currentColor" stroke="none"/></svg>`;
    case "thermometer":
      return `<svg ${common}><path d="M14 14.8V5a2 2 0 0 0-4 0v9.8a3.5 3.5 0 1 0 4 0z"/></svg>`;
    case "radio":
      return `<svg ${common}><circle cx="12" cy="12" r="2" fill="currentColor" stroke="none"/><path d="M8.5 8.5a5 5 0 0 0 0 7"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M5.5 5.5a9.2 9.2 0 0 0 0 13"/><path d="M18.5 5.5a9.2 9.2 0 0 1 0 13"/></svg>`;
    case "map":
      return `<svg ${common}><polygon points="3 6 9 4 15 6 21 4 21 18 15 20 9 18 3 20 3 6"/><line x1="9" y1="4" x2="9" y2="18"/><line x1="15" y1="6" x2="15" y2="20"/></svg>`;
    case "list":
      return `<svg ${common}><line x1="8" y1="6" x2="20" y2="6"/><line x1="8" y1="12" x2="20" y2="12"/><line x1="8" y1="18" x2="20" y2="18"/><circle cx="4.5" cy="6" r="1" fill="currentColor" stroke="none"/><circle cx="4.5" cy="12" r="1" fill="currentColor" stroke="none"/><circle cx="4.5" cy="18" r="1" fill="currentColor" stroke="none"/></svg>`;
    case "cpu":
      return `<svg ${common}><rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9.5" y="10.5" width="5" height="5" rx="0.5"/><line x1="9" y1="3" x2="9" y2="6"/><line x1="15" y1="3" x2="15" y2="6"/><line x1="9" y1="18" x2="9" y2="21"/><line x1="15" y1="18" x2="15" y2="21"/><line x1="3" y1="9" x2="6" y2="9"/><line x1="3" y1="15" x2="6" y2="15"/><line x1="18" y1="9" x2="21" y2="9"/><line x1="18" y1="15" x2="21" y2="15"/></svg>`;
    case "doc":
      return `<svg ${common}><path d="M6 3h8l4 4v14H6V3z"/><polyline points="14 3 14 7 18 7"/><line x1="9" y1="12" x2="15" y2="12"/><line x1="9" y1="16" x2="13" y2="16"/></svg>`;
    case "stack":
      return `<svg ${common}><polygon points="12 3 21 8 12 13 3 8 12 3"/><polyline points="3 12.5 12 17.5 21 12.5"/><polyline points="3 17 12 22 21 17"/></svg>`;
    case "percent":
      return `<svg ${common}><line x1="18" y1="6" x2="6" y2="18"/><circle cx="7.5" cy="7.5" r="2"/><circle cx="16.5" cy="16.5" r="2"/></svg>`;
    case "chart-line":
      return `<svg ${common}><polyline points="3 17 9 11 13 15 21 7"/><polyline points="3 20 21 20"/></svg>`;
    case "mountain":
      return `<svg width="${size}" height="${Math.round(size * 18 / 56)}" viewBox="0 0 56 18" aria-hidden="true"${cls}><path fill="#9FBCE0" d="M0 18L12 7 19 13 29 2 38 11 44 7 56 18Z"/></svg>`;
    default:
      return "";
  }
}

export function skyLookFrom(condition, { cloudPct = null, rate = null, sunnyBreaks = false } = {}) {
  switch (condition) {
    case "clear":
      if (cloudPct == null) return "sunny";
      return cloudPct < 10 ? "sunny" : "mostlySunny";
    case "partly":
      return "partly";
    case "cloudy":
      return sunnyBreaks ? "cloudyBreaks" : "overcast";
    case "rain":
      if (rate == null) return "rain";
      if (rate >= 7.6) return "heavyRain";
      if (rate <= 2.5) return "lightRain";
      return "rain";
    case "snow":
      return "snow";
    case "mixed":
      return "mixed";
    default:
      return null;
  }
}

export function conditionIconSvg(condition, { night = false, size = 30, cloudPct = null, rate = null, sunnyBreaks = false } = {}) {
  if (!condition) {
    return `<span class="cond-icon-empty" style="width:${size}px;height:${size}px;display:inline-block" aria-hidden="true"></span>`;
  }
  const look = skyLookFrom(condition, { cloudPct, rate, sunnyBreaks: sunnyBreaks && !night });
  const sun = ICON_COLORS.sun;
  const moon = ICON_COLORS.moon;
  const cloud = ICON_COLORS.cloud;
  const grey = ICON_COLORS.greyCloud;
  const drop = ICON_COLORS.drop;

  const sunOrb = (cx, cy, r) => `
    <circle cx="${cx}" cy="${cy}" r="${r}" fill="${sun}"/>
    <g stroke="${sun}" stroke-width="1.8" stroke-linecap="round">
      <line x1="${cx}" y1="${cy - r - 3.2}" x2="${cx}" y2="${cy - r - 1.4}"/>
      <line x1="${cx}" y1="${cy + r + 1.4}" x2="${cx}" y2="${cy + r + 3.2}"/>
      <line x1="${cx - r - 3.2}" y1="${cy}" x2="${cx - r - 1.4}" y2="${cy}"/>
      <line x1="${cx + r + 1.4}" y1="${cy}" x2="${cx + r + 3.2}" y2="${cy}"/>
      <line x1="${cx - r * 0.72 - 2.2}" y1="${cy - r * 0.72 - 2.2}" x2="${cx - r * 0.72 - 1}" y2="${cy - r * 0.72 - 1}"/>
      <line x1="${cx + r * 0.72 + 1}" y1="${cy + r * 0.72 + 1}" x2="${cx + r * 0.72 + 2.2}" y2="${cy + r * 0.72 + 2.2}"/>
      <line x1="${cx + r * 0.72 + 2.2}" y1="${cy - r * 0.72 - 2.2}" x2="${cx + r * 0.72 + 1}" y2="${cy - r * 0.72 - 1}"/>
      <line x1="${cx - r * 0.72 - 1}" y1="${cy + r * 0.72 + 1}" x2="${cx - r * 0.72 - 2.2}" y2="${cy + r * 0.72 + 2.2}"/>
    </g>`;

  const moonOrb = (scale = 1, tx = 0, ty = 0) =>
    `<g transform="translate(${tx} ${ty}) scale(${scale})">
      <path d="M16.8 14.6A6.8 6.8 0 0 1 9.4 7.2a6.8 6.8 0 1 0 7.4 7.4z" fill="${moon}"/>
    </g>`;

  let inner = "";
  switch (look) {
    case "sunny":
      inner = night
        ? `${moonOrb(1.15, -1, -1)}<circle cx="17.5" cy="7" r="1" fill="${moon}"/><circle cx="19.5" cy="10.5" r="0.7" fill="${moon}"/>`
        : sunOrb(12, 12, 5.2);
      break;
    case "mostlySunny":
      inner = night
        ? `${moonOrb(1.05, -2, -2)}<path d="${CLOUD_PATH}" fill="${cloud}" transform="translate(8 9) scale(0.55)"/>`
        : `${sunOrb(10, 10, 4.6)}<path d="${CLOUD_PATH}" fill="${cloud}" transform="translate(8 9) scale(0.55)"/>`;
      break;
    case "partly":
      inner = night
        ? `${moonOrb(0.9, 5, -2)}<path d="${CLOUD_PATH}" fill="${cloud}" transform="translate(-1 2) scale(0.9)"/>`
        : `${sunOrb(16.2, 8.2, 3.4)}<path d="${CLOUD_PATH}" fill="${cloud}" transform="translate(-1 2) scale(0.9)"/>`;
      break;
    case "cloudyBreaks":
      inner = `${sunOrb(17, 7.2, 3)}<path d="${CLOUD_PATH}" fill="${cloud}" transform="translate(-1.2 1.8) scale(0.95)"/>`;
      break;
    case "overcast":
      inner = `<path d="${CLOUD_PATH}" fill="${grey}" transform="translate(-1 -1) scale(0.78)"/>
               <path d="${CLOUD_PATH}" fill="${grey}" transform="translate(4 4) scale(0.83)" stroke="#081A3A" stroke-width="1.4"/>`;
      break;
    case "lightRain":
      inner = `<path d="${CLOUD_PATH}" fill="${cloud}" transform="translate(0 -2.5) scale(0.92)"/>
               <g stroke="${drop}" stroke-width="1.8" stroke-linecap="round">
                 <line x1="9.5" y1="17.5" x2="8.5" y2="20.5"/>
                 <line x1="15" y1="17.5" x2="14" y2="20.5"/>
               </g>`;
      break;
    case "rain":
      inner = `<path d="${CLOUD_PATH}" fill="${cloud}" transform="translate(0 -2.5) scale(0.92)"/>
               <g stroke="${drop}" stroke-width="1.9" stroke-linecap="round">
                 <line x1="8" y1="17" x2="6.8" y2="21"/>
                 <line x1="12.5" y1="17" x2="11.3" y2="21"/>
                 <line x1="17" y1="17" x2="15.8" y2="21"/>
               </g>`;
      break;
    case "heavyRain":
      inner = `<path d="${CLOUD_PATH}" fill="${grey}" transform="translate(0 -2.8) scale(0.92)"/>
               <g stroke="${drop}" stroke-width="2" stroke-linecap="round">
                 <line x1="7" y1="16.8" x2="5.5" y2="21.5"/>
                 <line x1="10.8" y1="16.8" x2="9.3" y2="21.5"/>
                 <line x1="14.6" y1="16.8" x2="13.1" y2="21.5"/>
                 <line x1="18.4" y1="16.8" x2="16.9" y2="21.5"/>
               </g>`;
      break;
    case "snow":
      inner = `<path d="${CLOUD_PATH}" fill="${cloud}" transform="translate(0 -2.5) scale(0.92)"/>
               <g fill="#FFFFFF">
                 <circle cx="8" cy="19" r="1.4"/>
                 <circle cx="12.5" cy="20.2" r="1.4"/>
                 <circle cx="17" cy="19" r="1.4"/>
               </g>`;
      break;
    case "mixed":
      inner = `<path d="${CLOUD_PATH}" fill="${cloud}" transform="translate(0 -2.5) scale(0.92)"/>
               <g stroke="${drop}" stroke-width="1.8" stroke-linecap="round">
                 <line x1="8.5" y1="17" x2="7.5" y2="20.5"/>
                 <line x1="16.5" y1="17" x2="15.5" y2="20.5"/>
               </g>
               <circle cx="12.5" cy="19.5" r="1.5" fill="#FFFFFF"/>`;
      break;
    default:
      inner = "";
  }

  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" class="cond-icon" aria-hidden="true">${inner}</svg>`;
}

export function windCompassSvg(degrees) {
  const arrow =
    degrees == null
      ? ""
      : `<g transform="rotate(${degrees} 24 24)">
           <line x1="24" y1="33" x2="24" y2="15" stroke="#BFE3FF" stroke-width="2.2" stroke-linecap="round"/>
           <polygon points="24,11 20.5,17.5 27.5,17.5" fill="#BFE3FF"/>
         </g>`;
  return `<svg width="42" height="42" viewBox="3 3 42 42" style="overflow:visible" class="tile-graphic" aria-hidden="true">
    <circle cx="24" cy="24" r="21" fill="none" stroke="rgba(255,255,255,0.22)" stroke-width="1.5"/>
    <text x="24" y="10.5" text-anchor="middle" fill="#EEF2F8" font-size="7.5" font-weight="800" font-family="Inter, sans-serif">N</text>
    <text x="24" y="42.5" text-anchor="middle" fill="#EEF2F8" font-size="7" font-weight="700" font-family="Inter, sans-serif">S</text>
    <text x="41" y="26.5" text-anchor="middle" fill="#EEF2F8" font-size="7" font-weight="700" font-family="Inter, sans-serif">E</text>
    <text x="7" y="26.5" text-anchor="middle" fill="#EEF2F8" font-size="7" font-weight="700" font-family="Inter, sans-serif">W</text>
    ${arrow}
  </svg>`;
}

export function sunArcSvg(progress, sun, now) {
  if (sun.kind !== "normal") return "";
  const up = progress != null && now < sun.sunset;
  const fraction = progress ?? (now < sun.sunrise ? 0 : 1);
  const angle = Math.PI * (1 - fraction);
  const x = 36 + 30 * Math.cos(angle);
  const y = 30 - 30 * Math.sin(angle);
  return `<svg width="72" height="30" viewBox="0 0 72 30" class="tile-graphic" style="overflow:visible" aria-hidden="true">
    <path d="M0 30H72" stroke="white" opacity=".3"/>
    <path d="M6 30A30 30 0 0 1 66 30" fill="none" stroke="white" opacity=".35" stroke-width="1.5" stroke-dasharray="3 4"/>
    <path d="M6 30A30 30 0 0 1 ${x} ${y}" fill="none" stroke="#FFC531" opacity="${up ? 0.9 : 0.25}" stroke-width="2.5" stroke-linecap="round"/>
    <circle cx="${x}" cy="${y}" r="5" fill="${up ? "#FFC531" : "rgba(255,255,255,0.4)"}"/>
  </svg>`;
}

export function pressureDialSvg(kPa, tendency) {
  const angle = Math.PI * (1 - Math.min(1, Math.max(0, (kPa - 98) / 6)));
  const arc = "M0 30A30 30 0 0 1 60 30";
  const arrow = tendency === "rising" || tendency === "falling";
  const trendPath = "M15.45 17.79A19 19 0 0 1 44.55 17.79l-4.7-1.6m4.7 1.6-.7-4.95";
  return `<svg width="60" height="30" viewBox="0 0 60 30" class="tile-graphic pressure-dial" aria-hidden="true"
      fill="none" stroke-linecap="round" stroke-linejoin="round">
    <defs><linearGradient id="pressure-fill"><stop stop-color="white"/><stop offset="1" stop-color="#3DD68C"/></linearGradient></defs>
    <path d="${arc}" stroke="white" opacity=".18" stroke-width="6"/>
    <path d="${arc}" pathLength="1" stroke-dasharray="${1 - angle / Math.PI} 1" stroke="url(#pressure-fill)" stroke-width="6"/>
    <path d="M30 30l${22 * Math.cos(angle)} ${-22 * Math.sin(angle)}" stroke="white" stroke-width="2"/>
    <circle cx="30" cy="30" r="3" fill="white"/>
    ${arrow ? `<g transform="${tendency === "falling" ? "translate(60 0) scale(-1 1)" : ""}">
      <path d="${trendPath}" stroke="#081A3A" stroke-width="4.5"/>
      <path d="${trendPath}" stroke="#FF5C5C" stroke-width="2.5"/>
    </g>` : ""}
  </svg>`;
}

export function moonPhaseSvg(illuminated, waxing) {
  // The terminator spans a half ellipse, crossing the centre at quarter moon.
  const rx = (14 * Math.abs(1 - 2 * illuminated)).toFixed(2);
  const sweep = illuminated > 0.5 ? 1 : 0;
  const lit = illuminated === 1
    ? '<circle cx="15" cy="15" r="14"/>'
    : illuminated === 0 ? ""
    : `<path d="M15 1A14 14 0 0 1 15 29A${rx} 14 0 0 ${sweep} 15 1Z"/>`;
  return `<svg width="30" height="30" viewBox="0 0 30 30" class="tile-graphic" aria-hidden="true">
    <circle cx="15" cy="15" r="14" fill="#585F69" stroke="${ICON_COLORS.moon}" stroke-width="2"/>
    <g fill="${ICON_COLORS.moon}" transform="${waxing ? "translate(0)" : "translate(30 0) scale(-1 1)"}">${lit}</g>
  </svg>`;
}
