// W3 sidebar state. The selected point stays available even before it is starred.
import {cell, locationController} from "./location.js";
import {searchTowns} from "./search.js";
import {createPointService} from "./point/network.js";

export function placeControls(state, {read, write, render, load}) {
  const key = "wxc_point_choices_v1";
  const stored = read(key, []);
  const points = new Map();
  if (Array.isArray(stored)) for (const raw of stored) {
    if (!raw || typeof raw.name !== "string") continue;
    const point = cell(raw.name, raw.lat, raw.lon, raw.timeZone);
    if (point && point.id === raw.id) points.set(point.id, point);
  }
  let storage;
  try { storage = window.localStorage; } catch { /* Storage disabled. */ }
  const service = createPointService({storage});
  let search;
  state.towns = [];
  function reset(query = "") {
    search?.abort();
    state.searchQuery = query;
    state.searchNote = null;
    state.towns = [];
  }
  function savePoints() {
    const keep = new Set([...state.savedIds, state.selectedId]);
    for (const id of points.keys()) if (!keep.has(id)) points.delete(id);
    write(key, [...points.values()]);
    service.prune(keep);
  }
  function find(id) {
    return state.towns.find(p => p.id === id) ?? points.get(id) ?? state.places.find(p => p.id === id);
  }
  function choose(place) {
    if (!place) return;
    if (place.id.startsWith("point-")) points.set(place.id, place);
    reset();
    state.page = "weather";
    if (place.id === state.selectedId && state.forecast && !state.showingSaved &&
        state.forecast.place.name === place.name && state.forecast.place.timeZone === place.timeZone &&
        state.now.getTime() - state.forecast.issuedAt.getTime() < 3_600_000) {
      state.drawerOpen = false;
      render();
    } else {
      load(place.id);
    }
  }
  state.location = locationController({
    geo: navigator.geolocation, catalogue: () => [...state.places, ...points.values()], selected: choose,
    changed: render, initial: read("wxc_follow_v1", {}) ?? {}, persist: value => write("wxc_follow_v1", value),
  });
  async function submit() {
    const term = state.searchQuery.trim();
    if (!term) return;
    reset(state.searchQuery);
    const request = new AbortController();
    search = request;
    state.searchNote = "Searching Open-Meteo…";
    render();
    const {towns, note} = await searchTowns(term, state.places, document.documentElement.lang || "en", fetch, request.signal);
    if (!request.signal.aborted) {
      state.towns = towns;
      state.searchNote = note;
      render();
    }
  }
  return {
    service, reset, find, submit, savePoints, choices: () => [...points.values()],
    remember(id) {
      const p = find(id);
      if (p && p.id.startsWith("point-")) points.set(id, p);
      savePoints();
    },
    select(id) {
      const p = find(id);
      state.location.toggle(false);
      choose(p);
    },
    start() {
      window.addEventListener("focus", () => state.location.focus());
      state.location.focus();
    },
  };
}
