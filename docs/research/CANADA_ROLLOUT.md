# Canada Rollout Plan: BC First, Then All of Canada

**Answer first:** Cedar Sky can cover every place in BC and then all of Canada at $0 hosting cost while staying more accurate than every individual model and the plain model average by making the always-on Mac the nightly archive and scoring engine, publishing static station forecasts and regional weight tables to GitHub Pages (moving to Cloudflare R2 if traffic nears 100 GB/month), and keeping unverified or station-less places on an honest plain consensus until held-out tests pass.

Start Canada-wide ECCC archiving on **21 Dec 2026** before September 2026 runs expire from the 91-day rolling Open-Meteo window. Stage A (every BC place with an approved station) can launch as early as **22 Feb 2027** once BC lows pass the 75% station bar; full 4-season accuracy claims across Canada become possible after **20 Nov 2027** (one full warmed-up year of model runs and HRDPA rain truth).

## Rollout Summary

| Stage | Earliest launch date | Gate | Main risk |
|---|---|---|---|
| **A. BC station places** | 22 Feb 2027 | `GATE_A_BC_STATIONS`: beats every single model and plain average on ~45 held-out BC ECCC stations (highs and lows >= 75% of stations, inland lows >= 70%, wet/dry, rain amount, Certainty) plus 30-day live shadow | Inland cold-night lows still fail the 75% station bar (BCWIDE1 scored 74.7% overall, 67.6% inland) |
| **B. Any BC point (no station)** | 5 Apr 2027 | `GATE_B_BC_NO_STATION`: leave-one-station-out transfer beats every single model and plain average by distance/elevation band, plus HRDPA wet/dry (90+ days) and GOES-18 sky checked on 33 BC observer stations | Borrowed habit fixes already failed for lows at every distance; weights-only gain may be small in mountain terrain |
| **C. Canada ECCC station places** | 14 Jun 2027 | `GATE_C_CANADA_STATIONS`: beats every single model and plain average across 6 Canadian macro-regions (30% held-out stations per region, >= 150 days replay) plus 30-day live shadow and licence/policy checks | Non-BC regimes (Prairie/Arctic cold inversions, Maritime storms) fail lows or rain; Open-Meteo model upstream licences or ECCC AMQP migration slip |
| **D. Any point in Canada** | 7 Sep 2027 | `GATE_D_CANADA_NO_STATION`: nationwide leave-one-station-out transfer, HRDPA/RDPA rain, GOES-18 (West) + GOES-19 (East) sky, and Regional Certainty calibration per macro-region | Direct phone calls hit Open-Meteo free-tier IP/app limits; sparse northern stations and high satellite viewing angles above 60 N leave large areas unverified |

*Seasonal scope:* Launches before **20 Nov 2027** carry explicit seasonal labels (for example, "Tested on autumn and winter weather"). Year-round four-season claims unlock only after a full 365-day warmed-up re-verification passes in late November 2027.

## 1. Stages and What "Done" Means

All four stages keep GitHub Actions running the core flagship places (currently 12 places in `config/places.json`) so a short outage on the always-on Mac never takes flagship forecasts offline. Heavy raw archives never enter Git's `data` branch.

### Stage A: Every BC Place With an Approved Station
- **Scope:** All openly licensed BC ECCC daily climate stations (currently 92 stations with temperature in `docs/research/BC_STATIONS.md`), with validated BC Ministry of Environment air stations (79 saved) added only after passing a co-location check against nearby ECCC stations. High-elevation BC automated snow stations (162 saved) stay separate from town scoring.
- **Where computed:**
  - **Always-on Mac:** Nightly scoring (30-day habit fix, 60-day inverse-MSE weights, `rain_trim`, coastal/inland cold-low rules, Certainty) and run-triggered forecast JSON generation via local Open-Meteo (`127.0.0.1:8080`, 0 public API calls).
  - **GitHub Actions:** Deploys the static site to GitHub Pages, runs warning pushes, and keeps the ~12 flagship places refreshed directly.
  - **Phone / Web:** Reads static `public/places/<id>.json` from Pages (0 Open-Meteo calls, 0 ECCC calls). Falls back to the on-demand Stage B engine plus the last published station weights if a file is stale (> 6 hours).
- **Truth:** ECCC `climate-daily` (high, low, total precipitation) and ECCC `swob-realtime` (hourly observations for "Right now" and hourly scoring). BC air stations enter truth only where validated against nearby ECCC stations.
- **How weights are learned:** Per station, per lead day (1 to 14), per variable using the locked algorithm (30-day habit fix, 60-day inverse-MSE weights, 2% floor, 35% cap, `rain_trim` v2, VALLEY1 coastal rule, and the Stage A inland cold-low safeguard).
- **Published and how:** One static JSON per BC station place (`public/places/<id>.json`, ~22.6 KB uncompressed each, ~2.1 to 3.5 MB total), compact per-station weights (`public/scores/<id>.json`), `public/stations/bc.json` (ECCC SWOB station catalogue), and one hourly BC SWOB observation snapshot (`public/obs/bc-now.json`) deployed to GitHub Pages.
- **Done means:** `GATE_A_BC_STATIONS` passes on untouched held-out BC stations; 30-day live shadow passes; Datamart directory listings are replaced (to-do #54); all ~92 ECCC BC station places are live in iOS, macOS, and web with schema and parity tests green.

### Stage B: Any Point in BC With No Station
- **Scope:** Any searched or followed coordinate in BC that is not an approved Stage A station place.
- **Where computed:**
  - **Always-on Mac:** Nightly computation of BC regional weight tables (`public/trust/bc-v1.json`) from the BC station network, HRDPA wet/dry scoring, and GOES-18 sky scoring.
  - **GitHub Actions:** Deploys updated trust tables and station lists to Pages.
  - **Phone / Web:** Builds the full forecast on demand using the `docs/research/BC_WIDE_STAGE1.md` engine (one Open-Meteo call of 7.2 weighted units across 7 variables x 9 models + 9 free `meta.json` reads), applies `public/trust/bc-v1.json` locally where proven, and reads "Right now" from `public/obs/bc-now.json` (showing the nearest ECCC station name and distance; hourly nudge applied only within 10 km / 6.2 mi).
- **Truth:** Leave-one-station-out (LOSO) at held-out BC stations for temperature and gauge rain; archived HRDPA 2.5 km (1.6 mi) high-confidence cells for wet/dry and rain amount at station-less points; GOES-18 ABI Clear Sky Mask (within 10 km / 6.2 mi, validated against BC's 33 ECCC observer stations) for sky.
- **How weights are learned:** Regional partial pooling by terrain/climate class (coast, coastal valley, interior plateau, mountain) and elevation band. Per BCWIDE1 (20 Dec 2026), **do not borrow station habit fixes for lows at any distance**, and borrow high habit fixes **only within 10 km (6.2 mi)** unless a new terrain/elevation model passes LOSO. Publish **weights-only** where weights beat plain average; otherwise keep equal weights.
- **Published and how:** `public/trust/bc-v1.json` (< 50 KB), `public/stations/bc.json`, `public/obs/bc-now.json`, and BC public forecast region alert mapping on GitHub Pages.
- **Done means:** Swift, web, and Python parity fixtures match across all `BC_WIDE_STAGE1` pieces; `GATE_B_BC_NO_STATION` passes; any BC point outside validated bands clearly displays plain consensus with "Local track record unavailable" and no Certainty ring.

### Stage C: Every Canadian Place With an ECCC Station
- **Scope:** Every active, openly licensed ECCC daily climate station across all 10 provinces and 3 territories (estimated 1,000 to 1,500 active stations; exact count to verify in Job 1). Validated provincial stations are optional additions after ECCC coverage is live.
- **Where computed:**
  - **Always-on Mac:** Nightly archiving and scoring of all Canadian ECCC stations via local Open-Meteo (`127.0.0.1:8080`, 0 public API calls), plus run-triggered static forecast builds (parallelized across 4 local workers when models update) and a nationwide hourly SWOB snapshot.
  - **GitHub Actions:** Deploys published bundles to GitHub Pages (or Cloudflare R2 if traffic approaches 100 GB/month), dispatches nationwide warning pushes, and keeps the ~12 flagship places refreshed as hot backup.
  - **Phone / Web:** Reads static `public/places/<id>.json` (or applies `public/scores/<id>.json` on demand as fallback if a place is > 6 hours stale).
- **Truth:** ECCC `climate-daily` (daily high, low, precipitation; climate-day UTC boundary verified across all 6 Canadian time zones before scoring) and ECCC `swob-realtime` (MSC provider only).
- **How weights are learned:** Same per-station, per-lead, per-variable algorithm as Stage A, with region-specific cold-low or rain rules enabled only in macro-regions where they pass pre-registered held-out tests.
- **Published and how:** Static place JSONs (~23 to 34 MB uncompressed for 1,000 to 1,500 stations), compact `public/scores/<id>.json` (~4 to 6 MB), `public/stations/ca.json`, `public/obs/ca-now.json`, and a bundled or static Canadian place search index on GitHub Pages (or Cloudflare R2).
- **Done means:** `GATE_C_CANADA_STATIONS` passes per macro-region (regions failing a metric stay on safe fallback); 30-day nationwide live shadow passes; upstream licences and hosting limits are signed off; all passing Canadian ECCC stations are live in the apps and web.

### Stage D: Any Point in Canada
- **Scope:** Any coordinate in Canada, with or without a nearby station.
- **Where computed:**
  - **Always-on Mac:** Nightly scoring across all Canadian ECCC stations, HRDPA/RDPA precipitation analyses, and GOES-18 (West) + GOES-19 (East) sky truth; builds sharded regional trust maps (`public/trust/ca/<region>.json`).
  - **GitHub Actions:** Deploys trust shards and nationwide station/observation snapshots to Pages or R2.
  - **Phone / Web:** Maps `(lat, lon)` locally to a `region_id` (no coordinates sent to GitHub Pages), downloads `public/trust/ca/<region>.json` (~3 KB raw, ~0.8 KB gzipped, cached 24 hours), pulls live 9-model forecasts on demand (or from a precomputed/cached grid via Engine D in `docs/research/PLACES_SCALING.md` if public Open-Meteo free-tier limits are approached), and shows nearest ECCC SWOB station from `public/obs/ca-now.json`.
- **Truth:** LOSO at held-out Canadian ECCC stations across all 6 macro-regions; HRDPA 2.5 km (1.6 mi) across its domain plus RDPA 10 km (6.2 mi) north of HRDPA's boundary (northern limit to verify); GOES-18 (west) and GOES-19 (east) for sky up to ~60 N (geostationary quality degrades above 70 deg viewing zenith angle).
- **How weights are learned:** Same regional partial-pooling weights-only (or proven transfer) approach as Stage B, fitted independently per Canadian climate/terrain region; Regional Certainty calibrated from LOSO out-of-sample error only where it passes the calibration gate.
- **Published and how:** Sharded `public/trust/ca/index.json` and `public/trust/ca/<region>.json` (< 5 MB total), `public/stations/ca.json`, `public/obs/ca-now.json`, and nationwide ECCC public forecast region alert mapping.
- **Done means:** `GATE_D_CANADA_NO_STATION` passes per macro-region; unverified zones (such as high Arctic points far from stations and above satellite limits) clearly show plain consensus with "Local track record unavailable"; live 30-day summer shadow passes.

## 2. Role of the Always-on Mac Per Stage

**Measured baselines (20 Dec 2026):**
- Self-hosted Open-Meteo server on `127.0.0.1:8080` (remote-data mode from AWS S3, 20 GB cache, 0 public API calls, ~91-day rolling `run=` replay). Free disk: **1.3 TB of 1.8 TB**.
- Model-run archive rate: **234 MB / (345 points x 91 days x 9 models)** = **2.72 MB per point per year** (`234 / 345 * 365 / 91`).
- Replay wall-clock rate (sequential, batches of 35): **5.5 min per day of runs for ~90 stations** = **0.0611 min (3.67 s) per point-day**.
- HRDPA rain analysis: **1.4 GB per ~5 weeks (35 days)** = **14.6 GB/year** (covers the 2.5 km / 1.6 mi HRDPS domain across most of populated Canada; northern cutoff to verify).

### Daily Downloads, Disk Per Year, and Wall-Clock Time

| Stage | Points archived | Saved daily on the always-on Mac | Model runs disk / yr | Total disk / yr (incl. 14.6 GB HRDPA + obs/sky) | Replay time / day (linear scale) | Total Mac time / day (incl. scoring, HRDPA, sky, publish) |
|---|---|---|---:|---:|---:|---:|
| **A. BC stations** | 345 BC points | 333 BC stations, 345-point 00 UTC runs, HRDPA (2x/day), BC SWOB hourly | 0.94 GB | ~16 GB | ~21 min | ~45 to 65 min |
| **B. Any BC point** | 545 (345 + 200 grid check pts) | Stage A + 200 BC validation pts + GOES-18 daylit summaries | 1.48 GB | ~17 GB | ~33 min | ~55 to 75 min |
| **C. Canada ECCC** | 1,000 to 1,500 (to verify) | All Canadian ECCC daily + SWOB obs, 00 UTC runs, HRDPA (2x/day), live run-triggered builds | 2.72 to 4.08 GB | ~19 to 21 GB | ~61 to 92 min (91-day backfill: 3.9 to 5.8 days sequential) | ~2.5 to 3.5 hours (with 4 local workers for live builds) |
| **D. Any Canada point** | 2,000 to 2,500 (incl. validation / provincial) | Stage C + 500 validation pts + GOES-18 & GOES-19 summaries + RDPA north | 5.44 to 6.80 GB | ~21 to 24 GB | ~122 to 153 min | ~3.5 to 5.0 hours |

*Scaling notes:*
- **Disk headroom:** Even at Stage D (~24 GB/yr) plus the 20 GB Open-Meteo cache (or an expanded 100 GB cache), 1.3 TB free covers **over 50 years** of continuous archive. (If CaLDAS 2.5 km / 1.6 mi is added later for snow/feel, measure its cropped daily size before turning it on.)
- **CPU/time headroom:** Linear scaling is conservative. Nearby points share Open-Meteo S3 spatial chunks inside the local cache, and running 2 to 4 concurrent local workers cuts wall-clock time further. Even strictly linear, Stage D stays under ~5 hours/day.

### What Happens If the Always-on Mac Is Down (Fallback Route)
Per `CLAUDE.md` and `docs/HOSTING.md`, no outage should break users' forecasts silently:
1. **Hours 0 to 6:** Core flagship places (~12 places) stay 100% live via GitHub Actions. Bulk station places (Stages A & C) keep serving their latest static JSON from Pages, showing "Updated X hours ago". Phone-built places (Stages B & D) keep working normally using direct Open-Meteo calls plus the last published trust tables (60-day weights change negligibly over a few days).
2. **After 6 hours without fresh data:**
   - Published bulk station JSONs cross `stale_after_hours = 6` (`stale: true`). The app displays the stale banner and automatically switches affected bulk station places to the Stage B phone engine (one Open-Meteo call + the last published station weights from Pages) so the user still gets fresh temperatures and rain.
   - **Secondary backup host (`CLAUDE.md`):** A free-tier Google Cloud VM (or manual fallback workflow) takes over the lightweight observation/alert and flagship refresh path if the outage is prolonged. (Never attach the always-on Mac as a GitHub self-hosted runner on a public repo, per `docs/MAC_MINI.md`.)
3. **Recovery after outage (zero archive loss):** ECCC keeps HRDPA and SWOB for 30 days and `climate-daily` indefinitely; Open-Meteo's public AWS bucket keeps ~91 days of past runs. Any outage under ~3 weeks catches up automatically when the always-on Mac returns.

## 3. Station Lists to Add for Canada

Every count and licence read inside this repo is cited directly. Every number or licence not verified in this repo is marked **to verify** with the exact URL to check before coding.

### National ECCC Sources (Primary Truth)

| Source | Role | Active stations | Licence | Verification status / URL |
|---|---|---|---|---|
| **ECCC `climate-daily` (BC)** | Daily high, low, precip truth (Stage A) | 92 with temperature (`docs/research/BC_STATIONS.md`) | ECCC Data Server End-use Licence / OGL-Canada | Verified in repo (19 Dec 2026); `https://eccc-msc.github.io/open-data/licence/readme_en/` |
| **ECCC `climate-daily` (Canada-wide)** | Daily high, low, precip truth (Stage C) | **To verify** (planning estimate: 1,000 to 1,500 active across 10 provinces + 3 territories) | ECCC Data Server End-use Licence / OGL-Canada (**to verify** dataset metadata) | **To verify** count and active filter: `https://api.weather.gc.ca/collections/climate-stations/items?f=json&limit=10000` and `https://api.weather.gc.ca/collections/climate-daily` |
| **ECCC `swob-stations` / `swob-realtime` (Canada-wide)** | Hourly obs & "Right now" (Stages A to D) | 938 total listed across all providers (`docs/research/BC_WIDE_STAGE1.md`); **MSC-only (ECCC) count per province to verify** | ECCC Data Server End-use Licence for `data_provider = MSC` only; partner feeds are "All rights reserved" (exclude) | **To verify** MSC-only count and `msc_id` to climate ID match: `https://api.weather.gc.ca/collections/swob-stations/items?f=json&limit=2000` |
| **ECCC `climate-hourly` (sky observers)** | Ground truth to validate GOES-18 & GOES-19 sky | 138 BC stations, 33 with sky/weather terms (`docs/research/BC_TRUTH_SOURCES.md`); **non-BC Canada count to verify** | OGL-Canada (NAV CANADA staffed airport rows kept in git-ignored cache, scores only published) | **To verify** non-BC count: `https://api.weather.gc.ca/collections/climate-hourly` and `https://open.canada.ca/data/en/dataset/df2e6e1a-6057-4c4d-a509-94aa57705a8c` |

### Provincial Networks (Secondary / Optional Expansion)

**Hard rule:** Never pull provincial stations via ECCC's `swob-partner-stations` feed (its Datamart attribution reads "All rights reserved", per `docs/research/BC_TRUTH_SOURCES.md`). Pull only from each province's own openly licensed portal, keep unverified hourly-derived dailies separate until validated against co-located ECCC stations, and keep excluded networks out (NAV CANADA, BC Wildfire, BC highways/MoTI, private utilities).

| Province / Network | Active stations | Licence | Verification URL |
|---|---|---|---|
| **BC Ministry of Environment (Air Quality & Met)** | 79 with temperature (verified 19 Dec 2026, `BC_STATIONS.md`) | Open Government Licence - BC | `https://catalogue.data.gov.bc.ca/dataset/air-quality-and-climate-monitoring-unverified-hourly-air-quality-and-meteorological-data` |
| **BC Automated Snow Weather Stations (ASWS)** | 162 with temperature (verified 19 Dec 2026, `BC_STATIONS.md`; mountain-only) | Open Government Licence - BC | `https://catalogue.data.gov.bc.ca/dataset/current-season-automated-snow-weather-station-data` |
| **Alberta (ACIS / Alberta Agriculture & Irrigation)** | **To verify** | **To verify** (check Open Government Licence - Alberta) | `https://acis.alberta.ca/` and `https://open.alberta.ca/licence` |
| **Saskatchewan (Provincial air/environmental monitoring)** | **To verify** | **To verify** (check Open Government Licence - Saskatchewan) | `https://www.saskatchewan.ca/business/environmental-protection-and-sustainability/air-quality` |
| **Manitoba (AgWeather Manitoba)** | **To verify** | **To verify** (check Manitoba Open Data terms) | `https://www.gov.mb.ca/agriculture/weather/manitoba-ag-weather.html` and `https://geoportal.gov.mb.ca/` |
| **Ontario (Air Quality Ontario / provincial met)** | **To verify** | **To verify** (check Open Government Licence - Ontario) | `https://www.airqualityontario.com/` and `https://www.ontario.ca/page/open-government-licence-ontario` |
| **Quebec (MELCCFP climate & air networks via Données Québec)** | **To verify** | **To verify** (check CC BY 4.0 / Données Québec licence per dataset) | `https://www.donneesquebec.ca/` and `https://www.environnement.gouv.qc.ca/climat/surveillance/` |
| **Atlantic Canada (NS, NB, PE, NL open portals)** | **To verify** | **To verify** (check each province's open data portal; exclude restricted highway RWIS) | `https://data.novascotia.ca/`, `https://www.snb.ca/geonb1/`, `https://data.princeedwardisland.ca/`, `https://opendata.gov.nl.ca/` |
| **Territories (YT, NT, NU)** | **To verify** (rely on ECCC `climate-daily` & `swob-realtime` first) | **To verify** | `https://open.yukon.ca/` (plus ECCC URLs above) |

## 4. Pre-Registered Accuracy Gates

Every gate below is fixed before its test runs, matching the pre-registration pattern in `docs/ALGORITHM.md`. All comparisons use strict causal walk-forward windows (ending `lead + 1` days before target), paired on identical dates and leads, with **1,000-draw week-block bootstrap 95% confidence intervals (seed 0)**. Thin rule: any station, region, or bin with fewer than 60 test days is labelled thin and not counted as a pass.

### Common Baselines and Metrics (Leads 1 to 5 Primary; Leads 6 to 14 Reported)
- **Baselines:** (1) Every single deterministic model in `config/sources.json` `deterministic_pool` (all 9 models, each compared on its own available days); (2) the **plain equal-weight average** of available pool models (no weights, no habit fix).
- **Highs & lows:** Mean Absolute Error (MAE) in °C (°F) and hit rate within 2 °C (3.6 °F); plus freezing-night low MAE (truth <= 0 °C / 32 °F).
- **Wet or dry (>= 1.0 mm / 0.04 in):** Brier score (lower is better) and wet/dry hit rate at 50% chance.
- **Rain amount:** MAE in mm (in) on all days and wet days, forecast/gauge ratio, and heavy-day (>= 15 mm / 0.59 in) MAE guardrail.
- **Certainty (where published):** Mean predicted Certainty vs observed within-2 °C (3.6 °F) hit rate, overall and in every 10-point bin with >= 100 test days.

### Gate A (`GATE_A_BC_STATIONS`): Before Stage A Goes Live
- **Split:** Stratified 50/50 split of active BC ECCC stations (~92 stations total): ~45 dev stations (including Kitimat and the 4 VALLEY1 test valleys) used to design the inland cold-low fix; **~45 untouched held-out BC ECCC stations** scored once. Plus a **30-day live shadow check** on published files.
- **Pass bars (held-out stations, leads 1 to 5 pooled):**
  1. **Highs:** Beats every single model on pooled MAE; beats plain average on pooled MAE with 95% bootstrap interval entirely below 0 (gain >= 0.05 °C / 0.09 °F); beats plain average at **>= 75%** of held-out stations; no station worse than plain by > 0.15 °C (0.27 °F).
  2. **Lows:** Beats every single model on pooled MAE; beats plain average on pooled MAE with 95% bootstrap interval entirely below 0; beats plain average at **>= 75%** of held-out stations overall AND **>= 70%** of held-out inland stations; freezing-night MAE does not worsen on coastal or inland valleys.
  3. **Wet or dry:** Pooled Brier <= plain average and <= every single model (within 0.002 tie tolerance); better or tied at >= 70% of held-out stations.
  4. **Rain amount:** Pooled MAE lower than plain average and lower than at least 8 of 9 single models; heavy-day (>= 15 mm / 0.59 in) MAE worsens by <= 2%; forecast/gauge ratio closer to 1.00 than plain.
  5. **Certainty:** Overall observed hit rate within 3 percentage points of predicted (never overconfident by > 3 points), and within 5 points in every 10-point bin with >= 100 station-days.
- **Non-ECCC BC stations (air/snow):** Any BC air station added later must also match co-located ECCC stations within 0.5 °C (0.9 °F) MAE on overlapping days before entering live scoring.

### Gate B (`GATE_B_BC_NO_STATION`): Before Stage B Ships Weighted Forecasts or Certainty
- **How station-less places are judged:**
  1. **Leave-one-station-out (LOSO)** across the held-out BC stations: hide the target station completely and score its forecast built from the remaining stations' regional table, grouped by distance to nearest station (`<= 10 km / 6.2 mi`, `10 to 50 km / 6.2 to 31 mi`, `> 50 km / 31 mi`) and elevation gap (`<= 200 m / 656 ft`, `> 200 m / 656 ft`).
  2. **HRDPA 2.5 km (1.6 mi) rain truth:** Score wet/dry and rain amount at 200 stratified non-station BC points (coast, valley, plateau, mountain) using high-confidence HRDPA 24 h (06 UTC) cells (minimum 90 days archived, cross-checked against held-out gauges).
  3. **GOES-18 sky truth:** First validate GOES-18 ACM (10 km / 6.2 mi radius, parallax and snow-mask checks) against BC's 33 ECCC observer stations (must pass at >= 3 coastal and >= 3 interior stations against "always cloudy"); then score sky words at the 200 non-station BC points.
- **Pass bars (leads 1 to 5):**
  1. **Highs & lows (LOSO):** Regional weighted consensus beats every single model on pooled MAE and beats plain average (95% bootstrap interval below 0) in every distance/elevation band where weights are switched on; no band worse than plain by > 0.02 °C (0.04 °F). Habit fixes stay off for lows at all distances and for highs beyond 10 km (6.2 mi) unless a new transfer rule beats weights-only on LOSO.
  2. **Wet or dry & rain amount (LOSO + HRDPA):** Pooled Brier <= plain average and <= every single model; rain MAE <= plain average (borrowed `rain_trim` stays off unless LOSO + HRDPA both improve without worsening heavy rain by > 2%).
  3. **Sky (GOES-18):** Matches or beats every single model on 3-class and 4-word accuracy; "Cloudy with sunny breaks" right >= 75% when shown (otherwise omit `sky_breaks` at unlisted points).
  4. **Regional Certainty (gated separately):** Shown only if LOSO calibration is within 3 percentage points overall (not overconfident by > 3 points) and within 5 points in every >= 100-day bin.

### Gate C (`GATE_C_CANADA_STATIONS`): Before Stage C Goes Live
- **Split:** Stratified across 6 Canadian macro-regions (**BC/Yukon**, **Prairies**, **Ontario**, **Quebec**, **Atlantic**, **North**), holding out **30% of active ECCC stations per region** (>= 25 held-out stations per major region; territories reported separately if fewer exist). Minimum 150 days of replay per station (60-day warmup + 90 scored days), plus a **30-day live shadow** on a stratified sample of >= 30 stations.
- **Pass bars:** Identical to Gate A, required **both Canada-wide AND independently inside each macro-region** with >= 25 held-out stations. If one macro-region fails a variable (for example, Prairie winter lows), that macro-region does not ship the failing adjustment and instead uses safe weights-only or plain average for that variable until a regional fix passes a new pre-registered test.

### Gate D (`GATE_D_CANADA_NO_STATION`): Before Stage D Goes Live
- **How judged:** Same three pillars as Gate B extended nationwide: (1) LOSO on the 30% held-out ECCC stations in all 6 macro-regions; (2) HRDPA 2.5 km (1.6 mi) inside the HRDPS domain plus RDPA 10 km (6.2 mi) north of it at 500 stratified non-station points; (3) GOES-18 (West) + GOES-19 (East) sky up to ~60 N, validated against ECCC sky observers in each macro-region.
- **Pass bars:** Identical to Gate B, judged per macro-region and distance/elevation band. Above ~60 N (where geostationary viewing zenith angle exceeds 70 deg) sky stays unverified.

### What the App May Honestly Claim When a Place Does Not Pass
- **Passed station place (Stages A & C):** Shows "Station-checked against [Station Name]", per-source weights, Certainty ring, and a Tested card scoped strictly to the tested period and variables.
- **Passed station-less place (Stages B & D, inside a passed band):** Shows "Regional weights (nearest station X km / Y mi away)" rather than "Station-checked". Shows Regional Certainty only if LOSO calibration passed, clearly labelled as a regional estimate; never claims local habit-fix accuracy.
- **Unpassed, thin-data, or sparse-region place:** Serves the **plain equal-weight consensus** with `consensus_only: true`, no habit fix, no Certainty ring, and no Tested card, labelled **"Local track record unavailable"**. An `i` button (never an explainer sentence under the title) explains that models are weighted equally because no local record is verified there yet.

## 5. Seasons and Honest Launch Claims

**What our data covers on 20 Dec 2026:**
- **Kitimat only:** 10-month single-station pilot backtest (1 Jan to 30 Oct 2026) plus 14-day live comparison (4 to 17 Dec 2026, where 1 day is ~7 percentage points).
- **BC-wide (345 points):** Replay archive starts **18 Sep 2026** (autumn and early winter only). HRDPA starts **12 Nov 2026** (late autumn and early winter only).
- **Canada-wide (once Job 1 starts 21 Dec 2026):** Replay archive will start **~22 Sep 2026** (autumn and early winter only).

**Why missing seasons matter:**
- **Deep winter (Jan to Feb):** Arctic outflow, valley cold-air pools, rain/snow phase line, wind/snow gauge undercatch, and GOES snow-vs-cloud confusion.
- **Spring (Mar to May):** Rapid melt, wide daily swings, and shifting coastal cloud layers.
- **Summer (Jun to Aug):** Isolated convective thunderstorms (hardest for global models and gauge vs grid rain), heat waves, and wildfire smoke affecting highs and satellite sky masks.

**What can be claimed and when:**
- **Feb to Apr 2027 (Stages A & B):** Claim only what was verified: *"Tested on autumn and winter weather (Sep 2026 to Feb/Mar 2027) across [N] BC stations."* Make no year-round or summer claim.
- **Jun 2027 (Stage C):** *"Tested on autumn, winter, and spring weather (Sep 2026 to May 2027) across [N] Canadian stations."* Still exclude summer claims.
- **21 Sep 2027:** First 365 calendar days of BC and Canada model-run archive complete.
- **12 Nov 2027:** First 365 calendar days of HRDPA rain archive complete.
- **~20 Nov 2027 (Full-Year Claim Gate):** First **365 fully warmed-up scored days** (60-day causal warmup after 22 Sep 2026 plus 365 scored days) complete across all four seasons for BC and Canada. Re-run Gates A to D on the full 4-season year; only after they pass may Cedar Sky claim year-round accuracy across Canada.

## 6. Licences and Limits That Could Block a Public Launch

Check every item marked **to verify** at its source URL before a public App Store launch.

### Open-Meteo Terms (Free App With No Ads)
- **Public API (free tier):** Permits genuinely non-commercial apps with no ads, no subscriptions, and no paid tiers (voluntary donations allowed; read 10 Dec 2026 in `WORLD_MODE.md`). Free limits: 600/min, 5,000/h, 10,000/day, 300,000/month, applied **by IP address and application**, with no SLA.
  - **Blocker risk:** Direct phone calls in Stages B/D share carrier NAT IPs (~1,390 refreshes/day per shared IP at 7.2 weighted calls) and may face an app-wide cap. Any future paid feature immediately voids free-tier access and forces a commercial plan + server proxy (28 Nov 2026 read: €29/month Standard, €99/month Professional).
  - **To verify:** Current non-commercial definition, app-wide limit enforcement, and paid plan pricing at `https://open-meteo.com/en/terms` and `https://open-meteo.com/en/pricing`.
- **Self-hosted Open-Meteo (always-on Mac):** Code is **AGPLv3** (`https://github.com/open-meteo/open-meteo/blob/main/LICENSE`); AWS public bucket data is **CC BY 4.0** (`https://registry.opendata.aws/open-meteo/`). Running unmodified AGPLv3 internally so only our own batch scripts query `127.0.0.1:8080` and publish static JSONs keeps users off the server and uses 0 public API calls.
  - **To verify:** Confirm AWS public bucket redistribution/fair-use terms and attribution rules when redistributing weighted outputs at `https://open-meteo.com/en/licence` and `https://github.com/open-meteo/open-data`.
- **Upstream licence of each of the 9 pool models (`config/sources.json`):** Open-Meteo distributes under CC BY 4.0, but upstream provider notices must be confirmed before a public App Store launch:
  1. **ECMWF IFS & ECMWF AIFS:** **To verify** CC BY 4.0 and AIFS open-data terms at `https://www.ecmwf.int/en/forecasts/datasets/open-data` and `https://open-meteo.com/en/docs/ecmwf-api`.
  2. **NOAA GFS:** **To verify** US Public Domain terms at `https://open-meteo.com/en/docs/gfs-api` and `https://www.weather.gov/disclaimer`.
  3. **ECCC GEM (GDPS/RDPS/HRDPS):** ECCC End-use Licence (attribution required); **to verify** latest version at `https://eccc-msc.github.io/open-data/licence/readme_en/` and `https://open-meteo.com/en/docs/gem-api`.
  4. **DWD ICON:** **To verify** DWD Open Data / GeoNutzV attribution rules at `https://www.dwd.de/EN/service/copyright/copyright_node.html` and `https://open-meteo.com/en/docs/dwd-api`.
  5. **UK Met Office:** **To verify** UK OGL / Met Office Global 10 km (6.2 mi) redistribution terms at `https://open-meteo.com/en/docs/ukmo-api` and `https://www.metoffice.gov.uk/services/data/datapoint/terms-and-conditions`.
  6. **JMA:** **To verify** whether JMA upstream terms impose any non-commercial or attribution condition for a public app at `https://open-meteo.com/en/docs/jma-api` and `https://www.jma.go.jp/jma/en/copyright.html`.
  7. **CMA GRAPES:** **To verify** upstream redistribution terms at `https://open-meteo.com/en/docs/cma-api` (if any model restricts public-app redistribution, remove it from the published pool and re-run the gate).
  8. **Météo-France:** **To verify** Licence Ouverte v2.0 attribution terms at `https://open-meteo.com/en/docs/meteofrance-api` and `https://donneespubliques.meteofrance.fr/`.

### ECCC Licences, OGL-Canada, and Usage Limits
- **ECCC Data Server End-use Licence v2.1.1:** Allows lawful free or commercial use with attribution ("Data Source: Environment and Climate Change Canada"); warnings must be reproduced unaltered with no implied official status (`https://eccc-msc.github.io/open-data/licence/readme_en/`).
- **OGL-Canada (`climate-daily`, `climate-hourly`):** Verified for BC in repo (`https://open.canada.ca/en/open-government-licence-canada`); **to verify** NAV CANADA station filtering nationwide so no NAV CANADA raw rows enter Git or published files.
- **MSC Usage Policy blockers (`https://eccc-msc.github.io/open-data/usage-policy/readme_en/`):**
  - **No Datamart directory listings:** Hard launch blocker (to-do #54). Switch HRDPA and alert discovery to AMQPS on the always-on Mac and targeted GeoMet OGC queries (`https://eccc-msc.github.io/open-data/msc-datamart/amqp_en/`; **to verify** AMQPS broker URLs and limits).
  - **86,400 requests/day contact threshold:** Phones calling `swob-realtime` directly would hit 86,400/day at ~1,800 active phones (`BC_WIDE_STAGE1.md`). Solved by publishing one hourly `obs/ca-now.json` snapshot from the always-on Mac (a few GeoMet calls/hour total).

### GitHub Pages, Actions, and Cloudflare Limits at 1,000+ Places
- **Git repository size (1 GB ideal, 5 GB strong cap):** Keeping raw 1,000-station history off the `data` branch (stored only on the always-on Mac's SSD) avoids blowing past 5 GB. **To verify** current limits: `https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github`.
- **GitHub Pages (1 GB site cap, 100 GB/month soft bandwidth cap):** 1,500 static place files (~34 MB) plus scores, trust shards, and `/app/` (~25 MB) stay under ~60 MB (< 6% of site cap). Bandwidth fits up to ~100,000 daily users (~28 GB/month in `PLACES_SCALING.md`) and breaks past 100 GB/month at ~350,000+ daily users. **To verify** acceptable-use rules for serving JSON to a public mobile app: `https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits` and `https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages`.
- **Backup static host (Cloudflare R2):** If Pages bandwidth or acceptable use blocks public scale, R2 Standard offers 10 GB storage, 10M Class B reads/month, and free egress (**to verify** current free tier and rates at `https://developers.cloudflare.com/r2/pricing/`).
- **GitHub Actions (free on public repos, 6 h/job cap):** Bulk scoring and publishing run on the always-on Mac, leaving Actions with tiny deploy and flagship-backup jobs. **To verify** public-repo Actions limits: `https://docs.github.com/en/actions/reference/limits`.
- **Cloudflare Worker (alert polling):** Free tier gives 100,000 req/day and limited daily KV writes. Scaling to Canada requires 1 nationwide GeoMet `weather-alerts` query/min (1,440/day) instead of 1 per place, or AMQPS on the always-on Mac. **To verify** Worker and KV free limits: `https://developers.cloudflare.com/workers/platform/limits/` and `https://developers.cloudflare.com/kv/platform/limits/`.
- **NOAA GOES-18 / GOES-19:** Free anonymous AWS S3 access, attribution requested (`https://registry.opendata.aws/noaa-goes/`); **to verify** GOES-19 (`noaa-goes19`) bucket prefix, product start date, and East Canada viewing coverage.

## 7. Dated Timeline From 21 Dec 2026

Assumes **one builder job at a time** (Gemini or Codex), lead review between jobs, and real-time data accumulation.

### December 2026 to February 2027: Stage A (BC Stations) + Rescue Canada History
- **21 to 24 Dec 2026 (Job 1):** Build Canada-wide ECCC station catalogue (`climate-daily` + MSC `swob-stations`) and start the 91-day Canada replay backfill + daily saver on the always-on Mac. Rescues late-September 2026 runs before they expire. Unattended backfill runs **25 to 31 Dec 2026** (~4 to 6 days).
- **26 to 31 Dec 2026 (Job 2):** Pre-register and run `BCWIDE2` (wire VALLEY1 + test inland cold-low safeguard on dev BC stations, score once on ~45 untouched held-out BC ECCC stations against all 9 models and plain average).
- **2 to 8 Jan 2027 (Job 3):** Build the Stage A always-on Mac nightly scorer and static publisher for all ~92 BC ECCC stations (`places/`, `scores/`, `stations/bc.json`, hourly `obs/bc-now.json`) plus Pages deploy workflow and 6-hour staleness fallback.
- **9 to 16 Jan 2027 (Job 4):** Replace Datamart directory listings with AMQPS / GeoMet `weather-alerts` (to-do #54), map BC alert regions, and add BC station catalogue browsing to iOS, macOS, and web.
- **17 Jan to 15 Feb 2027 (30-day Stage A live shadow):** Live verification of all ~92 BC ECCC station places across core winter weather (while Stage B code builds in parallel).
- **22 Feb 2027: Earliest Stage A Launch** (autumn/winter claim).
  - *What could slip Stage A:* Inland BC lows fail `GATE_A_BC_STATIONS` again and need a second pre-registered rule (+2 to 3 weeks); AMQPS/alert-region mapping slips (+1 to 2 weeks).

### January to April 2027: Stage B (Any BC Point, No Station)
- **17 Jan to 14 Feb 2027 (Jobs 5 to 7, sequential during Stage A shadow):** Port `BC_WIDE_STAGE1.md` Pieces 1 to 11 to Swift and web with Python parity tests, wired to `obs/bc-now.json` for "Right now".
- **10 Feb 2027 (Data milestone):** HRDPA archive reaches **90 days** (from 12 Nov 2026).
- **15 to 28 Feb 2027 (Job 8):** Validate GOES-18 sky truth on BC's 33 ECCC observer stations and build the 200-point BC non-station HRDPA/GOES evaluation harness.
- **1 to 15 Mar 2027 (Job 9):** Pre-register and run `GATE_B_BC_NO_STATION` (LOSO across ~180 days of BC replay + ~120 days of HRDPA + GOES-18 sky); build `public/trust/bc-v1.json` publisher and integrate into app/web.
- **16 to 31 Mar 2027:** 14-day live parity and shadow check across unseen BC points + lead review.
- **5 Apr 2027: Earliest Stage B Launch** (autumn/winter/early-spring claim).
  - *What could slip Stage B:* Swift/web parity bugs across snow-line and missing-model edge cases (+1 to 2 weeks); GOES-18 snow false-cloud errors fail the 33-station interior check (+2 weeks); LOSO transfer fails to beat plain average in mountain bands (still launches on schedule, but honestly as plain consensus in those bands).

### April to June 2027: Stage C (Every Canadian Place With an ECCC Station)
- **1 to 12 Apr 2027 (Job 10):** Audit all Canadian ECCC stations (climate-day UTC boundaries across all 6 time zones, active completeness, NAV CANADA separation, nationwide ECCC alert-region mapping) and confirm upstream model licences (Section 6).
- **13 to 24 Apr 2027 (Job 11):** Pre-register and run `GATE_C_CANADA_STATIONS` across all 6 macro-regions (~200 days of Canada replay from late Sep 2026 to Apr 2027). If any region fails lows or rain, design and test a regional safeguard or gate that region to safe fallback.
- **25 Apr to 10 May 2027 (Job 12):** Scale the always-on Mac publisher (4 local workers, `places/`, `scores/`, `stations/ca.json`, `obs/ca-now.json`), switch to Cloudflare R2 if Pages limits require it, and ship Canadian station search in app and web.
- **11 May to 9 Jun 2027 (30-day Stage C live shadow):** Live verification across >= 30 stratified Canadian stations through spring weather + licence and hosting sign-off.
- **14 Jun 2027: Earliest Stage C Launch** (autumn/winter/spring claim).
  - *What could slip Stage C:* Prairie or Arctic cold-inversion lows fail the 75% station bar and need a dedicated rule (+3 to 4 weeks); upstream model licence check requires dropping a model and re-running gates (+1 to 2 weeks); Pages-to-R2 migration if needed (+1 to 2 weeks).

### June to November 2027: Stage D (Any Point in Canada) + Full-Year Verification
- **15 to 28 Jun 2027 (Job 13):** Add GOES-19 (East Canada) sky truth and RDPA 10 km (6.2 mi) northern rain truth; validate GOES-18/19 against ECCC observer stations across all southern/mid-latitude macro-regions.
- **29 Jun to 15 Jul 2027 (Job 14):** Pre-register and run `GATE_D_CANADA_NO_STATION` (~295 days of Canada replay, Sep 2026 to Jul 2027, including early summer).
- **16 to 31 Jul 2027 (Job 15):** Build sharded `public/trust/ca/<region>.json` publisher and nationwide point mode in iOS, macOS, and web (with honest fallback above ~60 N and in any unpassed band).
- **1 to 30 Aug 2027 (30-day Stage D summer shadow):** Live summer convective check across Canada + Open-Meteo capacity review.
- **7 Sep 2027: Earliest Stage D Launch** (nearly 12 months verified; full-year label waits until Nov 2027).
  - *What could slip Stage D:* GOES-19 archive/parallax issues in eastern Canada (+2 weeks); public Open-Meteo free-tier IP/app throttling forces building Engine D on-demand caching before opening nationwide point search (+3 to 4 weeks).
- **20 Nov 2027 (Full-Year Re-Verification Milestone):** Re-run Gates A to D on a full 365 warmed-up scored days (plus 365 days of HRDPA from 12 Nov 2026) to unlock honest year-round four-season accuracy claims.

## 8. First Three Jobs to Start

1. **Job 1 (`CA_ARCHIVE_1`, start 21 Dec 2026): Canada-wide ECCC station catalogue and daily replay saver on the always-on Mac.** Query GeoMet `climate-stations` / `climate-daily` for every active Canadian ECCC station reporting temperature or precipitation across all 10 provinces and 3 territories, plus `swob-stations` filtered strictly to `data_provider = MSC` (verifying `msc_id` to climate ID mapping and excluding NAV CANADA and all partner feeds). Write the verified station list and counts to `docs/research/CANADA_STATIONS.md` (resolving the "to verify" counts in Section 3), save daily observations to the always-on Mac's SSD, and run `replay_archive.py` oldest-first so late-September 2026 runs are rescued before the 91-day rolling window expires, followed by a daily scheduled job. Done when unit tests pass, the exact Canadian ECCC station counts and climate-day UTC boundaries are documented, disk and wall-clock time per day are measured on the always-on Mac, and the 91-day backfill is running cleanly.

2. **Job 2 (`BCWIDE2`, start 26 Dec 2026): Build VALLEY1 and fix BC-wide lows on held-out stations.** Pre-register `GATE_A_BC_STATIONS` in `docs/ALGORITHM.md` with a fixed 50/50 stratified split of BC's active ECCC stations (keeping ~45 stations untouched as the held-out set, and placing Kitimat and the 4 VALLEY1 valleys in the dev set). Wire the validated VALLEY1 coastal cold-low rule into the replay scorer, design and test an inland/general cold-low safeguard (such as freezing-night easing or damped low habit fixes) on the dev stations only, and then run one untouched evaluation on the held-out set scoring highs, lows, freezing-night lows, wet/dry, rain amount, and Certainty against all 9 single models and the plain equal-weight average. Done when `uv run pytest -q` and `backend/scripts/backtest.py` pass unchanged on Kitimat, full before/after tables are saved in `docs/research/bcwide2/`, and the held-out set clears every Stage A pass bar (including >= 75% of stations beating plain on lows and >= 70% inland).

3. **Job 3 (`STAGE_A_PUB`, start 2 Jan 2027): Always-on Mac nightly scorer and bulk static publisher for BC ECCC stations.** Build the Stage A pipeline on the always-on Mac to score all ~92 openly licensed BC ECCC stations nightly against `127.0.0.1:8080` (0 public Open-Meteo calls) and generate static `public/places/<id>.json`, compact `public/scores/<id>.json`, `public/stations/bc.json`, and one hourly `public/obs/bc-now.json` snapshot (so phones never query ECCC directly), deploying to GitHub Pages without committing multi-station raw history to Git's `data` branch. Keep GitHub Actions running the ~12 flagship places directly and verify the 6-hour staleness flag and fallback path when the always-on Mac is paused. Done when all schema tests (`docs/place-v1.schema.json`) and pytest suites pass, runtime and published site size are measured, and the 30-day Stage A live shadow run begins.
