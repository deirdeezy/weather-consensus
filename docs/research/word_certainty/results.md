# Weather-word Certainty: results (run by `backend/scripts/word_certainty.py`)

Pre-registered in `docs/ALGORITHM.md`, "Weather-word Certainty (pre-registered 11 Dec 2026)". Fit on days up to 31 Dec 2025, tested once on 2026. Leads 1 to 3 together unless stated. Every number below is written by the script; files: `summary.csv` (also per lead), `reliability.csv`, `words.csv`, `verdicts.json`. "thin" = fewer than 60 test days.

Test days per place: kitimat 2026-01-01 to 2026-11-23; lakelse-lake 2026-01-02 to 2026-12-03; mk-bay-marina 2026-01-02 to 2026-12-03; terrace 2026-01-01 to 2026-11-23. W3 uses the same estimate as W1 (only what the ring shows differs), so its numbers are W1's.

## Verdict

| Rating | Fit days | Test days | Reliability (5 points) | Brier vs climatology | No place worse | Result |
|---|---|---|---|---|---|---|
| W1 | 6030 | 2889 | fail | ok | ok | FAIL |
| W2 | 2016 | 903 | fail | ok | ok | FAIL |
| W3 | 6030 | 2889 | fail | ok | ok | FAIL |
| W1 Terrace observer (check) | 2082 | 963 | fail | ok | ok | FAIL |

## Per place and pooled (leads 1 to 3)

| Rating | Place | Test days | Said (mean) | Came true | Brier | Brier climatology |  |
|---|---|---|---|---|---|---|---|
| W1 | terrace | 963 | 57.7% | 60.8% | 0.1933 | 0.2444 |  |
| W1 | kitimat | 975 | 66.5% | 68.4% | 0.1629 | 0.2198 |  |
| W1 | mk-bay-marina | 462 | 53.4% | 58.2% | 0.2127 | 0.2577 |  |
| W1 | lakelse-lake | 489 | 49.3% | 51.1% | 0.1912 | 0.2653 |  |
| W1 | pooled | 2889 | 58.5% | 61.3% | 0.1858 | 0.2418 |  |
| W2 | kitimat | 903 | 53.7% | 58.6% | 0.2043 | 0.2564 |  |
| W2 | pooled | 903 | 53.7% | 58.6% | 0.2043 | 0.2564 |  |
| W3 | terrace | 963 | 57.7% | 60.8% | 0.1933 | 0.2444 |  |
| W3 | kitimat | 975 | 66.5% | 68.4% | 0.1629 | 0.2198 |  |
| W3 | mk-bay-marina | 462 | 53.4% | 58.2% | 0.2127 | 0.2577 |  |
| W3 | lakelse-lake | 489 | 49.3% | 51.1% | 0.1912 | 0.2653 |  |
| W3 | pooled | 2889 | 58.5% | 61.3% | 0.1858 | 0.2418 |  |
| W1 Terrace observer (check) | terrace (observer) | 963 | 64.0% | 67.2% | 0.1959 | 0.2264 |  |
| W1 Terrace observer (check) | pooled | 963 | 64.0% | 67.2% | 0.1959 | 0.2264 |  |

## Reliability, pooled (10-point bins; judged with 100+ test days)

| Rating | Bin | Test days | Said | Came true | Gap (points) | Judged |  |
|---|---|---|---|---|---|---|---|
| W1 | 10 to 20% | 42 | 17.9% | 40.5% | +22.5 | not judged | thin |
| W1 | 20 to 30% | 437 | 25.6% | 34.6% | +9.0 | fail |  |
| W1 | 30 to 40% | 391 | 35.4% | 33.2% | -2.1 | ok |  |
| W1 | 40 to 50% | 449 | 43.7% | 42.3% | -1.4 | ok |  |
| W1 | 50 to 60% | 210 | 55.5% | 63.3% | +7.9 | fail |  |
| W1 | 60 to 70% | 193 | 66.1% | 75.6% | +9.5 | fail |  |
| W1 | 70 to 80% | 275 | 76.5% | 78.2% | +1.7 | ok |  |
| W1 | 80 to 90% | 605 | 85.3% | 86.6% | +1.3 | ok |  |
| W1 | 90 to 100% | 287 | 92.9% | 92.3% | -0.6 | ok |  |
| W2 | 10 to 20% | 39 | 18.3% | 23.1% | +4.8 | not judged | thin |
| W2 | 20 to 30% | 117 | 25.0% | 27.4% | +2.4 | ok |  |
| W2 | 30 to 40% | 170 | 34.1% | 36.5% | +2.4 | ok |  |
| W2 | 40 to 50% | 61 | 44.6% | 57.4% | +12.8 | not judged |  |
| W2 | 50 to 60% | 39 | 56.8% | 84.6% | +27.8 | not judged | thin |
| W2 | 60 to 70% | 207 | 64.4% | 72.5% | +8.0 | fail |  |
| W2 | 70 to 80% | 211 | 75.3% | 76.8% | +1.5 | ok |  |
| W2 | 80 to 90% | 59 | 83.4% | 78.0% | -5.4 | not judged | thin |
| W3 | 10 to 20% | 42 | 17.9% | 40.5% | +22.5 | not judged | thin |
| W3 | 20 to 30% | 437 | 25.6% | 34.6% | +9.0 | fail |  |
| W3 | 30 to 40% | 391 | 35.4% | 33.2% | -2.1 | ok |  |
| W3 | 40 to 50% | 449 | 43.7% | 42.3% | -1.4 | ok |  |
| W3 | 50 to 60% | 210 | 55.5% | 63.3% | +7.9 | fail |  |
| W3 | 60 to 70% | 193 | 66.1% | 75.6% | +9.5 | fail |  |
| W3 | 70 to 80% | 275 | 76.5% | 78.2% | +1.7 | ok |  |
| W3 | 80 to 90% | 605 | 85.3% | 86.6% | +1.3 | ok |  |
| W3 | 90 to 100% | 287 | 92.9% | 92.3% | -0.6 | ok |  |
| W1 Terrace observer (check) | 20 to 30% | 16 | 28.3% | 37.5% | +9.2 | not judged | thin |
| W1 Terrace observer (check) | 30 to 40% | 65 | 36.2% | 24.6% | -11.6 | not judged |  |
| W1 Terrace observer (check) | 40 to 50% | 128 | 45.2% | 46.1% | +0.9 | ok |  |
| W1 Terrace observer (check) | 50 to 60% | 182 | 54.9% | 66.5% | +11.6 | fail |  |
| W1 Terrace observer (check) | 60 to 70% | 238 | 65.1% | 69.3% | +4.3 | ok |  |
| W1 Terrace observer (check) | 70 to 80% | 83 | 76.3% | 81.9% | +5.7 | not judged |  |
| W1 Terrace observer (check) | 80 to 90% | 251 | 84.5% | 84.5% | -0.1 | ok |  |

Truth: GOES-18 clear sky mask (NOAA open data); station precipitation and highs: Environment and Climate Change Canada. Forecasts: Weather data by Open-Meteo.com (CC BY 4.0). MK Bay Marina and Lakelse Lake: sky words only (no precipitation truth yet).
