# 4. Rain chance on days 10 to 14

> **Review (29 Nov 2026, merge audit).** Written by ChatGPT on `chatgpt/04-rain-chance` (`2305a21`). Merged: the per-place `experimental_long_rain_chance` key is set for no place, so nothing published changes (the default `0.5 * vote + 0.5 * normal` equals the old `(vote + normal) / 2` exactly in floating point); the merge proof (2,509 output files) is byte-identical to main.
> - Rerun: `rain_chance/long_rain_test.py` on data snapshot `9621709` reproduces both tables, the hour-ending sensitivity and all intervals. Station extract SHA-256 matches. 0 Open-Meteo calls.
> - Read with care: one station, 146 dates (Jul to Nov 2026), 2 to 3 models at days 10 to 13 and 1 at day 14 in this archive. The main interval only just excludes zero (upper end -0.00046) and includes zero under the hour-ending boundary. Supports a shadow trial, not a switch.
> - No shadow logging was built on this branch, despite the recommendation. None is needed: the normal-only candidate is the 1991 to 2020 wet-day share, a fixed function of the date, so it can be scored later against any saved publish (consensus log) without new logging.

**Prefer the calendar-day normal for a shadow trial. Keep the live switch off through the audit.** On 146 Kitimat target dates, the average Brier score across days 10 to 14 fell from 0.24866 with the shipped 50/50 formula to 0.23177 with the normal alone. Fitting the vote share each night scored 0.23361. The clearest case for the normal is days 13 and 14. Day 14 had a single model with usable precipitation in this archive.

## Results

These scores use the whole-percent chances the app displays. Each of the five leads has the same 146 dates, 61 wet. Each half has 73 dates. They share outcomes across leads, so 730 forecasts give 146 distinct weather days.

| Target dates in 2026 | Wet days / dates | Shipped | Normal only | Learned |
| --- | ---: | ---: | ---: | ---: |
| Jul 1 to Sep 11 | 22 / 73 | 0.23174 | 0.20681 | 0.21235 |
| Sep 12 to Nov 23 | 39 / 73 | 0.26557 | 0.25674 | 0.25488 |
| Full period | 61 / 146 | 0.24866 | 0.23177 | 0.23361 |

| Lead | Models available | Shipped | Normal only | Learned |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 2 to 3 | 0.23372 | 0.23177 | 0.22928 |
| 11 | 2 to 3 | 0.24288 | 0.23177 | 0.22954 |
| 12 | 2 to 3 | 0.23018 | 0.23177 | 0.23820 |
| 13 | 2 to 3 | 0.26382 | 0.23177 | 0.23569 |
| 14 | 1 | 0.27267 | 0.23177 | 0.23534 |

Across the full period, the paired change in Brier for normal minus shipped was −0.01688 (95% seven-day block bootstrap interval −0.03430 to −0.00046). Learned minus normal was +0.00184 (−0.00454 to +0.00830). Blocks resample consecutive target dates jointly across leads. This one-station, partial-year retrospective supports a shadow trial. There is little evidence that routinely fitting a vote share improves on the simpler normal. The shipped formula scored best at day 12.

For comparison with the earlier horizon study, splitting at October 1 also favored both candidates on average in both periods. July to September scored 0.23649 shipped, 0.21287 normal and 0.21755 learned. October to November 23 scored 0.26939, 0.26398 and 0.26097 respectively.

## Sensitivity to the precipitation boundary

For the proposed climate-day correction, the hour ending at 06 UTC belongs to the day that just closed. The replay moves that one hourly stamp across the boundary and recalculates the model votes and learned shares. The station observations, normal, forecast runs and 146 target dates are identical. The comparison still favors a shadow trial at days 13 and 14.

| With hour-ending totals | 50/50 | Normal only | Learned |
| --- | ---: | ---: | ---: |
| Days 10 to 14, Jul 1 to Sep 11 | 0.23210 | 0.20681 | 0.21228 |
| Days 10 to 14, Sep 12 to Nov 23 | 0.26388 | 0.25674 | 0.25468 |
| Days 10 to 14, full period | 0.24799 | 0.23177 | 0.23348 |
| Day 13, full period | 0.26438 | 0.23177 | 0.23623 |
| Day 14, full period | 0.26856 | 0.23177 | 0.23533 |

The pooled difference for normal minus 50/50 was −0.01622. Its 95% seven-day block bootstrap interval was −0.03361 to +0.00035, so the data also allow essentially no average improvement. The normal scored best on both days 13 and 14 in each half. Day 12 still favored 50/50.

## Method and evidence

This retrospective walk-forward study covers **Kitimat Forest Ave**. Each prediction uses precipitation from the saved deterministic 00 UTC runs at one fixed lead, the Kitimat Townsite 1991 to 2020 calendar-day wet frequency, and official Forest Ave climate-daily observations. A wet day means at least 1 mm (0.04 in) of total precipitation, including melted snow. The model sum uses the precipitation boundary on the base revision. The hour-ending sensitivity tests the proposed precipitation boundary from task 3.

The published comparison gives half the probability weight to the fraction of available models predicting a wet day and half to the normal. The normal-only candidate assigns all weight to the normal. The learned candidate fits one vote share per lead by minimizing squared probability error over the previous 60 calendar days. It clips the share to the interval from zero to one. The fitting window ends two target dates before initialization because the previous climate day is still open at 00 UTC. At least 20 matched target dates and a nonzero difference between the inputs are required. Otherwise the learned candidate uses the shipped blend.

The two candidates and the shipped formula use the same target dates. The main comparison uses whole-percentage chances as published. The script also prints continuous probabilities for comparison with the earlier horizon test. Brier score is mean squared probability error. Lower is better. The replay uses one archived forecast cycle per day. Live publication can combine different available cycles and stale-run exclusions. Station totals are the historical record as retrieved. The study enforces each climate day's completion cutoff but has no timestamps for when ECCC first posted or revised its observations.

## Reproduction

From this branch, with the standard project environment and the data snapshot available in the local Git object store:

```sh
mkdir -p data/cache/04-store
git archive 9621709fdcc2c2323b2f0736e74232ea3776c6b8 kitimat | tar -xf - -C data/cache/04-store
uv run python docs/research/rain_chance/long_rain_test.py --store data/cache/04-store
uv run python docs/research/rain_chance/long_rain_test.py --store data/cache/04-store --split 2026-10-01
uv run python docs/research/rain_chance/long_rain_test.py --store data/cache/04-store --hour-ending-rain
uv run python docs/research/rain_chance/long_rain_proof.py
uv run pytest -q
```

The script uses the committed two-column station extract by default. It covers April 1 to November 23, 2026, including two missing training totals. Its SHA-256 is `3b066cc68743787f06ed46b9b0875ec058ba72387d58572a61fc8eb29d611426`. The precipitation column uses millimetres (1 mm = 0.039 in) and preserves blank observations. To check against a fresh official download, pass the GeoMet climate-daily GeoJSON file with `--truth`. Select Forest Ave climate identifier `1064324` from April 1 through November 23, 2026. The store provides the actual archived runs and Townsite normal under `kitimat/single/` and `kitimat/history/`. Open-Meteo research calls used on this task were **zero**.

Data Source: Environment and Climate Change Canada. Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. The station extract selects date and precipitation from the official record. [Station observations](https://api.weather.gc.ca/collections/climate-daily/items?CLIMATE_IDENTIFIER=1064324&datetime=2026-04-01%2F2026-11-23&properties=LOCAL_DATE,TOTAL_PRECIPITATION&limit=300&sortby=LOCAL_DATE&f=json) and [ECCC licence](https://eccc-msc.github.io/open-data/licence/readme_en/).

Weather data by Open-Meteo.com. The archived hourly model forecasts are aggregated to climate days for this analysis. [Single Runs archive](https://open-meteo.com/en/docs/single-runs-api) and [licence terms](https://open-meteo.com/en/terms).

## Code and default-output proof

An optional per-place `experimental_long_rain_chance` accepts `normal` or `learned`. The option is absent in the checked-in place configuration. It affects rain chance from day 10. The beta daily condition also consumes this chance and can change if the option is enabled. With no normal the publisher uses the existing model vote. With no model forecast it retains the existing missing-value behavior. Learned mode adds a vote share to the nightly scores for these leads and works with older score files through the fallback.

`long_rain_proof.py` compares the base revision `088938d` with this branch. It publishes from independent copies of the same real snapshot at a fixed time, then runs the nightly scoring entry point and regenerates score ingredients and the backtest card on an identical deterministic test fixture. The original long Previous Runs pilot cache is absent from the code and data snapshots. The fixture rerun checks that computation while the real publish checks the exact card served to clients.

| Output compared | Bytes on both revisions | SHA-256 on both revisions |
| --- | ---: | --- |
| Actual place file | 22,580 | `8511a0f2950e83f4b014de6a540c4c47a20f7f63afffd914357aa18498c748e1` |
| Actual published backtest | 13,045 | `f9e8a90b62bbea8b4003d20a5d3fd6b2b26a53f5efb014c515b9464cc1e8131d` |
| Complete regenerated nightly scores, fixture | 8,947 | `f90bbec5e87bfc07b86a28b217c6e906a8a4c48ab9e20525e7f2225509462399` |
| Regenerated score ingredients, fixture | 13,137 | `afdd565070adb3840432343826e28273ec87eb34f74389f6d1fef9262646a6d2` |
| Regenerated backtest, fixture | 7,800 | `20da5c56148a998fb891773d778169a580c2ff6a03a6fb1cfd5112aa3a379072` |

The fixture has no live issues. The three live CSV outputs contain matching headers only. The proof prints each hash.

The branch suite passes 288 tests and skips two existing tests that require the original Previous Runs pilot cache. Added cases check date cutoffs, sample size, bounds, missing and equal votes, score compatibility and day-by-day publisher behavior.

## Decisions for the owner

1. Authorize a shadow comparison of the normal-only candidate, with days 13 and 14 reviewed separately. Keep publishing the current blend until winter coverage and fixed-issue results justify a switch.
2. If the climate-day correction is adopted, score the shadow trial using hour-ending precipitation. Check the beta condition labels alongside the displayed chances before enabling a new rule.
