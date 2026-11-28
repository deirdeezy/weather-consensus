# 02 Hourly beta verification

Keep hourly temperature, precipitation chance and feels like in beta. The saved publishes are reproducible, but only one day has verified targets. The longer fixed-run rain experiment supports testing a calibrated chance in shadow. Leave the shelter correction off until its wind chill effect can be measured in cold weather.

## What was tested

Observational verification at Kitimat Forest Ave, ECCC 1064324. The frozen data revision is `9621709fdcc2c2323b2f0736e74232ea3776c6b8`. The research script makes zero Open-Meteo requests. Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. [Model run archive](https://open-meteo.com/en/docs/single-runs-api), [forecast licence](https://open-meteo.com/en/licence), [ECCC climate-hourly](https://api.weather.gc.ca/collections/climate-hourly), [ECCC SWOB](https://api.weather.gc.ca/collections/swob-realtime), [ECCC licence](https://eccc-msc.github.io/open-data/licence/readme_en/).

**As-issued replay.** Use the first beta publication in each UTC hour. Read its own Git versions of the daily weights, hourly habit fixes, station observation and source pointers. Apply the production blend, observation nudge and rounding. Match time directly to the Forest Ave record. The hour already in progress is excluded. A lead of one means the next whole hour. All 102 checked pairs of published temperature and chance reproduced exactly across 17 issue hours. Forecasts beyond the six logged hours are reconstructed from those same inputs.

**Fixed-run experiment.** Simulate one noon UTC issue using that day's archived 00 UTC deterministic runs. Historical download times are unknown. This provides consistent vintages for testing raw source temperatures, the hour-of-day habit hypothesis and wet votes further out. It does not recreate historical publishes. The archive has temperature and precipitation. Wind comes from the much shorter operational record.

## Temperature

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

Beyond lead 16 the frozen store has no verified target for the as-issued replay. The machine output supplies every single-source comparison on its own paired rows. The accessible SWOB fixed-run experiment had 837 hourly pairs across 447 distinct valid hours and 19 issue dates after warm-up. Holding the model set and median operator fixed, the uncorrected MAE was 1.043 °C [1.88 °F], the pooled bias correction was 0.953 °C [1.72 °F], and the UTC-hour correction was 0.971 °C [1.75 °F]. Both fits used only eligible past dates. This controlled ablation uses the median and has no observation nudge or production daily weights.

## Precipitation

A wet event is at least 0.2 mm [0.008 in] of precipitation, including snow water equivalent. At hours 48 to 95 the published product groups three hour-ending amounts. A block needs all three gauge hours to be scored. The table reports the starting lead of each block. In the as-issued sample all 16 observed hours were dry. Near-term Brier scores from that one day cannot show wet-event reliability.

The archived SWOB observations span 30 October to 28 November 2026. Fit a separate nondecreasing linear calibration by lead block on earlier issues with *resolved targets* before the split. Clip fitted probabilities to the unit interval. The constant baseline is the wet frequency of that same training set. Test issues start 11 November. Lower Brier is better.

| Starting lead hours | Training pairs | Test pairs | Wet events | Raw Brier | Calibrated Brier | Constant Brier |
|---|---:|---:|---:|---:|---:|---:|
| 1 to 6 | 72 | 102 | 26 | 0.223 | 0.209 | 0.237 |
| 7 to 12 | 72 | 101 | 18 | 0.126 | 0.104 | 0.322 |
| 13 to 24 | 144 | 204 | 47 | 0.138 | 0.111 | 0.243 |
| 25 to 47 | 276 | 377 | 74 | 0.124 | 0.111 | 0.259 |
| 48 to 69 | 96 | 122 | 31 | 0.149 | 0.146 | 0.343 |
| 72 to 93 | 96 | 114 | 30 | 0.197 | 0.187 | 0.340 |

Reliability in the highest raw-probability bin for each block is shown below. The machine output includes all nonempty bins and their sample counts.

| Starting lead hours | Count with chance at least 80% | Mean raw chance | Mean fitted chance | Observed wet frequency |
|---|---:|---:|---:|---:|
| 1 to 6 | 36 | 94% | 90% | 50% |
| 7 to 12 | 14 | 98% | 91% | 86% |
| 13 to 24 | 38 | 94% | 75% | 76% |
| 25 to 47 | 44 | 94% | 80% | 75% |
| 48 to 69 | 32 | 94% | 88% | 72% |
| 72 to 93 | 33 | 96% | 91% | 58% |

The fitted scores improved across these blocks, but high probabilities still overcalled wet hours. A single autumn holdout gives little evidence about summer showers. This research fit never enters the publisher.

## Wind and feels like

The experimental fit uses the median error of the model-median 10 m wind against Forest Ave's two-minute mean, falling back to its ten-minute mean. Each observed hour enters once through the next-hour forecast. Fit separately at each issue from the preceding 30 days with at least 12 unique hours. Exclude future, late-processed or missing station values. A fit expires after 30 days and must match the place and station. Subtract the bias and floor speed at zero only when calculating feels like, with the displayed wind left at its original value. The switch is off by default.

Across 10 held-out forecast pairs, four issues and **four distinct observed hours**, wind MAE fell from **2.88 to 0.92 km/h [1.79 to 0.57 mph]**. Signed error fell from +2.88 to +0.41 km/h [+1.79 to +0.25 mph]. All targets were above freezing. The forecast feels-like MAE against the same formula evaluated with observed weather was **0.56 °C [1.01 °F]** with either method. This is a calculated station reference. Perceived temperature was not measured. The final fit used 16 unique hours and had a median error of +2.4 km/h [+1.5 mph]. [ECCC wind chill guidance](https://www.canada.ca/en/services/environment/weather/severeweather/wind-chill-index.html).

## Code and diff proof

`backend/scripts/hourly_backtest.py` handles issue replay, hourly temperature comparisons, the fixed-run experiment, wet-vote reliability and wind fitting. `backend/scripts/publish.py --hourly-wind-fit PATH` opts into a locally generated station fit for hourly and three-hour block feels like. The verification marker remains in beta. Production jobs receive no flag.

The default publisher ran at the same archived issue time on independent copies of the frozen store. Fresh nightly score construction and the daily backtest also ran on both revisions using the repository's seeded offline fixtures. Those fixture values are used only for byte comparison. Original pilot Previous Runs inputs are absent from the data branch.

| Byte-identical output | Bytes | SHA-256 |
|---|---:|---|
| `public/kitimat.json` | 22,584 | `34b12995b3aa1163e123492bbba4ce953cf90ab766002a58a53bd773aa255322` |
| `public/backtest/kitimat.json` | 13,045 | `f9e8a90b62bbea8b4003d20a5d3fd6b2b26a53f5efb014c515b9464cc1e8131d` |
| `scores.json` | 19,332 | `b833f8f772d6c87cdf4f0f1b28c07030cf347c2891b097573be5999a606919eb` |
| `data/backtest/kitimat.json` | 24,125 | `e56236849d2d959abbcb3482a0cf987733f4a56e24d0e745f742eb054d5cc86e` |

## Rerun

Run from this task branch with the complete Git history of the frozen data revision. The raw issue-state replay needs the original dated pull directories from that revision. Its store argument points to the directory containing `kitimat/`.

```sh
uv sync --frozen
mkdir -p data/cache/hourly-review/store
git archive 9621709fdcc2c2323b2f0736e74232ea3776c6b8 kitimat | tar -xf - -C data/cache/hourly-review/store
uv run python backend/scripts/hourly_backtest.py --store data/cache/hourly-review/store --data-ref 9621709fdcc2c2323b2f0736e74232ea3776c6b8 --write-wind-fit data/cache/hourly-review/wind.json > data/cache/hourly-review/results.json
uv run python backend/scripts/hourly_diff.py --store data/cache/hourly-review/store
uv run pytest -q -rs
```

## Decisions for the owner

- Keep the hourly temperature beta and collect additional issue days and seasons before changing the production correction. The one day of exact replay is inadequate to verify leads through 47 hours.
- Keep rain calibration in shadow until independent summer and wet-season samples show stable reliability at high probabilities.
- Leave the shelter correction off pending enough freezing, windy hours to evaluate actual wind chill. This station fit is specific to Forest Ave. Enabling it across the full hourly strip and three-hour blocks would extrapolate beyond the tested wind leads.
