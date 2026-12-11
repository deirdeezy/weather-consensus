# World mode feasibility study

> **Review (10 Dec 2026, lead).** Written by Gemini (Antigravity, job WORLD1). Spot-checked at the source on 10 Dec 2026: confirmed the Open-Meteo terms ("Rate limits are applied by IP addresses and application", free for non-commercial apps without subscriptions or ads), AGPLv3 code, `REMOTE_DATA_DIRECTORY` with the public S3 bucket, "at least 100 GB" storage, the Docker image, 3 months of per-run data on S3, all 9 model families in the open-data list, Standard 1M and Professional 5M calls a month with Previous Runs on Professional only, the Aviation Weather limit (100 requests a minute, at most 400 entries on most endpoints) and GHCN-Daily (more than 100,000 stations in 180 countries and territories). Corrected: plan prices (the pricing page showed no figures when checked; the euro prices below come from the 28 Nov read in `PLACES_SOURCES.md`), a "1.5 TB" figure not found in the Open-Meteo docs (removed), and the alert hub coverage and feed claims (not found on alert-hub.org; marked unverified). Not rechecked: the ISD and GHCN active-station counts and lags, and the NCEI CDO API limits. Recheck every price and limit before building.

**Short answer:** A $0 "world mode" is **not feasible using Open-Meteo's free hosted API for nightly scoring**, and is **fragile on the phone side**. The main blocker is Open-Meteo's rate limit and terms: nightly scoring of 1,000 to 5,000 stations across 9 models needs 12,600 to 63,000 weighted calls a night even on a 7-day incremental pull (exceeding the 10,000 calls/day and 300,000 calls/month free caps), and while direct phone calls from a free non-commercial app are permitted today, limits are enforced per IP address and application (with no uptime guarantee) and any future paid feature forces a commercial API plan plus a server-side proxy. Running nightly scoring at $0 is only viable if an always-on home Mac self-hosts Open-Meteo (or reads Open-Meteo's public AWS S3 bucket directly) and pulls station truth from NOAA's public S3 mirrors, and even then the method must still pass a held-out multi-region backtest against a plain model average (the earlier no-station study, `docs/handoff/37-40-no-station.md`, suggested at most a half-strength correction borrowed from terrain-matched neighbours; no-station places still use the plain model average).

---

## A. Open-Meteo terms for direct phone calls

*Checked 10 Dec 2026 against [Open-Meteo Terms](https://open-meteo.com/en/terms), [Open-Meteo Pricing](https://open-meteo.com/en/pricing), and [api-rate-limiting.md](https://github.com/open-meteo/open-meteo/blob/main/docs/api-rate-limiting.md).*

- **Free non-commercial iPhone app:** Permitted on the free keyless API as long as the app is genuinely non-commercial: no ads, no subscriptions, no paid tiers, and no commercial promotion. Voluntary donations (such as a tip jar) are allowed under non-commercial terms ([Open-Meteo Terms](https://open-meteo.com/en/terms), read 10 Dec 2026).
- **Rate limits and how they apply:** Free limits are **600 weighted calls/minute**, **5,000/hour**, **10,000/day**, and **300,000/month** ([Open-Meteo Pricing](https://open-meteo.com/en/pricing) and `CLAUDE.md`, read 10 Dec 2026). Crucially, limits are applied **by IP address and application**, not strictly per device ([Open-Meteo Terms](https://open-meteo.com/en/terms), read 10 Dec 2026; `docs/research/PLACES_SOURCES.md`). Phones on mobile carrier networks frequently share outbound IP addresses (CGNAT), and concurrent requests per IP are also throttled with HTTP 429 ([api-rate-limiting.md](https://github.com/open-meteo/open-meteo/blob/main/docs/api-rate-limiting.md), read 10 Dec 2026). There is no service-level agreement (SLA).
- **Credit and licence rules:** Data is licensed under **CC BY 4.0**. The app must display visible attribution next to where data is shown, e.g., `Weather data by Open-Meteo.com`, with a link to Open-Meteo and the CC BY 4.0 licence, and must indicate that changes (blending and habit fixes) were made ([Open-Meteo Terms](https://open-meteo.com/en/terms), read 10 Dec 2026).
- **What changes if the app ever charges:** Any paid feature, subscription, or ad disqualifies the app from the free API immediately. A commercial plan is required: Standard for 1 million weighted calls/month (live deterministic forecasts only; no Previous Runs), Professional for 5 million calls/month (includes historical and Previous Runs), or Enterprise above that ([Open-Meteo Pricing](https://open-meteo.com/en/pricing), read 10 Dec 2026). Prices were not shown on the page when checked on 10 Dec; on 28 Nov 2026 they read €29 and €99 a month (`docs/research/PLACES_SOURCES.md`). Because a paid API key must not be shipped inside an iPhone app binary, moving to a paid plan also forces adding a server-side proxy/broker, ending the $0 static-hosting model.

---

## B. Self-hosting Open-Meteo on an always-on home Mac

*Checked 10 Dec 2026 against [open-meteo/open-meteo](https://github.com/open-meteo/open-meteo) and [open-meteo/open-data](https://github.com/open-meteo/open-data).*

- **Code licence:** **GNU Affero General Public License v3.0 (AGPLv3)** ([open-meteo/open-meteo](https://github.com/open-meteo/open-meteo), read 10 Dec 2026). Weather data remains **CC BY 4.0**. Because users never connect to the always-on home Mac (only the nightly scoring script on that Mac queries it, and only the aggregated trust map is published to GitHub Pages), running unmodified AGPLv3 code internally does not create a public SaaS obligation, though any modified network-facing instance would require sharing source under AGPLv3.
- **How it gets model data:** Two modes are documented ([open-meteo/open-meteo](https://github.com/open-meteo/open-meteo), read 10 Dec 2026):
  1. **S3-backed local cache (easiest):** Run the official Docker image (`ghcr.io/open-meteo/open-meteo`) with `REMOTE_DATA_DIRECTORY=https://openmeteo.s3.amazonaws.com/data/` and a local LRU cache (`CACHE_SIZE`), pulling compressed OM-format chunks on demand from Open-Meteo's free public AWS Open Data bucket (anonymous access, no API call quota).
  2. **Direct provider download:** Run Open-Meteo's built-in downloaders (e.g., `download-ecmwf`, `download-gfs`, etc.) to pull raw GRIB/NetCDF runs straight from national meteorological services and convert them into local OM files.
- **Running on macOS:** The server is written in Swift and ships as Linux Docker images (`ghcr.io/open-meteo/open-meteo`) or native Swift builds ([open-meteo/open-meteo](https://github.com/open-meteo/open-meteo), read 10 Dec 2026). On an always-on home Mac it can run via Docker Desktop (or OrbStack/Colima) or be compiled natively with Swift; exact ARM64 macOS native-build parity for all downloader CLI subcommands is **unknown** without testing.
- **Coverage of our 9 deterministic models (`config/sources.json`):**
  - Open-Meteo's codebase ingests all 9 model families: **ECMWF IFS**, **ECMWF AIFS**, **NOAA GFS**, **ECCC GEM**, **DWD ICON**, **UK Met Office (UKMO)**, **JMA**, **CMA GRAPES**, and **Meteo-France** ([open-meteo/open-meteo](https://github.com/open-meteo/open-meteo), read 10 Dec 2026).
  - **Important caveat on AWS S3 retention:** Open-Meteo's public AWS S3 per-run archive retains only about **3 months** publicly and excludes ensembles, while rolling time-series overwrite recent forecasts (`docs/research/PLACES_SOURCES.md` citing [open-meteo/open-data](https://github.com/open-meteo/open-data), verified 10 Dec 2026). That 3-month window is enough to feed a 60-day weight window plus 30-day habit fix if the home Mac archives daily snapshots going forward, but not for a 200-day cold-start backfill from S3 alone.
  - Whether all 9 models (specifically `cma_grapes_global` and every seamless component in `config/sources.json`) are identically present in the public S3 bucket with the same seamless stitching as `api.open-meteo.com` is **unknown** and must be verified live before building.
- **Disk space and daily download size:**
  - Open-Meteo's getting-started guide asks for "at least 100 GB of storage for small to medium deployments" and says caches of multiple terabytes are supported ([getting-started](https://github.com/open-meteo/open-meteo/blob/main/docs/getting-started.md), read 10 Dec 2026). A larger figure for full multi-model mirrors was not found in the docs.
  - **Per-model daily download size (GB/day) for each of our 9 models:** **unknown** (not published as a per-model table in the repository docs we read). Using the S3 on-demand cache (`REMOTE_DATA_DIRECTORY`) avoids downloading unused global grid cells and unused variables, so actual home-Mac bandwidth depends on how many spatial chunks the 1,000 to 5,000 stations touch; `docs/research/PLACES_SCALING.md` estimates 26.5 to 106.2 GB (1,000 stations) or 132.7 to 530.8 GB (5,000 stations) for a 90-day bulk range-read across 9 models and 2 variables (assuming 16 to 64 KiB per station per run-variable group).

---

## C. Worldwide station truth comparison

*Checked 10 Dec 2026 against [NOAA ISD / AWS Open Data](https://registry.opendata.aws/noaa-isd/), [NOAA GHCN-Daily](https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily), [NCEI CDO API v2](https://www.ncdc.noaa.gov/cdo-web/webservices/v2), and [Aviation Weather Center Data API](https://aviationweather.gov/data/api/).*

| Criterion | NOAA Global Hourly (ISD) | NOAA GHCN-Daily | Aviation METAR (AWC Data API) |
| --- | --- | --- | --- |
| **Licence** | Public Domain / Open Data (NOAA NODD; CC0 1.0 aligned; attribution requested, no endorsement) | Public Domain / Open Data (NOAA NODD; CC0 1.0 aligned; attribution requested, no endorsement) | Public Domain (US NWS/NOAA federally funded service; no key, no SLA) |
| **Stations** | 35,000+ historical; **14,000+ active** daily worldwide | 100,000+ historical across 180 countries; **25,000+ regularly updated** (roughly half are precipitation-only) | Worldwide airport stations (exact active METAR count in AWC API: **unknown**) |
| **Update delay** | Updated daily; typically **24 to 48 hours** lag for quality-controlled updates | Updated daily; typically **24 to 48 hours** lag, plus a weekly weekend reconstruction | Near real-time (minutes); AWC API retains only the last **15 to 30 days** |
| **Daily high and low** | Hourly/synoptic observations; daily `tmax`/`tmin` must be **built from hourly** (or taken from ISD-derived daily summaries) | **Available directly** (`TMAX`, `TMIN`, `PRCP`, `SNOW`, `SNWD`) | **Must be built from hourly** (plus 6-hour/24-hour remarks where reported); airport siting bias and integer-degree rounding in many countries |
| **Request limits** | NCEI CDO API v2: 5 req/s, 10,000 req/day, 1,000 records/call. **AWS S3 (`s3://noaa-isd-pds/`): no NOAA rate limit.** | NCEI CDO API v2: 5 req/s, 10,000 req/day, 1,000 records/call. **AWS S3 / BigQuery mirrors: no NOAA rate limit** (BigQuery 1 TB/month free tier). | **100 requests/minute** per IP; responses capped at ~400 entries/call; custom `User-Agent` required; bulk cache files available |

**Takeaway for scoring:** **GHCN-Daily via cloud flat-file mirrors** (no API rate limit, native `TMAX`/`TMIN`/`PRCP`, 25,000+ active stations, public domain) is the cleanest primary truth source for daily scoring, with **ISD via AWS S3** as a complement where GHCN-Daily lacks temperature or where hourly truth is needed. A 24 to 48 hour observation lag is harmless for a 30-day habit fix and 60-day weight window (it simply shifts the trailing window end by 1 to 2 days). METAR is useful for live "now" conditions near airports, not as primary daily climate truth because of its short 15 to 30 day API history and integer rounding.

---

## D. Forecast history for scoring: nightly call arithmetic

*Call counting rules from `CLAUDE.md`, `backend/wxc/openmeteo.py`, and [api-rate-limiting.md](https://github.com/open-meteo/open-meteo/blob/main/docs/api-rate-limiting.md) (read 10 Dec 2026).*

### Counting rule
Open-Meteo weights each call by:

`weight = nLocations * max(1, nDays / 14) * max(1, nVariables / 10)`

Batching multiple locations or multiple models into one HTTP request reduces HTTP round-trips but **does not** reduce weighted API calls, because `weight` multiplies by `nLocations` and `nModels` (`nVariables` is summed across models).

### Why Previous Runs (not Historical Forecast)
- The **Historical Forecast API** stitches together only the latest/first-day forecast (lead 0) and does not provide leads 1 to 7; it cannot score multi-day leads.
- Our scorer (`backend/wxc/openmeteo.py:previous_runs_url`) uses the **Previous Runs API** with `temperature_2m` and `precipitation` at leads 1 to 7 = **14 variables per model**.

### Nightly arithmetic (9 deterministic models)
All figures below are **estimates** derived from the formula above and `backend/wxc/score.py`:

1. **Incremental nightly pull (`fast_nightly`, 7-day window):**
   - `nVariables = 14` -> `14 / 10 = 1.4`
   - `nDays = 7` -> `max(1, 7 / 14) = 1.0`
   - Cost per station per model: `1.4 * 1.0 = 1.4` weighted calls.
   - Cost per station (9 models): `9 * 1.4 = 12.6` weighted calls/night.
   - **1,000 stations:** `1,000 * 12.6 = 12,600` weighted calls/night (**378,000/month**).
   - **5,000 stations:** `5,000 * 12.6 = 63,000` weighted calls/night (**1,890,000/month**).
   - *(Temperature-only variant: 7 variables <= 10 -> `1.0` call/model = `9.0` calls/station/night -> **9,000/night** for 1,000 stations and **45,000/night** for 5,000 stations.)*

2. **Full 200-day rebuild (initial seed or weekly Sunday drift check in `score.py`, `HISTORY_DAYS = 200`):**
   - `nVariables = 14` -> `1.4`
   - `nDays = 200` -> `200 / 14 = 14.2857`
   - Cost per station per model: `1.4 * (200 / 14) = 20.0` weighted calls.
   - Cost per station (9 models): `9 * 20.0 = 180` weighted calls.
   - **1,000 stations:** `180,000` weighted calls.
   - **5,000 stations:** `900,000` weighted calls.

### Verdict against free limits
Free limits are **10,000 weighted calls/day** and **300,000/month**.
- **1,000 stations:** Exceeds both daily (12,600 vs 10,000) and monthly (378,000 vs 300,000) free caps on incremental pulls alone, before any weekly rebuild, retries, or days 8 to 14 Single Runs. Even temperature-only (9,000/day) leaves no room for rebuilds or retries.
- **5,000 stations:** Exceeds the free daily cap by **6.3x** on incremental pulls and **90x** on a full rebuild.
- **Conclusion:** Nightly scoring for 1,000 to 5,000 stations **does not fit Open-Meteo's free hosted API**. It requires either **self-hosting Open-Meteo (or direct AWS S3 OM-file extraction) on an always-on home Mac** or a **paid commercial plan** (Professional, 5M calls/month, covers 5,000 stations incrementally, but not weekly full rebuilds).

---

## E. Weather warnings outside Canada

*Checked 10 Dec 2026 against [NWS API Documentation](https://www.weather.gov/documentation/services-web-api), [WMO Alert Hub / Alert-Hub.org](https://alert-hub.org/), and [WMO Register of Alerting Authorities](https://community.wmo.int/en/activity-areas/wmo-register-alerting-authorities).*

### 1. United States (NWS API)
- **Endpoint:** `https://api.weather.gov/alerts/active` (supports filtering by point `?point=lat,lon`, area, or zone; serves GeoJSON and CAP XML) ([NWS API Documentation](https://www.weather.gov/documentation/services-web-api), read 10 Dec 2026).
- **Licence:** US Public Domain (no fee, no API key). Requires a descriptive custom `User-Agent` header.
- **Discovery without polling directory listings:**
  - NWS does not require scraping directory listings. Clients query `/alerts/active` or the NWS **ATOM feed** (an index of active CAP alerts) and honour the HTTP `Expires` header (typically 30 to 45 seconds) and cache-control headers.
  - Recommended polling floor is **no more often than every 30 seconds**; exact rate limits are unpublished, with automatic HTTP 429 throttling for aggressive clients ([NWS API Documentation](https://www.weather.gov/documentation/services-web-api), read 10 Dec 2026).
  - For a phone-direct design in the US, the phone itself can call `/alerts/active?point=lat,lon` when opened (with a proper `User-Agent`), keeping the home Mac out of the alert loop.

### 2. Worldwide multi-country CAP hub (WMO Alert Hub / Filtered Alert Hub)
- **Coverage:** alert-hub.org says "at least one CAP Feed is operational at national level covering 90% of people worldwide" (read 10 Dec 2026). The country count, the list of member hubs and the link to the WMO Register of Alerting Authorities were **not verified** in the lead's check.
- **Licence:** The hub is an aggregator/router and **does not grant a single global licence**. Intellectual property and redistribution rights remain with each **individual national meteorological or hydrological service (NMHS)** ([WMO Register of Alerting Authorities](https://community.wmo.int/en/activity-areas/wmo-register-alerting-authorities), read 10 Dec 2026). Many countries publish open public-safety feeds, but commercial or redistribution rules vary by country and must be checked per authority before shipping warnings for a country.
- **Discovery without polling directory listings:** **Unverified.** The study claimed RSS/Atom feeds and WebSub push; the alert-hub.org homepage only says alerts publish "as an Internet news feed" and names no format. Check the hub's /fah and /alert-hubs pages and each country's own feed before relying on this. Note: receiving WebSub pushes requires a publicly reachable HTTPS callback URL (which conflicts with keeping the home Mac private; a free Cloudflare Worker could receive pushes or poll the aggregated Atom feed instead).

---

## F. Design sketch (no code)

### 1. Trust map format and rough size
- **Structure:** One compact, versioned JSON (or gzipped JSON) manifest published nightly to GitHub Pages, e.g., `trust-map-v1.json`, keyed by coarse region ID (for example, Köppen climate zone intersected with a 2 deg x 2 deg grid cell, roughly 220 km x 220 km or 137 mi x 137 mi at the equator, or H3 resolution 3 hexagons with ~12,000 km^2 / ~4,600 sq mi area).
- **Payload per region:**
  - Region metadata: `id`, `station_count`, `as_of`, `median_station_dist_km`.
  - For leads `1` to `7` and variables `tmax`, `tmin`, `precip`:
    - Per model (9 models): `weight` (rounded to 3 decimals) and `habit_fix` (rounded to 2 decimals, in deg C; omitted or 0 if unverified/not transferable).
    - Region-level Certainty inputs: `consensus_mae` (deg C) and `spread_ref` (deg C).
- **Rough size estimate (showing arithmetic):**
  - 9 models x 2 numbers (`weight`, `habit_fix`) x 2 temperature variables x 7 leads = 252 floats, plus 9 x 7 = 63 precip weights, plus 14 pairs of `consensus_mae`/`spread_ref` = ~343 numbers per region.
  - At ~8 bytes/number in compact JSON (~2.7 KB uncompressed per region):
    - **500 populated land regions:** ~1.35 MB uncompressed, **~250 to 350 KB gzipped** (easily fits GitHub Pages' 1 GB site cap and 100 GB/month soft transfer cap; at 100,000 daily users downloading 300 KB once a day, transfer would be ~900 GB/month, so per-region sharded files like `trust/<region_id>.json` of ~3 KB raw / ~0.8 KB gzipped are much better: 100,000 daily users x 1 KB/day = ~3 GB/month).

### 2. How the phone picks a region
1. The phone knows its chosen coordinate `(lat, lon)` (from manual search or reduced-accuracy Core Location, per `docs/research/PLACES_SOURCES.md`).
2. Using a small bundled lookup (e.g., an H3 resolution-3 index or a 2 deg x 2 deg lat/lon grid formula with an elevation-band check), the phone maps `(lat, lon)` locally to a `region_id` without sending coordinates to GitHub Pages.
3. The phone fetches `trust/<region_id>.json` from GitHub Pages (cached 24 hours). If the region has too few active stations (e.g., `< 3` stations or nearest station `> 150 km / 93 mi` away), the phone falls back to a **plain equal-weight model average** with no habit fix and no Certainty rating (matching today's unverified-place behaviour in `backend/scripts/publish.py`).
4. The phone fetches the 9 deterministic models for `(lat, lon)` directly from Open-Meteo (one batched request or per-model requests) and applies the region's weights (and, only if backtest-approved, habit fixes) locally in Swift.

### 3. Which backend modules change
- `backend/wxc/consensus.py`: Keep `temperature_consensus`, `precip_consensus`, `temperature_stats`, `precip_stats`, and `apply_guardrails` unchanged for single-station math; add a regional pooling helper that aggregates station-level errors/MSEs (e.g., trimmed mean or median across stations in a region, separating **model weights** from **local habit fixes**, since local elevation/coastal bias rarely transfers cleanly).
- `backend/wxc/certainty.py`: Add a distance/transfer penalty (or widen `sigma` using out-of-sample cross-station MAE rather than on-station MAE) when computing Certainty for a region rather than a co-located station.
- `backend/wxc/score.py`: Generalise station ingestion beyond ECCC (`obs` adapter for NOAA GHCN-Daily / ISD) and allow forecast history to read from a local self-hosted Open-Meteo endpoint or local OM-file store instead of `previous-runs-api.open-meteo.com`. Add a regional aggregation pass that writes `regions/<region_id>/scores.json`.
- `backend/wxc/publish.py`: Add a trust-map publisher that emits `public/trust/index.json` and `public/trust/<region_id>.json` (with schema version, credits, and staleness timestamps), separate from the existing per-place `public/<place>.json` pipeline.

### 4. What Certainty means far from a station
- Today (`CLAUDE.md` and `backend/wxc/certainty.py`), Certainty is the calibrated probability that the day's high lands within **2 deg C (3.6 deg F)** of our forecast, computed from the consensus's own recent 60-day MAE at that exact station (`sigma = 1.25 * mae * (spread / spread_ref)^0.25`).
- **Far from a station**, a regional `mae` measured at stations understates true error at an unmeasured point (because of elevation differences, coastal vs inland microclimates, and cold-air pooling).
- Therefore, in world mode:
  - **Do not** show an on-station Certainty % far from a station.
  - Either **hide Certainty** (label as `Unverified` / plain average, as done today for unverified places) beyond a tested distance/elevation threshold (e.g., `> 50 km / 31 mi` or `> 300 m / 984 ft` elevation difference from the region's stations), **or** calibrate a separate **Regional Certainty** using held-out leave-one-station-out error (`mae_out_of_sample`) so the percentage remains honest on average, and label it clearly as regional rather than local.

---

## G. Backtest plan (design only; not run)

### 1. Regions to test (4 contrasting climate and terrain regimes)
Select 10 to 20 active GHCN-Daily stations per region (each with >= 1 year of `TMAX`/`TMIN` data), holding out 30% of stations per region (or running leave-one-station-out cross-validation) to measure true off-station transfer:
1. **Coastal mountain (Pacific Northwest, US/Canada, e.g., BC/WA/OR):** Hardest terrain and marine-layer regime; directly comparable to Kitimat/Terrace.
2. **Flat continental interior (US Great Plains or Canadian Prairies):** Best-case regime where regional model skill should transfer smoothly across 100+ km (62+ mi).
3. **Dense temperate maritime/mixed (Western Europe, e.g., France/Germany/UK):** Tests whether regional models (ICON, UKMO, Meteo-France) gain real weight over global models.
4. **Subtropical or arid highland (e.g., US Southwest or Japan):** Tests high diurnal range, monsoon/convective regimes, and JMA/GFS/ECMWF balance.

### 2. Metric (matching `backend/scripts/backtest.py`)
- Primary metric: **Mean Absolute Error (MAE) in deg C (and deg F)** on **daily high temperature (`tmax`) for leads 1 to 7** on held-out stations, evaluated over at least 10 months after a 60-day warmup window (same causal shift `lead + 1` as `backend/wxc/consensus.py`).
- Secondary metrics: `tmin` MAE (leads 1 to 7), Certainty calibration (predicted % vs actual hit rate within 2 deg C / 3.6 deg F, plus Brier score), and separate ablation of **(a) regional weights only (no habit fix)** vs **(b) regional weights + regional habit fix**.

### 3. Pass bar versus a plain model average
To ship world mode (and stay consistent with the no-station study in `docs/handoff/37-40-no-station.md`):
- **Primary bar:** Regional trust map must beat the **plain equal-weight 9-model average** on held-out stations in **at least 3 of the 4 regions** on average lead 1 to 7 `tmax` MAE, with a mean improvement of at least **0.05 deg C (0.09 deg F)** across regions and **no region worse by more than 0.02 deg C (0.04 deg F)** on any lead 1 to 7.
- **Habit-fix gate:** Apply regional `habit_fix` only if variant (b) beats variant (a) (weights only) on held-out stations; otherwise publish **weights only** (zero habit fix) in the trust map.
- **Certainty gate:** Held-out Regional Certainty must be within **5 percentage points** of observed within-2 deg C (3.6 deg F) hit rate overall, and never systematically overconfident (predicted > observed by more than 3 points).

---

## Open questions for the owner

1. **Always-on home Mac appetite:** Are you willing to run Docker (Open-Meteo S3-backed cache) and a nightly scorer on an always-on home Mac, knowing that if the Mac is offline for > 24 hours the trust map ages (though phones can still fetch live forecasts from Open-Meteo)?
2. **Weights-only vs habit-fix scope:** Given that the no-station study (`docs/handoff/37-40-no-station.md`) found local calibration worth 0.16 °C (0.29 °F) on highs and 0.61 °C (1.09 °F) on lows but suggested only a half-strength correction when borrowed from neighbours, would a **weights-only** global trust map (letting each region down-weight weak models without shifting temperatures) be worth building if it passes the backtest?
3. **Commercial path:** If the app ever adds a paid tier or tip-plus-feature model, are you prepared to pay for an Open-Meteo commercial plan (€29 to €99 a month as read 28 Nov 2026; recheck) and run a server-side proxy, or should world mode stay strictly non-commercial?
4. **Alerts outside Canada/US:** Because WMO Alert Hub feeds carry per-country NMHS licences, do you want world mode to start with **Canada (ECCC) + US (NWS)** only and add other countries only after checking each country's licence?
5. **Privacy trade-off:** Direct phone-to-Open-Meteo calls disclose the user's selected coordinates and IP to Open-Meteo (which logs free troubleshooting coordinates for up to 90 days per `docs/research/PLACES_SOURCES.md`). Is that acceptable for off-list world mode points if disclosed clearly in Settings and App Store privacy labels?
