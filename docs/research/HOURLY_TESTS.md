# 02 Hourly beta verification

> **Review (29 Nov 2026, merge audit).** Written by ChatGPT on `chatgpt/02-hourly-tests` (`264f0c4`). Merged: `publish.py --hourly-wind-fit` is off by default and no workflow passes it; the merge proof (fixed clock, offline inputs, 2,509 output files) is byte-identical to main.
> - Rerun: `hourly_tests/hourly_backtest.py` on the frozen store with fresh ECCC downloads (same input checksums) reproduces every headline: 9,702 pairs, 0.895 vs 1.082 deg C, the one-day replay (0.699, 0.539, 0.365) and the wind figures. 0 Open-Meteo calls.
> - Read with care: the 0.895 result is a simulation (one fixed 00 UTC run per noon issue), not real publishes. On the only real day scored (28 Nov, 16 hours, all dry) the published method was worse than the raw median at every lead from 2 to 16 hours. One day proves nothing, but it is the first thing to check as real days pile up. The wind result rests on 4 distinct hours above freezing, and feels like did not improve (0.56 both ways): no evidence yet.

Keep the hourly beta. Across 208 simulated issues, the weighted temperature method averaged 0.895 °C [1.61 °F] of error compared with 1.082 °C [1.95 °F] for the raw median. Actual saved publishes have only one day of verified targets, and the median led on that day. Rain calibration improved five of six lead blocks on the longer holdout. Leave the shelter correction off until it can be tested in freezing weather.

## What was tested

Observational verification at Kitimat Forest Ave, ECCC 1064324. The frozen data revision is `9621709fdcc2c2323b2f0736e74232ea3776c6b8`. The research script makes zero Open-Meteo requests. Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. [Model run archive](https://open-meteo.com/en/docs/single-runs-api), [forecast licence](https://open-meteo.com/en/licence), [ECCC climate-hourly](https://api.weather.gc.ca/collections/climate-hourly), [ECCC SWOB](https://api.weather.gc.ca/collections/swob-realtime), [ECCC licence](https://eccc-msc.github.io/open-data/licence/readme_en/).

**As-issued replay.** Use the first beta publication in each UTC hour. Read its own Git versions of the daily weights, hourly habit fixes, station observation and source pointers. Apply the production blend, observation nudge and rounding. Match time directly to the Forest Ave record. The hour already in progress is excluded. A lead of one means the next whole hour. All 102 checked pairs of published temperature and chance reproduced exactly across 17 issue hours. Forecasts beyond the six logged hours are reconstructed from those same inputs.

**Fixed-run experiment.** Simulate one noon UTC issue using that day's archived 00 UTC deterministic runs. Historical download times are unknown. This provides consistent vintages for testing raw source temperatures, the hour-of-day habit hypothesis and wet votes further out. It does not recreate historical publishes. The archive has temperature and precipitation. Wind comes from the much shorter operational record.

**Station coverage.** The saved SWOB archive has 718 Forest Ave station hours. ECCC climate-hourly supplied 5,769 distinct hours from 1 April at 08 UTC through 28 November at 06 UTC. The first future target in the operational replay was 28 November at 07 UTC, so SWOB supplies the actual-publish check. Climate-hourly provides the longer fixed-run check. Both are observations from the same station. [ECCC daily archive](https://api.weather.gc.ca/collections/climate-daily).

## Temperature

### Historical test of the hourly method

For each noon UTC issue, use the day's fixed 00 UTC model vintage. Rebuild daily scores from earlier model highs and lows against Forest Ave daily observations, and rebuild the 30-day hourly biases against climate-hourly. Apply the production blend, hour-specific or daily fallback correction, station nudge and display rounding. The nudge uses the preceding whole-hour observation. Publication timestamps for these historical observations and forecast runs are unavailable. The production app can have a newer observation and a mix of run vintages.

From 4 May through 28 November, **9,702 forecast pairs** covered **4,972 distinct target hours**. On the same pairs, the full method averaged **0.895 °C [1.61 °F]** error, the daily correction alone with a nudge averaged **0.942 °C [1.70 °F]**, and the hour correction without a nudge averaged **0.933 °C [1.68 °F]**. Each of nine single models had higher overall error on its own matched targets. The two closest were ECMWF IFS at 1.193 °C [2.15 °F] on 9,655 pairs and the UK Met Office at 1.194 °C [2.15 °F] on 9,702. The full output gives every lead hour and matched baseline.

| Lead hour | Forecast pairs | Full method MAE °C [°F] | Raw median MAE °C [°F] |
|---:|---:|---:|---:|
| 1 | 208 | 0.53 [0.95] | 1.05 [1.89] |
| 6 | 207 | 0.89 [1.60] | 1.31 [2.36] |
| 12 | 208 | 0.91 [1.63] | 1.02 [1.83] |
| 24 | 207 | 0.93 [1.68] | 0.98 [1.77] |
| 36 | 207 | 1.01 [1.82] | 1.08 [1.95] |
| 47 | 204 | 0.84 [1.51] | 0.85 [1.52] |

### Saved beta publishes and controlled bias test

On 28 November 2026 the 136 scored forecast and observation pairs represent **16 distinct hours**. The overall published mean absolute error was **0.699 °C [1.26 °F]**, against **0.539 °C [0.97 °F]** with just the daily bias correction and **0.365 °C [0.66 °F]** for the raw median. The best individual source on this same sample was GEM at **0.469 °C [0.84 °F]**. Closely spaced issues share targets and weather. These figures cannot establish a seasonal ranking.

| Lead hours | Forecasts | Published MAE °C [°F] | Daily fix only °C [°F] | Raw median °C [°F] |
|---:|---:|---:|---:|---:|
| 1 | 16 | 0.28 [0.49] | 0.24 [0.44] | 0.35 [0.63] |
| 2 | 15 | 0.47 [0.84] | 0.39 [0.70] | 0.35 [0.64] |
| 3 | 14 | 0.56 [1.00] | 0.44 [0.80] | 0.36 [0.66] |
| 4 | 13 | 0.66 [1.19] | 0.52 [0.93] | 0.41 [0.73] |
| 5 | 12 | 0.72 [1.30] | 0.53 [0.94] | 0.42 [0.77] |
| 6 | 11 | 0.82 [1.47] | 0.52 [0.93] | 0.41 [0.74] |
| 7 | 10 | 0.89 [1.60] | 0.61 [1.10] | 0.47 [0.85] |
| 8 | 9 | 0.93 [1.68] | 0.63 [1.14] | 0.48 [0.86] |
| 9 | 8 | 0.91 [1.64] | 0.64 [1.15] | 0.40 [0.72] |
| 10 | 7 | 0.89 [1.59] | 0.66 [1.18] | 0.31 [0.57] |
| 11 | 6 | 0.93 [1.68] | 0.77 [1.38] | 0.27 [0.48] |
| 12 | 5 | 0.90 [1.62] | 0.80 [1.44] | 0.22 [0.40] |
| 13 | 4 | 0.85 [1.53] | 0.85 [1.53] | 0.23 [0.41] |
| 14 | 3 | 0.87 [1.56] | 0.87 [1.56] | 0.17 [0.30] |
| 15 | 2 | 0.90 [1.62] | 0.90 [1.62] | 0.10 [0.18] |
| 16 | 1 | 0.80 [1.44] | 0.80 [1.44] | 0.10 [0.18] |

Beyond lead 16 the frozen store has no verified target for the as-issued replay. The machine output supplies every single-source comparison on its own paired rows. The accessible SWOB fixed-run experiment had 837 hourly pairs across 447 distinct valid hours and 19 issue dates after warm-up. Holding the model set and median operator fixed, the uncorrected MAE was 1.043 °C [1.88 °F], the pooled bias correction was 0.953 °C [1.72 °F], and the UTC-hour correction was 0.971 °C [1.75 °F]. Both fits used only eligible past dates. Repeating the same controlled experiment on climate-hourly gave 10,659 pairs across 5,469 target hours. Mean errors were 1.099 °C [1.98 °F] raw, 0.993 °C [1.79 °F] with pooled bias, and 0.935 °C [1.68 °F] with hour-specific bias. This comparison holds the median operator fixed and omits the observation nudge and daily weights.

## Precipitation

A wet event is at least 0.2 mm [0.008 in] of precipitation, including snow water equivalent. At hours 48 to 95 the published product groups three hour-ending amounts. A block needs all three gauge hours to be scored. The table reports the starting lead of each block. In the as-issued sample all 16 observed hours were dry. Near-term Brier scores from that one day cannot show wet-event reliability.

On the longer climate-hourly archive, the holdout started 31 July. Training included only observations with valid hours strictly before that date. The constant baseline uses each lead block's training wet frequency. These are fixed-vintage wet votes with the production threshold and the same rounding as the displayed chance.

| Starting lead hours | Training pairs | Holdout pairs | Wet events | Raw Brier | Calibrated Brier | Constant Brier |
|---|---:|---:|---:|---:|---:|---:|
| 1 to 6 | 717 | 720 | 145 | 0.11201 | 0.08610 | 0.16702 |
| 7 to 12 | 709 | 719 | 148 | 0.09727 | 0.09591 | 0.18065 |
| 13 to 24 | 1,428 | 1,434 | 301 | 0.09065 | 0.08309 | 0.17867 |
| 25 to 47 | 2,712 | 2,731 | 561 | 0.09559 | 0.08938 | 0.17530 |
| 48 to 69 | 935 | 941 | 265 | 0.11000 | 0.11025 | 0.21970 |
| 72 to 93 | 927 | 933 | 264 | 0.14338 | 0.12375 | 0.22146 |

The archived SWOB observations span 30 October to 28 November 2026. Fit a separate nondecreasing linear calibration by lead block on earlier issues with *resolved targets* before the split. Clip fitted probabilities to the unit interval. The constant baseline is the wet frequency of that same training set. Test issues start 11 November. Lower Brier is better.

| Starting lead hours | Training pairs | Test pairs | Wet events | Raw Brier | Calibrated Brier | Constant Brier |
|---|---:|---:|---:|---:|---:|---:|
| 1 to 6 | 72 | 102 | 26 | 0.223 | 0.209 | 0.237 |
| 7 to 12 | 72 | 101 | 18 | 0.126 | 0.104 | 0.322 |
| 13 to 24 | 144 | 204 | 47 | 0.138 | 0.111 | 0.243 |
| 25 to 47 | 276 | 377 | 74 | 0.124 | 0.111 | 0.259 |
| 48 to 69 | 96 | 122 | 31 | 0.149 | 0.146 | 0.343 |
| 72 to 93 | 96 | 114 | 30 | 0.197 | 0.187 | 0.340 |

Reliability in the highest raw-probability bin for each block is shown below. The machine output includes all nonempty bins for each lead block. It groups the raw chances and the fitted chances separately so the reliability of either can be checked.

| Starting lead hours | Count with chance at least 80% | Mean raw chance | Mean fitted chance | Observed wet frequency |
|---|---:|---:|---:|---:|
| 1 to 6 | 36 | 94% | 90% | 50% |
| 7 to 12 | 14 | 98% | 91% | 86% |
| 13 to 24 | 38 | 94% | 75% | 76% |
| 25 to 47 | 44 | 94% | 80% | 75% |
| 48 to 69 | 32 | 94% | 88% | 72% |
| 72 to 93 | 33 | 96% | 91% | 58% |

In the fitted 80% to 100% bin at leads 1 to 6, the mean chance was 90% and only 50% of 36 targets were wet. At leads 25 to 47, a fitted chance averaging 84% matched an observed frequency of 86% across 21 targets. The SWOB and climate-hourly holdouts overlap in autumn. An additional winter holdout would test reliability in different weather. This research fit never enters the publisher.

## Wind and feels like

> **30 Nov 2026:** the feels-like rule changed (owner decision): wind chill now applies at 10 °C [50 °F] or below with wind 5 km/h [3 mph] or more, never above the air temperature. The results below were scored under the old rule (wind chill only at 0 °C [32 °F] or below) and are left as they were.

The experimental fit uses the median error of the model-median 10 m wind against Forest Ave's two-minute mean, falling back to its ten-minute mean. Each observed hour enters once through the next-hour forecast. Fit separately at each issue from the preceding 30 days with at least 12 unique hours. Exclude future, late-processed or missing station values. A fit expires after 30 days and must match the place and station. Subtract the bias and floor speed at zero only when calculating feels like, with the displayed wind left at its original value. The switch is off by default.

Across 10 held-out forecast pairs, four issues and **four distinct observed hours**, wind MAE fell from **2.88 to 0.92 km/h [1.79 to 0.57 mph]**. Signed error fell from +2.88 to +0.41 km/h [+1.79 to +0.25 mph]. All targets were above freezing. The forecast feels-like MAE against the same formula evaluated with observed weather was **0.56 °C [1.01 °F]** with either method. This is a calculated station reference. Perceived temperature was not measured. The final fit used 16 unique hours and had a median error of +2.4 km/h [+1.5 mph]. [ECCC wind chill guidance](https://www.canada.ca/en/services/environment/weather/severeweather/wind-chill-index.html).

## Code and diff proof

`docs/research/hourly_tests/hourly_backtest.py` handles issue replay, hourly temperature comparisons, the fixed-run experiment, wet-vote reliability and wind fitting. `backend/scripts/publish.py --hourly-wind-fit PATH` opts into a locally generated station fit for hourly and three-hour block feels like. The verification marker remains in beta. Production jobs receive no flag.

The default publisher ran at the same archived issue time on independent copies of the frozen store. Fresh nightly score construction and the daily backtest also ran on both revisions using the repository's seeded offline fixtures. Those fixture values are used only for byte comparison. Original pilot Previous Runs inputs are absent from the data branch.

| Byte-identical output | Bytes | SHA-256 |
|---|---:|---|
| `public/kitimat.json` | 22,584 | `34b12995b3aa1163e123492bbba4ce953cf90ab766002a58a53bd773aa255322` |
| `public/backtest/kitimat.json` | 13,045 | `f9e8a90b62bbea8b4003d20a5d3fd6b2b26a53f5efb014c515b9464cc1e8131d` |
| `scores.json` | 19,332 | `b833f8f772d6c87cdf4f0f1b28c07030cf347c2891b097573be5999a606919eb` |
| `data/backtest/kitimat.json` | 24,125 | `e56236849d2d959abbcb3482a0cf987733f4a56e24d0e745f742eb054d5cc86e` |

The full backend suite passed 287 tests with two existing skips for the absent pilot cache. Nine focused tests cover the wind flag, fit provenance and timing, training cutoffs, complete block truth, climate flags, hour-specific training and separate reliability bins for calibrated probabilities and agreement between reconstructed training and the production scoring functions.

## Rerun

Run from this task branch with the complete Git history of the frozen data revision. The raw issue-state replay needs the original dated pull directories from that revision. Its store argument points to the directory containing `kitimat/`.

```sh
uv sync --frozen
mkdir -p data/cache/hourly-review/store
git archive 9621709fdcc2c2323b2f0736e74232ea3776c6b8 kitimat | tar -xf - -C data/cache/hourly-review/store
curl -fsSL 'https://api.weather.gc.ca/collections/climate-hourly/items?f=csv&CLIMATE_IDENTIFIER=1064324&datetime=2026-04-01T00%3A00%3A00Z%2F2026-11-28T23%3A00%3A00Z&limit=6000&properties=CLIMATE_IDENTIFIER,UTC_DATE,TEMP,TEMP_FLAG,PRECIP_AMOUNT,PRECIP_AMOUNT_FLAG' -o data/cache/hourly-review/climate.csv
curl -fsSL 'https://api.weather.gc.ca/collections/climate-daily/items?f=json&CLIMATE_IDENTIFIER=1064324&datetime=2026-04-01%2F2026-11-27&sortby=LOCAL_DATE&limit=5000' -o data/cache/hourly-review/daily.json
uv run python docs/research/hourly_tests/hourly_backtest.py --store data/cache/hourly-review/store --data-ref 9621709fdcc2c2323b2f0736e74232ea3776c6b8 --climate data/cache/hourly-review/climate.csv --climate-through 2026-11-28T06:00:00Z --daily data/cache/hourly-review/daily.json --write-wind-fit data/cache/hourly-review/wind.json > data/cache/hourly-review/results.json
uv run python docs/research/hourly_tests/hourly_diff.py --store data/cache/hourly-review/store
uv run pytest -q -rs
```

The normalized hourly station input has SHA-256 `2eededdd019c8425fe640bb0c6a334b1860deeb696a7031b579ba128571167c5`. The daily input has SHA-256 `9103a2c9e061977df88eda0903a10844cb1524f94fde94d48ae82de2ef3baabb`. The runner prints both after sorting the observation times. ECCC can revise past observations. The code also accepts a GeoMet hourly feature collection, an array of its pages or a CSV with GeoMet property names.

## Decisions for the owner

- Keep the hourly temperature method. Collect more actual issue days, including winter, before removing the beta label. The simulated historical test covers all 47 future hours. The exact replay has verified observations only to hour 16.
- Keep rain calibration in shadow until independent issue periods show consistent reliability, especially for the 48 to 69 hour block.
- Leave the shelter correction off pending enough freezing, windy hours to evaluate actual wind chill. This station fit is specific to Forest Ave. Enabling it across the full hourly strip and three-hour blocks would extrapolate beyond the tested wind leads.
