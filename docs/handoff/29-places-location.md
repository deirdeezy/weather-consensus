# Forecasts for new places in Canada and the United States

**Recommendation.** Keep the calibrated Python engine on the server and the first release limited to validated station areas. To expand, test a shared forecast grid with on-device area selection, server-side station calibration and an explicit uncalibrated fallback. A Canadian or American coordinate can have a model forecast long before anyone knows its local accuracy. Preserve that distinction in the app. Owner approval is needed for a broader pilot, paying for service or changing the app.

## Four ways to serve a location

| Engine | Accuracy and reliability | Privacy and implementation |
| --- | --- | --- |
| One published place per station | Uses local history and today's tested publisher. Nearest station can be in a different valley, on the coast or at a different height. A station outage affects one area. Each additional place multiplies backend work. | Reuse Python and the existing decoder. Select a named place locally, then fetch its static file. The host sees a place ID and IP. |
| Phone fetches models and station weights | Models use the requested point. Borrowed corrections and Certainty require their own validation. A phone outage, mobile data limit or missing model can change the blend for one reader. Retaining a reproducible issue ledger becomes harder. | Duplicates climate-day, bias, weight, missing-model and stale logic in Swift and Python. Provider sees location and address. A paid secret cannot be embedded in the app. |
| Server computes a regional grid | Reuses Python, builds one versioned result per cell and serves many users from cache. Coastal pixels, ridge crossings and altitude mismatches can create systematic error. Bound each region by exposure as well as distance. | Client selects a tile locally. Server receives its ID. Shared grids amortize computation over readers. Production distribution would need measured caching, storage and egress capacity. |
| Hybrid | Begin with individually calibrated stations. Within validated areas, use shared cells. In remote areas publish an unverified model blend with source count, forecast time and age. Withhold local accuracy claims until tested. | One server-side algorithm and issue ledger. The same client decodes both station and cell forecasts. Uses no account, trip history or device identifier. Keep exact location on the device. |

The scaling model in `backend/scripts/research/place_scaling.py` compares 1,000 through 1 million users and networks of 100, 1,000 and 5,000 stations. Inputs must distinguish the number of readers, distinct active cells, forecast updates and station training calls. Provider terms and Apple guidance are in [29-sources.md](29-sources.md).

## Station network

1. Start with ECCC-operated Canadian stations and US government-sourced daily high/low records from NOAA GHCN-Daily. Retain station and source identifiers, variable-level quality flags, units, station relocation dates, reporting schedule and licence. A station listed by a government service may carry third-party observations. Keep partner data behind its own reviewed licence and attribution. Canada's end-use licence requires attribution and can have product exceptions. NOAA asks for the GHCN-Daily version, access date and DOI. [ECCC licence](https://eccc-msc.github.io/open-data/licence/readme_en/) · [NOAA data flags and citation](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt)
2. Maintain separate identifiers for the forecast point, daily truth, current conditions and normal. The Kitimat forecast point is 54.0536, -128.6336 at a configured 98 m (322 ft), matching the daily archive geometry to four decimals. The configured live SWOB point is 54.056434, -128.604077 at 106 m (348 ft). A move or different feed can change the height/exposure. Keep a dated record of any change. Choose daily station reporting windows by element and network. ECCC's technical documentation specifies a 06 UTC boundary for 24-hour stations. US ASOS daily summaries generally use midnight local standard time. Read source and time-of-observation flags for exceptions. Store an IANA zone for civil display and a separate climate-day rule for scoring. [ECCC observing-day rules](https://climate.weather.gc.ca/doc/Technical_Documentation.pdf) · [NOAA observations reporting](https://www.weather.gov/asos/InformationReporting.html)
3. Test with held-out stations, seasons and forecast leads. Geography and station count alone cannot establish a transfer radius. Start with coast, mountains, plains and cities in both countries. Add nearby pairs with different exposures and matched-elevation pairs at increasing distances. Later add Arctic, desert and island domains, the eastern seaboard and sparse inland areas. Track missing targets and days before reporting accuracy.
4. Use Canadian and US 1991 to 2020 normals with documented station crosswalks. ECCC offers nationwide composite normals. The US offers station-level daily normals. For parity with the current Kitimat algorithm, reconstruct calendar-day means and wet-day frequencies from daily records when an official normal uses another threshold or window. Check completeness, smoothing, 29 February and elevation before treating a normal as an extra source. Omit it when the match fails. [Canadian normals and bulk access](https://climate.weather.gc.ca/climate_normals/index_e.html) · [NOAA daily normals](https://www.ncei.noaa.gov/access/search/datasets/normals-daily-1991-2020/)

## Pilot and reproducibility

The experiment compares four models at eight stations, three in Canada and five in the US. There are 56 directed station pairs. For daily highs and lows at leads 1 through 7, apply station A's trailing error weights and habit corrections to station B's model predictions. Compare with station B's own calibration and the raw equal-weight mean, on matching target days and model columns (at least three). Weights-only and bias-only estimates distinguish which component travels. Output includes distance, elevation difference, source/target terrain, valid days and mean absolute error. Lead-specific training windows exclude observations from the issue date onward. The historical source is Open-Meteo Previous Runs: each hour has a fixed lead, so the day's extrema can combine different issue times. The result tests transfer under that convention. Actual issued forecasts need a separate replay. [Previous Runs definition](https://open-meteo.com/en/docs/previous-runs-api)

Run from the task checkout with the locked environment:

```sh
uv run python backend/scripts/research/transfer.py inventory
uv run python backend/scripts/research/transfer.py plan
uv run python backend/scripts/research/transfer.py fetch --budget 490
uv run python backend/scripts/research/transfer.py score > data/cache/transfer/paired.csv
```

The plan reserves 43 weighted units per station, 344 in total. Inputs cover April through October 2026 plus the next day's hourly padding. Scoring begins 1 July. The software caches exact provider responses under ignored data/cache. Avoid simultaneous downloads by multiple operators. At this checkpoint the measured transfer scores are pending. No distance threshold, donor correction, station calibration, app behavior or forecast output has been enabled.

## Rollout decision

Start with the present Kitimat publisher and the eight-station experiment. Inspect paired results by target, distance, elevation and terrain. If transfer improves held-out forecasts over the raw equal blend and retains skill in an independent season, trial a few calibrated regions and shadow-score what each user would have received. Without local evidence, show the area's raw forecast and mark the local track record unavailable. Define a separate station registry adapter, licence record, time-zone mapping, normals source and validation cohort before adding another country. The location flow and provider pricing are detailed in [29-sources.md](29-sources.md).
