# Thin-history estimates: post hoc breakdowns (run by `backend/scripts/thin_history.py posthoc`)

Written after the one 2026 run. Not pre-registered: these explain the failures and suggest what to pre-register next; they do not change any verdict in `results.md`.

## A. Why reliability failed

- Chance check: if the estimate were perfectly calibrated (outcomes drawn from its own 2026 probabilities, 2000 simulated years, seed 0), it would pass the 5-point rule in 54.5% of years (the first attempt's estimate on the same days: 64.4%). The rule is strict for 100 to 300-day bins, but the real misses are far outside chance.

Failing bins by word (2026):

| Bin | Word | Test days | Said | Came true |
|---|---|---|---|---|
| 20 to 30% | breaks | 5 | 28.8% | 100.0% |
| 20 to 30% | cloudy | 7 | 26.6% | 85.7% |
| 20 to 30% | partly | 250 | 26.3% | 38.8% |
| 20 to 30% | wet | 32 | 28.0% | 28.1% |
| 50 to 60% | breaks | 86 | 53.7% | 41.9% |
| 50 to 60% | cloudy | 39 | 54.5% | 51.3% |
| 50 to 60% | partly | 3 | 51.1% | 0.0% |
| 50 to 60% | sunny | 19 | 54.3% | 68.4% |
| 50 to 60% | wet | 11 | 50.8% | 18.2% |
| 60 to 70% | breaks | 10 | 65.0% | 60.0% |
| 60 to 70% | cloudy | 28 | 63.2% | 75.0% |
| 60 to 70% | sunny | 68 | 64.6% | 76.5% |
| 60 to 70% | wet | 39 | 67.7% | 84.6% |

Came true by place and word, fit years (2024 to 2025) against 2026:

| Place | Word | Fit days | Fit came true | 2026 days | 2026 came true |
|---|---|---|---|---|---|
| kitimat | breaks | 146 | 41.8% | 82 | 50.0% |
| kitimat | cloudy | 53 | 37.7% | 21 | 57.1% |
| kitimat | partly | 359 | 35.7% | 201 | 40.8% |
| kitimat | sunny | 274 | 87.2% | 149 | 87.2% |
| kitimat | wet | 1229 | 75.8% | 522 | 77.0% |
| lakelse-lake | breaks | 126 | 46.8% | 61 | 47.5% |
| lakelse-lake | cloudy | 119 | 56.3% | 55 | 58.2% |
| lakelse-lake | partly | 455 | 31.0% | 221 | 26.7% |
| lakelse-lake | sunny | 311 | 76.2% | 152 | 85.5% |
| mk-bay-marina | breaks | 150 | 52.7% | 88 | 53.4% |
| mk-bay-marina | cloudy | 56 | 41.1% | 22 | 68.2% |
| mk-bay-marina | partly | 373 | 33.2% | 203 | 39.4% |
| mk-bay-marina | sunny | 294 | 83.7% | 149 | 85.2% |
| terrace | breaks | 178 | 37.1% | 85 | 43.5% |
| terrace | cloudy | 61 | 49.2% | 15 | 73.3% |
| terrace | partly | 451 | 25.3% | 224 | 33.5% |
| terrace | sunny | 304 | 80.9% | 150 | 88.7% |
| terrace | wet | 1091 | 68.5% | 489 | 67.3% |

By word, station places (with the gauge's dry check) and the others (2026):

| Station | Word | Test days | Said | Came true |
|---|---|---|---|---|
| no | breaks | 149 | 45.8% | 51.0% |
| no | cloudy | 77 | 51.0% | 61.0% |
| no | partly | 424 | 33.5% | 32.8% |
| no | sunny | 301 | 83.5% | 85.4% |
| yes | breaks | 167 | 46.6% | 46.7% |
| yes | cloudy | 36 | 52.7% | 63.9% |
| yes | partly | 425 | 32.8% | 36.9% |
| yes | sunny | 299 | 83.3% | 88.0% |
| yes | wet | 1011 | 73.7% | 72.3% |

## B. Equal weights after the pooled habit fix against the shipped rule

A reference method in B (not a candidate in the pass rule). Same days and truth as B; habit fix pooled with m 10. 2025 is inside the years m was chosen on (for the pooled weights, not for this method), so it is a second look, not a clean test. Week-block bootstrap, 1,000 draws.

| Year | Place | Test days | Shipped | Equal weights + habit fix | Gain (points) | 95% interval |
|---|---|---|---|---|---|---|
| 2026 | terrace | 1023 | 59.2% | 60.5% | +1.3 | -0.9 to +3.4 |
| 2026 | kitimat | 1023 | 62.5% | 64.0% | +1.6 | -0.6 to +3.7 |
| 2026 | mk-bay-marina | 1023 | 63.9% | 66.4% | +2.4 | +0.5 to +4.4 |
| 2026 | lakelse-lake | 1023 | 57.6% | 59.0% | +1.5 | -1.3 to +4.2 |
| 2026 | pooled | 4092 | 60.8% | 62.5% | +1.7 | +0.1 to +3.3 |
| 2025 | terrace | 1074 | 56.1% | 58.5% | +2.3 | -0.5 to +5.2 |
| 2025 | kitimat | 1074 | 60.1% | 61.5% | +1.3 | -1.1 to +3.7 |
| 2025 | mk-bay-marina | 1074 | 59.5% | 61.1% | +1.6 | -0.9 to +3.9 |
| 2025 | lakelse-lake | 1074 | 56.9% | 62.0% | +5.1 | +2.3 to +7.9 |
| 2025 | pooled | 4296 | 58.2% | 60.8% | +2.6 | +0.5 to +4.7 |

Per lead: `posthoc_b_equal_weights.csv`.
