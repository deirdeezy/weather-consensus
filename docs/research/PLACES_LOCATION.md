# Forecasts for new places in Canada and the United States

> **Review (29 Nov 2026, merge audit).** Written by ChatGPT on `chatgpt/29-places-location` (`856f7f7`), research only: no production code changed.
> - Checked: every headline number below recomputes from `places_location/transfer_pairs.csv` (784 rows; pooled errors; 136/392 and 120/392 lead wins; 12/56 and 18/56 directional wins; the Kitimat and Banff and Seattle tables; 11 of 28).
> - Rerun: Seattle Tacoma and Boeing Field downloaded again (86 weighted calls, header-confirmed). Input digests identical; all 28 pair rows within 0.000000005 deg C; the 7-day block intervals identical.
> - Limits: one season (1 Jul to 31 Oct 2026), 8 stations, a 4-model equal-weight engine on Previous Runs fixed-lead (hour-mixed) inputs, not the production 9-model blend. It shows transfer often hurts, lows most; it cannot set or rule out a radius. "Kitimat corrections improved on the raw blend at Banff" is one pair with no interval. The small distance bands hold 2 to 4 directions each.
> - The 395 weighted calls a place a day is the upper bound in `docs/HOSTING.md`, not a measured average.

**Recommendation.** Keep the calibrated Python engine on the server and the first release limited to validated station areas. To expand, test a shared forecast grid with on-device area selection, server-side station calibration and an explicit uncalibrated fallback. A Canadian or American coordinate can have a model forecast long before anyone knows its local accuracy. Preserve that distinction in the app. Owner approval is needed for a broader pilot, paying for service or changing the app.

## Four ways to serve a location

| Engine | Accuracy and reliability | Privacy and implementation |
| --- | --- | --- |
| One published place per station | Uses local history and today's tested publisher. Nearest station can be in a different valley, on the coast or at a different height. A station outage affects one area. Each additional place multiplies backend work. | Reuse Python and the existing decoder. Select a named place locally, then fetch its static file. The host sees a place ID and IP. |
| Phone fetches models and station weights | Models use the requested point. Borrowed corrections and Certainty require their own validation. A phone outage, mobile data limit or missing model can change the blend for one reader. Retaining a reproducible issue ledger becomes harder. | Duplicates climate-day, bias, weight, missing-model and stale logic in Swift and Python. Provider sees location and address. A paid secret cannot be embedded in the app. |
| Server computes a regional grid | Reuses Python, builds one versioned result per cell and serves many users from cache. Coastal pixels, ridge crossings and altitude mismatches can create systematic error. Bound each region by exposure as well as distance. | Client selects a tile locally. Server receives its ID. Shared grids amortize computation over readers. Production distribution would need measured caching, storage and egress capacity. |
| Hybrid | Begin with individually calibrated stations. Within validated areas, use shared cells. In remote areas publish an unverified model blend with source count, forecast time and age. Withhold local accuracy claims until tested. | One server-side algorithm and issue ledger. The same client decodes both station and cell forecasts. Uses no account, trip history or device identifier. Keep exact location on the device. |

The scaling model in `docs/research/places_location/place_scaling.py` compares 1,000 through 1 million users and networks of 100, 1,000 and 5,000 stations. Inputs must distinguish the number of readers, distinct active cells, forecast updates and station training calls. At the current estimate of up to 395 weighted units per place per day, 12 named places fit a 5,000-unit operating budget. The 48-scenario comparison includes calls, paid tiers, runner time, current site size, transfer and assumptions. [Scaling comparison](PLACES_SCALING.md) · [Provider and Apple guidance](PLACES_SOURCES.md)

## Station network

1. Start with ECCC-operated Canadian stations and US government-sourced daily high/low records from NOAA GHCN-Daily. Retain station and source identifiers, variable-level quality flags, units, station relocation dates, reporting schedule and licence. A station listed by a government service may carry third-party observations. Keep partner data behind its own reviewed licence and attribution. Canada's end-use licence requires attribution and can have product exceptions. NOAA asks for the GHCN-Daily version, access date and DOI. [ECCC licence](https://eccc-msc.github.io/open-data/licence/readme_en/) · [NOAA data flags and citation](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt)
2. Maintain separate identifiers for the forecast point, daily truth, current conditions and normal. The Kitimat forecast point is 54.0536, -128.6336 at 98 m (322 ft), matching ECCC's climate station inventory and the daily archive geometry to four decimals. The configured live SWOB point is 54.056434, -128.604077 at 106 m (348 ft). A move or different feed can change the height/exposure. Keep a dated record of any change. Choose daily station reporting windows by element and network. ECCC's technical documentation specifies a 06 UTC boundary for 24-hour stations. US ASOS daily summaries generally use midnight local standard time. Read source and time-of-observation flags for exceptions. Store an IANA zone for civil display and a separate climate-day rule for scoring. [Kitimat climate station inventory](https://api.weather.gc.ca/collections/climate-stations/items/1064324?f=html) · [ECCC observing-day rules](https://climate.weather.gc.ca/doc/Technical_Documentation.pdf) · [NOAA observations reporting](https://www.weather.gov/asos/InformationReporting.html)
3. Test with held-out stations, seasons and forecast leads. Geography and station count alone cannot establish a transfer radius. Start with coast, mountains, plains and cities in both countries. Add nearby pairs with different exposures and matched-elevation pairs at increasing distances. Later add Arctic, desert and island domains, the eastern seaboard and sparse inland areas. Track missing targets and days before reporting accuracy.
4. Use Canadian and US 1991 to 2020 normals with documented station crosswalks. ECCC offers nationwide composite normals. The US offers station-level daily normals. For parity with the current Kitimat algorithm, reconstruct calendar-day means and wet-day frequencies from daily records when an official normal uses another threshold or window. Check completeness, smoothing, 29 February and elevation before treating a normal as an extra source. Omit it when the match fails. [Canadian normals and bulk access](https://climate.weather.gc.ca/climate_normals/index_e.html) · [NOAA daily normals](https://www.ncei.noaa.gov/access/search/datasets/normals-daily-1991-2020/)

A 29 November 2026 inventory screen found **540 Canadian MSC-operated candidate stations** across all 13 provinces and territories, from 6 on Prince Edward Island to 91 in British Columbia. The full GeoMet response contained 8,435 identifiers. Of these, 1,012 Canadian records had a first daily date on or before 1 April 2026 and a last daily date on or after 1 November. The 540 are the subset with operator code `MSC`. In the US, **6,195 GHCN-Daily identifiers** beginning with `US` listed both TMAX and TMIN, each with a first year of 2025 or earlier and a last year of 2026. Of those, 1,449 carried the `USW` (WBAN) prefix. The US inventory is annual and includes contributing networks. Before publishing a place, check element coverage for the target dates, source flags and licence, beginning and ending hours, station history and actual forecast skill. These screens count candidate records and measure neither site uptime nor geographic service coverage. [Canadian station inventory](https://api.weather.gc.ca/collections/climate-stations/items?f=json&limit=15000&properties=CLIMATE_IDENTIFIER,ENG_STN_OPERATOR_ACRONYM,COUNTRY,DLY_FIRST_DATE,DLY_LAST_DATE,PROV_STATE_TERR_CODE) · [US element inventory](https://www.ncei.noaa.gov/pub/data/ghcn/daily/ghcnd-inventory.txt) · [US field layout](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt)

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
uv run python docs/research/places_location/transfer.py inventory
uv run python docs/research/places_location/transfer.py plan
uv run python docs/research/places_location/transfer.py fetch --budget 490
uv run python docs/research/places_location/transfer.py score > data/cache/transfer/paired.csv
uv run python docs/research/places_location/transfer.py summary --by distance --pairs data/cache/transfer/paired.csv
uv run python docs/research/places_location/transfer.py summary --by elevation --pairs data/cache/transfer/paired.csv
uv run python docs/research/places_location/transfer.py hashes
```

The plan reserves 43 weighted units per station, 344 in total for eight successful full downloads. A missing response after a timeout still consumes its reservation. If a long request times out, select a smaller date range per request, e.g. `transfer.py fetch --station 5023262 --chunk-days 28 --budget 490`. This starts with date chunks immediately. Successful full files are reused. Completed chunks are validated and cached per station. Each retry checks the UTC-day ledger before sending and reconciles the reservation with the response cost header when available. The completed file is written only when time coverage, per-field Celsius units, schema, value counts, UTC offset and grid metadata agree. Change the budget to the amount allocated for the task, including earlier attempts on that day. Inputs cover April through October 2026 plus the next day's hourly padding. Scoring begins 1 July. The completed run used 47 serial forecast requests. Cost headers on 36 successful responses totalled 344 weighted units. Eleven unsuccessful attempts had no confirmed cost. Charging their full reservations adds 251 units, for a conservative total of 595 against the coordinated task allocation of 730 on 29 November UTC. Daily station observations used separate government endpoints. The software caches exact provider responses under ignored data/cache. Avoid simultaneous downloads by multiple operators. The Kitimat and Banff comparison uses 123 target dates per lead, 861 paired lead-days per variable and direction. The seven leads repeat the same weather dates. Values are mean absolute error in °C (multiply by 1.8 for a °F difference).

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

Borrowing weights alone improved Boeing's lows over the raw blend, but adding Tacoma's temperature correction erased the improvement. In the reverse direction both components helped lows. Across both directions the fully transferred correction beat the raw equal blend on 11 of the 28 lead/variable comparisons. These two airports support testing the components separately and keeping raw forecasts available even near a station. Use the same pair command with IDs `USW00024233` and `USW00024234`.

For the nearest pair, the table below reports the change in mean absolute error (transfer minus baseline) and a 95% paired interval in °C. Average the seven lead differences on each target date, then draw 10,000 circular moving-block bootstrap replicates of the 123 dates, using seven adjacent dates per block and seed 29. Both forecasts on a date always move together. These intervals describe uncertainty within this season conditional on the fitted forecasts. The same two stations cannot establish spatial generalization.

| Donor to target | Variable | Δ vs raw, 95% interval | Δ vs local, 95% interval |
| --- | --- | ---: | ---: |
| Tacoma to Boeing | High | +0.070 [+0.004, +0.139] | +0.060 [+0.008, +0.112] |
| Tacoma to Boeing | Low | +0.022 [−0.090, +0.137] | +0.064 [+0.012, +0.129] |
| Boeing to Tacoma | High | +0.013 [−0.044, +0.071] | −0.044 [−0.097, +0.009] |
| Boeing to Tacoma | Low | −0.062 [−0.156, +0.039] | +0.045 [−0.002, +0.110] |

The observed 0.062°C improvement in Tacoma's lows over the raw blend is small enough that the seven- and fourteen-day intervals both include zero (fourteen-day interval −0.170 to +0.055°C). Transferring to Boeing raised high-temperature error versus both raw and local at either block length. Reproduce using `transfer.py intervals --station USW00024233 --station USW00024234 --block-days 7` and again with `14`. The [per-pair scores](places_location/transfer_pairs.csv) contain every evaluated lead, high and low, both baselines, component estimates, dates and matched-day counts. The [input digests](places_location/transfer_inputs.csv) identify the normalized forecast fields and decoded daily observations for each scored station.

## Eight-station results

All 56 directed pairs scored on all 123 dates from 1 July through 31 October 2026. Each of the 784 pair/lead/variable rows uses the same 123 target dates, yielding 96,432 paired predictions. Different donors reuse the same target weather and raw forecasts, and successive leads verify against the same observations. These are descriptive comparisons across eight sites in one season. A win counts a lower mean absolute error over 123 dates for that donor, target, lead and variable. Pooled errors below are in °C.

| Variable | Donor bias + weights | Local bias + weights | Raw equal | Donor weights only | Donor bias only | Donor beats raw | Donor beats local |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| High | 1.632 | 1.586 | 1.595 | 1.606 | 1.643 | 136/392 | 123/392 |
| Low | 1.918 | 1.402 | 1.662 | 1.660 | 1.936 | 120/392 | 17/392 |

After pooling the seven leads within each of the 56 directions, full transfer beat raw in 12/56 directions for highs and 18/56 for lows. Against local calibration, it won in 16/56 for highs and 2/56 for lows. These directional counts and the lead-specific counts in the table answer different questions.

For highs, the pooled transferred forecast beat the raw blend on leads 1–3. At lead 1 its error was 1.005°C against 1.056°C raw and 0.950°C local. By lead 7 the corresponding errors were 2.460°C, 2.318°C and 2.418°C. For lows the transferred correction was worse than both alternatives at every pooled lead. Borrowing only weights gave nearly the raw blend's overall error for lows (1.660°C against 1.662°C). Borrowing only the temperature bias increased it to 1.936°C.

Distance and height bands show the difference in pooled mean absolute error when transferring both components. Negative values favour transfer. The distance rows and height rows each describe the same 56 directions, grouped independently. Intervals include their lower limit.

| Group | Directed pairs | Distinct targets | High Δ vs raw | Low Δ vs raw | High Δ vs local | Low Δ vs local |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0-25 km | 2 | 2 | +0.041 | -0.020 | +0.008 | +0.055 |
| 25-100 km | 4 | 3 | +0.037 | +0.789 | +0.009 | +1.220 |
| 100-500 km | 2 | 2 | +0.063 | +0.530 | +0.030 | +0.732 |
| 500+ km | 48 | 8 | +0.036 | +0.212 | +0.052 | +0.467 |
| 0-100 m | 12 | 6 | +0.046 | +0.413 | +0.036 | +0.702 |
| 100-500 m | 20 | 8 | +0.043 | +0.160 | +0.032 | +0.386 |
| 500+ m | 24 | 8 | +0.027 | +0.257 | +0.064 | +0.531 |

Similar elevations did not rescue the cross-border prairie pair. Fargo and Winnipeg differ by 42.8 m and are 330.4 km apart. Borrowing Fargo's bias and weights raised Winnipeg's low error to 2.027°C against 1.271°C raw and 1.233°C local. In the other direction, Fargo's low error rose to 2.628°C against 2.325°C raw and 1.957°C local. Transfer lost to both baselines on all seven low leads in both directions. At 25–100 km, the four directions linking Olympia and the Seattle airports had 2.427°C pooled low error against 1.638°C raw. The destination's own local calibration reached 1.207°C. Geographic distance is confounded with station identity here, especially in the two smallest bands.

No general transfer radius is supported by these sites. Preserve local calibration where the station can verify it. For an unverified location, trial weights and bias separately against the raw blend, using held-out places and an independent season before applying a correction or reporting local Certainty.

## Rollout decision

Keep the present Kitimat publisher. Use the eight-station results to design a larger held-out trial stratified by target, distance, elevation and terrain. If transfer improves held-out forecasts over the raw equal blend and retains skill in an independent season, trial a few calibrated regions and shadow-score what each user would have received. Without local evidence, show the area's raw forecast and mark the local track record unavailable. Define a separate station registry adapter, licence record, time-zone mapping, normals source and validation cohort before adding another country. The location flow and provider pricing are detailed in [PLACES_SOURCES.md](PLACES_SOURCES.md).

## Verification inputs and default forecast

The downloaded daily archive contains 215 rows per Canadian station, including the extra padding date, and 214 dates per US station. All 1,070 US rows have both high and low. The NOAA source flag is `1` (NWS CF6 daily summary) at Seattle Tacoma, Olympia, Denver and Fargo and `d` (NWS Daily Summary Message) at Boeing Field. Every returned US high/low quality flag was clear. Canadian flags and missing readings are excluded per variable. Across the 214 target dates, usable highs/lows were 212/212 at Kitimat, 214/214 at Banff and 213/213 at Winnipeg. The forecast request uses the US station coordinates and elevations from NCEI's station details. These ASOS sites use a fixed standard-day UTC start of 08 for the Washington stations, 07 for Denver and 06 for Fargo. [NOAA source flags](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt) · [NWS climate product guidance](https://www.weather.gov/media/directives/010_pdfs_archived/pd01010004b.pdf)

Replayed the default publisher on independent copies of store revision `9621709` at `2026-11-28T22:10:48Z` for base `088938d` and the task branch. Both outputs exactly matched in a recursive comparison. This check invoked the existing `wxc.publish.publish` with each revision's Kitimat place, source config, backtest directory and an explicit issue time. No production Python, Swift, workflows, infrastructure or configuration changed on this branch.

| Published file | Bytes | SHA-256, both runs |
| --- | ---: | --- |
| kitimat.json | 22,584 | 48d090d23a153bf506d7e5cd848f22a7b4bbd1b9e045c6c1bf0c4d44e7ff1268 |
| backtest/kitimat.json | 13,045 | f9e8a90b62bbea8b4003d20a5d3fd6b2b26a53f5efb014c515b9464cc1e8131d |

A second compatibility check compared the same base with the completed research code at `5e5e426`. It set publication time to the last Kitimat now-log issue in snapshot `9621709fdcc2c2323b2f0736e74232ea3776c6b8`, **2026-11-28T22:11:02Z**. The place file includes that issue time, accounting for its different hash from the 22:10:48Z replay above. The two public files came from the archived real store. The generated score and backtest files used the verifier's reproducible seeded fixture. All four files were byte-identical across the base and task revisions.

| File | Bytes | SHA-256, both runs |
| --- | ---: | --- |
| public/kitimat.json | 22,584 | 34b12995b3aa1163e123492bbba4ce953cf90ab766002a58a53bd773aa255322 |
| public/backtest/kitimat.json | 13,045 | f9e8a90b62bbea8b4003d20a5d3fd6b2b26a53f5efb014c515b9464cc1e8131d |
| scores.json (generated) | 19,332 | b833f8f772d6c87cdf4f0f1b28c07030cf347c2891b097573be5999a606919eb |
| data/backtest/kitimat.json (generated) | 24,125 | e56236849d2d959abbcb3482a0cf987733f4a56e24d0e745f742eb054d5cc86e |

These commands reproduce the four-file transcript from this task checkout, with the project environment and the data and hourly-verifier commits available locally. The final command prints the per-file equality, byte count and hash as JSON.

```sh
mkdir -p data/cache/29-four-output/input
git archive 9621709 kitimat | tar -x -C data/cache/29-four-output/input
git show c1ca101:backend/scripts/hourly_diff.py > data/cache/compat.py
uv run python data/cache/compat.py --base 088938db02eb09fc67a5df690be4ed2f288881e6 --store data/cache/29-four-output/input
```

With the validated annual daily and nine-model Previous Runs cache available under `data/cache`, the locked environment passed **292 tests** in 233.88 seconds. This included the annual card replay, live-versus-backtest parity, transfer leakage checks, resumable hourly input validation, block sampling and scaling scenarios. Rerunning the scorer reproduced all 784 rows to the committed eight-decimal precision. All eight stations' input digests matched, and every Seattle interval point estimate matched the independently summarized per-pair scores.
