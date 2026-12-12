# Snow depth from each model's own snowfall: results

Pre-registered 12 Dec 2026 in `docs/ALGORITHM.md` (commit 6c5d0cda), before any result; truth set amended by the lead (b3434b13) to stations on ECCC's 06 to 06 UTC day before any station other than Terrace A and Kitimat was scored. Written by `backend/scripts/snow_depth.py`; every number below is that script's output.

Stations: 78 BC stations report TOTAL_SNOW on 80% or more of the 302 winter days; 12 of them have an ECCC climate-hourly reading for 80% or more of the winter hours in both winters (amendment) and form the truth set (`stations.csv`, columns `hourly_readings_*` and `kept`).

## Verdict: FAIL (keep S0)

- Primary: S1 minus S0 mean absolute error 0.30 cm (0.12 in), 95% week-block interval 0.17 to 0.42 cm (2727 scored days, 12 stations, leads 1 to 5). Interval entirely below 0: no.
- Big misses (5 cm or more): S0 9.1%, S1 11.4%. S1 not higher: no.
- No station worse by more than 0.5 cm in either winter: no (largest S1 minus S0: 1.85 cm, ABBOTSFORD A 2025-26).
- Truth snow days (1 cm or more): 1920; shown as snow (1 cm or more): S0 59.6%, S1 51.0%, S2 55.7%.

| Method | Mean abs. error, cm (in) | Bias, cm | Big misses (5 cm+) | Truth snow days shown as snow |
|---|---|---|---|---|
| S0 | 2.15 (0.84) | -1.02 | 9.1% | 59.6% |
| S1 | 2.44 (0.96) | -1.32 | 11.4% | 51.0% |
| S2 | 2.13 (0.84) | -1.32 | 9.2% | 55.7% |

Reference only: S2 minus S0 -0.02 cm, 95% week-block interval -0.08 to 0.04 cm.
S2's mean absolute error is the lowest of the three, but its interval against S0 includes 0: not clearly better than the shipped depth. Per the amendment S2 is never shipped from this test.

### By winter (all kept stations)

| Winter | Days | S0 | S1 | S2 | S1 minus S0 | Big misses S0 / S1 |
|---|---|---|---|---|---|---|
| 2024-25 | 1334 | 2.08 | 2.46 | 2.11 | 0.38 | 8.5% / 10.9% |
| 2025-26 | 1393 | 2.21 | 2.42 | 2.15 | 0.22 | 9.7% / 11.9% |

### By lead

| Lead | Days | S0 | S1 | S2 |
|---|---|---|---|---|
| 1 | 507 | 1.85 | 2.29 | 1.91 |
| 2 | 539 | 1.89 | 2.31 | 1.94 |
| 3 | 504 | 2.33 | 2.46 | 2.33 |
| 4 | 615 | 2.08 | 2.52 | 2.01 |
| 5 | 562 | 2.56 | 2.61 | 2.46 |

### By station and winter (mean absolute error, cm; `per_station.csv`)

| Station | Winter | Days | S0 | S1 | S2 | S1 minus S0 |
|---|---|---|---|---|---|---|
| VICTORIA INTL A (1018621) | 2024-25 | 35 | 1.57 | 2.50 | 1.79 | 0.93 (over 0.5) |
| VICTORIA INTL A (1018621) | 2025-26 | 4 | 0.32 | 1.14 | 0.16 | 0.83 (over 0.5) |
| COMOX A (1021830) | 2024-25 | 67 | 0.89 | 2.73 | 0.89 | 1.84 (over 0.5) |
| COMOX A (1021830) | 2025-26 | 8 | 2.25 | 2.33 | 2.25 | 0.08 |
| PORT HARDY A (1026271) | 2024-25 | 44 | 2.28 | 3.63 | 2.37 | 1.36 (over 0.5) |
| PORT HARDY A (1026271) | 2025-26 | 51 | 2.27 | 3.09 | 2.34 | 0.82 (over 0.5) |
| TERRACE A (1068134) | 2024-25 | 168 | 2.05 | 2.39 | 2.02 | 0.34 |
| TERRACE A (1068134) | 2025-26 | 287 | 2.58 | 2.74 | 2.37 | 0.16 |
| WILLIAMS LAKE A (1098941) | 2024-25 | 178 | 2.34 | 2.32 | 2.50 | -0.02 |
| WILLIAMS LAKE A (1098941) | 2025-26 | 193 | 2.09 | 1.93 | 1.95 | -0.15 |
| ABBOTSFORD A (1100031) | 2024-25 | 63 | 2.20 | 3.95 | 2.28 | 1.75 (over 0.5) |
| ABBOTSFORD A (1100031) | 2025-26 | 39 | 0.09 | 1.94 | 0.05 | 1.85 (over 0.5) |
| VANCOUVER INTL A (1108395) | 2024-25 | 64 | 1.12 | 2.69 | 1.19 | 1.57 (over 0.5) |
| VANCOUVER INTL A (1108395) | 2025-26 | 17 | 0.00 | 1.40 | 0.00 | 1.40 (over 0.5) |
| PENTICTON A (1126146) | 2024-25 | 55 | 2.64 | 2.76 | 2.72 | 0.13 |
| PENTICTON A (1126146) | 2025-26 | 29 | 3.21 | 3.22 | 3.22 | 0.01 |
| CRANBROOK A (1152105) | 2024-25 | 134 | 2.54 | 2.65 | 2.66 | 0.11 |
| CRANBROOK A (1152105) | 2025-26 | 113 | 2.59 | 2.51 | 2.69 | -0.08 |
| KAMLOOPS A (1163781) | 2024-25 | 72 | 2.10 | 1.94 | 2.03 | -0.16 |
| KAMLOOPS A (1163781) | 2025-26 | 43 | 3.72 | 3.51 | 3.76 | -0.21 |
| FORT ST. JOHN A (1183001) | 2024-25 | 228 | 2.56 | 2.62 | 2.47 | 0.06 |
| FORT ST. JOHN A (1183001) | 2025-26 | 312 | 2.10 | 2.46 | 2.09 | 0.36 |
| FORT NELSON A (1192946) | 2024-25 | 226 | 1.64 | 1.64 | 1.64 | -0.00 |
| FORT NELSON A (1192946) | 2025-26 | 297 | 1.99 | 2.15 | 1.98 | 0.16 |

Day words on all 18120 forecast days: dry 9579, rain 6663, snow 1214, mixed 664.

## Report only: day 3 to 5 precipitation misses of 10 mm or more (all 12 kept stations)

Wet days (station 1 mm or more), shipped amount (`precip_mm`) against ECCC TOTAL_PRECIPITATION.

| Winter | Lead | Wet days | Miss 10 mm+ | Under by 10+ | Over by 10+ |
|---|---|---|---|---|---|
| 2024-25 | 3 | 605 | 11.1% | 2.6% | 8.4% |
| 2024-25 | 4 | 605 | 13.1% | 4.6% | 8.4% |
| 2024-25 | 5 | 605 | 13.4% | 7.3% | 6.1% |
| 2025-26 | 3 | 716 | 9.6% | 2.9% | 6.7% |
| 2025-26 | 4 | 716 | 12.2% | 3.8% | 8.4% |
| 2025-26 | 5 | 716 | 12.8% | 6.0% | 6.8% |
| 2024-25 | 3-5 | 1815 | 12.5% | 4.8% | 7.7% |
| 2025-26 | 3-5 | 2148 | 11.5% | 4.2% | 7.3% |

Mean error (forecast minus station, mm) by amount, leads 3 to 5. Binned by station amount, small days look over and big days under even without a habit (the bins select on the truth); binned by forecast amount is the fairer read of a habit the forecast could correct.

| Binned by | Amount, mm | 2024-25 days | 2024-25 mean | 2024-25 median | 2025-26 days | 2025-26 mean | 2025-26 median |
|---|---|---|---|---|---|---|---|
| truth | 1-5 | 954 | 1.8 | 0.4 | 1038 | 1.7 | 0.7 |
| truth | 5-10 | 411 | 2.1 | 1.0 | 564 | 1.8 | 0.2 |
| truth | 10-20 | 330 | -0.8 | -1.8 | 372 | 0.6 | -0.3 |
| truth | 20-40 | 111 | -7.4 | -7.5 | 144 | -5.4 | -6.2 |
| truth | 40+ | 9 | -27.0 | -27.0 | 30 | -19.6 | -16.1 |
| forecast | 1-5 | 634 | -1.4 | -0.5 | 791 | -1.3 | -0.6 |
| forecast | 5-10 | 398 | 0.3 | 1.9 | 533 | 0.3 | 1.4 |
| forecast | 10-20 | 398 | 3.1 | 4.8 | 428 | 2.7 | 4.2 |
| forecast | 20-40 | 161 | 8.2 | 9.7 | 223 | 6.4 | 8.2 |
| forecast | 40+ | 3 | 20.9 | 26.5 | 17 | 9.6 | 8.5 |

## Note, report only: Meteo-France's snowfall

Each model's archived day 1 snowfall and precipitation, summed over the winter days at the 12 kept stations (a model counts only on days it has data):

| Model | Snowfall, cm | Precipitation, mm |
|---|---|---|
| ecmwf_ifs | 1,063 | 8,460 |
| ecmwf_aifs025_single | 0 | 12,625 |
| gfs_seamless | 655 | 12,040 |
| gem_seamless | 1,305 | 12,239 |
| icon_seamless | 942 | 12,414 |
| ukmo_seamless | 1,733 | 11,543 |
| jma_seamless | 1,134 | 16,481 |
| cma_grapes_global | 375 | 15,372 |
| meteofrance_seamless | 642 | 13,298 |

Same scored days, Meteo-France left out of every step (weights, chance, share, snowfall):

| | Mean abs. error, cm | Bias, cm | Mean depth, cm | Big misses |
|---|---|---|---|---|
| S0 with Meteo-France | 2.15 | -1.02 | 1.86 | 9.1% |
| S0 without Meteo-France | 2.15 | -0.95 | 1.93 | 9.2% |
| S1 with Meteo-France | 2.44 | -1.32 | 1.55 | 11.4% |
| S1 without Meteo-France | 2.46 | -1.28 | 1.60 | 11.3% |

S1 minus S0: 0.30 cm with, 0.31 cm without. The shipped day word changes on 5.8% of the 2727 days.

## Report only: Kitimat (Kitimat Forest Ave 1064324, lead request 12 Dec 2026)

Not in the primary measure or the pass rule. Forest Ave reports no TOTAL_SNOW, and no other Kitimat ECCC station reported it in either winter: every station named Kitimat is in `stations.csv` at 0% (Kitimat Townsite's daily record ends 31 Aug 2022, Kitimat Hatchery's 17 Jul 2024). Forecasts are for the Kitimat place point the app uses. Truth (a) is the day's rise in snow on the ground (rises only). Settling, melt and rain on snow make this an undercount of new snow, most of all near 0 °C (32 °F). Truth (b) is the station's precipitation on days the snow on the ground rose 1 cm or more, at 1 mm = 1 cm.

### Rise counted from the next morning's reading (correlation of rise with station precipitation 0.20)

(a) against the rise, 289 scored days:

| Method | Mean abs. error, cm (in) | Bias, cm | Big misses (5 cm+) | Truth snow days shown as snow |
|---|---|---|---|---|
| S0 | 5.00 (1.97) | -2.79 | 31.1% | 46.3% |
| S1 | 5.14 (2.02) | -2.99 | 23.5% | 61.1% |
| S2 | 5.01 (1.97) | -3.38 | 29.4% | 45.7% |

- 2024-25: 104 days; mean abs. error S0 4.25, S1 3.88, S2 3.97 cm.
- 2025-26: 185 days; mean abs. error S0 5.42, S1 5.84, S2 5.60 cm.

(b) 175 days with a rise of 1 cm or more: station water 8.5 mm and rise 8.9 cm on average.

| Method | Mean forecast, cm | Mean abs. error vs water, cm | Bias vs water, cm |
|---|---|---|---|
| S0 | 3.04 | 6.60 | -5.46 |
| S1 | 2.39 | 6.48 | -6.11 |
| S2 | 2.37 | 7.06 | -6.12 |

### Rise counted from the same day's reading (correlation of rise with station precipitation 0.31)

(a) against the rise, 270 scored days:

| Method | Mean abs. error, cm (in) | Bias, cm | Big misses (5 cm+) | Truth snow days shown as snow |
|---|---|---|---|---|
| S0 | 5.93 (2.34) | -3.70 | 31.1% | 37.1% |
| S1 | 5.50 (2.17) | -3.66 | 25.6% | 54.3% |
| S2 | 6.02 (2.37) | -4.17 | 29.6% | 33.1% |

- 2024-25: 98 days; mean abs. error S0 3.92, S1 3.87, S2 4.00 cm.
- 2025-26: 172 days; mean abs. error S0 7.08, S1 6.43, S2 7.17 cm.

(b) 175 days with a rise of 1 cm or more: station water 11.7 mm and rise 8.9 cm on average.

| Method | Mean forecast, cm | Mean abs. error vs water, cm | Bias vs water, cm |
|---|---|---|---|
| S0 | 1.74 | 10.79 | -9.94 |
| S1 | 1.98 | 10.05 | -9.71 |
| S2 | 1.16 | 11.11 | -10.52 |

## Report only: the 16 Dec 2026 Kitimat case

- Kitimat case: forecasts issued 2026-12-12 for 2026-12-16 (lead 4).
- No station truth for 2026-12-16 yet (ECCC climate-daily posts the day after): not scored.

## Climate day check

Ours: 06 UTC to 06 UTC (`backend/wxc/daily.py` `CLIMATE_DAY_OFFSET_H = -6`). ECCC's glossary (https://climate.weather.gc.ca/glossary_e.html, page modified 2026-11-30, read 11 Dec 2026): the climatological day runs from the 0601 UTC observation to the 0600 UTC observation; for 24-hour stations total precipitation ends at 0600Z the next day. Matches ours. For sites with two observations a day, a day's snowfall is that afternoon's reading plus the next morning's (morning to morning local, several hours after 06 UTC); for once-a-day sites the calendar day applies. So the day matches at stations that observe around the clock and is offset by several hours at the others. The amendment keeps the 12 stations with a climate-hourly reading for 80% or more of the winter hours in both winters.

## Inputs and counts

- ECCC requests this run (new, not cached): 0. Cached under `data/cache/snow_depth/eccc/`.
- Station screen: 10 sample days (the 15th of each winter month); a station reporting TOTAL_SNOW on 5 or more was checked on every day. 101 stations checked, 78 qualify, 12 kept by the amendment (`stations.csv`). Climate-hourly: one count request per qualifying station and winter, the full hours only where the count could reach 80% (cached under `data/cache/snow_depth/eccc/hourly/`).
- Open-Meteo Previous Runs (https://open-meteo.com/en/docs/previous-runs-api): archived runs only, `_previous_dayN` = the run made N days before. Snowfall archive gaps seen: ECMWF AIFS has no snowfall; NOAA GFS has no snowfall in winter 2024-25; ECMWF IFS starts 1 Oct 2025; Meteo-France has days 1 to 3 only.
- S1 where a model has precipitation but no snowfall: that model is left out and the precipitation weights of the others are renormalised (as the shipped amount does for a missing model).
- S2 with no consensus temperature: 10 to 1 (S0's ratio).
