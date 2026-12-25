# Algorithm

Per place, per lead day (1 to 14), per variable. Evidence labels: **backtest** = our own test on Kitimat history in this repo (one station; strong for Kitimat, unproven elsewhere until each place is tested).

## Steps
1. **Pull** the newest run of every source: 9 deterministic models and 3 ensembles (ECMWF ENS, NOAA GEFS, ECCC GEPS). Ensembles are stored and scored but get no weight yet (step 7).
2. **Daily values**: hourly to daily on the ECCC climate day (UTC minus 6 h; a day needs 22 of 24 hours). `wxc/daily.py`
   - **Searched places** (25 Dec 2026, `wxc/placeday.py`, `web/js/point/core.js`, `ClimateDay.swift`; shared cases in `tests/fixtures/region/days.json`): the place's own day. British Columbia keeps the ECCC climate day, 06 to 06 UTC ([ECCC glossary](https://climate.weather.gc.ca/glossary_e.html)), so a searched place matches the published ones nearby. United States: midnight to midnight local standard time all year, the day US highs and lows are recorded on ([NWS](https://www.weather.gov/lot/weather_observations_faq)); while daylight time is on, that runs 1 am to 1 am on the clock. Everywhere else: the calendar day, 23 or 25 hours long when the clocks change. A day still needs 22 hourly values. Days are cut on whole UTC hours, so where the offset has a half hour the day starts up to an hour late.
   - **Published places** (the 12 in `config/`, including Yuma and Ottawa) keep the climate day: their scores and history are built on it.
3. **Habit fix**: subtract each source's average error over the last 30 days. Only days already verified at issue time count (window ends lead + 1 days before the target).
4. **Weights**: inverse of each source's mean squared error over the last 60 days, after the habit fix. Normalise to 100%. Guardrails: floor 2%, cap 35%. A late source's share is split among the rest. `wxc/consensus.py`
5. **Consensus** = weighted sum of habit-fixed forecasts.
6. **Precipitation** (adaptive from 23 Dec 2026): amount weighted by inverse 60-day squared error with the same guardrails, leaving out a source while it misses more than twice as badly (squared) as the median source, days 1 to 5; then corrected for excess rain on eligible days (below). Days 6 on: inverse 60-day mean absolute error. Chance of precipitation = share of sources forecasting 1 mm or more, each vote weighted by that source's own 60-day record of wet or dry, days 1 to 7.
7. **Days 8 to 14**: the deterministic models' archived 16-day runs (Open-Meteo Single Runs, 00 UTC, from 2 Apr 2026) plus the 1991 to 2020 normal (Kitimat Townsite daily records, +/- 7 calendar days) as one more source with its own habit fix and weight. Same habit fix, weights and guardrails as days 1 to 7, so the normal's share grows by itself as the models lose skill. Set by the horizon test (below):
   - Highs and lows: the normal joins from day 8.
   - Precipitation amount: the normal joins from day 10.
   - Chance of precipitation from day 8: average of the sources' share and the normal wet-day share.
   - Ensembles: Open-Meteo keeps no history of past ensemble runs, so they have no track record yet. They are pulled, stored and scored on every refresh from 25 Nov 2026 and join only after 60+ days of our own record and a backtest that shows they help. `wxc/horizon.py`
8. **Certainty** = chance the day's high is within 2 deg C: Normal error with sigma = 1.25 x the consensus's own recent average miss at that lead, times (today's source disagreement / usual disagreement) ^ 0.25. Shown and published at most 99% (owner decision 6 Dec 2026, to-do #100): no forecast is certain. `wxc/certainty.py`
9. **Nightly**: score yesterday against the station, update habit fixes and weights. **Hourly**: rebuild when any source posts a new run.

## Rain amount correction (5/15 ordinary, 18 Dec 2026)

**Replaced on 23 Dec 2026** by rule W, "Rain and snow water by kind of day" below. Kept here as the record; `rain_trim` still switches the correction on and off.

With `rain_trim` on, fully gauge-scored places can reduce excess rain on days 1 to 5. Version one cut average error by 14% but failed because it reduced heavy and cold forecasts too much.

For each lead, use the 120 calendar days before issue. Pair the gauge with the uncorrected Previous Runs consensus A below 15 mm (0.59 in) when the median raw source midpoint T exceeds 1 °C (33.8 °F). Divide the gauge sum plus 30 mm (1.18 in) by the forecast sum plus the same amount. Limit this factor f to 0.5 through 1, using 1 below 20 pairs. The archive miss still measures A.

Multiply the current A by `1 - (1 - f) × r × c`. The rain taper r falls linearly from 1 at 5 mm (0.20 in) to 0 at 15 mm. The temperature taper c rises linearly from 0 at 1 °C to 1 at 3 °C (37.4 °F). Both stay at their endpoints outside those ranges. Missing T or A at or below zero leaves A unchanged. Chance and Certainty stay unchanged.

[Version two results](research/rain_amount/results_v2.md) cover 16,535 forecasts at 11 stations over two winters. Mean absolute error fell 5.111%, from 2.032 to 1.928 mm (0.080 to 0.076 in). Forecast over gauge fell from 1.3026 to 1.2221. Heavy-day error rose 1.156% and cold-day error fell 0.294%. Gauges can undercatch in wind and snow. These are winter replay results. Live targets use the latest available runs.

## Cold nights in coastal mountain valleys (19 Dec 2026)

With `valley_lows` on in `config/sources.json` and on the place, days 1 to 5 ease the habit fix on freezing lows. The habit fix learned on mild nights was pushing freezing nights too cold.

Let R be the weighted low before the habit fix (same weights) and S the weighted low after it. When R is above S, the low becomes `R - k x (R - S)`, where k falls linearly from 1 at R = 0 °C (32 °F) to 0 at -5 °C (23 °F) and stays 0 below. Otherwise S stands. Highs, weights and Certainty are unchanged.

**Which places:** BC coast side of the Coast Mountains, valley floor at 250 m (820 ft) or lower, ground 900 m (2,950 ft) or more above the station within 10 km (6 mi), and scored against one station. Of the live places: Kitimat and Squamish. Terrace fits the map but is a town average, so it is left out.

**Evidence:** [four stations never scored before](research/cold_lows/results_valleys.md), two winters. Average miss on freezing nights fell 14%, from 2.50 to 2.15 °C (4.5 to 3.9 °F), and all four stations improved. Frosts called stayed at 79.9%. The same rule [failed as a rule for everywhere](research/cold_lows/results.md), so it must not be switched on elsewhere without a new test.

**Rollback:** set `"valley_lows": false` in `config/sources.json`. The evening and morning ledger keeps each low before easing.

## Half the cooling on lows (BC, 20 Dec 2026)

On fully scored days 1 to 5, use the same weights for the raw low R and the habit-corrected low S. If S < R, use `R - (R - S) / 2`. Otherwise keep S. Valley easing, where enabled, runs next using the original R. Partial and unverified places keep their existing forecasts. **Opt-in per place** (`"half_cooling_lows": true` on the place): it is on for the BC station towns published by Stage A (`backend/scripts/stage_a.py`, docs/research/STAGE_A.md) and off for the 12 places in `config/places.json`, because Kitimat's long backtest below got worse. `"half_cooling_lows": false` in `config/sources.json` turns it off everywhere (rollback).

[BCWIDE2](research/bc_wide2/results.md) scored 44 held-out stations without valley easing. Lows MAE was 1.555 °C (2.800 °F) for the plain average and 1.290 °C (2.322 °F) for the weighted forecast with half cooling.

**Kitimat exceeded the 0.02 °C regression limit, so the flagship places stay off (lead decision under the owner's go-ahead, 20 Dec 2026).** With valley easing in both runs, lows MAE rose 0.041 °C. The day 1 high stayed byte-identical. The pilot covers 1 Jan to 30 Oct 2026.

| Kitimat MAE (°C) | Rows | Before | After |
| :--- | ---: | ---: | ---: |
| Day 1 high | 285 | 1.004 | 1.004 |
| Lows 1 to 5 | 1,429 | 1.106 | 1.147 |
| Lows 1 to 5 with R below 0 °C (32 °F) | 231 | 1.533 | 1.476 |
| Lows 1 to 5 without valley easing | 1,429 | 1.141 | 1.160 |

Terrace is partial. Its 160 saved issue rows with observed lows on leads 1 to 5 (30 Nov to 17 Dec 2026) give 1.359 °C either way. Lakelse Lake and MK Bay Marina have no truth station to measure MAE. All three had identical forecast and ledger bytes in the publish test.

```sh
uv run python backend/scripts/backtest.py --valley
uv run python backend/scripts/backtest.py --valley --half-cooling
uv run python backend/scripts/backtest.py
uv run python backend/scripts/backtest.py --half-cooling
uv run python -c 'import pandas as pd; t=pd.read_csv("data/store/terrace/live_issues.csv"); print((t.low-t.obs_low).abs()[t.lead.between(1,5)].agg(["count","mean"]))'
```

## Evidence (backtest, Kitimat Forest Ave, scored 1 Jan to 30 Oct 2026)
Reproduce with `uv run python backend/scripts/backtest.py`. The last scored day is 30 Oct 2026: the cached forecasts end at 23:00 UTC on 31 Oct, short of the 31 Oct climate day (it runs to 06 UTC on 1 Nov, and a day needs 22 of 24 hours); Nov and Dec 2025 only warm up the rolling windows. The script also writes `data/backtest/kitimat.json` (committed), which `publish.py` puts in the place file as `backtest` for the Consensus tab's "Tested on real Kitimat weather" card. Every number there is from this script.

Each single source alone vs the Consensus (added 27 Nov 2026; same script, same scored days per pair, raw source forecast, the Consensus rebuilt with past data only): the Consensus has the lower average miss against every source at every lead 1 to 7 for highs and for lows (108 pairs, no exception). Precipitation amount: lower in 50 of 54 pairs; not lower for UK Met Office at day 1 (2.587 vs 2.499 mm), ECMWF at day 3 (3.595 vs 3.477), UK Met Office at day 3 (3.690 vs 3.675) and NOAA GFS at day 7 (4.796 vs 4.715). The app's tested card claims highs and lows only.

| Day | High: Consensus | ECMWF | Equal weights | Low: Consensus | ECMWF |
|---|---|---|---|---|---|
| 1 | 1.00 | 1.42 | 1.20 | 1.01 | 1.47 |
| 2 | 1.14 | 1.46 | 1.27 | 1.03 | 1.55 |
| 3 | 1.23 | 1.58 | 1.34 | 1.09 | 1.61 |
| 4 | 1.43 | 1.72 | 1.47 | 1.27 | 1.70 |
| 5 | 1.51 | 1.84 | 1.57 | 1.31 | 1.85 |
| 6 | 1.77 | 2.13 | 1.79 | 1.47 | 2.12 |
| 7 | 2.15 | 2.43 | 2.10 | 1.61 | 2.28 |

Average miss in deg C (1 deg C = 1.8 deg F).

- Day 7: equal weights edges the Consensus (high 2.10 vs 2.15, low 1.60 vs 1.61). Track record matters less a week out. Idea to test in stage 1: blend toward equal weights as lead grows.
- Chance of precipitation, day 1: Brier score 0.092 vs 0.240 for climatology (lower is better).
- Guardrails (2% / 35%): identical highs; lows within 0.007 deg C. Kept as protection.
- Training window (day 1 high / low): 30 days 1.00 / 1.06; 60 days 1.00 / 1.07; 365 days 1.00 / 1.09; all history 0.98 / 1.08; best single model 1.08 / 1.21; equal weights 1.18 / 1.24. The gain comes from weighting, not long history (multi-year pilot, Jan 2024 to Oct 2026).
- Climate-day offset: -5 and -6 h within 0.02 deg C after the habit fix; -6 h best for chance of precipitation. -1 to -4 h clearly worse for highs.

### Certainty check
| Certainty said | Days | Came true (high within 2 deg C) |
|---|---|---|
| under 50% | 112 | 47% |
| 50 to 60% | 226 | 58% |
| 60 to 70% | 405 | 68% |
| 70 to 80% | 644 | 76% |
| 80 to 90% | 392 | 86% |
| 90%+ | 213 | 91% |

- Honest on average: says 73%, comes true 74% (highs, leads 1 to 7). Slightly cautious at days 1 to 3.
- Sigma factor: 1.15 to 1.2 fit marginally better in-sample; 1.25 kept (cautious, gain tiny).
- Disagreement term (exponent 0.25): small gain (Brier highs 0.1796 to 0.1792; lows 0.1427 to 0.1388). Exponent 0.5 hurt highs.
- **Limitation**: within one lead day, Certainty barely beats a fixed rate for that lead. It tells you how far ahead you can trust the forecast, honestly, but does not yet pick out individual shaky days well. Candidate fix for later: ensemble spread. Test before shipping.

## Days 8 to 14: horizon test (backtest)
Reproduce with `uv run python backend/scripts/horizon.py`. Kitimat Forest Ave, scored 1 Jul to 23 Nov 2026 (127 to 146 days per lead; summer and fall only, one station). History: Open-Meteo Single Runs, 00 UTC, from 2 Apr 2026 (2,069 runs; 55 runs Open-Meteo does not have). Days 1 to 7 here come from Single Runs, not Previous Runs, so they differ a little from the main table above. Consensus = models only for days 1 to 7, models plus the normal from day 8 (what ships). Normal alone = the normal with its own 30-day habit fix. Average miss in deg C (1 deg C = 1.8 deg F).

Highs (Certainty shown for days 8 to 14):

| Day | Days scored | Consensus | Best single model (hindsight) | Normal alone | Certainty said | Came true |
|---|---|---|---|---|---|---|
| 1 | 146 | 1.02 | 1.19 (GEM) | 3.16 | | |
| 2 | 146 | 1.16 | 1.47 (ECMWF IFS) | 3.20 | | |
| 3 | 146 | 1.28 | 1.69 (UKMO) | 3.22 | | |
| 4 | 146 | 1.56 | 1.98 (UKMO) | 3.23 | | |
| 5 | 146 | 1.86 | 2.21 (ECMWF AIFS) | 3.24 | | |
| 6 | 146 | 2.16 | 2.31 (ECMWF AIFS) | 3.25 | | |
| 7 | 146 | 2.39 | 2.64 (ECMWF AIFS) | 3.27 | | |
| 8 | 146 | 2.57 | 2.76 (ECMWF IFS) | 3.28 | 45% | 42% |
| 9 | 146 | 2.94 | 3.26 (ECMWF AIFS) | 3.27 | 40% | 40% |
| 10 | 143 | 3.05 | 3.39 (ECMWF AIFS) | 3.26 | 37% | 39% |
| 11 | 139 | 3.16 | 3.50 (ECMWF AIFS) | 3.25 | 37% | 40% |
| 12 | 135 | 3.33 | 3.82 (ECMWF AIFS) | 3.14 | 35% | 33% |
| 13 | 131 | 3.40 | 3.79 (ECMWF AIFS) | 3.13 | 33% | 37% |
| 14 | 127 | 3.59 | 4.04 (ECMWF AIFS) | 3.13 | 33% | 32% |

Lows:

| Day | Days scored | Consensus | Best single model (hindsight) | Normal alone |
|---|---|---|---|---|
| 1 | 146 | 0.82 | 0.96 (ECMWF IFS) | 1.98 |
| 2 | 146 | 0.79 | 1.06 (ECMWF IFS) | 2.00 |
| 3 | 146 | 0.87 | 1.09 (ECMWF IFS) | 2.01 |
| 4 | 146 | 0.87 | 1.13 (ECMWF AIFS) | 2.02 |
| 5 | 146 | 0.93 | 1.22 (ECMWF AIFS) | 2.03 |
| 6 | 146 | 1.29 | 1.52 (ECMWF AIFS) | 2.03 |
| 7 | 146 | 1.48 | 1.69 (ECMWF AIFS) | 2.03 |
| 8 | 146 | 1.46 | 1.85 (ECMWF AIFS) | 2.03 |
| 9 | 146 | 1.71 | 2.01 (GFS) | 2.03 |
| 10 | 143 | 1.84 | 2.21 (ECMWF AIFS) | 2.05 |
| 11 | 139 | 1.95 | 2.30 (ECMWF AIFS) | 2.08 |
| 12 | 135 | 2.06 | 2.60 (ECMWF AIFS) | 2.08 |
| 13 | 131 | 1.95 | 2.42 (ECMWF IFS) | 2.08 |
| 14 | 127 | 2.11 | 2.65 (GFS) | 2.09 |

- The normal as one more source, highs: costs 0.01 to 0.02 deg C at days 1 to 4, about even at days 5 and 8, helps from day 9 (day 14: 3.59 vs 4.04 models only). Lows: helps from day 6 (day 14: 2.11 vs 2.28). Its weight grows by itself: highs 17% at day 8, 35% (the cap) by day 14.
- **Open issue, highs at days 12 to 14: the normal alone beats the Consensus** (3.14 vs 3.33, 3.13 vs 3.40, 3.13 vs 3.59 deg C). Lows do not show this.
- **Cap test** (`uv run python backend/scripts/horizon.py --cap-test`, same days for every variant): letting the normal go past the 35% cap changes highs by 0.01 deg C or less at days 8 to 13 and helps only at day 14 (3.60 to 3.47 deg C). Mean over days 8 to 14, highs: 3.160 capped, 3.138 normal uncapped, 3.136 no cap at all; both halves of the period agree (Jul to Sep 3.865 to 3.849; Oct to Nov 1.958 to 1.927). Lows: no change (1.823 to 1.821). Certainty Brier, highs days 8 to 14: 0.2252 capped, 0.2256 uncapped. Uncapped, the normal's share still only reaches 35 to 48% by day 12 to 14, so the cap is not the main cause: inverse-error weights underrate the normal at long range, likely because the models miss together. Cap kept (locked decision); gain too small to reopen it. Next idea tested below.
- **Group test** (`uv run python backend/scripts/horizon.py --group-test`, same days for every variant): blend the models-only Consensus as one group against the habit-fixed normal, with the group's share from trailing 60-day errors known at issue time. Two ways: "inverse" (inverse squared error of the group vs the normal) and "pair" (best fixed mix of two forecasts whose misses move together, using their covariance).
  - Highs, mean miss over days 8 to 14: current 3.147, group inverse 3.081, group pair 3.035 deg C. Pair gains at days 10 to 14 (day 12: 3.33 to 3.17; day 13: 3.40 to 3.15; day 14: 3.59 to 3.19, close to the normal alone at 3.13) and loses a little at days 8, 9 and 11 (2.57 to 2.58, 2.94 to 2.98, 3.17 to 3.18). Both halves agree (Jul to Sep 3.924 to 3.843; Oct to Nov 1.958 to 1.797). The models' share falls to 16 to 17% at days 13 and 14.
  - Lows: no gain (current 1.870, inverse 1.866, pair 1.871).
  - Certainty, compared on matched cases (corrected 27 Nov 2026 after the independent review; `--group-test` now prints both): the first comparison scored each variant on its own cases (current 967, group variants 760, because their Certainty needs 20 days of their own trailing record) and the fixed rates on yet other sets. On the 760 cases where every variant has a Certainty, Brier for highs at days 8 to 14: current 0.2340, group inverse 0.2399, group pair 0.2453 (lower is better). Against a fixed rate per lead picked with hindsight on the same cases: current 0.2340 vs 0.2420 (beats it by 0.0080), group inverse 0.2399 vs 0.2438 (by 0.0039), group pair 0.2453 vs 0.2461 (by 0.0008). So the earlier claim that pair "does worse than its fixed rate" was wrong; on matched cases it is barely better than one. The conclusion holds: with the pair blend, Certainty is worse and almost no better than a fixed rate per lead at days 8 to 14.
  - Decision: not shipped. Better highs at days 10 to 14, but no gain for lows, small losses at days 8 and 9, and a worse Certainty. It would also change the locked weighting rule. Worth re-testing after a winter of data, together with a Certainty method that suits a blend led by the normal.
- Equal weights beat the Consensus for highs at days 8 and 9 (2.39 vs 2.57, 2.84 vs 2.94). Same pattern as day 7 in the pilot. Idea still to test: blend toward equal weights as lead grows.
- Precipitation amount (mm): the normal helps only from day 10 (day 14: 7.99 vs 9.06 models only), so it joins the amount from day 10.
- Chance of precipitation (Brier, lower is better; 146 days per lead): the share of sources with 1 mm or more is worse than the normal wet-day share from day 9 (day 14: 0.418 vs 0.232). The average of the two (what ships from day 8) beats both at days 8, 9 and 12 (day 8: 0.186 vs 0.187 sources, 0.232 normal; day 9: 0.221; day 12: 0.231, 0.001 better than the normal). It is **not** best at days 10, 11, 13 and 14: the normal alone is better there (day 10: 0.234 vs 0.232; day 11: 0.243 vs 0.232; day 13: 0.264 vs 0.232; day 14: 0.273 vs 0.232). Corrected 27 Nov 2026 (independent review): this line used to say the average was "best or tied from day 8". Open issue, not changed in this batch: test the normal's wet-day share alone, or a weighted mix, for days 10 to 14 on history before changing what ships.
- Certainty, highs, days 8 to 14: honest by lead; says 33 to 45% and comes true 32 to 43%. It falls with lead as it should.
- Top band (over 90%), scored on the shipped lead mix (models only for days 1 to 7, the normal from day 8; Brier 0.2051 over days 1 to 14): says 92% and comes true 84% (57 days: 49 at day 1, 8 at day 2; none further out). Slightly overconfident there; watch in the shadow run. Corrected 27 Nov 2026 (independent review): the earlier figure (says 92%, came true 83%, 47 days) scored the normal at every lead, which is not what ships.
- Lows at days 10 to 14: the same Certainty formula would say about 63 to 68% while the low lands within 2 deg C 56 to 63% of the time. Certainty is defined on the high only, so this does not affect the app; noted for when lows get their own rating.

## Live use (Stage 1)
- `backend/scripts/score.py` (nightly) pulls ECCC daily and 200 days of Open-Meteo Previous Runs (days 1 to 7), then writes each source's habit fix, error and weight per lead to `data/store/<place>/scores.json`.
- The live numbers use the same code and windows as the backtest. Check (`tests/test_score.py`, and 42 issue dates on pilot history): the live blend equals the backtest Consensus to within 0.0000000002 deg C. Station data from the issue day on is hidden, so nothing unknown at issue time is used.
- History coverage: Meteo-France has days 1 to 3 only, UK Met Office days 1 to 4. Past that they get no weight (same as the pilot).
- First live run (issue date 24 Nov 2026), day 1 high weights: UKMO 17%, ICON 15%, ECMWF AIFS 15%, GEM 14%, ECMWF IFS 10%, Meteo-France 9%, GFS 9%, JMA 7%, CMA 4%.
- `backend/scripts/publish.py` (hourly, after refresh) blends each source's newest saved run with the stats in `scores.json` using the same code (`consensus.blend`, `certainty.certainty`) and writes `public/<place>.json` (`docs/JSON_SCHEMA.md`). Two live-only rules, not in the backtest (which always has each source's run for each lead): a source whose newest run is more than 24 h older than the newest run of any source counts as late and its share goes to the rest; a source whose run does not cover a day gets no weight that day (live, ICON and UK Met Office stop at day 6, Meteo-France at day 3, CMA at day 4, GEM at day 9, JMA at day 10).
- First published file (issued 25 Nov 2026 03:42 UTC): Certainty for highs 91% on day 1, 58 to 70% on days 10 to 14. That is above the horizon test's 33 to 37% average for days 10 to 14 because the last 60 days were calm (consensus recent miss at day 14: 2.36 deg C, vs 3.59 over Jul to Nov). Certainty follows the recent record by design; watch it in the shadow run.

## Hourly and conditions (beta, from 28 Nov 2026; not verified)
In the app as a beta first, verification after (owner decision, 27 Nov 2026). Every value below is marked unverified in the place file (`verification`), the app makes no accuracy claim for it, and none goes into an App Store release before its backtest passes. Code: `backend/wxc/hourly.py`; the research behind each choice: `docs/research/HOURLY_AND_CONDITIONS.md`.
- **What**: 48 hourly values from the current UTC hour, 3-hour blocks from 48 to 96 h, today (the current climate day), and each day's condition. Each hour or block: condition, temperature, feels like, chance and amount of precipitation, cloud, wind speed and direction (best effort, no gusts).
- **Inputs**: the newest run of each source (the place file's 24-hour lateness rule). The main 16-day pull carries temperature, precipitation, cloud, snowfall, humidity, wind speed and direction from 28 Nov 2026 at no extra cost (7 variables over 16 days measured at 1.0 weighted call, as 2); older pulls fall back to the extra pulls (0 to 144 h).
- **Temperature**: the day's weights (inverse 60-day squared error of the high and the low, averaged; 2% floor, 35% cap) for the hour's lead day (today uses day 1). Habit fix by UTC hour of day: each source's mean error per lead day and hour over 30 verified days of Previous Runs against the station's saved hourly records (`hourly_scores.json`, nightly; at least 10 hours a cell), falling back to the mean of the day's high and low habit fixes. Reason: the research found a single all-day fix made hourly temperature worse (winter day 1, 1.49 to 1.62 deg C) while a fix by lead block (time of day for 00 UTC runs) helped (0.90 to 0.73 deg C in the first 6 h). The 30-day window starts with the station archive (29 Oct 2026).
- **Nudge**: the first hours move toward the latest observation, offset fading as exp(-hours/6) (research: first hour 0.66 to 0.32 deg C, in-sample).
- **Precipitation**: amount with the day's weights (step 6 above; from 23 Dec 2026 squared error with guardrails and the drop rule), then multiplied by the climate day's rain factor before grouping into blocks; chance = the sources' wet share at 0.2 mm or more in the hour, each vote by its own 60-day hourly record where the station has an hourly gauge (`wxc/airscore.py`), or one vote each; the rest of today uses the daily record at 1 mm or more; 3-hour blocks count one vote each.
- **Humidity, wind**: from 23 Dec 2026 by each source's record at the station where there is one ("The same method for every value"); otherwise the median of the sources. **Cloud**: median (weights by record failed their test on 11 Dec 2026). Direction: the sources' vector average (its own test is registered).
- **Condition**: rain, snow or mixed when the chance is 50% or more; phase from the sources' snow share (snowfall cm / 0.7 = water mm, over precipitation; median of the wet sources: 0.8 or more snow, 0.2 or less rain, between mixed); without snowfall data, temperature 0 deg C or below snow, 2.0 or above rain. Otherwise cloud: under 30% clear, 30 to 70% partly cloudy, over 70% cloudy. Only these six classes (owner decision 4).
- **Day condition**: over the climate day, the same 24 hours as the high, low and precipitation (06 to 06 UTC); wet when the day's chance of 1 mm or more is 50% or more (snow share of the day's totals; without snowfall data, the mean of the high and low); otherwise the median of the sources' mean cloud that day.
- **Today**: high = the higher of the station's high so far (`now.high_so_far`, same climate day) and the nudged forecast for the rest of the day; low the same; precipitation = so far plus the rest, each hour once. When the station stopped, the hours after its last record come from the forecast.
- **Feels like** (25 Dec 2026, no more jumps at the edges): each country's official formulas. Canada, and places outside the US: ECCC wind chill at 10 deg C (50 deg F) or below (owner decision, 30 Nov 2026: the NWS temperature range; ECCC itself shows it only at 0 deg C or below), with ECCC's second equation under 5 km/h (3 mph), and humidex at 20 deg C (68 deg F) or above (https://climate.weather.gc.ca/glossary_e.html, https://www.canada.ca/en/services/environment/weather/severeweather/humidex.html, https://www.canada.ca/en/services/environment/weather/severeweather/wind-chill-index.html). US: NWS wind chill at 50 deg F (10 deg C) or below with wind over 3 mph (5 km/h) (https://www.weather.gov/safety/cold-wind-chill-chart) and heat index at 80 deg F (27 deg C) or above (https://www.wpc.ncep.noaa.gov/html/heatindex_equation.shtml). Pages checked 25 Dec 2026. Our own rule for the edges: the effect at the edge fades to nothing over the next 5 deg C (9 deg F), so the number never jumps; an eased value is not named wind chill, humidex or heat index. The heat index is never shown below the air temperature. Humidex now uses ECCC's printed 273.15 K (the forecast path had 273.16). The country comes from the place's time zone. Uses the models' 10 m wind, which runs high at a sheltered station: unverified.
- **No hourly Certainty.**
- **Agreement** (to-do #93, owner decision 5 Dec 2026; code `agreement()` in `backend/wxc/hourly.py`): for each hour, the share of the models present whose temperature is within 2 deg C of the published temperature, as a whole percent (halves round up). Shown and published at most 99% (owner decision 6 Dec 2026, to-do #100): no forecast is certain. Window widened from 1 to 2 deg C (to-do #94, owner decision 5 Dec 2026) to match Certainty; live check 5 Dec at Kitimat, next 24 hours: 56% average within 1 deg C, about 84% within 2 deg C. Blocks: the same, with each model's mean over the block's 3 hours against the block's published temperature (a model counts only if it has all 3 hours). The models are those that went into the blend that hour, each as the blend used it (after its habit fix where the place has one). The first-hours nudge toward the station is applied to every model as to the blend, so it never changes Agreement. Both sides are compared as the published 1-decimal values, so the app can recount it. Fewer than 3 models present: null, no badge. Tiers reuse Certainty's thresholds and colours: High 75% and up, Medium 50 to 74%, Low under 50%. The Next 24 hours parts (Night, Morning, Afternoon, Evening, 6 hours each) are not in the file; the app counts them by the same rule from the hourly `by_source` values: each model's mean over the part's hours (it needs a value in every hour) against the part's published temperature.
  - **What it is not**: it measures how closely the models match each other, not how right they are. It is never called Certainty, is not scored against any station and carries no accuracy claim; like every hourly value it is beta and unverified. A day's Certainty (chance the high lands within 2 deg C) is a different, earned number.
  - **Published**: `hourly.agreement` and `blocks.agreement` (arrays aligned with `time`) and `by_source` (per source id: `temp` and `precip_mm` arrays, 1 decimal) so the app can list each model in a small popup. See `docs/JSON_SCHEMA.md`.
- **Places without hourly station scores** (to-do #75, 4 Dec 2026; from 23 Dec 2026 Terrace and the test places have hourly records and use the full method, see "The same method for every value", and MK Bay Marina has highs, lows and hourly temperature from the station beside it): Lakelse Lake and MK Bay (no station) and Terrace (a town blend, scored on days only) get the same hours, blocks, today and day conditions as a plain average of the sources: equal weights, no habit fix, no nudge (no station reading). Today's high and low span the whole climate day from the forecast (no station "so far"); a main pull starts at 00 UTC, so the day's earlier hours come from each source's newest saved pull of the day before (`nowcast.fill_earlier_hours`). Method `plain_average_beta_v1` in the file (`hourly.method`, `blocks.method`); unverified like every block here, and untested against any station: these places have no hourly truth yet (Terrace's town station hours, `history/town_E300350.json`, could become one). The daily consensus is untouched: `backend/scripts/backtest.py` gives identical output before and after (day 1 high 1.004 deg C, 4 Dec 2026).
- **Logged**: the now log records the first 6 published hours with each source's values (`published_beta_v1`), scored nightly against the station.

## Now from several stations (live from 28 Nov 2026; no accuracy claim in the app)
Owner decision 28 Nov 2026. Code: `backend/wxc/nowblend.py` (blend and checks), `backend/wxc/bcair.py` (the Province's file). Research, sources and every test: `docs/research/NOW_STATIONS.md` (scripts in `docs/research/now_stations/`).
- **Stations**: Kitimat Forest Ave (ECCC) and the 6 BC air network stations in Kitimat (Whitesail, Riverlodge, Industrial Ave, Haul Road, Yacht Club, Haisla Village; `config/places.json` `nearby_stations`), openly licensed only.
- **Checks** (MADIS surface QC): range, internal consistency (dew point not above temperature), step (8 deg C in an hour), stuck (6 hours unchanged while the first guess moved 1.5 deg C), buddy (leave one out against the others: 3 times the station's 30-day typical gap and at least 3 deg C), weekly rule (75% failed in 7 days sets a station aside until under 25%), age (over 3 h not used).
- **Temperature**: first guess = our blended forecast for the place at each reading's time (the hourly temperature before the nudge), shifted -6.5 deg C per km of height; departures blended by optimal interpolation (correlation exp(-(d/25 km)^2 - (dz/500 m)^2); error share 0.05 x track record x (1 + hours of age); no per-station offset); answer = first guess now + weighted departures. Typical weights at the place point: Forest Ave about half (49% at minute 10, 43% at minute 55), Whitesail 21 to 29%, the rest 3 to 9% each.
- **Dew point**: plain average of the stations that pass (Forest Ave, Whitesail, Industrial Ave); humidity from the blended temperature and dew point.
- **Unchanged**: wind (Forest Ave; no test showed a better choice), gusts, pressure, precipitation, rain or snow now (Forest Ave's gauges), the so-far values. The hourly forecast's nudge and today's high and low keep using Forest Ave's own reading, so every forecast is the same as without the blend.
- **Fallback**: the Province's file missing or late (newest row over 2.5 h old), or no first guess: Forest Ave alone; `now.blend.status` `station_only` with the reason.
- **Evidence** (hide a station, live configuration, tuned on 2023, tested Jan 2024 to Nov 2026, about 25,000 hours a station): blend 0.65 deg C typical miss, within 2 deg C 96% of hours; Forest Ave alone 0.90 at the other stations; models alone 1.17. Dew point: plain average 0.49 to 0.75 by station, small network. Research figures, not shown in the app.
- **Live score**: the now log keeps every reading with its first guess, age and error share; the nightly hides each used station in turn and estimates it from the others exactly as the run did (`now_scores.json` `hide_a_station`, last 30 days), next to "Forest Ave only" on the same readings. Not shown in the app until the owner decides.

## Experimental switches (merged 29 Nov 2026)
Off by default in code. Turned on: `--freshest-day` in the nightly job (owner decision 29 Nov 2026). Evidence in `docs/research/`.
- `score.py --freshest-day`: request Previous Runs through the issue date so yesterday's climate day is complete (today it has 18 of 24 hours and drops out of training). Pilot backtest: lower miss in all 14 high and low lead cells, day 1 high 1.015 to 1.004 deg C; the backtest and Tested card have always scored this way (`CLIMATE_DAY_SWITCHES.md`).
- `score.py --hour-ending-rain`: count the 06 UTC precipitation hour in the day that closes then. Pilot backtest: rain amount miss 3.739 to 3.771 mm averaged over days 1 to 7, Brier 0.1391 to 0.1395; temperature unchanged. Not recommended.
- Place key `experimental_long_rain_chance` (`normal` or `learned`): chance of precipitation from day 10. 146 dates: Brier 0.249 shipped, 0.232 normal only, 0.234 learned; interval for normal minus shipped -0.034 to -0.0005 (`RAIN_CHANCE.md`). Shadow trial suggested.
- `publish.py --hourly-wind-fit`: station wind correction for feels like only. 4 distinct test hours, no feels-like gain (`HOURLY_TESTS.md`).
- `refresh.py --trim-shadow`: drop visibility and cloud layers from the shadow request (`RETENTION.md`).

## ECCC's forecast in the shadow (from 30 Nov 2026; zero weight)
Owner decision, 30 Nov 2026: ECCC's 5 AM forecast for Kitimat that day named snow (2 cm), north wind 20 km/h gusting 40 and a wind chill of -9 while every model we blend showed no snow and wind under 15 km/h. To learn whether ECCC's human forecast beats our blend at Kitimat, every new city forecast issue is logged with the XML's structured values (`eccc_forecast_log/` on the `data` branch) and scored nightly against Forest Ave on the same issue times as our Consensus (the issue ledger's morning and evening lines). Code and the exact period mapping: `backend/wxc/eccc_shadow.py` (module notes), tests in `tests/test_eccc_alerts_shadow.py`.
- Mapping onto our climate day (06 UTC to 06 UTC; 23:00 to 23:00 at Kitimat's UTC-7): high from the day period whose midday falls in the day; low from the night period whose 06:00 end falls in it (the night before); precipitation from each overlapping period's stated amount times its share of hours inside the day (snow cm to water with the app's 0.7 cm per mm rule), unknown if a period expects precipitation but states no amount; chance from the larger of those two periods' chances (ECCC's percent, or 100% for a precipitation icon with no percent, 0% otherwise), Brier against 1 mm or more; wind (best effort) from the largest stated speed against the station's largest hourly mean.
- Numbers from 20 paired days; a verdict needs 60 days counted from the first ledger line paired with an ECCC issue, and then a backtest before ECCC could join the blend. Not published, not in the app.
- Before our ledger (from 1 Nov 2026, issues recovered from the MSC Datamart's 30 dated days): ECCC alone against the same station at the ledger's own slot times (13:00 and 01:00 UTC), summarised apart as `before_ledger` in `eccc_shadow.json`. No Consensus to compare, so these never enter the paired numbers or the verdict date.
- Known differences, not corrected: ECCC's chance is for 0.2 mm or more, ours for 1 mm or more; ECCC's night low covers 18:00 to 06:00 local, five hours of which fall in the previous climate day; ECCC states amounts only above a threshold.

## Sky scoring (research, 10 Dec 2026; no app change)
Owner priority, 10 Dec 2026: say from records which models are right about sun at each place, as we already do for highs, lows and precipitation. Trigger: for Kitimat on 11 Dec, 7 of our 9 models showed overcast, GFS cleared mid-afternoon and JMA showed about 50%, while The Weather Network said "cloudy with sunny breaks". Script `backend/scripts/sky_backtest.py`, logic `backend/wxc/sky.py` (tests `tests/test_sky.py`), saved output `docs/research/sky_scoring/results.md` and `results.json` (every number below comes from them). Nothing here changes the app; the sky words stay Beta.

### Answer first
- **Truth exists for every place.** Terrace and Lakelse Lake: the Terrace airport observer's sky reports in ECCC's hourly archive. Kitimat and MK Bay Marina: the GOES-18 satellite clear-sky mask within 10 km (6.2 mi), checked against that observer first.
- **Our median beats "always cloudy" everywhere and matches or beats every single model at three places** (at Kitimat, DWD ICON edges it). Day 1, three classes right: Terrace 77% (always cloudy 54%), Kitimat 79% (69%), MK Bay 81% (69%), Lakelse Lake 76% (54%, observer). Miss 11 to 14 cloud points (% of sky).
- **Models differ a lot.** Best for sky here: ECMWF AIFS, ECMWF IFS, DWD ICON, UK Met Office. Worst: ECCC GEM, JMA and CMA, which under-forecast cloud by 16 to 23 points at Kitimat. Those three are usually the "minority showing breaks".
- **Our median's main miss is partly cloudy days.** It called them cloudy most of the time: right on 57 of 132 at Kitimat and 138 of 308 at Terrace (day 1).
- **A minority showing breaks does mean more sun, by how many models.** Day 1, sun seen on days when 0, 1, 2, 3 or 4 of 9 models showed 70% cloud or less: Kitimat (satellite) 11%, 21%, 29%, 49%, 61%; Terrace (observer) 13%, 47%, 66%, 76%, 88%. With 2 models (as on 11 Dec), Kitimat saw sun on 29% of such days: "sunny breaks possible" would be wrong more often than right there.
- **Weighting sky by track record helps a little, only with a habit fix.** The daily temperature method applied to sky, out of sample: Terrace day 1 miss 11.3 to 10.4 points, three classes 76.9% to 78.3%; Kitimat 12.2 to 12.1, 79.0% to 81.5%. Weights without the habit fix were worse than the median at every satellite-scored place (Kitimat 12.2 to 12.8).

### Truth sources checked (10 Dec 2026)
| Source | What it gives | History, lag | Licence | Verdict |
|---|---|---|---|---|
| ECCC climate-hourly, Terrace A (1068134, CYXT) | The observer's sky term every 3 hours (00, 03 ... 21 UTC): Clear (0 tenths), Mainly clear (1 to 4), Mostly cloudy (5 to 9), Cloudy (10); the weather (Rain, Snow, Fog ...) instead when there is any. ECCC glossary, https://climate.weather.gc.ca/glossary_e.html | 2013 on; about a day late | Open Government Licence – Canada ("Hourly Climate Observations", https://open.canada.ca/data/en/dataset/df2e6e1a-6057-4c4d-a509-94aa57705a8c), the archive the owner accepted for Terrace's weights on 4 Dec 2026. A NAV CANADA staffed station (MSC SWOB station list), so the rows stay in the git-ignored cache and only scores are committed | **Truth for Terrace and Lakelse Lake** (airport 6 km from Terrace town, 9 km from Lakelse Lake) |
| SWOB real-time, Terrace A | Hourly cloud layers (amount, base, type) | About 30 days kept | "Observational data provided by NAV CANADA. All rights reserved." | Not usable: rights, and too short |
| SWOB real-time, Kitimat Forest Ave | No cloud, sunshine or radiation element (checked live) | | ECCC | Nothing to score sky with |
| Terrace METAR via the Iowa Environmental Mesonet | Hourly cloud layers | 2023 on, private cache | NAV CANADA, internal validation only (owner decision 27 Nov 2026) | Used once, internally: the ECCC sky term matches it 90% of the time at the stated UTC hour and 72% an hour either side, so the archive's UTC times are right |
| GOES-18 ABI Clear Sky Mask (ABI-L2-ACMF), NOAA open data on AWS | Clear, probably clear, probably cloudy or cloudy for each 2 km (1.2 mi) pixel, every 10 minutes | 11 May 2022 on (bucket listing); about 15 minutes late | NOAA open data, use as desired, attribution requested (https://registry.opendata.aws/noaa-goes/) | **Truth for Kitimat and MK Bay Marina**; checked below |
| GOES-18 Cloud Cover Layers (CCLF) | Total cloud per 10 km pixel | May 2023 on | NOAA | Not used: its quality flags drop most clear hours (`docs/research/GOES_CLOUD.md`) |
| ERA5 via the Open-Meteo archive | Hourly cloud, 25 km grid | 1940 on, 5 days late (docs) | CC BY 4.0 | A model, not truth: a reference row only |

### Method
- **Daytime sky**: the two synoptic hours that are daylit all year at 54.5 N, 18 and 21 UTC (10:00 and 13:00 PST, 11:00 and 14:00 PDT). Model and truth are sampled at the same two hours; a day counts only when both are present.
- **Observer cloud %**: the middle of each term's tenths range: Clear 0, Mainly clear 25, Mostly cloudy 70, Cloudy 100. Steady rain, snow, drizzle or fog: 100 (sky covered or hidden). Showers only: 75. Blowing snow, smoke or haze alone: no value. The day's truth is the mean of the two hours. **Sun seen**: Clear, Mainly clear or Mostly cloudy at either hour (9 tenths or less). Limit: "Mostly cloudy" spans 50 to 90%, across the app's 70% line, so a single term cannot settle partly vs cloudy.
- **Satellite cloud %**: the share of probably cloudy and cloudy pixels within 10 km of the forecast point, from the first full-disk scan of the hour; at least half the pixels valid. **Sun seen**: either scan 90% cloudy or less. One scan day (10 Apr 2025) would not decode; 17 of 2,146 scans were missing from the archive.
- **Forecasts**: Open-Meteo Previous Runs `cloud_cover_previous_day1..3` (the value predicted 24, 48 and 72 hours before), 1 Jan 2024 to 8 Dec 2026, for the 9 deterministic models at each place's point and at the airport point. Records start with each model's archive: most January 2024, UK Met Office August 2024, IFS cloud January 2025, AIFS February 2025. A day is scored when at least 5 models are present. Our median = the median of the models' daytime means, as the app's day condition.
- **Scores**: three classes right (clear under 30%, partly 30 to 70%, cloudy over 70%, the app's rule), miss = mean absolute error in cloud points, bias, and the sun call (a forecast shows sun when its daytime cloud is 70% or less) against sun seen. Each model is also compared with our median on exactly its own days.
- **Open-Meteo use**: 50 calls, 1,073 weighted calls in all (headers logged), once, from a development machine.

### Does the satellite agree with the observer? (Terrace airport, same hours)
| Truth candidate | Pairs | 3 classes right | Always cloudy, same pairs | Miss (points) | Sun seen agrees |
|---|---:|---:|---:|---:|---:|
| GOES mask 5 km, per scan | 2,111 | 67% | 47% | 15.6 | 74% |
| GOES mask 10 km, per scan | 2,111 | 68% | 47% | 14.6 | 74% |
| GOES mask 20 km, per scan | 2,111 | 65% | 47% | 14.5 | 73% |
| GOES mask 10 km, day mean | 1,052 | 75% | 54% | 12.9 | 72% |
| ERA5 reanalysis, day mean | 1,062 | 70% | | 13.4 | 62% |

The satellite is useful but not as good as an observer: day means agree on the class 3 days in 4, and it beats ERA5. It reads 3.6 points cloudier and sees sun less often: sun was seen on 41% of days by satellite at Kitimat and 61% by the Terrace observer, partly because the observer counts 9 tenths as "Mostly cloudy". So Kitimat's numbers are a weaker kind of evidence than Terrace's, and the two truths' sun rates are not comparable with each other.

### Results, lead day 1 (days 2 and 3 in `results.md`)
| Place (truth) | Days | Median 3 classes | Always cloudy | Median miss | Best models by miss | Worst |
|---|---:|---:|---:|---:|---|---|
| Terrace (observer) | 1,048 | 77% | 54% | 11.4 | AIFS 11.3, IFS 12.9, ICON 13.5, UKMO 14.0 | GEM 23.2, CMA 19.1, JMA 17.5 |
| Lakelse Lake (observer, 9 km) | 1,048 | 76% | 54% | 11.5 | AIFS 11.3, IFS 12.9, ICON 13.6, UKMO 13.8 | GEM 24.0, CMA 19.1 |
| Kitimat (satellite) | 1,042 | 79% | 69% | 12.1 | AIFS 11.9, ICON 11.9, IFS 12.3, GFS 12.9 | GEM 26.5, JMA 22.5, CMA 22.3 |
| MK Bay Marina (satellite) | 1,042 | 81% | 69% | 11.4 | ICON 11.6, UKMO 11.7, IFS 11.9, AIFS 11.9 | GEM 26.1, JMA 22.4, CMA 22.2 |

- Compared on each model's own days, our median matched or beat every model on both scores at Terrace, Lakelse Lake and MK Bay (for example Terrace: AIFS 72% vs median 79%, IFS 75% vs 83%). At Kitimat, DWD ICON edged it (81% vs 79%, miss 11.9 vs 12.1) and IFS tied on classes (81%). No single model should replace the median.
- Bias at Kitimat, day 1: GEM -22.9, CMA -17.3, JMA -16.2 points (too little cloud); GFS +5.3; IFS, ICON and UKMO within 1 point.
- Days 2 and 3: the median's three classes fall to 75% and 72% at Terrace, 78% and 76% at Kitimat. The model order stays about the same.
- Seasons, Kitimat day 1: winter 84% (always cloudy 69%), spring 77% (75%), summer 77% (58%), autumn 79% (74%). Spring and autumn barely beat "always cloudy" at Kitimat.

### Minority breaks: when a few models show sun
Days whose median was cloudy but at least one model was at 70% or less, day 1:

| Place (truth) | Minority days, sun seen | No model showing breaks, sun seen | Median partly or clear, sun seen |
|---|---|---|---|
| Terrace (observer) | 213 of 346 (62%) | 40 of 301 (13%) | 389 of 401 (97%) |
| Kitimat (satellite) | 110 of 348 (32%) | 34 of 318 (11%) | 329 of 376 (88%) |
| MK Bay Marina (satellite) | 110 of 352 (31%) | 29 of 316 (9%) | 330 of 374 (88%) |

- More models showing breaks means more sun, steadily (counts above in Answer first; full tables in `results.md`).
- Who the minority is matters. At Kitimat the minority was mostly GEM (216 days, sun on 31%), JMA (183, 33%) and CMA (150, 35%), the three that under-forecast cloud. When a better-scored model was in the minority, sun followed more often but on few days: ICON 15 of 22, IFS 10 of 14, UKMO 15 of 27. GFS: 5 of 13.

### Proposals (not built; owner decision)
1. **Weight sky by track record, per place and lead, with a habit fix**: the daily method as is (30-day habit fix, inverse 60-day squared error, 2% floor, 35% cap) on the daytime cloud. Out of sample it beat the median slightly at the observer places (Terrace day 1 miss 11.3 to 10.4, three classes 77% to 78%; day 3 13.0 to 12.0) and about tied at the satellite places (Kitimat day 1 12.2 to 12.1, three classes 79% to 82%; Lakelse Lake by satellite 14.5 to 13.0). Weights without the habit fix lost to the median at every satellite place, so ship both or neither. Before building: pre-register this test, run it on the hours the app shows (not only 18 and 21 UTC), and run the nightly scoring on the same truths.
2. **"Sunny breaks possible"**: only from a scored, habit-fixed count, not from raw model votes. Raw, the line would have been right on 62% of minority days at Terrace but only 29 to 32% at Kitimat and MK Bay, because the raw minority there is mostly the three low-cloud models. Proposed rule to test next: after each model's habit fix, show "sunny breaks possible" when the median is cloudy and the weighted share of models at 70% or less reaches a threshold set so the line is right on at least half the days at each place and lead. Kitimat's satellite numbers above (raw: 3 models 49%, 4 models 61%) suggest the threshold will land around 3 or 4 of 9 there.
3. **Fix the partly cloudy miss first**: the median calls most partly cloudy days cloudy. The habit fix lowers the cloudy models' bias; check its effect on partly cloudy days in the same test.
4. **Licence before use in the app**: Terrace's sky truth is the same OGL – Canada archive the owner accepted on 4 Dec 2026 for Terrace's daily weights; confirm it covers the hourly sky terms too. The satellite needs only the NOAA credit. **Owner confirmed 11 Dec 2026**: the approval covers Terrace's hourly sky terms for the app too (scoring, setting each place's rule, nightly sky checks). The rows stay in the git-ignored cache; only scores are committed.

### Phase 2: how far above the median? (pre-registered 11 Dec 2026, before any phase 2 result)
Lead session request, 11 Dec 2026: sky is now top priority; find out how far above our median sky accuracy can go, especially on partly cloudy days. Research only, no app change. Written and committed before any model below was fitted or scored. Honest note: phase 1 already reported the median and the weights over all of 2024 to 2026, so 2026's aggregate median score is known; no phase 2 method has been fitted or scored on it.

**Split.** Fit and choose everything (settings, thresholds) on 1 Jan 2024 to 31 Dec 2025. Settings are chosen by fitting on 2024 and scoring 2025, then refitted on 2024 and 2025. Report only 1 Jan to 8 Dec 2026. Separate models per place and lead day (1 to 3).

**Places and truth.**
- Terrace: the airport observer, every daylit synoptic hour (00, 03 ... 21 UTC with the sun 5 degrees or higher at HH:05). Forecast fields at the airport point. A day needs 2 or more observer hours.
- Kitimat: the GOES-18 cloud mask within 10 km, every daylit hour. Fields at the Kitimat point. A day needs 3 or more scans.
- Also reported, secondary: MK Bay Marina (satellite at MK Bay; Kitimat-point fields plus MK Bay's own cloud) and Lakelse Lake (satellite at Lakelse; airport-point fields plus Lakelse's own cloud).
- Day cloud = mean of the day's samples (observer terms as in phase 1). Classes 30% and 70% as the app. Sun seen = any sample with sun (observer: 9 tenths or less; satellite: 90% or less). Four words truth: clear; partly; cloudy with sun seen; cloudy without.
- Continuity: the phase 1 target (18 and 21 UTC only) is also reported for the median and the best method.
- Second sun truth (a check only, no tuning): GOES-18 downward shortwave radiation (ABI-L2-DSRF, same 2 km grid, mean within 5 km) over the Haurwitz clear-sky value, at scans with the sun 15 degrees or higher; sun = any such scan at 0.6 or more. No value on days without such a scan (mid November to late January).

**Forecast fields** (Open-Meteo Previous Runs, leads 1 to 3, all 9 models, over the day's daylit hours): cloud cover; sunshine duration; shortwave and direct radiation; precipitation; 2 m humidity; 10 m wind direction and speed; sea-level pressure, and the same pressure at Prince George (GFS, ICON, GEM) for a coast-to-interior difference (outflow vs onshore flow). Checked live 11 Dec 2026: Previous Runs has no low, mid or high cloud for any model and refuses pressure-level fields, so those are not available for history.

**Features.** Each model's daytime mean cloud (missing: that day's median of the other models); the models' median, mean, minimum, maximum and spread; how many models are at 70% or less; the median of each model's lowest daytime hour; the median sunshine fraction, shortwave over clear-sky, direct over shortwave, precipitation, humidity, wind speed; the vector-mean wind direction (sine and cosine); the pressure difference; day of year (sine and cosine); the number of models present.

**Methods, simplest first.**
- Baselines: always cloudy; our median (the app's rule); monthly climatology (2024 and 2025 class shares by month) for probability scores.
- (a) Track-record weights with habit fix: the daily method on daytime cloud (phase 1 proposal 1), trailing windows.
- (b1) Multinomial logistic regression (scikit-learn, standardized features), C from 0.01, 0.1, 1.
- (b2) Gradient boosting (scikit-learn HistGradientBoostingClassifier, learning rate 0.05, depth 3, missing values native, per-model raw fields added), 100, 200 or 400 rounds.
- (c) Analogs: the k nearest training days on standardized per-model cloud, the models' median, minimum and maximum, sunshine fraction and season; probabilities = the neighbours' class shares; k from 15, 30, 60.
- The same (b1), (b2) and (c) for sun seen (yes or no), against two baselines: the median at 70% or less, and "k or more models at 70% or less" with k set on training years.

**Metrics (2026 only).** Three classes right, confusion table, recall per class (partly cloudy first), multiclass Brier score, reliability tables for P(cloudy) and P(sun seen), Brier for sun seen, and a 95% bootstrap interval (days resampled, 1,000 times) for each method's hit rate minus the median's.

**Decision rule.** A method beats the median if its 2026 lead day 1 hit rate is higher with the bootstrap interval above zero at both Terrace and Kitimat. Recommend the simplest method that does; if none does, say so.

**Words.** Four words: Sunny (clear), Partly cloudy, Cloudy with sunny breaks (cloudy, sun seen), Cloudy (cloudy, no sun). Rules: (1) median class, cloudy always "Cloudy"; (2) median class, "Cloudy with sunny breaks" when k or more models are at 70% or less (k set on training years); (3) best model's class, "Cloudy with sunny breaks" when P(sun seen) is θ or more (θ set on training years to maximise four-word accuracy). Report 2026 four-word accuracy and, for "sunny breaks", the share of days it was said on which sun was seen.

**Compute.** Time feature building, training and one day's prediction, and say where each could run.

### Phase 2 results (test year 2026; run 11 Dec 2026)
Script `backend/scripts/sky_experiments.py` (run by `sky_models.py run`), saved output `docs/research/sky_scoring/phase2_results.md` and `phase2_results.json`; every number below comes from them. Test days: 1 Jan to 7 Dec 2026, 341 per place and lead (7 Dec was the last full day in the cache, one day short of the plan's 8 Dec).

**Answer first**
- **The pre-registered rule is not met.** At Kitimat two methods clear it at day 1 (gradient boosting 84.8% vs median 80.6%, interval +0.6 to +7.6; logistic 84.2%, +0.3 to +6.5). At Terrace none does: the best, logistic and analogs, reach 85.0% vs 83.3%, interval -1.5 to +5.0. So the app's median stays the cloud rule for now.
- **How far above the median, day 1 (three classes right):** Terrace +1.7 points (85.0 vs 83.3), Kitimat +4.2 (84.8 vs 80.6), MK Bay +3.5 (logistic 87.1 vs 83.6), Lakelse Lake +8.2 (analogs 86.2 vs 78.0, satellite truth). Day 2 is smaller; by day 3 nothing clearly beats the median, and weights plus habit fix fall below it at Kitimat (78.0 vs 80.6, interval -5.3 to -0.3).
- **Partly cloudy days are still the hard part.** Only at Terrace does a method find more of them without a large cost: logistic 70 of 86 vs the median's 52 (cloudy days right fall from 180 to 172 of 201). At the satellite places the statistical methods win by calling more days cloudy, and find fewer partly days: Kitimat boosting 13 of 51 vs the median's 23. Weights plus habit fix is the one method that finds more partly days there (Kitimat 30 of 51, MK Bay 30 of 49) while holding the hit rate.
- **The big gain is "was the sun seen?" and the words.** Day 1 sun seen right: Terrace logistic 90.9% (Brier 0.067) vs the median rule 69.2% and the count rule 88.6%; Kitimat 83.9% vs 69.8% and 82.1%. Four words right (Sunny, Partly cloudy, Cloudy with sunny breaks, Cloudy) rise from about 55 to 60% to 65 to 74%.
- **Compute is tiny.** The whole run (features, every fit and setting, all predictions) took 22 seconds on a development Mac. No always-on computer is needed.

**More truth (checked 11 Dec 2026)**
- Every daylight hour: done. Terrace uses every daylit synoptic hour (sun 5 degrees or higher); the satellite places use every daylit hour, 11,730 hour records read from GOES-18 (6 hour reads failed, on 10 Apr 2025 and one hour on 10 Apr 2026).
- Second "sun seen" truth: GOES-18 downward shortwave radiation (ABI-L2-DSRF, NOAA open data, https://registry.opendata.aws/noaa-goes/) on the same 2 km grid from about April 2024; earlier files use a coarser latitude and longitude grid and were skipped. It agrees with the main truth on 2026 days with the sun 15 degrees or higher: Terrace 90.3% (308 days), Kitimat 84.3% (312), MK Bay 84.7% (314), Lakelse Lake 80.3% (310). Radiation sees sun more often (Terrace 79.9% vs 73.4%; Lakelse Lake 77.7% vs 62.6%). Used as a check only.
- Open-Meteo's satellite radiation API (https://open-meteo.com/en/docs/satellite-radiation-api) covers the Americas from GOES-19 only since 7 Apr 2025: too short for a 2024 to 2025 training split, so not used.
- No radiation or sunshine sensor near Kitimat or MK Bay: within 100 km (62 mi) the MSC SWOB station list (https://dd.weather.gc.ca/today/observations/doc/swob-xml_station_list.csv) has only Kitimat Forest Ave (no radiation element) and Terrace A; the BC air monitoring station file (https://envistaweb.env.gov.bc.ca/aqo/csv/bc_air_monitoring_stations.csv) has no solar column.
- Forecast fields: Previous Runs (https://open-meteo.com/en/docs/previous-runs-api) has no low, mid or high cloud for any model and refuses pressure-level fields (850 and 700 hPa humidity), so those were not tested. JMA has no radiation or sunshine; UKMO and Météo-France are partial; IFS is gappy. Cost: 21 requests, 3,380 weighted calls (headers logged, as estimated before the pull), plus 19 for probes; under the 10,000 a day limit.

**Day 1 test results** (days 2 and 3, confusion tables and reliability tables in `phase2_results.md`)

| Place (truth) | Median | (a) Weights + habit fix | (b1) Logistic | (b2) Boosting | (c) Analogs | Partly right: median / best |
|---|---:|---:|---:|---:|---:|---|
| Terrace (observer) | 83.3% | 84.2% | 85.0% | 83.0% | 85.0% | 52 / 70 of 86 (logistic) |
| Kitimat (satellite) | 80.6% | 83.6% | 84.2%* | 84.8%* | 84.8% | 23 / 30 of 51 (weights) |
| MK Bay Marina (satellite) | 83.6% | 85.3% | 87.1% | 84.2% | 86.5% | 25 / 30 of 49 (weights) |
| Lakelse Lake (satellite) | 78.0% | 82.4%* | 84.2%* | 85.9%* | 86.2%* | 20 / 20 of 35 (weights; the rest fewer) |

\* bootstrap interval of the gain over the median above zero. Always cloudy: Terrace 58.9%, Kitimat 66.3%, MK Bay 67.4%, Lakelse Lake 72.1%. Three-class Brier (lower is better), day 1: Terrace analogs 0.214 vs monthly climatology 0.578; Kitimat analogs 0.211 vs 0.515.

- 2026 was an easier year than 2024 and 2025 for the median: on phase 1's target (18 and 21 UTC only) the 2026 median scores Terrace 82.7% and Kitimat 79.4%, against 77% and 79% over all three years. The phase 2 numbers are not comparable with phase 1's 77% and 79% directly.
- On phase 1's target the best method gains more at the satellite places (Kitimat logistic 86.8% vs 79.4%; Lakelse Lake analogs 84.4% vs 77.1%) and nothing at Terrace (boosting 81.8% vs 82.7%).

**Sun seen, day 1**

| Place | Median at 70% or less | Count rule (k models at 70% or less) | Logistic | Logistic vs radiation |
|---|---:|---:|---:|---:|
| Terrace | 69.2% | 88.6% (k 1) | 90.9% | 89.3% |
| Kitimat | 69.8% | 82.1% (k 2) | 83.9% | 85.3% |
| MK Bay Marina | 70.7% | 83.6% (k 2) | 87.4% | 86.6% |
| Lakelse Lake | 71.6% | 78.0% (k 2) | 82.1% | 81.6% |

The median rule misses because the median is cloudy on many days with a sunny spell. The probabilities are usable as stated: at Terrace, days given P(sun seen) 0.9 or more by boosting saw sun 98% of the time, and days under 0.1 saw it 2% (all reliability tables in the output). Day 3 logistic: Terrace 88.0%, Kitimat 80.6%, MK Bay 82.4%, Lakelse Lake 77.1%.

**Words, day 1 (four words right; "sunny breaks" said, and sun seen on those days)**

| Place | Median, cloudy = "Cloudy" | Median + count rule | Best model + P(sun) threshold |
|---|---|---|---|
| Terrace | 60.4% | 72.7% (k 1; said 112, right 89, 79.5%) | 73.9% (boosting, θ 0.65; said 77, right 69, 89.6%) |
| Kitimat | 56.6% | 64.2% (k 2; said 70, right 56, 80.0%) | 65.4% (logistic, θ 0.4; said 135, right 95, 70.4%) |
| MK Bay Marina | 58.9% | 68.0% (k 2; said 70, right 57, 81.4%) | 71.8% (analogs, θ 0.5; said 100, right 90, 90.0%) |
| Lakelse Lake | 55.4% | 58.9% (k 2; said 74, right 48, 64.9%) | 66.9% (analogs, θ 0.45; said 113, right 88, 77.9%) |

- "Cloudy with sunny breaks" earns its place: both rules beat never saying it, by 3 to 13 points.
- The simple count rule takes most of the gain at Terrace and Kitimat and is right about 80% of the times it speaks there. The model rule adds 1 to 8 points; at Kitimat it says "sunny breaks" nearly twice as often and is right less often (70%).
- θ and k were set on 2025 (fit on 2024) and checked on 2026 only, as registered.

**Compute** (development Mac, whole run): features 6.2 s, every method and setting 10.4 s, predicting 12,276 place, lead and day rows 0.21 s; 22.3 s in all.
- Nightly fitting fits in a GitHub Actions job with seconds to spare; the hourly refresh would add well under a second.
- The truth for nightly scoring is about 24 satellite scans a place a day at about 3 s and 0.6 MB each (2 products), about a minute or two in Actions. Reading 3 years for this study took about 2 hours, once.
- The app could run the prediction, but the fitted models would still be built on the server and published; simpler to publish the words and P(sun) in the place JSON.
- The always-on Mac is not needed for any of this.
- Live use would add forecast variables (sunshine duration, radiation, humidity, wind, pressure) to the refresh calls; over 10 variables a call counts as more than one Open-Meteo call, so count it before building.

**Honest notes**
- While the satellite reads were still running, debug runs printed some 2026 Terrace numbers on partial data. Changes after that were crash fixes only (a number-type cast, skipping empty test sets); no feature, setting, threshold or method changed.
- Settings and thresholds were chosen on 2025 after fitting on 2024 (inside the training years), then refitted on 2024 and 2025, as registered.
- Kitimat, MK Bay and Lakelse Lake use satellite truth, which is weaker than an observer (75% class agreement at Terrace, above). One test year; 341 days per place.

**Recommendation (proposal, not built; owner decision)**
1. **Words first.** Add "Cloudy with sunny breaks" with the count rule per place and lead (k set on history; on 2026 day 1 it lifts four words right by 3 to 12 points and is right about 80% of the times it is said at Terrace, Kitimat and MK Bay). Then test a calibrated P(sun seen) model as its replacement on 2027 data.
2. **Cloud class:** keep the median. Weights plus habit fix is the best candidate (partly cloudy days, days 1 and 2) but did not pass the registered rule and hurts day 3 at Kitimat.
3. **Re-test before any public accuracy claim:** run the same pre-registered test on the first months of 2027 with the nightly truth stored by the app's own job.

### Reproduce (phase 2)
```
uv run --with h5py python backend/scripts/sky_models.py goes-hours --workers 24   # every daylit hour, cloud mask and radiation, about 2 hours once
uv run python backend/scripts/sky_models.py fields --estimate   # weighted-call count before pulling
uv run python backend/scripts/sky_models.py fields              # Open-Meteo Previous Runs, 3,380 weighted calls once
uv run --with scikit-learn==1.10.0 python backend/scripts/sky_models.py run   # writes phase2_results.md and .json, about 22 s
```

### Reproduce
```
uv run python backend/scripts/sky_backtest.py truth        # ECCC climate-hourly, Terrace A (3 calls)
uv run --with h5py python backend/scripts/sky_backtest.py goes --workers 24   # 2,146 scans, about 0.6 MB each
uv run python backend/scripts/sky_backtest.py forecasts    # Open-Meteo, about 1,073 weighted calls, once
uv run python backend/scripts/sky_backtest.py score        # writes docs/research/sky_scoring/
```
Weather data by Open-Meteo.com (CC BY 4.0). Satellite data: NOAA GOES-18. Observations: Environment and Climate Change Canada.

### Cloudy with sunny breaks (shipped 11 Dec 2026)
- **Rule** (one place, one PST local day, one lead in 1 to 3; `backend/wxc/sky.py`, `breaks_count` and `sunny_breaks`):
  1. Daylit hours: `sky.local_day_times(lat, lon, day, 5.0)` (sun 5 degrees or higher at HH:05, UTC hours of the PST day).
  2. For each model in `config/sources.json` `deterministic_pool` (9 models) present in the publish inputs: its mean `cloud` over those hours. Skip a model with fewer than half of the hours present (`len(values) * 2 < len(hours)`).
  3. If fewer than 5 models remain: no breaks.
  4. `n` = number of models whose mean is 70% or less (`<= 70`).
  5. Breaks = `days[].condition` is `"cloudy"` and `n >= k` for that place and lead (`config/places.json` `sky_breaks_k`). Leads 4 and later never get breaks; `today` is out of scope.
- **Thresholds `k`** (fitted on 2024 to 2025 by `backend/scripts/sky_experiments.py`, `phase2_results.md`):

| Place | Lead 1 | Lead 2 | Lead 3 |
|---|---:|---:|---:|
| `terrace` | 1 | 2 | 2 |
| `kitimat` | 2 | 2 | 2 |
| `mk-bay-marina` | 2 | 2 | 2 |
| `lakelse-lake` | 2 | 3 | 3 |

- **2026 test numbers, lead 1** (`docs/research/sky_scoring/OWNER_SUMMARY.md`): four words right with the rule: Terrace 73%, Kitimat 64%, MK Bay Marina 68%, Lakelse Lake 59%; right when it says sunny breaks: Terrace 80%, Kitimat 80%, MK Bay Marina 81%, Lakelse Lake 65%.
- **Shipped combination checked before release** (`backend/scripts/sky_breaks_check.py`, output `docs/research/sky_scoring/shipped_check.md`): the app's cloudy class uses the 24-hour climate day, the research used daylit hours, so the shipped rule was scored on the same 2026 test days. The script reproduces the research rule's numbers exactly. Four words right, lead 1, before (the app's old three words) and after: Terrace 60.7% to 72.7%, Kitimat 55.7% to 63.6%, MK Bay Marina 56.6% to 65.4%, Lakelse Lake 54.3% to 58.1%; leads 2 and 3 gain 5 to 9 points everywhere. Right when it says sunny breaks, lead 1: 78%, 79%, 82%, 65%. Sky only: wet days show rain or snow and are not in this score.
- **Nightly sky truth (started 11 Dec 2026)**: `backend/scripts/sky_nightly.py` records each day's GOES-18 sky truth (and Terrace A observer summary) to `data/store/<place>/sky/truth.jsonl` alongside leads 1 to 3 from `public/<place>.json` in `issued.jsonl`, so the sky rules can be scored again on 2027 data. Nothing from this job is published to the app, and no accuracy claim is made from it.

### Phase 3: low and mid cloud (pre-registered 11 Dec 2026, before any data was downloaded)
- **Why**: phase 2 assumed no free archive had low, mid and high cloud. That was wrong: Open-Meteo's Single Runs API keeps full ECMWF IFS 9 km runs from 14 Mar 2024 with `cloud_cover_low`, `_mid`, `_high`, `boundary_layer_height` and `visibility` (https://open-meteo.com/en/docs/single-runs-api; one call checked by the lead 11 Dec 2026: run 2024-06-01T00:00 at Kitimat returned non-null values for all five). Published practice judges sun from low and mid cloud, not high cloud: the Hong Kong Observatory's weather symbols use the low-to-medium cloud field because sunshine "is largely determined by cloud cover, especially that at the low-to-medium level" (abstract of Tam and Wong 2017, Meteorological Applications, doi:10.1002/met.1645; the paper's correlation figures were not checked), and the Met Office IMPROVER example symbol tree splits cloudy, partly cloudy and sunny on low and medium cloud at 0.8125 and 0.1875 with no high-cloud node (github.com/metoppv/improver, `improver_tests/categorical/decision_tree/__init__.py`, checked 11 Dec 2026). Thin cirrus over Kitimat may be why partly cloudy days get called Cloudy.
- **Data**: IFS 00 UTC run of each day, 14 Mar 2024 to the newest day, 96 hours, the five points in `sky_backtest.places()` (the four places plus the Terrace airport observer point); 8 hourly variables (`backend/scripts/sky_models.py layers`). About 1,000 calls per point (5,005 in all), at most 2,000 calls a day, paced under 400 a minute.
- **Low plus mid**: `lm = low + mid x (1 - low / 100)` (random overlap), per hour; a day's value is its mean over the same daylit hours as the shipped rule.
- **Split**: fit on 14 Mar 2024 to 31 Dec 2025; test once on 2026. Nothing is tuned on 2026. Report 2026 also split at 12 May 2026 (IFS cycle 50r1 reached Open-Meteo that day and reduced cloud).
- **Baseline**: the shipped rule as scored in `shipped_check.md` ("Shipped (24h dry)"), four words, same days and truth.
- **Candidates** (thresholds picked on the fit years only):
  1. **L1**: the shipped count, with the IFS model's cloud replaced by its daylit `lm`.
  2. **L2**: shipped rule OR (day is `"cloudy"` and IFS daylit `lm` <= T), T from {50, 60, 70, 80} per place.
  3. **L3**: phase 2's logistic regression (3 classes) with IFS daylit low, mid, high, `lm`, minimum boundary-layer height and minimum visibility added; compared with the same model without them.
- **Pass rule** (lead 1, 2026): a candidate can replace the shipped rule only if four words right improves at 3 or more of the 4 places, the pooled paired bootstrap by week (1,000 draws) has a 95% interval above 0, no place gets worse by more than 1.0 point, and "right when it says sunny breaks" stays at 75% or more pooled. Leads 2 and 3 are reported, not required. L3 is research only (it tells us whether the inputs help) and is not a shipping candidate in this phase.
- **Sources of the ideas**: a deep research report (Perplexity, 11 Dec 2026); the facts used above were checked at their sources as noted.

## Weather-word Certainty (pre-registered 11 Dec 2026)
Owner decision, 11 Dec 2026 (CLAUDE.md, locked decisions): Certainty also covers the weather word, the day's sky, rain or snow call. Written and committed before any number below was computed; nothing here changes the app. Script to come: `backend/scripts/word_certainty.py`, output `docs/research/word_certainty/`.

**Scope.** Leads 1 to 3 (the only leads with cloud history in the cache, and the only leads with the sunny-breaks rule). Today and leads 4 to 14 are not tested. Places: the four with sky truth, Terrace, Kitimat, MK Bay Marina, Lakelse Lake.

**The forecast word, rebuilt from history** (as `hourly.day_condition` and `sky.sunny_breaks` do in the app):
- Inputs: Open-Meteo Previous Runs for the 9 models of `deterministic_pool`, leads 1 to 3, already in the git-ignored cache (no new download). Cloud at each place's own point (`data/cache/sky/om`). Precipitation from the phase 2 fields cache (`data/cache/sky/fields`), which has two points only: the Kitimat point for Kitimat and MK Bay Marina, the Terrace airport point for Terrace and Lakelse Lake (the app uses each place's own point).
- Chance of precipitation: share of models with 1.0 mm or more over the climate day (06 to 06 UTC; a model needs 22 of 24 hours). 50% or more: a wet word.
- Otherwise the sky word: median of the models' mean climate-day cloud (a model needs 20 of 24 hours), under 30% Sunny, 30 to 70% Partly cloudy, over 70% Cloudy; Cloudy becomes "Cloudy with sunny breaks" when `sky.sunny_breaks` says so with the shipped `sky_breaks_k`. At least 5 models, as the breaks rule.
- Rain, snow and mixed are scored as one wet word. Why: the cache has no forecast snowfall or temperature at the sky points, and Kitimat Forest Ave reports no rain and snow split. The rain or snow choice is not tested here.

**What "the word came true" means, per day** (PST day for the sky, ECCC climate day for precipitation):
- Sky truth: GOES-18 clear sky mask within 10 km (6.2 mi), every daylit hour (sun 5 degrees or higher), at least 3 hours (`sky_truth.goes_day`, the truth the nightly job records). Day cloud = mean of the hours; sun seen = any hour 90% cloudy or less.
- Precipitation truth: the station's daily total, wet at 1.0 mm (0.04 in) or more. Kitimat: Kitimat Forest Ave (1064324). Terrace: Terrace A (1068134). MK Bay Marina and Lakelse Lake have no station: the ECCC precipitation analysis (CaPA) is the planned source and is **not yet available**, so there the precipitation part is not scored.

| Word shown | Came true when (station places) | No-station places |
|---|---|---|
| Sunny | satellite day cloud under 30%, and dry | cloud under 30% |
| Partly cloudy | cloud 30 to 70%, and dry | cloud 30 to 70% |
| Cloudy with sunny breaks | cloud over 70% with sun seen, and dry | cloud over 70% with sun seen |
| Cloudy | cloud over 70%, no sun seen, and dry | cloud over 70%, no sun seen |
| Rain, Snow, Mixed | station 1.0 mm or more | not scored (no truth yet) |

These are the same four sky words the shipped sunny-breaks check scores (`shipped_check.md`), plus the dry requirement where a station exists. A day without its truth is left out.

**Three candidate ratings.**
- **W1, a separate word chance**: P(the word comes true), shown beside the high's Certainty.
- **W2, joint**: P(the word comes true AND the high lands within 2 deg C of our number). Needs a station high and a forecast high: tested at Kitimat only (consensus high rebuilt by the backtest method, `consensus.temperature_consensus` on the pilot's Previous Runs, Jan 2024 to Oct 2026). Terrace has no forecast temperature history in the cache for 2024 and 2025, so W2 is not tested there (it would need a new Open-Meteo download; lead decision). MK Bay Marina and Lakelse Lake have no station high, so W2 does not exist there.
- **W3, a word-led ring**: the ring shows P(the word comes true); the high's Certainty moves behind the i. Same estimate as W1, so the test numbers are the same; W1 against W3 is a display choice for the owner, not something this test can settle.

**Estimate** (calibrated from past hit rates, like the current Certainty's check): the hit rate in cells, each shrunk toward the cell above it with 20 pseudo-days (fixed now, not tuned): lead (all places) > place and lead > word > model agreement > season. p = (hits + 20 x parent) / (days + 20) at each level; the final level is the estimate, kept within 1% to 99%.
- Words: Sunny, Partly cloudy, Cloudy with sunny breaks, Cloudy, wet.
- Model agreement: share of models whose own call equals the word's class (each model: wet at 1.0 mm or more, else its own climate-day cloud class; Cloudy with sunny breaks counts as cloudy). Bins: under 50%, 50 to 79%, 80% or more.
- Seasons: Dec to Feb, Mar to May, Jun to Aug, Sep to Nov.
- Tiers as the high: High 75%+, Medium 50 to 74%, Low under 50%.

**Test.** Fit on days up to 31 Dec 2025 (cells frozen), test once on 1 Jan 2026 to the last day with every needed truth (station daily files end 23 Nov 2026; GOES 7 Dec 2026; Kitimat's forecast temperatures 30 Oct 2026).
- Reference: climatology, the training hit rate of the same event per place, lead and calendar month (place and lead if the month has fewer than 20 training days).
- **Pass rule**, per rating, leads 1 to 3 together: (1) reliability: in every 10-point bin with 100 or more test days, pooled over places, the observed hit rate is within 5 points of the mean predicted; (2) pooled Brier score lower than climatology's; (3) no place worse than climatology (Brier). Reported per place and pooled, and per lead (leads reported, not judged).
- Thin data: any place, lead or bin with fewer than 60 test days is labelled thin; a place with fewer than 60 test days is not judged for (3).
- If history is too short: a rating with fewer than 300 fit days or 300 test days pooled is reported as thin and not judged (expected only if a cache file is missing; the sky and precipitation caches run Jan 2024 to Dec 2026).
- Reported, not judged: Terrace with the airport observer's sky terms instead of the satellite; hit rates by word and by tier.

### Weather-word Certainty: results (run 11 Dec 2026)
Script `backend/scripts/word_certainty.py` (tests `tests/test_word_certainty.py`), output `docs/research/word_certainty/results.md`, `summary.csv`, `reliability.csv`, `words.csv`, `verdicts.json`; every number here comes from them. Cache only, 0 Open-Meteo calls, 0 ECCC calls.
- **All three fail the pre-registered rule, on reliability only.** Brier is better than climatology pooled and at every place. W1 and W3 (same estimate): pooled Brier 0.1858 vs climatology 0.2418, but three judged bins miss by more than 5 points, all on the cautious side (20 to 30%: said 25.6%, came true 34.6%; 50 to 60%: 55.5% vs 63.3%; 60 to 70%: 66.1% vs 75.6%). W2 (Kitimat only): Brier 0.2043 vs 0.2564; the 60 to 70% bin said 64.4%, came true 72.5%.
- Per place, W1 (said, came true, Brier vs climatology): Terrace 57.7%, 60.8%, 0.1933 vs 0.2444; Kitimat 66.5%, 68.4%, 0.1629 vs 0.2198; MK Bay Marina 53.4%, 58.2%, 0.2127 vs 0.2577; Lakelse Lake 49.3%, 51.1%, 0.1912 vs 0.2653 (the last two are sky words only). Test days: 963, 975, 462, 489; none thin.
- The word came true more often in 2026 than in the fit years (W1 pooled: 61.3% in the test, 59.0% in the fit years; `fit_came_true` in `summary.csv`), as phase 2 also found for the sky (2026 an easier year). Frozen 2024 to 2025 cells therefore say too little in the middle bins.
- Not tested: W2 at Terrace (no 2024 to 2025 forecast temperature at Terrace in the cache); wet words at MK Bay Marina and Lakelse Lake (no precipitation truth until CaPA); rain against snow; today and leads 4 to 14.

## Thin-history adaptive estimates (pre-registered 11 Dec 2026, second attempt on 2026)
Lead session request, 11 Dec 2026, from the owner's priorities: accuracy first; the weather people see and feel (sky, rain or dry, snow) matters more than temperature or amounts; Certainty also covers the weather word (locked); every BC place, with or without a station, must get a track record. Owner rule for thin history: where a place is short of history for some weather metric, lean on wider data first and shift weight to the place's own record as it grows. Written and committed before any number below was computed; nothing here changes the app. Script to come: `backend/scripts/thin_history.py`, output `docs/research/thin_history/`.

**This is a second attempt on the same test year.** The first weather-word test (above) used 2026 as its test year and failed on reliability only. This attempt tests on 2026 again, so 2026 is no longer an untouched year: what it showed (cautious middle bins; 2026 ran easier than 2024 and 2025) shaped this design. A pass here makes a candidate, not something to ship: it must hold again on the first months of 2027 (truth stored by the nightly job) before the app uses it, and the owner decides.

**Why the design changed.**
- The first attempt froze its cells on 2024 to 2025. 2026 ran easier (the word came true 61.3% vs 59.0% in the fit years), so the frozen cells said too little in the middle bins. The app would refit every night anyway, so here each test day is predicted only from days before it (walk-forward), with a recency term so the estimate can follow a year that runs easier or harder.
- New places have no record. The first attempt shrank each place toward all places with a fixed 20 days and never asked what a new place would get. Here the place's own weight grows with its own day count, the wider data comes from the other places only (a "new" place never borrows its own record), and a learning curve shows each place with 0 to 365 days of its own.
- Sky model weights get the same treatment: a new place has no sky record for weights either.

**Shared rules**
- Places: Terrace, Kitimat, MK Bay Marina, Lakelse Lake. Leads 1 to 3. The forecast word, agreement bands, seasons, truths and "came true" rules are the first attempt's (`word_certainty.py`), from the same git-ignored caches; no download, no network.
- Walk-forward: a test day t at lead L is issued on day t - L. Only days up to t - L - 1 are used, from every place (as the daily method's windows, `consensus._trailing`).
- Wider data for a place P: the other three places only. Kind: coastal (Kitimat, MK Bay Marina) or inland (Terrace, Lakelse Lake); "other places of similar kind" is the other place of P's pair.
- Truncation (the learning curve, C): P's own days are limited to the T days before the issue day (t - L - T to t - L - 1), T = 0, 7, 14, 30, 60, 120, 365, and full (from 1 Jan 2024). The wider data always keeps every day before the issue day. T under 60 days is labelled thin.
- Settings are chosen on 2024 to 2025 only: every day of 2025 is predicted walk-forward (history from 1 Jan 2024), at all four places, leads 1 to 3, at all eight history lengths; data after 31 Dec 2025 is removed before this step. The chosen settings go to `docs/research/thin_history/frozen.json` and are committed before any 2026 day is scored. Then 2026 (1 Jan to 8 Dec 2026, days with truth) is run once with them.

**A. Weather-word Certainty (W1; W3 is the same estimate)**
- Cell: lead, word, agreement band, season (as the first attempt).
- Recency: each past day weighs 0.5^(age / h), age in days before the newest usable day (t - L - 1); h = infinity means equal weights. H and N are the weighted hits and days.
- Wider rate from all other places: r0 = H / N at the lead (0.5 if none), then lead and word, then agreement band, then season, each (H + 20 x parent) / (N + 20), giving A. Then the other place of the same kind: K = (H + 20 x A) / (N + 20) in the cell. The 20 pseudo-days are the first attempt's, fixed, not tuned.
- Same event at every level: for a target place without a station (sky words only), other places' days count with the sky-only check; for a target with a station, other places' days count as scored there (the gauge's dry check where they have one).
- Own record: p = (H_own + m x K) / (N_own + m), so the place's own weight is N_own / (N_own + m), N_own its weighted days in the cell. Kept within 1% to 99%. m = infinity is the wider-data-only estimate (same h).
- Grid: m in {5, 10, 20, 40, 80, 160, 320, infinity}; h in {30, 60, 120, 240, 365, 730, infinity} days. Chosen by the lowest mean pooled Brier over the eight history lengths on 2025; ties: larger m, then longer h.
- Climatology (reference): the place's own hit rate by lead and calendar month from all its days before the issue day (place and lead if the month has fewer than 20), no recency weights.
- Reported, not judged: the first attempt's frozen estimate on the same 2026 days, per lead, tiers, per place reliability, the learning curve per place.

**Pass rule A** (2026, leads 1 to 3 together, full history unless stated). All three must hold:
1. Reliability: in every 10-point bin with 100 or more test days, pooled over the four places, came true is within 5.0 points of the mean said.
2. Brier lower than climatology's pooled, and lower at every place with 60 or more test days.
3. At every truncation length T = 0, 7, 14, 30, 60, 120, 365, the pooled Brier is no higher than the wider-data-only estimate's (at T = 0 they are equal by construction).
Fewer than 300 pooled test days: thin, not judged.

**B. Sky model weights per place**
- Truth: GOES-18 day cloud and four-word truth at each place's own point (every daylit hour, at least 3; `sky_truth.goes_day`), at all four places (Terrace too, so errors pool on one kind of truth).
- Forecast: each model's mean cloud over the same daylit hours at the place's own point (at least half present). Error E = model minus truth.
- Habit fix window 30 days, error window 60 days, both ending at t - L - 1 (the current method). Local bias b_loc = mean E over P's days in the window (n30 days); others' bias b_oth = mean E over the other places' days (at least 10). b = (n30 x b_loc + m x b_oth) / (n30 + m).
- Error: local mse_loc = mean (E - b)^2 over P's days in the 60-day window (n60 days); others' mse_oth = mean (E - b_q)^2 over the other places' days, b_q each other place's own 30-day bias (a place with fewer than 10 such days is left out; at least 20 days in all). mse = (n60 x mse_loc + m x mse_oth) / (n60 + m). If one part is missing the other is used alone; if both are, the model gets no weight that day.
- Weights 1 / mse among models present that day, then the 2% floor and 35% cap (`consensus.apply_guardrails`). Cloud = weighted mean of the habit-fixed daylit cloud, clipped to 0 to 100; classes at 30 and 70%. Cloudy becomes "Cloudy with sunny breaks" when (number of weighted models) x (weighted share of models whose raw daylit cloud is 70% or less) is at least k, the shipped `sky_breaks_k` for the place and lead (with equal weights this is exactly the shipped count). At least 5 weighted models, else the shipped rule's word that day.
- Methods: S, the shipped rule (24-hour climate-day median plus count, as `sky_breaks_check.py` "Shipped (24h dry)"); E, equal weights after the same habit fix; W_all, other places only (m = infinity); W_local, the current method on P's own days only (habit fix needs 10 days, error 20); W_pool, m chosen.
- Grid: m in {2, 5, 10, 20, 40, 80, 160, 320, infinity}, chosen by the highest mean pooled four-word right over the eight history lengths on 2025; ties: larger m. No separate recency half-life: the 30 and 60-day windows are the recency term.
- Score: four sky words right (Sunny, Partly cloudy, Cloudy with sunny breaks, Cloudy) on every test day with truth and a shipped word, the same days for every method; sky only, precipitation not scored (as `shipped_check.md`). Reported, not judged: three classes right, a three-class Brier from each method's (weighted) share of models in each class, "sunny breaks" said and right, per lead.

**Pass rule B** (2026, leads 1 to 3 together). All three must hold:
1. Pooled four-word right of W_pool minus S: paired bootstrap by week (ISO weeks resampled with every place and lead in them, 1,000 draws, seed 0), 95% interval above 0.
2. No place worse than S by more than 1.0 point.
3. At every truncation length T = 0, 7, 14, 30, 60, 120, 365, pooled four-word right of W_pool no lower than W_all's (at T = 0 they are equal by construction).

**C. Learning curve.** A and B at T = 0, 7, 14, 30, 60, 120, 365 and full, per place and pooled, on 2026 (A: Brier, said and came true; B: four words right), beside the wider-only and shipped references. Rows under 60 days labelled thin.

**Not tested.** W2 (joint word and high): Kitimat only, so nothing to pool across places. Wet words at MK Bay Marina and Lakelse Lake (no precipitation truth until CaPA). Rain against snow. Today and leads 4 to 14.

### Thin-history adaptive estimates: results (run 11 Dec 2026)
Script `backend/scripts/thin_history.py` (tests `tests/test_thin_history.py`), output `docs/research/thin_history/`: `results.md` (verdicts, tables, learning curves), `a_*.csv`, `b_*.csv`, `verdicts.json`; settings `frozen.json` (committed before 2026 was scored), `inner_A.csv`, `inner_B.csv`; diagnostics written after the run in `posthoc.md` and `posthoc_*.csv`. Every number here comes from them. Cache only, 0 Open-Meteo calls, 0 ECCC calls.

**Answer first: both fail. Nothing changes in the app.**
- Settings chosen on 2025 walk-forward: A m 20, h 365 days; B m 10.
- **A fails on reliability only**, as the first attempt did. Brier beats climatology pooled (0.1885 vs 0.2406) and at every place, and the place's own record never made it worse than the wider data at any truncation. But three judged bins miss by more than 5 points: 20 to 30% (said 26.5%, came true 39.8%), 50 to 60% (53.7% vs 44.9%), 60 to 70% (65.2% vs 77.2%). On the same days the first attempt's frozen estimate scored a slightly better Brier (0.1858), so walk-forward plus pooling did not fix it.
- **B fails all three parts.** Pooled four sky words right: shipped rule 60.8%, pooled weights 61.0% (gain +0.2 points, 95% interval -1.7 to +2.1); Kitimat and MK Bay Marina 1.5 points worse; below the other places' weights at 14 and 30 days of own history (60.3% and 60.5% vs 60.5%, unrounded 0.6031 and 0.6048 vs 0.6051).

**A, per place** (2026, leads 1 to 3; Brier, lower is better)

| Place | Test days | Said | Came true | Brier | Wider only | Climatology | First attempt |
|---|---:|---:|---:|---:|---:|---:|---:|
| Terrace | 963 | 61.1% | 60.7% | 0.1924 | 0.1927 | 0.2449 | 0.1933 |
| Kitimat | 975 | 65.8% | 68.4% | 0.1669 | 0.1723 | 0.2196 | 0.1629 |
| MK Bay Marina | 462 | 53.7% | 58.2% | 0.2172 | 0.2174 | 0.2558 | 0.2127 |
| Lakelse Lake | 489 | 51.6% | 51.1% | 0.1966 | 0.1970 | 0.2596 | 0.1912 |
| Pooled | 2,889 | 59.9% | 61.3% | 0.1885 | 0.1905 | 0.2406 | 0.1858 |

**B, per place** (2026, leads 1 to 3, four sky words right, 1,023 test days a place)

| Method | Terrace | Kitimat | MK Bay Marina | Lakelse Lake | Pooled |
|---|---:|---:|---:|---:|---:|
| Shipped rule | 59.2% | 62.5% | 63.9% | 57.6% | 60.8% |
| Equal weights after the pooled habit fix | 60.5% | 64.0% | 66.4% | 59.0% | 62.5% |
| Other places' weights only | 61.5% | 61.1% | 62.1% | 57.4% | 60.5% |
| Own record only (current method) | 62.0% | 60.8% | 62.8% | 57.6% | 60.8% |
| Pooled weights (m 10) | 62.4% | 61.0% | 62.5% | 58.1% | 61.0% |

Lead 1, pooled: shipped 62.0%, pooled weights 64.0%, equal weights after the habit fix 65.8%. The weights say "sunny breaks" less often (668 days vs the shipped 809) and are right more often when they do (78% vs 70%): the shipped k was set for a plain count, and the weights play down the three low-cloud models that vote for breaks.

**C, learning curve** (2026, pooled; own days kept before each issue day; under 60 days thin)

| Own days | 0 (thin) | 7 (thin) | 14 (thin) | 30 (thin) | 60 | 120 | 365 | Full |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A Brier (wider only 0.1905) | 0.1905 | 0.1896 | 0.1897 | 0.1897 | 0.1903 | 0.1903 | 0.1897 | 0.1885 |
| B four words right (other places 60.5%, shipped 60.8%) | 60.5% | 60.7% | 60.3% | 60.5% | 61.0% | 61.0% | 61.0% | 61.0% |

Per place curves in `results.md`. B is flat from 60 days because its windows are 30 and 60 days.

**What the failures say (post hoc, `posthoc.md`; not pre-registered, no verdict changes)**
- A's misses come from words whose hit rate moved between years, which a 365-day half-life cannot follow: partly cloudy came true 33.5% at Terrace in 2026 against 25.3% in 2024 to 2025 (Kitimat 40.8% vs 35.7%, MK Bay Marina 39.4% vs 33.2%), sunny 88.7% vs 80.9% at Terrace and 85.5% vs 76.2% at Lakelse Lake. The failing 20 to 30% bin is mostly partly cloudy days (250 of 294; said 26.3%, came true 38.8%).
- The 5-point rule is strict for bins of 100 to 300 days: an estimate that was perfectly calibrated by construction passes it in 54.5% of simulated years on these days (2,000 draws). The real misses (12 to 13 points in bins of 145 and 294 days) are far outside that.
- The own record adds little over the wider data at these four places (A pooled Brier 0.1905 to 0.1885). Good news for new places, but the four are within about 60 km (37 mi) of each other, so it says nothing yet about places far from any scored place.
- Equal weights after the pooled habit fix (a reference in B, not a candidate) beat the shipped rule at every place in both years: 2026 pooled +1.7 points (interval +0.1 to +3.3), 2025 +2.6 (+0.5 to +4.7). It changes the cloud class (habit-fixed daylit mean instead of the 24-hour median); the breaks count keeps the shipped k, over the models that have a habit fix.

**Honest notes**
- 2026 was already used by the first attempt, as stated in the pre-registration. No setting was changed after scoring 2026; the code was checked first with a dry run of the whole report on 2025 (inside the selection years). The `posthoc` step was added after the run, and one crash in it was fixed (a read-only array); it does not touch the registered numbers.
- "Equal at 0 days by construction" held in 2026 for both tests. In the 2025 selection run, B at 0 days (58.75%) differed slightly from the other places' weights (58.66%): a model with too few other-place days falls back on the place's own record alone, as registered.

## Sky word: equal weights after the pooled habit fix (live trial, pre-registered 12 Dec 2026, before it was built)

Owner approved switching this on under the beta label, with nightly satellite checks and a switch back if it does worse (11 Dec 2026). Its history numbers are post hoc (the thin-history B section above: it was a reference method, not a candidate), so the real test is this live trial, fixed here before any live day is scored.

What changes (days 1 to 3 only; today and days 4 to 14 keep the shipped rule; a wet day keeps its rain or snow word):
- C(j) = model j's mean cloud over the day's daylit hours (sun 5 degrees or more up, `sky.local_day_times`), from the run that made the forecast; needs at least half the daylit hours.
- Habit fix b(j, lead) = (n x local + 10 x others) / (n + 10), where local is the mean of (model minus GOES-18 day cloud) over the place's last 30 days at that lead (n days), and others is the same mean over the other places together (needs 10 days or more). A searched place with no satellite record of its own uses others, meaning all four starting places together.
- Cloud = the plain mean over models of (C(j) minus b(j)), clipped to 0 to 100; the class comes from the shipped cut-offs (`sky_class`). Models without a habit fix are left out; fewer than 5 models left: the shipped word is used.
- Cloudy with sunny breaks: the shipped count and k per lead, over the models that have a habit fix.
- Settings are those of the post hoc run (m 10, windows 30 days); nothing is tuned on live days.

Live check (nightly, Kitimat, Terrace, Lakelse Lake, MK Bay Marina; leads 1 to 3; dry days with a GOES-18 day word):
- Both words are kept every night: the new one (published) and the shipped one (computed the same night, not published). Each is scored against the GOES-18 word for the day (sunny, partly cloudy, cloudy with sunny breaks, cloudy), as in the B section.
- Primary measure: share of words right, pooled over places and leads, new minus shipped, with a 95% week-block bootstrap interval (1,000 draws, seed 0).
- Switch back to the shipped rule if, at 60 live days, the new word is right less often than the shipped word (difference below 0). Early switch back at 30 live days if the whole interval is below 0.
- Keep it if, at 60 live days, the difference is 0 or more. The verdict, both numbers and the interval go in this file and to the owner, worse or better.
- Missing nights (no GOES-18 scan, failed job) are left out, not filled. The trial ends at 60 scored days, however many calendar days that takes.

## Snow depth from each model's own snowfall (pre-registered 12 Dec 2026, before any result)

Why: on 12 Dec the app showed "Snow ≈13 cm" for Kitimat on 16 Dec while another forecaster showed 1 to 3 cm. Two parts of our method may run high: depth = consensus water x the median model snow share x 10 (1 mm of water = 1 cm of snow), which counts a warm model's rain water as snow and uses 10 to 1 at about 0 °C, where coastal snow is wet. Owner asked for research and a fix only if it is better (12 Dec 2026).

Methods (days 1 to 5; the same day weights, guardrails and climate day, 06 UTC to 06 UTC, as precipitation):
- S0, shipped: the depth the app shows today, exactly as `ios/ForecastShared/Screens/ValueText.swift` and `publish.py` make it (0 when the day word is rain).
- S1, candidate: the weighted consensus of each model's own Open-Meteo snowfall (cm) over the climate day.
- S2, reference only (not a candidate): S0 with the water-to-snow ratio set by the day's consensus mean temperature (5 to 1 at 0 °C or warmer, 10 to 1 at -5 °C or colder, straight line between).

Truth: ECCC climate-daily TOTAL_SNOW (cm) at Terrace A (1068134) and every other BC station that reports TOTAL_SNOW on 80% or more of winter days, forecasts made for each station's point; winters (1 Nov to 31 Mar) 2024-25 and 2025-26, from archived model runs only (no look-ahead).

Measures (all pooled over stations and leads 1 to 5, scored days = truth or S0 or S1 at 1 cm or more):
- Primary: mean absolute depth error (cm), S1 minus S0, with a 95% week-block bootstrap interval (1,000 draws, seed 0).
- Secondary: share of days with a big miss (error 5 cm or more); share of truth snow days (1 cm or more) the method shows as snow.

Pass (ship S1 in Python, Swift and the website together): the primary interval is entirely below 0, the big-miss share is not higher, and S1 is not worse than S0 by more than 0.5 cm at any station in either winter. Otherwise keep S0 and report. Before and after numbers go to the owner either way.

Report only (no pass rule): how often day 3 to 5 precipitation amounts miss station truth by 10 mm or more, wet days only, and whether that miss has a lasting habit (bias) by amount; and the 16 Dec 2026 Kitimat case (forecasts saved 12 Dec) scored against Kitimat Forest Ave precipitation and snow on ground, Terrace A and the HRDPA archive.

Results, first attempt (11 Dec 2026, `backend/scripts/snow_depth.py`, `docs/research/snow_depth/results.md`): **not run as registered, no verdict.** 78 BC stations meet the 80% rule (`stations.csv`); their archived runs (precipitation, snowfall and temperature, leads 1 to 5, both winters with the 60-day warm-up) cost about 373 weighted Open-Meteo calls a station, about 28,700 for the 77 not yet cached, against the run's cap of 2,000. Only 24 of the 78 keep ECCC's 06 to 06 UTC day (ECCC glossary, https://climate.weather.gc.ca/glossary_e.html: "the climatological day begins at the 0601 UTC observations"); the volunteer sites total morning to morning. Rules unchanged; the lead chooses how to proceed. Pipeline check at Terrace A alone (one station, not the test): mean absolute error S0 2.38 cm, S1 2.61, S2 2.24 on 455 scored days; S1 minus S0 +0.23 cm, interval -0.10 to +0.61; big misses S0 9.7%, S1 10.3%. Archive gaps: ECMWF AIFS has no snowfall, NOAA GFS none in winter 2024-25. Kitimat (report only, snow on the ground rise and station water) and day 3 to 5 precipitation misses at Terrace A: in the results file.

Amendment (lead, 12 Dec 2026, written before any station other than Terrace A and Kitimat was scored): the truth set is cut to the stations whose daily snowfall uses ECCC's climatological day, 06 UTC to 06 UTC (ECCC glossary, https://climate.weather.gc.ca/glossary_e.html), the same day our forecasts use. Volunteer stations total morning to morning local time, several hours off that day, so scoring them against our day would mix a timing error into the depth error. Rule, decided from data and not from results: a station from the 78 that meet the 80% TOTAL_SNOW rule stays in if ECCC climate-hourly has a reading for 80% or more of its winter hours in both winters. Terrace A was already seen (pipeline check above) and stays in, as it meets the rule. Everything else in the pre-registration is unchanged: S1 is the only candidate, S2 stays a reference, the measures and the pass rule are the same. If S2 turns out better than S0 and S1, it is not shipped from this test; it becomes a new candidate, pre-registered and tested on data this test did not use.

Results, registered test on the amended set (12 Dec 2026, `backend/scripts/snow_depth.py`, `docs/research/snow_depth/results.md`): **FAIL, keep S0.** 12 of the 78 stations meet the amendment's hourly rule (`stations.csv`); 2,727 scored days, leads 1 to 5. Primary: S1 minus S0 +0.30 cm (+0.12 in), 95% week-block interval +0.17 to +0.42 (needed entirely below 0). Big misses (5 cm or more): S0 9.1%, S1 11.4% (needed not higher). Stations: S1 worse than S0 by more than 0.5 cm in 9 station-winters, at Victoria, Comox, Port Hardy, Abbotsford and Vancouver (largest +1.85 cm, Abbotsford 2025-26); S1 beats S0 in both winters only at Williams Lake and Kamloops. Mean absolute error S0 2.15 cm, S1 2.44, S2 2.13; truth snow days shown as snow S0 59.6%, S1 51.0%, S2 55.7%. S2 (reference) minus S0 -0.02 cm, interval -0.08 to +0.04: not clearly better, and never shipped from this test. Report only: day 3 to 5 wet days missed by 10 mm or more 12.5% (2024-25) and 11.5% (2025-26); forecasts of 10 to 20 mm ran high in both winters (mean +3.1 and +2.7 mm, median +4.8 and +4.2), 20 to 40 mm more so (median +9.7 and +8.2). Meteo-France leaves S0 and S1 almost unchanged (S1 minus S0 +0.30 with, +0.31 without). Open-Meteo for this step 4,103.8 weighted calls.

## Adding NOAA AI-GFS and NOAA HGEFS (pre-registered 12 Dec 2026, before any result)

Owner asked to test both (12 Dec 2026), after comparing with an app that shows 12 models. Checked live 12 Dec at Kitimat: Open-Meteo serves `ncep_aigfs025` (16 days) and `ncep_hgefs025_ensemble_mean` (9 days); Australia's ACCESS-G, Korea's KMA and GraphCast returned no data.

Methods: P, the shipped pool of 9 deterministic models; P+A, P plus AI-GFS as a tenth source; P+H, P plus HGEFS (the ensemble mean, as one source). Same weights, guardrails, habit fix and climate day as shipped; the new source enters the 60-day error and 30-day habit windows like any other.

Data and days: archived runs only (Open-Meteo Previous Runs, `backend/scripts/backtest.py`), Kitimat Forest Ave and Terrace A station truth. AI-GFS's archive starts January 2026, so January and February 2026 warm up the windows and days scored run from 1 Mar 2026 to the last archived day, the same days for every method. HGEFS: the same, if Previous Runs keeps it from early enough; if not, it is recorded and scored live from now on with no weight (the locked rule for ensembles: no weight until 60 days of our own record and a backtest show it helps), and tested on those days with this rule once 60 days exist.

Measures: mean absolute error of the daily high, the daily low (°C) and precipitation (mm); primary pooled over both places and leads 1 to 7; days 8 to 14 separately; week-block bootstrap 95% intervals (1,000 draws, seed 0). Secondary: share of sky words right against GOES-18 at the four starting places, days 1 to 3, with the live sky rule.

Pass (a source is added to the pool, in Python, Swift and the website together): (a) none of high, low or precipitation is worse than P by more than 1% at either place, leads 1 to 7; (b) at least one of the three is better pooled with its whole interval below 0; (c) days 8 to 14 are not worse by more than 2% on any of the three; (d) the sky share right is not lower by more than 1 point. Otherwise it stays out (and HGEFS keeps being recorded). Before and after numbers go to the owner either way.

Results (12 Dec 2026, `backend/scripts/pool_add.py`, `docs/research/pool_add/results.md`): **both fail; neither joins the pool.** Previous Runs keeps both from 22 Jan 2026 (HGEFS with gaps before July: 46% of February's hours, 71% of March's), so P+H was run as registered. Leads 1 to 7, 1 Mar to 9 Dec 2026, identical days, mean absolute error against P (P: high 1.400 °C, low 1.251 °C, precipitation 3.111 mm pooled):
- AI-GFS: high +0.08% (interval -0.83% to +1.01%), low -1.13% (-2.34% to -0.13%), precipitation +0.06% (-2.29% to +3.16%) pooled; but precipitation +2.42% at Kitimat (fails a; Terrace -3.41%). Days 8 to 14 at Kitimat (Single Runs, 1 Jul on): high +0.12%, low -1.79%, precipitation +2.39% (fails c). Sky words right 62.9% against 64.1%, -1.15 points (interval -2.39 to +0.18; fails d).
- HGEFS: high -0.05% (-0.58% to +0.47%), low -0.82% (-1.59% to -0.11%), precipitation +1.45% (+0.79% to +2.18%) pooled; precipitation +1.43% at Kitimat and +1.47% at Terrace (fails a). Sky 63.1%, -0.98 points (within d). Days 8 to 14 not measured (over the call cap; cannot change the fail).
- Both pass (b) on the low only. Not done: days 8 to 14 at Terrace A (about 2,360 weighted calls). HGEFS stays out and keeps being recorded from 12 Dec 2026 with no weight; AI-GFS is not added anywhere.

## Snow or rain from our own temperature (pre-registered 12 Dec 2026, before any result)

Why: on 12 Dec 2026 it snowed in Kitimat at +0.3 deg C (32.5 deg F), 100% humidity, while the app said cloudy now and rain later. The models decide rain or snow from their own temperature, which ran +1 to +4 deg C there; our habit fix corrects the temperature but not the phase. The snow test's report-only Kitimat section already showed it: on days the snow on the ground rose, the shipped method showed snow only 46.3% of the time.

Question: does deciding the phase from our corrected temperature and the models' humidity (wet-bulb) show snow days as snow more often, without turning rain days into snow?

Methods (day forecasts, 06 to 06 UTC climate day, the 9 deterministic models, Open-Meteo Previous Runs):
- **P0 (shipped):** median over the wet models (day total 1 mm or more) of each model's snow share (snowfall cm / 0.7 / precipitation mm, capped at 1); snow at 0.8 or more, rain at 0.2 or less, mixed between (`wxc.hourly`).
- **P1 (candidate):** for every hour of the day, Tc = the equal-weight mean over models of (the model's hourly temperature minus its habit fix for that lead, the mean of its 30-day high and low habit fixes, windows ending lead + 1 days before the day, as shipped); RH = the median of the models' hourly relative humidity; Tw = wet-bulb from Tc and RH (Stull 2011). Hour phase: snow (1) if Tw is 0.5 deg C or below, rain (0) if 1.5 or above, mixed (0.5) between. Day share = the hour phases weighted by the models' median hourly precipitation (hours with 0.1 mm or more; if none, every hour equally). Day class: snow at 0.8 or more, rain at 0.2 or less, mixed between (the shipped cutoffs).
- Phase only: both methods classify every truth day, whatever the chance of precipitation.

Truth:
- **Kitimat (primary)**, ECCC climate-daily, Kitimat Forest Ave 1064324: a **snow day** has a rise of 1 cm or more in snow on the ground (next morning's reading, as in the snow test) and 1 mm or more of station precipitation. A **rain day** has 2 mm or more of precipitation, no rise in snow on the ground, and a station daily mean of 2.0 deg C or more. Other wet days are left out and counted.
- **Terrace A (guard)**, ECCC 1068134: snow day TOTAL_SNOW 1 cm or more and TOTAL_RAIN 0; rain day TOTAL_RAIN 2 mm or more and TOTAL_SNOW 0.
- Winters 2024-25 and 2025-26 (1 Nov to 31 Mar). Leads 1 to 3 pooled are primary; leads 4 and 5 report only.

Measures: share of snow days shown as snow (hit); share of rain days shown as snow (false snow). Also reported: the same with "snow or mixed".

Pass (all four):
- (a) Kitimat hit: P1 at least 15 points above P0.
- (b) Kitimat false snow: P1 no more than 5 points above P0.
- (c) Kitimat hit: P1 above P0 in each winter.
- (d) Terrace A: false snow no more than 5 points above P0, and hit not lower.

If it passes, the app and website use P1 for the hourly and daily rain or snow word and the snow amount's phase, and "now" uses the station's measured wet-bulb with the same thresholds when something is falling. The thresholds are fixed here; a threshold sweep is report only and is not used to choose. If it fails, nothing ships.

### Result and what shipped

**P1 passed all four checks.** Across both winters at leads 1 to 3, Kitimat snow hits rose from 21.79% to 61.54% (78 trials). False snow stayed at 0.00% (90 trials). At Terrace A, hits rose from 42.59% to 87.96% and false snow from 0.00% to 0.89%. [Full results](research/snow_phase/results.md)

Published hours, three-hour blocks, today and daily words and snow shares use P1 where a model has a daily fix. Only corrected models contribute temperature. Humidity and precipitation use all available models. Today and now use lead 1. When precipitation is falling, now uses the final station temperature and humidity or dew point, then the nearest forecast hour's P1 phase. Where P1 is unavailable, P0 remains. Searched places keep P0. The test measured daily phase only.

## Snow or rain from the weighted temperature (pre-registered 22 Dec 2026, before any replay result)

Why: on 22 Dec 2026 ECCC warned of 25 to 50 cm (10 to 20 in) of snow, "near 50 cm" at Kitimat, by Wednesday evening. The app had 47 mm (1.9 in) of water for Wednesday but called only 56% of it snow (about 26 cm, 10 in). P1 averages every corrected model equally, so two coarse models at +4 to +5 deg C (39 to 41 deg F) pulled the phase temperature about 1 deg C (1.8 deg F) above the temperature the app itself publishes, which stayed near 0 deg C. Honest note: that day's numbers were seen before this was written (P2 gives about 44 cm, 17 in); it is the reason for the test and is not part of it.

Methods (everything as in the P1 test above: days, leads, truth, replay data, wet-bulb cutoffs, day classes):
- **P1 (shipped):** Tc = the equal-weight mean of the corrected models.
- **P2 (candidate):** Tc = the weighted mean, with the temperature weights the hourly forecast already uses (inverse of the mean of the 60-day high and low squared errors, 2% floor and 35% cap, `wxc.hourly.temp_weights`), known on the issue date. Models without a weight or a fix are left out; with no weights at all, P1.

Pass (all five; leads 1 to 3 pooled decide):
- (a) Kitimat hit: P2 at least 5 points above P1.
- (b) Kitimat false snow: P2 no more than 5 points above P1.
- (c) Kitimat hit: P2 not below P1 in either winter.
- (d) Terrace A: false snow no more than 5 points above P1, and hit not lower.
- (e) Terrace A snow amount (the models' median hourly water x the hour's snow share, 1 mm = 1 cm, against TOTAL_SNOW, every day with both): P2's mean absolute error no more than 0.10 cm (0.04 in) above P1's.

If it passes, P2 replaces P1 wherever P1 is used. If it fails, nothing ships. Script: `backend/scripts/snow_phase_weighted.py`, output `docs/research/snow_phase_weighted/`.

Result (22 Dec 2026): **FAIL on (e), nothing ships.** Leads 1 to 3: Kitimat snow hits 61.54% to 70.51%, false snow 0.00% both; Terrace A hits 87.96% to 94.44%, false snow 0.89% to 0.44%. But Terrace A's snow amount miss rose from 0.73 to 0.92 cm a day (0.29 to 0.36 in). On its 18 trials with 10 cm (4 in) or more, both ran far too low (P1 by 6.6 cm, P2 by 5.8 cm; 2.6 and 2.3 in). [Full results](research/snow_phase_weighted/results.md)

## Track-record weights for rain or snow, with melting (pre-registered 22 Dec 2026, before the test stations were scored)

Why: the owner asked for models that run warm to count less in the rain or snow call, as they do for temperature, and for better snow amounts. The test above showed weights name snow better but pile up too much near freezing.

Development (Terrace A and Kitimat only, both winters, already seen, so not evidence): on wet days near freezing JMA and CMA stayed 0.9 to 1.7 deg C (1.6 to 3.1 deg F) too warm after their habit fix, and weights cut the group's warm error from +0.64 to +0.32 deg C at Terrace A and from +0.44 to +0.20 at Kitimat (lead 1). Several accumulation rules were tried at Terrace A; the one below was chosen.

Methods (leads 1 to 3, 06 to 06 UTC days; the day's water is the shipped weighted amount without the rain trim, spread over the hours as the models' median hourly water):
- **P1 (shipped):** phase from the equal mean of corrected models. Depth as the app shows it: 1 mm = 1 cm, all of it on a snow day, the share on a mixed day, none on a rain day or when the chance is under 50%.
- **P3 (candidate):** phase from the weighted mean (P2 above). Depth: each hour's snow water minus melting, never below 0, 1 mm = 1 cm; none when the chance is under 50%. Melting is 0 mm an hour at a wet-bulb of -0.5 deg C (31.1 deg F) or colder, rising in a straight line to 0.5 mm (0.02 in) an hour at 1.0 deg C (33.8 deg F) or warmer.
- **P4 (second candidate, added at the owner's request on 22 Dec 2026, also before any test station was scored):** P3, but a source is left out of the rain or snow temperature at a place, for that lead, while its 60-day squared error there is more than twice the median source's. On the development places this leaves out JMA and CMA most days (JMA 606 and CMA 451 of 906 at Terrace A; 347 and 483 at Kitimat) and others rarely.

Test stations: the eleven kept stations of the snow depth test other than Terrace A (`docs/research/snow_depth/stations.csv`; Victoria, Comox, Port Hardy, Williams Lake, Abbotsford, Vancouver, Penticton, Cranbrook, Kamloops, Fort St. John, Fort Nelson, less any without humidity data). None was used in development.

Truth: TOTAL_SNOW. Snow day: 1 cm or more, and at least 0.8 cm for each mm of station water. Rain day: 2 mm or more of water and no snow.

Pass (all, pooled over the test stations and both winters):
- (a) Mean absolute snow error over all days: P3 not above P1.
- (b) The same on days with 10 cm (4 in) or more: P3 no more than 0.3 cm (0.12 in) above P1.
- (c) No station's all-day error more than 0.2 cm (0.08 in) above P1.
- (d) Snow days shown as snow: P3 not below P1.
- (e) Rain days shown as snow: P3 no more than 2 points above P1.

P4 is judged by the same five marks against P1. If one candidate passes, it replaces P1 everywhere P1 is used; if both pass, the one with the lower (a). If neither passes, nothing ships. Script: `backend/scripts/snow_melt.py`, output `docs/research/snow_melt/`.

**Result (23 Dec 2026): P3 and P4 both pass all five marks; P4 ships** (the lower all-day miss, by a hair: the two are the same to 0.01 cm). Eleven stations, two winters, leads 1 to 3, 9,918 station-days:

| Measure | P1 (before) | P4 (after) |
|---|---:|---:|
| Snow amount, all days, average miss | 0.33 cm (0.13 in) | 0.29 cm (0.11 in) |
| Days with 1 cm or more | 2.08 cm (0.82 in) | 2.14 cm (0.84 in) |
| Days with 10 cm or more (66) | 6.52 cm (2.57 in) | 6.72 cm (2.65 in) |
| Snow days shown as snow | 96.6% | 96.6% |
| Rain days shown as snow | 1.4% | 1.5% |

What it does not fix: on big snow days the forecast is still about 6.7 cm (2.6 in) too low on average, slightly worse than before. The miss there is mostly water, not rain against snow: the averaged water amount runs low in storms. That is the next question to register. On the development places, already seen and so not evidence, snow days shown as snow rose from 61.5% to 73.1% at Kitimat and from 88.0% to 94.4% at Terrace A.

Other sources looked at the same evening for the same job (temperature on wet days near freezing, Kitimat, leads 1 and 2, same days): GraphCast 1.76 deg C typical miss against 1.80 for the equal average of the nine (42 days, ends early 2026), the Korean model 1.73 against 1.50 (81 days), NOAA AI-GFS and HGEFS too few days to judge (4 and 7). None is added. ECMWF AIFS, an AI model, is already one of the nine (1.65, better than ECMWF IFS at 2.01). A look only, not a registered test.

## The same method for every value (owner, 23 Dec 2026)

Highs, lows and hourly temperatures have learned from each source's misses since the start: a habit fix, then weights from inverse squared error with a 2% floor and 35% cap. Other values did not. Before this work:

| Value | How it was combined | Learns from misses? |
|---|---|---|
| High, low, hourly temperature | habit fix, inverse 60-day squared error | yes |
| Rain amount | inverse 60-day average miss, no floor or cap, then the rain correction | partly |
| Rain or snow | plain average of corrected temperatures (P4 since 23 Dec 2026) | partly, now yes |
| Chance of rain | share of sources, one vote each | no |
| Sky word (days 1 to 3) | cloud habit fix, then equal weights | partly |
| Wind, gusts, humidity, hourly cloud | median of the sources | no |

Rule for every value: the adaptive version replaces the old one only where it is better on past weather it was not tuned on.

### Rain amount and chance of rain (pre-registered 23 Dec 2026, before the test stations were scored with these rules)

Tuned on Terrace A and Kitimat only (winters 2024-25 and 2025-26, leads 1 to 3). Test: the eleven other kept snow-depth stations, same winters and leads. The rain correction (`rain_trim`) is applied after every amount rule, as live.

- **A0**: live. Inverse 60-day average miss. **B1**: inverse 60-day squared miss, 2% floor, 35% cap, as temperatures. **B2**: B1, leaving out a source while its squared miss is over twice the median source's.
- **C0**: live chance, one vote per source (1 mm or more). **C1**: votes weighted by the inverse 60-day Brier score of each source's own yes or no (plus 0.02), 2% floor, 35% cap. **C5**: half C0, half the weighted average of each source's own hit rate (how often it was wet here, last 120 days, when that source said wet, or dry; 5 days of the place's average added).

Pass, amount, against A0: (a) lower average miss, 95% week-block interval below zero; (b) days of 10 mm or more no more than 0.1 mm worse; (c) no station more than 0.1 mm worse; (d) forecast total over gauge total no further from 1. Pass, chance, against C0: (a) lower Brier score, interval below zero; (b) no station more than 0.005 worse; (c) right side of 50% no more than half a point less often. If two pass, the lower (a). Script `backend/scripts/adaptive_rain.py`, output `docs/research/adaptive_rain/`.

**Result (23 Dec 2026): B2 and C1 ship.** Eleven stations not used for tuning, 9,921 station-days ([table](research/adaptive_rain/results.md)):

| | Before | After | Change, 95% interval |
|---|---:|---:|---|
| Rain amount, average miss | 1.670 mm (0.066 in) | 1.628 mm (0.064 in) | -0.042 (-0.061 to -0.024) |
| Rain amount, 10 mm or more fell | 6.46 mm (0.25 in) | 6.31 mm (0.25 in) | |
| Chance, Brier score | 0.1134 | 0.1101 | -0.0034 (-0.0044 to -0.0024) |
| Chance on the right side of 50% | 83.6% | 84.6% | |

C5 scored better on average (0.1022) but failed (b): Fort St. John got 0.0068 worse. It gets one more try on stations outside BC, registered first. Days 4 and 5, same stations: amount 2.314 to 2.278 mm, Brier 0.1533 to 0.1510. Full Kitimat year (Jan to Oct 2026, 301 days, already seen, without the rain correction): amount better on days 1 to 5 (day 1 2.478 to 2.381 mm) and worse on days 6 and 7 (4.475 to 4.562, 4.796 to 4.835), so the amount rule stops at day 5; chance better on all seven days (day 1 Brier 0.0922 to 0.0813).

### Hourly wind speed and humidity (pre-registered 23 Dec 2026, before any station but Terrace A was scored)

Tuned on Terrace A only (Sep 2024 to Aug 2026, hourly). Test: the eleven other BC stations of the rain test; Kitimat is reported apart. Truth: ECCC hourly wind speed and relative humidity. Leads 1, 2, 3 and 5.

- **now**: live, the median of the sources.
- **match**: each source moved to the station's own average and spread, using the 60 days known when the forecast is made (20 at least): `station mean + (station spread / source spread) x (source - source mean)`, stretch capped at 4. Weights from the inverse squared error left after that, 2% floor, 35% cap, leaving out a source over twice the median source's.
- **half**: as match, with the stretch multiplied by the square root of the source's correlation, so a source that follows the station poorly swings less.
- **shift**: the average only, no stretch.

Pass, against now: (a) lower average miss, 95% week-block interval below zero; (b) lower root mean square miss; (c) no station more than 3% worse; (d) the top band (wind 30 km/h or more, humidity 80% or more) no worse. If several pass, the lowest (a). Script `backend/scripts/adaptive_air.py`, output `docs/research/adaptive_air/`.

**Result: half ships for wind, match for humidity.** Eleven stations, 866,100 station-hours ([table](research/adaptive_air/results.md)):

| | Before | After | Change, 95% interval |
|---|---:|---:|---|
| Wind, average miss | 6.12 km/h (3.80 mph) | 4.49 km/h (2.79 mph) | -1.63 (-1.72 to -1.55) |
| Wind, station at 30 km/h (19 mph) or more | 20.21 km/h (12.6 mph) | 11.76 km/h (7.3 mph) | |
| Wind, station under 10 km/h (6 mph) | 2.71 km/h (1.7 mph) | 3.98 km/h (2.5 mph) | |
| Humidity, average miss | 8.04 points | 7.19 points | -0.85 (-0.93 to -0.77) |

Every station got better on both. The cost is calm hours: the old forecast was about 5 km/h too low on average, so it was right more often when the air was still. Match was better than half for strong wind (9.45) but slightly worse overall; the rule set beforehand picks the lowest average miss.

A first run counted ten stations by mistake (Fort Nelson was still downloading); it was thrown away and the check now asks for all eleven. Its winners were the same.

Reported apart: Kitimat Forest Ave wind 2.90 to 2.47 km/h with half, humidity 6.99 to 6.02 with match; Terrace town (its own station, since January 2025) 2.91 to 2.70 and 9.43 to 7.33. The airport at Terrace averages 14.7 km/h against 5.2 in town over the same hours, so the town never learns wind from the airport.

**Changed to match for wind later the same day.** The rule above picked half on average miss. The owner then asked for strong wind to be fixed, and there match misses by 9.45 km/h (5.9 mph) against 11.76 (7.3 mph); all hours give up 0.03 km/h (4.49 to 4.52). Both beat the old forecast (6.12). This is a choice between two forms that had both passed, not a new test.

Live from the next nightly run (`backend/wxc/airscore.py`), at places with their own ECCC station and at Terrace. Yuma, Lakelse Lake, MK Bay, Tsawwassen, and searched places keep the middle value: no hourly record there yet.

### Hourly chance of rain (pre-registered 23 Dec 2026, before the eleven test stations were scored)

Tuned on Terrace A; test: the eleven other stations, two winters, leads 1 to 3. Truth: whether the airport's hourly report names rain, drizzle, snow or ice falling (hour of the report).

- **H0**: live, share of sources with 0.2 mm or more in the hour, one vote each.
- **H1**: the same votes, each weighted by that source's daily record of wet or dry (rule C1 above, already in the nightly scores).
- **H2**: weighted by the source's own 60-day hourly record of wet or dry, same guardrails.

Pass, against H0: (a) lower Brier score, 95% week-block interval below zero; (b) no station more than 0.003 worse; (c) right side of 50% no more than half a point less often. H1 ships if it passes, unless H2 passes and is at least 0.002 better, because H2 needs a new nightly score. Script `backend/scripts/adaptive_hour_rain.py`, output `docs/research/adaptive_rain/hourly.md`.

**Result: H2 ships, H1 does not.** Eleven stations, 238,929 station-hours ([table](research/adaptive_rain/hourly.md)): Brier 0.1249 to 0.1245, change -0.0003 (-0.0005 to -0.0001), a very small gain; H1 failed (0.1250). H2 is used only where the station has an hourly gauge. The live record counts a wet hour by the gauge (0.2 mm or more), the test counted it by the observer's report.

### Hourly temperature where only the days were scored (pre-registered 23 Dec 2026, before scoring)

Kitimat's hourly temperature has the full method. Terrace and the test places have scored days but plain-average hours. Test: Terrace A and the eleven other stations (nothing is tuned here: the rule is Kitimat's, unchanged), two winters, leads 1 to 3, truth ECCC hourly temperature.

- **T0**: plain average of the sources. **T1**: each source less its 30-day average miss at that UTC hour, weights from its 60-day squared daily errors (2% floor, 35% cap).

Pass: (a) lower average miss, 95% week-block interval below zero; (b) no station more than 0.05 deg C worse; (c) hours at 0 deg C or below no worse. Script `backend/scripts/adaptive_hour_temp.py`, output `docs/research/adaptive_air/temperature.md`.

**Result: T1 ships.** Twelve stations, 260,646 station-hours ([table](research/adaptive_air/temperature.md)): average miss 1.51 to 1.40 deg C (2.71 to 2.51 deg F), change -0.110 (-0.134 to -0.082); at 0 deg C or below 2.07 to 1.91; Terrace A 1.62 to 1.25. Worst station Victoria Intl A, 0.91 to 0.95. Checked at Terrace's town station too (8 Jul to 22 Dec 2026, leads 1 to 3, six of the nine sources, not registered): 1.32 to 1.14 deg C, and 2.64 to 1.59 in the cold week of 16 Dec, though on the night of 22 Dec it was about 3 deg C too warm. Used where highs and lows are scored on days 1 to 4 and the station's hours are known: Terrace against its town station, the test places against their own.

### Rain at Terrace

The town has no rain gauge, so its amounts and chance were a plain average. They now use each source's record at the airport gauge (`pcp_airport` in `scores.json`), days 1 to 5 for amounts and 1 to 7 for chance. At that gauge, two winters: day 1 plain average 3.24 mm, by record 2.61 mm; day 2 3.14 and 2.63; day 3 3.49 and 3.08; day 4 4.04 and 3.59; day 5 4.01 and 3.74. Days with 10 mm or more were better on day 1 (7.42 to 6.43) and slightly worse on days 4 and 5 (7.94 to 8.28, 8.79 to 9.31). Terrace A was a tuning station, so this is not an independent test; the rule itself passed on the other eleven.

### Hourly wind direction (pre-registered 23 Dec 2026, before any direction data was read)

Test: the eleven BC stations of the wind test; Terrace A, Kitimat and Terrace town are reported apart. Only hours with 5 km/h or more at the station, where a direction means something. Miss = the angle between forecast and station, 0 to 180 degrees.

- **D0**: live, the average of the sources' arrows, longer arrows (stronger wind) counting more.
- **D1**: the same with every arrow one length, times its weight from the inverse 60-day average of 1 - cos(miss), plus 0.05, 2% floor, 35% cap.
- **D2**: D1 after turning each source by its own 60-day average turn against the station.

Pass, against D0: (a) lower average miss, 95% week-block interval below zero; (b) no station more than 1 degree worse; (c) hours of 20 km/h or more no worse. Script `backend/scripts/adaptive_direction.py`, output `docs/research/adaptive_air/direction.md`.

## Rain and snow water by kind of day (pre-registered 23 Dec 2026, before the deciding places were scored)

Why: at Kitimat, 28 Nov to 22 Dec 2026, day 1 amounts added to 389 mm (15.3 in) and the gauge caught 277 mm (10.9 in). The excess was on mild days, while cold days ran a little low. The 5/15 trim stops at 15 mm (0.59 in), so it leaves mild storms alone, and it never raises a cold day.

**Rule W (one candidate).** A is the shipped weighted amount before the trim. T is the median source's middle of high and low. Two factors from the 120 days known at issue, same lead, at least 15 pairs, otherwise 1: mild, from days with T above 1 deg C (33.8 deg F); cold, from the rest. Factor = (gauge sum + 100 mm) / (A sum + 100 mm). The mild factor is held between 0.5 and 1, so it only lowers; the cold one between 1 and 1.5, so it only raises. They mix in a straight line from all cold at 0 deg C (32 deg F) to all mild at 2 deg C (35.6 deg F). It replaces the 5/15 trim on days 1 to 5. The chance of rain does not change.

Chosen from nine forms on Kitimat and the twelve winter stations of the tests above, already seen, so not evidence.

**Deciding places:** Squamish, Powell River, Victoria, Vancouver and Ottawa, 1 Oct 2025 to the end of the cache, all seasons, leads 1 to 5 (`backend/scripts/rain_regime.py`). Honest limit: a one-factor correction was scored there on 18 Dec; the two-factor form never was.

**Pass (all), W against the live rule:** (1) average miss at least 2% lower and the 95% interval of the difference, in 7-day blocks, below zero; (2) root mean square miss not higher; (3) none of the five more than 2% worse; (4) on days we say 20 mm (0.8 in) or more, the average lean no further from zero; (5) days at or below 1 deg C no more than 2% worse; (6) hits over hits, misses and false alarms at 20 mm no more than 0.02 lower; (7) Kitimat and Terrace airport, same dates, each no worse.

Days on which 20 mm or more *fell* are reported, not judged: scoring only those days rewards saying too much every day, which is the fault being fixed.

**Snow.** If W passes, its amount goes through the live snow rule (P4) on the eleven stations of the melting test. It is used for snow only if the all-day miss is no higher and the miss on days of 10 cm (4 in) or more is lower. Otherwise snow keeps today's water.

**Result: W passed all seven marks and is live** (10,755 forecasts at the five deciding places, [table](research/rain_regime/results.md)):

| | 5/15 trim | Rule W |
|---|---:|---:|
| Average miss | 2.416 mm (0.095 in) | 2.325 mm (0.092 in) |
| Forecast total over gauge total | 1.107 | 1.013 |
| Average lean on days we say 20 mm (0.8 in) or more | +2.84 mm | -1.39 mm |
| Kitimat, average miss | 3.239 mm | 3.148 mm |
| Kitimat, forecast over gauge | 1.18 | 1.09 |
| Terrace airport, average miss | 2.698 mm | 2.479 mm |
| Terrace airport, forecast over gauge | 1.21 | 1.03 |

The cost, reported and not judged: on days when 20 mm or more fell, the average miss rises from 13.65 to 14.37 mm.

**Snow uses W's water too** (11 stations, 9,918 days, [table](research/rain_regime/snow.md)), a small gain: all days 0.287 to 0.283 cm, days of 5 cm (2 in) or more 4.26 to 4.13 cm, days of 10 cm (4 in) or more 6.77 to 6.52 cm. Big snow days are still under-called.

## A track record for places with no station of their own (pre-registered 23 Dec 2026, before scoring)

Script `backend/scripts/nearby_record.py`; day-ahead archives of 29 Nov 2026 at each place's own point, nine sources, days 1 to 7, March 2025 to October 2026.

**MK Bay Marina.** Kitimat Haisla Village (BC Ministry of Environment, E282711) stands 0.8 km (0.5 mi) away at the same height, with hourly temperature under the Open Government Licence. Daily truth is made as at Terrace town (`townblend.town_series`). Rule O: the shipped temperature method (30-day habit fix, 60-day weights) with the marina's own forecasts against that station. Live: the plain average. Pass: highs and lows each at least 5% closer over days 1 to 7, no single day ahead worse, and the 95% interval of the change (7-day blocks) below zero for each.

**Lakelse Lake.** Nothing measures there; the nearest open station is Terrace town, 15 km (9 mi) away. Rule N borrows: each source's habit is the average of its habits at the scored neighbours, each against its own station, and its weight comes from its average squared error there. It cannot be checked at the lake, so it is checked by leaving out each of the two town stations in turn (Terrace town from Haisla Village, Haisla Village from Terrace town), 60 km (37 mi) apart, four times the real distance and so a hard version. Pass: at both, highs and lows together no worse than the plain average, and at least 3% closer over the two. Passing allows weights and habits, never a claim that the lake's own temperature was checked.

**Result** ([tables](research/nearby_record/results.md)):

- **MK Bay Marina passed and is live.** Highs 1.56 to 1.44 deg C (2.8 to 2.6 deg F), lows 1.24 to 1.10 (2.2 to 2.0), every day ahead better, both intervals below zero. Days 1 to 7 now carry a Certainty. Rain is not scored there (no gauge), wind and humidity keep the plain average (not tested there).
- **Lakelse Lake failed.** Borrowed corrections made both left-out towns worse (1.40 to 1.88 and 1.85 to 1.99 deg C). The lake stays a plain average with no Certainty.

## Lakelse Lake's rain from the government rain maps (pre-registered 23 Dec 2026, before any map was compared with a gauge here)

Nothing measures rain at Lakelse Lake, so its amounts and chance are a plain average of the sources. ECCC's Regional Deterministic Precipitation Analysis (RDPA, 10 km (6 mi) cells, gauges and radar on top of a short forecast, layer `RDPA.24F_PR` on GeoMet) gives a daily total everywhere. Question: is the map good enough to stand in for a gauge when each source's record is kept?

Map day D = the 24 hours ending 06 UTC on D+1, the same as ECCC's climate day. Maps saved 2 May 2025 to 22 Dec 2026.

**Rules.** P0: live at the lake, plain average and one vote per source. M1: the shipped weights (amount B2, chance C1) with the map at the place's own cell as the record. M2: M1 with rule W, also from the map. The place's own gauge is never shown to M1 or M2.

- **Part A, map against gauge.** Five BC Ministry of Environment gauges (Williams Lake, Grand Forks, Elkford, Endako, Attachie), days with 23 or more hourly readings. Pass: same side of 1 mm (0.04 in) on at least 85% of days over the five, and map total over gauge total between 0.8 and 1.25 at four or more of the five.
- **Part B, forecasts at places with an ECCC gauge.** Kitimat, Terrace airport, Squamish, Powell River, Victoria, Vancouver, from 1 Sep 2025, scored against the real gauge. Amount on days 1 to 5, chance on days 1 to 7. Pass, amount, against P0: average miss lower with the 95% interval (7-day blocks) below zero; no place more than 2% worse; days with 10 mm (0.4 in) or more no more than 0.1 mm worse. Pass, chance: Brier score lower with the interval below zero; no place more than 0.005 worse. M2 ships over M1 only if its average miss is no higher and its total is no further from the gauge's.
- **Part C, the deciding one.** The marks of part B at the five gauges of part A, with forecasts downloaded for those points after this was written.

Honest limits, stated before the run: ECCC's maps use its own gauges, so part B flatters the map. Whether they also use the Ministry's gauges could not be confirmed. The lake itself can never be checked, so a pass allows learned weights there, not a claim about the lake's own accuracy. Report only: the same rules at the lake against the map, and with Terrace airport's gauge (9 km, 5.5 mi away) as the record. Script `backend/scripts/rainmap_record.py`, output `docs/research/rainmap_record/`.

**Result (24 Dec 2026): not shipped. The lake keeps its plain average.**

- Part A: pass. Same side of 1 mm on 90.2% of days; map over gauge inside the range at four of the five.
- Part B: amounts pass (average miss 3.023 mm (0.119 in) live, 2.693 mm (0.106 in) M1, 2.486 mm (0.098 in) M2). Chance fails: the gain is too small to tell from none.
- Part C, deciding: amounts fail. The average miss falls (0.995 mm (0.039 in) live, 0.963 mm (0.038 in) M1, 0.904 mm (0.036 in) M2), but days with 10 mm (0.4 in) or more get worse: M1 by 0.101 mm against a limit of 0.1, M2 by 1.17 mm (0.05 in). Chance passes here (Brier 0.1285 to 0.1277) but failed part B, so it does not ship either.
- The big days are 195 forecasts on 38 dates, all at drier inland gauges. With the gauge's own record (G) the full method also does worse on them, by 0.91 mm (0.04 in), so the map is not the main cause: the method trims totals that run too high on average, and that costs it on the wettest days. At the six part B places the same method did better on such days.
- M1 missed by 0.001 mm. The limit was set beforehand and is not moved. A retest needs days or gauges not used here.

## Recent days for Yuma (23 Dec 2026)

NOAA's official daily record (GHCN-Daily) runs about two weeks late, so the 60-day record at Yuma was always old. The days it lacks now come from the Applied Climate Information System of NOAA's Regional Climate Centers (https://www.rcc-acis.org/docs_webservices.html), which has them the next day. An official day always wins once it is published, and if that service fails the official record stands alone. Checked on 1 Sep 2024 to 6 Dec 2026: the two agreed on all 2,432 values.

## "Now" when the gauge misses light snow (pre-registered 12 Dec 2026, before any result)

Why: on 12 Dec 2026 light snow fell in Kitimat for hours while "now" said cloudy. Forest Ave's weighing gauge read 0.0 mm (light snow at +0.3 deg C (32.5 deg F) does not reach the 0.1 mm in 10 minutes the falling rule needs), and a measured "not falling" overrides the forecast, even a forecast hour where every model had precipitation.

Question: when the gauge says dry, should "now" say precipitation is falling when the forecast hour is wet and the air is saturated?

Detector D (fires for a station hour): the shipped `nowcast.forecast_hour` chance for that hour (share of models with `WET_MM` or more, the newest run issued at least 1 hour before, Open-Meteo Previous Runs at lead 1 day, the 9 deterministic models) is 70% or more, AND the station's relative humidity is 95% or more. Phase when it fires: the station's wet-bulb (Stull 2011, `wxc.phase`), snow at 0.5 deg C or below, rain at 1.5 or above, mixed between.

Truth: ECCC climate-hourly weather descriptions (`WEATHER_ENG_DESC`), winters 2024-25 and 2025-26 (1 Nov to 31 Mar):
- Precipitation hour: the description names Rain, Drizzle, Snow, Flurries, Snow Grains, Ice Pellets, Hail or Freezing anything (showers included). Snow hour: names Snow, Flurries, Snow Grains or Ice Pellets and no Rain or Drizzle.
- Dry hour: a description with none of those (Fog, Haze, Clear, Mainly Clear, Mostly Cloudy, Cloudy and the like).
- "NA" or missing: left out and counted.
- **Terrace A (1068134) primary.** Prince Rupert A and Smithers A report only, if their hourly descriptions cover both winters. Kitimat has no hourly descriptions.

Measures (Terrace A, both winters pooled, then each winter):
- Snow-hour hit: share of snow hours where D fires.
- Precipitation-hour hit: share of precipitation hours where D fires.
- False alarm: share of dry hours where D fires.
- Phase: of snow hours where D fires, share whose phase is snow (and snow or mixed).
- Report only: the same with a 50% and 90% chance cutoff, and RH 90% and 98%.

Pass (all three):
- (a) false alarm 10% or less;
- (b) snow-hour hit 40% or more;
- (c) both in each winter.

If it passes, "now" says precipitation is falling when the gauge says dry and D fires (basis "forecast and station humidity"), with D's phase. The gauge still wins when it reads 0.1 mm or more. If it fails, nothing ships.

Report only, not in the pass rule: how often the gauge misses light snow, from the saved SWOB records (Kitimat from 27 Nov 2026) and ECCC's last 30 days for Terrace A, against Terrace A's descriptions.

## "Now" says Fog from the station's own reading (pre-registered 13 Dec 2026, before any result)

Why: on 13 Dec 2026 Kitimat was in thick fog while "now" said Cloudy. When nothing is falling, the "now" word comes only from model cloud cover; no Kitimat station measures visibility. Forest Ave read 1.8 deg C (35.2 deg F), dew point 1.3 (34.3), humidity 96%, wind 1.7 km/h (1 mph). ECCC's public forecast named fog patches that afternoon (shown only as the small Fog tag).

Question: when nothing is falling, can the station's own humidity, dew point and wind say "Fog" well enough to replace the cloud word?

Detector D (fires for a station hour): relative humidity 97% or more, AND air temperature minus dew point 1.0 deg C (1.8 deg F) or less, AND wind speed 5 km/h (3 mph) or less. All three from the same station hour (ECCC climate-hourly `RELATIVE_HUMIDITY`, `TEMP`, `DEW_POINT_TEMP`, `WIND_SPEED`). An hour missing any of the three is left out and counted.

Truth: ECCC climate-hourly weather descriptions (`WEATHER_ENG_DESC`), **Terrace A (1068134)**, 1 Dec 2024 to 30 Nov 2026 (two full years, every season):
- Precipitation hour: the description names Rain, Drizzle, Snow, Flurries, Snow Grains, Ice Pellets, Hail, Thunderstorm or Freezing anything (showers included). Left out: "now" already shows rain or snow then.
- Fog hour: a non-precipitation hour whose description names Fog (Fog, Freezing Fog, Ice Fog, Fog Patches).
- Clear-air hour: a non-precipitation hour with no Fog (Clear, Mainly Clear, Mostly Cloudy, Cloudy, Haze, Smoke and the like).
- "NA" or missing: left out and counted.
- Kitimat has no hourly descriptions or visibility, so Terrace A stands in. The live rule would read Forest Ave; that difference is a known limit of this test.

Measures (Terrace A, both years pooled, then each year Dec to Nov):
- Hit: share of fog hours where D fires.
- False alarm: share of clear-air hours where D fires.
- Right when shown: of hours where D fires, share that are fog hours.

Pass (all four):
- (a) hit 50% or more;
- (b) false alarm 10% or less;
- (c) right when shown 50% or more;
- (d) (a) and (c) hold in each year on its own.

Report only, not in the pass rule: the same measures with humidity 93, 95 and 99%, wind 10 km/h (6 mph) and no wind limit; by season and by day or night; fog hours split by visibility under 1 km (0.6 mi) and 1 km or more; how often fog comes with precipitation. The grid is for understanding only and cannot be used to pick a rule after the fact.

If it passes, "now" says Fog (a new `fog` class, same icon as the Fog tag) when nothing is falling and the gauge station's own latest reading meets D, with basis "measured"; app and website change in the same merge. If it fails, nothing ships and the Fog tag from ECCC's forecast stays as it is.

### Result (run 13 Dec 2026): FAIL, nothing ships
From `backend/scripts/now_fog.py`, full output in `docs/research/now_fog/results.md`. Terrace A, 1,274 fog hours and 3,562 clear-air hours scored.

| Part | Pooled | Dec 2024 to Nov 2025 | Dec 2025 to Nov 2026 | Mark |
|---|---|---|---|---|
| (a) hit | 41.4% | 48.9% | 31.1% | 50% or more: FAIL |
| (b) false alarm | 4.0% | 5.4% | 2.7% | 10% or less: PASS |
| (c) right when shown | 78.5% | 78.8% | 78.0% | 50% or more: PASS |

Report only: D caught 70% of fog hours with visibility under 1 km (0.6 mi) and 36% of thinner fog. Two thirds of fog-naming hours also named precipitation (shown as rain or snow already). The grid cannot pick a rule; any new rule needs its own pre-registration on data it was not chosen from.

## "Now" says Fog, second attempt on unseen years (pre-registered 13 Dec 2026, before any result)

Why: the first attempt failed on hit. Its report-only grid showed the wind limit was the main cause. That grid came from Dec 2024 to Nov 2026, so the looser rule is tested here only on years it was not chosen from.

Detector D2: relative humidity 97% or more, AND air temperature minus dew point 1.0 deg C (1.8 deg F) or less, AND wind speed **10 km/h (6 mph)** or less. Same station-hour fields and missing-value handling as D.

Truth, measures and pass rule: exactly as in the first attempt (precipitation, fog and clear-air hours from `WEATHER_ENG_DESC`; hit, false alarm, right when shown; pass (a) hit 50% or more, (b) false alarm 10% or less, (c) right when shown 50% or more, (d) (a) and (c) in each year on its own), on **Terrace A (1068134), 1 Dec 2022 to 30 Nov 2024** (years Dec 2022 to Nov 2023 and Dec 2023 to Nov 2024). These years were not looked at before this was written.

Report only: D2 on Dec 2024 to Nov 2026 by year (already seen, so it cannot decide anything); the same split by visibility, season and day or night as before.

If it passes, "now" says Fog as described in the first attempt, with D2. If it fails, nothing ships and fog stays the forecast tag only.

### Result (run 13 Dec 2026): FAIL, nothing ships
From `backend/scripts/now_fog.py --test fog2`, full output in `docs/research/now_fog2/results.md`. Terrace A, 1,044 fog hours and 3,764 clear-air hours scored.

| Part | Pooled | Dec 2022 to Nov 2023 | Dec 2023 to Nov 2024 | Mark |
|---|---|---|---|---|
| (a) hit | 50.4% | 40.8% | 59.3% | 50% or more pooled: PASS; each year: FAIL |
| (b) false alarm | 4.6% | 2.6% | 6.7% | 10% or less: PASS |
| (c) right when shown | 75.1% | 80.4% | 72.1% | 50% or more: PASS |

Fails (d): hit under 50% in Dec 2022 to Nov 2023. Report only: in that year Terrace A's humidity during fog hours had a median of 96% and never passed 99%, against 97 to 100% in later years, so any fixed humidity cutoff depends on how the sensor reads that year. Fog stays the ECCC forecast tag only.

## "Possible fog" tag (shipped 13 Dec 2026, owner decision)

The main "now" word is unchanged. A small "Possible fog" tag shows when ECCC's public forecast names fog or mist for the current part of the day, or when the gauge station's own measured reading meets D2 (`now.fog_hint`) and nothing is falling. Why a tag and not the word: D2 failed on hit (it misses about half of fog) but passed right when shown in all four years tested (72 to 80%), so "possible" is what the tests support. The tag's popup says it misses about half of fog.

## "Possible fog" while rain, drizzle or snow falls (pre-registered 13 Dec 2026, before any result)

Why: on 13 Dec 2026 Kitimat stayed in thick fog with light drizzle; the gauge read falling, so "now" said Rain and the station tag was hidden. At Terrace A two thirds of fog-naming hours also name precipitation. Fog matters for driving, flying and boating.

Question: when precipitation is falling, is D2 on the station's own reading right often enough to show "Possible fog" beside the rain or snow word?

Detector: D2 unchanged (relative humidity 97% or more, air temperature minus dew point 1.0 deg C (1.8 deg F) or less, wind 10 km/h (6 mph) or less), on precipitation hours only.

Truth: ECCC climate-hourly descriptions, **Terrace A (1068134), 1 Dec 2022 to 30 Nov 2026** (four years; D2 was never scored on precipitation hours before this was written):
- Wet fog hour: a precipitation hour (word list as in the first attempt) whose description also names Fog.
- Wet clear hour: a precipitation hour with no Fog.
- "NA" or missing, or any D2 input missing: left out and counted.

Measures: hit (share of wet fog hours where D2 fires), false alarm (share of wet clear hours where D2 fires), right when shown (of wet hours where D2 fires, share that are wet fog hours); pooled and each year Dec to Nov.

Pass (all four), matching what the shipped tag claims:
- (a) right when shown 70% or more pooled, and 60% or more in each of the four years;
- (b) false alarm 25% or less pooled;
- (c) hit 30% or more pooled;
- (d) right when shown at least 10 percentage points above the base rate (the share of scored precipitation hours that are wet fog hours), pooled and in each year. Added before any result: ECCC often writes "Rain,Fog", so a high base rate alone could pass (a).

Report only: split by rain, drizzle and snow; visibility under 1 km (0.6 mi) among hits; the RH 99% variant. Nothing in the report-only part can pick a rule.

If it passes, the station tag also shows while precipitation falls (backend `fog_hint` no longer requires nothing falling), app and website together. If it fails, the station tag stays dry-hours only; ECCC's forecast fog still shows in any weather.

### Result (run 13 Dec 2026): PASS, shipped
From `backend/scripts/now_fog.py --test fogwet`, full output in `docs/research/now_fog_wet/results.md`. Terrace A, 4,420 wet fog hours and 6,248 wet clear hours scored.

| Period | Base rate | Hit | False alarm | Right when shown |
|---|---|---|---|---|
| Pooled | 41.4% | 48.5% | 14.0% | 71.1% |
| Dec 2022 to Nov 2023 | 31.7% | 30.1% | 5.7% | 71.0% |
| Dec 2023 to Nov 2024 | 37.1% | 53.1% | 17.3% | 64.4% |
| Dec 2024 to Nov 2025 | 46.2% | 57.4% | 20.3% | 70.9% |
| Dec 2025 to Nov 2026 | 49.2% | 48.0% | 13.6% | 77.3% |

All four parts pass. Report only: in drizzle the base rate is already 87% (right when shown 90%), so the station adds little there; in rain it adds 29 points and in snow 17 (right when shown in snow only 37%). Only 5% of hits had visibility under 1 km (0.6 mi): ECCC's "Fog" includes thin fog. The station tag now shows in any weather, with `while_falling` set when precipitation falls.

### Tightened 19 Dec 2026 (owner: the tag shows too often)
Replayed on our saved records, the station rule D2 was met on 352 of 489 hours (72%) at Kitimat over 22 days (wind not saved, so taken as calm), and on 72% of hours from 1 Nov to 19 Dec in ECCC's hourly climate archive (wind included). Forest Ave's humidity sensor reads 99 or 100% through most wet weather, while Terrace A, where D2 was tested, never reached 99% in that time. So D2's scores at Terrace A do not carry over to Kitimat. **The station tag now also needs ECCC's public forecast to name fog or mist for the current part of the day, or a fog alert in force.** On the same 489 hours that leaves 27 (6%), on 3 days; with ECCC's own mentions, 29. This is a frequency fix: Kitimat has no visibility sensor, so no accuracy claim is made. Cost: fog that ECCC does not name gets no tag.

## "Now" says Rain, not Snow, when the liquid gauge and every wet model agree (pre-registered 14 Dec 2026, before any result)

Why: on 14 Dec 2026 Kitimat rained from about 09 UTC while "now" said Snow. Forest Ave read 0.0 to 0.2 deg C (32.0 to 32.4 deg F) at 100% humidity, so the minute wet-bulb rule (51689914) called snow; a warm layer aloft melted the snow before it landed. Diagnosis: `docs/research/now_rain_phase_14dec.md`. The 12 and 14 Dec storms shaped this rule, so they are regression checks only, not evidence.

Baseline: the shipped rule. Challenger R: when precipitation is measured falling and the baseline says Snow, say **Rain** only if all hold:
1. The station's QA-passed minute air temperature is above 0.0 deg C (32.0 deg F) and at most 20 minutes old.
2. In each of the two most recent completed UTC hours already archived at issue time, the tipping-bucket rain gauge AND the weighing gauge each collected 0.2 mm (0.008 in) or more. A missing or late hour blocks the switch.
3. For the forecast hour "now" already uses: at least 5 of the 9 deterministic models have valid precipitation, a strict majority of those are wet (0.2 mm or more), and every wet model has zero snowfall and a liquid weather code (51, 53, 55, 61, 63, 65, 80, 81, 82). Any missing code on a wet model, any freezing code (56, 57, 66, 67) or any snow code (71 to 77, 85, 86) blocks the switch.
Falling, dry and fog decisions are unchanged. When R switches, the phase basis is "forecast" (the models settle the type; the falling flag stays measured).

Test 1, Kitimat replay (Forest Ave SWOB archive and `now_log.jsonl` from 27 Nov 2026, first publication of each observation, inputs as available at issue):
- (1a) Regression: Snow stays Snow at 12 Dec 22:55, 23:16, 23:22, 23:55 and 14 Dec 04:13, 04:54, 06:18, 06:19, 06:54, 07:53 UTC; Rain at 14 Dec 15:09 and 15:58 UTC; no switch on the 15:55 republication of 15:09.
- (1b) R never switches in an hour where Forest Ave snow depth rose 1 cm (0.4 in) or more in that hour or the next.
- Report only: every switch with time, gauges, depth and models.

Test 2, Terrace A stress test (1068134, 1 Nov to 31 Mar, winters 2024-25 and 2025-26; truth `WEATHER_ENG_DESC`, classes as in the light-snow test; hourly wet-bulb from air and RH; lead-1 Previous Runs precipitation and snowfall at the airport). Gauges and weather codes are not in this history, so R here uses only parts 1 and 3 without codes (air above 0.0 deg C, at least 5 valid models, strict majority wet, every wet model zero snowfall). This is a harder test than live R (fewer gates).
- (2a) In each winter, hours switched from Snow to Rain that truly had rain (no snow word) outnumber hours switched that truly had snow.
- (2b) Snow hours lost (truth snow, baseline Snow, R Rain) are 3% or less of truth-snow hours the baseline called Snow, in each winter.
- Report only: freezing rain and freezing drizzle hours switched to plain Rain; pellets; missing models.

Pass: (1a), (1b), (2a) and (2b) all hold. Then R ships in backend, website and app together. If any fails, nothing ships and the miss stays recorded here.

### Result (run 14 Dec 2026): FAIL, nothing ships
From `backend/scripts/now_rain_switch.py`, full output in `docs/research/now_rain_switch/results.md`.

| Part | Result | Mark |
|---|---|---|
| (1a) Kitimat regression | 13 of 13 | PASS |
| (1b) switches during a snow-depth rise | 0 of 5 | PASS |
| (2a) Terrace rain corrections vs snow losses | 2024-25: 6 to 0; 2025-26: 0 to 0 | FAIL (a tie fails) |
| (2b) Terrace snow calls lost | 0 of 397; 0 of 688 | PASS |

R never turned true snow into Rain anywhere, but in 2025-26 it never fired at Terrace: of 195 baseline-Snow hours with air above 0 deg C, 176 had a wet model with no snowfall value in the archive, which blocks R. A tie fails as registered.

## "Now" Rain switch, second attempt on unseen stations (pre-registered 14 Dec 2026, before any result)

Why: the first attempt failed only on (2a) at Terrace A in 2025-26, a 0 to 0 tie, because most candidate hours had a wet model with no snowfall value in our cached history. Rule R is unchanged (exactly as registered above); only the stations are new.

Stations: **Prince Rupert A (1066482) and Smithers A (1077498)**, 1 Nov to 31 Mar, winters 2024-25 and 2025-26. Neither was used to design or test R. Truth, classes, hourly wet-bulb and the airport form of R (parts 1 and 3 without gauges or codes) exactly as in Test 2 of the first attempt. Model inputs: lead-1 Open-Meteo Previous Runs precipitation and snowfall at each airport for the 9 deterministic models, fetched fresh.

Pass (both, in each winter, the two stations pooled):
- (2a) Hours switched from Snow to Rain that truly had rain outnumber hours switched that truly had snow (a tie fails).
- (2b) Snow hours lost are 3% or less of truth-snow hours the baseline called Snow.
The Kitimat parts (1a, 1b) already passed and are unchanged. If both pass, R ships in backend, website and app together. If either fails, nothing ships.

Report only: each station alone; which model lacked snowfall and when; freezing rain and freezing drizzle hours switched to plain Rain. Nothing in the report-only part can pick a rule.

### Result (run 14 Dec 2026): FAIL, nothing ships
From `backend/scripts/now_rain_switch.py --test unseen`, full output in `docs/research/now_rain_switch_2/results.md`. Pooled Prince Rupert A and Smithers A: 2024-25 (2a) 0 to 0, FAIL (tie); (2b) 0 of 295 lost. 2025-26 (2a) 1 to 0, PASS; (2b) 0 of 579 lost. Across both attempts R never turned true snow into Rain, but it almost never fired. Second review (`docs/research/now_phase_near_zero_review.md`): ECMWF AIFS has no snowfall values in the Previous Runs archive (live pulls do), which blocked most candidate hours; R also flips at exactly 0.0 deg C over a melting snowpack; the physical cause (a warm layer near 925 hPa, about 750 m (2,460 ft)) is visible in model upper-air temperature, which Previous Runs does not serve.

## "Now" says Rain when the air aloft is above freezing (rule W, pre-registered 14 Dec 2026, before any result)

Why: rule R failed twice for lack of firing (above). The second review (`docs/research/now_phase_near_zero_review.md`) found the physical cause of the 14 Dec miss, a warm layer near 925 hPa (about 750 m, 2,460 ft) above a valley at 0 deg C (32 deg F), visible in model upper-air temperature. Thresholds below were chosen with the 12 and 14 Dec Kitimat storms in view, so those storms are regression checks only, never evidence.

Baseline: the shipped rule. Rule W (airport form): in an hour with precipitation where the baseline says Snow, say **Rain** only if all hold:
1. Station air temperature is 0.0 deg C (32.0 deg F) or above.
2. At least 5 deterministic models have a valid `temperature_925hPa` for that hour; their median is +1.0 deg C (33.8 deg F) or above; and at least two thirds of them are above 0.0 deg C.
Live form (Kitimat and every gauge station) adds three vetoes: no switch if snow depth rose 1 cm (0.4 in) or more in the latest completed hour; no switch unless the tipping-bucket gauge collected 0.2 mm (0.008 in) or more in the latest completed hour; no switch if any wet model shows a freezing code (56, 57, 66, 67). Air uses the QA-passed minute reading at most 20 minutes old. When W switches: class "rain", phase "rain", falling basis "measured", phase basis "forecast".

Model inputs for the test: Open-Meteo Historical Forecast API (stitched short-lead runs, close to what "now" uses live: the newest run's current hour), `temperature_925hPa` at each airport for the 9 deterministic models in `config/sources.json`. This is not an issue-time archive; the result says so.

Stations (never used to design or test R or W): **Abbotsford A, Comox A, Victoria Int'l A, Castlegar A, Kamloops A**. Truth: ECCC climate-hourly `WEATHER_ENG_DESC`, classes as in the light-snow test; hourly wet-bulb from air and RH. Period: 1 Nov to 31 Mar of winters 2024-25 and 2025-26 (if a model has no 925 hPa data for part of it, that model is missing for those hours). A station with no weather descriptions is dropped and named; at least 3 stations must remain or the test is void (not a pass).

Pass (all, in each winter, stations pooled):
- (Wa) Hours switched from Snow to Rain that truly had rain are at least twice the hours switched that truly had snow.
- (Wb) Snow hours lost are 3% or less of truth-snow hours the baseline called Snow.
- (Wc) At least 10 corrected hours (switched, truly rain), so the rule actually does something.
- (Wd) Kitimat regression with Historical Forecast 925 hPa values and the archived Forest Ave readings: Snow stays Snow at 12 Dec 22:55, 23:16, 23:22, 23:55 and 14 Dec 04:13, 04:54, 06:18, 06:54, 07:53 UTC; Rain at 14 Dec 15:09 and 15:58 UTC (live form).
If all pass, W ships in backend, website and app together, with `temperature_925hPa` added to the stored model pulls. If any fails, nothing ships.

Report only: each station alone; freezing rain, freezing drizzle and ice pellet hours switched to Rain; Mixed hours W would have turned to Rain; which models lacked 925 hPa data.

### Result (run 14 Dec 2026): FAIL, nothing ships
From `backend/scripts/now_rain_warm.py`, full output in `docs/research/now_rain_warm/results.md`. All 5 airports usable.

| Part | 2024-25 | 2025-26 |
|---|---|---|
| (Wa) rain fixed vs snow lost, need 2 to 1 | 8 to 31, FAIL | 12 to 12, FAIL |
| (Wb) snow lost, limit 3% | 31 of 446 (6.95%), FAIL | 12 of 182 (6.59%), FAIL |
| (Wc) at least 10 fixed | 8, FAIL | 12, PASS |
| (Wd) Kitimat regression | 11 of 11, PASS | |

Every airport switch came at Castlegar A and Kamloops A (interior, 345 to 496 m); the three coastal airports never switched. A warm 925 hPa layer often still gave snow inland, so model air aloft alone is not safe.

## "Now" says "Rain or snow" when the station and the models disagree (rule H, pre-registered 14 Dec 2026, before any result)

Why: rules R and W (above) tried to switch Snow to Rain and failed: safe versions almost never fired, and a version that fired often turned real snow into Rain. Owner decision (14 Dec 2026): when the signals disagree, say **"Rain or snow"** with an i button that explains why, instead of a confident wrong word. Thresholds below were chosen with the 12 and 14 Dec Kitimat storms in view, so those are regression checks only.

Baseline: the shipped rule. Rule H (airport form): in an hour with precipitation where the baseline says Snow, show **Rain or snow** only if all hold:
1. Station air temperature is 0.0 deg C (32.0 deg F) or above.
2. Of the 9 deterministic models, those with both precipitation and snowfall valid for the hour number at least 5 (a model missing either value is left out, not a veto).
3. A strict majority of those are wet (0.2 mm, 0.008 in, or more), and a strict majority of the wet ones have zero snowfall.
Live form (every gauge station) adds two vetoes: keep Snow if snow depth rose 1 cm (0.4 in) or more in the latest completed hour, or if any wet model shows a freezing code (56, 57, 66, 67). Air uses the QA-passed minute reading at most 20 minutes old; model values are the newest stored run's current hour.

Test inputs: lead-1 Open-Meteo Previous Runs precipitation and snowfall at each airport; truth ECCC climate-hourly `WEATHER_ENG_DESC`, classes as in the light-snow test; hourly wet-bulb from air and RH. Stations: **Abbotsford A, Comox A, Victoria Int'l A, Castlegar A, Kamloops A, Prince Rupert A, Smithers A** (none used to design H). Period 1 Nov to 31 Mar, winters 2024-25 and 2025-26.

Pass (all, in each winter, stations pooled):
- (Ha) At least 50% of hours shown "Rain or snow" truly had rain or drizzle (with or without snow).
- (Hb) Pure-snow hours shown "Rain or snow" are 10% or less of truth-snow hours the baseline called Snow.
- (Hc) At least 20 hours shown "Rain or snow" truly had rain or drizzle.
- (Hd) Kitimat replay (live form, archived Forest Ave readings and stored pulls): 14 Dec 15:09 and 15:58 UTC are not Snow; 12 Dec 22:55, 23:16, 23:22 and 23:55 UTC are not Rain (Snow or "Rain or snow" both pass; which one is reported).
If all pass, H ships in backend, website and app together: label "Rain or snow" with an i popup that says which signals disagreed. If any fails, nothing ships.

Report only: each station alone; freezing rain, freezing drizzle and ice pellet hours shown "Rain or snow"; the 14 Dec overnight snow times; models missing snowfall.

### Result (run 14 Dec 2026): FAIL, nothing ships
From `backend/scripts/now_rain_hedge.py`, full output in `docs/research/now_rain_hedge/results.md`.

| Part | 2024-25 | 2025-26 |
|---|---|---|
| (Ha) hedges with rain, need 50% | 14 of 93 (15.05%), FAIL | 82 of 158 (51.90%), PASS |
| (Hb) snow hours hedged, limit 10% | 79 of 741 (10.66%), FAIL | 76 of 761 (9.99%), PASS |
| (Hc) at least 20 with rain | 14, FAIL | 82, PASS |
| (Hd) Kitimat regression | 6 of 6, PASS (all six, including the 12 Dec heavy snow, showed "Rain or snow") | |

Model surface snowfall near 0 deg C is not reliable enough even as a hedge: in 2024-25 most hedged hours were real snow.

## "Now" Rain from the station's own gauges (rule G, live test this winter, pre-registered 14 Dec 2026, before any data it is scored on)

Why: rules R, W and H (above) failed because model surface snowfall near 0 deg C is not reliable. On 14 Dec the clear signal was at Forest Ave itself: the liquid-only tipping bucket caught almost nothing during the overnight snow and most of the water once rain began, while snow depth stopped growing. Our hourly SWOB archive only starts 27 Nov 2026, and ECCC history does not keep the two gauges apart, so this can only be tested going forward. Thresholds were chosen with the 12 and 14 Dec storms in view; those are regression checks only.

Rule G (hourly form, every station that reports both gauges): for a completed hour where the baseline (hourly wet-bulb from air and RH, P1 thresholds) says Snow and the weighing gauge has 0.2 mm (0.008 in) or more, say **Rain** only if all hold:
1. Air temperature in that hour is 0.0 deg C (32.0 deg F) or above.
2. In that hour and the hour before, each: weighing gauge 0.5 mm (0.020 in) or more, and tipping bucket at least half of the weighing gauge.
3. Where the station reports snow depth, depth did not rise 1 cm (0.4 in) or more across those two hours (a station with no depth sensor has no veto).
Live form (later, if it passes): the same tests on the two latest completed hours, applied to the "now" word.

Data: our hourly SWOB archive on the `data` branch, hours from **15 Dec 2026 00 UTC** onward only (nothing before registration counts). Stations and truth (ECCC climate-hourly `WEATHER_ENG_DESC` of the nearest staffed airport, same hour, classes as in the light-snow test):
- Ottawa CDA RCS with Ottawa Intl A (6106001)
- Victoria Gonzales CS with Victoria Intl A (1018621)
- Vancouver's obs station with Vancouver Intl A (1108395)
- Powell River with Powell River A (1046395)
- Kitimat Forest Ave and Squamish Airport: no staffed airport nearby, report only (with snow depth and, for Kitimat, Terrace A as context).

Looks: one at **15 Feb 2027** (hours to 14 Feb) and a final at **1 Apr 2027** (hours to 31 Mar). G passes at the first look only if all marks hold; otherwise it is judged again at the final look on all hours.
- (Ga) Hours switched to Rain that truly had rain or drizzle are at least twice the hours switched that truly had snow only.
- (Gb) Snow-only hours switched are 3% or less of truth snow-only hours the baseline called Snow.
- (Gc) At least 15 switched hours truly had rain or drizzle.
- (Gd) Regression on archived Forest Ave hours: Snow at 12 Dec 23 and 13 Dec 00 and 01 UTC and at 14 Dec 05 to 08 UTC; Rain at 14 Dec 13 to 15 UTC.
If all pass, G ships in the "now" word in backend, website and app together. If not, nothing ships.

Report only: each station alone; Kitimat and Squamish switches with depth; freezing rain, freezing drizzle and ice pellet hours switched; hours lost to missing gauge data.

## "Now" rain or snow requires two agreeing signals (21 Dec 2026)

Why: on 21 Dec 2026 Kitimat showed Snow falling under a clear sky at -3 deg C (27 deg F). One station sensor reported falling while the other gauge and the forecast models (19% cloud, 0 mm, 0% chance) all said dry. `obs.py` already drops a lone cold tipping-bucket tip when the weighing gauge is readable and dry; `condition()` in `backend/wxc/nowcast.py` now also requires confirmation before showing precipitation falling now.

When a station precipitation reading (`precip_now`) is present, three independent signals can vote for falling precipitation:
1. Weighing gauge (`gauge_10min_mm`): 0.1 mm (0.004 in) or more in 10 minutes.
2. Tipping bucket (`rain_gauge_10min_mm`): 0.2 mm (0.008 in) or more in 10 minutes, after `obs.py`'s cold lone-tip rule.
3. Forecast models for the current hour: `wet` true, precipitation chance 50% or more, or median amount 0.2 mm (0.008 in) or more. All model fields together count as one signal.

Rule:
- Show rain, snow or mixed only when at least two independent signals agree. The two station gauges count as two only when both are readable.
- Exception: the weighing gauge alone at 0.5 mm (0.020 in) or more in 10 minutes confirms falling precipitation so heavy precipitation the models missed is still shown.
- When only one signal fires and is not confirmed, show the sky class from forecast cloud (`sky_class`), set `basis.falling` to `"unconfirmed"`, and record `condition.override` (`{"said", "by", "missing"}`) so overrides can be counted in history.
- Without a station precipitation reading (`precip_now` absent or neither gauge readable), the forecast models decide as before.
- From 22 Dec 2026, each run also archives each approved station's minute precipitation, temperature, humidity and dew point records (`backend/wxc/swob_minutes.py`, `data/store/<place>/swob/minutes-<YYYY-MM-DD>.jsonl` with past UTC days gzipped) so `backend/scripts/now_replay.py` scores exact within-hour timing when present and falls back to hourly totals otherwise.

## Not yet tested
- Ensembles at any lead (no history from Open-Meteo; our own record starts 25 Nov 2026; test after 60+ days).
- Days 8 to 14 in winter and spring (the horizon test covers 1 Jul to 23 Nov 2026 only).
- Places other than Kitimat.
- Wind, gusts, hourly values and conditions beyond the daily phase test above remain in beta (docs/BUILD_PLAN.md).
- The current condition's rules (gauge thresholds, wet-bulb phase) and the provisional median strip (`median_v0`): logged on every publish and scored nightly against the station from 28 Nov 2026 (`backend/wxc/nowcast.py`); not shown in the app until verified.

## NOWMISS pre-registration (21 Dec 2026)

Test one continuation rule after NOWX. Only reconsider a dry call with both
ten-minute gauges exactly zero and a reading no more than 15 minutes old
at issue. Require both of these signals:

* The station's latest logged `precip_1h_mm` is at least 0.2 mm (0.008 in).
* At least three models report precipitation amounts for the hour containing
  publication and all reach 0.2 mm (100% chance). Require unanimity because
  both short windows are dry and the hourly reading can predate a stop.

Treat this as forecast falling. Keep nearest-hour NOWX, lone-signal logging,
cold-tip handling, heavy gauge and forecast fallback otherwise unchanged.
Never use the eventual verifying hour as input. The log lacks the separate
hourly observation timestamp, so freshness of that total is uncertain.

Compare all issues against reconstructed NOWX on the NOWREPLAY snapshot
and the newest local data snapshot. Score the weighing gauge as in NOWREPLAY.
Require fewer misses and at most 1.10 times baseline false alarms on each.
Report by place and saved wet bulb. Stop on failure without tuning.

**Rejected.** False alarms exceeded the limit in both snapshots. Keep NOWX.
See [the replay commands and results](research/NOW_REPLAY.md#nowmiss).

## One percentage for tomorrow's weather (pre-registered 24 Dec 2026, before any result)
Owner decision, 24 Dec 2026: the percentage beside the adaptive consensus is to cover tomorrow's actual weather, the temperatures and the general weather, not the high alone. Written and committed before any number below was computed. Script to come: `backend/scripts/day_certainty.py`, output `docs/research/day_certainty/`.

**Not fully unseen.** The 11 Dec test of W2 (high and word, Kitimat, weights frozen at the end of 2025) already looked at 2026. This is a second attempt with a different estimate, two stations and the low added, so a pass here must still be watched live.

**What has to come true** (per station and day; leads 1 to 3, judged on lead 1, the only one the percentage beside the consensus uses):
- H: the high lands less than 2 deg C (3.6 deg F) from our number. L: the low does too. Our numbers are rebuilt with `consensus.temperature_consensus` from Previous Runs.
- G, the general weather: a wet word (rain, snow or mixed) needs 1.0 mm (0.04 in) or more at the station. A sky word needs less than that, and the satellite's sky at most one step from ours on Sunny, Partly cloudy, Cloudy with sunny breaks, Cloudy.
- S, the strict word: as W1 above, the exact word.
- Rain against snow is not tested: the truth here does not split them.

**Ratings.** T1 = H and L and G (the one meant to ship). T2 = H and G. T3 = H and L and S. T4 = H and S.

**Estimate.** Everything uses only days that were over when the forecast was made (day minus lead minus 1 or earlier).
- pH and pL: today's Certainty formula (`certainty.certainty`), for the high and for the low.
- pG and pS: the cells of the 11 Dec test (same levels, 20 pseudo-days), refitted at the start of each month on all earlier days of both stations.
- q = the product of the parts. The published p has logit(p) = logit(q) + b, with b fitted by maximum likelihood on the last 365 days of the same lead, both stations, refitted monthly, 100 days at least. b absorbs parts that go right or wrong together, and slow drift. Kept within 1 to 99%.

**Test.** Kitimat Forest Ave (1064324) and Terrace A (1068134), 1 Jan 2026 to the last day with every truth. Reference: the trailing rate of the same event at the station, lead and calendar month (station and lead if the month has fewer than 20 earlier days).
- **Pass**, for lead 1: (1) in every 10-point bin with 50 or more test days, both stations together, what came true is within 7 points of what was said; (2) mean said within 3 points of mean came true; (3) Brier score lower than the reference, together and at each station.
- If T1 fails and T2 passes, T2 may be proposed. T3 and T4 are reported so the owner can see what the exact word costs.
- Places without a station keep no percentage.

### One percentage for tomorrow's weather: first result (24 Dec 2026)
Script `backend/scripts/day_certainty.py`, output `docs/research/day_certainty/`. Lead 1, 665 station days, 1 Jan to 7 Dec 2026.
- **T1 fails.** On average it said 68.4% and 66.2% came true, and its Brier score beat the reference at both stations (0.2085 against 0.2305). But where it said 80 to 90% (159 days, mean 84.5%) only 75.5% came true: too sure on its best days.
- **T2 fails** the same check in one bin (60 to 70%: said 66.2%, came true 74.0%, 77 days). T3 fails. T4 passes (said 59.8%, came true 62.0%).
- How often each part came true: high 89.9%, low 87.4%, general weather 84.1%, exact word 67.5%.

### Second rule (pre-registered 24 Dec 2026, before it was run)
- **One change**: logit(p) = a x logit(q) + b, where a and b are both fitted (same 365 days, same monthly refit). A product of parts spreads too far; a below 1 pulls it in. Nothing else changes.
- **Judged where nobody has looked yet**: (A) lead 1 on every 2025 day that has an estimate, (B) lead 2 in 2026, (C) lead 3 in 2026. Each must pass the same three checks as above. Lead 1 in 2026 is reported again but marked as seen.
- T1 ships only if A, B and C all pass and lead 1 in 2026 also passes. If not, T2 under the same rule. If neither, no new percentage: the live record decides later.

### Second rule: result (24 Dec 2026)
- **Neither T1 nor T2 may ship as a percentage that changes day by day.** T1 passed only C; it failed A (40 to 50% bin: said 44.7%, came true 28.0%, 50 days), B (40 to 50% bin: said 45.6%, came true 38.0%, 50 days) and lead 1 in 2026 (50 to 60% bin: said 56.6%, came true 67.7%, 99 days). T2 passed A, B and C, but failed lead 1 in 2026 in one bin (60 to 70%: said 66.1%, came true 75.7%, 74 days), which the rule also requires.
- **What does hold**: the average. In all four sets, T1's mean said and mean came true are within 1 point (66.9% against 66.2% for lead 1 in 2026), and Brier beats the reference at both stations.
- Lead 1 in 2026, how often high, low and general weather all came true: Kitimat 70.1% (338 days), Terrace 62.1% (327 days).
- Not tuned a third time on the same days. Next judgement: the live record.

- **Owner decision, 24 Dec 2026**: the percentage beside the adaptive consensus stays as it was, tomorrow's high alone. The measured rate for high, low and weather together (70% and 62%) is not shown. The work goes into making the weather call itself better.

## Outside look at the day's weather call (set up 24 Dec 2026, before any idea was scored)
- **Where the next-day call misses** (Kitimat and Terrace, 1 Jan to 7 Dec 2026, the word as rebuilt above, one vote per source): 106 general misses in 665 days. 81 are "wet" on a day under 1.0 mm (0.04 in); 46 of those had a trace (0.2 to 0.9 mm). Only 7 are wet days we called dry.
- **Data handed out**: 12 BC stations, 9 models, leads 1, 2, 3 and 5, daily values. **Kept back**: every day from 1 May 2026, and stations 1018621, 1098941 and 1152105 entirely.
- **How an idea is judged here**: written down with its settings frozen, then scored once on the kept-back days and stations against the shipped rule. To ship it must (a) get wet or dry right more often, or the exact sky word, with a 95% week-block interval above zero, (b) leave no station more than 2 points worse, (c) not miss more than 1 extra wet day of 5 mm (0.2 in) or more per 100 such days, (d) not raise the average rain miss.

### Sky word: rule S1 (built by Perplexity, GPT-6.3 Astra, on days up to April 2026; judged as follows, written before scoring)
- Rule: `backend/scripts/sky_word.py`, unchanged. Daylight cloud, how far the models differ, solid overcast, season and each model's own lean, fitted each month on earlier satellite days of all four places.
- Against: the shipped word (24-hour median cloud class, then sunny breaks with `sky_breaks_k`), same days, before any wet call.
- Days: 1 May 2026 to the last satellite day, dry at the gauge (under 1.0 mm; Kitimat's gauge also for MK Bay Marina, Terrace's for Lakelse Lake). Each lead judged on its own, four places together, 10,000 draws of whole weeks.
- A lead passes if: exact word right more often with the interval above zero; no place more than 2 points worse; "Cloudy with sunny breaks" right no less often when said.

**Result (24 Dec 2026, [table](research/sky_word/results.md)): S1 passes for lead 1 only.** 562 dry place-days, 1 May to 3 Dec 2026. Exact word 62.8% to 73.3% (+10.5 points, +4.5 to +16.5), better at all four places; two or more steps wrong 3.0% to 2.5%; right when it says sunny breaks 54.8% to 66.0%. Lead 2 (+2.1, -3.7 to +8.3) and lead 3 (+4.3, -3.7 to +11.9) fail and keep the shipped rule. Not in the app yet.

## Temperature weights that allow for sources missing together (written 24 Dec 2026, before it was scored on these stations)
- Idea from an outside review (Perplexity, Claude Opus 5.6), found on the no-station study's 22 stations: about 0.03 C closer on highs and lows. Those stations are not proof.
- **Rule R1**: over the 60 days of habit-fixed misses that feed today's weights, measure how pairs of sources miss together (mean product of misses, pairs with 20 days or more), halve the off-diagonal values, solve for the lowest-error weights, set negatives to zero, then the same 2% and 35% limits. Fewer than 20 days: today's weights.
- **Test**: the 12 BC stations with full history (Sep 2024 to 19 Dec 2026), leads 1, 2, 3 and 5, leaving out any station in the no-station study. Against `consensus.temperature_consensus`, same rows, 10,000 draws of whole weeks.
- **Pass**: highs and lows each at least 1% closer, both intervals below zero; three quarters of stations better on each; no station more than 0.05 C (0.09 F) worse; days with a low under 0 C no worse.

### Wet or dry: rule M (built by Perplexity, Claude Fable 5.2, on nine stations up to April 2026)
Each model votes "wet" at its own cut-off, the amount it reached as often as the gauge reached 1.0 mm over the last 120 days, instead of 1.0 mm for all. A live wet call also stays wet when two models show 3.0 mm (0.12 in) or more. On a dry word the amount is 0. Script `backend/scripts/wet_day.py`.

**Result on kept-back days and stations (24 Dec 2026, [table](research/wet_day/results.md)): PASS on all four marks.** 17,476 station-lead-days, leads 1, 2, 3 and 5:

| | Before | After | Change, 95% interval |
|---|---:|---:|---|
| Wet or dry right | 85.8% | 87.1% | +1.25 points (+0.88 to +1.62) |
| Said wet, stayed dry | 1,746 | 1,404 | |
| Said dry, was wet | 728 | 851 | |
| Days of 5 mm (0.2 in) or more missed, per 100 | 4.7 | 5.4 | +0.61 |
| Average rain miss | 1.32 mm (0.052 in) | 1.22 mm (0.048 in) | -0.096 (-0.109 to -0.086) |

No station worse over all leads. At Kitimat and Terrace for tomorrow alone the gain is small and not certain: 85.2% to 85.7% (+0.4, -1.1 to +2.2, 460 days). Not in the app yet.

### Rule M also makes the chance of rain more honest, and R1 checked beside the live extras (25 Dec 2026)
On the same kept-back days, the chance's squared error (Brier score, lower is better) goes from 0.1005 to 0.0892; at Kitimat and Terrace, all days, 0.1267 to 0.0983. When the live chance said about 57% it rained on 36% of days; rule M's 54% came true on 49%. Rule R1 keeps its gain with the valley-lows easing on (Kitimat lows, day 1: 1.054 to 1.022 °C). In the Kitimat year-long backtest: day 1 high 1.004 to 0.964 °C (1.81 to 1.74 °F), day 1 low 1.008 to 0.955 °C (1.81 to 1.72 °F), Certainty as honest as before (all bins within 0.07).

Live since the 25 Dec 2026 method for days 1 to 5 at places with their own record. Day 4 was not in the 12-station test; the Kitimat backtest shows it better too (1.427 to 1.416, 1.268 to 1.221). Days 6 and 7 keep the earlier rules until tested. Searched places use a plain average and do not change.

### Sky word: rule S1 against the word that is really live (25 Dec 2026)
Correction: the first S1 test used the older shipped word as "before". Since 12 Dec the live word is the equal-weights word after the habit fix. On the same days, against that ([table](research/sky_word/against_live.md), `backend/scripts/sky_word_live.py`): lead 1 68.5% to 73.3%, +4.8 points (+0.0 to +9.3), badly wrong 1.8% to 2.5%: **FAIL**, narrowly. Leads 2 and 3 fail. S1 does not ship. It is frozen and gets one more test by the same rule on days that had not happened yet: 4 Dec 2026 on, once 60 dry days are in the archive (about the end of March 2027).

### Hourly temperature: newest days in the habit fix, and rule R1 for the hours (pre-registered 25 Dec 2026, before any result)
The nightly hourly habit fix for lead L averages the 30 days ending at issue - (L + 1). Every target up to issue - 1 is already known, so at lead 5 it ignores the newest five days.
- **H0, live:** window ends at issue - L - 1; weights one over the mean of the source's daily high and low squared misses.
- **H1:** window ends at issue - 1. Weights as H0.
- **H2:** H1, with rule R1's shares from the mean of the high's and low's pair matrices.

Data: 12 BC stations, leads 1, 2, 3 and 5, every hour of 1 Nov 2024 to the last archived day. Pass for each step (H1 against H0, H2 against H1): change in average miss entirely below 0 (95%, whole weeks resampled), no station worse by more than 0.05 °C, hours at 0 °C or below not worse. Nothing is tuned.

**Result (25 Dec 2026, [table](research/hour_window/results.md)): both PASS.** 896,444 station-hours. H1 -0.007 °C (-0.010 to -0.004), H2 a further -0.022 °C (-0.026 to -0.019) and -0.058 °C at 0 °C or below; each better at 12 of 12 stations. Day 1: 1.167 to 1.134 °C (2.10 to 2.04 °F). Both are in the live method.

### Rain or snow in the next hours from the temperature we show (pre-registered 25 Dec 2026, before any result)
The next hours' temperature is moved toward the station's latest reading, but rain or snow is still decided from the temperature before that move, so the app can show 0 °C and rain when the station already reads colder than forecast.
- **N0, live:** wet-bulb from the daily-fixed, record-weighted temperature (`wxc.phase.forecast_hour`) and the median humidity.
- **N1:** the same, plus the same fading move the shown temperature gets: (station minus forecast at the reading) x exp(-hours / 6).

Data: BC airports where a person or sensor reports rain or snow by the hour (climate-hourly weather), every hour from 1 Nov 2024 with rain, drizzle, showers (0), snow (1) or both (0.5), forecasts one day old (the closest archived stand-in for the latest run), the reading taken 1, 2, 3, 6 and 12 hours before. Error = distance between the hour's snow share and the report. Pass: change entirely below 0 (95%, whole weeks resampled), no station with 100 or more snow hours worse, and among hours that really snowed the share called rain not higher. Nothing is tuned.

**Result (25 Dec 2026, [table](research/phase_nudge/results.md)): FAIL, not live.** 151,862 station-hours at 11 airports: error 4.28 to 3.84 per 100 hours (-0.45, -0.72 to -0.18), snow called rain 1.8% to 0.9%, better at 9 of 11. But Terrace, with the most snow hours, is slightly worse (7.74 to 7.98, more rain called snow), which the rule does not allow. Next try, written fresh and judged on hours after 25 Dec 2026: the wet-bulb lines themselves by place.

### The live code replayed at Kitimat, old method against new (25 Dec 2026)
The real scoring and publishing code, issue by issue, 11 Apr to 16 Nov 2026 (not kept back: a check that the live code does what was tested). Day 1: chance of rain Brier 0.095 to 0.067, rain amount 1.61 to 1.55 mm, high 0.87 to 0.85 °C, low 0.94 to 0.91 °C. Day 3: 0.132 to 0.077, 2.14 to 2.01 mm, 1.17 to 1.15 °C, 0.99 to 0.96 °C. Day 5 high level (1.590 to 1.595 °C). Days 6 and 7 unchanged, as intended.

### Rain or snow by the hour: rule P2 (built by Perplexity, GPT-6.3 Astra; pre-registered 25 Dec 2026, before the hidden data was scored)
Built on 9 airports, Nov 2024 to Apr 2026. A = the wet-bulb after the fading move toward the latest reading, moved the same way toward the wet-bulb the station measured then. v = the models' own mean snow share (snowfall / 0.7 / precipitation) minus 0.5. Snow when A is v °C or colder; rain when A is 1.25 + 0.4 v + 0.25 x min(hours since the reading / 12, 1) °C or warmer; otherwise mixed. No local history needed. Script `backend/scripts/phase_rule.py`, frozen.

Hidden test (`backend/scripts/phase_rule_test.py`, once): the 9 airports from 1 May 2026, and airports 1126146 and 1152105 on every day from 1 Nov 2024; readings 1, 2, 3, 6 and 12 hours old. Pass: average distance from the report falls with the 95% interval (whole weeks) below zero, no station with 100 or more hidden snow hours worse, and snow called rain not higher.

**Result (25 Dec 2026): FAIL, not shipped.** 9,909 hidden hours at 11 airports (1,597 of snow), each scored at five reading ages: error 4.27 to 3.27 per 100 hours (-1.00, 95% interval -1.70 to -0.39), snow called rain 4.20% to 2.09%, rain called snow 2.05% to 0.52%. It fails on one line: no station with 100 or more hidden snow hours may get worse, and Terrace airport (1,460 hidden hours, 107 of them snow) went from 2.84 to 2.97. That change is small beside its own interval (-1.63 to +1.63), so it shows neither harm nor gain there. Table: `docs/research/phase_rule/results.md`.

P2 stays frozen. One more test, same pass marks, on hours from 26 Dec 2026 only, once Terrace airport has 100 or more new snow hours.

### Accuracy scoreboard (pre-registered 25 Dec 2026, before any score)
Question: is Cedar Sky closer to the station than other published forecasts? Only forecasts whose licence allows saving and comparing are stored.
- In: NOAA's National Blend of Models (NBM, public domain, archive from 2024), ECCC's official city forecast (logged since 29 Nov 2026), ECCC's PROGNOS station forecasts, the US National Weather Service, the plain average of our sources, and the best single source chosen by its past 60 days.
- Out until there is written permission or an independent verifier: Apple WeatherKit (agreement, Attachment 8, 1.5 and 1.6: no feeds, no database, no storage beyond brief caching), AccuWeather (terms of 28 Apr 2026: no archive or database, no use to validate algorithms), Google Weather API (service terms 22.3: hourly forecasts deleted after one hour). The Weather Channel: terms not yet read. Read 25 Dec 2026.
- Past part: our live method replayed day by day at the BC and Canada history stations against NBM's NBE bulletin, days 1, 2, 3 and 5. To be fair to NBM it gets the newer information: its 00Z run on the evening before for the high, 18Z the day before for the low. The 12Z run is reported too.
- NBM's high covers daytime and its low the night, ours the climate day. Days count only when the station's climate-day extreme fell inside NBM's window, the same days for everyone.
- Live part: every forecast as really published, from now on. This is the number we may quote in public, after 90 days.
- Scores: average miss for high and low, share within 2 °C, Brier score for a wet day (NBM's 12-hour chances are not the same quantity as ours, so rain is reported but not ranked). 95% intervals by whole weeks. A win needs the interval below zero. Losses are published the same way as wins.

### Highs and lows by weather type: rule T1 (built by Perplexity, Claude Fable 5.2; pre-registered 25 Dec 2026, before the hidden data was scored)
On top of the live method: each source's habit fades (a day weighs 0.5^(age / 20 days)) instead of a flat 30 days, then a small ridge correction on cloud, wind, humidity, rain, change from the last observed day and source spread. Script `backend/scripts/weather_correction.py`, frozen.

Hidden test (`backend/scripts/weather_correction_test.py`, once): the nine known stations from 1 May 2026, and stations 1018621, 1098941 and 1152105 on every day; days 1, 2, 3 and 5. Pass: average miss falls by 1% or more for the high and for the low, each interval (whole weeks) below zero; at least 9 of 12 stations better for each; no station worse by more than 0.05 °C for either; lows on days below 0 °C not worse.

**Result (25 Dec 2026): PASS on every mark.** 17,084 hidden station-lead-days: highs 1.233 to 1.194 °C (-3.19%, 95% interval -4.14 to -2.21), lows 1.311 to 1.253 °C (-4.46%, -5.62 to -3.28), lows on days below 0 °C 1.674 to 1.627 °C. Lows better at 12 of 12 stations, highs at 11 of 12 (the other +0.002 °C). Table: `docs/research/weather_correction/results.md`. Not live yet.

### Rule T1 in the live forecast (25 Dec 2026)
Live for the high and the low on days 1 to 5, where the nightly scoring has saved its numbers. The one-day code gives what the frozen script gives on the sample data to 1e-6 °C (`tests/test_live_rules.py`). Switch: `weather_correction` in `config/sources.json`.

- **Nightly** (`score.py`): per place, day and variable, the faded habits, the faded averages of cloud, wind, humidity, rain and source spread, and the last observed day (`scores.json`, `t1`). It needs each source's past cloud, wind and humidity by lead: one more Previous Runs download per source.
- **Slopes** (`score.pool_weather`, once a night after the places): pooled over the places scored that night, each place then shrunk toward the pool, as the script does over stations. One file, `data/store/weather_slopes.json`.
- **Hourly** (`publish.py`): the faded habit in place of the flat 30 days, then the correction, never more than 1.5 °C (2.7 °F).
- **The pool now**: nine places (Kitimat, MK Bay Marina, Victoria, Powell River, Squamish, Burnaby, Vancouver, Ottawa, Yuma). Burnaby and Vancouver are scored at the same station, so it counts twice. Ottawa and Yuma are outside the BC stations of the test. A lead and variable with fewer than 200 pooled days gets no correction.
- **A new place**: its history is downloaded on its first night, so it has faded habits and its own days in the pool from then. Before that night it is published as before. With few days of its own its slopes are close to the pooled ones.
- **When the rule waits**: it needs the scores of the same issue date (they hold yesterday's observation) and that night's slopes. From the new issue date at 06:00 UTC until the scoring (about 4 hours), and wherever slopes are missing, the method before T1 is published: the faded habit alone did not pass its test. If only one of the six values is missing, the faded habit alone is used, as the script does.
- **Order on a low**: faded habit, then the halving or the valley-lows easing on that habit fix, then the correction. The combination with the easing was not in the hidden test; `backtest.py --t1 --valley` prints it.
- **Terrace's town forecast**: unchanged. Its weights come from the airport and its habit from a town series, which the script has no equal for.
- **Certainty**: from the corrected consensus's own 60-day miss (each past day with the slopes known at its issue time) and its own usual disagreement.
- **Hours**: unchanged, value for value. They read the same saved shares and 30-day fixes as before and do not get rule T1 (it was tested on highs and lows only). So on days 1 to 5 the hourly curve can sit further from the day's high and low: on the sample data (nine stations, 20,519 station-lead-days) rule T1 moves a high by 0.27 °C (0.49 °F) and a low by 0.37 °C (0.67 °F) on average. Moving the hours with it needs its own test.
- **200 days of history, checked 25 Dec 2026** (the live window; the script used its whole record): 12 stations, days 1, 2, 3 and 5 from 1 June 2025, 26,504 values each: highs 1.277 to 1.235 °C (-3.3%, -4.3 to -2.3), lows 1.330 to 1.274 (-4.3%, -5.3 to -3.2). The whole record gives -3.9% and -5.0%. Not a hidden test: part of these days built the rule.
- **With the valley-lows easing at Kitimat, checked the same way**: eased lows 1.107 to 1.004 °C (-9.3%, -12.2 to -6.4; 2,240 values), on days below 0 °C 1.470 to 1.362 (-7.4%, -12.6 to -2.5).
- **Not tested**: day 4 (the hidden test used days 1, 2, 3 and 5).
- **Backtest**: `backend/scripts/backtest.py --t1` prints the average miss before and after for days 1 to 5. It does not write the published card.

### Sky word for tomorrow: rule S2 (built by Perplexity, Claude Fable 5.2; pre-registered 25 Dec 2026, before it was scored on the kept-back days)
The live word stays the base. For day 1 only, the chance of each word is fitted weekly from eight forecast numbers on earlier satellite days, and the word may move one step, never across the 70% cloud line, when that scores better (bad misses count double). Script `backend/scripts/sky_word2.py`, frozen. Days 2 and 3 keep the live word.

Hidden test (`backend/scripts/sky_word2_test.py`, once): dry days from 1 May 2026 at the four places, day 1, against the live word. The builder never saw these days; the lead has, through rule S1, so this is a second look at the same period. Pass: right more often with the 95% interval (whole weeks) above zero, no place more than 2 points worse, "sunny breaks" right when said not lower, two or more steps wrong not more often.

**Result (25 Dec 2026): FAIL on one mark, not shipped.** 562 dry place-days: right 68.5% to 72.6%, +4.1 points (+1.8 to +6.5), better at all four places, "sunny breaks" right when said 62.6% to 67.8%. But two or more steps wrong rose from 10 to 13 days (1.8% to 2.3%), and the rule said it may not. Table: `docs/research/sky_word2/results.md`. S2 stays frozen for a test at places neither the builder nor the lead has scored.

**New places for rule S2 (pre-registered 25 Dec 2026, before any satellite reading there):** the ten other BC history stations (all but Kitimat and Terrace), day 1, dry days by the station's own gauge from 1 Nov 2025 to 20 Dec 2026, satellite words read back to 1 Nov 2024 so the rule has a year to learn from. Same frozen script, same four pass marks, against the live word rebuilt at each place. "No place worse by more than 2 points" is kept as written.

**Result at the ten new places (25 Dec 2026, scored once): FAIL on the same mark, not shipped.** 2,965 dry place-days: right 58.8% to 62.8%, +4.0 points (+2.8 to +5.3), better at all ten places (smallest gain +2.2), "sunny breaks" right when said 51.9% to 58.9%. But two or more steps wrong rose from 84 to 94 days (2.8% to 3.2%). The gain is real and so is the fault, seen at 14 places now. S2 is closed as written. The script stopped twice before any score (it looked for the gauge file in the wrong folder, then a pandas type error); both were fixed without seeing a result, and the gauge values match the scoreboard's. Five of 8,837 satellite hours could not be read. Table: `docs/research/sky_word2/new_places.md`.
Next: a new rule with a guard against far misses, built on these 14 places, scored once at the 13 Canadian history stations with the same marks. The live word is also weaker here (58.8%) than at the four home places (68.5%): report sky accuracy by place, never the home figure alone.

### Squamish and Burnaby tuned to the town (pre-registered 25 Dec 2026, before any score)
Today Squamish is tuned to its airport (9.1 km inland) and Burnaby to Vancouver Harbour (11.5 km away, sea level). Candidate: the Terrace town method as it is (`wxc/townblend.py`: habit fix from the town station, weights from the present station), town truth from BC's open air stations Squamish Elementary (E304570, 0.5 km) and Burnaby South (E207418, 3.8 km). Test (`backend/scripts/town_test.py`, once): replay each day, days 1 to 5, 15 April 2025 to 10 December 2026, judged at the town station. Pass, for each place by itself: the average miss falls for the high and for the low, each 95% interval (whole weeks) below zero, and no single day ahead gets worse by more than 0.05 °C.

**Result (25 Dec 2026): Squamish PASS, Burnaby FAIL.** Squamish, 599 days: highs 1.68 to 1.54 °C (-0.14, -0.22 to -0.05), lows 1.70 to 1.58 (-0.12, -0.21 to -0.02), better on every day ahead; the lows' lean of -0.81 °C is gone. Burnaby: highs 1.13 to 1.10 (-0.03, -0.07 to +0.01), lows 1.43 to 1.57 (+0.13, worse).

**The Burnaby station sends false readings.** Burnaby South reported single hours of 0.0 to 0.8 °C on 22 days from June 2026 (for example 20 July: 0.0 between hours near 23), which become the day's low and then spoil 30 days of habit fix. Second look, written before it is run: drop an hour that is more than 6 °C from the median of the three hours either side (24 of 16,801 hours at Burnaby South, none at Squamish Elementary or Burnaby Kensington), then the same test and the same pass marks for Burnaby. It is the same period, so a pass is weaker evidence than Squamish's.

**Second look, Burnaby: FAIL, no change made.** With the false hours dropped, the town method is no better: highs 1.13 to 1.10 °C (-0.03, -0.07 to +0.01), lows 1.02 to 1.02. Today's Burnaby forecast already holds in the town: day 1 within 2 °C at Burnaby South on 91% of days for the high and for the low (579 days). Squamish takes the town method. `docs/research/town_stations/`.

### First scoreboard run, past part (25 Dec 2026)
12 BC stations, 1 Nov 2024 to 20 Dec 2026, 63,581 counted values. Average miss, ours against NBM: day 1 high 1.01 against 1.22 °C (-0.21, -0.24 to -0.18), day 1 low 1.20 against 1.48 (-0.28, -0.31 to -0.24), day 5 high 1.57 against 1.74, day 5 low 1.68 against 1.83; every interval below zero, also against the plain average and the best single source. Of 384 station lines 352 are clearly ours, 32 not certain, none clearly theirs. `docs/research/scoreboard/results.md`.
- A first run refused every NBM file since 5 May 2026 (version 5 ends its files differently and our reader called them cut off); it counted 44,807 values and gave the same picture (day 1 high 1.02 against 1.22). The reader was fixed, not the rules.
- Limits: a replay, not what users saw; rule R1 was chosen on part of these days; we tune to these stations; NBM is made for the US, so this says nothing yet about US places. Not for public quoting: that is the live part, after 90 days.

### NBM as one more source: rule N1 (pre-registered 25 Dec 2026, before any result)
NBM's 12 UTC run of the issue day joins the sources for the high and the low, through the live method unchanged (habit fix, weights, rule R1, 2% and 35% limits). Script `backend/scripts/nbm_source.py`, days 1, 2, 3 and 5, 12 BC stations, 1 Nov 2024 to 20 Dec 2026, nothing tuned. Pass: the average miss falls by 1% or more for the high and for the low, each interval (whole weeks) below zero, at least 9 of 12 stations better for each, none worse by more than 0.05 °C.

**Result (25 Dec 2026): FAIL, NBM is not added.** Highs 1.241 to 1.244 °C (+0.21%, -0.02 to +0.43), lows 1.379 to 1.376 (-0.22%, -0.50 to +0.04); better at 3 and 4 of 12 stations. It gets 12% of the weight and brings nothing our sources lack at BC stations. Worth one more test at US stations, which it is made for. `docs/research/nbm_source/results.md`.

### More weather words (owner, 25 Dec 2026)
**Finer sky words: no.** On 3,296 place-days (four places, tomorrow, Jan 2025 to Apr 2026) three sky classes (30 and 70% cloud) are right on 81.6% of days; five classes, which "Mostly sunny" and "Mostly cloudy" need, on 63.4% (borders at 1, 3, 5 and 7 eighths) or 60.8% (10, 30, 70, 90%). "Mostly cloudy" would be right on about 3 in 10 days it is said.

**Risk of thunderstorms: rule W1 (pre-registered before the 2026 season was looked at).** Say it for a 12-hour window (00 to 12, 12 to 24 UTC) when NBM's 12 UTC run gives a 12-hour thunderstorm chance of 20% or more. Set on April to October 2025 at 11 BC airports: said in 6.3% of windows, thunder on the hour in 17% of those, 81% of 63 stormy windows caught. The airports report once an hour, so storms between reports are missed and the true hit rate is higher. Hidden test, once: April to October 2026, windows 12 to 36 and 36 to 60 hours ahead, each by itself. Pass: at least 70% of stormy windows caught, thunder in at least 14% of the windows said, said in at most 9% of windows.

**Freezing rain from NBM: no.** September 2024 to June 2025: its freezing rain chance caught 4 of 22 windows with freezing rain, drizzle or ice pellets, and 69 of 73 calls were wrong. Freezing rain therefore comes from Environment Canada's own forecast wording and warnings, as fog does.

**Result of W1 (25 Dec 2026): FAIL, not used.** April to October 2026: tomorrow 61% of 51 stormy windows caught (mark 70%), thunder in 14% of 217 calls; the day after 55% and 17%. `docs/research/weather_words/`.

**What ships instead:** the words Environment and Climate Change Canada's own public forecast uses for the place, repeated with their timing, as fog has been since 29 Nov (`backend/wxc/citypage.py`, `words_block`): thunderstorm, hail, freezing rain, freezing drizzle, ice pellets, drizzle, showers, flurries, squalls, blowing snow, haze, smoke. No accuracy claim of ours. They never decide whether a day is wet: that stays our own call.

### Scoreboard: what may be quoted, and when (owner asked for the fastest honest route, 25 Dec 2026)
- **Unseen part of the past replay:** three stations no rule was built on (all days) and nine others from 1 May 2026, 30,201 values. Ours against NBM: day 1 high 1.00 against 1.24 °C, day 1 low 1.14 against 1.45, day 5 high 1.58 against 1.80, day 5 low 1.60 against 1.82; every interval below zero. These days did serve as the pass or fail test of the rules now live.
- **Quoted as a back-test from 25 Dec 2026 (owner decision, as the first promo video did):** the text must say it is a test on past weather and where. On that same unseen part, against each source's raw forecast on the same days, tomorrow's high: ours 1.00 against 1.49 °C for ECMWF IFS (33% closer; 3,281 values, 430 days from 1 Oct 2025) and 1.00 against 1.22 for the plain average of the sources (18%; 4,271 values, 779 days). Lows: 36% and 23%. Ours is closer than all 9 sources (8 on day 5) for highs and lows on days 1, 2, 3 and 5, every interval below zero. All days, 12 stations: 32% and 20% for tomorrow's high. The next best single source (ECCC GEM, the closest to the station of the nine) misses tomorrow's high by 1.28 °C on the unseen part: ours is 22% closer (4,271 values, 779 days), and 33% closer on lows. Per station, day and source with 90 days or more, ours is closer in all 822 comparisons of the unseen part. **Wording (owner, 25 Dec 2026): name no source; say "every forecast it uses", "the next best one" and "a plain average of them all".** The first video's 29% and 16% were Kitimat only, January to October 2026, with an older version of the method; `data/backtest/kitimat.json` now gives 32% and 20%. Days 4, 6 and 7 are tested at Kitimat only, so "one to seven days" may be said of Kitimat only. On days 6 and 7 a plain average is as good for highs there.
- **Step 1, a back-test we may quote, always called a back-test:** the live method, frozen in a commit first, on the 13 Canadian history stations outside our BC list, none ever scored. Pass: closer than NBM for the high and the low on day 1, each interval (whole weeks) below zero, 300 days or more. The text names the stations' number, the period, the competitor and "back-test".
- **Step 2, the live claim:** unchanged, 90 days of forecasts as published. Kitimat's log started 28 Nov 2026, so 26 Feb 2027 at the earliest.
- **Competitors, terms read 25 Dec 2026.** Yr (MET Norway): CC BY 4.0, storing and comparing allowed, no public archive for BC found, so logged from now on. Visual Crossing: its terms allow storage "in any database" (10) and sharing derived results (11), not raw data; past forecasts from 1 Jan 2020 on, part of a free 10-day trial. ECCC and NBM as before. The Weather Network, Apple, AccuWeather and Google stay out.
- ForecastWatch scores the large brands in the US and Canada and sells a licence to quote its numbers; its awards are the independent route later.

### Our own trained correction, first look (25 Dec 2026, development data only)
Boosted trees on top of rule T1, trained again each month on earlier days only, nine stations, July 2025 to April 2026, 10,772 values each. Highs: live 1.337, T1 1.282, trained 1.242 °C (-7.1% against live, -9.3 to -4.8; -3.0% against T1, -4.5 to -1.5). Lows: 1.447, 1.363, 1.333 (-7.9% and -2.2%, both intervals below zero). One setting, not tuned. Nothing is live.

**Hidden test, fixed before any candidate is final (25 Dec 2026):** the frozen script once at the 13 Canadian history stations. Pass: average miss at least 2% below T1 for the high and for the low, both intervals (whole weeks) below zero, better at 3 of 4 stations or more, no station worse by over 0.05 °C, days whose low is below 0 °C not worse.

**Training data, by licence.** The two-year tables came through Open-Meteo's free service, whose terms allow non-commercial use only: fine for research, not for a model used in anything paid. Archives without that limit: NOAA GFS on AWS from 1 Jan 2021 and GEFS from 1 Jan 2020 (public domain), ECMWF open data on AWS from 19 Jan 2023 (CC BY 4.0), and our own daily saves from Open-Meteo's AWS copy (CC BY 4.0; UK Met Office part CC BY-SA 4.0), 345 BC and 489 other Canadian stations since 18 Sep 2026. JMA's, Meteo-France's and ECCC's own licence texts are still to be read for this use.

### Rule C1, frozen, and its first unseen test (written before the run, 25 Dec 2026)

- **C1** (`backend/scripts/trained_correction.py`, built by Perplexity, Claude Fable 5.2): T1 plus the average of boosted trees and a 16-unit network, 52 inputs, no station identity, at most 1.0 °C, refitted each month on past days. Report: `docs/research/trained_correction/results.md`. Its development numbers reproduce exactly here: highs 1.282 to 1.223 °C (-4.53%), lows 1.363 to 1.321 (-3.10%) against T1 on 10,772 rows. They are not a fair test: the settings were chosen on those days.
- **Unseen test now** (`docs/research/trained_correction/held_back.py`, one run, nothing changed after it): the builder never had stations 1018621, 1098941 and 1152105, nor any day after 30 April 2026. Scored: those three from 1 July 2025 and the nine others from 1 May 2026.
- **Marks, the same as for the Canadian test**: highs and lows each 2% or more below T1, both 95% intervals below zero, better at 3 of 4 stations or more, no station worse by over 0.05 °C, days with a low below 0 °C not worse.
- **What follows**: a pass lets C1 be built for the live forecast but switched off until the 13 Canadian stations are scored once. A fail stops it here. The Canadian stations stay untouched either way.
- **Result, 25 Dec 2026: PASS on every mark.** 14,340 station-lead-days, days 1, 2, 3 and 5:

| | T1 to C1, °C | Against T1 (95%) | Against the live method (95%) | Stations better than T1 | Worst station | Low below 0 °C |
|---|---|---|---|---|---|---|
| Highs | 1.198 to 1.153 | -3.76% (-4.72 to -2.83) | -7.29% (-8.79 to -5.82) | 11 of 12 | +0.030 | -0.056 |
| Lows | 1.211 to 1.183 | -2.32% (-3.28 to -1.44) | -6.87% (-8.57 to -5.20) | 12 of 12 | -0.004 | -0.035 |

  - The three held-back stations alone: highs -4.31%, lows -1.76%. With none of their own days ever in training: highs -3.75% (-5.22 to -2.18), lows -0.79% (-1.99 to +0.39), so a brand new place gains on highs at once and on lows only after its own days are in.
  - Its spread is honest here: day 1 highs within 2 °C, 89.8% said, 90.3% seen.
