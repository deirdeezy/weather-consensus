# Forecasts for new places in Canada and the United States

**Recommendation.** Keep the calibrated Python engine on the server and the first release limited to validated station areas. To expand, test a shared forecast grid with on-device area selection, server-side station calibration and an explicit uncalibrated fallback. A Canadian or American coordinate can have a model forecast long before anyone knows its local accuracy. Preserve that distinction in the app. Owner approval is needed for a broader pilot, paying for service or changing the app.

## Four ways to serve a location

| Engine | Accuracy and reliability | Privacy and implementation |
| --- | --- | --- |
| One published place per station | Uses local history and today's tested publisher. Nearest station can be in a different valley, on the coast or at a different height. A station outage affects one area. Each additional place multiplies backend work. | Reuse Python and the existing decoder. Select a named place locally, then fetch its static file. The host sees a place ID and IP. |
| Phone fetches models and station weights | Models use the requested point. Borrowed corrections and Certainty require their own validation. A phone outage, mobile data limit or missing model can change the blend for one reader. Retaining a reproducible issue ledger becomes harder. | Duplicates climate-day, bias, weight, missing-model and stale logic in Swift and Python. Provider sees location and address. A paid secret cannot be embedded in the app. |
| Server computes a regional grid | Reuses Python, builds one versioned result per cell and serves many users from cache. Coastal pixels, ridge crossings and altitude mismatches can create systematic error. Bound each region by exposure as well as distance. | Client selects a tile locally. Server receives its ID. Shared grids amortize computation over readers. Production distribution would need measured caching, storage and egress capacity. |
| Hybrid | Begin with individually calibrated stations. Within validated areas, use shared cells. In remote areas publish an unverified model blend with source count, forecast time and age. Withhold local accuracy claims until tested. | One server-side algorithm and issue ledger. The same client decodes both station and cell forecasts. Uses no account, trip history or device identifier. Keep exact location on the device. |

The scaling model in `backend/scripts/research/place_scaling.py` compares 1,000 through 1 million users and networks of 100, 1,000 and 5,000 stations. Inputs must distinguish the number of readers, distinct active cells, forecast updates and station training calls. At the current estimate of up to 395 weighted units per place per day, 12 named places fit a 5,000-unit operating budget. The 48-scenario comparison includes calls, paid tiers, runner time, current site size, transfer and assumptions. [Scaling comparison](29-scaling.md) · [Provider and Apple guidance](29-sources.md)

## Station network

1. Start with ECCC-operated Canadian stations and US government-sourced daily high/low records from NOAA GHCN-Daily. Retain station and source identifiers, variable-level quality flags, units, station relocation dates, reporting schedule and licence. A station listed by a government service may carry third-party observations. Keep partner data behind its own reviewed licence and attribution. Canada's end-use licence requires attribution and can have product exceptions. NOAA asks for the GHCN-Daily version, access date and DOI. [ECCC licence](https://eccc-msc.github.io/open-data/licence/readme_en/) · [NOAA data flags and citation](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt)
2. Maintain separate identifiers for the forecast point, daily truth, current conditions and normal. The Kitimat forecast point is 54.0536, -128.6336 at 98 m (322 ft), matching ECCC's climate station inventory and the daily archive geometry to four decimals. The configured live SWOB point is 54.056434, -128.604077 at 106 m (348 ft). A move or different feed can change the height/exposure. Keep a dated record of any change. Choose daily station reporting windows by element and network. ECCC's technical documentation specifies a 06 UTC boundary for 24-hour stations. US ASOS daily summaries generally use midnight local standard time. Read source and time-of-observation flags for exceptions. Store an IANA zone for civil display and a separate climate-day rule for scoring. [Kitimat climate station inventory](https://api.weather.gc.ca/collections/climate-stations/items/1064324?f=html) · [ECCC observing-day rules](https://climate.weather.gc.ca/doc/Technical_Documentation.pdf) · [NOAA observations reporting](https://www.weather.gov/asos/InformationReporting.html)
3. Test with held-out stations, seasons and forecast leads. Geography and station count alone cannot establish a transfer radius. Start with coast, mountains, plains and cities in both countries. Add nearby pairs with different exposures and matched-elevation pairs at increasing distances. Later add Arctic, desert and island domains, the eastern seaboard and sparse inland areas. Track missing targets and days before reporting accuracy.
4. Use Canadian and US 1991 to 2020 normals with documented station crosswalks. ECCC offers nationwide composite normals. The US offers station-level daily normals. For parity with the current Kitimat algorithm, reconstruct calendar-day means and wet-day frequencies from daily records when an official normal uses another threshold or window. Check completeness, smoothing, 29 February and elevation before treating a normal as an extra source. Omit it when the match fails. [Canadian normals and bulk access](https://climate.weather.gc.ca/climate_normals/index_e.html) · [NOAA daily normals](https://www.ncei.noaa.gov/access/search/datasets/normals-daily-1991-2020/)

A 29 November 2026 inventory screen found **540 Canadian MSC-operated candidate stations** across all 13 provinces and territories, from 6 on Prince Edward Island to 91 in British Columbia. The full GeoMet response returned 8,435 identifiers. Of these, 1,012 Canadian records had a first daily date on or before 1 April 2026 and a last daily date on or after 1 November. The 540 are the subset with operator code `MSC`. In the US, **6,195 GHCN-Daily identifiers** beginning with `US` listed both TMAX and TMIN, each with a first year of 2025 or earlier and a last year of 2026. Of those, 1,449 carried the `USW` (WBAN) prefix. The US inventory is annual and includes contributing networks. Before publishing a place, check element coverage for the target dates, source flags and licence, beginning and ending hours, station history and actual forecast skill. These screens count candidate records and measure neither site uptime nor geographic service coverage. [Canadian station inventory](https://api.weather.gc.ca/collections/climate-stations/items?f=json&limit=15000&properties=CLIMATE_IDENTIFIER,ENG_STN_OPERATOR_ACRONYM,COUNTRY,DLY_FIRST_DATE,DLY_LAST_DATE,PROV_STATE_TERR_CODE) · [US element inventory](https://www.ncei.noaa.gov/pub/data/ghcn/daily/ghcnd-inventory.txt) · [US field layout](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt)

## Pilot and reproducibility

The experiment compares four models at eight stations, three in Canada and five in the US. There are 56 directed station pairs. For daily highs and lows at leads 1 through 7, apply station A's trailing error weights and habit corrections to station B's model predictions. Compare with station B's own calibration and the raw equal-weight mean, on matching target days and model columns (at least three). Weights-only and bias-only estimates distinguish which component travels. Output includes distance, elevation difference, source/target terrain, valid days and mean absolute error. The first 91 calendar days are reserved for training. Each bias window needs ten valid days, and the squared-error window needs twenty. Lead-specific training windows exclude observations from the issue date onward. When a donor climate day closes later in UTC than the target climate day, its calibration uses the last complete donor day at the target cutoff. Historical arrival times of daily reports were unavailable. Open-Meteo Previous Runs assigns a fixed lead to each hour. A day's extrema can therefore combine different issue times. The result tests transfer under that convention. Actual issued forecasts need a separate replay. [Previous Runs definition](https://open-meteo.com/en/docs/previous-runs-api)

| Place and daily truth ID | Terrain | Forecast elevation (m) | Start of climate day (UTC) |
| --- | --- | ---: | ---: |
| Kitimat Forest Ave, [1064324](https://api.weather.gc.ca/collections/climate-stations/items/1064324?f=html) | Coastal valley | 98.0 | 06 |
| Banff CS, [3050519](https://api.weather.gc.ca/collections/climate-stations/items/3050519?f=html) | Mountain valley | 1,396.9 | 06 |
| Winnipeg The Forks, [5023262](https://api.weather.gc.ca/collections/climate-stations/items/5023262?f=html) | Urban prairie | 230.0 | 06 |
| Seattle Tacoma, [USW00024233](https://www.ncei.noaa.gov/cdo-web/datasets/GHCND/stations/GHCND%3AUSW00024233/detail) | Coastal metro | 112.5 | 08 |
| Seattle Boeing Field, [USW00024234](https://www.ncei.noaa.gov/cdo-web/datasets/LCD/stations/WBAN%3A24234/detail) | Coastal metro | 7.6 | 08 |
| Olympia, [USW00024227](https://www.ncei.noaa.gov/cdo-web/datasets/GHCND/stations/GHCND%3AUSW00024227/detail) | Coastal lowland | 60.9 | 08 |
| Denver International, [USW00003017](https://www.ncei.noaa.gov/cdo-web/datasets/GHCND/stations/GHCND%3AUSW00003017/detail) | High plains | 1,647.2 | 07 |
| Fargo Hector, [USW00014914](https://www.ncei.noaa.gov/cdo-web/datasets/GHCND/stations/GHCND%3AUSW00014914/detail) | Prairie | 272.8 | 06 |

Run from the task checkout with the locked environment:

```sh
uv run python backend/scripts/research/transfer.py inventory
uv run python backend/scripts/research/transfer.py plan
uv run python backend/scripts/research/transfer.py fetch --budget 490
uv run python backend/scripts/research/transfer.py score > data/cache/transfer/paired.csv
uv run python backend/scripts/research/transfer.py summary --by distance --pairs data/cache/transfer/paired.csv
uv run python backend/scripts/research/transfer.py summary --by elevation --pairs data/cache/transfer/paired.csv
uv run python backend/scripts/research/transfer.py hashes
```

The plan reserves 43 weighted units per station, 344 in total for eight successful full downloads. A missing response after a timeout still consumes its reservation. If a long request times out, select a smaller date range per request, e.g. `transfer.py fetch --station 5023262 --chunk-days 28 --budget 490`. This starts with date chunks immediately. Successful full files are reused. Completed chunks are validated and cached per station. Each retry checks the UTC-day ledger before sending and reconciles the reservation with the response cost header when available. The completed file is written only when time coverage, per-field Celsius units, schema, value counts, UTC offset and grid metadata agree. Change the budget to the amount allocated for the task, including earlier attempts on that day. Inputs cover April through October 2026 plus the next day's hourly padding. Scoring begins 1 July. The software caches exact provider responses under ignored data/cache. Avoid simultaneous downloads by multiple operators. The first matched replay covers Kitimat and Banff. This comparison uses 123 target dates per lead, 861 paired lead-days per variable and direction. The seven leads repeat the same weather dates. Values are mean absolute error in °C (multiply by 1.8 for a °F difference).

| Donor to target | Variable | Transferred bias + weights | Local bias + weights | Raw equal blend |
| --- | --- | ---: | ---: | ---: |
| Kitimat to Banff | High | 1.93 | 1.89 | 2.00 |
| Kitimat to Banff | Low | 2.44 | 2.17 | 2.75 |
| Banff to Kitimat | High | 1.60 | 1.46 | 1.51 |
| Banff to Kitimat | Low | 1.62 | 1.06 | 1.20 |

Kitimat corrections improved on the raw blend at Banff across the pooled leads. Sending Banff corrections back to Kitimat worsened both variables, including lows at every lead. The same distance and elevation difference therefore produced opposite results depending on the direction. Replicate with `score --station 1064324 --station 3050519` followed by `summary --by pair --pool-leads --pairs <paired CSV>`. The closest pair, Seattle Tacoma and Seattle Boeing Field, is only 11.2 km (7.0 mi) apart, with a 104.9 m (344 ft) elevation difference. Over the same 123 target dates, the following are pooled mean absolute errors in °C. Each row contains 861 lead-days. The stations shared weather and those dates recur across leads and directions.

| Donor to target | Variable | Both transferred | Local calibration | Raw equal blend | Donor weights only | Donor bias only |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Tacoma to Boeing | High | 1.369 | 1.309 | 1.299 | 1.320 | 1.383 |
| Tacoma to Boeing | Low | 0.988 | 0.924 | 0.965 | 0.948 | 0.991 |
| Boeing to Tacoma | High | 1.458 | 1.501 | 1.445 | 1.451 | 1.482 |
| Boeing to Tacoma | Low | 0.892 | 0.847 | 0.955 | 0.911 | 0.903 |

Borrowing weights alone improved Boeing's lows over the raw blend, but adding Tacoma's temperature correction erased the improvement. In the reverse direction both components helped lows. Across both directions the fully transferred correction beat the raw equal blend on 11 of the 28 lead/variable comparisons. These two airports support testing the components separately and keeping raw forecasts available even near a station. Use the same pair command with IDs `USW00024233` and `USW00024234`. The [per-pair scores](29-transfer-pairs.csv) contain every evaluated lead, high and low, both baselines, component estimates, dates and matched-day counts. The [input digests](29-transfer-inputs.csv) identify the normalized forecast fields and decoded daily observations for each scored station. The remaining station pairs are being evaluated. No transfer cutoff or live correction has been enabled.

## Rollout decision

Start with the present Kitimat publisher and the eight-station experiment. Inspect paired results by target, distance, elevation and terrain. If transfer improves held-out forecasts over the raw equal blend and retains skill in an independent season, trial a few calibrated regions and shadow-score what each user would have received. Without local evidence, show the area's raw forecast and mark the local track record unavailable. Define a separate station registry adapter, licence record, time-zone mapping, normals source and validation cohort before adding another country. The location flow and provider pricing are detailed in [29-sources.md](29-sources.md).

## Verification inputs and default forecast

The downloaded daily archive contains 215 rows per Canadian station, including the extra padding date, and 214 dates per US station. All 1,070 US rows have both high and low. The NOAA source flag is `1` (NWS CF6 daily summary) at Seattle Tacoma, Olympia, Denver and Fargo and `d` (NWS Daily Summary Message) at Boeing Field. Every returned US high/low quality flag was clear. Canadian flags and missing readings are excluded per variable. Across the 214 target dates, usable highs/lows were 212/212 at Kitimat, 214/214 at Banff and 213/213 at Winnipeg. The forecast request uses the US station coordinates and elevations from NCEI's station details. These ASOS sites use a fixed standard-day UTC start of 08 for the Washington stations, 07 for Denver and 06 for Fargo. [NOAA source flags](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt) · [NWS climate product guidance](https://www.weather.gov/media/directives/010_pdfs_archived/pd01010004b.pdf)

Replayed the default publisher on independent copies of store revision `9621709` at `2026-11-28T22:10:48Z` for base `088938d` and the task branch. Both outputs exactly matched in a recursive comparison. This check invoked the existing `wxc.publish.publish` with each revision's Kitimat place, source config, backtest directory and an explicit issue time. No production Python, Swift, workflows, infrastructure or configuration changed on this branch.

| Published file | Bytes | SHA-256, both runs |
| --- | ---: | --- |
| kitimat.json | 22,584 | 48d090d23a153bf506d7e5cd848f22a7b4bbd1b9e045c6c1bf0c4d44e7ff1268 |
| backtest/kitimat.json | 13,045 | f9e8a90b62bbea8b4003d20a5d3fd6b2b26a53f5efb014c515b9464cc1e8131d |
