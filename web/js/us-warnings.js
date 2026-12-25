// US National Weather Service warnings for a place in the United States, read by this browser.
// Service: weather.gov documentation, "API Web Service" and "Alerts Web Service" (checked 25 Dec 2026): open data,
// no key, at most one request every 30 seconds. A page cannot set its own User-Agent, so the browser's is sent.
// Mirrors ios/ForecastShared/Data/UsWarnings.swift; tests/fixtures/nws/ keeps them equal.
// The result has the shape decodeAlerts() gives, so the Canadian cards' safety rules apply unchanged.

export const NWS = "US National Weather Service";
const STALE_AFTER_MINUTES = 30;
const RECHECK_MS = 600_000;
const RETRY_MS = 60_000;

// Our tint for the service's own severity (Common Alerting Protocol). Minor and Unknown have no colour.
const COLOURS = { Extreme: "red", Severe: "orange", Moderate: "yellow" };
const ORDER = ["red", "orange", "yellow", null];

const text = value => (typeof value === "string" && value.trim() ? value : null);
function time(value) {
  const t = typeof value === "string" ? Date.parse(value) : NaN;
  return Number.isFinite(t) ? new Date(t) : null;
}

const empty = problem => ({
  network: "NWS", source: NWS, credit: `Source: ${NWS}`, licenceURL: null, siteName: null, pageURL: null,
  checkedAt: null, fileSentAt: null, staleAfterMinutes: STALE_AFTER_MINUTES, fileStale: false,
  checkVerified: true, checkProblem: problem, events: [], unreadableEvents: 0,
});

/** One GeoJSON reply. Throws when there is no list in it: nothing can then be said about what is in effect. */
export function readUsWarnings(raw, checkedAt) {
  if (!Array.isArray(raw?.features)) throw new Error("No list of warnings");
  const alerts = { ...empty(null), checkedAt, fileSentAt: time(raw.updated) };
  for (const feature of raw.features) {
    const p = feature?.properties;
    if (!p || typeof p !== "object") {
      alerts.unreadableEvents += 1;
      continue;
    }
    // Tests, exercises and cancellations are not warnings.
    if ((p.status != null && p.status !== "Actual") || p.messageType === "Cancel") continue;
    const issuedAt = time(p.sent);
    const endsAt = time(p.ends);
    const messageEnd = time(p.expires);
    const badTime = !issuedAt || !messageEnd || (p.ends != null && !endsAt);
    if (badTime || !text(p.event)) alerts.unreadableEvents += 1;
    const colour = COLOURS[p.severity] ?? null;
    alerts.events.push({
      id: text(p.id) ?? `${p.event}-${p.sent}`,
      type: text(p.messageType) ?? "Alert", priority: null, colour, severity: text(p.severity),
      description: text(p.event), headline: text(p.headline), text: text(p.description), instruction: text(p.instruction),
      office: text(p.senderName), area: text(p.areaDesc), issuedAt, endsAt,
      // `expires` is when the message runs out, not the weather, so a warning stays until both have passed.
      expiresAt: messageEnd && endsAt ? new Date(Math.max(messageEnd, endsAt)) : messageEnd,
      url: null, impact: null, confidence: null,
    });
  }
  alerts.events.sort((a, b) => ORDER.indexOf(a.colour) - ORDER.indexOf(b.colour));
  return alerts;
}

/** Keeps the last answer for one place, in memory only. */
export function createUsWarnings({ fetcher = (...args) => fetch(...args) } = {}) {
  let placeId = null;
  let alerts = empty("pending");
  let lastAttempt = null;
  let request = null;

  return {
    /** What is known for the place now. Never null, so a page always has something to say. */
    current: id => (id === placeId ? alerts : empty("pending")),

    due(id, now) {
      if (id !== placeId || lastAttempt == null) return true;
      const since = now.getTime() - lastAttempt;
      return since < 0 || since >= (alerts.checkProblem ? RETRY_MS : RECHECK_MS);
    },

    async check(place, now = new Date()) {
      request?.abort();
      const mine = new AbortController();
      request = mine;
      if (place.id !== placeId) alerts = empty("pending");
      placeId = place.id;
      lastAttempt = now.getTime();
      const point = [place.lat, place.lon].map(n => Number(n.toFixed(4))).join(",");
      try {
        const res = await fetcher("https://api.weather.gov/alerts/active?point=" + point + "&status=actual", {
          credentials: "omit", referrerPolicy: "no-referrer", cache: "no-store",
          signal: AbortSignal.any([mine.signal, AbortSignal.timeout(25_000)]),
        });
        if (!res.ok) throw new Error("HTTP " + res.status);
        const read = readUsWarnings(await res.json(), now);
        if (request === mine) alerts = read;
      } catch {
        // Keep what was read before, and say that it could not be checked again.
        if (request === mine) alerts = { ...alerts, checkProblem: "failed" };
      }
    },
  };
}
