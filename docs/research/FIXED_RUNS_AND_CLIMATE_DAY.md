# Daily verification and the ECCC climate day

> **Review (29 Nov 2026, merge audit).** Written by ChatGPT on `chatgpt/03-batch2` (`68d1dd6`).
> - Corrected: the opening line called the card wording an "owner decision". It was ChatGPT's recommendation; the owner kept the Tested card wording exactly as it is.
> - Checked from the committed tables: 103 of 104 fixed-run source comparisons won (87 intervals above zero) and 108 of 108 hour-mixed (96), day 1 high 1.030 (fixed) and 0.916 (mixed). Not rerun: that needs about 100 or more new weighted calls.
> - Left out of the headline counts: the plain equal-weight average beat the blend on day 7 highs in both archives (and day 6 highs on fixed runs), within noise. The live backtest shows the same at day 7.
> - The two switches were split at merge and measured on the pilot backtest: see `CLIMATE_DAY_SWITCHES.md` (freshest day helps slightly everywhere; hour-ending rain does not help).
> - API use: up to 314.3 weighted calls, made from a browser without billing headers, so not confirmed.

**ChatGPT's recommendation (not an owner decision; the owner kept the Tested card wording as it is, 29 Nov 2026).** Use “closer on average in testing” on the Tested card. A fixed-run replay at Kitimat favoured the blend for 103 of 104 temperature comparisons. GEM's day-seven highs had a slightly smaller average error than the blend. Run the climate-day change in shadow scoring before switching the public daily forecast.

## What was tested

The test uses the saved 00:00 UTC initialization for each model and issue date. Each target's high, low and precipitation come from that one model run. Previous Runs instead fixes the lead of each individual hour, which can combine several later initializations in a single daily high or low. Each blend uses its own forecasts and strictly earlier station days for the 30-day bias and 60-day weights. Dates with missing observations stay on the calendar when forming both windows. [Previous Runs](https://open-meteo.com/en/docs/previous-runs-api) and [Single Runs](https://open-meteo.com/en/docs/single-runs-api).

**Evidence:** retrospective backtest at one station, Kitimat Forest Ave (1064324). Fixed-run warm-up begins in April. The test covers 1 July to 30 October 2026. The saved archive records initialization time. Historical delivery and station posting times are unavailable, so this tests a hypothetical daily issue using that initialization. The saved morning/evening publication ledger had zero high forecasts paired with station truth through 27 November.

## Tested card

| Backtest | Day-one high MAE | Day-one low MAE | Temperature comparisons won |
| --- | --- | --- | --- |
| Published Previous Runs card, Jan to Oct | 1.004 °C (1.81 °F) | 1.008 °C (1.81 °F) | 108/108 |
| Previous Runs, matched Jul to Oct dates | 0.916 °C (1.65 °F) | 0.846 °C (1.52 °F) | 108/108 |
| Fixed 00:00 UTC runs, Jul to Oct | 1.030 °C (1.85 °F) | 0.825 °C (1.49 °F) | 103/104 |

On the same 122 days, switching to a fixed initialization increased day-one high MAE by 0.115 °C (0.21 °F), paired 95% interval 0.041 to 0.189 °C (0.07 to 0.34 °F). It reduced low MAE by 0.020 °C (0.04 °F), interval 0.0003 to 0.0413 °C (0.0005 to 0.0743 °F). The mixed-run comparison had 96 of its 108 individual temperature intervals above zero. The calendar-matched method comparison includes different forecast horizons and missing source coverage under each archive. The original card's January start also changes the season mix.

Each fixed-run comparison uses the dates when the station, blend and individual source all have a value. Counts range from 64 to 122. Individual 95% circular moving-block bootstrap intervals used 4,000 draws of seven consecutive calendar days with seed 302. A positive interval means lower mean absolute error for the blend. Of 104 high/low pairs, 87 intervals were entirely positive. These are individual intervals, with no multiple-comparison adjustment.

On 122 paired day-one forecasts, ECMWF IFS alone averaged 1.325 °C (2.38 °F) high error and 0.976 °C (1.76 °F) low error. The blend's paired improvements were 0.294 °C (0.53 °F), 95% interval 0.103 to 0.499 °C (0.19 to 0.90 °F), and 0.151 °C (0.27 °F), interval 0.029 to 0.272 °C (0.05 to 0.49 °F). On day-seven highs, GEM recorded 2.019 °C (3.63 °F) against 2.028 °C (3.65 °F) for the blend on 64 days. The paired interval included a win in either direction.

Full per-source sample sizes and uncertainty are in [fixed runs](batch2/results/fixed_comparisons.csv), [mixed runs](batch2/results/mixed_comparisons.csv), [corrected precipitation](batch2/results/fixed_corrected_comparisons.csv), and [paired changes of method](batch2/results/paired_methods.csv). In the paired-method file, `consensus` is the fixed-run MAE, `comparator` is the named alternative, and `improvement` is comparator minus fixed. A zero pair count leaves error and interval columns blank for that source and lead. Temperature errors are in °C and precipitation errors in mm.

## Climate-day changes

- `score.py --freshest-day` (originally part of a single `--climate-day-fix` switch, split at merge) extends the Previous Runs request through the UTC issue date. Training still hides observations from the issue date onward. On the 30 October issue probe, the old cutoff supplied only 18 hours for 29 October, below the 22-hour minimum. The corrected request supplies all 24. The saved IFS example then yields a 6.5 °C high (43.7 °F), a −1.1 °C low (30.0 °F) and 0 mm (0 in) of precipitation. These are forecast values used in the test of coverage.
- `score.py --hour-ending-rain` (the other half of the split switch): for the daily model amount and wet-day chance, precipitation labelled 06:00 UTC covers 05:00 to 06:00. The corrected daily sums use interval ends from 07:00 through 06:00 the next day. Temperature remains instantaneous from 06:00 through 05:00 the next day. Training from Previous Runs, Single Runs, stored live source scoring and publication all use the same rain convention when enabled. The saved scores record the mode, and changing modes invalidates a same-day scoring skip. [Open-Meteo variable definitions](https://open-meteo.com/en/docs) and [station observations](https://api.weather.gc.ca/collections/climate-daily).
- On fixed runs, day-one precipitation MAE changed from 2.535 to 2.594 mm (0.100 to 0.102 in). The paired increase was 0.059 mm (0.002 in), with a 95% interval of −0.025 to 0.162 mm (−0.001 to 0.006 in). The day-three increase was 0.063 mm (0.002 in), interval 0.005 to 0.130 mm (0.0002 to 0.005 in). Temperature forecasts in this full-run test were identical under both accumulation conventions. Changing a scoring boundary matches the physical interval but does not establish an accuracy gain. Task 4 contains a companion long-lead sensitivity run at `2305a21`.

## ECMWF provenance

The first repository revision (`df79e44`) names `ecmwf_ifs` in the deterministic pool. It records a multi-year training-window experiment, but has no model-by-date manifest or raw response for early 2024. The card's own artifact separately records its warm-up starting 1 November 2025 and scoring starting 1 January 2026.

A fresh Kitimat Previous Runs query for `ecmwf_ifs / temperature_2m_previous_day1` returned zero finite hourly values on 30 September 2025 and 24 each on 1 and 2 October. The first finite timestamp in this probe was 1 October at 00:00 UTC. This independently confirms the boundary reported in the earlier multi-year field scan.

The changeover to openly available full-resolution IFS coincides with 1 October 2025. Open-Meteo also offers the coarser IFS 0.25° product and a separate Single Runs archive. Neither fact identifies what the original multi-year pilot used in early 2024. Retain that provenance as unresolved until the original input responses or request manifest are available. [ECMWF model history and products](https://open-meteo.com/en/docs/ecmwf-api), [archive documentation](https://open-meteo.com/en/docs/single-runs-api), and the repository's variable-level checks in `docs/research/HOURLY_AND_CONDITIONS.md`.

## Rerun

1. From this branch, prepare the locked environment with `uv sync --frozen`. Extract the read-only data snapshot into an empty ignored cache directory.

   ~~~sh
   mkdir -p data/cache/batch2-snapshot
   git archive 9621709fdcc2c2323b2f0736e74232ea3776c6b8 kitimat | tar -x -C data/cache/batch2-snapshot
   ~~~

2. Fetch missing inputs. The downloader uses the approved Kitimat point and station, makes sequential requests and prints cached filenames and available provider usage headers. The three inputs are daily ECCC observations, the IFS archive-boundary probe and the mixed-run temperature history.

   ~~~sh
   uv run python docs/research/batch2/batch2_inputs.py data/cache
   ~~~

3. Generate per-source and per-method metrics, including common-date coverage, MAE differences and bootstrap intervals.

   ~~~sh
   uv run python docs/research/batch2/batch2.py --store data/cache/batch2-snapshot \
     --observations data/cache/daily_1064324.json --previous data/cache/previous_combined.json \
     --ifs-probe data/cache/ifs_boundary.json --out data/cache/batch2
   uv run python docs/research/batch2/batch2_proof.py
   uv run pytest -q
   ~~~

The byte proof regenerates outputs at the same clock from base `088938d` and the candidate. It uses actual saved inputs for publication and deterministic fixtures for nightly scoring and reconstruction of the backtest. All eight pairs match. The snapshot place SHA-256 is `8511a0f2950e83f4b014de6a540c4c47a20f7f63afffd914357aa18498c748e1`, the public backtest SHA-256 is `f9e8a90b62bbea8b4003d20a5d3fd6b2b26a53f5efb014c515b9464cc1e8131d`, and the nightly fixture scores SHA-256 is `f90bbec5e87bfc07b86a28b217c6e906a8a4c48ab9e20525e7f2225509462399`. The script prints hashes for the other five pairs.

## Checks and calls

- Full candidate suite: 284 passed, 2 skipped. The base suite had 278 passed, 2 skipped. All six task regression tests pass. They cover closing-hour rain, unchanged temperature timing, the nightly URL in both modes, eligibility for same-day reruns, the published daily amount after switching conventions, paired-date masking and deterministic intervals. The byte proof above runs independently.
- This continuation attempted one nine-model temperature/precipitation query (estimated 192.6 weighted units), one IFS-only query (21.4), and three small IFS probes (1 each) that did not return usable data. The successful temperature-only query used an estimated 96.3 units and the successful IFS boundary probe 1. Total conservative reservation **314.3 weighted units** including unsuccessful attempts. Provider billing headers were unavailable through the browser. Requests were sequential. All station observations and 00:00 UTC model runs were reused for offline reruns, including a check of all three cached downloads with zero further requests.

## Decisions for the owner

1. ~~Approve the narrower card wording~~ Declined by the owner (29 Nov 2026): the Tested card wording stays exactly as it is.
2. Run the optional boundary convention in a separate scoring store before enabling it for the public daily forecast. Keep both published and comparison stores on their matching scoring convention.
3. Retain the multi-year pilot as descriptive history until the original ECMWF input provenance can be inspected.

Weather data by Open-Meteo.com. Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. [Open-Meteo pricing and attribution](https://open-meteo.com/en/pricing) and [ECCC data licence](https://eccc-msc.github.io/open-data/licence/readme_en/).
