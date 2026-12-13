# "Now" Fog test at Terrace A

**FAIL**

Pre-registered test of station-only Fog detection at Terrace A (ECCC 1068134), 1 Dec 2024 to 30 Nov 2026 (two full years, UTC hours). Detector D fires when relative humidity is 97% or more, air temperature minus dew point is 1.0 deg C (1.8 deg F) or less, and wind speed is 5 km/h (3 mph) or less.

## Pass rule check

| Part | Rule | Result | Status |
|---|---|---|---|
| (a) | Pooled hit at least 50% | 527/1274 (41.37%) | FAIL |
| (b) | Pooled false alarm at most 10% | 144/3562 (4.04%) | PASS |
| (c) | Pooled right when shown at least 50% | 527/671 (78.54%) | PASS |
| (d) | (a) and (c) hold in each year on its own | Dec 2024 to Nov 2025: hit 360/737 (48.85%), right 360/457 (78.77%); Dec 2025 to Nov 2026: hit 167/537 (31.10%), right 167/214 (78.04%) | FAIL |

## Primary measures (pooled and per year)

| Period | Hit (fog caught) | False alarm (clear air called fog) | Right when shown |
|---|---:|---:|---:|
| Pooled (2 years) | 527/1274 (41.37%) | 144/3562 (4.04%) | 527/671 (78.54%) |
| Dec 2024 to Nov 2025 | 360/737 (48.85%) | 97/1788 (5.43%) | 360/457 (78.77%) |
| Dec 2025 to Nov 2026 | 167/537 (31.10%) | 47/1774 (2.65%) | 167/214 (78.04%) |

## Hour counts and exclusions

| Period | Total hours | Fog (scored) | Clear air (scored) | Left out: precipitation | Left out: NA or missing desc | Left out: missing D input (non-precip) | Any D input missing (all hours) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pooled (2 years) | 17520 | 1274 | 3562 | 5591 | 7093 | 0 | 17 |
| Dec 2024 to Nov 2025 | 8760 | 737 | 1788 | 2662 | 3573 | 0 | 6 |
| Dec 2025 to Nov 2026 | 8760 | 537 | 1774 | 2929 | 3520 | 0 | 11 |

Missing detector input breakdown across all hours (pooled): RELATIVE_HUMIDITY: 17, TEMP: 17, DEW_POINT_TEMP: 17, WIND_SPEED: 17.

## Humidity and wind grid (report only)

Temperature minus dew point at most 1.0 deg C (1.8 deg F) is kept in every row. The primary rule is RH >= 97% and wind <= 5 km/h (3 mph). This grid is for understanding only and cannot be used to pick a rule after the fact.

| RH cutoff | Wind cutoff | Hit | False alarm | Right when shown |
|---:|---|---:|---:|---:|
| >= 93% | <= 5 km/h (3 mph) | 552/1274 (43.33%) | 204/3562 (5.73%) | 552/756 (73.02%) |
| >= 93% | <= 10 km/h (6 mph) | 893/1274 (70.09%) | 336/3562 (9.43%) | 893/1229 (72.66%) |
| >= 93% | No limit | 1204/1274 (94.51%) | 562/3562 (15.78%) | 1204/1766 (68.18%) |
| >= 95% | <= 5 km/h (3 mph) | 543/1274 (42.62%) | 175/3562 (4.91%) | 543/718 (75.63%) |
| >= 95% | <= 10 km/h (6 mph) | 873/1274 (68.52%) | 296/3562 (8.31%) | 873/1169 (74.68%) |
| >= 95% | No limit | 1170/1274 (91.84%) | 485/3562 (13.62%) | 1170/1655 (70.69%) |
| >= 97% | <= 5 km/h (3 mph) (primary) | 527/1274 (41.37%) | 144/3562 (4.04%) | 527/671 (78.54%) |
| >= 97% | <= 10 km/h (6 mph) | 830/1274 (65.15%) | 241/3562 (6.77%) | 830/1071 (77.50%) |
| >= 97% | No limit | 1100/1274 (86.34%) | 379/3562 (10.64%) | 1100/1479 (74.37%) |
| >= 99% | <= 5 km/h (3 mph) | 431/1274 (33.83%) | 114/3562 (3.20%) | 431/545 (79.08%) |
| >= 99% | <= 10 km/h (6 mph) | 687/1274 (53.92%) | 200/3562 (5.61%) | 687/887 (77.45%) |
| >= 99% | No limit | 930/1274 (73.00%) | 318/3562 (8.93%) | 930/1248 (74.52%) |

## By season (report only, detector D)

Seasons follow UTC month: DJF (Dec to Feb), MAM (Mar to May), JJA (Jun to Aug), SON (Sep to Nov).

| Season | Fog (scored) | Clear air (scored) | Hit | False alarm | Right when shown |
|---|---:|---:|---:|---:|---:|
| DJF | 508 | 565 | 214/508 (42.13%) | 38/565 (6.73%) | 214/252 (84.92%) |
| MAM | 134 | 1002 | 33/134 (24.63%) | 28/1002 (2.79%) | 33/61 (54.10%) |
| JJA | 54 | 1207 | 12/54 (22.22%) | 9/1207 (0.75%) | 12/21 (57.14%) |
| SON | 578 | 788 | 268/578 (46.37%) | 69/788 (8.76%) | 268/337 (79.53%) |

## Day or night (report only, detector D)

Day is defined as local hour 7 to 18 inclusive (07:00 to 18:00 local time); night is local hour 0 to 6 and 19 to 23.

| Time of day | Fog (scored) | Clear air (scored) | Hit | False alarm | Right when shown |
|---|---:|---:|---:|---:|---:|
| Day (local hour 7 to 18) | 585 | 1796 | 229/585 (39.15%) | 45/1796 (2.51%) | 229/274 (83.58%) |
| Night (local hour 0 to 6, 19 to 23) | 689 | 1766 | 298/689 (43.25%) | 99/1766 (5.61%) | 298/397 (75.06%) |

## Fog hours by visibility (report only, detector D)

Scored fog hours split by station visibility under 1 km (0.6 mi) versus 1 km (0.6 mi) or more.

| Visibility | Fog (scored) | Hit (detector D fires) |
|---|---:|---:|
| Under 1 km (0.6 mi) | 190 | 133/190 (70.00%) |
| 1 km (0.6 mi) or more | 1084 | 394/1084 (36.35%) |

## Fog with precipitation (report only)

Share of all hours whose weather description names fog that also name precipitation.

| Period | Fog with precipitation | Fog without precipitation | All fog-naming hours | Share with precipitation |
|---|---:|---:|---:|---:|
| Pooled (2 years) | 2671 | 1274 | 3945 | 2671/3945 (67.71%) |
| Dec 2024 to Nov 2025 | 1231 | 737 | 1968 | 1231/1968 (62.55%) |
| Dec 2025 to Nov 2026 | 1440 | 537 | 1977 | 1440/1977 (72.84%) |

## Notes

- Data source: ECCC climate-hourly (`https://api.weather.gc.ca/collections/climate-hourly/items`), Terrace A (1068134), 1 Dec 2024 to 30 Nov 2026 in UTC (17,520 hours).
- Weather classification: precipitation words (Rain, Drizzle, Snow, Flurries, Snow Grains, Ice Pellets, Hail, Thunderstorm, or Freezing precipitation) take priority and are left out because "now" already shows precipitation then. Freezing Fog, Ice Fog, Fog Patches, and Fog without precipitation count as Fog hours. Other described hours count as Clear-air hours. NA or missing descriptions are left out and counted.
- Detector D requires all four values (`RELATIVE_HUMIDITY`, `TEMP`, `DEW_POINT_TEMP`, `WIND_SPEED`) from the same station hour: RH >= 97%, TEMP minus DEW_POINT_TEMP <= 1.0 deg C (1.8 deg F), WIND_SPEED <= 5 km/h (3 mph). Any hour missing one or more inputs is left out and counted. The same complete-input set is used across the report-only grid so cells share one denominator.
- Known limit: Kitimat has no hourly weather descriptions or visibility, so Terrace A stands in. The live rule would read Kitimat Forest Ave.

Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.
