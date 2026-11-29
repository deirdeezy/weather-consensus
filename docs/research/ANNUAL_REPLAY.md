# Reproducing the annual Kitimat Tested card

> **Review (29 Nov 2026, merge audit).** Written by ChatGPT on `chatgpt/03-batch2` (`68d1dd6`). Checked offline: all nine model fingerprints below match the original pilot cache already in `data/cache/prev`, and the regenerated card's SHA-256 (`78e0cd97...`) matches `data/backtest/kitimat.json`. The recovery itself was unnecessary for this repo (the inputs were never lost here, only absent from ChatGPT's environment) and cost up to 1,447 weighted calls by its own conservative count, 328.5 confirmed.

**The regenerated Tested card is byte-identical to the committed card.** A fresh run of the baseline CLI returned the same SHA-256, `78e0cd97790d9780f7485e242a1d912382a9d2fc7fab9cf779cd27b04f5a2ee6`. Day-one high MAE was 1.004 °C [1.81 °F], low MAE was 1.008 °C [1.81 °F], and rain Brier was 0.092. Day-one high had 285 scored dates. The blend recorded lower temperature MAE than individual sources in all 108 reported comparisons. These are the historical hour-mixed inputs. The fixed-vintage experiment separately found 103 of 104 comparisons favoured the blend.

With the recovered inputs, all **280 baseline backend tests passed**, with zero skips or failures. These include the live-score versus backtest check and the comparison of a regenerated card to the original tracked file. Both previously required a missing pilot cache. The branch helper's two fingerprint and input-integrity tests also passed.

## Inputs and timing

This retrospective check uses the original scorer and its committed card at `088938db02eb09fc67a5df690be4ed2f288881e6`. The target is the annual card with a November 2025 warm-up. The separate January 2024 multi-year experiment and the fixed-vintage experiment in the companion report use different inputs.

- **Forecasts.** The baseline requests Kitimat at 54.0536° N, 128.6336° W and 98 m [322 ft], in UTC. It retains the nine pilot model identifiers in `config/sources.json`. Each model file has 8,760 hourly timestamps from 1 November 2025 at 00 UTC through 31 October 2026 at 23 UTC. Each timestamp has seven previous-day lead fields for temperature and seven for precipitation. JSON nulls remain missing. An archived Previous Runs day fixes the age of each forecast hour and can use multiple initialization times within a climate day. [Open-Meteo Previous Runs](https://open-meteo.com/en/docs/previous-runs-api).
- **Observations.** ECCC GeoMet climate-daily supplied 365 distinct dates for Kitimat Forest Ave, station 1064324. The station ID was checked on each feature. The score uses daily maximum temperature, minimum temperature and total precipitation. [ECCC climate-daily](https://api.weather.gc.ca/collections/climate-daily).
- **Scoring window.** The original scorer uses 1 January 2026 as the first eligible evaluation day. Its climate day groups hourly values from 06 UTC to the next 06 UTC and needs at least 22 temperature hours. The 31 October climate day ends after the annual response stops, so the final scored day is 30 October. The source and calibration availability rules can also drop dates within that window. Missing fields are material. For example, a source may have no reported values at its longest leads even when the timestamps are present. Hold the baseline code revision fixed when comparing outputs.

## Reproduce

From the task branch, export the original code to the ignored cache and run its test suite before regenerating its tracked card. These commands assume the environment from `uv sync --frozen` at the task-branch root. The helper checks model units, array lengths, UTC timestamps, station identifiers and dates. By default it runs offline. The fetch option requests missing inputs sequentially and records the charge headers and failures in the specified cache.

```sh
uv sync --frozen
baseline=data/cache/annual-pilot-088938d
mkdir -p "$baseline"
git archive 088938db02eb09fc67a5df690be4ed2f288881e6 | tar -xf - -C "$baseline"
uv run python docs/research/batch2/annual_pilot.py --cache "$baseline/data/cache" --fetch
uv run python docs/research/batch2/annual_pilot.py --cache "$baseline/data/cache"
pilot_python="$(pwd)/.venv/bin/python"
(
  cd "$baseline"
  "$pilot_python" -m pytest -q -rs
  "$pilot_python" backend/scripts/backtest.py
)
git show 088938db02eb09fc67a5df690be4ed2f288881e6:data/backtest/kitimat.json > "$baseline/data/cache/reference-card.json"
uv run python docs/research/batch2/annual_pilot.py --cache "$baseline/data/cache" --compare-cards "$baseline/data/backtest/kitimat.json" "$baseline/data/cache/reference-card.json"
cmp "$baseline/data/cache/reference-card.json" "$baseline/data/backtest/kitimat.json"
```

The fingerprints below use the time axis and numerical arrays read by the scorer. They exclude generation time, transport format and other response metadata. The hourly arrays are sorted by field name and preserve chronological order and missing values. The daily rows are sorted by local date. All finite numeric values are normalized to floating point before computing SHA-256.

| Model input | Successful weighted units, rounded | SHA-256 |
|---|---:|---|
| `ecmwf_ifs` | 36.5 | `6cf01081b97600cab760124e2efed5c1eaee2c113d86701bc0d7a3c85e42903a` |
| `ecmwf_aifs025_single` | 36.5 | `bcc1901abcfe4977a222f63581189b270a5cd6cde29c0fa02d35aac9bc9258f6` |
| `gfs_seamless` | 36.5 | `3df6d39dbe5e45722ac92103d2c6887f8ac841a4b6fd94e6be2c9cbbf07fc4ba` |
| `gem_seamless` | 36.5 | `8c993043bfc297a0c32adc138e9f158e72e1b60d96167e0069b835e354331538` |
| `icon_seamless` | 36.5 | `c32fc75c235c5c1121b660ce887c9205f032d17030364a1285950deb526f7e2f` |
| `ukmo_seamless` | 36.5 | `32ba0e318b1a8b3b8e60202f05890df71bb019b06dc9a01073ea386f59eecb88` |
| `jma_seamless` | 36.5 | `6f6585e8cba230354d84546f6008247e86203fb1b5582080e45b48740467e0ed` |
| `cma_grapes_global` | 36.5 | `2e48ac1ca2c17f8443b45fa111cd00de0fa323e6308967f21abaa188e2e3dae0` |
| `meteofrance_seamless` | 36.5 | `b2e1b5cf9056406984fff70d935d1bd55fe9385ef33c931e9fad683ed1f6e8db` |

ECCC daily numerical input SHA-256 is `04dc2b115f1f9af2b5eb182e7123cce1887b460d7822787b1ed231ab80340dee`.

## Provider calls

The annual CLI recovery ran on 29 November 2026 UTC. Eight single-model annual responses reported exactly 36.5 units each in `X-RateLimit-Cost`. AIFS required six successful requests. The three 92-day intervals reported 9.2 each, two 30-day intervals reported 2.9999998 each, and the last 29 days reported 2.8999999. Together, the successful CLI charges round to **328.5 units**. An AIFS annual timeout and a timeout covering 4 August to 31 October returned no billing header. Counting reserves of 50 and 10 units respectively yields **388.5 units** for CLI recovery work. Both checks and the full annual backtest use cached files and make zero forecast calls.

Earlier browser attempts did not produce a retained annual model file. Estimates were 328.5 units for nine-model JSON, 73 for two-model JSON and 328.5 for CSV, totalling 730 unconfirmed units. A possible separate documentation preview could add up to 328.5 units. The conservative maximum for browser attempts plus CLI recovery is therefore **1,447 units**. The matched fixed-vintage task has a separate reservation of up to 314.3 units. The observed charge headers establish only the successful CLI total. [Open-Meteo call weighting](https://open-meteo.com/en/pricing).

## Decisions for the owner

Keep the annual card reproduction and the fixed-vintage comparison as separate checks. Cite the place, tested dates, metric and comparison method wherever these results appear.

Weather data by Open-Meteo.com. Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. [Forecast licence](https://open-meteo.com/en/licence) and [ECCC licence](https://eccc-msc.github.io/open-data/licence/readme_en/).
