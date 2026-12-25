# Rule S2 against the live sky word, day 1 (run by `backend/scripts/sky_word2_test.py`)

**FAIL**: +4.1 points (+1.8 to +6.5); worst place +0.7; sunny breaks right when said 62.6% live, 67.8% S2; two or more steps wrong 1.8% live, 2.3% S2.

Dry days 2026-05-01 to 2026-12-03, percent right. The script's own rebuilt live word equals the live word on 100.0% of rows.

| place | dry_days | live | S2 | far off, live | far off, S2 | words changed |
|---|---|---|---|---|---|---|
| kitimat | 134 | 69.4 | 71.6 | 0.7 | 1.5 | 7.5 |
| lakelse-lake | 147 | 63.9 | 71.4 | 2.7 | 3.4 | 9.5 |
| mk-bay-marina | 134 | 73.9 | 74.6 | 0.7 | 1.5 | 6.0 |
| terrace | 147 | 67.3 | 72.8 | 2.7 | 2.7 | 10.2 |
| all | 562 | 68.5 | 72.6 | 1.8 | 2.3 | 8.4 |

Truth: GOES-18 clear sky mask (NOAA open data). Forecasts: Weather data by Open-Meteo.com (CC BY 4.0).
