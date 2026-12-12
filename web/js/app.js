// Weather Consensus web app entry point.
// Fetches ../places.json and ../<place>.json over relative same-origin URLs.
// W3 point and search requests are handled by place-controls.

import { decodeForecast, decodePlacesCatalogue, ForecastDecodeError } from "./decode.js";
import { placeControls } from "./place-controls.js";
import { skyStyleFor } from "./sky.js";
import {
  renderSidebar,
  renderMobileTopBar,
  renderPageSwitcher,
  renderWeatherPage,
  renderComingSoon,
  renderModal,
} from "./render.js";

const STORAGE_SAVED = "wxc_saved_places_v1";
const STORAGE_SELECTED = "wxc_selected_place_v1";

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

const state = {
  places: [],
  savedIds: [],
  selectedId: null,
  searchQuery: "",
  page: "weather",
  forecast: null,
  loading: true,
  error: null,
  expandedDay: null,
  nowTilesExpanded: false,
  drawerOpen: false,
  modal: null,
  agreementDetails: [],
  now: resolveClock(),
};

const appRoot = document.getElementById("app");
const skyBackdrop = document.getElementById("sky-backdrop");
const modalRoot = document.getElementById("modal-root");

// W3: keep the current request and point choices separate from page navigation.
const controls = placeControls(state, {read: readStorageJson, write: writeStorageJson, render, load: loadPlace});
let forecastRequest;

function render() {
  state.pointChoices = controls.choices();
  const sky = skyStyleFor(state.forecast, state.now);
  skyBackdrop.style.background = sky.backgroundCss;
  document.documentElement.style.setProperty("--card-opacity", String(sky.cardOpacity));

  const placeName =
    state.forecast?.place?.name ||
    state.places.find((p) => p.id === state.selectedId)?.name ||
    null;
  document.title = placeName ? `${placeName} \u00b7 Weather Consensus` : "Weather Consensus";

  const mainContent =
    state.page === "weather" ? renderWeatherPage(state, sky) : renderComingSoon(state.page);

  const searchFocused = document.activeElement?.id === "place-search";
  const selectionStart = searchFocused ? document.activeElement.selectionStart : null;
  const selectionEnd = searchFocused ? document.activeElement.selectionEnd : null;

  appRoot.innerHTML = `<div class="shell${state.drawerOpen ? " is-drawer-open" : ""}">
    ${renderMobileTopBar(state)}
    <div class="sidebar-container">${renderSidebar(state)}</div>
    <main class="main-pane">
      <div class="switcher-bar">${renderPageSwitcher(state.page)}</div>
      <div class="content-scroll">${mainContent}</div>
    </main>
  </div>`;

  modalRoot.innerHTML = renderModal(state);

  if (searchFocused) {
    const input = document.getElementById("place-search");
    if (input) {
      input.focus();
      if (selectionStart != null && selectionEnd != null) {
        input.setSelectionRange(selectionStart, selectionEnd);
      }
    }
  }
}

async function loadPlace(placeId) {
  forecastRequest?.abort();
  const request = new AbortController();
  forecastRequest = request;
  state.forecast = null;
  state.showingSaved = false;
  state.selectedId = placeId;
  state.loading = true;
  state.error = null;
  state.expandedDay = null;
  state.nowTilesExpanded = false;
  state.drawerOpen = false;
  state.modal = null;
  const point = placeId.startsWith("point-") ? controls.find(placeId) : null;
  if (point) {
    const cached = controls.service.cached(point);
    if (cached) state.forecast = decodeForecast(cached);
  }
  controls.savePoints();
  writeStorageJson(STORAGE_SELECTED, placeId);

  // Keep the chosen place in Saved places if none are saved yet.
  if (state.savedIds.length === 0) {
    state.savedIds = [placeId];
    writeStorageJson(STORAGE_SAVED, state.savedIds);
  }
  render();

  try {
    let raw;
    if (point) {
      const result = await controls.service.load(point, resolveClock().getTime(), request.signal);
      raw = result.document;
      if (!request.signal.aborted) state.showingSaved = result.saved;
    } else {
      const res = await fetch(`../${encodeURIComponent(placeId)}.json`, {cache: "no-cache", signal: request.signal});
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      raw = await res.json();
    }
    if (request.signal.aborted) return;
    state.forecast = decodeForecast(raw);
    state.loading = false;
    state.error = null;
  } catch (err) {
    if (request.signal.aborted) return;
    state.loading = false;
    if (err instanceof ForecastDecodeError && err.code === "unsupportedSchemaVersion") {
      state.error = "This forecast needs a newer version of the site.";
    } else {
      state.error = "Could not load the forecast.";
    }
    state.forecast = null;
  }
  render();
}

async function init() {
  render();
  try {
    const res = await fetch("../places.json", { cache: "no-cache" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const raw = await res.json();
    state.places = decodePlacesCatalogue(raw);
  } catch {
    state.places = [{ id: "kitimat", name: "Kitimat", lat: 54.0536, lon: -128.6336, timeZone: "America/Vancouver", stationChecked: true }];
  }

  const storedSaved = readStorageJson(STORAGE_SAVED, []);
  const validIds = new Set([...state.places, ...controls.choices()].map((p) => p.id));
  state.savedIds = Array.isArray(storedSaved) ? storedSaved.filter((id) => validIds.has(id)) : [];

  const params = new URLSearchParams(window.location.search);
  const queryPlace = params.get("place");
  const storedSelected = readStorageJson(STORAGE_SELECTED, null);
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
  await firstLoad;

  // Refresh the clock every minute when using the live clock.
  if (!params.get("now")) {
    window.setInterval(() => {
      state.now = new Date();
      render();
    }, 60_000);
  }
}

document.addEventListener("click", (event) => {
  const target = event.target.closest("[data-action]");
  if (!target) return;
  const action = target.dataset.action;

  if (action === "close-modal") {
    // Only close if clicking the backdrop directly or an explicit close button.
    if (target.classList.contains("modal-backdrop") && event.target !== target) return;
    state.modal = null;
    render();
    return;
  }

  switch (action) {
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
    case "select-page":
      state.page = target.dataset.page || "weather";
      render();
      break;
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
    case "open-alert": {
      const index = Number(target.dataset.alertIndex);
      state.modal = { type: "alert", index };
      render();
      break;
    }
    case "open-day-consensus": {
      const day = Number(target.dataset.day);
      state.modal = { type: "day-consensus", day };
      render();
      break;
    }
    case "open-credits":
      state.modal = { type: "credits" };
      render();
      break;
    case "retry-load":
      if (state.selectedId) loadPlace(state.selectedId);
      break;
    default:
      break;
  }
});

document.addEventListener("input", (event) => {
  if (event.target?.id === "place-search") {
    controls.reset(event.target.value);
    render();
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && event.target?.id === "place-search" && !event.isComposing) {
    event.preventDefault();
    controls.submit();
  }
  if (event.key === "Escape") {
    if (state.modal) {
      state.modal = null;
      render();
    } else if (state.drawerOpen) {
      state.drawerOpen = false;
      render();
    }
  }
});

init();
