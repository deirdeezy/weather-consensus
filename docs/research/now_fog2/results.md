# "Now" Fog test at Terrace A (second attempt, unseen years)

**FAIL**

Pre-registered test of station-only Fog detection at Terrace A (ECCC 1068134), 1 Dec 2022 to 30 Nov 2024 (two full years, UTC hours). Detector D2 fires when relative humidity is 97% or more, air temperature minus dew point is 1.0 deg C (1.8 deg F) or less, and wind speed is 10 km/h (6 mph) or less.

## Pass rule check

| Part | Rule | Result | Status |
|---|---|---|---|
| (a) | Pooled hit at least 50% | 526/1044 (50.38%) | PASS |
| (b) | Pooled false alarm at most 10% | 174/3764 (4.62%) | PASS |
| (c) | Pooled right when shown at least 50% | 526/700 (75.14%) | PASS |
| (d) | (a) and (c) hold in each year on its own | Dec 2022 to Nov 2023: hit 205/503 (40.76%), right 205/255 (80.39%); Dec 2023 to Nov 2024: hit 321/541 (59.33%), right 321/445 (72.13%) | FAIL |

## Primary measures (pooled and per year)

| Period | Hit (fog caught) | False alarm (clear air called fog) | Right when shown |
|---|---:|---:|---:|
| Pooled (2 years) | 526/1044 (50.38%) | 174/3764 (4.62%) | 526/700 (75.14%) |
| Dec 2022 to Nov 2023 | 205/503 (40.76%) | 50/1921 (2.60%) | 205/255 (80.39%) |
| Dec 2023 to Nov 2024 | 321/541 (59.33%) | 124/1843 (6.73%) | 321/445 (72.13%) |

## Hour counts and exclusions

| Period | Total hours | Fog (scored) | Clear air (scored) | Left out: precipitation | Left out: NA or missing desc | Left out: missing D2 input (non-precip) | Any D2 input missing (all hours) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pooled (2 years) | 17544 | 1044 | 3764 | 5079 | 7655 | 2 | 93 |
| Dec 2022 to Nov 2023 | 8760 | 503 | 1921 | 2492 | 3843 | 1 | 18 |
| Dec 2023 to Nov 2024 | 8784 | 541 | 1843 | 2587 | 3812 | 1 | 75 |

Missing detector input breakdown across all hours (pooled): RELATIVE_HUMIDITY: 91, TEMP: 89, DEW_POINT_TEMP: 91, WIND_SPEED: 91.

## Humidity and wind grid (report only)

Temperature minus dew point at most 1.0 deg C (1.8 deg F) is kept in every row. The primary rule is RH >= 97% and wind <= 10 km/h (6 mph). This grid is for understanding only and cannot be used to pick a rule after the fact.

| RH cutoff | Wind cutoff | Hit | False alarm | Right when shown |
|---:|---|---:|---:|---:|
| >= 93% | <= 5 km/h (3 mph) | 512/1044 (49.04%) | 202/3764 (5.37%) | 512/714 (71.71%) |
| >= 93% | <= 10 km/h (6 mph) | 767/1044 (73.47%) | 331/3764 (8.79%) | 767/1098 (69.85%) |
| >= 93% | No limit | 969/1044 (92.82%) | 545/3764 (14.48%) | 969/1514 (64.00%) |
| >= 95% | <= 5 km/h (3 mph) | 475/1044 (45.50%) | 173/3764 (4.60%) | 475/648 (73.30%) |
| >= 95% | <= 10 km/h (6 mph) | 712/1044 (68.20%) | 288/3764 (7.65%) | 712/1000 (71.20%) |
| >= 95% | No limit | 891/1044 (85.34%) | 454/3764 (12.06%) | 891/1345 (66.25%) |
| >= 97% | <= 5 km/h (3 mph) | 359/1044 (34.39%) | 106/3764 (2.82%) | 359/465 (77.20%) |
| >= 97% | <= 10 km/h (6 mph) (primary) | 526/1044 (50.38%) | 174/3764 (4.62%) | 526/700 (75.14%) |
| >= 97% | No limit | 629/1044 (60.25%) | 285/3764 (7.57%) | 629/914 (68.82%) |
| >= 99% | <= 5 km/h (3 mph) | 102/1044 (9.77%) | 55/3764 (1.46%) | 102/157 (64.97%) |
| >= 99% | <= 10 km/h (6 mph) | 161/1044 (15.42%) | 98/3764 (2.60%) | 161/259 (62.16%) |
| >= 99% | No limit | 219/1044 (20.98%) | 176/3764 (4.68%) | 219/395 (55.44%) |

## By season (report only, detector D2)

Seasons follow UTC month: DJF (Dec to Feb), MAM (Mar to May), JJA (Jun to Aug), SON (Sep to Nov).

| Season | Fog (scored) | Clear air (scored) | Hit | False alarm | Right when shown |
|---|---:|---:|---:|---:|---:|
| DJF | 461 | 665 | 131/461 (28.42%) | 17/665 (2.56%) | 131/148 (88.51%) |
| MAM | 96 | 1101 | 41/96 (42.71%) | 7/1101 (0.64%) | 41/48 (85.42%) |
| JJA | 41 | 1237 | 22/41 (53.66%) | 44/1237 (3.56%) | 22/66 (33.33%) |
| SON | 446 | 761 | 332/446 (74.44%) | 106/761 (13.93%) | 332/438 (75.80%) |

## Day or night (report only, detector D2)

Day is defined as local hour 7 to 18 inclusive (07:00 to 18:00 local time); night is local hour 0 to 6 and 19 to 23.

| Time of day | Fog (scored) | Clear air (scored) | Hit | False alarm | Right when shown |
|---|---:|---:|---:|---:|---:|
| Day (local hour 7 to 18) | 431 | 1909 | 242/431 (56.15%) | 56/1909 (2.93%) | 242/298 (81.21%) |
| Night (local hour 0 to 6, 19 to 23) | 613 | 1855 | 284/613 (46.33%) | 118/1855 (6.36%) | 284/402 (70.65%) |

## Fog hours by visibility (report only, detector D2)

Scored fog hours split by station visibility under 1 km (0.6 mi) versus 1 km (0.6 mi) or more.

| Visibility | Fog (scored) | Hit (detector D2 fires) |
|---|---:|---:|
| Under 1 km (0.6 mi) | 176 | 107/176 (60.80%) |
| 1 km (0.6 mi) or more | 868 | 419/868 (48.27%) |

## Fog with precipitation (report only)

Share of all hours whose weather description names fog that also name precipitation.

| Period | Fog with precipitation | Fog without precipitation | All fog-naming hours | Share with precipitation |
|---|---:|---:|---:|---:|
| Pooled (2 years) | 1750 | 1044 | 2794 | 1750/2794 (62.63%) |
| Dec 2022 to Nov 2023 | 791 | 503 | 1294 | 791/1294 (61.13%) |
| Dec 2023 to Nov 2024 | 959 | 541 | 1500 | 959/1500 (63.93%) |

## Already-seen years: Dec 2024 to Nov 2026 (report only, detector D2)

Detector D2 with wind speed 10 km/h (6 mph) or less, scored on Dec 2024 to Nov 2026 for reference only. These years were already seen in the first Fog test (where the grid suggested the looser wind limit) and cannot decide anything.

| Period | Fog (scored) | Clear air (scored) | Hit (fog caught) | False alarm (clear air called fog) | Right when shown |
|---|---:|---:|---:|---:|---:|
| Pooled (2 years, already seen) | 1274 | 3562 | 830/1274 (65.15%) | 241/3562 (6.77%) | 830/1071 (77.50%) |
| Dec 2024 to Nov 2025 (already seen) | 737 | 1788 | 555/737 (75.31%) | 180/1788 (10.07%) | 555/735 (75.51%) |
| Dec 2025 to Nov 2026 (already seen) | 537 | 1774 | 275/537 (51.21%) | 61/1774 (3.44%) | 275/336 (81.85%) |

## Notes

- Data source: ECCC climate-hourly (`https://api.weather.gc.ca/collections/climate-hourly/items`), Terrace A (1068134), 1 Dec 2022 to 30 Nov 2024 in UTC (17,544 hours).
- Weather classification: precipitation words (Rain, Drizzle, Snow, Flurries, Snow Grains, Ice Pellets, Hail, Thunderstorm, or Freezing precipitation) take priority and are left out because "now" already shows precipitation then. Freezing Fog, Ice Fog, Fog Patches, and Fog without precipitation count as Fog hours. Other described hours count as Clear-air hours. NA or missing descriptions are left out and counted.
- Detector D2 requires all four values (`RELATIVE_HUMIDITY`, `TEMP`, `DEW_POINT_TEMP`, `WIND_SPEED`) from the same station hour: RH >= 97%, TEMP minus DEW_POINT_TEMP <= 1.0 deg C (1.8 deg F), WIND_SPEED <= 10 km/h (6 mph). Any hour missing one or more inputs is left out and counted. The same complete-input set is used across the report-only grid so cells share one denominator.
- Known limit: Kitimat has no hourly weather descriptions or visibility, so Terrace A stands in. The live rule would read Kitimat Forest Ave.

Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.
