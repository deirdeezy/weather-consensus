// Pure HTML renderers for the Cedar Sky web app (G2 look, mirroring the Mac app).
// Mirrors MacForecastWindow.swift, WeatherScreen.swift, NowCard.swift,
// NextDayCard.swift, HourlyCard.swift, RainRibbon.swift, DayRows.swift,
// AgreementViews.swift, AlertViews.swift and FogViews.swift.

import {
  brandCirclesSvg,
  consensusRingsSvg,
  uiIcon,
  conditionIconSvg,
  windCompassSvg,
  sunArcSvg,
  pressureDialSvg,
  moonPhaseSvg,
} from "../icons/weather-icons.js";
import { localDateOf, localDateAddDays, localTodayFor, upcomingDaysFor } from "./decode.js";
import { searchState } from "./search.js";
import { stationLines } from "./point/stations.js";
import { solarTimes, isNight, sunProgress, moonPhase } from "./astronomy.js";
import { sourceColor, tierColor, tierPillColors, PALETTE } from "./sky.js";
import { unitsFromSettings } from "./settings.js";
import {
  renderCertaintyRingSvg,
  renderSkyIllustration,
  renderForecastHigh,
  renderSourceWeights,
  waveLayout,
} from "./waves.js";
import {
  NBSP,
  MISSING,
  formatTemp,
  formatShortTemp,
  formatBigTemp,
  formatPrecip,
  formatPercent,
  formatShare,
  formatWind,
  formatPressure,
  chanceLabel,
  certaintyBand,
  certaintyExplainer,
  certaintyDotsSentence,
  certaintyOddsSentence,
  conditionWord,
  formatWeekday,
  formatDayMonth,
  formatSpokenDate,
  formatClock,
  formatHour,
  formatPlaceDateTime,
  localHourOf,
  formatSinceTime,
  freshnessInfo,
  observationAge,
  feelsLikeFrom,
  feelsLikeLine,
  nowLabelLines,
  nowWindValue,
  nowWindNote,
  nowArrowDegrees,
  nowInfoLines,
  hourlyRate,
  upcomingHours,
  currentHourEntry,
  daySummarySentence,
  splitDayParts,
  groupHourlyByDay,
  hourTileAmount,
  ribbonBand,
  ribbonBandColor,
  ribbonLevel,
  ribbonDryMarks,
  ribbonSpell,
  agreementTier,
  agreementForHour,
  agreementForPart,
  agreementVerdictLine,
  shortSourceName,
  dayAmount,
  filledDots,
  lastScoredDay,
  hoursForDay,
  dayConsensusHeading,
  normalCompareLine,
  safeEcccUrl,
  activeAlerts,
  isAlertCheckGood,
  alertLevelStyle,
  formatAlertTime,
  alertNotCheckedTitle,
  fogIsCurrent,
  fogMentionsForSlot,
  fogMentionsForDate,
  fogActiveAlerts,
  fogShortLabel,
  FOG_HINT_EXPLAINER,
  fogHintReadingLine,
  footerMiddle,
} from "./format.js";

export function esc(str) {
  if (str == null) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function safeCreditUrl(url) {
  if (typeof url !== "string" || !url) return null;
  try {
    const u = new URL(url);
    if (u.protocol === "https:" || u.protocol === "http:") return u.toString();
    return null;
  } catch {
    return null;
  }
}

export function renderCertaintyRing(certainty, tier, size = 34, strokeWidth = 3, empty = false) {
  return renderCertaintyRingSvg(certainty, tier, size, strokeWidth, empty);
}

export function renderCertaintyBadge(day, empty) {
  const label = empty || day.certainty == null ? MISSING : `${day.certainty}%`;
  return `<span class="cert-badge${empty ? " is-empty" : ""}">
    ${renderCertaintyRing(day.certainty, day.certaintyTier, 41, 3.5, empty)}
    <span class="cert-badge-text">${esc(label)}</span>
  </span>`;
}

export function renderAgreementBadge(percent, buttonAttrs = "") {
  const inner = `<span class="agree-badge">
    <span class="agree-badge-text">${esc(percent)}</span>
  </span>`;
  if (!buttonAttrs) return inner;
  const tier = agreementTier(percent);
  return `<button type="button" class="agree-btn" ${buttonAttrs} aria-label="Consensus strength ${esc(percent)} percent, ${esc(tier.toLowerCase())}">${inner}</button>`;
}

export const UNVERIFIED_INFO_NOTE = "Made from the forecast sources. Not yet checked against station records.";

/** Which Weather-page info modal carries UNVERIFIED_INFO_NOTE (once per page, never on Consensus or Marine). */
export function unverifiedNoteModalType(forecast, now, units) {
  if (!forecast) return null;
  const upcoming = upcomingHours(forecast.hourlyStrip, now);
  if (splitDayParts(upcoming, forecast.place, units.rain).length > 0) return "next-day-info";
  if (upcoming.length > 0) return "hourly-info";
  return "certainty-info";
}

// MARK: Sidebar & Shell

export function renderFeedbackButton(floating = false) {
  return `<button type="button" class="feedback-btn${floating ? " floating" : ""}" data-action="open-feedback" aria-label="Feedback">
    ${uiIcon("feedback", floating ? 24 : 19)}${floating ? "" : "Feedback"}
  </button>`;
}

const PAGE_TABS = [
  { id: "weather", label: "Weather", icon: () => uiIcon("weather-tab", 18) },
  { id: "consensus", label: "Consensus", icon: () => consensusRingsSvg(20) },
  { id: "marine", label: "Marine", icon: () => uiIcon("waves", 15) },
];

function renderSidebarPageSwitcher(page) {
  return `<nav class="sidebar-page-switcher" aria-label="Forecast view">
    ${PAGE_TABS.map((t) => {
      const active = page === t.id;
      return `<button type="button" class="sidebar-page-tab${active ? " is-active" : ""}" data-action="select-page" data-page="${t.id}" aria-pressed="${active ? "true" : "false"}">
        <span class="sidebar-page-icon">${t.icon()}</span>
        <span>${esc(t.label)}</span>
      </button>`;
    }).join("")}
  </nav>`;
}

export function renderSidebar(state) {
  const choices = [...state.places, ...(state.pointChoices ?? [])];
  const search = searchState(state.searchQuery, choices, state.towns, state.searchNote);
  const savedSet = new Set(state.savedIds);
  const saved = search.matches.filter((p) => savedSet.has(p.id));
  const published = search.matches.filter((p) => !savedSet.has(p.id) && !p.id.startsWith("point-"));
  const selected = search.matches.filter((p) => !savedSet.has(p.id) && p.id === state.selectedId && p.id.startsWith("point-"));

  const renderGroup = (title, items) => {
    if (!items.length) return "";
    return `<div class="sidebar-group">
      <div class="sidebar-group-title">${esc(title)}</div>
      ${items
        .map((p) => {
          const isSelected = p.id === state.selectedId;
          const isSaved = savedSet.has(p.id);
          return `<div class="place-row-wrap${isSelected ? " is-selected" : ""}">
            <button type="button" class="place-row" data-action="select-place" data-place-id="${esc(p.id)}" aria-current="${isSelected ? "page" : "false"}">
              <span class="place-row-icon">${uiIcon(isSelected ? "pin-circle-filled" : "pin-circle", 17)}</span>
              <span class="place-row-name">${esc(p.name)}</span>
            </button>
            <button type="button" class="place-save-btn${isSaved ? " is-saved" : ""}" data-action="toggle-save" data-place-id="${esc(p.id)}"
              title="${isSaved ? "Remove from saved places" : "Save place"}" aria-label="${isSaved ? `Remove ${esc(p.name)} from saved places` : `Save ${esc(p.name)}`}">
              ${uiIcon(isSaved ? "star-filled" : "star", 13)}
            </button>
          </div>`;
        })
        .join("")}
    </div>`;
  };

  return `<aside class="sidebar" aria-label="Places">
    <div class="sidebar-top-row">
      <button type="button" class="brand-header" data-action="open-about" title="About Cedar Sky">
        <img src="./brand/app-icon.svg" width="38" height="38" alt="" class="header-mark">
        <div class="brand-copy">
          <div class="brand-name">Cedar Sky</div>
          <div class="brand-tagline">The forecast that keeps score.</div>
        </div>
      </button>
      <button type="button" class="sidebar-settings-btn" data-action="open-settings" aria-label="Settings" title="Settings">
        ${uiIcon("menu", 17)}
      </button>
    </div>
    <div class="search-field"${state.settings?.expandedPlaces === false ? " hidden" : ""}>
      <span class="search-icon">${uiIcon("search", 14)}</span>
      <input type="search" id="place-search" class="search-input" value="${esc(state.searchQuery)}"
        placeholder="Search for a town or city" aria-label="Search for a town or city" autocomplete="off">
      ${
        state.searchQuery
          ? `<button type="button" class="search-clear" data-action="clear-search" aria-label="Clear search">${uiIcon("x-circle", 14)}</button>`
          : ""
      }
    </div>
    ${renderSidebarPageSwitcher(state.page || "weather")}
    <div class="sidebar-divider"></div>
    <h2 class="sidebar-title">Places</h2>
    <div class="sidebar-list">
      ${renderGroup("Selected forecast", selected)}
      ${renderGroup("Saved places", saved)}
      ${renderGroup("More places", published)}
      ${search.noLocalMatches ? '<p class="sidebar-empty">None of your places match. Press Return to search Open-Meteo.</p>' : ""}
      ${search.canSearch ? '<button type="button" class="location-btn" data-action="search-towns">Search Open-Meteo</button>' : ""}
      <div class="sidebar-note" role="status">${esc(state.searchNote)}</div>
      ${renderGroup("Open-Meteo", state.towns ?? [])}
    </div>
    <div class="sidebar-divider"></div>
    ${renderFeedbackButton()}
    <div class="sidebar-footer"${state.settings?.expandedPlaces === false ? " hidden" : ""}>
      <button type="button" class="location-btn" data-action="current-location">
        ${uiIcon("pin", 14)}
        <span>Use current location</span>
      </button>
      <label class="follow-row">
        <span>Follow me</span>
        <input type="checkbox" class="follow-switch" data-action="toggle-follow" ${state.location?.following ? "checked" : ""}>
      </label>
      <div class="sidebar-note" role="status">${esc(state.location?.note || "Get the forecast for where you are.")}</div>
    </div>
  </aside>`;
}

export function renderMobileTopBar(state) {
  const current = state.places.find((p) => p.id === state.selectedId);
  const name = current?.name || state.forecast?.place?.name || "Places";
  return `<div class="mobile-topbar">
    <button type="button" class="mobile-brand-btn" data-action="open-about" title="About Cedar Sky">
      <img src="./brand/app-icon.svg" width="28" height="28" alt="" class="header-mark">
      <span class="mobile-brand-name">Cedar Sky</span>
    </button>
    <div class="mobile-topbar-actions">
      <button type="button" class="mobile-place-picker" data-action="toggle-drawer" aria-expanded="${state.drawerOpen ? "true" : "false"}">
        ${uiIcon("pin", 14)}
        <span class="mobile-place-name">${esc(name)}</span>
        ${uiIcon(state.drawerOpen ? "chevron-up" : "chevron-down", 14)}
      </button>
      <button type="button" class="menu-icon-btn" data-action="open-settings" aria-label="Settings" title="Settings">
        ${uiIcon("menu", 18)}
      </button>
    </div>
  </div>`;
}

export function renderPageSwitcher(page) {
  return `<div class="switcher-row">
    <nav class="page-switcher" aria-label="Forecast view">
      ${PAGE_TABS.map((t) => {
        const active = page === t.id;
        return `<button type="button" class="page-tab${active ? " is-active" : ""}" data-action="select-page" data-page="${t.id}" aria-pressed="${active ? "true" : "false"}">
          <span class="page-tab-icon">${t.icon()}</span>
          <span>${esc(t.label)}</span>
        </button>`;
      }).join("")}
    </nav>
    <button type="button" class="switcher-menu-btn" data-action="open-settings" aria-label="Settings" title="Settings">
      ${uiIcon("menu", 17)}
    </button>
  </div>`;
}

export function renderComingSoon(page) {
  const title = page === "consensus" ? "Consensus" : "Marine";
  return `<section class="g2-section coming-soon-card">
    <div class="coming-soon-inner">
      ${brandCirclesSvg(48)}
      <h2>${esc(title)}</h2>
      <p>Coming soon on the web.</p>
    </div>
  </section>`;
}

// MARK: Alerts

function renderAlertsSection(forecast, now) {
  const tz = forecast.place.timeZone;
  if (forecast.alerts) {
    const alerts = forecast.alerts;
    const active = activeAlerts(alerts, now);
    const notChecked = !isAlertCheckGood(alerts, now);
    if (!active.length && !notChecked) return "";
    const area = alerts.siteName?.trim()
      ? `${!notChecked ? "Checked" : "Area"}: ${alerts.siteName.trim()}`
      : null;

    const activeHtml = active
      .map((ev, idx) => {
        const style = alertLevelStyle(ev.colour);
        const until = ev.expiresAt ? `Until ${formatAlertTime(ev.expiresAt, now, tz)}` : null;
        return `<button type="button" class="alert-banner" style="background:${style.fill};color:${style.text}" data-action="open-alert" data-alert-index="${idx}">
          <span class="alert-icon">${uiIcon("alert-triangle", 20)}</span>
          <span class="alert-body">
            <span class="alert-desc">${esc(ev.description)}</span>
            ${until ? `<span class="alert-meta">${esc(until)}</span>` : ""}
            ${area ? `<span class="alert-meta">${esc(area)}</span>` : ""}
          </span>
          <span class="alert-chevron">${uiIcon("chevron-right", 16)}</span>
        </button>`;
      })
      .join("");

    let notCheckedHtml = "";
    if (notChecked) {
      const title = alertNotCheckedTitle(alerts, now, tz);
      const link = safeEcccUrl(alerts.pageURL);
      notCheckedHtml = `<div class="alert-not-checked">
        <div class="alert-not-checked-title">
          ${uiIcon("alert-circle", 17)}
          <span>${esc(title)}</span>
        </div>
        <div class="alert-not-checked-body">Environment Canada alerts may be in effect. Check weather.gc.ca.</div>
        ${area ? `<div class="alert-meta">${esc(area)}</div>` : ""}
        ${
          link
            ? `<a class="alert-eccc-link" href="${esc(link)}" target="_blank" rel="noopener noreferrer">Open weather.gc.ca</a>`
            : ""
        }
      </div>`;
    }

    return `<section class="alerts-section" aria-label="Weather alerts">${activeHtml}${notCheckedHtml}</section>`;
  }

  if (forecast.fog && forecast.fog.alerts.length) {
    const active = fogActiveAlerts(forecast.fog, now);
    if (!active.length) return "";
    return `<section class="g2-section fog-alert-card" aria-label="Fog advisories">
      ${active
        .map((a) => {
          const style = alertLevelStyle(a.colour);
          const link = safeEcccUrl(a.url);
          return `<div class="fog-alert-row">
            <span class="fog-alert-stripe" style="background:${style.fill}"></span>
            <div class="fog-alert-body">
              <div class="fog-alert-title">${uiIcon("fog", 16)} <span>${esc(a.description)}</span></div>
              ${a.expiresAt ? `<div class="fog-alert-meta">Until ${esc(formatAlertTime(a.expiresAt, now, tz))}</div>` : ""}
              ${link ? `<a class="inline-link" href="${esc(link)}" target="_blank" rel="noopener noreferrer">Read the alert on weather.gc.ca</a>` : ""}
            </div>
          </div>`;
        })
        .join("")}
      <div class="fog-alert-credit">${esc(forecast.fog.credit)}</div>
    </section>`;
  }
  return "";
}

// MARK: Now Reading & Readings Strip (G2 NowCard)

function moonSymbolFraction(moon) {
  const n = String(moon.name || "").toLowerCase();
  if (n.includes("new")) return 0;
  if (n.includes("full")) return 1;
  if (n.includes("crescent")) return 0.28;
  if (n.includes("quarter")) return 0.5;
  if (n.includes("gibbous")) return 0.72;
  return moon.illuminated;
}

function renderMoonDetailTile(moon) {
  return `<div class="now-detail-row">
    <div class="tile-head"><span class="tile-ico">${uiIcon("sun-small", 13)}</span><span>Moon</span></div>
    <div class="tile-body-graphic moon-body">
      ${moonPhaseSvg(moonSymbolFraction(moon), moon.elongation < 180)}
      <div class="tile-value tile-value-sm">${esc(moon.name)}</div>
      <div class="tile-note">${esc(moon.litText)}</div>
    </div>
  </div>`;
}

function renderNowDetailsList(obs, forecast, now, units) {
  const tz = forecast.place.timeZone;
  const sun = solarTimes(now, forecast.place.lat, forecast.place.lon, tz);
  const progress = sunProgress(sun, now);
  const moon = moonPhase(now);

  let precipNote = "";
  if (obs.precipSoFarMM != null && obs.soFarSince) {
    precipNote = `${formatPrecip(obs.precipSoFarMM, units.rain)} since ${formatSinceTime(obs.soFarSince, now, tz)}`;
  }

  const windVal = nowWindValue(obs, units.wind);
  const windNote = nowWindNote(obs, units.wind);
  const arrowDeg = nowArrowDegrees(obs);

  const humPct = obs.humidity != null ? Math.round(obs.humidity) : null;
  const dewNote = obs.dewPoint != null ? `Dew point ${formatShortTemp(obs.dewPoint, units.temperature)}` : null;

  const pressureVal = formatPressure(obs.pressureKPA, units.pressure);
  const tendency = obs.pressureTendency?.toLowerCase();
  const pressureNote =
    tendency === "steady"
      ? "Steady"
      : tendency === "rising" || tendency === "falling"
        ? null
        : obs.pressureTendency || null;

  let sunLinesHtml = "";
  if (sun.kind === "normal") {
    sunLinesHtml = `<div class="sun-times">
      <div class="sun-row"><span class="sun-ico">${uiIcon("sunrise", 13)}</span><span>${esc(formatClock(sun.sunrise, tz))}</span></div>
      <div class="sun-row"><span class="sun-ico">${uiIcon("sunset", 13)}</span><span>${esc(formatClock(sun.sunset, tz))}</span></div>
    </div>`;
  } else if (sun.kind === "alwaysUp") {
    sunLinesHtml = `<div class="tile-note">Sun stays up</div>`;
  } else {
    sunLinesHtml = `<div class="tile-note">Sun stays down</div>`;
  }

  return `<div class="now-details-list">
    <div class="now-detail-row">
      <div class="tile-head"><span class="tile-ico">${uiIcon("gauge", 14)}</span><span>Pressure</span></div>
      <div class="tile-body-graphic">
        ${obs.pressureKPA != null ? pressureDialSvg(obs.pressureKPA, tendency) : ""}
        <div class="tile-value${units.pressure === "inchesOfMercury" ? " is-imperial-pressure" : ""}">${esc(pressureVal)}</div>
        ${pressureNote ? `<div class="tile-note">${esc(pressureNote)}</div>` : ""}
      </div>
    </div>
    <div class="now-detail-row">
      <div class="tile-head"><span class="tile-ico">${uiIcon("sun-small", 14)}</span><span>Sunrise/Sunset</span></div>
      <div class="tile-body-graphic">
        ${sunArcSvg(progress, sun, now)}
        ${sunLinesHtml}
      </div>
    </div>
    ${renderMoonDetailTile(moon)}
    <div class="now-detail-row">
      <div class="tile-head"><span class="tile-ico">${uiIcon("rain-cloud", 14)}</span><span>Last hour</span></div>
      <div class="tile-value">${esc(formatPrecip(obs.precip1hMM, units.rain))}</div>
      ${precipNote ? `<div class="tile-note">${esc(precipNote)}</div>` : ""}
    </div>
    <div class="now-detail-row">
      <div class="tile-head"><span class="tile-ico">${uiIcon("wind", 14)}</span><span>Wind</span></div>
      <div class="tile-body-graphic">
        ${windCompassSvg(arrowDeg)}
        <div class="tile-value">${esc(windVal)}</div>
        ${windNote ? `<div class="tile-note">${esc(windNote)}</div>` : ""}
      </div>
    </div>
    <div class="now-detail-row">
      <div class="tile-head"><span class="tile-ico">${uiIcon("drop", 13)}</span><span>Humidity</span></div>
      ${
        humPct != null
          ? `<div class="humidity-bar" aria-hidden="true"><div class="humidity-bar-fill" style="--humidity:${Math.max(0, Math.min(100, humPct))}%"></div></div>`
          : ""
      }
      <div class="tile-value">${esc(formatPercent(humPct))}</div>
      ${dewNote ? `<div class="tile-note">${esc(dewNote)}</div>` : ""}
    </div>
  </div>`;
}

function renderSummaryLine(forecast, now, units) {
  const upcoming = upcomingHours(forecast.hourlyStrip, now);
  const sentence = daySummarySentence(upcoming, forecast.place.timeZone, units.rain);
  if (!sentence) return "";
  return `<div class="day-summary-line sky-scrim-label">${esc(sentence)}</div>`;
}

function renderNowHero(forecast, now, units) {
  const obs = forecast.now;
  const tz = forecast.place.timeZone;
  const today = localTodayFor(forecast, now);
  const age = observationAge(obs.cardAsOf, now);
  const dimmed = age.state === "dimmed";
  const hidden = age.state === "hidden";

  const labels = age.state === "fresh" ? [] : nowLabelLines(obs, age);
  const staleHtml = labels.length
    ? `<div class="now-stale-lines sky-scrim-label">${labels.map((l) => `<div>${esc(l)}</div>`).join("")}</div>`
    : "";

  const infoBtn = `<button type="button" class="info-icon-btn now-info-btn sky-scrim-label" data-action="open-now-info" aria-label="About this observation">
    ${uiIcon("info", 16)}
  </button>`;

  if (hidden) {
    return `<div class="now-hero-block">
      ${staleHtml}
      <div class="now-hero-top-row">${infoBtn}</div>
    </div>`;
  }

  const feels = feelsLikeFrom(obs.temp, obs.windKMH, obs.dewPoint);
  const hasToday = Boolean(today && (today.high != null || today.low != null));
  const hasSoFar = Boolean((obs.highSoFar != null || obs.lowSoFar != null) && obs.soFarSince);
  const hiVal = hasToday ? today.high : hasSoFar ? obs.highSoFar : null;
  const loVal = hasToday ? today.low : hasSoFar ? obs.lowSoFar : null;
  const cond = obs.condition?.condition;
  const tempUnitSym = units.temperature === "fahrenheit" ? "°F" : "°C";

  const localNow = localDateOf(now, tz);
  const currentSlot = Math.floor(localHourOf(now, tz) / 6);
  const fogNow = forecast.fog ? fogMentionsForSlot(forecast.fog, localNow, currentSlot, now) : [];
  const showFogChip = Boolean(obs.fogHint) || fogNow.length > 0;

  const pointLines = forecast.isPointForecast && obs.station ? stationLines(obs.station) : [];
  const pointNoteHtml = pointLines.length
    ? `<div class="now-point-note sky-scrim-label">${pointLines.map((l) => `<div>${esc(l)}</div>`).join("")}</div>`
    : "";

  return `<div class="now-hero-block${dimmed ? " is-aged" : ""}">
    ${staleHtml}
    <div class="now-hero-top-row">
      <div class="now-big-temp sky-scrim-label" aria-label="Temperature ${esc(formatShortTemp(obs.temp, units.temperature))}${units.temperature === "fahrenheit" ? "F" : "C"}">
        <span class="now-temp-num">${esc(formatBigTemp(obs.temp, units.temperature))}</span>
        <span class="now-temp-unit">${tempUnitSym}</span>
      </div>
      ${infoBtn}
    </div>
    ${cond ? `<div class="now-cond-word sky-scrim-label">${esc(conditionWord(cond))}</div>` : ""}
    <div class="now-meta-line sky-scrim-label">
      <span class="now-feels">${esc(feelsLikeLine(feels, units.temperature))}</span>
      ${
        hiVal != null || loVal != null
          ? `<span class="now-hilo-inline">
              <span>High ${esc(formatShortTemp(hiVal, units.temperature))}</span>
              <span>Low ${esc(formatShortTemp(loVal, units.temperature))}</span>
            </span>`
          : ""
      }
    </div>
    ${
      showFogChip
        ? `<button type="button" class="fog-chip sky-scrim-label" data-action="open-fog-now">${uiIcon("fog", 12)} <span>Possible fog</span></button>`
        : ""
    }
    ${pointNoteHtml}
    ${renderSummaryLine(forecast, now, units)}
  </div>`;
}

function renderNowReadingsStrip(forecast, now, state, units) {
  const obs = forecast.now;
  if (!obs) return "";
  const age = observationAge(obs.cardAsOf, now);
  if (age.state === "hidden") return "";
  const dimmed = age.state === "dimmed";
  const tz = forecast.place.timeZone;
  const sun = solarTimes(now, forecast.place.lat, forecast.place.lon, tz);
  const moon = moonPhase(now);
  const humPct = obs.humidity != null ? Math.round(obs.humidity) : null;
  const expanded = state.nowTilesExpanded;

  const cell = (title, value, desktopOnly = false) =>
    `<span class="reading-cell${desktopOnly ? " is-desktop-reading" : ""}">
      <span class="reading-title">${esc(title)}</span>
      <span class="reading-val">${esc(value)}</span>
    </span>`;

  let sunCells = "";
  if (sun.kind === "normal") {
    sunCells =
      `<span class="reading-sep is-desktop-reading" aria-hidden="true"></span>` +
      cell("Sunrise", formatClock(sun.sunrise, tz), true) +
      `<span class="reading-sep is-desktop-reading" aria-hidden="true"></span>` +
      cell("Sunset", formatClock(sun.sunset, tz), true);
  } else {
    sunCells =
      `<span class="reading-sep is-desktop-reading" aria-hidden="true"></span>` +
      cell("Sun", sun.kind === "alwaysUp" ? "Stays up" : "Stays down", true);
  }

  return `<section class="now-readings-strip${dimmed ? " is-dimmed" : ""}" aria-label="Current station readings">
    <button type="button" class="now-readings-btn" data-action="toggle-now-tiles" aria-expanded="${expanded ? "true" : "false"}">
      <span class="now-readings-row">
        ${cell("Last hour", formatPrecip(obs.precip1hMM, units.rain))}
        <span class="reading-sep" aria-hidden="true"></span>
        ${cell("Wind", nowWindValue(obs, units.wind))}
        <span class="reading-sep" aria-hidden="true"></span>
        ${cell("Humidity", formatPercent(humPct))}
        <span class="reading-sep is-desktop-reading" aria-hidden="true"></span>
        ${cell("Pressure", formatPressure(obs.pressureKPA, units.pressure), true)}
        ${sunCells}
        <span class="reading-sep is-desktop-reading" aria-hidden="true"></span>
        ${cell("Moon", moon.name, true)}
      </span>
      <span class="now-readings-chev" aria-hidden="true">${uiIcon(expanded ? "chevron-up" : "chevron-right", 14)}</span>
    </button>
    ${expanded ? renderNowDetailsList(obs, forecast, now, units) : ""}
  </section>`;
}

function renderModelNowHero(forecast, now, state, units) {
  const tz = forecast.place.timeZone;
  const current = currentHourEntry(forecast.hourlyStrip, now);
  const today = localTodayFor(forecast, now);
  const sun = solarTimes(now, forecast.place.lat, forecast.place.lon, tz);
  const progress = sunProgress(sun, now);
  const moon = moonPhase(now);
  const expanded = state.nowTilesExpanded;
  const tempUnitSym = units.temperature === "fahrenheit" ? "°F" : "°C";

  const sunBlock = `<div class="now-tile">
    <div class="tile-head"><span class="tile-ico">${uiIcon("sun-small", 14)}</span><span>Sun</span></div>
    <div class="tile-body-graphic">
      ${sunArcSvg(progress, sun, now)}
      ${
        sun.kind === "normal"
          ? `<div class="sun-times">
              <div class="sun-row"><span class="sun-ico">${uiIcon("sunrise", 13)}</span><span>${esc(formatClock(sun.sunrise, tz))}</span></div>
              <div class="sun-row"><span class="sun-ico">${uiIcon("sunset", 13)}</span><span>${esc(formatClock(sun.sunset, tz))}</span></div>
            </div>`
          : `<div class="tile-note">${sun.kind === "alwaysUp" ? "Sun stays up" : "Sun stays down"}</div>`
      }
    </div>
  </div>`;

  if (current) {
    const cond = current.condition;
    const tilesHtml = `<div class="now-tiles-grid now-tiles-3">
      <div class="now-tile">
        <div class="tile-head"><span class="tile-ico">${uiIcon("rain-cloud", 14)}</span><span>This hour</span></div>
        <div class="tile-value">${esc(formatPrecip(current.precipMM, units.rain))}</div>
        ${current.precipChance != null ? `<div class="tile-note">${esc(formatPercent(current.precipChance))} chance</div>` : ""}
      </div>
      <div class="now-tile">
        <div class="tile-head"><span class="tile-ico">${uiIcon("wind", 14)}</span><span>Wind</span></div>
        <div class="tile-value">${esc(formatWind(current.windKMH, units.wind))}</div>
      </div>
      ${sunBlock}
    </div>`;

    return `<div class="now-hero-block">
      <div class="now-hero-top-row">
        <div class="now-big-temp sky-scrim-label">
          <span class="now-temp-num">${esc(formatBigTemp(current.temp, units.temperature))}</span>
          <span class="now-temp-unit">${tempUnitSym}</span>
        </div>
        <button type="button" class="info-icon-btn now-info-btn sky-scrim-label" data-action="open-model-now-info" aria-label="About this estimate">
          ${uiIcon("info", 16)}
        </button>
      </div>
      ${cond ? `<div class="now-cond-word sky-scrim-label">${esc(conditionWord(cond))}</div>` : ""}
      <div class="now-meta-line sky-scrim-label">
        ${current.feelsLike != null ? `<span class="now-feels">Feels like ${esc(formatShortTemp(current.feelsLike, units.temperature))}</span>` : ""}
        ${
          today && (today.high != null || today.low != null)
            ? `<span class="now-hilo-inline">
                <span>High ${esc(formatShortTemp(today.high, units.temperature))}</span>
                <span>Low ${esc(formatShortTemp(today.low, units.temperature))}</span>
              </span>`
            : ""
        }
      </div>
      ${renderSummaryLine(forecast, now, units)}
      <div class="model-now-collapsible sky-scrim-label">
        ${expanded ? tilesHtml : ""}
        <button type="button" class="model-more-btn" data-action="toggle-now-tiles" aria-expanded="${expanded ? "true" : "false"}">
          <span>${expanded ? "Show less" : "More"}</span>
          ${uiIcon(expanded ? "chevron-up" : "chevron-down", 13)}
        </button>
      </div>
    </div>`;
  }

  const day = upcomingDaysFor(forecast, now)[0];
  if (!day) return "";
  const title = `${formatWeekday(day.date).toUpperCase()}, MODEL AVERAGE`;
  const tilesHtml = `<div class="now-tiles-grid now-tiles-3">
    <div class="now-tile">
      <div class="tile-head"><span class="tile-ico">${uiIcon("rain-cloud", 14)}</span><span>Precipitation</span></div>
      <div class="tile-value">${esc(formatPrecip(day.precipMM, units.rain))}</div>
      ${day.precipChance != null ? `<div class="tile-note">${esc(formatPercent(day.precipChance))} chance</div>` : ""}
    </div>
    ${sunBlock}
    ${renderMoonDetailTile(moon)}
  </div>`;

  return `<div class="now-hero-block">
    <div class="now-outlook-label sky-scrim-label">${esc(title)}</div>
    <div class="now-hero-top-row">
      <div class="now-big-temp sky-scrim-label">
        <span class="now-temp-num">${esc(formatBigTemp(day.high, units.temperature))}</span>
        <span class="now-temp-unit">${tempUnitSym}</span>
      </div>
    </div>
    ${day.condition ? `<div class="now-cond-word sky-scrim-label">${esc(conditionWord(day.condition, day.hasSunnyBreaks))}</div>` : ""}
    <div class="now-meta-line sky-scrim-label">
      <span class="now-hilo-inline">
        <span>High ${esc(formatShortTemp(day.high, units.temperature))}</span>
        <span>Low ${esc(formatShortTemp(day.low, units.temperature))}</span>
      </span>
    </div>
    <div class="model-now-collapsible sky-scrim-label">
      ${expanded ? tilesHtml : ""}
      <button type="button" class="model-more-btn" data-action="toggle-now-tiles" aria-expanded="${expanded ? "true" : "false"}">
        <span>${expanded ? "Show less" : "More"}</span>
        ${uiIcon(expanded ? "chevron-up" : "chevron-down", 13)}
      </button>
    </div>
  </div>`;
}

// MARK: Next 24 hours (G2 timeline list, mirrors NextDayCard.swift)

function renderNextDayCard(forecast, now, agreementStore, units) {
  const upcoming = upcomingHours(forecast.hourlyStrip, now);
  const parts = splitDayParts(upcoming, forecast.place, units.rain);
  if (!parts.length) return "";
  const tz = forecast.place.timeZone;

  const partFogs = parts.map((p) => (forecast.fog ? fogMentionsForSlot(forecast.fog, p.date, p.slot, now) : []));
  const anyFog = partFogs.some((f) => f.length > 0);
  const details = parts.map((p) => agreementForPart(p, tz, forecast.sources));

  const rowsHtml = parts
    .map((p, idx) => {
      const fogList = partFogs[idx];
      const detail = details[idx];
      let agHtml = "";
      if (detail) {
        const key = `ag-${agreementStore.length}`;
        agreementStore.push(detail);
        agHtml = renderAgreementBadge(detail.percent, `data-action="open-agreement" data-ag-key="${key}"`);
      }
      const isFirst = idx === 0;
      const isLast = idx === parts.length - 1;
      const metaLine = [p.amountText, formatPercent(p.chance)].join(" · ");

      return `<div class="timeline-item">
        <div class="timeline-track" aria-hidden="true">
          <span class="timeline-line${isFirst ? " is-hidden" : ""}"></span>
          <span class="timeline-dot"></span>
          <span class="timeline-line${isLast ? " is-hidden" : ""}"></span>
        </div>
        <div class="timeline-row">
          <span class="timeline-icon">${conditionIconSvg(p.condition, { night: p.night, size: 36, cloudPct: p.peakCloudPct, rate: p.peakRate })}</span>
          <div class="timeline-copy">
            <div class="timeline-name">${esc(p.name)}</div>
            ${p.word ? `<div class="timeline-word">${esc(p.word)}</div>` : ""}
            <div class="timeline-meta">${esc(metaLine)}</div>
            ${fogList.map((m) => `<div class="timeline-fog">${esc(m.periodName ? `${m.periodName}: ${m.text}` : m.text)}</div>`).join("")}
          </div>
          <div class="timeline-right">
            <span class="timeline-temp">${esc(formatShortTemp(p.temp, units.temperature))}</span>
            ${agHtml}
          </div>
        </div>
      </div>`;
    })
    .join("");

  return `<section class="g2-section next-day-card" aria-label="Next 24 hours">
    <div class="card-header">
      <h2>Next 24 hours</h2>
      <button type="button" class="info-icon-btn" data-action="open-next-day-info" aria-label="About the next 24 hours">
        ${uiIcon("info", 15)}
      </button>
    </div>
    <div class="timeline-list">${rowsHtml}</div>
    ${
      anyFog && forecast.fog && fogIsCurrent(forecast.fog, now)
        ? `<div class="next-day-fog-credit">${uiIcon("fog", 12)} <span>Issued ${esc(formatClock(forecast.fog.issuedAt, tz))}. ${esc(forecast.fog.credit)}</span></div>`
        : ""
    }
  </section>`;
}

// MARK: Hour by hour + Rain ribbon (mirrors HourlyCard.swift)

function renderRainRibbonSvg(entries, now, tileW, gap, height, gradId) {
  const step = tileW + gap;
  const width = entries.length * step - gap;
  const rates = entries.map((e) => hourlyRate(e) ?? 0);
  const bands = entries.map(ribbonBand);
  const wet = bands.some((b) => b !== "none" && b !== "unknown");

  let nowSpot = null;
  for (let i = 0; i < entries.length; i++) {
    const spanMs = Math.max(entries[i].hours, 1) * 3600_000;
    const passed = now.getTime() - entries[i].time.getTime();
    if (passed >= 0 && passed < spanMs) {
      nowSpot = { index: i, x: i * step + 3 + (passed / spanMs) * (tileW - 6) };
      break;
    }
  }

  let wetSvg = "";
  if (wet) {
    const pts = rates.map((r, i) => ({
      x: i * step + tileW / 2,
      y: height - ribbonLevel(r) * (height - 6),
    }));
    const all = [{ x: 0, y: pts[0].y }, ...pts, { x: width, y: pts[pts.length - 1].y }];
    let crestD = `M ${all[0].x.toFixed(1)} ${all[0].y.toFixed(1)}`;
    for (let i = 0; i < all.length - 1; i++) {
      const p0 = all[Math.max(i - 1, 0)];
      const p1 = all[i];
      const p2 = all[i + 1];
      const p3 = all[Math.min(i + 2, all.length - 1)];
      const c1x = p1.x + (p2.x - p0.x) / 6;
      const c1y = p1.y + (p2.y - p0.y) / 6;
      const c2x = p2.x - (p3.x - p1.x) / 6;
      const c2y = p2.y - (p3.y - p1.y) / 6;
      crestD += ` C ${c1x.toFixed(1)} ${c1y.toFixed(1)}, ${c2x.toFixed(1)} ${c2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
    }
    const areaD = `M 0 ${height} L ${all[0].x.toFixed(1)} ${all[0].y.toFixed(1)} ${crestD.slice(crestD.indexOf("C"))} L ${width} ${height} Z`;
    const stops = pts
      .map((pt, i) => {
        const offset = Math.min(100, Math.max(0, (pt.x / Math.max(width, 1)) * 100));
        return `<stop offset="${offset.toFixed(1)}%" stop-color="${ribbonBandColor(bands[i])}"/>`;
      })
      .join("");
    let peakIdx = -1;
    let peakRate = 0;
    rates.forEach((r, i) => {
      if (r > peakRate) {
        peakRate = r;
        peakIdx = i;
      }
    });
    const peakDot =
      peakIdx >= 0 && peakRate >= 0.5
        ? `<circle cx="${pts[peakIdx].x.toFixed(1)}" cy="${pts[peakIdx].y.toFixed(1)}" r="4" fill="currentColor"/>`
        : "";
    wetSvg = `<defs>
      <linearGradient id="${gradId}" x1="0" y1="0" x2="1" y2="0">${stops}</linearGradient>
      <linearGradient id="${gradId}-fade" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="var(--g2-surface)" stop-opacity="0"/>
        <stop offset="100%" stop-color="var(--g2-surface)" stop-opacity="0.72"/>
      </linearGradient>
    </defs>
    <path d="${areaD}" fill="url(#${gradId})"/>
    <path d="${areaD}" fill="url(#${gradId}-fade)"/>
    <path d="${crestD}" fill="none" stroke="currentColor" stroke-opacity="0.2" stroke-width="5" stroke-linecap="round"/>
    <path d="${crestD}" fill="none" stroke="url(#${gradId})" stroke-width="2" stroke-linecap="round"/>
    ${peakDot}`;
  }

  const dryMarks = ribbonDryMarks(bands, nowSpot?.index ?? null)
    .map((centre) => {
      const rawX = centre * step + tileW / 2;
      const x = width >= 40 ? Math.min(width - 20, Math.max(20, rawX)) : rawX;
      return `<span class="ribbon-dry-mark" style="left:${x.toFixed(1)}px">Dry</span>`;
    })
    .join("");

  const nowStem = nowSpot
    ? `<span class="ribbon-now-stem" style="left:${(nowSpot.x - 4.5).toFixed(1)}px;height:${height}px" aria-hidden="true">
        <span class="ribbon-now-line"></span>
        <span class="ribbon-now-dot"></span>
      </span>`
    : "";

  return `<div class="rain-ribbon" style="width:${width}px;height:${height}px" aria-hidden="true">
    <svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
      <line x1="2" y1="${height - 1}" x2="${width - 2}" y2="${height - 1}" stroke="currentColor" stroke-opacity="0.28" stroke-width="1.5" stroke-linecap="round" stroke-dasharray="1 5"/>
      ${wetSvg}
    </svg>
    ${dryMarks}
    ${nowStem}
  </div>`;
}

function renderHourTile(entry, place, sources, reservesAgreement, agreementStore, units) {
  const night = isNight(entry.time, place);
  const amount = hourTileAmount(entry, units.rain);
  const strongChance = (entry.precipChance ?? 0) >= 30;
  const detail = agreementForHour(entry, place.timeZone, sources);
  let agHtml = "";
  if (detail) {
    const key = `ag-${agreementStore.length}`;
    agreementStore.push(detail);
    agHtml = `<div class="hour-tile-ag">${renderAgreementBadge(detail.percent, `data-action="open-agreement" data-ag-key="${key}"`)}</div>`;
  } else if (reservesAgreement) {
    agHtml = `<div class="hour-tile-ag hour-tile-ag-empty"></div>`;
  }

  return `<div class="hour-tile">
    <div class="hour-time">${esc(formatHour(entry.time, place.timeZone))}</div>
    ${conditionIconSvg(entry.condition, { night, size: 30, cloudPct: entry.cloudPct, rate: hourlyRate(entry) })}
    <div class="hour-temp">${esc(formatShortTemp(entry.temp, units.temperature))}</div>
    <div class="hour-chance${strongChance ? " is-strong" : ""}">${entry.precipChance != null ? esc(formatPercent(entry.precipChance)) : ""}</div>
    <div class="hour-amount">
      ${
        amount
          ? `${uiIcon(amount.kind === "snow" ? "snowflake" : "drop", 9)} <span>${esc(amount.text)}</span>`
          : ""
      }
    </div>
    ${agHtml}
  </div>`;
}

function renderHourlyCard(forecast, now, agreementStore, units) {
  const entries = upcomingHours(forecast.hourlyStrip, now);
  if (!entries.length) return "";
  const tz = forecast.place.timeZone;
  const anyWet = entries.some((e) => {
    const b = ribbonBand(e);
    return b !== "none" && b !== "unknown";
  });
  const showsAgreement = entries.some((e) => e.agreement != null);
  const groups = groupHourlyByDay(entries, forecast.place, now);
  const ribbonHeight = anyWet ? 46 : 24;

  // Desktop 4-hour vertical list (matches HourlyCard.swift #if os(macOS))
  const desktopRowsHtml = entries
    .slice(0, 4)
    .map((hour) => {
      const night = isNight(hour.time, forecast.place);
      const detail = agreementForHour(hour, tz, forecast.sources);
      let agHtml = "";
      if (detail) {
        const key = `ag-${agreementStore.length}`;
        agreementStore.push(detail);
        agHtml = renderAgreementBadge(detail.percent, `data-action="open-agreement" data-ag-key="${key}"`);
      }
      return `<div class="hourly-desktop-row">
        <span class="hourly-desktop-time">${esc(formatHour(hour.time, tz))}</span>
        <span class="hourly-desktop-right">
          ${conditionIconSvg(hour.condition, { night, size: 24, cloudPct: hour.cloudPct, rate: hourlyRate(hour) })}
          <span class="hourly-desktop-temp">${esc(formatShortTemp(hour.temp, units.temperature))}</span>
          ${agHtml}
        </span>
      </div>`;
    })
    .join("");

  const stripHtml = groups
    .map((group, idx) => {
      const divider = idx > 0 ? `<div class="hourly-day-divider" aria-hidden="true"></div>` : "";
      const tiles = group.entries
        .map((e) => renderHourTile(e, forecast.place, forecast.sources, showsAgreement, agreementStore, units))
        .join("");
      const ribbon = renderRainRibbonSvg(group.entries, now, 60, 6, ribbonHeight, `rib-${idx}`);
      return `${divider}<div class="hourly-day-group">
        <div class="hourly-day-title">${esc(group.shortTitle)}</div>
        <div class="hourly-tiles-row">${tiles}</div>
        ${ribbon}
      </div>`;
    })
    .join("");

  const next12 = entries.slice(0, 12);
  const wetSoon = next12.some((e) => (e.precipMM ?? 0) >= 0.05);

  return `<section class="g2-section hourly-card" aria-label="Hour by hour">
    <div class="card-header">
      <h2>Hour by hour</h2>
      <button type="button" class="info-icon-btn" data-action="open-hourly-info" aria-label="About Hour by hour">
        ${uiIcon("info", 15)}
      </button>
    </div>
    <div class="hourly-desktop-list">${desktopRowsHtml}</div>
    <div class="hourly-scroll">${stripHtml}</div>
    ${
      wetSoon || anyWet
        ? `<div class="ribbon-footer">
            ${
              wetSoon
                ? `<div class="ribbon-spell">${uiIcon("drop", 10)} <span>${esc(ribbonSpell(next12, tz, units.rain))}</span></div>`
                : ""
            }
            ${
              anyWet
                ? `<div class="ribbon-key" aria-hidden="true">
                    <span><i style="background:#8CD3FF"></i>Light</span>
                    <span><i style="background:#4E9BFF"></i>Moderate</span>
                    <span><i style="background:#B794FF"></i>Heavy</span>
                    <span><i class="ribbon-key-snow"></i>Snow</span>
                  </div>`
                : ""
            }
          </div>`
        : ""
    }
  </section>`;
}

// MARK: 14-day Forecast Card (mirrors DayRows.swift)

function renderDayAmountHtml(day, units) {
  const amt = dayAmount(day, units.rain);
  if (amt.kind === "dry") {
    return `<span class="day-precip is-dry">Dry</span>`;
  }
  if (amt.kind === "unknown") {
    return `<span class="day-precip is-dry">${MISSING}</span>`;
  }
  if (amt.snowText) {
    return `<span class="day-precip is-mixed">
      <span class="precip-ico">${uiIcon("drop", 9)}</span><span>${esc(amt.text)}</span>
      <span class="precip-ico">${uiIcon("snowflake", 9)}</span><span>${esc(amt.snowText)}</span>
    </span>`;
  }
  if (amt.kind === "snow") {
    return `<span class="day-precip is-snow"><span class="precip-ico">${uiIcon("snowflake", 9)}</span><span>${esc(amt.text)}</span></span>`;
  }
  if (amt.kind === "mixed") {
    return `<span class="day-precip is-mixed"><span class="precip-ico">${uiIcon("drop", 9)}</span><span class="precip-ico">${uiIcon("snowflake", 9)}</span><span>${esc(amt.text)}</span></span>`;
  }
  return `<span class="day-precip is-rain"><span class="precip-ico">${uiIcon("drop", 9)}</span><span>${esc(amt.text)}</span></span>`;
}

function renderDayPanel(day, forecast, dayHours, dayFog, now, units, sky) {
  const noStation = forecast.place.consensusOnly;
  const emptyRing = noStation || !day.highScored;
  const amt = dayAmount(day, units.rain);
  const winds = dayHours.map((h) => h.windKMH).filter((v) => v != null);
  const strongestWind = winds.length ? Math.max(...winds) : null;
  const tz = forecast.place.timeZone;

  const facts = [
    { label: "High", value: formatTemp(day.high, units.temperature) },
    { label: "Low", value: formatTemp(day.low, units.temperature) },
    { label: "Precipitation", value: formatPrecip(day.precipMM, units.rain) },
  ];
  if (amt.snowText && day.precipMM != null && day.snowShare != null) {
    facts.push({ label: "Rain", value: formatPrecip(day.precipMM * (1 - day.snowShare), units.rain) });
    facts.push({ label: "Snow", value: amt.snowText });
  }
  facts.push({ label: chanceLabel(units.rain), value: formatPercent(day.precipChance) });
  if (strongestWind != null) {
    facts.push({ label: "Wind up to", value: formatWind(strongestWind, units.wind) });
  }

  const normalLine = normalCompareLine(day, units.temperature);
  const normalHtml = day.normal
    ? `<div class="panel-section">
        <div class="panel-caps">COMPARED WITH NORMAL</div>
        <div class="panel-facts">
          <div class="fact-tile"><div class="fact-label">Normal high</div><div class="fact-value">${esc(formatTemp(day.normal.high, units.temperature))}</div></div>
          <div class="fact-tile"><div class="fact-label">Normal low</div><div class="fact-value">${esc(formatTemp(day.normal.low, units.temperature))}</div></div>
        </div>
        ${normalLine ? `<div class="normal-line">${esc(normalLine)}</div>` : ""}
        ${
          forecast.normals?.stationName
            ? `<div class="panel-footnote">1991 to 2020 normal from ${esc(forecast.normals.stationName)} (ECCC daily climate records).</div>`
            : ""
        }
      </div>`
    : "";

  const fogHtml = dayFog.length
    ? `<div class="panel-fog-box">
        <div class="panel-caps">${uiIcon("fog", 12)} FOG AND MIST</div>
        ${dayFog.map((m) => `<div class="panel-fog-text">${esc(m.periodName ? `${m.periodName}: ${m.text}` : m.text)}</div>`).join("")}
        ${
          forecast.fog
            ? `<div class="panel-footnote">Issued ${esc(formatClock(forecast.fog.issuedAt, tz))}. ${esc(forecast.fog.credit)}</div>`
            : ""
        }
      </div>`
    : "";

  const hoursHtml = dayHours.length
    ? `<div class="panel-section">
        <div class="panel-caps">THROUGH THE DAY</div>
        <div class="hourly-scroll panel-hours-row">
          ${dayHours.map((h) => renderHourTile(h, forecast.place, forecast.sources, false, [], units)).join("")}
        </div>
      </div>`
    : "";

  const certHead = emptyRing
    ? "Certainty not measured"
    : `${formatPercent(day.certainty)} Certainty · ${day.certaintyTier ?? MISSING}`;
  const certNote = forecast.isPointForecast
    ? "Local track record unavailable"
    : noStation
      ? "No weather station here to check against"
      : emptyRing
        ? "Not checked this far ahead yet"
        : `Chance the high lands within ${certaintyBand(units.temperature)} of our number`;

  const waveBlock =
    day.high != null
      ? `${renderForecastHigh(day, {
          title: `Day ${day.day} high`,
          noStation,
          large: false,
          besideReading: false,
          sky,
          forecast,
          units,
          infoDay: day.day,
        })}
        ${renderSourceWeights(day, {
          sources: forecast.sources,
          placeName: forecast.place.name,
          units,
          collapsible: false,
        })}`
      : "";

  return `<div class="day-panel">
    ${waveBlock}
    ${
      day.condition
        ? `<div class="panel-cond-row">
            ${conditionIconSvg(day.condition, { size: 36, sunnyBreaks: day.hasSunnyBreaks })}
            <span class="panel-cond-word">${esc(conditionWord(day.condition, day.hasSunnyBreaks))}</span>
          </div>`
        : ""
    }
    <div class="panel-facts">
      ${facts
        .map(
          (f) => `<div class="fact-tile">
            <div class="fact-label">${esc(f.label)}</div>
            <div class="fact-value">${esc(f.value)}</div>
          </div>`
        )
        .join("")}
    </div>
    ${normalHtml}
    ${fogHtml}
    ${hoursHtml}
    <div class="panel-certainty">
      <div class="panel-certainty-left">
        ${renderCertaintyBadge(day, emptyRing)}
        <div>
          <div class="panel-cert-head">${esc(certHead)}</div>
          <div class="panel-cert-note">${esc(certNote)}</div>
        </div>
      </div>
      <button type="button" class="consensus-pill-btn" data-action="open-day-consensus" data-day="${day.day}">
        ${brandCirclesSvg(20)}
        <span>Consensus</span>
      </button>
    </div>
  </div>`;
}

function renderDayRow(day, forecast, now, expandedDay, units, sky) {
  const isExpanded = expandedDay === day.day;
  const noStation = forecast.place.consensusOnly;
  const emptyRing = day.day === 0 || noStation || !day.highScored || day.certainty == null;
  const dayHours = hoursForDay(day.date, forecast.hourlyStrip, forecast.place.timeZone, now);
  const dayFog = forecast.fog ? fogMentionsForDate(forecast.fog, day.date, now) : [];
  const clouds = dayHours.map((h) => h.cloudPct).filter((v) => v != null);
  const avgCloud = clouds.length ? Math.round(clouds.reduce((a, b) => a + b, 0) / clouds.length) : null;
  const rates = dayHours.map(hourlyRate).filter((v) => v != null);
  const maxRate = rates.length ? Math.max(...rates) : null;
  const lowStr = formatShortTemp(day.low, units.temperature);
  const highStr = formatShortTemp(day.high, units.temperature);

  return `<div class="day-row-wrap${isExpanded ? " is-expanded" : ""}">
    <button type="button" class="day-row" data-action="toggle-day" data-day="${day.day}" aria-expanded="${isExpanded ? "true" : "false"}">
      <span class="day-row-top">
        <span class="day-date">
          <span class="day-wd">${esc(formatWeekday(day.date))}</span>
          <span class="day-dm">${esc(formatDayMonth(day.date))}</span>
        </span>
        ${
          day.condition
            ? `<span class="day-icon">${conditionIconSvg(day.condition, { size: 30, cloudPct: avgCloud, rate: maxRate, sunnyBreaks: day.hasSunnyBreaks })}</span>`
            : ""
        }
        <span class="day-spacer"></span>
        <span class="day-range">${esc(`${lowStr} to ${highStr}`)}</span>
        ${renderCertaintyBadge(day, emptyRing)}
        <span class="day-chevron">${uiIcon(isExpanded ? "chevron-up" : "chevron-down", 12)}</span>
      </span>
      <span class="day-row-bottom">
        <span class="day-cond-line">
          ${day.condition ? `<span class="day-cond-word">${esc(conditionWord(day.condition, day.hasSunnyBreaks))}</span>` : ""}
          ${dayFog.length ? `<span class="day-fog-mark">${uiIcon("fog", 10)} ${esc(fogShortLabel(dayFog))}</span>` : ""}
        </span>
        <span class="day-precip-group">
          ${renderDayAmountHtml(day, units)}
          ${day.day !== 0 ? `<span class="day-chance">${esc(formatPercent(day.precipChance))}</span>` : ""}
        </span>
      </span>
    </button>
    ${isExpanded ? renderDayPanel(day, forecast, dayHours, dayFog, now, units, sky) : ""}
  </div>`;
}

function renderForecastCard(forecast, now, state, units, sky) {
  const days = upcomingDaysFor(forecast, now);
  const fresh = freshnessInfo(forecast, now);

  return `<section class="g2-section forecast-card" aria-label="14-day forecast">
    <div class="forecast-head">
      <div class="card-header">
        <h2>14-day forecast</h2>
        <button type="button" class="info-icon-btn" data-action="open-certainty-info" aria-label="What the Certainty rings mean">
          ${uiIcon("info", 15)}
        </button>
      </div>
      <div class="freshness-line${fresh.isStale ? " is-stale" : ""}">
        ${uiIcon("clock", 13)}
        <span>${esc(fresh.headerText)}</span>
      </div>
    </div>
    <div class="days-list">
      ${days.map((d) => renderDayRow(d, forecast, now, state.expandedDay, units, sky)).join("")}
    </div>
  </section>`;
}

// MARK: Credits Footer

export function renderCreditsFooter(forecast) {
  const count = forecast.modelIDs.length;
  const openMeteoCredit = forecast.credits.find((c) => /open[-\u2011]meteo/i.test(c.text));
  const openMeteoUrl = safeCreditUrl(openMeteoCredit?.url) ?? "https://open-meteo.com/";

  return `<footer class="credits-footer">
    <div class="source-pill">
      <button type="button" class="source-pill-btn" data-action="open-credits">
        ${brandCirclesSvg(16)}
        <span class="underline-link">Adaptive Consensus™</span>
      </button>
      <span class="source-provider">${esc(footerMiddle(count))}<a class="underline-link" href="${esc(openMeteoUrl)}" target="_blank" rel="noopener noreferrer">Open-Meteo.com</a></span>
    </div>
  </footer>`;
}

// MARK: Full Weather Page

export function renderWeatherPage(state, sky) {
  const forecast = state.forecast;
  const now = state.now;

  if (state.loading && !forecast) {
    return `<div class="empty-state-wrap">
      <div class="loader-box">
        <div class="loader-circles">${brandCirclesSvg(40)}</div>
        <div class="loader-caption">Loading forecast</div>
      </div>
    </div>`;
  }

  if (!forecast) {
    return `<div class="empty-state-wrap">
      <section class="card empty-card">
        ${brandCirclesSvg(48)}
        <h2>No forecast yet</h2>
        <p>${esc(state.error || "Could not load the forecast.")}</p>
        <button type="button" class="retry-btn" data-action="retry-load">Try again</button>
      </section>
    </div>`;
  }

  const place = forecast.place;
  const localTime = formatPlaceDateTime(now, place.timeZone);
  const painted = Boolean(sky?.paintingUrl);

  let infoBtn = "";
  if (place.consensusOnly) {
    infoBtn = `<button type="button" class="place-info-btn is-no-station" data-action="open-no-station-info" aria-label="${forecast.isPointForecast ? "Local track record unavailable" : "No local weather station"}">
      ${uiIcon("info-filled", 22)}
    </button>`;
  } else if (place.isTownBlend) {
    infoBtn = `<button type="button" class="place-info-btn is-town-blend" data-action="open-town-blend-info" aria-label="How ${esc(place.name)} is checked">
      ${uiIcon("info-filled", 22)}
    </button>`;
  }

  const agreementStore = [];
  state.agreementDetails = agreementStore;
  const units = unitsFromSettings(state.settings);

  const heroBody = forecast.now
    ? renderNowHero(forecast, now, units)
    : renderModelNowHero(forecast, now, state, units);

  const localNow = localDateOf(now, place.timeZone);
  const tomorrowDate = localNow ? localDateAddDays(localNow, 1) : null;
  const tomorrow = tomorrowDate
    ? upcomingDaysFor(forecast, now).find((d) => d.date.raw === tomorrowDate.raw)
    : null;

  const tomorrowHtml =
    tomorrow && tomorrow.high != null
      ? `<div class="weather-hero-tomorrow">
          ${renderForecastHigh(tomorrow, {
            title: "Tomorrow",
            spokenTitle: "Tomorrow’s high",
            noStation: place.consensusOnly,
            large: true,
            besideReading: true,
            sky,
            forecast,
            units,
            infoDay: tomorrow.day,
          })}
        </div>`
      : "";

  const readingsStripHtml = forecast.now ? renderNowReadingsStrip(forecast, now, state, units) : "";
  const alertsHtml = renderAlertsSection(forecast, now);

  const nextDayHtml = renderNextDayCard(forecast, now, agreementStore, units);
  const hourlyHtml = renderHourlyCard(forecast, now, agreementStore, units);
  const forecastHtml = renderForecastCard(forecast, now, state, units, sky);
  const threeColItems = [nextDayHtml, hourlyHtml, forecastHtml].filter(Boolean);

  return `<div class="weather-page">
    <div class="weather-top-grid${tomorrowHtml ? " has-tomorrow" : ""}">
      <div class="weather-hero-reading${painted ? " has-masthead-painting" : ""}">
        ${renderSkyIllustration(sky, { wave: false })}
        <div class="weather-hero-copy${painted ? " sky-text-backdrop" : ""}">
          <header class="place-header sky-scrim-label">
            <div class="place-title-block">
              <h1>${esc(place.name)}</h1>
              <div class="place-local-time">${esc(localTime)}</div>
            </div>
            ${infoBtn}
          </header>
          ${heroBody}
        </div>
      </div>
      ${tomorrowHtml}
      ${state.showingSaved ? '<div class="saved-forecast-status" role="status">Showing the last saved forecast. <button type="button" class="retry-btn" data-action="retry-load">Try again</button></div>' : ""}
      ${alertsHtml}
      ${readingsStripHtml}
    </div>
    <div class="weather-three-col" style="--col-count:${threeColItems.length}">
      ${threeColItems.join('<div class="weather-col-divider" aria-hidden="true"></div>')}
    </div>
    ${renderCreditsFooter(forecast)}
  </div>`;
}

// MARK: Modals

export function renderModal(state) {
  const modal = state.modal;
  if (!modal) return "";
  const forecast = state.forecast;
  const now = state.now;
  const units = unitsFromSettings(state.settings);

  const noteModalType =
    !state.page || state.page === "weather" ? unverifiedNoteModalType(forecast, now, units) : null;

  let title = "";
  let body = "";

  if (forecast?.isPointForecast && ["no-station", "certainty-info"].includes(modal.type)) {
    title = "Local track record unavailable";
    const condNote =
      modal.type === "certainty-info" && noteModalType === "certainty-info"
        ? `<p>${UNVERIFIED_INFO_NOTE}</p>`
        : "";
    body = `<p>Each model counts equally here. Certainty stays empty until the forecast has a local track record.</p>${condNote}`;
  } else if (modal.type === "no-station" && forecast) {
    const count = forecast.modelIDs.length;
    const models = count === 1 ? "1 model" : `${count} models`;
    title = "No local weather station";
    body = `<p>There's no weather station here, so the forecast is a plain average of ${esc(models)}, without local scoring. Certainty can't be measured without a station, so each day's Certainty ring stays empty, with a dash.</p>`;
  } else if (modal.type === "town-blend" && forecast) {
    const st = forecast.place.truthStation;
    const town = st?.townCorrection;
    const last = lastScoredDay(forecast) ?? 7;
    title = `How ${forecast.place.name} is checked`;
    body =
      st && town
        ? `<p>${esc(forecast.place.name)}'s forecast is for town. Each model's say comes from its record at ${esc(st.name)}, and its habit fix and Certainty from the town air station, ${esc(town.name)}. Days 1 to ${last} are checked this way; later days and rain are a plain average of the models.</p>`
        : `<p>This place's forecast combines airport and town weather station checks.</p>`;
  } else if (modal.type === "now-info" && forecast?.now) {
    const obs = forecast.now;
    const age = observationAge(obs.cardAsOf, now);
    const today = localTodayFor(forecast, now);
    const hasToday = Boolean(today && (today.high != null || today.low != null));
    title = "About this observation";
    body = nowInfoLines(obs, now, age, hasToday, forecast.place.timeZone)
      .map((l) => `<p>${esc(l)}</p>`)
      .join("");
  } else if (modal.type === "model-now-info") {
    title = "Model estimate";
    body = `<p>No station reading is shown here right now. The temperature, feels like and sky are the forecast models' values for this hour, not a measurement.</p><p>High and low are today's forecast.</p>`;
  } else if (modal.type === "next-day-info") {
    title = "Next 24 hours";
    const note = noteModalType === "next-day-info" ? `<p>${UNVERIFIED_INFO_NOTE}</p>` : "";
    body = `<p>The next four parts of the day use local time. Tap a number beside a temperature to see how closely the models agree.</p>${note}`;
  } else if (modal.type === "hourly-info") {
    title = "Hour by hour";
    const note = noteModalType === "hourly-info" ? `<p>${UNVERIFIED_INFO_NOTE}</p>` : "";
    body = `<p>Each hour is tuned from the same forecast models as the days, with no habit fix and no Certainty.</p>${note}`;
  } else if (modal.type === "forecast-high-info" && forecast) {
    const day = forecast.days.find((d) => d.day === modal.day) ?? upcomingDaysFor(forecast, now)[0];
    title = modal.title || "Forecast high";
    const lines = [];
    if (day && waveLayout(day)) {
      lines.push(
        day.certainty == null
          ? "Each line is one forecast source. Without local station scores, every source counts equally."
          : "Each line is one forecast source, placed at its high after we correct its usual error. Thicker lines carry more weight."
      );
    }
    if (day && day.certainty != null) {
      lines.push(
        units.temperature === "celsius"
          ? "The ring is our track record: the chance the high lands within 2° of our number."
          : "The ring is our track record: the chance the high lands within 3.6°F of our number."
      );
    } else {
      lines.push("Certainty needs readings from a local weather station, so this ring stays empty.");
    }
    body = lines.map((l) => `<p>${esc(l)}</p>`).join("");
  } else if (modal.type === "source-weights-info") {
    title = "Source weights";
    body = `<p>The bars show each source’s share of the forecast high.</p>`;
  } else if (modal.type === "consensus-step-info") {
    title = modal.title || "Consensus";
    body = `<p>${esc(modal.body || "")}</p>`;
  } else if (modal.type === "marine-days-info") {
    title = "Next days";
    body = `<p>Bar: lowest to highest wind. Orange tick: strongest gust. Yellow line: 20${NBSP}kt, where strong wind starts. The level follows the highest wind.</p>`;
  } else if (modal.type === "certainty-info" && forecast) {
    const condNote = noteModalType === "certainty-info" ? `<p>${UNVERIFIED_INFO_NOTE}</p>` : "";
    if (forecast.place.consensusOnly) {
      const count = forecast.modelIDs.length;
      const models = count === 1 ? "1 model" : `${count} models`;
      title = "No local weather station";
      body = `<p>There's no weather station here, so the forecast is a plain average of ${esc(models)}, without local scoring. Certainty can't be measured without a station, so each day's Certainty ring stays empty, with a dash.</p>${condNote}`;
    } else {
      title = "Certainty";
      const firstDay = forecast.days.find((d) => d.certainty != null);
      const last = lastScoredDay(forecast);
      const dots = firstDay ? filledDots(firstDay.certainty) : 0;
      const band = certaintyBand(units.temperature);
      body = `<p>${esc(certaintyExplainer(units.temperature))}</p>
        ${
          firstDay
            ? `<div class="cert-example-box">
                <div class="cert-example-left">
                  <div class="cert-example-pct">${esc(formatPercent(firstDay.certainty))}</div>
                  <div class="cert-example-day">${esc(formatWeekday(firstDay.date))}</div>
                </div>
                <div>
                  <div class="cert-dots" aria-hidden="true">${Array.from({ length: 10 }, (_, i) => `<span class="cert-dot${i < dots ? " is-filled" : ""}" style="${i < dots ? `background:${tierColor(firstDay.certaintyTier)}` : ""}"></span>`).join("")}</div>
                  <div class="cert-example-note">means about ${dots} of every 10 days like this land within ${esc(band)}</div>
                </div>
              </div>`
            : ""
        }
        <div class="cert-legend">
          <div class="cert-legend-item"><span class="legend-dot" style="background:${PALETTE.tierHigh}"></span><div><strong>High</strong><div>75% and up</div></div></div>
          <div class="cert-legend-item"><span class="legend-dot" style="background:${PALETTE.tierMedium}"></span><div><strong>Medium</strong><div>50% to 74%</div></div></div>
          <div class="cert-legend-item"><span class="legend-dot" style="background:${PALETTE.tierLow}"></span><div><strong>Low</strong><div>under 50%</div></div></div>
        </div>
        ${last ? `<p>Certainty is measured on days 1 to ${last} here. Later rings stay empty.</p>` : ""}${condNote}`;
    }
  } else if (modal.type === "fog-now" && forecast) {
    const tz = forecast.place.timeZone;
    const localNow = localDateOf(now, tz);
    const slot = Math.floor(localHourOf(now, tz) / 6);
    const mentions = forecast.fog ? fogMentionsForSlot(forecast.fog, localNow, slot, now) : [];
    const fogHint = forecast.now?.fogHint ?? null;
    if (!fogHint && !mentions.length) return "";
    title = "Possible fog";
    const sections = [];
    if (fogHint) {
      sections.push(
        `<h4 class="modal-section-head">Station reading</h4>
         <p class="modal-strong">${esc(fogHintReadingLine(fogHint, units))}</p>
         <p class="modal-muted">${esc(FOG_HINT_EXPLAINER)}</p>`
      );
    }
    if (mentions.length && forecast.fog) {
      if (fogHint) sections.push(`<hr class="modal-hr">`);
      sections.push(
        `${mentions.map((m) => `<p class="modal-strong">${esc(m.periodName ? `${m.periodName}: ${m.text}` : m.text)}</p>`).join("")}
         <p class="modal-muted">Issued ${esc(formatClock(forecast.fog.issuedAt, tz))}<br>${esc(forecast.fog.credit)}</p>`
      );
    }
    body = sections.join("");
  } else if (modal.type === "agreement" && modal.detail) {
    const d = modal.detail;
    title = "Consensus strength";
    body = `<div class="modal-subtitle">${esc(d.title)}</div>
      <div class="agree-modal-lead">
        ${renderAgreementBadge(d.percent)}
        <p>${esc(agreementVerdictLine(d, units.temperature))}</p>
      </div>
      ${
        d.models.length
          ? `<div class="agree-table">
              <div class="agree-tr agree-th"><span></span><span>Source</span><span class="num">Temp</span><span class="num">Rain</span><span></span></div>
              <div class="agree-tr agree-ours">
                <span class="src-dot src-dot-ours"></span>
                <span>Our number</span>
                <span class="num">${esc(formatTemp(d.published, units.temperature))}</span>
                <span class="num">${esc(formatPrecip(d.publishedPrecipMM, units.rain))}</span>
                <span></span>
              </div>
              ${d.models
                .map(
                  (m) => `<div class="agree-tr">
                    <span class="src-dot" style="background:${sourceColor(m.id)}"></span>
                    <span class="src-name">${esc(m.label)}</span>
                    <span class="num">${esc(formatTemp(m.temp, units.temperature))}</span>
                    <span class="num">${esc(formatPrecip(m.precipMM, units.rain))}</span>
                    <span class="agree-check">${m.within ? uiIcon("check", 12) : ""}</span>
                  </div>`
                )
                .join("")}
            </div>`
          : ""
      }
      <p class="modal-muted">Consensus strength shows how closely the forecast sources match each other. It is not a measure of accuracy.</p>`;
  } else if (modal.type === "alert" && forecast?.alerts) {
    const active = activeAlerts(forecast.alerts, now);
    const ev = active[modal.index];
    if (!ev) return "";
    const tz = forecast.place.timeZone;
    const style = alertLevelStyle(ev.colour);
    const link = safeEcccUrl(ev.url) ?? safeEcccUrl(forecast.alerts.pageURL);
    title = "Alert";
    body = `<div class="alert-detail-head">
        <span class="alert-detail-bar" style="background:${style.fill}"></span>
        <div class="alert-detail-desc">${esc(ev.description)}</div>
      </div>
      <div class="alert-detail-rows">
        ${ev.type ? `<div><span class="modal-muted">Type</span><span>${esc(ev.type)}</span></div>` : ""}
        ${ev.issuedAt ? `<div><span class="modal-muted">Issued</span><span>${esc(formatAlertTime(ev.issuedAt, now, tz))}</span></div>` : ""}
        ${ev.expiresAt ? `<div><span class="modal-muted">Expires</span><span>${esc(formatAlertTime(ev.expiresAt, now, tz))}</span></div>` : ""}
      </div>
      <p>Environment Canada's city page gives this headline. The full alert is on its page.</p>
      ${
        link
          ? `<p><a class="inline-link" href="${esc(link)}" target="_blank" rel="noopener noreferrer">${uiIcon("external", 14)} Read the full alert on weather.gc.ca</a></p>`
          : ""
      }
      <hr class="modal-hr">
      <p class="modal-muted">Shown exactly as Environment Canada sent it. Cedar Sky is an independent app, not Environment Canada.<br>${esc(forecast.alerts.credit)}</p>`;
  } else if (modal.type === "day-consensus" && forecast) {
    const day = forecast.days.find((d) => d.day === modal.day);
    if (!day) return "";
    const noStation = forecast.place.consensusOnly;
    const empty = noStation || !day.highScored;
    const sourceLabels = new Map(forecast.sources.map((s) => [s.id, shortSourceName(s.label)]));
    const weighted = day.weights.filter((w) => w.weight > 0);
    const totalW = weighted.reduce((s, w) => s + w.weight, 0) || 1;
    const dots = filledDots(day.certainty);
    const pillColors = tierPillColors(day.certaintyTier);

    title = `Consensus for ${formatSpokenDate(day.date)}`;
    body = `${
      empty
        ? `<div class="cert-box">
            <div class="cert-box-top">
              ${renderCertaintyBadge(day, true)}
              <p>${esc(
                forecast.isPointForecast
                  ? "Local track record unavailable"
                  : noStation
                    ? "Certainty needs readings from a local weather station, and there isn't one here."
                    : "This far ahead the models are a plain average here, not yet checked against the stations, so there is no Certainty."
              )}</p>
            </div>
          </div>`
        : `<div class="cert-box">
            <div class="cert-box-top">
              <div class="big-cert-ring">
                ${renderCertaintyRing(day.certainty, day.certaintyTier, 64, 5, false)}
                <span class="big-cert-text">${esc(formatPercent(day.certainty))}</span>
              </div>
              <div>
                <span class="tier-pill" style="background:${pillColors.fill};color:${pillColors.ink}">${esc(day.certaintyTier ?? MISSING)}</span>
                <p>${esc(certaintyOddsSentence(day, units.temperature))}</p>
              </div>
            </div>
            <div class="panel-caps">WHAT ${esc(formatPercent(day.certainty))} LOOKS LIKE</div>
            <div class="cert-dots" aria-hidden="true">${Array.from({ length: 10 }, (_, i) => `<span class="cert-dot${i < dots ? " is-filled" : ""}" style="${i < dots ? `background:${tierColor(day.certaintyTier)}` : ""}"></span>`).join("")}</div>
            <p class="modal-muted">${esc(certaintyDotsSentence(day, units.temperature))}</p>
          </div>`
    }
    <div class="panel-caps">${esc(dayConsensusHeading(day, noStation))}</div>
    ${
      empty
        ? `<p class="modal-muted">${esc(
            noStation
              ? "With no local scores, every model counts the same."
              : "With no local scores this far ahead, every model counts the same."
          )}</p>`
        : `<div class="source-bar" aria-hidden="true">
            ${weighted
              .map(
                (w) =>
                  `<span class="source-bar-seg" style="width:${((w.weight / totalW) * 100).toFixed(2)}%;background:${sourceColor(w.id)}"></span>`
              )
              .join("")}
          </div>`
    }
    <div class="source-weights-list">
      ${weighted
        .map(
          (w) => `<div class="source-weight-row">
            <span class="src-dot" style="background:${sourceColor(w.id)}"></span>
            <span class="src-name">${esc(sourceLabels.get(w.id) ?? w.id)}</span>
            ${empty ? "" : `<span class="src-share">${esc(formatShare(w.weight))}</span>`}
          </div>`
        )
        .join("")}
    </div>`;
  } else if (modal.type === "credits") {
    title = "Data and credits";
    const items = (forecast?.credits ?? [])
      .map((c) => {
        const url = safeCreditUrl(c.url);
        const licUrl = safeCreditUrl(c.licenceURL);
        return `<li>
          <div>${url ? `<a class="inline-link" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(c.text)}</a>` : esc(c.text)}</div>
          ${c.licence ? `<div class="modal-muted">${licUrl ? `<a class="inline-link" href="${esc(licUrl)}" target="_blank" rel="noopener noreferrer">${esc(c.licence)}</a>` : esc(c.licence)}</div>` : ""}
        </li>`;
      })
      .join("");
    body = `<p>Cedar Sky weighs up to 12 weather models by their local track record.</p>
      ${items ? `<ul class="modal-credits-list">${items}</ul>` : ""}
      <hr class="modal-hr">
      <p class="modal-muted">Sky paintings made for Cedar Sky. Typography: Inter (SIL Open Font License 1.1). Icons: custom inline SVGs (MIT). No analytics, no cookies, no tracking.</p>`;
  }

  return `<div class="modal-backdrop" data-action="close-modal">
    <div class="modal-sheet" role="dialog" aria-modal="true" aria-labelledby="modal-title">
      <div class="modal-head">
        <h3 id="modal-title">${esc(title)}</h3>
        <button type="button" class="modal-close-btn" data-action="close-modal" aria-label="Close">${uiIcon("close", 18)}</button>
      </div>
      <div class="modal-body">${body}</div>
      <div class="modal-foot">
        <button type="button" class="modal-done-btn" data-action="close-modal">Done</button>
      </div>
    </div>
  </div>`;
}
