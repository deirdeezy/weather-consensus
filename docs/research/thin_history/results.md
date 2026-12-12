# Thin-history adaptive estimates: results (run by `backend/scripts/thin_history.py`)

Pre-registered in `docs/ALGORITHM.md`, "Thin-history adaptive estimates (pre-registered 11 Dec 2026, second attempt on 2026)". Second attempt on 2026: the first weather-word test already used 2026, so a pass here is a candidate to re-check on 2027, not a result to ship. Every number below is written by the script; test window 2026-01-01 to 2026-12-08, leads 1 to 3 together unless stated. Settings chosen on 2024 to 2025 only (`frozen.json`): A m 20, h 365 days; B m 10. "thin" = under 60 days (test days, or the place's own history in the learning curve).

## Verdict

| Test | Part | Result |
|---|---|---|
| A | Reliability, every pooled bin with 100+ days within 5 points | fail: 20 to 30%, 50 to 60%, 60 to 70% |
| A | Brier lower than climatology, pooled | ok |
| A | Brier lower than climatology at every place | ok |
| A | No worse than wider-only at every truncation | ok |
| A | Overall | FAIL |
| B | Pooled gain over the shipped rule +0.2 points, 95% interval -1.7 to +2.1 | fail |
| B | No place worse by more than 1.0 point | fail: kitimat -1.5, mk-bay-marina -1.5 |
| B | No worse than other places' weights at every truncation | fail at 14, 30 days |
| B | Overall | FAIL |

## A. Weather-word Certainty, per place and pooled (full history, leads 1 to 3)

| Place | Test days | Said (mean) | Came true | Brier | Brier wider only | Brier climatology | Brier first attempt |  |
|---|---|---|---|---|---|---|---|---|
| terrace | 963 | 61.1% | 60.7% | 0.1924 | 0.1927 | 0.2449 | 0.1933 |  |
| kitimat | 975 | 65.8% | 68.4% | 0.1669 | 0.1723 | 0.2196 | 0.1629 |  |
| mk-bay-marina | 462 | 53.7% | 58.2% | 0.2172 | 0.2174 | 0.2558 | 0.2127 |  |
| lakelse-lake | 489 | 51.6% | 51.1% | 0.1966 | 0.1970 | 0.2596 | 0.1912 |  |
| pooled | 2889 | 59.9% | 61.3% | 0.1885 | 0.1905 | 0.2406 | 0.1858 |  |

Per lead: `a_summary.csv`.

## A. Reliability, pooled (10-point bins; judged with 100+ test days)

| Estimate | Bin | Test days | Said | Came true | Gap (points) | Judged |  |
|---|---|---|---|---|---|---|---|
| adaptive | 10 to 20% | 11 | 18.9% | 63.6% | +44.8 | not judged | thin |
| adaptive | 20 to 30% | 294 | 26.5% | 39.8% | +13.3 | fail |  |
| adaptive | 30 to 40% | 641 | 35.1% | 34.5% | -0.6 | ok |  |
| adaptive | 40 to 50% | 353 | 44.8% | 42.2% | -2.6 | ok |  |
| adaptive | 50 to 60% | 158 | 53.7% | 44.9% | -8.8 | fail |  |
| adaptive | 60 to 70% | 145 | 65.2% | 77.2% | +12.1 | fail |  |
| adaptive | 70 to 80% | 393 | 75.5% | 78.9% | +3.4 | ok |  |
| adaptive | 80 to 90% | 529 | 85.5% | 85.8% | +0.3 | ok |  |
| adaptive | 90 to 100% | 365 | 93.1% | 90.4% | -2.6 | ok |  |
| wider only | 10 to 20% | 7 | 19.4% | 42.9% | +23.5 | reference | thin |
| wider only | 20 to 30% | 265 | 26.6% | 44.5% | +17.9 | reference |  |
| wider only | 30 to 40% | 639 | 35.1% | 34.3% | -0.8 | reference |  |
| wider only | 40 to 50% | 390 | 44.4% | 37.9% | -6.4 | reference |  |
| wider only | 50 to 60% | 160 | 54.2% | 51.2% | -2.9 | reference |  |
| wider only | 60 to 70% | 174 | 65.7% | 77.6% | +11.8 | reference |  |
| wider only | 70 to 80% | 355 | 75.7% | 81.7% | +6.0 | reference |  |
| wider only | 80 to 90% | 530 | 84.7% | 87.2% | +2.5 | reference |  |
| wider only | 90 to 100% | 369 | 93.1% | 85.1% | -8.0 | reference |  |
| first attempt | 10 to 20% | 42 | 17.9% | 40.5% | +22.5 | reference | thin |
| first attempt | 20 to 30% | 437 | 25.6% | 34.6% | +9.0 | reference |  |
| first attempt | 30 to 40% | 391 | 35.4% | 33.2% | -2.1 | reference |  |
| first attempt | 40 to 50% | 449 | 43.7% | 42.3% | -1.4 | reference |  |
| first attempt | 50 to 60% | 210 | 55.5% | 63.3% | +7.9 | reference |  |
| first attempt | 60 to 70% | 193 | 66.1% | 75.6% | +9.5 | reference |  |
| first attempt | 70 to 80% | 275 | 76.5% | 78.2% | +1.7 | reference |  |
| first attempt | 80 to 90% | 605 | 85.3% | 86.6% | +1.3 | reference |  |
| first attempt | 90 to 100% | 287 | 92.9% | 92.3% | -0.6 | reference |  |

Per place reliability: `a_reliability.csv`.

## C. Learning curve, A (Brier; the place's own days cut to the last N before each issue day)

| Own days | terrace | kitimat | mk-bay-marina | lakelse-lake | pooled | pooled wider only | pooled climatology |  |
|---|---|---|---|---|---|---|---|---|
| 0 | 0.1927 | 0.1723 | 0.2174 | 0.1970 | 0.1905 | 0.1905 | 0.2406 | thin |
| 7 | 0.1923 | 0.1701 | 0.2176 | 0.1966 | 0.1896 | 0.1905 | 0.2406 | thin |
| 14 | 0.1930 | 0.1699 | 0.2180 | 0.1961 | 0.1897 | 0.1905 | 0.2406 | thin |
| 30 | 0.1933 | 0.1695 | 0.2184 | 0.1960 | 0.1897 | 0.1905 | 0.2406 | thin |
| 60 | 0.1934 | 0.1702 | 0.2190 | 0.1974 | 0.1903 | 0.1905 | 0.2406 |  |
| 120 | 0.1931 | 0.1702 | 0.2190 | 0.1980 | 0.1903 | 0.1905 | 0.2406 |  |
| 365 | 0.1931 | 0.1683 | 0.2191 | 0.1979 | 0.1897 | 0.1905 | 0.2406 |  |
| full | 0.1924 | 0.1669 | 0.2172 | 0.1966 | 0.1885 | 0.1905 | 0.2406 |  |

## B. Sky words, per place and pooled (four words right, leads 1 to 3)

| Method | terrace | kitimat | mk-bay-marina | lakelse-lake | pooled | Pooled three classes right | Pooled Brier (3 classes) | Sunny breaks said (sun seen) | Fallback days |
|---|---|---|---|---|---|---|---|---|---|
| Shipped rule | 59.2% | 62.5% | 63.9% | 57.6% | 60.8% | 77.8% | 0.311 | 809 (70.3%) | 0 |
| Equal weights (pooled habit fix) | 60.5% | 64.0% | 66.4% | 59.0% | 62.5% | 80.4% | 0.260 | 989 (72.3%) | 0 |
| Other places' weights only | 61.5% | 61.1% | 62.1% | 57.4% | 60.5% | 80.0% | 0.263 | 635 (78.3%) | 0 |
| Own record only (current method) | 62.0% | 60.8% | 62.8% | 57.6% | 60.8% | 80.6% | 0.261 | 656 (77.9%) | 0 |
| Pooled weights (chosen m) | 62.4% | 61.0% | 62.5% | 58.1% | 61.0% | 80.8% | 0.260 | 668 (78.1%) | 0 |

Test days: terrace 1023, kitimat 1023, mk-bay-marina 1023, lakelse-lake 1023, pooled 4092. Per lead: `b_summary.csv`. Fallback days: fewer than 5 weighted models, so the shipped word is used.

## C. Learning curve, B (four words right)

| Own days | terrace | kitimat | mk-bay-marina | lakelse-lake | pooled | pooled other places' weights | pooled shipped |  |
|---|---|---|---|---|---|---|---|---|
| 0 | 61.5% | 61.1% | 62.1% | 57.4% | 60.5% | 60.5% | 60.8% | thin |
| 7 | 61.6% | 61.6% | 61.8% | 57.7% | 60.7% | 60.5% | 60.8% | thin |
| 14 | 62.0% | 60.6% | 62.2% | 56.5% | 60.3% | 60.5% | 60.8% | thin |
| 30 | 62.0% | 61.1% | 61.7% | 57.2% | 60.5% | 60.5% | 60.8% | thin |
| 60 | 62.4% | 61.0% | 62.5% | 58.1% | 61.0% | 60.5% | 60.8% |  |
| 120 | 62.4% | 61.0% | 62.5% | 58.1% | 61.0% | 60.5% | 60.8% |  |
| 365 | 62.4% | 61.0% | 62.5% | 58.1% | 61.0% | 60.5% | 60.8% |  |
| full | 62.4% | 61.0% | 62.5% | 58.1% | 61.0% | 60.5% | 60.8% |  |

Truth: GOES-18 clear sky mask (NOAA open data); station precipitation: Environment and Climate Change Canada. Forecasts: Weather data by Open-Meteo.com (CC BY 4.0). MK Bay Marina and Lakelse Lake: sky words only in A (no precipitation truth yet). B scores the sky word on every day, wet or dry.
