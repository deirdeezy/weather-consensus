# Snow depth from each model's own snowfall: results

Pre-registered 12 Dec 2026 in `docs/ALGORITHM.md` (commit 6c5d0cda), before any result. Written by `backend/scripts/snow_depth.py`; every number below is that script's output.

## Status: not run as registered (inputs missing)

- 78 BC stations meet the 80% rule (TOTAL_SNOW on 80% or more of the 302 winter days); 1 have their archived model runs cached, 77 do not.
- Fetching the rest costs about 28,726 weighted Open-Meteo calls (373.1 a station: 17 Previous Runs calls of precipitation, snowfall and temperature, leads 1 to 5, 28 Aug to 1 Apr of each winter; 248.7 a station without temperature, which S2 and the shipped no-snowfall fallback need). The brief's cap is 2,000.
- 24 of the 78 keep a 24-hour day (hourly data or staffed aviation stations); the others are mostly volunteer sites whose day is morning to morning (climate day check below).
- No verdict. The lead chooses how to proceed (options in the hand-off report).

## Terrace A only (1068134): pipeline check, NOT the pre-registered test

One station of the registered set. No pass or fail is drawn from it.

- S1 minus S0: 0.23 cm, 95% week-block interval -0.10 to 0.61, 455 scored days.

| Method | Mean abs. error, cm (in) | Bias, cm | Big misses (5 cm+) | Truth snow days shown as snow |
|---|---|---|---|---|
| S0 | 2.38 (0.94) | -0.25 | 9.7% | 66.9% |
| S1 | 2.61 (1.03) | -0.81 | 10.3% | 67.2% |
| S2 | 2.24 (0.88) | -1.16 | 7.3% | 59.7% |

| Winter | Days | S0 | S1 | S2 | S1 minus S0 |
|---|---|---|---|---|---|
| 2024-25 | 168 | 2.05 | 2.39 | 2.02 | 0.34 |
| 2025-26 | 287 | 2.58 | 2.74 | 2.37 | 0.16 |

| Lead | Days | S0 | S1 | S2 |
|---|---|---|---|---|
| 1 | 82 | 2.00 | 2.50 | 2.09 |
| 2 | 82 | 2.04 | 2.63 | 2.21 |
| 3 | 90 | 2.34 | 2.65 | 2.36 |
| 4 | 98 | 2.41 | 2.57 | 2.05 |
| 5 | 103 | 2.97 | 2.69 | 2.47 |

Day words on all 1510 Terrace A forecast days: rain 650, dry 504, mixed 229, snow 127.

## Report only: day 3 to 5 precipitation misses of 10 mm or more (Terrace A only)

Wet days (station 1 mm or more), shipped amount (`precip_mm`) against ECCC TOTAL_PRECIPITATION.

| Winter | Lead | Wet days | Miss 10 mm+ | Under by 10+ | Over by 10+ |
|---|---|---|---|---|---|
| 2024-25 | 3 | 63 | 17.5% | 3.2% | 14.3% |
| 2024-25 | 4 | 63 | 14.3% | 3.2% | 11.1% |
| 2024-25 | 5 | 63 | 15.9% | 6.3% | 9.5% |
| 2025-26 | 3 | 84 | 11.9% | 3.6% | 8.3% |
| 2025-26 | 4 | 84 | 19.0% | 6.0% | 13.1% |
| 2025-26 | 5 | 84 | 16.7% | 8.3% | 8.3% |
| 2024-25 | 3-5 | 189 | 15.9% | 4.2% | 11.6% |
| 2025-26 | 3-5 | 252 | 15.9% | 6.0% | 9.9% |

Mean error (forecast minus station, mm) by amount, leads 3 to 5. Binned by station amount, small days look over and big days under even without a habit (the bins select on the truth); binned by forecast amount is the fairer read of a habit the forecast could correct.

| Binned by | Amount, mm | 2024-25 days | 2024-25 mean | 2024-25 median | 2025-26 days | 2025-26 mean | 2025-26 median |
|---|---|---|---|---|---|---|---|
| truth | 1-5 | 126 | 3.4 | 2.1 | 114 | 2.8 | 1.8 |
| truth | 5-10 | 27 | 5.2 | 6.6 | 69 | 4.3 | 3.2 |
| truth | 10-20 | 27 | -0.2 | 0.7 | 33 | 0.8 | -0.8 |
| truth | 20-40 | 9 | -13.4 | -13.2 | 24 | -2.2 | -4.3 |
| truth | 40+ | 0 | n/a | n/a | 12 | -15.0 | -15.2 |
| forecast | 1-5 | 68 | -0.5 | 0.2 | 66 | -0.6 | -0.3 |
| forecast | 5-10 | 52 | 2.5 | 3.7 | 74 | 1.5 | 2.1 |
| forecast | 10-20 | 47 | 4.9 | 7.9 | 64 | 3.7 | 4.4 |
| forecast | 20-40 | 14 | 9.1 | 11.2 | 37 | 1.8 | 3.7 |
| forecast | 40+ | 1 | 0.5 | 0.5 | 7 | 5.2 | 8.5 |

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

Ours: 06 UTC to 06 UTC (`backend/wxc/daily.py` `CLIMATE_DAY_OFFSET_H = -6`). ECCC's glossary (https://climate.weather.gc.ca/glossary_e.html, page modified 2026-11-30, read 11 Dec 2026): the climatological day runs from the 0601 UTC observation to the 0600 UTC observation; for 24-hour stations total precipitation ends at 0600Z the next day. Matches ours. For sites with two observations a day, a day's snowfall is that afternoon's reading plus the next morning's (morning to morning local, several hours after 06 UTC); for once-a-day sites the calendar day applies. So the day matches at the 24 stations with a 24-hour day and is offset by several hours at the others.

## Inputs and counts

- ECCC requests this run (new, not cached): 0. Cached under `data/cache/snow_depth/eccc/`.
- Station screen: 10 sample days (the 15th of each winter month); a station reporting TOTAL_SNOW on 5 or more was checked on every day. 101 stations checked, 78 qualify (`stations.csv`).
- Open-Meteo Previous Runs (https://open-meteo.com/en/docs/previous-runs-api): archived runs only, `_previous_dayN` = the run made N days before. Snowfall archive gaps seen: ECMWF AIFS has no snowfall; NOAA GFS has no snowfall in winter 2024-25; ECMWF IFS starts 1 Oct 2025; Meteo-France has days 1 to 3 only.
- S1 where a model has precipitation but no snowfall: that model is left out and the precipitation weights of the others are renormalised (as the shipped amount does for a missing model).
- S2 with no consensus temperature: 10 to 1 (S0's ratio).
