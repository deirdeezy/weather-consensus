FAIL

## Registered warm-nose Rain switch (rule W), 14 December 2026

| Gate | Sample | Result | Mark |
| :-: | :-: | :-: | :-: |
| Wa | 2024-25 (pooled) | 8 rain corrections vs 31 snow losses (need >= 2x) | FAIL |
| Wb | 2024-25 (pooled) | 31/446 snow calls lost (6.95%, limit 3%) | FAIL |
| Wc | 2024-25 (pooled) | 8 corrected rain hours (need >= 10) | FAIL |
| Wa | 2025-26 (pooled) | 12 rain corrections vs 12 snow losses (need >= 2x) | FAIL |
| Wb | 2025-26 (pooled) | 12/182 snow calls lost (6.59%, limit 3%) | FAIL |
| Wc | 2025-26 (pooled) | 12 corrected rain hours (need >= 10) | PASS |
| Wd | Kitimat Forest Ave | 11/11 regression checks | PASS |

Pre-registered in `docs/ALGORITHM.md` (14 December 2026, before any result). All gates must pass in each winter (stations pooled) plus Wd on Kitimat. Wa requires corrected rain hours at least twice snow losses; Wb allows at most 3% of baseline truth-snow hours lost; Wc requires at least 10 corrected rain hours per winter; Wd checks the 11 Kitimat Forest Ave regression cases in live form.

**Archive caveat:** Model 925 hPa temperatures come from the Open-Meteo Historical Forecast API (stitched short-lead runs, close to what 'now' uses live). This is not an issue-time archive.

All 5 pre-registered airports reported usable `WEATHER_ENG_DESC` in both winters; no station was dropped.

## Open-Meteo documentation and API usage

Checked 14 December 2026 against `https://open-meteo.com/en/docs/historical-forecast-api` and `https://open-meteo.com/en/pricing`. Free tier (non-commercial): 600 calls/min, 5,000 calls/hour, 10,000 calls/day, 300,000 calls/month. Call weighting: 1 standard call covers up to 10 variables over up to 2 weeks (14 days) for 1 location; larger requests scale fractionally as `(variables / 10) * (days / 14)` (minimum 1.0 per call; e.g. 15 variables over 2 weeks = 1.5 calls, 4 weeks = 3.0 calls). Multi-model requests multiply by model count.

| Model | API model ID | Documented archive start (Historical Forecast API) |
| :-: | :-: | :-: |
| IFS | ecmwf_ifs | 2017-01-01 (IFS HRES) / 2024-02-03 (IFS 0.25); no temperature_925hPa served |
| AIFS | ecmwf_aifs025_single | 2025-02-20 |
| GFS | ncep_gfs_seamless | 2021-03-23 (GFS Pressure Variables) |
| GEM | cmc_gem_seamless | 2022-11-23 (Global/Regional); 2023-03-03 (HRDPS) |
| ICON | dwd_icon_seamless | 2022-11-24 |
| UK | ukmo_seamless | 2022-03-01 |
| JMA | jma_seamless | 2016-01-01 |
| CMA | cma_grapes_global | 2023-12-31 |
| MF | meteofrance_seamless | 2024-01-02 (ARPEGE World) |

Historical Forecast fetch logged 11 HTTP calls: 98.23 weighted calls from `X-RateLimit-Cost` headers (98.23 computed; limit 1500 weighted calls).

## Counts and exclusions

| Station | Climate ID | ECCC name | Lat | Lon | Elevation | Status |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| Abbotsford A | 1100031 | ABBOTSFORD A | 49.0253 | -122.3600 | 59.1 m [194 ft] | kept |
| Comox A | 1021830 | COMOX A | 49.7167 | -124.9000 | 25.6 m [84 ft] | kept |
| Victoria Int'l A | 1018621 | VICTORIA INTL A | 48.6472 | -123.4258 | 19.5 m [64 ft] | kept |
| Castlegar A | 1141456 | CASTLEGAR A | 49.2961 | -117.6325 | 495.6 m [1626 ft] | kept |
| Kamloops A | 1163781 | KAMLOOPS A | 50.7025 | -120.4486 | 345.3 m [1133 ft] | kept |

1 November to 31 March UTC in both winters. Absent hours, unknown descriptions (NA) and dry hours are excluded from phase scoring. Truth classes and unrounded hourly wet-bulb match `now_rain_switch.py`: snow, flurries or ice pellets without rain or drizzle count as snow; rain or drizzle without a snow term count as rain; mixed descriptions earn no correction. Airport rule W requires air >= 0.0 °C [32.0 °F], at least 5 deterministic models with finite `temperature_925hPa`, median >= +1.0 °C [33.8 °F], and at least two thirds strictly above 0.0 °C [32.0 °F].

| Winter | Sample | Hours | Absent | NA | Dry | Precipitation | True snow | True snow called Snow |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 2024-25 | Pooled | 18120 | 1744 | 9183 | 3872 | 3321 | 458 | 446 |
| 2024-25 | Abbotsford A | 3624 | 5 | 1831 | 1016 | 772 | 37 | 36 |
| 2024-25 | Comox A | 3624 | 1 | 2505 | 57 | 1061 | 56 | 56 |
| 2024-25 | Victoria Int'l A | 3624 | 2 | 1854 | 1049 | 719 | 38 | 38 |
| 2024-25 | Castlegar A | 3624 | 1733 | 797 | 630 | 464 | 171 | 164 |
| 2024-25 | Kamloops A | 3624 | 3 | 2196 | 1120 | 305 | 156 | 152 |
| 2025-26 | Pooled | 18120 | 1717 | 9020 | 4013 | 3370 | 186 | 182 |
| 2025-26 | Abbotsford A | 3624 | 1 | 1683 | 984 | 956 | 8 | 6 |
| 2025-26 | Comox A | 3624 | 0 | 2468 | 160 | 996 | 5 | 5 |
| 2025-26 | Victoria Int'l A | 3624 | 2 | 1746 | 1023 | 853 | 1 | 1 |
| 2025-26 | Castlegar A | 3624 | 1712 | 904 | 693 | 315 | 73 | 71 |
| 2025-26 | Kamloops A | 3624 | 2 | 2219 | 1153 | 250 | 99 | 99 |

| Winter | Sample | Precip missing Tw | Baseline Snow | Air >= 0 °C [32 °F] | Under 5 valid T925 | Median < +1.0 °C [33.8 °F] | Failed 2/3 > 0 °C [32 °F] | Switched |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 2024-25 | Pooled | 0 | 512 | 177 | 0 | 134 | 3 | 40 |
| 2024-25 | Abbotsford A | 0 | 39 | 5 | 0 | 5 | 0 | 0 |
| 2024-25 | Comox A | 0 | 70 | 16 | 0 | 16 | 0 | 0 |
| 2024-25 | Victoria Int'l A | 0 | 41 | 5 | 0 | 5 | 0 | 0 |
| 2024-25 | Castlegar A | 0 | 202 | 87 | 0 | 54 | 3 | 30 |
| 2024-25 | Kamloops A | 0 | 160 | 64 | 0 | 54 | 0 | 10 |
| 2025-26 | Pooled | 0 | 294 | 108 | 0 | 80 | 0 | 28 |
| 2025-26 | Abbotsford A | 0 | 11 | 6 | 0 | 6 | 0 | 0 |
| 2025-26 | Comox A | 0 | 55 | 15 | 0 | 15 | 0 | 0 |
| 2025-26 | Victoria Int'l A | 0 | 5 | 2 | 0 | 2 | 0 | 0 |
| 2025-26 | Castlegar A | 0 | 102 | 51 | 0 | 30 | 0 | 21 |
| 2025-26 | Kamloops A | 0 | 121 | 34 | 0 | 27 | 0 | 7 |

## Kitimat Forest Ave regression (Wd) and replay

Kitimat Forest Ave (1064324, 54.0564 N, 128.6041 W, 106 m [348 ft]), archived on `origin/data` at `1df0ba94c025ac38305ed3cc1bee6e6294e0907c` (28 November 05:10 to 14 December 17:11 UTC). 901 issues, 84 repeats removed, 817 first observations (574 dry, 201 other falling phase, 42 falling with baseline Snow; 30 older wet-bulbs recomputed using the shipped minute fallback).

| Observed UTC | Fcst hr | Air °C [°F] | Bucket 1h mm [in] | Depth Δ cm [in] | T925 > 0 | T925 med °C [°F] | Expected | Got | Mark |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 12T22:55 | 23:00 | 0.6 [33.1] | 0.4 [0.016] | ? | 0/8 | -2.05 [28.31] | snow | snow | PASS |
| 12T23:16 | 23:00 | 0.2 [32.4] | 1 [0.039] | ? | 0/8 | -2.05 [28.31] | snow | snow | PASS |
| 12T23:22 | 23:00 | 0.2 [32.4] | 1 [0.039] | ? | 0/8 | -2.05 [28.31] | snow | snow | PASS |
| 12T23:55 | 00:00 | 0.1 [32.2] | 1 [0.039] | ? | 2/8 | -1.75 [28.85] | snow | snow | PASS |
| 14T04:13 | 04:00 | 0.0 [32.0] | 0 [0.000] | 3 [1.181] | 1/8 | -1.10 [30.02] | snow | snow | PASS |
| 14T04:54 | 05:00 | 0.0 [32.0] | 0 [0.000] | 3 [1.181] | 2/8 | -1.05 [30.11] | snow | snow | PASS |
| 14T06:18 | 06:00 | 0.0 [32.0] | 0 [0.000] | 1 [0.394] | 2/8 | -0.90 [30.38] | snow | snow | PASS |
| 14T06:54 | 07:00 | 0.0 [32.0] | 0 [0.000] | 1 [0.394] | 3/8 | -0.80 [30.56] | snow | snow | PASS |
| 14T07:53 | 08:00 | 0.0 [32.0] | 0 [0.000] | 1 [0.394] | 3/8 | -0.70 [30.74] | snow | snow | PASS |
| 14T15:09 | 15:00 | 0.1 [32.2] | 1.2 [0.047] | 0 [0.000] | 8/8 | 2.90 [37.22] | rain | rain | PASS |
| 14T15:58 | 16:00 | 0.2 [32.4] | 1.2 [0.047] | 0 [0.000] | 8/8 | 2.55 [36.59] | rain | rain | PASS |

Sanity check (report only): stale 14T15:55 republication of 14T15:09 stayed `snow` (blocked by the 20-minute air freshness gate).

All Kitimat switches in the archive (report only): 8 observations (0 with a >= 1 cm [0.4 in] snow-depth rise in the observation hour or next hour).

| Observed | Issued | Air °C [°F] | Bucket 1h mm [in] | Depth Δ cm [in] | T925 > 0 | T925 med °C [°F] | Depth sequence cm [in] |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 09T20:12 | 20:13:06 | 0.5 [32.9] | 4.4 [0.173] | ? | 7/8 | 1.65 [34.97] | ? -> 0 [0.000] -> 0 [0.000] |
| 14T12:55 | 12:56:19 | 0.1 [32.2] | 2.2 [0.087] | 0 [0.000] | 7/8 | 1.70 [35.06] | 8 [3.150] -> 8 [3.150] -> 8 [3.150] |
| 14T13:13 | 13:14:12 | 0.0 [32.0] | 2.2 [0.087] | 0 [0.000] | 7/8 | 1.70 [35.06] | 8 [3.150] -> 8 [3.150] -> 8 [3.150] |
| 14T13:53 | 13:56:51 | 0.0 [32.0] | 2.2 [0.087] | 0 [0.000] | 8/8 | 2.20 [35.96] | 8 [3.150] -> 8 [3.150] -> 8 [3.150] |
| 14T14:10 | 14:11:40 | 0.0 [32.0] | 2.4 [0.094] | 0 [0.000] | 8/8 | 2.20 [35.96] | 8 [3.150] -> 8 [3.150] -> 8 [3.150] |
| 14T14:55 | 14:56:27 | 0.1 [32.2] | 2.4 [0.094] | 0 [0.000] | 8/8 | 2.90 [37.22] | 8 [3.150] -> 8 [3.150] -> 8 [3.150] |
| 14T15:09 | 15:10:59 | 0.1 [32.2] | 1.2 [0.047] | 0 [0.000] | 8/8 | 2.90 [37.22] | 8 [3.150] -> 8 [3.150] -> 7 [2.756] |
| 14T15:58 | 15:59:02 | 0.2 [32.4] | 1.2 [0.047] | 0 [0.000] | 8/8 | 2.55 [36.59] | 8 [3.150] -> 8 [3.150] -> 7 [2.756] |

## Each station alone, report only

Report only; the pass rule uses the kept stations pooled per winter.

| Winter | Station | Wa (rain vs snow loss) | Wb (snow calls lost) | Wc (corrected rain) | Mixed switched |
| :-: | :-: | :-: | :-: | :-: | :-: |
| 2024-25 | Abbotsford A | 0 rain vs 0 snow (PASS) | 0/36 (0.00%, PASS) | 0 (FAIL) | 0 |
| 2024-25 | Comox A | 0 rain vs 0 snow (PASS) | 0/56 (0.00%, PASS) | 0 (FAIL) | 0 |
| 2024-25 | Victoria Int'l A | 0 rain vs 0 snow (PASS) | 0/38 (0.00%, PASS) | 0 (FAIL) | 0 |
| 2024-25 | Castlegar A | 7 rain vs 23 snow (FAIL) | 23/164 (14.02%, FAIL) | 7 (FAIL) | 0 |
| 2024-25 | Kamloops A | 1 rain vs 8 snow (FAIL) | 8/152 (5.26%, FAIL) | 1 (FAIL) | 1 |
| 2025-26 | Abbotsford A | 0 rain vs 0 snow (PASS) | 0/6 (0.00%, PASS) | 0 (FAIL) | 0 |
| 2025-26 | Comox A | 0 rain vs 0 snow (PASS) | 0/5 (0.00%, PASS) | 0 (FAIL) | 0 |
| 2025-26 | Victoria Int'l A | 0 rain vs 0 snow (PASS) | 0/1 (0.00%, PASS) | 0 (FAIL) | 0 |
| 2025-26 | Castlegar A | 10 rain vs 9 snow (FAIL) | 9/71 (12.68%, FAIL) | 10 (PASS) | 2 |
| 2025-26 | Kamloops A | 2 rain vs 3 snow (FAIL) | 3/99 (3.03%, FAIL) | 2 (FAIL) | 2 |

## Freezing precipitation, ice pellets and mixed hours, report only

Freezing Rain, Freezing Drizzle and Ice Pellets counts include multi-term descriptions.

| Winter | Sample | Term | Hours | Baseline Snow | Switched to Rain |
| :-: | :-: | :-: | :-: | :-: | :-: |
| 2024-25 | Pooled | Freezing Rain | 5 | 5 | 0 |
| 2024-25 | Pooled | Freezing Drizzle | 1 | 1 | 0 |
| 2024-25 | Pooled | Ice Pellets | 0 | 0 | 0 |
| 2024-25 | Abbotsford A | Freezing Rain | 0 | 0 | 0 |
| 2024-25 | Abbotsford A | Freezing Drizzle | 0 | 0 | 0 |
| 2024-25 | Abbotsford A | Ice Pellets | 0 | 0 | 0 |
| 2024-25 | Comox A | Freezing Rain | 0 | 0 | 0 |
| 2024-25 | Comox A | Freezing Drizzle | 0 | 0 | 0 |
| 2024-25 | Comox A | Ice Pellets | 0 | 0 | 0 |
| 2024-25 | Victoria Int'l A | Freezing Rain | 0 | 0 | 0 |
| 2024-25 | Victoria Int'l A | Freezing Drizzle | 0 | 0 | 0 |
| 2024-25 | Victoria Int'l A | Ice Pellets | 0 | 0 | 0 |
| 2024-25 | Castlegar A | Freezing Rain | 5 | 5 | 0 |
| 2024-25 | Castlegar A | Freezing Drizzle | 1 | 1 | 0 |
| 2024-25 | Castlegar A | Ice Pellets | 0 | 0 | 0 |
| 2024-25 | Kamloops A | Freezing Rain | 0 | 0 | 0 |
| 2024-25 | Kamloops A | Freezing Drizzle | 0 | 0 | 0 |
| 2024-25 | Kamloops A | Ice Pellets | 0 | 0 | 0 |
| 2025-26 | Pooled | Freezing Rain | 0 | 0 | 0 |
| 2025-26 | Pooled | Freezing Drizzle | 1 | 1 | 0 |
| 2025-26 | Pooled | Ice Pellets | 0 | 0 | 0 |
| 2025-26 | Abbotsford A | Freezing Rain | 0 | 0 | 0 |
| 2025-26 | Abbotsford A | Freezing Drizzle | 0 | 0 | 0 |
| 2025-26 | Abbotsford A | Ice Pellets | 0 | 0 | 0 |
| 2025-26 | Comox A | Freezing Rain | 0 | 0 | 0 |
| 2025-26 | Comox A | Freezing Drizzle | 0 | 0 | 0 |
| 2025-26 | Comox A | Ice Pellets | 0 | 0 | 0 |
| 2025-26 | Victoria Int'l A | Freezing Rain | 0 | 0 | 0 |
| 2025-26 | Victoria Int'l A | Freezing Drizzle | 0 | 0 | 0 |
| 2025-26 | Victoria Int'l A | Ice Pellets | 0 | 0 | 0 |
| 2025-26 | Castlegar A | Freezing Rain | 0 | 0 | 0 |
| 2025-26 | Castlegar A | Freezing Drizzle | 0 | 0 | 0 |
| 2025-26 | Castlegar A | Ice Pellets | 0 | 0 | 0 |
| 2025-26 | Kamloops A | Freezing Rain | 0 | 0 | 0 |
| 2025-26 | Kamloops A | Freezing Drizzle | 1 | 1 | 0 |
| 2025-26 | Kamloops A | Ice Pellets | 0 | 0 | 0 |

Mixed hours: ECCC description names both a liquid word (rain/drizzle) and a snow/pellet word.

| Winter | Sample | Mixed hours | Baseline Snow | Switched to Rain |
| :-: | :-: | :-: | :-: | :-: |
| 2024-25 | Pooled | 34 | 8 | 1 |
| 2024-25 | Abbotsford A | 5 | 1 | 0 |
| 2024-25 | Comox A | 8 | 3 | 0 |
| 2024-25 | Victoria Int'l A | 1 | 1 | 0 |
| 2024-25 | Castlegar A | 14 | 1 | 0 |
| 2024-25 | Kamloops A | 6 | 2 | 1 |
| 2025-26 | Pooled | 41 | 18 | 4 |
| 2025-26 | Abbotsford A | 1 | 1 | 0 |
| 2025-26 | Comox A | 11 | 7 | 0 |
| 2025-26 | Victoria Int'l A | 1 | 1 | 0 |
| 2025-26 | Castlegar A | 18 | 4 | 2 |
| 2025-26 | Kamloops A | 10 | 5 | 2 |

## Models lacking 925 hPa data, report only

Open-Meteo Historical Forecast `temperature_925hPa` missing hours across all 3,624 UTC hours per winter.

| Winter | Station | Model | Missing hours | Valid hours | First valid UTC | Missing span (UTC) |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 2024-25 | Abbotsford A | IFS | 3624 | 0 | none | all (2024-11-01 00:00 to 2025-03-31 23:00) |
| 2024-25 | Abbotsford A | AIFS | 2592 | 1032 | 2025-02-17 00:00 | 2024-11-01 00:00 to 2025-02-16 23:00 |
| 2024-25 | Abbotsford A | GFS | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Abbotsford A | GEM | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Abbotsford A | ICON | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Abbotsford A | UK | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Abbotsford A | JMA | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Abbotsford A | CMA | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Abbotsford A | MF | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Comox A | IFS | 3624 | 0 | none | all (2024-11-01 00:00 to 2025-03-31 23:00) |
| 2024-25 | Comox A | AIFS | 2592 | 1032 | 2025-02-17 00:00 | 2024-11-01 00:00 to 2025-02-16 23:00 |
| 2024-25 | Comox A | GFS | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Comox A | GEM | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Comox A | ICON | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Comox A | UK | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Comox A | JMA | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Comox A | CMA | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Comox A | MF | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Victoria Int'l A | IFS | 3624 | 0 | none | all (2024-11-01 00:00 to 2025-03-31 23:00) |
| 2024-25 | Victoria Int'l A | AIFS | 2592 | 1032 | 2025-02-17 00:00 | 2024-11-01 00:00 to 2025-02-16 23:00 |
| 2024-25 | Victoria Int'l A | GFS | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Victoria Int'l A | GEM | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Victoria Int'l A | ICON | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Victoria Int'l A | UK | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Victoria Int'l A | JMA | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Victoria Int'l A | CMA | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Victoria Int'l A | MF | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Castlegar A | IFS | 3624 | 0 | none | all (2024-11-01 00:00 to 2025-03-31 23:00) |
| 2024-25 | Castlegar A | AIFS | 2592 | 1032 | 2025-02-17 00:00 | 2024-11-01 00:00 to 2025-02-16 23:00 |
| 2024-25 | Castlegar A | GFS | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Castlegar A | GEM | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Castlegar A | ICON | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Castlegar A | UK | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Castlegar A | JMA | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Castlegar A | CMA | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Castlegar A | MF | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Kamloops A | IFS | 3624 | 0 | none | all (2024-11-01 00:00 to 2025-03-31 23:00) |
| 2024-25 | Kamloops A | AIFS | 2592 | 1032 | 2025-02-17 00:00 | 2024-11-01 00:00 to 2025-02-16 23:00 |
| 2024-25 | Kamloops A | GFS | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Kamloops A | GEM | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Kamloops A | ICON | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Kamloops A | UK | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Kamloops A | JMA | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Kamloops A | CMA | 0 | 3624 | 2024-11-01 00:00 | none |
| 2024-25 | Kamloops A | MF | 0 | 3624 | 2024-11-01 00:00 | none |
| 2025-26 | Abbotsford A | IFS | 3624 | 0 | none | all (2025-11-01 00:00 to 2026-03-31 23:00) |
| 2025-26 | Abbotsford A | AIFS | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Abbotsford A | GFS | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Abbotsford A | GEM | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Abbotsford A | ICON | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Abbotsford A | UK | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Abbotsford A | JMA | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Abbotsford A | CMA | 18 | 3606 | 2025-11-01 00:00 | 6 spans (2026-01-25 15:00 to 2026-01-31 23:00) |
| 2025-26 | Abbotsford A | MF | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Comox A | IFS | 3624 | 0 | none | all (2025-11-01 00:00 to 2026-03-31 23:00) |
| 2025-26 | Comox A | AIFS | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Comox A | GFS | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Comox A | GEM | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Comox A | ICON | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Comox A | UK | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Comox A | JMA | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Comox A | CMA | 18 | 3606 | 2025-11-01 00:00 | 6 spans (2026-01-25 15:00 to 2026-01-31 23:00) |
| 2025-26 | Comox A | MF | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Victoria Int'l A | IFS | 3624 | 0 | none | all (2025-11-01 00:00 to 2026-03-31 23:00) |
| 2025-26 | Victoria Int'l A | AIFS | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Victoria Int'l A | GFS | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Victoria Int'l A | GEM | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Victoria Int'l A | ICON | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Victoria Int'l A | UK | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Victoria Int'l A | JMA | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Victoria Int'l A | CMA | 18 | 3606 | 2025-11-01 00:00 | 6 spans (2026-01-25 15:00 to 2026-01-31 23:00) |
| 2025-26 | Victoria Int'l A | MF | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Castlegar A | IFS | 3624 | 0 | none | all (2025-11-01 00:00 to 2026-03-31 23:00) |
| 2025-26 | Castlegar A | AIFS | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Castlegar A | GFS | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Castlegar A | GEM | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Castlegar A | ICON | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Castlegar A | UK | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Castlegar A | JMA | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Castlegar A | CMA | 18 | 3606 | 2025-11-01 00:00 | 6 spans (2026-01-25 15:00 to 2026-01-31 23:00) |
| 2025-26 | Castlegar A | MF | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Kamloops A | IFS | 3624 | 0 | none | all (2025-11-01 00:00 to 2026-03-31 23:00) |
| 2025-26 | Kamloops A | AIFS | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Kamloops A | GFS | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Kamloops A | GEM | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Kamloops A | ICON | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Kamloops A | UK | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Kamloops A | JMA | 0 | 3624 | 2025-11-01 00:00 | none |
| 2025-26 | Kamloops A | CMA | 18 | 3606 | 2025-11-01 00:00 | 6 spans (2026-01-25 15:00 to 2026-01-31 23:00) |
| 2025-26 | Kamloops A | MF | 0 | 3624 | 2025-11-01 00:00 | none |

## Reproduction

Run `uv run python backend/scripts/now_rain_warm.py --test all --fetch` then `uv run python backend/scripts/now_rain_warm.py --test all` (or `--test unseen` / `--test kitimat`). [Registration](../../ALGORITHM.md). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. Weather data by Open-Meteo.com (CC BY 4.0).
