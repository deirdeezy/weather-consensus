// Cedar Sky web app entry point.
// Fetches ../places.json, ../<place>.json, ../backtest/<place>.json and ../marine/<area>.json
// over relative same-origin URLs. Searched places and current location (W3) are handled
// by place-controls, which calls Open-Meteo and ECCC GeoMet. us-warnings.js calls the US National Weather Service. No cookies, no analytics.

import {
  decodeForecast,
  decodePlacesCatalogue,
  decodeBacktest,
  decodeMarine,
  ForecastDecodeError,
} from "./decode.js";
import { skyStyleFor, cedarSkyTheme } from "./sky.js";
import { renderPageSky } from "./waves.js";
import { startMind } from "./mind.js";
import { startMoon } from "./moon.js";
import { isUS } from "./region.js";
import { createUsWarnings } from "./us-warnings.js";
import { activeAlerts } from "./format.js";
import { feedbackProgress, feedbackSteps, renderFeedback, sendFeedback } from "./feedback.js";
import { loadSettings, saveSettings, unitsFromSettings } from "./settings.js";
import { uiIcon } from "../icons/weather-icons.js";
import { placeControls } from "./place-controls.js";
import {
  retryQuietly,
  formatLastError,
  createRefreshTriggers,
  refreshDue,
  RECHECK_MS,
} from "./refresh.js";
import {
  renderSidebar,
  renderPlacesPage,
  renderFeedbackButton,
  renderMobileTopBar,
  globeSources,
  renderMobileTabBar,
  renderPageSwitcher,
  renderWeatherPage,
  renderModal,
} from "./render.js";
import { renderConsensusPage } from "./consensus.js";
import {
  DOUGLAS_CHANNEL,
  fromLocalInputValue,
  renderMarinePage,
  renderMarineWindChartSvg,
  renderMarineDetailsBody,
} from "./marine.js";
import { renderSettingsSheet } from "./settings-views.js";

const STORAGE_SAVED = "wxc_saved_places_v1";
const STORAGE_SELECTED = "wxc_selected_place_v1";
const STORAGE_PLACES = "wxc_places_v1";
const STORAGE_PUBLISHED_PREFIX = "wxc_published_v1_";

function readStorageJson(key, fallback) {
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

function writeStorageJson(key, value) {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage errors in private browsing modes.
  }
}

function resolveClock() {
  try {
    const params = new URLSearchParams(window.location.search);
    const nowParam = params.get("now");
    if (nowParam) {
      const parsed = Date.parse(nowParam);
      if (Number.isFinite(parsed)) return new Date(parsed);
    }
  } catch {
    // Ignore invalid query string.
  }
  return new Date();
}

function resolveInitialPage() {
  try {
    const p = new URLSearchParams(window.location.search).get("page");
    if (p === "weather" || p === "consensus" || p === "marine" || p === "places") return p;
  } catch {
    // Ignore invalid query string.
  }
  return "weather";
}

const initialNow = resolveClock();

const state = {
  places: [],
  savedIds: [],
  selectedId: null,
  searchQuery: "",
  page: resolveInitialPage(),
  settings: loadSettings(),
  forecast: null,
  backtest: null,
  loading: true,
  error: null,
  refreshFailed: false,
  lastError: null,
  expandedDay: null,
  nowTilesExpanded: false,
  drawerOpen: false,
  modal: null,
  settingsStack: ["root"],
  agreementDetails: [],
  consensusInfos: {},
  // Consensus interactive controls
  consensusSelectedDate: null,
  consensusSourcesExpanded: false,
  trackVar: "high",
  trackLead: 1,
  trackBasis: "archive",
  habitVar: "high",
  // Marine state
  marineDoc: null,
  marineLoading: false,
  marineExtendedOpen: false,
  marineSpecies: "chinook",
  marineLaunch: null, // the next hour, until the viewer picks one
  marineBack: null, // 4 hours after the launch, until the viewer picks one
  // FAQ & Inter licence
  faqQuery: "",
  faqExpanded: null,
  interLicenceText: null,
  now: initialNow,
};

const appRoot = document.getElementById("app");
const skyBackdrop = document.getElementById("sky-backdrop");
const modalRoot = document.getElementById("modal-root");

// Paintings already shown once: a redraw puts them straight back instead of fading in again.
const loadedSkies = new Set();
let drawnWaves = null;

// Handle sky painting load/fallback silently without broken-image icons or console errors on screen.
appRoot?.addEventListener?.(
  "load",
  (event) => {
    const target = event.target;
    if (target?.classList?.contains("page-sky-img")) {
      target.classList.add("is-loaded");
      loadedSkies.add(target.currentSrc);
      target.closest?.(".page-sky")?.classList?.add("has-painting");
    }
  },
  true
);
appRoot?.addEventListener?.(
  "error",
  (event) => {
    const target = event.target;
    if (target?.classList?.contains("page-sky-img")) {
      target.style.display = "none";
      target.closest?.(".page-sky")?.classList?.add("no-painting");
    }
  },
  true
);

function renderModalOverlay(sky) {
  if (!state.modal) return "";
  if (state.modal.type === "settings") {
    return renderSettingsSheet(state, sky);
  }
  if (state.modal.type === "marine-details") {
    return `<div class="modal-backdrop" data-action="close-modal">
      <div class="modal-sheet is-wide" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <div class="modal-head">
          <h3 id="modal-title">Marine details</h3>
          <button type="button" class="modal-close-btn" data-action="close-modal" aria-label="Close">${uiIcon("close", 18)}</button>
        </div>
        <div class="modal-body">${renderMarineDetailsBody(DOUGLAS_CHANNEL, state.marineDoc)}</div>
        <div class="modal-foot">
          <button type="button" class="modal-done-btn" data-action="close-modal">Done</button>
        </div>
      </div>
    </div>`;
  }
  return renderModal(state);
}

// W3: keep the current request and point choices separate from page navigation.
const controls = placeControls(state, {read: readStorageJson, write: writeStorageJson, render, load: loadPlace});
let forecastRequest;
let lastAttempt = null; // when the last forecast load started, in ms
let marineRequest = null;
let lastMarineAttempt = null;

const usWarnings = createUsWarnings();

/** The place whose warnings come from the US National Weather Service, or null: its file has none of its own. */
function usWarningsPlace() {
  const place = state.forecast?.place;
  const own = state.forecast?.alerts && state.forecast.alerts.network !== "NWS";
  return place && !own && isUS(place.timeZone) ? place : null;
}

function checkUsWarnings() {
  const place = usWarningsPlace();
  if (place && usWarnings.due(place.id, resolveClock())) usWarnings.check(place, resolveClock()).then(() => render());
}

// Reflow only the charts so changing the window width leaves the trip pickers alone.
const marineCharts = [];
function marineChart(hours, zone, markers) {
  marineCharts.push(width => renderMarineWindChartSvg(hours, zone, markers, width));
  return '<div class="marine-chart-slot"></div>';
}

function sizeMarineCharts() {
  if (!marineCharts.length) return;
  appRoot.querySelectorAll(".marine-chart-slot").forEach((slot, i) => {
    const width = slot.clientWidth;
    if (width && width !== Number(slot.dataset.width)) {
      slot.dataset.width = String(width);
      slot.innerHTML = marineCharts[i](width);
    }
  });
}

/** The hero lines, drawn for the room they have, so dots, lines and logo keep the app's size. */
function sizeWaves() {
  const plot = !state.compact && state.drawWaves && appRoot.querySelector?.(".weather-hero-waves .weighted-consensus-plot");
  const width = plot ? Math.floor(plot.clientWidth) : 0;
  if (width >= 200 && width !== Number(plot.dataset.width)) {
    plot.dataset.width = String(width);
    plot.innerHTML = state.drawWaves(width);
  }
  startMind(appRoot);
  startMoon(appRoot);
}

let lastView;
let modalOpener = null; // the control that opened the sheet, to go back to when it closes

/** Finds the same control again after a redraw: by id, else by its data attributes and link, and its place among equals. */
function focusKey(node) {
  if (!node || node === document.body || !node.attributes) return null;
  const quote = (text) => `"${text.replace(/["\\]/g, "\\$&").replace(/\n/g, "\\a ")}"`;
  const marks = [...node.attributes].filter((a) => a.name === "id" || a.name === "href" || a.name.startsWith("data-"));
  if (!marks.length) return null;
  const selector = node.localName + marks.map((a) => `[${a.name}=${quote(a.value)}]`).join("");
  return { selector, index: [...document.querySelectorAll(selector)].indexOf(node) };
}

function focusAgain(key) {
  const node = key && document.querySelectorAll(key.selector)[Math.max(0, key.index)];
  node?.focus({ preventScroll: true });
  return Boolean(node);
}

/**
 * Puts `html` in `root` around `kept`, which never leaves the page: a date field that is taken out and put back
 * forgets which part of the date was being typed. False if the new page has no such field.
 */
function redrawAround(root, html, kept) {
  if (!root.contains?.(kept)) return false;
  const fresh = document.createElement("template");
  fresh.innerHTML = html;
  let into = kept;
  let from = fresh.content.querySelector(`[data-trip-field="${kept.dataset.tripField}"]`);
  if (!from) return false;
  // The time offered moves with the clock. A field someone has typed in is left alone, even its attributes.
  if (kept.value === kept.defaultValue && kept.value !== from.value) kept.value = kept.defaultValue = from.value;
  while (into !== root) {
    const [parent, source] = [into.parentNode, from.parentNode];
    if (into !== kept) {
      for (const { name } of [...into.attributes]) if (!from.hasAttribute(name)) into.removeAttribute(name);
      for (const { name, value } of [...from.attributes]) into.setAttribute(name, value);
    }
    for (const node of [...parent.childNodes]) if (node !== into) node.remove();
    const nodes = [...source.childNodes];
    const at = nodes.indexOf(from);
    into.before(...nodes.slice(0, at));
    into.after(...nodes.slice(at + 1));
    [into, from] = [parent, source];
  }
  return true;
}

/** `edited`: the date field that just changed. While the cursor moves on inside it, the browser says nothing has focus. */
function render({ edited = null } = {}) {
  const usPlace = usWarningsPlace();
  if (usPlace) state.forecast.alerts = usWarnings.current(usPlace.id);
  // The sheet stays with its own alert: closed once that alert has ended, never swapped for another.
  if (state.modal?.type === "alert" && !activeAlerts(state.forecast?.alerts, state.now).some((e) => e.id === state.modal.id)) {
    state.modal = null;
  }
  state.pointChoices = controls.choices();
  const width = window.innerWidth || 1024;
  state.compact = width < 768;
  const skyShape = width < 768 ? "tall" : "wide";
  const theme = cedarSkyTheme(state.forecast?.place, state.now);
  const sky = skyStyleFor(state.forecast, state.now, state.settings.livingSky, skyShape);
  if (document.body?.classList) {
    document.body.classList.toggle("theme-night", theme.night);
    document.body.classList.toggle("theme-day", !theme.night);
    document.body.classList.toggle("is-marine", state.page === "marine");
  }
  const themeMeta = document.querySelector?.('meta[name="theme-color"]');
  if (themeMeta) themeMeta.setAttribute("content", theme.surface);
  if (skyBackdrop) {
    skyBackdrop.style.background = theme.surface;
    const skyKey = `${width}:${sky.blueTime}:${sky.weather ?? "none"}`;
    if (skyBackdrop.dataset.skyKey !== skyKey) {
      skyBackdrop.dataset.skyKey = skyKey;
      skyBackdrop.innerHTML = "";
    }
  }
  document.documentElement.style.setProperty("--card-opacity", String(sky.cardOpacity));

  const placeName =
    state.page === "marine"
      ? DOUGLAS_CHANNEL.name
      : state.page === "places"
        ? "Places"
        : state.forecast?.place?.name ||
          state.places.find((p) => p.id === state.selectedId)?.name ||
          null;
  document.title = placeName ? `${placeName} \u00b7 Cedar Sky` : "Cedar Sky";

  let mainContent = "";
  marineCharts.length = 0;
  state.drawWaves = null;
  if (state.page === "weather") mainContent = renderWeatherPage(state, sky);
  else if (state.page === "consensus") mainContent = renderConsensusPage(state, sky);
  else if (state.page === "places") mainContent = renderPlacesPage(state);
  else mainContent = renderMarinePage(state, sky, marineChart);

  const activeId = document.activeElement?.id;
  const focused = focusKey(document.activeElement);
  const hadModal = Boolean(lastView?.modal);
  if (state.modal && !hadModal) modalOpener = focused;
  const selectionStart = activeId ? document.activeElement.selectionStart : null;
  const selectionEnd = activeId ? document.activeElement.selectionEnd : null;

  // Replacing the DOM for a disclosure, unit change or popover must not jump back to the top.
  const view = state.page + "/" + state.selectedId;
  const settingsPage = state.modal?.type === "settings" ? state.settingsStack.at(-1) : null;
  const positions = [];
  if (view === lastView?.view) {
    for (const selector of [".content-scroll", ".ol-hours .ol-scroll", ".ol-days .ol-scroll", ".hourly-scroll", ".sidebar-list", ".settings-body", ".consensus-day-picker"]) {
      if (selector === ".settings-body" && settingsPage !== lastView.settingsPage) continue;
      const node = document.querySelector?.(selector);
      if (node) positions.push([selector, node.scrollTop, node.scrollLeft]);
    }
  }
  lastView = { view, settingsPage, modal: state.modal?.type };

  const html = `<div class="shell${state.drawerOpen ? " is-drawer-open" : ""}">
    ${renderFeedbackButton(true)}
    <div class="sidebar-container">${renderSidebar(state)}</div>
    <main class="main-pane">
      <div class="switcher-bar">${renderPageSwitcher(state.page, globeSources(state.forecast, state.now))}</div>
      <div class="content-scroll">
        <div class="page-stage">
          ${renderPageSky(sky, width)}
          <div class="page-content">
            ${renderMobileTopBar(state)}
            ${mainContent}
          </div>
        </div>
      </div>
    </main>
    ${renderMobileTabBar(state.page, globeSources(state.forecast, state.now))}
  </div>`;
  const typing = edited ?? (document.activeElement?.dataset?.tripField ? document.activeElement : null);
  const kept = Boolean(typing) && redrawAround(appRoot, html, typing);
  if (!kept) appRoot.innerHTML = html;

  // A redraw of the same page keeps its painting and waves in place, with no flash or replay.
  const skyImage = document.querySelector?.(".page-sky-img");
  if (skyImage && loadedSkies.has(skyImage.currentSrc)) {
    skyImage.style.transition = "none";
    skyImage.classList.add("is-loaded");
  }
  const waves = state.forecast ? view : null;
  document.body?.classList?.toggle("waves-drawn", waves !== null && waves === drawnWaves);
  drawnWaves = waves;

  sizeMarineCharts();
  sizeWaves();
  // Leave the active fields, focus and scroll intact during background refreshes.
  // Keyboard and screen reader stay in an open sheet; the page behind it is inert.
  appRoot.inert = Boolean(state.modal);
  if (state.modal?.type !== "feedback") modalRoot.innerHTML = renderModalOverlay(sky);
  for (const [selector, top, left] of positions) {
    const node = document.querySelector(selector);
    if (node) {
      node.scrollTop = top;
      node.scrollLeft = left;
    }
  }

  if (activeId === "place-search" || activeId === "mobile-place-search" || activeId === "faq-search") {
    const input = document.getElementById(activeId);
    if (input) {
      input.focus();
      if (selectionStart != null && selectionEnd != null) {
        input.setSelectionRange(selectionStart, selectionEnd);
      }
    }
  } else if (state.modal?.type === "feedback") {
    // Its own code moves the focus.
  } else if (state.modal && !hadModal) {
    modalRoot.querySelector?.(".modal-close-btn")?.focus();
  } else if (!state.modal && hadModal) {
    focusAgain(modalOpener);
    modalOpener = null;
  } else if (kept) {
    // The field never lost the focus, and giving it again would forget a half-typed number.
  } else if (!focusAgain(focused) && state.modal && focused) {
    modalRoot.querySelector?.(".modal-close-btn")?.focus(); // a settings page change took the control away
  }
}

async function loadBacktest(placeId, ref) {
  if (!ref || ref.path !== `backtest/${placeId}.json`) return;
  try {
    const res = await fetch(`../${ref.path}`, { cache: "no-cache" });
    if (!res.ok) return;
    const raw = await res.json();
    if (state.selectedId !== placeId) return;
    state.backtest = decodeBacktest(raw);
    render();
  } catch {
    // Missing or unreadable backtest hides the Tested card without touching the forecast.
  }
}

async function loadMarine() {
  // A request that never answers must not block the next one, or a new warning would never arrive.
  if (marineRequest && Date.now() - lastMarineAttempt < RECHECK_MS) return;
  marineRequest?.abort();
  const request = new AbortController();
  marineRequest = request;
  state.marineLoading = true;
  lastMarineAttempt = Date.now();
  render();
  try {
    const res = await fetch(`../marine/${encodeURIComponent(DOUGLAS_CHANNEL.id)}.json`, { cache: "no-cache", signal: request.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const raw = await res.json();
    const doc = decodeMarine(raw, DOUGLAS_CHANNEL);
    if (!state.marineDoc || doc.published >= state.marineDoc.published) state.marineDoc = doc;
  } catch {
    // Keep any previous valid doc; otherwise Marine page shows unavailable banner and official links.
  } finally {
    if (marineRequest === request) {
      marineRequest = null;
      state.marineLoading = false;
      render();
    }
  }
}

async function ensureInterLicence() {
  if (state.interLicenceText) return;
  try {
    const res = await fetch("./fonts/Inter-OFL.txt", { cache: "force-cache" });
    if (res.ok) {
      state.interLicenceText = await res.text();
      render();
    }
  } catch {
    // Fallback copyright string remains shown.
  }
}

function readCachedPublished(placeId) {
  const raw = readStorageJson(STORAGE_PUBLISHED_PREFIX + placeId, null);
  if (!raw || typeof raw !== "object") return null;
  try {
    const doc = decodeForecast(raw);
    return doc.place.id === placeId ? doc : null;
  } catch {
    return null;
  }
}

async function loadPlace(placeId, { silent = false } = {}) {
  forecastRequest?.abort();
  const request = new AbortController();
  forecastRequest = request;
  lastAttempt = Date.now();
  const samePlace = state.selectedId === placeId && state.forecast != null;
  const point = placeId.startsWith("point-") ? controls.find(placeId) : null;

  if (!silent || !samePlace) {
    state.forecast = samePlace ? state.forecast : null;
    state.showingSaved = false;
    state.refreshFailed = false;
    state.selectedId = placeId;
    state.error = null;
    if (!samePlace) {
      state.backtest = null;
      state.expandedDay = null;
      state.nowTilesExpanded = false;
      state.consensusSelectedDate = null;
      state.consensusSourcesExpanded = false;
      state.trackLead = 1;
      state.trackBasis = "archive";
    }
    state.drawerOpen = false;
    if (state.modal?.type !== "feedback") state.modal = null;

    if (!state.forecast) {
      if (point) {
        const cached = controls.service.cached(point);
        if (cached) state.forecast = decodeForecast(cached);
      } else {
        const cached = readCachedPublished(placeId);
        if (cached) state.forecast = cached;
      }
    }
    state.loading = !state.forecast;
    checkUsWarnings();
    controls.savePoints();
    writeStorageJson(STORAGE_SELECTED, placeId);

    if (state.savedIds.length === 0) {
      state.savedIds = [placeId];
      writeStorageJson(STORAGE_SAVED, state.savedIds);
    }
    render();
  }

  try {
    const decoded = await retryQuietly(
      async () => {
        if (typeof window === "undefined" || typeof document === "undefined") {
          throw new DOMException("Aborted", "AbortError");
        }
        if (point) {
          const result = await controls.service.load(point, resolveClock().getTime(), request.signal);
          if (request.signal.aborted) return null;
          const doc = decodeForecast(result.document);
          if (result.saved) {
            state.forecast = doc;
            state.loading = false;
            throw new Error(controls.service.lastError?.() || "Could not refresh forecast");
          }
          return doc;
        }
        const res = await fetch(`../${encodeURIComponent(placeId)}.json`, {
          cache: "no-cache",
          signal: request.signal,
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const raw = await res.json();
        let doc;
        try {
          doc = decodeForecast(raw);
        } catch (decodeErr) {
          if (decodeErr instanceof ForecastDecodeError && decodeErr.code === "unsupportedSchemaVersion") {
            decodeErr.noRetry = true;
          }
          throw decodeErr;
        }
        if (doc.place.id !== placeId) throw new Error("Forecast is for another place");
        // A copy left on a server or in a cache can be older than the one shown: keep the newer.
        if (state.forecast && state.forecast.issuedAt > doc.issuedAt) return state.forecast;
        writeStorageJson(STORAGE_PUBLISHED_PREFIX + placeId, raw);
        return doc;
      },
      {
        signal: request.signal,
        onAttemptError(err) {
          if (typeof window === "undefined") return;
          state.lastError = { message: formatLastError(err), at: resolveClock() };
        },
      }
    );
    if (request.signal.aborted || !decoded || typeof window === "undefined") return;
    state.forecast = decoded;
    state.showingSaved = false;
    state.refreshFailed = false;
    state.loading = false;
    state.error = null;
    render();
    checkUsWarnings();
    if (state.forecast.backtestFile) {
      loadBacktest(placeId, state.forecast.backtestFile);
    } else {
      state.backtest = null;
    }
  } catch (err) {
    if (request.signal.aborted || typeof window === "undefined") return;
    state.loading = false;
    state.refreshFailed = true;
    state.lastError = { message: formatLastError(err), at: resolveClock() };
    if (err instanceof ForecastDecodeError && err.code === "unsupportedSchemaVersion") {
      state.error = "This forecast needs a newer version of the site.";
      state.forecast = null;
    } else if (state.forecast) {
      state.showingSaved = true;
      state.error = null;
    } else {
      state.error = "Could not load the forecast.";
    }
    render();
  } finally {
    if (forecastRequest === request) forecastRequest = null;
  }
}

function openSettingsAt(page = "root") {
  state.settingsStack = page === "root" ? ["root"] : ["root", page];
  state.modal = { type: "settings" };
  if (page === "acknowledgements" || page === "interLicence") {
    ensureInterLicence();
  }
  render();
}

/** Marine files carry warnings too: ask again every 10 minutes, or after a minute while there is none to show. */
function refreshMarineIfDue() {
  const now = new Date();
  if (refreshDue(state.marineDoc ? now : null, lastMarineAttempt, now)) loadMarine();
}

/** While the page is on screen, pick up newer files, so a new warning reaches an open tab. */
function refreshIfDue() {
  if (document.visibilityState === "hidden") return;
  if (state.page === "marine") refreshMarineIfDue();
  checkUsWarnings();
  // A slow request is left to finish; a searched place's warnings are asked for above, so Open-Meteo is asked once an hour at most.
  if (!state.selectedId || (forecastRequest && Date.now() - lastAttempt < RECHECK_MS)) return;
  if (state.forecast?.isPointForecast && state.now - state.forecast.issuedAt < 3600_000) return;
  if (refreshDue(state.forecast?.issuedAt, lastAttempt, new Date())) loadPlace(state.selectedId, { silent: true });
}

async function loadPlaces() {
  const res = await fetch("../places.json", { cache: "no-cache" });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const raw = await res.json();
  state.places = decodePlacesCatalogue(raw);
  writeStorageJson(STORAGE_PLACES, raw);
}

async function init() {
  render();
  if (state.page === "marine") loadMarine();
  let catalogueRead = true;
  try {
    const list = loadPlaces();
    // With a list kept from last time, a slow one is not worth waiting for. It is used when it does arrive.
    if (readStorageJson(STORAGE_PLACES, null)) {
      let late = false;
      list.then(() => late && render(), () => {});
      await Promise.race([list, new Promise((_, reject) => window.setTimeout(() => { late = true; reject(); }, 4000))]);
    } else {
      await list;
    }
  } catch {
    try {
      state.places = decodePlacesCatalogue(readStorageJson(STORAGE_PLACES, null));
    } catch {
      catalogueRead = false;
      state.places = [
        { id: "kitimat", name: "Kitimat", lat: 54.0536, lon: -128.6336, timeZone: "America/Vancouver", stationChecked: true },
      ];
    }
  }

  const storedSaved = readStorageJson(STORAGE_SAVED, []);
  const storedSelected = readStorageJson(STORAGE_SELECTED, null);
  const validIds = new Set([...state.places, ...controls.choices()].map((p) => p.id));
  // Without a place list there is no telling which saved places are gone, so keep them all.
  if (!catalogueRead) {
    for (const id of [storedSelected, ...(Array.isArray(storedSaved) ? storedSaved : [])]) {
      if (typeof id === "string" && /^[a-z][a-z0-9-]*$/.test(id) && !id.startsWith("point-")) validIds.add(id);
    }
  }
  state.savedIds = Array.isArray(storedSaved) ? storedSaved.filter((id) => validIds.has(id)) : [];

  const params = new URLSearchParams(window.location.search);
  const queryPlace = params.get("place");
  const initialId =
    (queryPlace && validIds.has(queryPlace) ? queryPlace : null) ??
    (storedSelected && validIds.has(storedSelected) ? storedSelected : null) ??
    state.places[0]?.id ??
    "kitimat";

  if (!state.savedIds.includes(initialId) && state.savedIds.length === 0) {
    state.savedIds = [initialId];
    writeStorageJson(STORAGE_SAVED, state.savedIds);
  }

  const firstLoad = loadPlace(initialId);
  controls.start();
  createRefreshTriggers({
    onTrigger() {
      state.now = resolveClock();
      render();
      if (state.selectedId && (state.refreshFailed || state.showingSaved)) {
        loadPlace(state.selectedId, { silent: true });
      }
      if (!params.get("now")) refreshIfDue();
    },
  });
  if (!params.get("now")) {
    window.setInterval(() => {
      state.now = new Date();
      render();
      refreshIfDue();
    }, 60_000);
  }
  await firstLoad;
}

window.addEventListener("resize", () => {
  sizeMarineCharts();
  sizeWaves();
  if (state.page === "places" && window.innerWidth >= 768) {
    state.page = "weather";
    render();
  }
});

function showFeedback() {
  modalRoot.innerHTML = renderFeedback(state.modal);
  modalRoot.querySelector("#modal-title").focus();
}

function openFeedback() {
  const settings = state.modal?.type === "settings";
  const place = state.forecast?.place ?? controls.find(state.selectedId);
  const context = {
    page: settings ? "settings/" + state.settingsStack.at(-1) : state.page,
    placeName: place?.name ?? "Unavailable", placeId: state.selectedId ?? "Unavailable",
    issuedAt: state.forecast?.issuedAt?.toISOString(),
    units: Object.entries(unitsFromSettings(state.settings)).map(([key, unit]) => key + "=" + unit).join(", "),
    viewport: window.innerWidth + "x" + window.innerHeight, pixelRatio: window.devicePixelRatio,
    browser: navigator.userAgent, localTime: new Date().toString() + " " + Intl.DateTimeFormat().resolvedOptions().timeZone,
  };
  state.modal = {type: "feedback", answers: {}, context, step: 0, settings};
  appRoot.inert = true;
  showFeedback();
}

function closeModal() {
  const feedback = state.modal?.type === "feedback";
  if (feedback && state.modal.sending) {
    // A pending request can outlive the dialog. Release the draft on dismissal.
    state.modal.answers = null;
    state.modal.context = null;
  }
  state.modal = feedback && state.modal.settings ? {type: "settings"} : null;
  render();
  if (feedback) {
    const root = state.modal ? modalRoot : appRoot;
    [...root.querySelectorAll(".feedback-btn")].find(button => button.offsetWidth)?.focus();
  }
}

async function submitFeedback() {
  const draft = state.modal;
  if (draft.sending) return;
  draft.sending = true;
  for (const control of modalRoot.querySelectorAll(".modal-foot button, input")) control.disabled = true;
  try {
    await sendFeedback(draft);
    if (state.modal !== draft) return;
    state.modal = {type: "feedback", settings: draft.settings, sent: true};
  } catch {
    if (state.modal !== draft) return;
    draft.sending = false;
    draft.error = true;
  }
  showFeedback();
}

document.addEventListener("click", (event) => {
  const target = event.target.closest("[data-action]");
  if (!target) return;
  const action = target.dataset.action;

  if (action === "close-modal") {
    if (target.classList.contains("modal-backdrop") && event.target !== target) return;
    closeModal();
    return;
  }

  switch (action) {
    case "open-feedback":
      openFeedback();
      break;
    case "feedback-back":
    case "feedback-next":
      state.modal.step += action === "feedback-next" ? 1 : -1;
      state.modal.error = false;
      showFeedback();
      break;
    case "feedback-send":
      submitFeedback();
      break;
    case "select-place": {
      const id = target.dataset.placeId;
      if (id) controls.select(id);
      break;
    }
    case "toggle-save": {
      const id = target.dataset.placeId;
      if (!id) break;
      if (state.savedIds.includes(id)) {
        state.savedIds = state.savedIds.filter((x) => x !== id);
      } else {
        state.savedIds = [...state.savedIds, id];
      }
      controls.remember(id);
      writeStorageJson(STORAGE_SAVED, state.savedIds);
      render();
      break;
    }
    case "search-towns": controls.submit(); break;
    case "current-location": state.location.once(); break;
    case "toggle-follow": state.location.toggle(target.checked); break;
    case "clear-search":
      controls.reset();
      render();
      break;
    case "select-page": {
      const next = target.dataset.page || "weather";
      state.page = next;
      render();
      if (next === "marine") refreshMarineIfDue();
      break;
    }
    case "toggle-drawer":
      state.drawerOpen = !state.drawerOpen;
      render();
      break;
    case "toggle-now-tiles":
      state.nowTilesExpanded = !state.nowTilesExpanded;
      render();
      break;
    case "toggle-day": {
      const day = Number(target.dataset.day);
      state.expandedDay = state.expandedDay === day ? null : day;
      render();
      break;
    }
    // Settings & info pages
    case "open-settings":
      openSettingsAt("root");
      break;
    case "open-about":
      openSettingsAt("about");
      break;
    case "open-credits":
      openSettingsAt("credits");
      break;
    case "nav-settings": {
      const page = target.dataset.page;
      if (!page) break;
      state.settingsStack = [...state.settingsStack, page];
      state.modal = { type: "settings" };
      if (page === "acknowledgements" || page === "interLicence") {
        ensureInterLicence();
      }
      render();
      break;
    }
    case "back-settings":
      if (state.settingsStack.length > 1) {
        state.settingsStack = state.settingsStack.slice(0, -1);
      }
      render();
      break;
    case "open-places-from-settings":
      state.modal = null;
      if (window.innerWidth < 768) {
        state.page = "places";
        state.drawerOpen = false;
      } else {
        state.page = "weather";
        state.drawerOpen = false;
      }
      render();
      document.getElementById(window.innerWidth < 768 ? "mobile-place-search" : "place-search")?.focus();
      break;
    case "open-consensus-from-settings":
      state.modal = null;
      state.page = "consensus";
      render();
      break;
    case "set-setting": {
      const key = target.dataset.key;
      const val = target.dataset.val;
      if (key && val) {
        state.settings = saveSettings({ ...state.settings, [key]: val });
        render();
      }
      break;
    }
    case "toggle-faq": {
      const id = target.dataset.faqId;
      state.faqExpanded = state.faqExpanded === id ? null : id;
      render();
      break;
    }
    case "clear-faq-search":
      state.faqQuery = "";
      render();
      break;
    // Consensus controls
    case "select-consensus-day":
      state.consensusSelectedDate = target.dataset.date || null;
      state.consensusSourcesExpanded = false;
      render();
      break;
    case "toggle-consensus-sources":
      state.consensusSourcesExpanded = !state.consensusSourcesExpanded;
      render();
      break;
    case "open-forecast-high-info":
      state.modal = {
        type: "forecast-high-info",
        day: Number(target.dataset.day),
        title: target.dataset.title || "Forecast high",
      };
      render();
      break;
    case "open-source-weights-info":
      state.modal = { type: "source-weights-info" };
      render();
      break;
    case "open-consensus-info": {
      const info = state.consensusInfos?.[target.dataset.infoKey];
      if (info) {
        state.modal = { type: "consensus-step-info", title: info.title, body: info.body };
        render();
      }
      break;
    }
    case "set-track-var":
      state.trackVar = target.dataset.val || "high";
      render();
      break;
    case "set-track-lead":
      state.trackLead = Number(target.dataset.val) || 1;
      render();
      break;
    case "set-track-basis":
      state.trackBasis = target.dataset.val || "archive";
      render();
      break;
    case "set-habit-var":
      state.habitVar = target.dataset.val === "low" ? "low" : "high";
      render();
      break;
    // Marine controls
    case "toggle-marine-extended":
      state.marineExtendedOpen = !state.marineExtendedOpen;
      render();
      break;
    case "set-marine-species":
      state.marineSpecies = target.dataset.val === "coho" ? "coho" : "chinook";
      render();
      break;
    case "open-marine-details":
      state.modal = { type: "marine-details" };
      render();
      break;
    case "open-marine-days-info":
      state.modal = { type: "marine-days-info" };
      render();
      break;
    // Weather info modals
    case "open-no-station-info":
      state.modal = { type: "no-station" };
      render();
      break;
    case "open-town-blend-info":
      state.modal = { type: "town-blend" };
      render();
      break;
    case "open-now-info":
      state.modal = { type: "now-info" };
      render();
      break;
    case "open-model-now-info":
      state.modal = { type: "model-now-info" };
      render();
      break;
    case "open-next-day-info":
      state.modal = { type: "next-day-info" };
      render();
      break;
    case "open-hourly-info":
      state.modal = { type: "hourly-info" };
      render();
      break;
    case "open-certainty-info":
      state.modal = { type: "certainty-info" };
      render();
      break;
    case "open-fog-now":
      state.modal = { type: "fog-now" };
      render();
      break;
    case "open-agreement": {
      const key = target.dataset.agKey;
      const idx = key ? Number(key.replace("ag-", "")) : -1;
      const detail = state.agreementDetails[idx];
      if (detail) {
        state.modal = { type: "agreement", detail };
        render();
      }
      break;
    }
    case "open-warnings-info":
      state.modal = { type: "warnings-info" };
      render();
      break;
    case "open-alert": {
      state.modal = { type: "alert", id: target.dataset.alertId };
      render();
      break;
    }
    case "open-day-consensus": {
      const day = Number(target.dataset.day);
      state.modal = { type: "day-consensus", day };
      render();
      break;
    }
    case "retry-load":
      if (state.selectedId) loadPlace(state.selectedId);
      break;
    default:
      break;
  }
});

document.addEventListener("change", (event) => {
  const target = event.target;
  if (target?.dataset?.action === "toggle-places") {
    state.settings = saveSettings({ ...state.settings, expandedPlaces: target.checked });
    if (!target.checked) {
      controls.reset();
      state.location.toggle(false);
      return;
    }
    render();
    return;
  }
  if (target?.dataset?.action === "toggle-living-sky") {
    state.settings = saveSettings({ ...state.settings, livingSky: Boolean(target.checked) });
    render();
    return;
  }
  if (target?.dataset?.tripField) {
    const val = target.value;
    if (!val) return;
    const parsed = fromLocalInputValue(val, DOUGLAS_CHANNEL.timeZone);
    // Half-typed years arrive too: 0002 on the way to 2026.
    if (!parsed || !(Math.abs(parsed - state.now) < 366 * 86400_000)) return;
    if (target.dataset.tripField === "launch") state.marineLaunch = parsed;
    if (target.dataset.tripField === "back") state.marineBack = parsed;
    render({ edited: target });
  }
});

document.addEventListener("input", (event) => {
  if (state.modal?.type === "feedback") {
    const {name, value, type} = event.target;
    const answers = state.modal.answers;
    if (type === "checkbox") {
      answers[name] = [...modalRoot.querySelectorAll('input[type="checkbox"]:checked')].map(input => input.value);
      if (name === "topics") {
        modalRoot.querySelector(".feedback-dots").outerHTML = feedbackProgress(feedbackSteps(answers.topics), 0);
        modalRoot.querySelector('[data-action="feedback-next"]').disabled = !answers.topics.length;
      }
    } else if (name) {
      answers[name] = value;
    }
    return;
  }
  if (event.target?.id === "place-search" || event.target?.id === "mobile-place-search") {
    controls.reset(event.target.value);
    render();
  } else if (event.target?.id === "faq-search") {
    state.faqQuery = event.target.value;
    render();
  }
});

document.addEventListener("keydown", (event) => {
  if (
    event.key === "Enter" &&
    (event.target?.id === "place-search" || event.target?.id === "mobile-place-search") &&
    !event.isComposing
  ) {
    event.preventDefault();
    controls.submit();
  }
  if (event.key === "Escape") {
    if (state.modal) {
      closeModal();
    } else if (state.drawerOpen) {
      state.drawerOpen = false;
      render();
    }
  }
});

init();
