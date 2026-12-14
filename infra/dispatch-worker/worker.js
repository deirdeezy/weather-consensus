// Weather Consensus run trigger and fast alerts change detector
// (Cloudflare Worker, Workers Free plan, cron every 1 min).
// 1. Dispatches the scheduled GitHub workflows on time (refresh, nightly, now)
//    because GitHub's own schedule is best effort. GitHub cron stays as backup.
// 2. Polls MSC GeoMet OGC API weather-alerts every minute for our places'
//    unique ECCC sites (skipGeometry=true, tiny bbox per site, no Datamart
//    directory listings) and dispatches alerts.yml only when any site's alert
//    set changes (new, updated, upgraded or ended).
// State lives in KV (ALERTS_STATE, 1 read/min, written only on change after
// GitHub accepts the dispatch). Token is the GH_TOKEN secret.
// Source of truth: infra/dispatch-worker/ in the repo (README.md there).
// Policy and design: docs/research/FAST_ALERTS.md.

const REPO = 'deirdeezy/weather-consensus';
export const ALERTS_WF = 'alerts.yml';
export const ALERTS_STATE_KEY = 'alerts-state-v1';
export const GEOMET_ALERTS_BASE = 'https://api.weather.gc.ca/collections/weather-alerts/items';
export const ECCC_USER_AGENT = 'WeatherConsensus/1.0 (+https://github.com/deirdeezy/weather-consensus)';

// UTC times; hour null = every hour; retry = minutes after the slot to keep
// trying (default 45).
export const SLOTS = [
  { wf: 'refresh.yml', hour: null, min: 10 },
  { wf: 'nightly.yml', hour: 9, min: 52 },
  { wf: 'nightly.yml', hour: 15, min: 52 },
  // light "now only" run (28 Nov 2026): by minute 55 the Province's air station
  // file has the hour just ended; stop retrying by minute 05, before the
  // hourly refresh at minute 10 takes over
  { wf: 'now.yml', hour: null, min: 55, retry: 10 },
];

// Unique ECCC sites from config/places.json with a tight CRS84 bbox
// [minLon, minLat, maxLon, maxLat] padded by 0.01 deg (about 1.1 km / 0.7 mi)
// covering every configured place that shares each site.
// 8 requests/min = 11,520 requests/day (13.3% of MSC's 86,400/day threshold).
export const ALERT_SITES = [
  { site: 's0000756', name: 'Kitimat', bbox: [-128.662, 53.9706, -128.6236, 54.0636] },
  { site: 's0000757', name: 'Terrace', bbox: [-128.6175, 54.3858, -128.5136, 54.5317] },
  { site: 's0000775', name: 'Victoria', bbox: [-123.3756, 48.4184, -123.3556, 48.4384] },
  { site: 's0000634', name: 'Powell River', bbox: [-124.5347, 49.8253, -124.5147, 49.8453] },
  { site: 's0000323', name: 'Squamish', bbox: [-123.1658, 49.6916, -123.1458, 49.7116] },
  { site: 's0000141', name: 'Vancouver', bbox: [-123.1307, 49.2388, -122.9705, 49.2927] },
  { site: 's0000862', name: 'Richmond', bbox: [-123.0968, 48.9963, -123.0768, 49.0163] },
  { site: 's0000430', name: 'Ottawa', bbox: [-75.7072, 45.4115, -75.6872, 45.4315] },
];

export function alertsUrl(site) {
  return (
    GEOMET_ALERTS_BASE +
    '?f=json&skipGeometry=true&limit=100&bbox=' +
    site.bbox.join(',')
  );
}

export async function sha256Hex(text) {
  const bytes = new TextEncoder().encode(text);
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('');
}

// Canonical summary of active alerts returned by MSC GeoMet weather-alerts.
// Captures new alerts, updates, upgrades, expiry changes and removals (ended).
export function canonicalAlerts(features) {
  if (!Array.isArray(features)) return [];
  const rows = features.map((f) => {
    const p = (f && typeof f === 'object' && f.properties && typeof f.properties === 'object')
      ? f.properties
      : {};
    return {
      id: String(f?.id ?? p.id ?? p.alert_id ?? ''),
      code: String(p.alert_code ?? ''),
      type: String(p.alert_type ?? ''),
      name: String(p.alert_name_en ?? ''),
      colour: String(p.risk_colour_en ?? ''),
      status: String(p.status_en ?? ''),
      featureId: String(p.feature_id ?? ''),
      sent: String(p.sent ?? p.publication_datetime ?? ''),
      effective: String(p.effective ?? ''),
      expires: String(p.expiration_datetime ?? p.expires ?? ''),
      end: String(p.event_end_datetime ?? ''),
      headline: String(p.headline ?? p.descrip_en ?? ''),
    };
  });
  rows.sort((a, b) => JSON.stringify(a).localeCompare(JSON.stringify(b)));
  return rows;
}

export async function alertFingerprint(features) {
  return sha256Hex(JSON.stringify(canonicalAlerts(features)));
}

export const EMPTY_ALERTS_HASH =
  '4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945'; // sha256('[]')

async function gh(env, path, init = {}, fetchImpl = fetch) {
  const headers = {
    Authorization: 'Bearer ' + env.GH_TOKEN,
    Accept: 'application/vnd.github+json',
    'X-GitHub-Api-Version': '2022-11-28',
    'User-Agent': 'weather-consensus-dispatch',
  };
  if (init.body) headers['Content-Type'] = 'application/json';
  const r = await fetchImpl('https://api.github.com/repos/' + REPO + path, { ...init, headers });
  if (!r.ok) throw new Error(path + ' -> HTTP ' + r.status);
  return r;
}

async function ranSince(env, wf, t, fetchImpl = fetch) {
  const q = '?per_page=1&created=' + encodeURIComponent('>=' + t.toISOString().slice(0, 19) + 'Z');
  const j = await (await gh(env, '/actions/workflows/' + wf + '/runs' + q, {}, fetchImpl)).json();
  return j.total_count > 0;
}

// The newest slot time at or before now, or null. An hourly slot whose minute
// has not come yet this hour is last hour's (so a slot late in the hour keeps
// its retries across the top of the hour).
export function lastSlot(s, now) {
  const slot = new Date(now);
  slot.setUTCMinutes(s.min, 0, 0);
  if (slot.getTime() > now.getTime()) {
    if (s.hour !== null) return null;
    slot.setTime(slot.getTime() - 3600000);
  }
  if (s.hour !== null && slot.getUTCHours() !== s.hour) return null;
  return slot;
}

// Whether a slot should be checked on this 1-minute tick: on every 5-minute
// boundary (matching the previous */5 cron) plus on the slot's own exact minute.
export function slotDueOnTick(s, now) {
  const m = now.getUTCMinutes();
  return m % 5 === 0 || m === s.min;
}

export async function checkSlots(env, now, { fetchImpl = fetch } = {}) {
  const done = [];
  for (const s of SLOTS) {
    if (!slotDueOnTick(s, now)) continue;
    const slot = lastSlot(s, now);
    if (!slot) continue;
    // only retry within the slot's window (45 min unless set)
    if (now.getTime() - slot.getTime() > (s.retry ?? 45) * 60000) continue;
    // skip if any run (ours, GitHub cron or manual) started since 5 min before the slot
    if (await ranSince(env, s.wf, new Date(slot.getTime() - 5 * 60000), fetchImpl)) continue;
    await gh(
      env,
      '/actions/workflows/' + s.wf + '/dispatches',
      { method: 'POST', body: JSON.stringify({ ref: 'main' }) },
      fetchImpl,
    );
    done.push(s.wf);
  }
  return done;
}

async function fetchSiteHash(site, fetchImpl) {
  // MSC Usage Policy: meaningful User-Agent, no Cache-Control/Pragma no-cache.
  const r = await fetchImpl(alertsUrl(site), {
    headers: {
      'User-Agent': ECCC_USER_AGENT,
      Accept: 'application/geo+json, application/json',
    },
  });
  if (!r.ok) throw new Error(site.site + ' -> HTTP ' + r.status);
  const body = await r.json();
  if (!body || !Array.isArray(body.features)) {
    throw new Error(site.site + ' -> missing features array');
  }
  return alertFingerprint(body.features);
}

export async function checkAlerts(env, now, { fetchImpl = fetch, sites = ALERT_SITES } = {}) {
  if (!env?.ALERTS_STATE) {
    console.warn('ALERTS_STATE KV not bound; skipping fast alerts check');
    return { dispatched: false, changed: [], failed: [], skipped: 'no-kv' };
  }

  let prev = null;
  const raw = await env.ALERTS_STATE.get(ALERTS_STATE_KEY);
  if (raw) {
    try {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object' && parsed.sites && typeof parsed.sites === 'object') {
        prev = parsed.sites;
      }
    } catch {
      prev = null;
    }
  }

  const settled = await Promise.allSettled(sites.map((site) => fetchSiteHash(site, fetchImpl)));
  const nextSites = prev ? { ...prev } : {};
  const changed = [];
  const failed = [];
  let stateDiffers = prev === null;

  for (let i = 0; i < sites.length; i++) {
    const site = sites[i];
    const res = settled[i];
    if (res.status !== 'fulfilled') {
      failed.push(site.site);
      continue;
    }
    const hash = res.value;
    const oldHash = prev ? prev[site.site] : undefined;
    nextSites[site.site] = hash;
    if (oldHash === undefined) {
      stateDiffers = true;
      // Cold start or newly added site: dispatch only if alerts are active now.
      if (hash !== EMPTY_ALERTS_HASH) changed.push(site.site);
    } else if (hash !== oldHash) {
      stateDiffers = true;
      changed.push(site.site);
    }
  }

  // If every single site failed on cold start, write nothing.
  if (failed.length === sites.length) {
    return { dispatched: false, changed: [], failed };
  }

  let dispatched = false;
  if (changed.length > 0) {
    await gh(
      env,
      '/actions/workflows/' + ALERTS_WF + '/dispatches',
      { method: 'POST', body: JSON.stringify({ ref: 'main' }) },
      fetchImpl,
    );
    dispatched = true;
  }

  // Persist KV only when state changed, and only after GitHub accepts the
  // dispatch so a transient GitHub API error retries on the next minute tick.
  if (stateDiffers) {
    await env.ALERTS_STATE.put(
      ALERTS_STATE_KEY,
      JSON.stringify({ sites: nextSites, updatedAt: now.toISOString() }),
    );
  }

  return { dispatched, changed, failed };
}

export async function tick(env, now, opts = {}) {
  const done = await checkSlots(env, now, opts);
  let alerts = { dispatched: false, changed: [], failed: [] };
  try {
    alerts = await checkAlerts(env, now, opts);
    if (alerts.dispatched) done.push(ALERTS_WF);
  } catch (err) {
    console.error('alerts check error:', err?.message || String(err));
  }
  console.log(
    'tick',
    now.toISOString(),
    'dispatched:',
    done.join(',') || 'none',
    'alertChanges:',
    alerts.changed.join(',') || 'none',
    'alertFailures:',
    alerts.failed.join(',') || 'none',
  );
  return { dispatched: done, alerts };
}

export default {
  async scheduled(event, env, ctx) {
    await tick(env, new Date(event.scheduledTime));
  },
  async fetch() {
    return new Response('Not found', { status: 404 });
  },
};
