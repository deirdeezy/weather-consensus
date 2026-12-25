# Sky word rule S1 on kept-back days (run by `backend/scripts/sky_word_test.py`)

Dry days 2026-05-01 to 2026-12-03. Percent of days unless marked.

- Lead 1: **PASS**, change +10.5 points (+4.5 to +16.5)
- Lead 2: **FAIL**, change +2.1 points (-3.7 to +8.3)
- Lead 3: **FAIL**, change +4.3 points (-3.7 to +11.9)

| lead | place | dry_days | before | after | change | far_before | far_after | breaks_said_before | breaks_right_before | breaks_said_after | breaks_right_after |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | kitimat | 134 | 63.4 | 71.6 | 8.2 | 0.7 | 1.5 | 30 | 56.7 | 36 | 61.1 |
| 1 | lakelse-lake | 147 | 58.5 | 73.5 | 15.0 | 4.1 | 2.7 | 26 | 46.2 | 47 | 68.1 |
| 1 | mk-bay-marina | 134 | 65.7 | 72.4 | 6.7 | 1.5 | 2.2 | 30 | 66.7 | 34 | 67.6 |
| 1 | terrace | 147 | 63.9 | 75.5 | 11.6 | 5.4 | 3.4 | 40 | 50.0 | 45 | 66.7 |
| 1 | all | 562 | 62.8 | 73.3 | 10.5 | 3.0 | 2.5 | 126 | 54.8 | 162 | 66.0 |
| 2 | kitimat | 134 | 65.7 | 61.2 | -4.5 | 0.7 | 1.5 | 26 | 65.4 | 39 | 48.7 |
| 2 | lakelse-lake | 147 | 57.1 | 66.0 | 8.8 | 5.4 | 4.1 | 16 | 56.2 | 48 | 58.3 |
| 2 | mk-bay-marina | 134 | 65.7 | 64.9 | -0.7 | 0.0 | 1.5 | 27 | 66.7 | 43 | 60.5 |
| 2 | terrace | 147 | 63.9 | 68.0 | 4.1 | 5.4 | 3.4 | 28 | 57.1 | 44 | 56.8 |
| 2 | all | 562 | 63.0 | 65.1 | 2.1 | 3.0 | 2.7 | 97 | 61.9 | 174 | 56.3 |
| 3 | kitimat | 134 | 64.2 | 63.4 | -0.7 | 0.7 | 4.5 | 30 | 60.0 | 41 | 51.2 |
| 3 | lakelse-lake | 147 | 59.2 | 66.0 | 6.8 | 4.1 | 6.1 | 21 | 57.1 | 46 | 60.9 |
| 3 | mk-bay-marina | 134 | 63.4 | 67.2 | 3.7 | 0.7 | 3.7 | 31 | 64.5 | 43 | 60.5 |
| 3 | terrace | 147 | 60.5 | 67.3 | 6.8 | 4.1 | 4.8 | 32 | 46.9 | 50 | 56.0 |
| 3 | all | 562 | 61.7 | 66.0 | 4.3 | 2.5 | 4.8 | 114 | 57.0 | 180 | 57.2 |

Truth: GOES-18 clear sky mask (NOAA open data); dry days: Environment and Climate Change Canada gauges. Forecasts: Weather data by Open-Meteo.com (CC BY 4.0).
