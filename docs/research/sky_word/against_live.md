# Rule S1 against the live sky word (run by `backend/scripts/sky_word_live.py`)

Dry days 2026-05-01 to 2026-12-03, percent right. Same pass rule as the first test, with the live word as the baseline.

- Lead 1: **FAIL**, S1 minus live +4.8 points (+0.0 to +9.3); worst place -1.5; sunny breaks right when said 62.6% live, 66.0% S1
- Lead 2: **FAIL**, S1 minus live +1.4 points (-3.9 to +7.0); worst place -5.2; sunny breaks right when said 59.4% live, 56.3% S1
- Lead 3: **FAIL**, S1 minus live +5.2 points (-2.2 to +12.1); worst place +1.5; sunny breaks right when said 55.5% live, 57.2% S1

| lead | place | dry_days | older shipped | live now | S1 | far off, live | far off, S1 |
|---|---|---|---|---|---|---|---|
| 1 | kitimat | 134 | 63.4 | 69.4 | 71.6 | 0.7 | 1.5 |
| 1 | lakelse-lake | 147 | 58.5 | 63.9 | 73.5 | 2.7 | 2.7 |
| 1 | mk-bay-marina | 134 | 65.7 | 73.9 | 72.4 | 0.7 | 2.2 |
| 1 | terrace | 147 | 63.9 | 67.3 | 75.5 | 2.7 | 3.4 |
| 1 | all | 562 | 62.8 | 68.5 | 73.3 | 1.8 | 2.5 |
| 2 | kitimat | 134 | 65.7 | 66.4 | 61.2 | 0.7 | 1.5 |
| 2 | lakelse-lake | 147 | 57.1 | 57.8 | 66.0 | 4.1 | 4.1 |
| 2 | mk-bay-marina | 134 | 65.7 | 67.2 | 64.9 | 0.7 | 1.5 |
| 2 | terrace | 147 | 63.9 | 63.9 | 68.0 | 3.4 | 3.4 |
| 2 | all | 562 | 63.0 | 63.7 | 65.1 | 2.3 | 2.7 |
| 3 | kitimat | 134 | 64.2 | 61.9 | 63.4 | 1.5 | 4.5 |
| 3 | lakelse-lake | 147 | 59.2 | 59.2 | 66.0 | 5.4 | 6.1 |
| 3 | mk-bay-marina | 134 | 63.4 | 64.2 | 67.2 | 1.5 | 3.7 |
| 3 | terrace | 147 | 60.5 | 58.5 | 67.3 | 4.8 | 4.8 |
| 3 | all | 562 | 61.7 | 60.9 | 66.0 | 3.4 | 4.8 |

Truth: GOES-18 clear sky mask (NOAA open data). Forecasts: Weather data by Open-Meteo.com (CC BY 4.0).
