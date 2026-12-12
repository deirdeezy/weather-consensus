# Live sky word: history check of the production code

Run by `backend/scripts/sky_habit_history.py`: the production functions in `backend/wxc/sky_habit.py` over the cached history `backend/scripts/thin_history.py` uses (no network), with the rows in the nightly store's format (cloud rounded to 0.1%). Same test days, truth (GOES-18 day word) and shipped word as the post hoc table in `posthoc.md`, section B; week-block bootstrap, 1,000 draws, seed 0. Post hoc numbers, not a pre-registered test: the live trial is the test (docs/ALGORITHM.md).

| Year | Place | Test days | Shipped | Live rule | Gain (points) | 95% interval | posthoc.md shipped | posthoc.md new | Fell back to shipped |
|---|---|---|---|---|---|---|---|---|---|
| 2026 | kitimat | 1023 | 62.5% | 64.0% | +1.6 | -0.6 to +3.7 | 62.5% | 64.0% | 0 |
| 2026 | terrace | 1023 | 59.2% | 60.5% | +1.3 | -0.9 to +3.4 | 59.2% | 60.5% | 0 |
| 2026 | lakelse-lake | 1023 | 57.6% | 59.0% | +1.5 | -1.3 to +4.2 | 57.6% | 59.0% | 0 |
| 2026 | mk-bay-marina | 1023 | 63.9% | 66.4% | +2.4 | +0.5 to +4.4 | 63.9% | 66.4% | 0 |
| 2026 | pooled | 4092 | 60.8% | 62.5% | +1.7 | +0.1 to +3.3 | 60.8% | 62.5% | 0 |
| 2025 | kitimat | 1074 | 60.1% | 61.5% | +1.3 | -1.1 to +3.7 | 60.1% | 61.5% | 0 |
| 2025 | terrace | 1074 | 56.1% | 58.5% | +2.3 | -0.5 to +5.2 | 56.1% | 58.5% | 0 |
| 2025 | lakelse-lake | 1074 | 56.9% | 62.0% | +5.1 | +2.3 to +7.9 | 56.9% | 62.0% | 0 |
| 2025 | mk-bay-marina | 1074 | 59.5% | 61.2% | +1.7 | -0.8 to +4.0 | 59.5% | 61.1% | 0 |
| 2025 | pooled | 4296 | 58.2% | 60.8% | +2.6 | +0.6 to +4.7 | 58.2% | 60.8% | 0 |

Match within 0.1 point: yes, every row.

Without the rounding (the research arrays' full precision), live rule and shipped by row: 2026 kitimat 64.0% / 62.5%, 2026 terrace 60.5% / 59.2%, 2026 lakelse-lake 59.0% / 57.6%, 2026 mk-bay-marina 66.4% / 63.9%, 2026 pooled 62.5% / 60.8%, 2025 kitimat 61.5% / 60.1%, 2025 terrace 58.5% / 56.1%, 2025 lakelse-lake 62.0% / 56.9%, 2025 mk-bay-marina 61.1% / 59.5%, 2025 pooled 60.8% / 58.2%. Match within 0.1 point: yes, every row.
