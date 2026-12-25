# Rule S2 at ten new BC places, day 1 (run by `backend/scripts/sky_places_test.py`)

**FAIL**: +4.0 points (+2.8 to +5.3); worst place +2.2; sunny breaks right when said 51.9% live, 58.9% S2; two or more steps wrong 84 days live, 94 S2.

Dry days 2025-11-01 to 2026-12-20, percent right.

| station | dry_days | live | S2 | far off, live | far off, S2 | words changed |
|---|---|---|---|---|---|---|
| 1018621 | 291 | 64.9 | 69.4 | 0.7 | 0.7 | 10.7 |
| 1021830 | 260 | 62.3 | 67.7 | 1.5 | 1.5 | 12.3 |
| 1026271 | 215 | 62.3 | 69.3 | 1.4 | 1.4 | 11.6 |
| 1098941 | 324 | 55.6 | 59.9 | 4.0 | 4.6 | 15.1 |
| 1100031 | 250 | 61.2 | 64.8 | 1.2 | 0.4 | 10.8 |
| 1108395 | 268 | 63.1 | 65.7 | 2.6 | 3.0 | 10.4 |
| 1126146 | 361 | 62.3 | 64.5 | 2.5 | 3.0 | 8.3 |
| 1152105 | 327 | 54.4 | 59.0 | 4.9 | 5.2 | 9.8 |
| 1163781 | 361 | 55.1 | 58.7 | 3.3 | 4.2 | 13.9 |
| 1183001 | 308 | 50.0 | 53.9 | 4.9 | 5.8 | 14.0 |
| all | 2965 | 58.8 | 62.8 | 2.8 | 3.2 | 11.7 |

Truth: GOES-18 clear sky mask (NOAA open data); dry days: Environment and Climate Change Canada gauges. Forecasts: Weather data by Open-Meteo.com (CC BY 4.0).
