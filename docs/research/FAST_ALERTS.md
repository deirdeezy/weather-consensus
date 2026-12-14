# Fast Environment Canada Alerts (ALERT1)

**Decision (14 Dec 2026).** Use the existing Cloudflare Worker (`infra/dispatch-worker/`, Workers Free plan) on a 1-minute cron (`* * * * *`) to poll **MSC GeoMet OGC API `weather-alerts`** (`https://api.weather.gc.ca/collections/weather-alerts/items`) for our places as a change detector, and dispatch a dedicated fast GitHub Actions workflow (`.github/workflows/alerts.yml`) only when the active alert set changes. `alerts.yml` runs in its own concurrency group (`alerts-fast`) so it never waits behind an hourly refresh or nightly scoring run, reuses `backend/wxc/citypage.py` without forking alert parsing, updates the `alerts` block, sends the CloudKit warning push, and deploys GitHub Pages.

**Fallbacks.**
1. **Already running:** `refresh.yml` (minute 10) and `now.yml` (minute 55) still check ECCC city pages if GeoMet `weather-alerts` or the Worker change detector fails.
2. **Phase 2 upgrade and to-do #54 closure:** Once the always-on home Mac (`docs/MAC_MINI.md`) is commissioned, add a continuous MSC Datamart AMQPS consumer (`Sarracenia` or Python AMQPS client) subscribed to `citypage_weather` and `alerts.cap`. It receives exact file URLs in seconds with zero polling and can retire Datamart directory listings altogether.

**Excluded by owner rule:** NAAD/NAADS, Pelmorex services, and any partner or commercial aggregator feed are excluded. Only direct Environment and Climate Change Canada (ECCC) / Meteorological Service of Canada (MSC) open data services are considered.

---

## 1. Why alerts were late on 13 to 14 Dec 2026

On 14 Dec 2026, ECCC issued and updated a Yellow snowfall warning (risk of freezing rain) for North Coast inland including Kitimat around 05:27 UTC. Three independent bottlenecks delayed our pipeline:

1. **Polling cadence:** Alerts were only read inside `obs.py` during `refresh.yml` (minute 10) and `now.yml` (minute 55), leaving a 45-minute blind window between checks.
2. **Open-Meteo TLS handshake hangs blocking the shared queue:** `backend/wxc/openmeteo.py` used `timeout=120` seconds per request with `tries=8`, allowing a single hanging URL to stall for up to 16 minutes. On `origin/data:refusals.jsonl` on 14 Dec 2026 between 03:22 and 03:54 UTC, twelve Open-Meteo calls failed `try 1/8` with `_ssl.c:983: The handshake operation timed out`, spaced about 2 minutes 10 seconds to 2 minutes 25 seconds apart. At 05:10 UTC, repeated TLS handshake timeouts stalled `refresh.yml` until its 30-minute job timeout cancelled it.
3. **Single queue:** `refresh.yml`, `now.yml`, and `nightly.yml` all shared `concurrency: group: data-branch` (`queue: max`). A nightly run queued ahead of the 05:55 `now.yml` job, delaying the alert check even further.

### Measured baseline latencies from `origin/data`

From `origin/data` git history across all configured Canadian places (8 Dec to 13 Dec 2026, 9 distinct alert issues/ends recorded in `<place>/eccc_forecast.json`):

| Site | Place | Event | ECCC `issued_at` (UTC) | First seen XML send time | XML lag vs `issued_at` | `data` commit lag |
|---|---|---|---|---|---|---|
| `s0000756` | Kitimat | warning (rainfall) | `2026-12-08T23:23:34Z` | `20261208T232351Z` | +17 s | +32 min 33 s |
| `s0000756` | Kitimat | warning (rainfall) | `2026-12-09T11:39:54Z` | `20261209T114702Z` | +428 s (superseded) | +16 min 08 s |
| `s0000756` | Kitimat | warning (rainfall) | `2026-12-10T01:05:57Z` | `20261210T010620Z` | +23 s | +9 min 26 s |
| `s0000756` | Kitimat | ended (rainfall) | `2026-12-10T03:25:54Z` | `20261210T032555Z` | +1 s | +30 min 03 s |
| `s0000757` | Terrace / Lakelse | advisory (fog) | `2026-12-10T18:30:56Z` | `20261210T185408Z` | +1,392 s (superseded) | +25 min 04 s |
| `s0000757` | Terrace / Lakelse | advisory (fog) | `2026-12-10T23:50:25Z` | `20261210T235050Z` | +25 s | +5 min 30 s |
| `s0000757` | Terrace / Lakelse | ended (fog) | `2026-12-11T11:15:42Z` | `20261211T115036Z` | +2,094 s (superseded) | +40 min 24 s |
| `s0000775` | Victoria | warning (wind) | `2026-12-13T22:08:29Z` | `20261213T220923Z` | +54 s | +20 min 41 s |
| `s0000634` | Powell River | warning (wind) | `2026-12-13T22:10:59Z` | `20261213T221111Z` | +12 s | +18 min 11 s |

Key findings from our own saved data:
- On the 6 events where an intermediate forecast file did not overwrite the initial alert file before our next run, ECCC posted the updated City Page XML **1 to 54 seconds** (median 20 seconds) after `issued_at`. The other 3 events (+428 s, +1,392 s, +2,094 s) reflect later hourly/amended City Page XMLs fetched on our minute 55 check.
- Our commit lag was **5.5 to 40.4 minutes** (median 20.7 minutes) strictly because we checked only twice per hour.
- On 14 Dec 2026, `now.sh` (`obs.py` + `publish.py --now-only` + `save_data.sh`) took **43 seconds** (`04:55:52Z` to `04:56:35Z`) and the follow-on `warning-push` job took **24 seconds** (`04:56:35Z` to `04:56:59Z`).

---

## 2. Official ECCC policy quotes (checked 14 Dec 2026)

From the **MSC Open Data Services Usage Policy** (`https://eccc-msc.github.io/open-data/usage-policy/readme_en/`):

> "If you or your application's usage, involves 86,400 requests per day or higher (about 1 request per second), contact us to assist you in the optimal use of our data services; Any consistent usage over this limit may be subject to having access limited or otherwise revoked for you and/or your application."

> "Do not request directory listings to assess the availability of new data, the AMQPS notification service must be used for this need;"

> "Use of `wget` or `curl` commands is reserved for ad hoc data retrieval only. For systematic data retrieval, the AMQPS service must be used."

Additional usage policy requirements from the same page and `docs/research/ECCC_CITYPAGE_DISCOVERY.md`:
- Include a meaningful HTTP `User-Agent` header on every request.
- Do not send `Cache-Control: no-cache` or `Pragma: no-cache` headers.
- Request and retrieve only the data intended for use.
- Applications using 500 or more AMQP connections may have access limited or revoked.
- Display source attribution per the **ECCC Data Servers End-use Licence v2.1.1** (`https://eccc-msc.github.io/open-data/licence/readme_en/`): `"Data Source: Environment and Climate Change Canada"`. Weather alerts must be reproduced without altering content or intent, and nothing may imply official status or endorsement (we keep `"Weather Consensus is not Environment Canada and does not issue alerts."` on every alert).

From the **MSC Open Data FAQ** (`https://eccc-msc.github.io/open-data/faq/readme_en/`):
- RSS/ATOM feeds require periodic client polling (pull), whereas AMQP pushes file availability announcements immediately; MSC recommends AMQP when receiving data as soon as it is ready is critical.

---

## 3. Comparison of ECCC alert sources

Our `config/places.json` currently has **11 Canadian places** with `eccc_city_forecast` across **8 unique ECCC sites** (7 in BC: `s0000756` Kitimat/MK Bay Marina, `s0000757` Terrace/Lakelse Lake, `s0000775` Victoria, `s0000634` Powell River, `s0000323` Squamish, `s0000141` Vancouver/Burnaby, `s0000862` Richmond/Tsawwassen; 1 in ON: `s0000430` Ottawa). Yuma (US) has no ECCC site.

| Source | Endpoint / Protocol | Policy fit for 1-min checks | Request cost (8 sites, 1/min) | Latency (issue to detection) | Failure modes & caveats |
|---|---|---|---|---|---|
| **1. MSC GeoMet OGC API: `weather-alerts`** | `https://api.weather.gc.ca/collections/weather-alerts/items?f=json&skipGeometry=true&limit=100&bbox=...` | **Compliant.** OGC API Features is designed for targeted programmatic queries (no Datamart directory listings). Respects caching, meaningful User-Agent, `skipGeometry=true`. | **8 req/min = 11,520 req/day** (13.3% of 86,400/day contact threshold). Tiny payloads (~0.2 to 2 KB each). | **Estimate: 10 to 90 s** (GeoMet ingestion lag not documented by MSC + 0 to 60 s Worker cron wait, mean 30 s). | Uses CAP polygons, not `s0000xxx` codes; `bbox` can rarely match an adjacent polygon (harmless extra `alerts.yml` check, never a missed warning). Active alerts disappear when ended (detected as a set change, then `alerts.yml` reads authoritative City Page XML for the `ended` record). GeoMet outage falls back to `refresh.yml`/`now.yml`. |
| **2. MSC GeoMet OGC API: `citypageweather-realtime`** | `https://api.weather.gc.ca/collections/citypageweather-realtime/items` | **Compliant** (GeoMet OGC API), but **labelled `[experimental]`**. | **8 req/min = 11,520 req/day** (or 1 req/min with CQL2 filter = 1,440/day). | **Estimate: 10 to 90 s** (no documented lag + 0 to 60 s cron wait). | **Two proven loader bugs** (`docs/research/ECCC_CITYPAGE_DISCOVERY.md`): `msc_pygeoapi`'s loader skips updates if EN and FR XML creation times differ by >10 s or one language is missing, and overwrites the EN warning list by position with FR events, which can drop an English warning. Unsuitable as primary detector or authoritative source. |
| **3. MSC Datamart AMQPS (`alerts/cap` and `citypage_weather`)** | `amqps://anonymous:anonymous@dd.weather.gc.ca` (`*.WXO-DD.citypage_weather.#`, `*.WXO-DD.alerts.cap.#`) via Sarracenia / AMQPS client | **Gold standard / mandated** for systematic Datamart retrieval. Zero directory listings (closes to-do #54). | **1 persistent AMQPS connection** (limit: 500) + HTTPS GET only on actual file notices (~192 citypage files/day across 8 sites, or ~0 to 20 CAP files/day). | **Measured City Page XML lag: 1 to 54 s** (median 20 s) + <2 s AMQPS delivery (estimate). | **Cannot run in Cloudflare Workers** (no persistent AMQPS TCP consumer in Free cron Workers) or in short GitHub Actions jobs. Requires an always-on host (the home Mac), which introduces home power, ISP, and FileVault-restart dependencies. Disconnected queues expire/purge with no guaranteed replay. |
| **4. `weather.gc.ca` ATOM/RSS feeds** | `https://weather.gc.ca/rss/city/{code}_e.xml` or `/rss/battleboard/{region}_e.xml` (`weather.gc.ca/mainmenu/atom_feeds_e.html`) | **Weak fit.** Consumer syndication feeds meant for feed readers; MSC FAQ explicitly recommends AMQP over RSS/ATOM for rapid programmatic delivery. | **8 req/min = 11,520 req/day** against consumer web frontend (`weather.gc.ca`). | **Estimate: 30 to 180 s** (CDN caching on `weather.gc.ca` + 0 to 60 s cron wait; unmeasured). | Uses legacy page/region codes (`bc-75`, `bc24`) not present in `config/places.json` or MSC's `s0000xxx` site catalogue; HTML/XML structure and URLs have shifted over time; consumer web CDN/WAF caching can delay updates or rate-limit minute-by-minute polling. |
| **5. MSC Datamart CAP XML via HTTPS** | `https://dd.weather.gc.ca/today/alerts/cap/{YYYYMMDD}/{EEEE}/{hh}/` | **Prohibited to poll** via directory listings (exact policy quote above). HTTPS GET is permitted **only** for exact URLs announced by AMQPS. | N/A without AMQPS (polling directory listings violates policy). | Same as AMQPS when paired with AMQPS. | CAP uses CLC/SGC zone codes rather than City Page `warnings/event` XML; using CAP directly in Actions would fork `citypage.py` alert parsing and transition tracking. |

### Scaling note for `weather-alerts`
At 8 unique sites, 1-minute `bbox` polling uses 11,520 requests/day (13.3% of MSC's 86,400/day threshold) and 8 Worker subrequests per tick (16% of Cloudflare's 50-subrequest limit). If the catalogue grows past ~25 sites, sites should be grouped into regional `bbox` queries or migrated to the home Mac AMQPS consumer so total requests stay well below 86,400/day and Worker subrequests stay well below 50/tick.

---

## 4. Infrastructure limits (checked 14 Dec 2026)

### Cloudflare Workers Free plan
Sources:
- `https://developers.cloudflare.com/workers/platform/limits/`
- `https://developers.cloudflare.com/workers/configuration/cron-triggers/`
- `https://developers.cloudflare.com/kv/platform/limits/`

| Resource | Workers Free limit | Our planned use (`wxc-dispatch`) | Headroom |
|---|---|---|---|
| Requests / invocations | 100,000 / day | 1,440 cron invocations/day (`* * * * *`) | 1.4% used |
| Cron triggers | 5 / account (3 / Worker) | 1 cron trigger (`* * * * *`, replacing `*/5 * * * *`) | 1 of 3 used |
| CPU time | 10 ms / invocation | ~0.5 to 2 ms (estimate: 8 small `skipGeometry=true` JSON responses + SHA-256) | Safe |
| Subrequests | 50 / invocation | 8 GeoMet GETs + 1 KV read + 0 to 4 GitHub API calls + 0 to 1 KV write = max 14 | 28% used |
| KV reads | 100,000 / day | 1,440 / day (1 per minute) | 1.4% used |
| KV writes | 1,000 / day | 0 to ~20 / day (written **only** when a site's alert fingerprint changes, after dispatch succeeds) | <2% used |
| KV storage | 1 GB | ~1 KB (one JSON object mapping site codes to SHA-256 hashes) | <0.001% |

### Always-on home Mac (`docs/MAC_MINI.md`)
- Not yet commissioned (planned setup Monday 14 Dec 2026).
- `docs/MAC_MINI.md` explicitly states: *"If the mini is off for a day, nothing users see breaks: GitHub Actions still runs the hourly and nightly jobs."*
- Depends on home power, home internet, and manual FileVault unlock after restarts.
- Therefore unsuitable as the **sole** primary route for safety-critical warnings, but ideal as a **Phase 2 continuous AMQPS listener** that supplements the Worker and closes to-do #54.

---

## 5. Recommended architecture & expected latency

### Primary route (built in ALERT1)
1. **Change detector (`infra/dispatch-worker/worker.js`):**
   - Runs every minute (`* * * * *`), replacing the 5-minute cron. Existing 5-minute slot checks (`refresh.yml`, `now.yml`, `nightly.yml`) still run on every 5-minute boundary (`minute % 5 === 0`) or as before without extra GitHub API calls on quiet minutes.
   - Queries `https://api.weather.gc.ca/collections/weather-alerts/items?f=json&skipGeometry=true&limit=100&bbox=<minLon>,<minLat>,<maxLon>,<maxLat>` for each of the 8 unique ECCC site bounding boxes (each padded by 0.01 deg, about 1.1 km / 0.7 mi, covering all places sharing that site).
   - Computes a canonical SHA-256 fingerprint per site from alert properties (`id`, `alert_code`, `alert_type`, `alert_name_en`, `risk_colour_en`, `status_en`, `sent`, `publication_datetime`, `effective`, `expiration_datetime`, `event_end_datetime`, `headline`).
   - Compares against the stored map in KV (`ALERTS_STATE`, 1 read/min). If any site fails transiently, its previous hash is preserved so an outage never causes flip-flop dispatches.
   - If any site's fingerprint changed (new, updated, upgraded, or ended/removed), dispatches `.github/workflows/alerts.yml` via `GH_TOKEN` and writes the updated KV map **only after** GitHub accepts the dispatch (so a transient GitHub API error automatically retries 1 minute later).
2. **Fast alerts-only workflow (`.github/workflows/alerts.yml` + `backend/ci/alerts.sh`):**
   - `workflow_dispatch` only; **0 Open-Meteo calls**, **0 station/marine/air calls**.
   - Runs in its own workflow concurrency group **`alerts-fast`** (`queue: max`, `cancel-in-progress: false`), never blocked behind `refresh.yml`, `now.yml`, or `nightly.yml` (`group: data-branch`).
   - Fetches ECCC city pages via `citypage.fetch()` (reusing `backend/wxc/citypage.py` with zero forked alert parsing), rewrites published place files with the updated `alerts` block (`publish.py --alerts-only`, skipping `now_log`, `consensus_log`, and `issue_ledger`), restores marine/stations/web into `public/`, saves `data` (`save_data.sh`, conflict-safe on ECCC alert files), then runs `warning-push.yml` (serialized in `group: warning-push`) and deploys GitHub Pages (serialized in `group: pages-deploy`) in parallel.
   - `nightly.sh` refreshes `*/eccc_forecast.json` and `*/eccc_checked.json` from `origin/data` immediately before `publish.py` so a long nightly run can never overwrite a warning published by `alerts.yml` while it was scoring.
3. **Stop hangs in other workflows:**
   - Cap `openmeteo.get_json` per-request timeout (20 s instead of 120 s) and network retry budget (3 network tries / 45 s per call, plus a run-level budget in `refresh.py`), and tighten workflow `timeout-minutes` (`refresh.yml`: 12, `now.yml`: 8, `nightly.yml`: 25, `alerts.yml`: 5).
4. **App and widget (`ios/`):**
   - On arrival of a warning push (foreground or background / tap), fetch the place file immediately and call `WidgetCenter.shared.reloadAllTimelines()`.
   - When a place has an active warning, the widget timeline asks for its next refresh within 15 minutes instead of waiting for the next hourly publish slot.

### Expected end-to-end latency

| Stage | Typical | Worst case (within SLA) | Basis |
|---|---|---|---|
| ECCC issue -> GeoMet `weather-alerts` | ~15 to 45 s | ~90 s | Estimate (City Page XML measured 1 to 54 s on 6 events; GeoMet SLA undocumented) |
| Worker `* * * * *` detection + dispatch | ~30 s | 60 s | Exact (1-minute cron period) |
| Actions runner boot + `alerts.sh` + `save_data.sh` | ~45 to 75 s | ~120 s | Estimate anchored on measured `now.sh` = 43 s (14 Dec 2026) + runner startup |
| `warning-push` (CloudKit -> APNs) | ~25 to 35 s | ~60 s | Measured `warning-push` = 24 s (14 Dec 2026) + APNs delivery estimate |
| `deploy-pages` (GitHub Pages build/deploy) | ~30 to 45 s | ~90 s | Estimate (runs in parallel with `warning-push`) |
| **Total: ECCC issue -> push sent & Pages deployed** | **~2.5 to 3.5 min** | **~6 to 7 min** | **Meets goal: <= 5 min typical, <= 10 min worst case** |

*Note on GitHub Pages CDN caching:* GitHub Pages sets `Cache-Control: max-age=600` (up to 10 minutes). Devices notified by CloudKit push fetch the place file right away; if an edge cache serves a cached copy during that window, the app's 10-minute visible recheck and the widget's 15-minute active-warning reload pick up the fresh file automatically.

### Relationship to to-do #54
- The 1-minute Worker detector makes **zero** MSC Datamart directory listing requests.
- `alerts.yml` reuses `backend/wxc/citypage.py` only when an alert actually changes (typically 0 to a few runs per day), avoiding any forked alert parsing.
- Retiring the remaining Datamart directory listings in `citypage.py` (`refresh.yml`, `now.yml`, `alerts.yml`) stays tracked under to-do #54 and is cleanly solved once the home Mac runs an AMQPS subscriber that passes exact announced XML URLs into the jobs.

---

## 6. Sources (all checked 14 Dec 2026)
- MSC Open Data Usage Policy: `https://eccc-msc.github.io/open-data/usage-policy/readme_en/`
- MSC Open Data End-use Licence v2.1.1: `https://eccc-msc.github.io/open-data/licence/readme_en/`
- MSC Open Data Weather Alerts: `https://eccc-msc.github.io/open-data/msc-data/alerts/readme_alerts_en/`
- MSC GeoMet OGC API: `https://eccc-msc.github.io/open-data/msc-geomet/readme_en/` and `https://api.weather.gc.ca/collections/weather-alerts`
- MSC Datamart AMQP: `https://eccc-msc.github.io/open-data/msc-datamart/amqp_en/`
- MSC Open Data FAQ: `https://eccc-msc.github.io/open-data/faq/readme_en/`
- ECCC City Page Weather XML: `https://eccc-msc.github.io/open-data/msc-data/citypage-weather/readme_citypageweather-datamart_en/`
- ECCC ATOM feeds: `https://weather.gc.ca/mainmenu/atom_feeds_e.html`
- Cloudflare Workers Limits: `https://developers.cloudflare.com/workers/platform/limits/`
- Cloudflare Cron Triggers: `https://developers.cloudflare.com/workers/configuration/cron-triggers/`
- Cloudflare KV Limits: `https://developers.cloudflare.com/kv/platform/limits/`
- Repo prior research: `docs/research/ECCC_CITYPAGE_DISCOVERY.md`, `docs/MAC_MINI.md`, `docs/HOSTING.md`
