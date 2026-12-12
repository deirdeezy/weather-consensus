import { nearest } from "./point/stations.js";

const away = x => Math.sign(x) * Math.round(Math.abs(x));
// ForecastChoice.cell: round before matching, persisting or making a request.
export function cell(name, latitude, longitude, timeZone) {
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude) || Math.abs(latitude) > 90 || Math.abs(longitude) > 180) return null;
  const lat = away(latitude * 100) / 100 || 0;
  const columns = Math.max(1, Math.round(36000 * Math.cos(lat * Math.PI/180)));
  const step = Math.max(1, Math.round(36000 / columns)) / 100;
  const lon = Math.max(-180, Math.min(180, away(away(longitude / step) * step * 100) / 100)) || 0;
  const id = "point-" + Math.abs(away(lat*100)) + (lat < 0 ? "s" : "n")
    + "-" + Math.abs(away(lon*100)) + (lon < 0 ? "w" : "e");
  try {
    if (!timeZone) timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    else new Intl.DateTimeFormat("en", {timeZone}); // Validate without changing a place's IANA alias.
  } catch { timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone; }
  return {id, name, lat, lon, timeZone};
}
export function inLocality(point, place) {
  return Math.abs(point.lat - place.lat) < 0.1 && Math.abs(point.lon - place.lon) < 0.1;
}

export function nearbyPlace(point, places) {
  const candidates = places.filter(p => !p.id.startsWith("point-") && inLocality(point, p));
  return nearest(point, candidates)?.station ?? null;
}

export function locationController({geo, clock = Date.now, catalogue, selected, changed, persist = () => {}, initial = {}}) {
  let generation = 0, pending = false, last = initial.last ?? -Infinity;
  const state = {
    following: initial.following === true, note: null,
    toggle(enabled) {
      generation++; pending = false;
      state.following = enabled;
      state.note = null;
      persist({following: enabled, last});
      if (enabled) request();
      else changed();
    },
    once: () => request(),
    focus() {
      const elapsed = clock() - last;
      if (state.following && (elapsed < 0 || elapsed >= 900_000)) request();
    },
  };
  function request() {
    if (pending) return;
    const token = ++generation;
    pending = true;
    last = clock();
    persist({following: state.following, last});
    state.note = "Finding your location…";
    changed();
    function fail(error) {
      if (token !== generation) return;
      pending = false;
      if (error?.code === 1) {
        state.following = false;
        persist({following: false, last});
        state.note = "Location access is off. Choose a place in the sidebar or allow access in System Settings.";
      } else state.note = "Location is unavailable. Choose a place in the sidebar.";
      changed();
    }
    if (!geo) return fail();
    try {
      geo.getCurrentPosition(fix => {
        if (token !== generation) return;
        pending = false;
        const point = cell("Current location", fix.coords.latitude, fix.coords.longitude);
        if (!point || fix.coords.accuracy < 0 || !Number.isFinite(fix.timestamp) || Math.abs(clock() - fix.timestamp) > 300_000) {
          state.note = "A recent location was unavailable. Choose a place in the sidebar.";
          changed();
          return;
        }
        const places = catalogue();
        const match = nearbyPlace(point, places);
        const known = places.find(p => p.id === point.id);
        if (known?.timeZone) point.timeZone = known.timeZone;
        state.note = match ? "Nearest forecast: " + match.name + "." : "No forecast place near you yet. Showing the forecast for your area.";
        selected(match ?? point);
        changed();
      }, fail, {enableHighAccuracy: false, maximumAge: 300_000, timeout: 20_000});
    } catch { fail(); }
  }
  return state;
}
