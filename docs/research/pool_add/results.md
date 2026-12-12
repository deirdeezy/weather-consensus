# Adding NOAA AI-GFS and NOAA HGEFS to the pool: results

Pre-registered in `docs/ALGORITHM.md`, "Adding NOAA AI-GFS and NOAA HGEFS (pre-registered 12 Dec 2026, before any result)". Made by `backend/scripts/pool_add.py` (tests: `tests/test_pool_add.py`). Research only: nothing here changes the app.

## Verdict

- **NOAA AI-GFS (P+A): FAIL.** (a) worse than P by more than 1%: precipitation at kitimat +2.42%. (b) better pooled with the whole interval below 0: low -1.13% (-2.34% to -0.13%). (c) days 8 to 14 worse by more than 2%: precipitation +2.39% (measured at kitimat only). (d) sky share right -1.15 points against P (lower by more than 1 point).
- **NOAA HGEFS (P+H): FAIL.** (a) worse than P by more than 1%: precipitation at kitimat +1.43%, precipitation at terrace +1.47%. (b) better pooled with the whole interval below 0: low -0.82% (-1.59% to -0.11%). (c) days 8 to 14 not measured. (d) sky share right -0.98 points against P (within 1 point).

## Data and days

- Methods: P, the shipped pool of 9 models (`config/sources.json`); P+A adds `ncep_aigfs025`; P+H adds `ncep_hgefs025_ensemble_mean`. Shipped weights, guardrails, habit fix and climate day (`wxc.consensus`, `wxc.daily`).
- Archive (Open-Meteo Previous Runs, lead 1 at Kitimat): AI-GFS from 2026-01-22T00:00 to 2026-12-10T23:00, HGEFS from 2026-01-22T00:00 to 2026-12-10T23:00 UTC. Docs: https://open-meteo.com/en/docs/previous-runs-api (both models listed, no start date given; "up to day 7"), https://open-meteo.com/en/docs/gfs-api (AI-GFS 16 days, HGEFS 10 days, both 6-hourly).
- Leads 1 to 7: Previous Runs at Kitimat (54.0536, -128.6336) and Terrace A (54.4686, -128.5783); truth ECCC climate-daily 1064324 and 1068134. Every model's input starts 2026-01-01 (January and February warm up the windows). Days scored 2026-03-01 to 2026-12-09, the same (place, variable, lead, day) rows for P, P+A and P+H: days with a station value and a consensus from all three. On days a new source has no value the method uses the other sources, as live.
- Days 8 to 14: Previous Runs stops at day 7, so these come from 00 UTC Single Runs (archived from 2 Apr 2026), as `backend/scripts/horizon.py`, scored from 2026-07-01 (its 3-month warm-up), with the 1991 to 2020 normal joining as shipped (highs and lows from day 8, precipitation amount from day 10). Kitimat only, P and P+A only: see Not done.
- Sky: the live sky rule (`backend/wxc/sky_habit.py`) with each method's models, days 1 to 3, the four starting places, against the GOES-18 day word, 2026-03-01 to 2026-12-08 (the GOES-18 cache's end). Where the rule has under 5 models it keeps the shipped word, as in `sky_habit_history.py`; the sunny-breaks count k stays as configured (`config/places.json` `sky_breaks_k`). With P alone and the 2026 test window this code gives the live rule's numbers in `docs/research/thin_history/live_rule_check.md` exactly (checked: 62.5% pooled).
- Intervals: week-block bootstrap of the mean difference (new minus P), 1,000 draws, seed 0, ISO weeks; pooled rows from both places in a week move together. Negative is better.

## Leads 1 to 7, mean absolute error

| Place | Variable | Method | Rows (day x lead) | P | With the source | Difference | 95% interval | Percent | Percent interval |
|---|---|---|---|---|---|---|---|---|---|
| kitimat | high (deg C) | P+A | 1967 | 1.412 | 1.412 | +0.001 | -0.014 to +0.016 | +0.05% | -0.97% to +1.12% |
| kitimat | high (deg C) | P+H | 1967 | 1.412 | 1.411 | -0.001 | -0.010 to +0.008 | -0.09% | -0.73% to +0.57% |
| kitimat | low (deg C) | P+A | 1967 | 1.189 | 1.180 | -0.008 | -0.021 to +0.006 | -0.71% | -1.74% to +0.55% |
| kitimat | low (deg C) | P+H | 1967 | 1.189 | 1.186 | -0.003 | -0.012 to +0.006 | -0.27% | -1.01% to +0.48% |
| kitimat | precipitation (mm) | P+A | 1967 | 3.684 | 3.773 | +0.089 | -0.040 to +0.264 | +2.42% | -1.08% to +7.16% |
| kitimat | precipitation (mm) | P+H | 1967 | 3.684 | 3.737 | +0.053 | +0.022 to +0.085 | +1.43% | +0.58% to +2.31% |
| terrace | high (deg C) | P+A | 1946 | 1.387 | 1.389 | +0.002 | -0.011 to +0.014 | +0.11% | -0.79% to +0.98% |
| terrace | high (deg C) | P+H | 1946 | 1.387 | 1.387 | -0.000 | -0.008 to +0.007 | -0.02% | -0.56% to +0.50% |
| terrace | low (deg C) | P+A | 1946 | 1.314 | 1.294 | -0.020 | -0.044 to -0.001 | -1.52% | -3.38% to -0.08% |
| terrace | low (deg C) | P+H | 1946 | 1.314 | 1.297 | -0.017 | -0.032 to -0.005 | -1.33% | -2.43% to -0.40% |
| terrace | precipitation (mm) | P+A | 1953 | 2.533 | 2.446 | -0.086 | -0.141 to -0.038 | -3.41% | -5.57% to -1.49% |
| terrace | precipitation (mm) | P+H | 1953 | 2.533 | 2.570 | +0.037 | +0.021 to +0.055 | +1.47% | +0.82% to +2.18% |
| pooled | high (deg C) | P+A | 3913 | 1.400 | 1.401 | +0.001 | -0.012 to +0.014 | +0.08% | -0.83% to +1.01% |
| pooled | high (deg C) | P+H | 3913 | 1.400 | 1.399 | -0.001 | -0.008 to +0.007 | -0.05% | -0.58% to +0.47% |
| pooled | low (deg C) | P+A | 3913 | 1.251 | 1.237 | -0.014 | -0.029 to -0.002 | -1.13% | -2.34% to -0.13% |
| pooled | low (deg C) | P+H | 3913 | 1.251 | 1.241 | -0.010 | -0.020 to -0.001 | -0.82% | -1.59% to -0.11% |
| pooled | precipitation (mm) | P+A | 3920 | 3.111 | 3.112 | +0.002 | -0.071 to +0.098 | +0.06% | -2.29% to +3.16% |
| pooled | precipitation (mm) | P+H | 3920 | 3.111 | 3.156 | +0.045 | +0.025 to +0.068 | +1.45% | +0.79% to +2.18% |

## Days 8 to 14, mean absolute error (Kitimat)

| Place | Variable | Method | Rows (day x lead) | P | With the source | Difference | 95% interval | Percent | Percent interval |
|---|---|---|---|---|---|---|---|---|---|
| kitimat | high (deg C) | P+A | 1113 | 3.064 | 3.067 | +0.004 | -0.051 to +0.059 | +0.12% | -1.67% to +1.93% |
| kitimat | low (deg C) | P+A | 1113 | 1.914 | 1.879 | -0.034 | -0.086 to +0.020 | -1.79% | -4.48% to +1.06% |
| kitimat | precipitation (mm) | P+A | 1102 | 7.532 | 7.712 | +0.180 | -0.112 to +0.477 | +2.39% | -1.48% to +6.34% |

## Sky words right, days 1 to 3 (percent of days)

| Place | Days | P | P+A | P+H | P+A minus P (points) | 95% interval | P+H minus P | 95% interval |
|---|---|---|---|---|---|---|---|---|
| kitimat | 846 | 66.0% | 65.6% | 65.0% | -0.35 | -2.43 to +2.04 | -0.95 | -3.24 to +1.33 |
| lakelse-lake | 846 | 61.0% | 60.0% | 61.5% | -0.95 | -3.03 to +1.36 | +0.47 | -1.21 to +2.36 |
| mk-bay-marina | 846 | 68.1% | 67.3% | 67.1% | -0.83 | -2.66 to +1.02 | -0.95 | -2.96 to +1.06 |
| terrace | 846 | 61.3% | 58.9% | 58.9% | -2.48 | -4.14 to -0.95 | -2.48 | -4.17 to -0.93 |
| pooled | 3384 | 64.1% | 62.9% | 63.1% | -1.15 | -2.39 to +0.18 | -0.98 | -2.38 to +0.44 |

## How often the new source was there

| Scope | Place | Source | Variable | Share of scored days with a value | Mean weight when there |
|---|---|---|---|---|---|
| leads 1 to 7 | kitimat | NOAA AI-GFS | tmax | 86.0% | 0.123 |
| leads 1 to 7 | kitimat | NOAA AI-GFS | tmin | 86.0% | 0.145 |
| leads 1 to 7 | kitimat | NOAA AI-GFS | pcp | 83.5% |  |
| leads 1 to 7 | kitimat | NOAA HGEFS | tmax | 78.9% | 0.129 |
| leads 1 to 7 | kitimat | NOAA HGEFS | tmin | 78.9% | 0.127 |
| leads 1 to 7 | kitimat | NOAA HGEFS | pcp | 78.1% |  |
| leads 1 to 7 | terrace | NOAA AI-GFS | tmax | 85.9% | 0.126 |
| leads 1 to 7 | terrace | NOAA AI-GFS | tmin | 85.9% | 0.139 |
| leads 1 to 7 | terrace | NOAA AI-GFS | pcp | 83.3% |  |
| leads 1 to 7 | terrace | NOAA HGEFS | tmax | 78.4% | 0.127 |
| leads 1 to 7 | terrace | NOAA HGEFS | tmin | 78.4% | 0.141 |
| leads 1 to 7 | terrace | NOAA HGEFS | pcp | 77.9% |  |
| leads 1 to 7 | pooled | NOAA AI-GFS | tmax | 85.9% | 0.124 |
| leads 1 to 7 | pooled | NOAA AI-GFS | tmin | 85.9% | 0.142 |
| leads 1 to 7 | pooled | NOAA AI-GFS | pcp | 83.4% |  |
| leads 1 to 7 | pooled | NOAA HGEFS | tmax | 78.7% | 0.128 |
| leads 1 to 7 | pooled | NOAA HGEFS | tmin | 78.7% | 0.134 |
| leads 1 to 7 | pooled | NOAA HGEFS | pcp | 78.0% |  |
| days 8 to 14 | kitimat | NOAA AI-GFS | tmax | 98.1% | 0.168 |
| days 8 to 14 | kitimat | NOAA AI-GFS | tmin | 98.1% | 0.200 |
| days 8 to 14 | kitimat | NOAA AI-GFS | pcp | 99.1% |  |

Hours with a lead-1 value in the Kitimat Previous Runs files, by month: NOAA AI-GFS 2026-01 32%, 2026-02 46%, 2026-03 23%, 2026-04 50%, 2026-05 48%, 2026-06 83%, 2026-07 100%, 2026-08 100%, 2026-09 100%, 2026-10 100%, 2026-11 100%, 2026-12 100%; NOAA HGEFS 2026-01 32%, 2026-02 46%, 2026-03 71%, 2026-04 80%, 2026-05 68%, 2026-06 83%, 2026-07 100%, 2026-08 100%, 2026-09 100%, 2026-10 100%, 2026-11 100%, 2026-12 100%.

Sky: the new model had a daylit cloud value and a habit fix on 82.7% (AI-GFS) and 77.8% (HGEFS) of the scored sky rows.

## By lead

| Place | Variable | Lead | Days | P | P+A | P+H |
|---|---|---|---|---|---|---|
| kitimat | pcp | 1 | 281 | 2.709 | 2.761 | 2.758 |
| kitimat | pcp | 2 | 281 | 2.866 | 2.901 | 2.908 |
| kitimat | pcp | 3 | 281 | 3.378 | 3.451 | 3.431 |
| kitimat | pcp | 4 | 281 | 3.607 | 3.682 | 3.672 |
| kitimat | pcp | 5 | 281 | 3.813 | 3.990 | 3.886 |
| kitimat | pcp | 6 | 281 | 4.636 | 4.768 | 4.667 |
| kitimat | pcp | 7 | 281 | 4.780 | 4.863 | 4.836 |
| kitimat | tmax | 1 | 281 | 0.891 | 0.882 | 0.895 |
| kitimat | tmax | 2 | 281 | 1.045 | 1.038 | 1.046 |
| kitimat | tmax | 3 | 281 | 1.165 | 1.145 | 1.161 |
| kitimat | tmax | 4 | 281 | 1.345 | 1.336 | 1.337 |
| kitimat | tmax | 5 | 281 | 1.532 | 1.534 | 1.541 |
| kitimat | tmax | 6 | 281 | 1.788 | 1.807 | 1.791 |
| kitimat | tmax | 7 | 281 | 2.117 | 2.145 | 2.102 |
| kitimat | tmin | 1 | 281 | 0.926 | 0.919 | 0.937 |
| kitimat | tmin | 2 | 281 | 0.938 | 0.936 | 0.940 |
| kitimat | tmin | 3 | 281 | 1.020 | 1.019 | 1.023 |
| kitimat | tmin | 4 | 281 | 1.155 | 1.120 | 1.157 |
| kitimat | tmin | 5 | 281 | 1.269 | 1.250 | 1.258 |
| kitimat | tmin | 6 | 281 | 1.441 | 1.438 | 1.436 |
| kitimat | tmin | 7 | 281 | 1.572 | 1.581 | 1.549 |
| terrace | pcp | 1 | 279 | 2.083 | 2.042 | 2.125 |
| terrace | pcp | 2 | 279 | 2.018 | 1.949 | 2.051 |
| terrace | pcp | 3 | 279 | 2.239 | 2.195 | 2.272 |
| terrace | pcp | 4 | 279 | 2.537 | 2.384 | 2.568 |
| terrace | pcp | 5 | 279 | 2.565 | 2.529 | 2.600 |
| terrace | pcp | 6 | 279 | 3.017 | 2.929 | 3.042 |
| terrace | pcp | 7 | 279 | 3.269 | 3.098 | 3.331 |
| terrace | tmax | 1 | 278 | 0.868 | 0.867 | 0.873 |
| terrace | tmax | 2 | 278 | 1.017 | 1.017 | 1.021 |
| terrace | tmax | 3 | 278 | 1.142 | 1.137 | 1.144 |
| terrace | tmax | 4 | 278 | 1.299 | 1.302 | 1.296 |
| terrace | tmax | 5 | 278 | 1.533 | 1.518 | 1.530 |
| terrace | tmax | 6 | 278 | 1.734 | 1.746 | 1.739 |
| terrace | tmax | 7 | 278 | 2.117 | 2.135 | 2.104 |
| terrace | tmin | 1 | 278 | 1.019 | 1.011 | 1.018 |
| terrace | tmin | 2 | 278 | 1.050 | 1.044 | 1.035 |
| terrace | tmin | 3 | 278 | 1.174 | 1.162 | 1.161 |
| terrace | tmin | 4 | 278 | 1.250 | 1.232 | 1.233 |
| terrace | tmin | 5 | 278 | 1.401 | 1.366 | 1.377 |
| terrace | tmin | 6 | 278 | 1.535 | 1.516 | 1.519 |
| terrace | tmin | 7 | 278 | 1.771 | 1.728 | 1.733 |

| Place | Variable | Lead | Days | P | P+A |
|---|---|---|---|---|---|
| kitimat | pcp | 8 | 153 | 6.421 | 6.443 |
| kitimat | pcp | 9 | 154 | 6.789 | 7.153 |
| kitimat | pcp | 10 | 159 | 7.529 | 7.253 |
| kitimat | pcp | 11 | 159 | 7.809 | 7.970 |
| kitimat | pcp | 12 | 159 | 8.012 | 8.309 |
| kitimat | pcp | 13 | 159 | 8.031 | 8.206 |
| kitimat | pcp | 14 | 159 | 8.071 | 8.588 |
| kitimat | tmax | 8 | 159 | 2.520 | 2.551 |
| kitimat | tmax | 9 | 159 | 2.847 | 2.906 |
| kitimat | tmax | 10 | 159 | 2.989 | 3.002 |
| kitimat | tmax | 11 | 159 | 3.024 | 3.012 |
| kitimat | tmax | 12 | 159 | 3.238 | 3.165 |
| kitimat | tmax | 13 | 159 | 3.332 | 3.369 |
| kitimat | tmax | 14 | 159 | 3.494 | 3.464 |
| kitimat | tmin | 8 | 159 | 1.590 | 1.626 |
| kitimat | tmin | 9 | 159 | 1.802 | 1.787 |
| kitimat | tmin | 10 | 159 | 1.903 | 1.865 |
| kitimat | tmin | 11 | 159 | 1.990 | 1.952 |
| kitimat | tmin | 12 | 159 | 2.079 | 1.989 |
| kitimat | tmin | 13 | 159 | 1.946 | 1.914 |
| kitimat | tmin | 14 | 159 | 2.086 | 2.025 |

## Not done

- Days 8 to 14 at Terrace A: no Single Runs at Terrace A's point are saved; the 9 pool models plus AI-GFS over the same 236 run days would cost about 2360 weighted calls, over this job's cap of 800.
- Days 8 to 14 for HGEFS: Single Runs serves it (checked: the 2 Apr 2026 run has 10 days), but its 236 Kitimat runs would cost about 236 more weighted calls, over the cap. Both sources already fail on leads 1 to 7, so neither gap can turn a fail into a pass.

## Open-Meteo calls

- 266 counted calls, 748.9 weighted (X-RateLimit-Cost headers, `data/cache/pool_add/usage.jsonl`): previous-runs-api 33 calls, 515.9, single-runs-api 233 calls, 233.0. Cap 800. At most 2 in flight, 0.5 s apart (`wxc.openmeteo`). Single Runs answered "model run is not available" for 4 AI-GFS runs (2 and 5 May, 1 and 11 Jun 2026); those answers carried no cost header.
- ECCC: 2 climate-daily requests (one per station), 2 s apart.
