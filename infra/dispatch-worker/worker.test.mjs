import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  ALERTS_STATE_KEY,
  ALERTS_WF,
  ALERT_SITES,
  ECCC_USER_AGENT,
  EMPTY_ALERTS_HASH,
  SLOTS,
  alertFingerprint,
  alertsUrl,
  canonicalAlerts,
  checkAlerts,
  checkSlots,
  lastSlot,
  sha256Hex,
  slotDueOnTick,
  tick,
} from './worker.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

function makeKV(initial = {}) {
  const map = new Map(Object.entries(initial));
  return {
    reads: 0,
    writes: 0,
    async get(k) {
      this.reads += 1;
      return map.has(k) ? map.get(k) : null;
    },
    async put(k, v) {
      this.writes += 1;
      map.set(k, v);
    },
    dump() {
      return Object.fromEntries(map.entries());
    },
  };
}

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function sampleAlert(overrides = {}) {
  return {
    type: 'Feature',
    id: 'alert-1',
    properties: {
      alert_code: 'SNO',
      alert_type: 'warning',
      alert_name_en: 'snowfall warning',
      risk_colour_en: 'yellow',
      status_en: 'issued',
      feature_id: 'bc24',
      sent: '2026-12-14T05:27:00Z',
      effective: '2026-12-14T05:27:00Z',
      expiration_datetime: '2026-12-15T05:00:00Z',
      headline: 'YELLOW WARNING - SNOWFALL',
      ...overrides,
    },
  };
}

test('ALERT_SITES covers every eccc_city_forecast place in config/places.json', () => {
  const placesPath = path.resolve(__dirname, '../../config/places.json');
  const { places } = JSON.parse(fs.readFileSync(placesPath, 'utf8'));
  const bySite = new Map(ALERT_SITES.map((s) => [s.site, s]));
  const expectedSites = new Set();

  for (const p of places) {
    if (!p.eccc_city_forecast) continue;
    const code = p.eccc_city_forecast.site;
    expectedSites.add(code);
    const entry = bySite.get(code);
    assert.ok(entry, `Missing site ${code} (${p.id}) in ALERT_SITES`);
    const [minLon, minLat, maxLon, maxLat] = entry.bbox;
    assert.ok(
      p.lon > minLon && p.lon < maxLon && p.lat > minLat && p.lat < maxLat,
      `Place ${p.id} (${p.lon}, ${p.lat}) outside bbox for ${code}: ${entry.bbox}`,
    );
  }
  assert.equal(ALERT_SITES.length, expectedSites.size);
});

test('EMPTY_ALERTS_HASH matches sha256Hex("[]") and fingerprint is order-independent', async () => {
  assert.equal(await sha256Hex('[]'), EMPTY_ALERTS_HASH);
  const a = sampleAlert({ id: 'a', alert_code: 'SNO' });
  const b = { ...sampleAlert({ alert_code: 'WND', headline: 'YELLOW WARNING - WIND' }), id: 'b' };
  const h1 = await alertFingerprint([a, b]);
  const h2 = await alertFingerprint([b, a]);
  assert.equal(h1, h2);
  assert.notEqual(h1, EMPTY_ALERTS_HASH);
  assert.equal(canonicalAlerts(null).length, 0);
});

test('lastSlot and slotDueOnTick preserve hourly, nightly and now slot timing', () => {
  const refresh = SLOTS.find((s) => s.wf === 'refresh.yml');
  const nowSlot = SLOTS.find((s) => s.wf === 'now.yml');
  const nightly9 = SLOTS.find((s) => s.wf === 'nightly.yml' && s.hour === 9);

  // Hourly slot at minute 10
  assert.equal(lastSlot(refresh, new Date('2026-12-14T05:10:00Z')).toISOString(), '2026-12-14T05:10:00.000Z');
  // Before minute 10 -> previous hour's slot
  assert.equal(lastSlot(refresh, new Date('2026-12-14T05:05:00Z')).toISOString(), '2026-12-14T04:10:00.000Z');
  // now.yml at minute 55 carries retry across top of hour (06:00 -> 05:55)
  assert.equal(lastSlot(nowSlot, new Date('2026-12-14T06:00:00Z')).toISOString(), '2026-12-14T05:55:00.000Z');
  // nightly at 09:52 returns null before 09:52 and in other hours
  assert.equal(lastSlot(nightly9, new Date('2026-12-14T09:50:00Z')), null);
  assert.equal(lastSlot(nightly9, new Date('2026-12-14T09:52:00Z')).toISOString(), '2026-12-14T09:52:00.000Z');
  assert.equal(lastSlot(nightly9, new Date('2026-12-14T10:00:00Z')), null);

  // slotDueOnTick fires on 5-minute marks and exact slot minute
  assert.equal(slotDueOnTick(refresh, new Date('2026-12-14T05:10:00Z')), true);
  assert.equal(slotDueOnTick(refresh, new Date('2026-12-14T05:11:00Z')), false);
  assert.equal(slotDueOnTick(nightly9, new Date('2026-12-14T09:52:00Z')), true);
  assert.equal(slotDueOnTick(nightly9, new Date('2026-12-14T09:55:00Z')), true);
  assert.equal(slotDueOnTick(nightly9, new Date('2026-12-14T09:53:00Z')), false);
});

test('checkSlots dispatches due slots and skips ones that already ran', async () => {
  const dispatched = [];
  const fetchImpl = async (url, init = {}) => {
    if (url.includes('/runs?')) {
      // Pretend refresh.yml already ran, now.yml has not
      const total = url.includes('refresh.yml') ? 1 : 0;
      return jsonResponse({ total_count: total });
    }
    if (url.includes('/dispatches')) {
      dispatched.push({ url, method: init.method, body: JSON.parse(init.body) });
      return new Response(null, { status: 204 });
    }
    throw new Error('Unexpected URL: ' + url);
  };

  // At 05:55 UTC: now.yml is due (slot 05:55, retry 10), refresh.yml is within 45-min retry window of 05:10
  const done = await checkSlots(
    { GH_TOKEN: 'test-token' },
    new Date('2026-12-14T05:55:00Z'),
    { fetchImpl },
  );
  assert.deepEqual(done, ['now.yml']);
  assert.equal(dispatched.length, 1);
  assert.ok(dispatched[0].url.endsWith('/actions/workflows/now.yml/dispatches'));
  assert.deepEqual(dispatched[0].body, { ref: 'main' });
});

test('checkAlerts cold start with no alerts baselines KV without dispatching', async () => {
  const kv = makeKV();
  const seenHeaders = [];
  const ghCalls = [];
  const sites = ALERT_SITES.slice(0, 2);

  const fetchImpl = async (url, init = {}) => {
    if (url.startsWith('https://api.github.com/')) {
      ghCalls.push(url);
      return new Response(null, { status: 204 });
    }
    seenHeaders.push(init.headers);
    return jsonResponse({ type: 'FeatureCollection', features: [] });
  };

  const res = await checkAlerts(
    { GH_TOKEN: 'tok', ALERTS_STATE: kv },
    new Date('2026-12-14T05:00:00Z'),
    { fetchImpl, sites },
  );
  assert.equal(res.dispatched, false);
  assert.deepEqual(res.changed, []);
  assert.deepEqual(res.failed, []);
  assert.equal(ghCalls.length, 0);
  assert.equal(kv.reads, 1);
  assert.equal(kv.writes, 1);
  // Policy check: meaningful User-Agent and no no-cache headers
  for (const h of seenHeaders) {
    assert.equal(h['User-Agent'], ECCC_USER_AGENT);
    assert.equal(h['Cache-Control'], undefined);
    assert.equal(h['Pragma'], undefined);
  }

  // Second quiet minute: 1 KV read, 0 KV writes, 0 GitHub calls
  const res2 = await checkAlerts(
    { GH_TOKEN: 'tok', ALERTS_STATE: kv },
    new Date('2026-12-14T05:01:00Z'),
    { fetchImpl, sites },
  );
  assert.equal(res2.dispatched, false);
  assert.equal(kv.reads, 2);
  assert.equal(kv.writes, 1);
  assert.equal(ghCalls.length, 0);
});

test('checkAlerts detects new, updated, upgraded and ended alerts', async () => {
  const kv = makeKV();
  const sites = ALERT_SITES.slice(0, 2); // Kitimat + Terrace
  let kitimatFeatures = [];
  const ghDispatches = [];

  const fetchImpl = async (url) => {
    if (url.includes('/actions/workflows/' + ALERTS_WF + '/dispatches')) {
      ghDispatches.push(url);
      return new Response(null, { status: 204 });
    }
    if (url === alertsUrl(sites[0])) {
      return jsonResponse({ type: 'FeatureCollection', features: kitimatFeatures });
    }
    return jsonResponse({ type: 'FeatureCollection', features: [] });
  };

  const env = { GH_TOKEN: 'tok', ALERTS_STATE: kv };

  // 1. Baseline empty -> no dispatch
  let r = await checkAlerts(env, new Date('2026-12-14T05:26:00Z'), { fetchImpl, sites });
  assert.equal(r.dispatched, false);
  assert.equal(ghDispatches.length, 0);

  // 2. New yellow snowfall warning -> dispatches alerts.yml
  kitimatFeatures = [sampleAlert()];
  r = await checkAlerts(env, new Date('2026-12-14T05:27:00Z'), { fetchImpl, sites });
  assert.equal(r.dispatched, true);
  assert.deepEqual(r.changed, ['s0000756']);
  assert.equal(ghDispatches.length, 1);

  // 3. Unchanged warning on next minute -> no dispatch, no KV write
  const writesBefore = kv.writes;
  r = await checkAlerts(env, new Date('2026-12-14T05:28:00Z'), { fetchImpl, sites });
  assert.equal(r.dispatched, false);
  assert.equal(kv.writes, writesBefore);
  assert.equal(ghDispatches.length, 1);

  // 4. Warning updated (new sent timestamp / upgraded to orange) -> dispatches
  kitimatFeatures = [sampleAlert({ risk_colour_en: 'orange', sent: '2026-12-14T06:00:00Z' })];
  r = await checkAlerts(env, new Date('2026-12-14T06:01:00Z'), { fetchImpl, sites });
  assert.equal(r.dispatched, true);
  assert.deepEqual(r.changed, ['s0000756']);
  assert.equal(ghDispatches.length, 2);

  // 5. Warning ends (disappears from active weather-alerts) -> dispatches so alerts.yml picks up ECCC ended record
  kitimatFeatures = [];
  r = await checkAlerts(env, new Date('2026-12-14T09:00:00Z'), { fetchImpl, sites });
  assert.equal(r.dispatched, true);
  assert.deepEqual(r.changed, ['s0000756']);
  assert.equal(ghDispatches.length, 3);
});

test('checkAlerts preserves prior hash on transient GeoMet failure and retries on GitHub failure', async () => {
  const sites = ALERT_SITES.slice(0, 2);
  const initialHash = await alertFingerprint([sampleAlert()]);
  const kv = makeKV({
    [ALERTS_STATE_KEY]: JSON.stringify({
      sites: { [sites[0].site]: initialHash, [sites[1].site]: EMPTY_ALERTS_HASH },
      updatedAt: '2026-12-14T05:27:00Z',
    }),
  });
  const env = { GH_TOKEN: 'tok', ALERTS_STATE: kv };

  // Site 0 returns HTTP 503 -> must NOT look like "alert ended"
  let r = await checkAlerts(env, new Date('2026-12-14T05:28:00Z'), {
    sites,
    fetchImpl: async (url) => {
      if (url === alertsUrl(sites[0])) return new Response('unavailable', { status: 503 });
      return jsonResponse({ type: 'FeatureCollection', features: [] });
    },
  });
  assert.equal(r.dispatched, false);
  assert.deepEqual(r.failed, ['s0000756']);
  assert.equal(kv.writes, 0);

  // Now site 1 gets a new alert, but GitHub dispatch returns 502 -> KV must NOT update so next tick retries
  await assert.rejects(
    () =>
      checkAlerts(env, new Date('2026-12-14T05:29:00Z'), {
        sites,
        fetchImpl: async (url) => {
          if (url.startsWith('https://api.github.com/')) return new Response('bad gateway', { status: 502 });
          if (url === alertsUrl(sites[0])) return jsonResponse({ type: 'FeatureCollection', features: [sampleAlert()] });
          return jsonResponse({ type: 'FeatureCollection', features: [sampleAlert({ feature_id: 'bc25' })] });
        },
      }),
    /HTTP 502/,
  );
  assert.equal(kv.writes, 0);

  // Next minute GitHub succeeds -> dispatches and updates KV
  let dispatched = 0;
  r = await checkAlerts(env, new Date('2026-12-14T05:30:00Z'), {
    sites,
    fetchImpl: async (url) => {
      if (url.startsWith('https://api.github.com/')) {
        dispatched += 1;
        return new Response(null, { status: 204 });
      }
      if (url === alertsUrl(sites[0])) return jsonResponse({ type: 'FeatureCollection', features: [sampleAlert()] });
      return jsonResponse({ type: 'FeatureCollection', features: [sampleAlert({ feature_id: 'bc25' })] });
    },
  });
  assert.equal(r.dispatched, true);
  assert.equal(dispatched, 1);
  assert.equal(kv.writes, 1);
});

test('tick runs scheduled slots even if ALERTS_STATE KV is not bound yet', async () => {
  const dispatched = [];
  const fetchImpl = async (url) => {
    if (url.includes('/runs?')) return jsonResponse({ total_count: 0 });
    if (url.includes('/dispatches')) {
      dispatched.push(url);
      return new Response(null, { status: 204 });
    }
    throw new Error('Unexpected URL: ' + url);
  };

  const res = await tick({ GH_TOKEN: 'tok' }, new Date('2026-12-14T05:10:00Z'), { fetchImpl });
  assert.deepEqual(res.dispatched, ['refresh.yml']);
  assert.equal(res.alerts.skipped, 'no-kv');
});
