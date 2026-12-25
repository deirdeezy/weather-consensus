// Pure HTML renderers for the Cedar Sky web app (Look H, mirroring MOCK_H.png).
// Mirrors MacForecastWindow.swift, WeatherScreen.swift, NowCard.swift,
// NextDayCard.swift, HourlyCard.swift, RainRibbon.swift, DayRows.swift,
// AgreementViews.swift, AlertViews.swift and FogViews.swift.

import {
  brandCirclesSvg,
  uiIcon,
  conditionIconSvg,
} from "../icons/weather-icons.js";
import { localDateOf, localDateAddDays, localTodayFor, upcomingDaysFor } from "./decode.js";
import { renderReadingsPanel } from "./readings.js";
import { searchState } from "./search.js";
import { stationLines } from "./point/stations.js";
import { isNight } from "./astronomy.js";
import { sourceColor, tierColor, tierPillColors, PALETTE } from "./sky.js";
import { unitsFromSettings } from "./settings.js";
import { mindIcon } from "./mind.js";
import { dayWater, partAmounts, renderDays, renderHours, renderParts } from "./outlook.js";
import {
  renderCertaintyRingSvg,
  renderForecastHigh,
  renderWeightedConsensusWaves,
  renderSourceWeights,
  waveLayout,
  waveRangeText,
} from "./waves.js";
import { feelsLikeNote } from "./feels.js";
import { isUS } from "./region.js";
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
  chanceLabel,
  certaintyBand,
  certaintyExplainer,
  certaintyDotsSentence,
  certaintyOddsSentence,
  conditionWord,
  formatWeekday,
  formatSpokenDate,
  formatClock,
  formatHour,
  formatPlaceDateTime,
  localHourOf,
  freshnessInfo,
  observationAge,
  feelsLikeFrom,
  feelsLikeLine,
  nowLabelLines,
  nowInfoLines,
  hourlyRate,
  upcomingHours,
  currentHourEntry,
  daySummarySentence,
  splitDayParts,
  footerMiddle,
  hourTileAmount,
  agreementTier,
  agreementForHour,
  agreementForPart,
  agreementVerdictLine,
  shortSourceName,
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
} from "./format.js";
import { offlineStatusLine } from "./refresh.js";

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

export function renderAgreementBadge(percent, buttonAttrs = "", { compact = false } = {}) {
  const tier = agreementTier(percent);
  const size = compact ? 26 : 34;
  const strokeWidth = compact ? 2.4 : 2.8;
  const inner = `<span class="agree-badge${compact ? " is-compact" : ""}">
    ${renderCertaintyRing(percent, tier, size, strokeWidth, false)}
    <span class="agree-badge-text">${esc(percent)}</span>
  </span>`;
  if (!buttonAttrs) return inner;
  return `<button type="button" class="agree-btn" ${buttonAttrs} aria-label="Consensus strength ${esc(percent)} percent, ${esc(tier.toLowerCase())}">${inner}</button>`;
}

export const UNVERIFIED_INFO_NOTE = "Made from the forecast sources. Not yet checked against station records.";

/** Which Weather-page info modal carries UNVERIFIED_INFO_NOTE (once per page, never on Consensus or Marine). */
export function unverifiedNoteModalType(forecast, now, units) {
  if (!forecast) return null;
  if (splitDayParts(upcomingHours(forecast.hourlyStrip, now), forecast.place, units?.rain).length > 0) return "next-day-info";
  if (hourByHour(forecast, now).length > 0) return "hourly-info";
  return "certainty-info";
}

// MARK: Sidebar & Shell

export function renderFeedbackButton(floating = false) {
  return `<button type="button" class="feedback-btn${floating ? " floating" : ""}" data-action="open-feedback" aria-label="Feedback">
    ${uiIcon("feedback", floating ? 22 : 17)}${floating ? "" : "Feedback"}
  </button>`;
}

/** Tomorrow's sources and weights for the live globe, or every source alike until there is a forecast. */
export function globeSources(forecast, now) {
  const today = forecast && now ? localDateOf(now, forecast.place.timeZone) : null;
  const day = today ? upcomingDaysFor(forecast, now).find((d) => d.date.raw === localDateAddDays(today, 1).raw) : null;
  if (day?.weights?.length) return day.weights.map((row) => ({ c: sourceColor(row.id), w: row.weight }));
  return ["#5B8DEF", "#9B7BFF", "#FFC531", "#FF6B6B", "#4FD18B", "#3FC8F0"].map((c) => ({ c, w: 1 }));
}

const PAGE_TABS = [
  { id: "weather", label: "Weather", icon: () => uiIcon("nav-weather", 18) },
  { id: "consensus", label: "Consensus", icon: (sources) => mindIcon(sources, 24) },
  { id: "marine", label: "Marine", icon: () => uiIcon("nav-marine", 18) },
];

const MOBILE_TABS = [
  { id: "weather", label: "Weather", icon: () => uiIcon("nav-weather", 24) },
  { id: "consensus", label: "Consensus", icon: (sources) => mindIcon(sources, 28) },
  { id: "marine", label: "Marine", icon: () => uiIcon("nav-marine", 24) },
  { id: "places", label: "Places", icon: () => uiIcon("nav-places", 24) },
];

function renderSidebarPageSwitcher(page, sources) {
  return `<nav class="sidebar-page-switcher" aria-label="Forecast view">
    ${PAGE_TABS.map((t) => {
      const active = page === t.id;
      return `<button type="button" class="sidebar-page-tab${active ? " is-active" : ""}" data-action="select-page" data-page="${t.id}" aria-pressed="${active ? "true" : "false"}">
        <span class="sidebar-page-icon">${t.icon(sources)}</span>
        <span>${esc(t.label)}</span>
      </button>`;
    }).join("")}
  </nav>`;
}

function renderPlacesListContent(state, inputId) {
  const choices = [...state.places, ...(state.pointChoices ?? [])];
  const search = searchState(state.searchQuery, choices, state.towns, state.searchNote);
  const savedSet = new Set(state.savedIds);
  const saved = search.matches.filter((p) => savedSet.has(p.id));
  const published = search.matches.filter((p) => !savedSet.has(p.id) && !p.id.startsWith("point-"));
  const selected = search.matches.filter((p) => !savedSet.has(p.id) && p.id === state.selectedId && p.id.startsWith("point-"));

  const renderGroup = (title, items, showHeader = true) => {
    if (!items.length) return "";
    return `<div class="sidebar-group">
      ${showHeader ? `<div class="sidebar-group-title">${esc(title)}</div>` : ""}
      ${items
        .map((p) => {
          const isSelected = p.id === state.selectedId;
          const isSaved = savedSet.has(p.id);
          return `<div class="place-row-wrap${isSelected ? " is-selected" : ""}">
            <button type="button" class="place-row" data-action="select-place" data-place-id="${esc(p.id)}" aria-current="${isSelected ? "page" : "false"}">
              <span class="place-row-icon">${uiIcon("nav-places", 16)}</span>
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

  const multipleGroups =
    [selected.length > 0, saved.length > 0, published.length > 0].filter(Boolean).length > 1;

  const searchHtml = `<div class="search-field"${state.settings?.expandedPlaces === false ? " hidden" : ""}>
    <span class="search-icon">${uiIcon("search", 14)}</span>
    <input type="search" id="${esc(inputId)}" data-search-input="places" class="search-input" value="${esc(state.searchQuery)}"
      placeholder="Search" aria-label="Search for a town or city" autocomplete="off">
    ${
      state.searchQuery
        ? `<button type="button" class="search-clear" data-action="clear-search" aria-label="Clear search">${uiIcon("x-circle", 14)}</button>`
        : ""
    }
  </div>`;

  const listHtml = `<div class="sidebar-list">
    ${renderGroup("Selected forecast", selected, true)}
    ${renderGroup("Saved places", saved, multipleGroups)}
    ${renderGroup("More places", published, multipleGroups)}
    ${search.noLocalMatches ? '<p class="sidebar-empty">None of your places match. Press Return to search Open-Meteo.</p>' : ""}
    ${search.canSearch ? '<button type="button" class="location-btn" data-action="search-towns">Search Open-Meteo</button>' : ""}
    <div class="sidebar-note" role="status">${esc(state.searchNote)}</div>
    ${renderGroup("Open-Meteo", state.towns ?? [], true)}
  </div>`;

  const footerHtml = `<div class="sidebar-footer"${state.settings?.expandedPlaces === false ? " hidden" : ""}>
    <button type="button" class="location-btn" data-action="current-location">
      ${uiIcon("pin", 13)}
      <span>Use current location</span>
    </button>
    <label class="follow-row">
      <span>Follow me</span>
      <input type="checkbox" class="follow-switch" data-action="toggle-follow" ${state.location?.following ? "checked" : ""}>
    </label>
    ${state.location?.note ? `<div class="sidebar-note" role="status">${esc(state.location.note)}</div>` : ""}
  </div>`;

  return { searchHtml, listHtml, footerHtml };
}

export function renderSidebar(state) {
  const { searchHtml, listHtml, footerHtml } = renderPlacesListContent(state, "place-search");

  return `<aside class="sidebar" aria-label="Places">
    <div class="sidebar-top-row">
      <button type="button" class="brand-header" data-action="open-about" title="About Cedar Sky">
        <img src="./brand/app-icon.svg" width="34" height="34" alt="" class="header-mark">
        <div class="brand-copy">
          <div class="brand-name">Cedar Sky</div>
        </div>
      </button>
      <button type="button" class="sidebar-settings-btn" data-action="open-settings" aria-label="Settings" title="Settings">
        ${uiIcon("menu", 17)}
      </button>
    </div>
    <div class="sidebar-tagline">The forecast that keeps score.</div>
    ${renderSidebarPageSwitcher(state.page || "weather", globeSources(state.forecast, state.now))}
    ${searchHtml}
    <h2 class="sidebar-title">Places</h2>
    ${listHtml}
    ${renderFeedbackButton()}
    ${footerHtml}
  </aside>`;
}

export function renderPlacesPage(state) {
  const { searchHtml, listHtml, footerHtml } = renderPlacesListContent(state, "mobile-place-search");

  return `<div class="places-page">
    <header class="places-page-header">
      <h1>Places</h1>
    </header>
    <section class="places-page-card">
      ${searchHtml}
      ${listHtml}
    </section>
    <section class="places-page-card places-controls-card">
      ${footerHtml}
    </section>
    <div class="sidebar-tagline places-page-tagline">The forecast that keeps score.</div>
  </div>`;
}

export function renderMobileTopBar() {
  return `<div class="mobile-topbar">
    <button type="button" class="mobile-brand-btn" data-action="open-about" title="About Cedar Sky">
      <img src="./brand/app-icon.svg" width="28" height="28" alt="" class="header-mark">
      <span class="mobile-brand-name">Cedar Sky</span>
    </button>
    <button type="button" class="menu-icon-btn" data-action="open-settings" aria-label="Settings" title="Settings">
      ${uiIcon("menu", 20)}
    </button>
  </div>`;
}

export function renderMobileTabBar(page, sources = globeSources()) {
  return `<nav class="mobile-tabbar" aria-label="Primary navigation">
    ${MOBILE_TABS.map((t) => {
      const active = page === t.id;
      return `<button type="button" class="mobile-tab${active ? " is-active" : ""}" data-action="select-page" data-page="${t.id}" aria-current="${active ? "page" : "false"}">
        <span class="mobile-tab-icon">${t.icon(sources)}</span>
        <span class="mobile-tab-label">${esc(t.label)}</span>
      </button>`;
    }).join("")}
  </nav>`;
}

export function renderPageSwitcher(page, sources = globeSources()) {
  return `<div class="switcher-row">
    <nav class="page-switcher" aria-label="Forecast view">
      ${PAGE_TABS.map((t) => {
        const active = page === t.id;
        return `<button type="button" class="page-tab${active ? " is-active" : ""}" data-action="select-page" data-page="${t.id}" aria-pressed="${active ? "true" : "false"}">
          <span class="page-tab-icon">${t.icon(sources)}</span>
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

const US_WARNINGS_URL = "https://www.weather.gov/";

function renderAlertsSection(forecast, now) {
  const tz = forecast.place.timeZone;
  if (forecast.alerts) {
    const alerts = forecast.alerts;
    const us = alerts.network === "NWS";
    const active = activeAlerts(alerts, now);
    const notChecked = !isAlertCheckGood(alerts, now);
    if (!active.length && !notChecked) return "";
    const area = alerts.siteName?.trim()
      ? `${!notChecked ? "Checked" : "Area"}: ${alerts.siteName.trim()}`
      : null;

    const activeHtml = active
      .map((ev) => {
        const style = alertLevelStyle(ev.colour);
        const ends = us ? ev.endsAt : ev.expiresAt;
        const until = ends ? `Until ${formatAlertTime(ends, now, tz)}` : null;
        const issued = us && ev.issuedAt ? `issued ${formatAlertTime(ev.issuedAt, now, tz)}` : null;
        const source = us ? [ev.office ?? alerts.source, issued].filter(Boolean).join(", ") : null;
        return `<button type="button" class="alert-banner is-tinted" style="--alert-level:${style.accent};--alert-chip:${style.chip};--alert-ink:${style.chipInk}" data-action="open-alert" data-alert-id="${esc(ev.id)}">
          <span class="alert-icon">${uiIcon("alert-triangle", 22)}</span>
          <span class="alert-body">
            <span class="alert-desc">${esc(ev.description)}</span>
            ${source ? `<span class="alert-meta">${esc(source)}</span>` : ""}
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
      const link = us ? US_WARNINGS_URL : safeEcccUrl(alerts.pageURL);
      const site = us ? "weather.gov" : "weather.gc.ca";
      notCheckedHtml = `<div class="alert-not-checked">
        <div class="alert-not-checked-title">
          ${uiIcon("alert-circle", 17)}
          <span>${esc(title)}</span>
        </div>
        <div class="alert-not-checked-body">${us ? "Warnings" : "Environment Canada alerts"} may be in effect. Check ${site}.</div>
        ${area ? `<div class="alert-meta">${esc(area)}</div>` : ""}
        ${
          link
            ? `<a class="alert-eccc-link" href="${esc(link)}" target="_blank" rel="noopener noreferrer">Open ${site}</a>`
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
  if (!forecast.fog) {
    return `<section class="alerts-section" aria-label="Weather warnings"><div class="alert-not-covered">
      <span>Warnings are not covered here yet</span>
      <button type="button" class="info-icon-btn" data-action="open-warnings-info" aria-label="About warnings here">${uiIcon("info", 15)}</button>
    </div></section>`;
  }
  return "";
}

// MARK: Now Reading & Readings Strip (G2 NowCard)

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

  const feels = feelsLikeFrom(obs.temp, obs.windKMH, obs.dewPoint, forecast.place.timeZone);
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
        <span class="now-temp-num is-optical">${esc(formatBigTemp(obs.temp, units.temperature))}</span>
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

function renderNowReadingsStrip(forecast, now, units) {
  if (!forecast.now) return renderReadingsPanel(forecast, now, units);
  const age = observationAge(forecast.now.cardAsOf, now);
  return age.state === "hidden" ? "" : renderReadingsPanel(forecast, now, units, { dimmed: age.state === "dimmed" });
}

function renderModelNowHero(forecast, now, units) {
  const tz = forecast.place.timeZone;
  const current = currentHourEntry(forecast.hourlyStrip, now);
  const today = localTodayFor(forecast, now);
  const tempUnitSym = units.temperature === "fahrenheit" ? "°F" : "°C";

  if (current) {
    const cond = current.condition;
    return `<div class="now-hero-block">
      <div class="now-hero-top-row">
        <div class="now-big-temp sky-scrim-label">
          <span class="now-temp-num is-optical">${esc(formatBigTemp(current.temp, units.temperature))}</span>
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
    </div>`;
  }

  const day = upcomingDaysFor(forecast, now).find((d) => d.day !== 0 || d.high != null || d.low != null || d.precipMM != null || d.condition);
  if (!day) return "";
  const title = `${formatWeekday(day.date).toUpperCase()}, MODEL AVERAGE`;
  return `<div class="now-hero-block">
    <div class="now-outlook-label sky-scrim-label">${esc(title)}</div>
    <div class="now-hero-top-row">
      <div class="now-big-temp sky-scrim-label">
        <span class="now-temp-num is-optical">${esc(formatBigTemp(day.high, units.temperature))}</span>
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
  </div>`;
}

// MARK: Next 24 hours (four columns over one wave, as on iPhone and Mac)

function renderNextDayCard(forecast, now, agreementStore, units) {
  const upcoming = upcomingHours(forecast.hourlyStrip, now);
  const parts = splitDayParts(upcoming, forecast.place, units.rain);
  if (!parts.length) return "";
  const tz = forecast.place.timeZone;

  const partFogs = parts.map((p) => (forecast.fog ? fogMentionsForSlot(forecast.fog, p.date, p.slot, now) : []));
  const anyFog = partFogs.some((f) => f.length > 0);

  const ring = (p) => {
    const detail = agreementForPart(p, tz, forecast.sources);
    if (!detail) return "";
    agreementStore.push(detail);
    return renderAgreementBadge(detail.percent, `data-action="open-agreement" data-ag-key="ag-${agreementStore.length - 1}"`);
  };
  const info = `<button type="button" class="info-icon-btn" data-action="open-next-day-info" aria-label="About the next 24 hours">${uiIcon("info", 15)}</button>`;
  const fogHtml = partFogs.flat().length
    ? `<div class="next24-fog">${partFogs.map((fogList, i) => fogList.map((m) => `<div class="timeline-fog">${esc(parts[i].name)}: ${esc(m.periodName ? `${m.periodName}: ${m.text}` : m.text)}</div>`).join("")).join("")}</div>`
    : "";
  const creditHtml =
    anyFog && forecast.fog && fogIsCurrent(forecast.fog, now)
      ? `<div class="next-day-fog-credit">${uiIcon("fog", 12)} <span>Issued ${esc(formatClock(forecast.fog.issuedAt, tz))}. ${esc(forecast.fog.credit)}</span></div>`
      : "";
  return renderParts(parts, { units, ring, info, foot: fogHtml + creditHtml });
}

// MARK: Hour by hour (the next 24 hours in columns)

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

/** Twenty-four hours, not 24 entries: from 48 hours out an entry covers 3 hours. */
function hourByHour(forecast, now) {
  const upcoming = upcomingHours(forecast.hourlyStrip, now);
  if (!upcoming.length) return [];
  const end = Math.min(now.getTime(), upcoming[0].time.getTime()) + 24 * 3600_000;
  return upcoming.filter((h) => h.time.getTime() < end).slice(0, 24);
}

function renderHourlyCard(forecast, now, agreementStore, units) {
  const ring = (hour) => {
    const detail = agreementForHour(hour, forecast.place.timeZone, forecast.sources);
    if (!detail) return "";
    agreementStore.push(detail);
    return renderAgreementBadge(detail.percent, `data-action="open-agreement" data-ag-key="ag-${agreementStore.length - 1}"`);
  };
  const info = `<button type="button" class="info-icon-btn" data-action="open-hourly-info" aria-label="About Hour by hour">${uiIcon("info", 15)}</button>`;
  return renderHours(hourByHour(forecast, now), { place: forecast.place, units, ring, info });
}

// MARK: 14-day forecast (columns; a tap opens the day below them)

function renderDayPanel(day, forecast, dayHours, dayFog, now, units, sky, state) {
  const noStation = forecast.place.consensusOnly;
  const emptyRing = noStation || !day.highScored;
  const winds = dayHours.map((h) => h.windKMH).filter((v) => v != null);
  const strongestWind = winds.length ? Math.max(...winds) : null;
  const tz = forecast.place.timeZone;

  const facts = [
    { label: "High", value: formatTemp(day.high, units.temperature) },
    { label: "Low", value: formatTemp(day.low, units.temperature) },
    { label: "Precipitation", value: formatPrecip(day.precipMM, units.rain) },
  ];
  // The same split as the day's column.
  const water = dayWater(day);
  const split = partAmounts({ total: day.precipMM }, water, units.rain);
  if (split?.snow) {
    if (split.rain) facts.push({ label: "Rain", value: formatPrecip(water.rainMM, units.rain) });
    facts.push({ label: "Snow", value: split.snow });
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
          onPlot: (draw) => { state.wavePlots?.push(draw); },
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

function renderForecastCard(forecast, now, state, units, sky) {
  const days = upcomingDaysFor(forecast, now);
  const tz = forecast.place.timeZone;
  const localNow = localDateOf(now, tz);
  const hoursOf = (d) => hoursForDay(d.date, forecast.hourlyStrip, tz, now);
  const fogOf = (d) => (forecast.fog ? fogMentionsForDate(forecast.fog, d.date, now) : []);
  const noRing = (d) => d.day === 0 || forecast.place.consensusOnly || !d.highScored || d.certainty == null;
  const icon = (d) => {
    const hours = hoursOf(d);
    const clouds = hours.map((h) => h.cloudPct).filter((v) => v != null);
    const rates = hours.map(hourlyRate).filter((v) => v != null);
    return {
      cloudPct: clouds.length ? Math.round(clouds.reduce((a, b) => a + b, 0) / clouds.length) : null,
      rate: rates.length ? Math.max(...rates) : null,
    };
  };
  const label = (d, leads, amount) => {
    const word = d.condition ? `${conditionWord(d.condition, d.hasSunnyBreaks)}, ` : "";
    const fog = fogOf(d);
    const chance = d.precipChance == null ? "" : `, ${chanceLabel(units.rain)} ${formatPercent(d.precipChance)}`;
    return esc(`${leads ? "Tomorrow, " : ""}${formatSpokenDate(d.date)}, ${word}${formatShortTemp(d.low, units.temperature)} to ${formatShortTemp(d.high, units.temperature)}, ${amount}${chance}, Certainty ${noRing(d) ? MISSING : `${d.certainty}%`}${fog.length ? `, ${fogShortLabel(fog)}` : ""}`);
  };
  const open = days.find((d) => d.day !== 0 && d.day === state.expandedDay);
  return renderDays(days, {
    units,
    tomorrow: localNow ? localDateAddDays(localNow, 1).raw : null,
    ring: (d) => renderCertaintyBadge(d, noRing(d)),
    label,
    icon,
    fog: (d) => (fogOf(d).length ? esc(fogShortLabel(fogOf(d))) : ""),
    open: open?.day ?? null,
    header: `<div class="section-header forecast-head-row">
      <h2>14-day forecast</h2>
      <button type="button" class="forecast-cert-head-btn" data-action="open-certainty-info" aria-label="What the Certainty rings mean">Certainty</button>
    </div>`,
    panel: open
      ? `<div class="ol-day-panel"><h3>${esc(formatSpokenDate(open.date))}</h3>${renderDayPanel(open, forecast, hoursOf(open), fogOf(open), now, units, sky, state)}</div>`
      : "",
  });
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
  const fresh = freshnessInfo(forecast, now);

  let infoBtn = "";
  if (place.consensusOnly) {
    infoBtn = `<button type="button" class="place-info-btn is-no-station" data-action="open-no-station-info" aria-label="${forecast.isPointForecast ? "Local track record unavailable" : "No local weather station"}">
      ${uiIcon("info-filled", 20)}
    </button>`;
  } else if (place.isTownBlend) {
    infoBtn = `<button type="button" class="place-info-btn is-town-blend" data-action="open-town-blend-info" aria-label="How ${esc(place.name)} is checked">
      ${uiIcon("info-filled", 20)}
    </button>`;
  }

  const agreementStore = [];
  state.agreementDetails = agreementStore;
  const units = unitsFromSettings(state.settings);

  const heroBody = forecast.now
    ? renderNowHero(forecast, now, units)
    : renderModelNowHero(forecast, now, units);

  const localNow = localDateOf(now, place.timeZone);
  const tomorrowDate = localNow ? localDateAddDays(localNow, 1) : null;
  const tomorrow = tomorrowDate
    ? upcomingDaysFor(forecast, now).find((d) => d.date.raw === tomorrowDate.raw)
    : null;

  const wavesHtml =
    tomorrow && tomorrow.high != null
      ? renderWeightedConsensusWaves(tomorrow, {
          title: "Tomorrow’s high",
          noStation: place.consensusOnly,
          forecast,
          units,
          infoDay: tomorrow.day,
          compact: state.compact === true,
          onPlot: (draw) => { state.wavePlots?.push(state.compact === true ? null : draw); },
        })
      : "";

  const tomorrowHtml = wavesHtml ? `<div class="weather-hero-waves">${wavesHtml}</div>` : "";
  const readingsStripHtml = renderNowReadingsStrip(forecast, now, units);
  const alertsHtml = renderAlertsSection(forecast, now);

  const nextDayHtml = renderNextDayCard(forecast, now, agreementStore, units);
  const hourlyHtml = renderHourlyCard(forecast, now, agreementStore, units);
  const forecastHtml = renderForecastCard(forecast, now, state, units, sky);
  const outlook = nextDayHtml + hourlyHtml + forecastHtml;

  const offlineText = offlineStatusLine(forecast, now, Boolean(state.refreshFailed), place.timeZone);
  const offlineHtml = offlineText
    ? `<div class="offline-status" role="status">${esc(offlineText)}</div>`
    : "";

  return `<div class="weather-page">
    <div class="weather-top-grid${tomorrowHtml ? " has-tomorrow" : ""}">
      <div class="weather-hero-reading">
        <div class="weather-hero-copy">
          <header class="place-header">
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
      ${offlineHtml}
      ${alertsHtml}
      ${readingsStripHtml}
    </div>
    <div class="weather-outlook">${outlook}</div>
    <div class="weather-status-bar">
      <div class="freshness-line${fresh.isStale ? " is-stale" : ""}">
        ${uiIcon("clock", 13)}
        <span>${esc(fresh.headerText)}</span>
      </div>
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
    body = `<p>No station reading is shown here right now. The temperature, feels like and sky are the forecast models' values for this hour, not a measurement.</p><p>High and low are today's forecast.</p><p>${feelsLikeNote(isUS(forecast?.place?.timeZone))}</p>`;
  } else if (modal.type === "next-day-info") {
    title = "Next 24 hours";
    const note = noteModalType === "next-day-info" ? `<p>${UNVERIFIED_INFO_NOTE}</p>` : "";
    body = `<p>The next four parts of the day use local time.</p><p>The wave shows when it falls and how hard, hour by hour. Blue is rain, white is snow.</p><p>The ring shows how closely the forecast sources agree on the temperature. Tap it for details.</p>${note}`;
  } else if (modal.type === "hourly-info") {
    title = "Hour by hour";
    const note = noteModalType === "hourly-info" ? `<p>${UNVERIFIED_INFO_NOTE}</p>` : "";
    body = `<p>Each hour is tuned from the same forecast models as the days, with no habit fix and no Certainty.</p><p>The wave shows how hard it falls. Blue is rain, white is snow.</p><p>The ring shows how closely the forecast sources agree on the temperature. Tap it for details.</p>${note}`;
  } else if (modal.type === "forecast-high-info" && forecast) {
    const day = forecast.days.find((d) => d.day === modal.day) ?? upcomingDaysFor(forecast, now)[0];
    title = modal.title || "Tomorrow’s high";
    const noStation = forecast.place.consensusOnly;
    const emptyRing = !day || noStation || day.certainty == null || day.highScored === false;
    const ringText = emptyRing ? MISSING : formatPercent(day.certainty);
    const rangeText = day ? waveRangeText(day, units.temperature) : null;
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
    const summaryHtml =
      day && day.high != null
        ? `<div class="forecast-high-modal-summary">
            <div class="forecast-high-modal-temp">${esc(formatShortTemp(day.high, units.temperature))}</div>
            <div class="forecast-high-ring-col">
              <div class="cons-big-ring" style="width:64px;height:64px">
                ${renderCertaintyRing(day.certainty, day.certaintyTier, 64, 5.5, emptyRing)}
                <span class="cons-big-ring-text${emptyRing ? " is-empty" : ""}" style="font-size:16px">${esc(ringText)}</span>
              </div>
              <span class="forecast-high-cert-label">Certainty</span>
            </div>
          </div>
          ${rangeText ? `<p class="modal-strong forecast-high-modal-range">${esc(rangeText)}</p>` : ""}`
        : "";
    body = `${summaryHtml}${lines.map((l) => `<p>${esc(l)}</p>`).join("")}`;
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
  } else if (modal.type === "warnings-info") {
    title = "Warnings";
    body = `<p>Cedar Sky shows warnings for its own list of places in Canada, and for places in the United States.</p><p>For this place, check the official weather service. In Canada, that is weather.gc.ca.</p>`;
  } else if (modal.type === "alert" && forecast?.alerts?.network === "NWS") {
    const ev = activeAlerts(forecast.alerts, now).find((e) => e.id === modal.id);
    if (!ev) return "";
    const at = (date) => esc(formatAlertTime(date, now, forecast.place.timeZone));
    const row = (label, value) => (value ? `<div><span class="modal-muted">${label}</span><span>${value}</span></div>` : "");
    title = "Warning";
    body = `<div class="alert-detail-head">
        <span class="alert-detail-bar" style="background:${alertLevelStyle(ev.colour).fill}"></span>
        <div class="alert-detail-desc">${esc(ev.description)}</div>
      </div>
      <div class="alert-detail-rows">
        ${row("Issued by", ev.office && esc(ev.office))}
        ${row("Issued", ev.issuedAt && at(ev.issuedAt))}
        ${row("Ends", ev.endsAt && at(ev.endsAt))}
        ${row("Severity", ev.severity && esc(ev.severity))}
        ${row("Area", ev.area && esc(ev.area))}
      </div>
      ${[ev.headline, ev.text, ev.instruction].filter(Boolean).map((words) => `<div class="alert-detail-text">${esc(words)}</div>`).join("")}
      <p class="alert-detail-link-secondary"><a class="inline-link" href="${US_WARNINGS_URL}" target="_blank" rel="noopener noreferrer">${uiIcon("external", 13)} Open weather.gov</a></p>
      <hr class="modal-hr">
      <p class="modal-muted">Shown exactly as the US National Weather Service sent it. Cedar Sky is an independent app, not the National Weather Service. The card's colour follows the severity the service gives.</p>`;
  } else if (modal.type === "alert" && forecast?.alerts) {
    const active = activeAlerts(forecast.alerts, now);
    const ev = modal.id == null ? active[modal.index] : active.find((e) => e.id === modal.id);
    if (!ev) return "";
    const tz = forecast.place.timeZone;
    const style = alertLevelStyle(ev.colour);
    const link = safeEcccUrl(ev.url) ?? safeEcccUrl(forecast.alerts.pageURL);
    const hasText = Boolean(ev.text);
    title = "Alert";
    body = `<div class="alert-detail-head">
        <span class="alert-detail-bar" style="background:${style.fill}"></span>
        <div class="alert-detail-desc">${esc(ev.description)}</div>
      </div>
      <div class="alert-detail-rows">
        ${ev.type ? `<div><span class="modal-muted">Type</span><span>${esc(ev.type)}</span></div>` : ""}
        ${ev.issuedAt ? `<div><span class="modal-muted">Issued</span><span>${esc(formatAlertTime(ev.issuedAt, now, tz))}</span></div>` : ""}
        ${ev.expiresAt ? `<div><span class="modal-muted">Expires</span><span>${esc(formatAlertTime(ev.expiresAt, now, tz))}</span></div>` : ""}
        ${hasText && ev.impact ? `<div><span class="modal-muted">Impact</span><span>${esc(ev.impact)}</span></div>` : ""}
        ${hasText && ev.confidence ? `<div><span class="modal-muted">Confidence</span><span>${esc(ev.confidence)}</span></div>` : ""}
        ${hasText && ev.area ? `<div><span class="modal-muted">Area</span><span>${esc(ev.area)}</span></div>` : ""}
      </div>
      ${
        hasText
          ? `<div class="alert-detail-text">${esc(ev.text)}</div>
             ${
               link
                 ? `<p class="alert-detail-link-secondary"><a class="inline-link" href="${esc(link)}" target="_blank" rel="noopener noreferrer">${uiIcon("external", 13)} Read on weather.gc.ca</a></p>`
                 : ""
             }`
          : `<p>Environment Canada's city page gives this headline. The full alert is on its page.</p>
             ${
               link
                 ? `<p><a class="inline-link" href="${esc(link)}" target="_blank" rel="noopener noreferrer">${uiIcon("external", 14)} Read the full alert on weather.gc.ca</a></p>`
                 : ""
             }`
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
