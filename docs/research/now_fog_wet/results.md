# "Possible fog" while precipitation falls at Terrace A

**PASS**

Pre-registered test of station-only "Possible fog" detection during precipitation at Terrace A (ECCC 1068134), 1 Dec 2022 to 30 Nov 2026 (four full years, UTC hours). Detector D2 fires when relative humidity is 97% or more, air temperature minus dew point is 1.0 deg C (1.8 deg F) or less, and wind speed is 10 km/h (6 mph) or less. Only precipitation hours are scored.

## Pass rule check

| Part | Rule | Result | Status |
|---|---|---|---|
| (a) | Right when shown >= 70% pooled and >= 60% in each year | Pooled 2144/3016 (71.09%); Dec 2022 to Nov 2023: 238/335 (71.04%); Dec 2023 to Nov 2024: 509/791 (64.35%); Dec 2024 to Nov 2025: 706/996 (70.88%); Dec 2025 to Nov 2026: 691/894 (77.29%) | PASS |
| (b) | Pooled false alarm <= 25% | 872/6248 (13.96%) | PASS |
| (c) | Pooled hit >= 30% | 2144/4420 (48.51%) | PASS |
| (d) | Right when shown >= base rate + 10 pp pooled and in each year | Pooled +29.66 pp (right 2144/3016 (71.09%) vs base 4420/10668 (41.43%)); Dec 2022 to Nov 2023: +39.30 pp (right 238/335 (71.04%) vs base 791/2492 (31.74%)); Dec 2023 to Nov 2024: +27.29 pp (right 509/791 (64.35%) vs base 958/2585 (37.06%)); Dec 2024 to Nov 2025: +24.64 pp (right 706/996 (70.88%) vs base 1231/2662 (46.24%)); Dec 2025 to Nov 2026: +28.13 pp (right 691/894 (77.29%) vs base 1440/2929 (49.16%)) | PASS |

## Primary measures (pooled and per year)

| Period | Base rate (wet fog share) | Hit (wet fog caught) | False alarm (wet clear called fog) | Right when shown | Above base rate |
|---|---:|---:|---:|---:|---:|
| Pooled (4 years) | 4420/10668 (41.43%) | 2144/4420 (48.51%) | 872/6248 (13.96%) | 2144/3016 (71.09%) | +29.66 pp |
| Dec 2022 to Nov 2023 | 791/2492 (31.74%) | 238/791 (30.09%) | 97/1701 (5.70%) | 238/335 (71.04%) | +39.30 pp |
| Dec 2023 to Nov 2024 | 958/2585 (37.06%) | 509/958 (53.13%) | 282/1627 (17.33%) | 509/791 (64.35%) | +27.29 pp |
| Dec 2024 to Nov 2025 | 1231/2662 (46.24%) | 706/1231 (57.35%) | 290/1431 (20.27%) | 706/996 (70.88%) | +24.64 pp |
| Dec 2025 to Nov 2026 | 1440/2929 (49.16%) | 691/1440 (47.99%) | 203/1489 (13.63%) | 691/894 (77.29%) | +28.13 pp |

## Hour counts and exclusions

| Period | Total hours | Wet fog (scored) | Wet clear (scored) | Left out: non-precipitation | Left out: NA or missing desc | Left out: missing D2 input (precip) | Any D2 input missing (all hours) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pooled (4 years) | 35064 | 4420 | 6248 | 9646 | 14748 | 2 | 110 |
| Dec 2022 to Nov 2023 | 8760 | 791 | 1701 | 2425 | 3843 | 0 | 18 |
| Dec 2023 to Nov 2024 | 8784 | 958 | 1627 | 2385 | 3812 | 2 | 75 |
| Dec 2024 to Nov 2025 | 8760 | 1231 | 1431 | 2525 | 3573 | 0 | 6 |
| Dec 2025 to Nov 2026 | 8760 | 1440 | 1489 | 2311 | 3520 | 0 | 11 |

Missing detector input breakdown across all hours (pooled): RELATIVE_HUMIDITY: 108, TEMP: 106, DEW_POINT_TEMP: 108, WIND_SPEED: 108.

## Base rate by year (report only, cannot pick a rule)

Share of scored precipitation hours whose weather description also names fog.

| Period | Wet fog (scored) | Wet clear (scored) | Scored precipitation hours | Base rate |
|---|---:|---:|---:|---:|
| Pooled (4 years) | 4420 | 6248 | 10668 | 4420/10668 (41.43%) |
| Dec 2022 to Nov 2023 | 791 | 1701 | 2492 | 791/2492 (31.74%) |
| Dec 2023 to Nov 2024 | 958 | 1627 | 2585 | 958/2585 (37.06%) |
| Dec 2024 to Nov 2025 | 1231 | 1431 | 2662 | 1231/2662 (46.24%) |
| Dec 2025 to Nov 2026 | 1440 | 1489 | 2929 | 1440/2929 (49.16%) |

## Split by precipitation type (report only, cannot pick a rule, detector D2)

Scored precipitation hours grouped by weather description words: Rain (`rain`), Drizzle (`drizzle`), and Snow (`snow` or `flurries`). Hours naming more than one type (for example `Rain,Snow`) appear in each matching row; hours naming only ice pellets or thunderstorms are outside these three rows. Report only, cannot pick a rule.

| Precipitation type | Wet fog (scored) | Wet clear (scored) | Base rate | Hit | False alarm | Right when shown | Above base rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rain | 3864 | 4309 | 3864/8173 (47.28%) | 1810/3864 (46.84%) | 564/4309 (13.09%) | 1810/2374 (76.24%) | +28.97 pp |
| Drizzle | 224 | 33 | 224/257 (87.16%) | 201/224 (89.73%) | 22/33 (66.67%) | 201/223 (90.13%) | +2.97 pp |
| Snow | 502 | 2056 | 502/2558 (19.62%) | 184/502 (36.65%) | 317/2056 (15.42%) | 184/501 (36.73%) | +17.10 pp |

## Visibility under 1 km (0.6 mi) among hits (report only, cannot pick a rule, detector D2)

Hits (scored wet fog hours where detector D2 fires) split by station visibility under 1 km (0.6 mi) versus 1 km (0.6 mi) or more, alongside all scored wet fog hours for reference. Report only, cannot pick a rule.

| Visibility | Hits (detector D2 fires on wet fog) | Share of hits | All wet fog (scored) | Hit rate in band |
|---|---:|---:|---:|---:|
| Under 1 km (0.6 mi) | 110 | 110/2144 (5.13%) | 129 | 110/129 (85.27%) |
| 1 km (0.6 mi) or more | 2034 | 2034/2144 (94.87%) | 4291 | 2034/4291 (47.40%) |

## RH 99% variant (report only, cannot pick a rule)

Same spread (<= 1.0 deg C / 1.8 deg F) and wind (<= 10 km/h (6 mph)) limits as D2, with relative humidity >= 99%. Report only, cannot pick a rule.

| Period | Base rate | Hit | False alarm | Right when shown | Above base rate |
|---|---:|---:|---:|---:|---:|
| Pooled (4 years) | 4420/10668 (41.43%) | 1361/4420 (30.79%) | 598/6248 (9.57%) | 1361/1959 (69.47%) | +28.04 pp |
| Dec 2022 to Nov 2023 | 791/2492 (31.74%) | 4/791 (0.51%) | 2/1701 (0.12%) | 4/6 (66.67%) | +34.93 pp |
| Dec 2023 to Nov 2024 | 958/2585 (37.06%) | 256/958 (26.72%) | 174/1627 (10.69%) | 256/430 (59.53%) | +22.47 pp |
| Dec 2024 to Nov 2025 | 1231/2662 (46.24%) | 683/1231 (55.48%) | 271/1431 (18.94%) | 683/954 (71.59%) | +25.35 pp |
| Dec 2025 to Nov 2026 | 1440/2929 (49.16%) | 418/1440 (29.03%) | 151/1489 (10.14%) | 418/569 (73.46%) | +24.30 pp |

## Notes

- Data source: ECCC climate-hourly (`https://api.weather.gc.ca/collections/climate-hourly/items`), Terrace A (1068134), 1 Dec 2022 to 30 Nov 2026 in UTC (35,064 hours).
- Weather classification: precipitation words (Rain, Drizzle, Snow, Flurries, Snow Grains, Ice Pellets, Hail, Thunderstorm, or Freezing precipitation) select the scored precipitation hours. Among precipitation hours, any description that also names Fog (for example Rain,Fog; Snow,Fog; Snow,Freezing Fog; Drizzle,Fog) counts as a wet fog hour; precipitation hours without Fog count as wet clear hours. Non-precipitation hours (including Fog alone) and NA or missing descriptions are left out and counted.
- Detector D2 requires all four values (`RELATIVE_HUMIDITY`, `TEMP`, `DEW_POINT_TEMP`, `WIND_SPEED`) from the same station hour: RH >= 97%, TEMP minus DEW_POINT_TEMP <= 1.0 deg C (1.8 deg F), WIND_SPEED <= 10 km/h (6 mph). Any precipitation hour missing one or more inputs is left out and counted.
- Known limit: Kitimat has no hourly weather descriptions or visibility, so Terrace A stands in. The live rule would read Kitimat Forest Ave.

Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.
