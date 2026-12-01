# Winter 2025-26 no-station replay: report

Plan: `PREREGISTRATION.md` (commit 9a083f1, pushed before any winter data was fetched). Every number below comes from `winter.py score` and the CSV files in `results/`.

## Verdict
- **Primary: NOT SHOWN. Under the pre-registered rule this counts as a fail for adoption.** Half terrain did not show a gain on winter lows.
  - Daily high: gain **+0.16 °C [+0.28 °F]**, 95% interval **+0.05 to +0.28 °C**. It clears the bar.
  - Daily low: gain **+0.01 °C [+0.02 °F]**, 95% interval **−0.08 to +0.09 °C**. It does not clear the bar.
  - The rule needs both to clear, so half terrain does not go forward. The app keeps the plain mean at no-station places.
- **Rain or dry: half terrain does not improve the calls.** It gained +0.17 points (interval −0.11 to +0.47) over the plain mean's 81.7% correct.
- **Context:** summer passed both (high +0.08, interval +0.02 to +0.15; low +0.26, interval +0.09 to +0.44 °C; `../results/panel.csv`). In winter the high gain grew and the low gain disappeared. A correction learned from neighbours does not carry the winter low.

## What ran
- **Stations:** 18 of 21 passed the inclusion rule (`results/included.csv`), applied to the free daily records before any forecast was fetched.
  - Yoho Park was dropped: high and low present on 6% of test days.
  - Astoria was dropped: 78% of test days.
  - Seattle Boeing Field was dropped: 30% of warm-up days.
  - All 18 also passed the 80% rule for precipitation, so rain is scored at all 18.
- **Dates:**
  - Warm-up: 1 Sep to 30 Nov 2025.
  - Test: 1 Dec 2025 to 28 Feb 2026 (90 days).
  - Analogue features: cut at 20 Nov 2025.
- **Inputs:** `forecasts.csv.gz`, `observations.csv.gz` and `analyses.csv.gz` are committed here, so scoring reruns offline.
  - The 9 models have 18 stations × 181 days × 7 leads = 22,806 rows when complete.
  - Partly archived models are CMA (8,154 rows), Météo-France (9,756), ECMWF IFS (18,648), UKMO (19,332) and ICON (19,548). The gaps fall on the same dates at every station, so they come from the archive, not from our fetch.
  - As pre-registered, a day counts only where mean, method and local all exist.

## Primary and subsets: half terrain against the plain mean (°C, leads 1 to 7)
| Group | Sites | High gain [95%] | Low gain [95%] |
| --- | --- | --- | --- |
| **All (primary)** | 18 | **+0.16 [+0.05, +0.28]** | **+0.01 [−0.08, +0.09]** |
| Canada | 8 | +0.08 [−0.03, +0.23] | −0.04 [−0.18, +0.06] |
| US | 10 | +0.22 [+0.09, +0.38] | +0.06 [−0.04, +0.14] |
| Outside the step 29 pilot | 11 | +0.17 [+0.05, +0.31] | +0.05 [−0.02, +0.12] |
| All except Kitimat | 17 | +0.17 [+0.07, +0.30] | +0.01 [−0.08, +0.09] |

- No subset clears the bar on the low.
- "Outside the step 29 pilot" has 11 sites, not the 12 its label says. The label comes from summer. Winter starts with 13 candidates outside the pilot (summer's 12 plus Yoho Park), and Yoho Park and Astoria failed inclusion.
- **By lead** (`results/panel.csv`):
  - The high gain holds at every lead, from +0.17 at day 1 to +0.15 at day 7.
  - The low gain falls from +0.09 at day 1 (interval −0.03 to +0.21) to −0.06 at day 7 (interval −0.15 to +0.04).
  - No lead clears the bar on the low.

## Every method, all leads (°C; gain against the plain mean)
| Method | High gain [95%] | Low gain [95%] |
| --- | --- | --- |
| `local` (upper bound, needs the station) | +0.29 [+0.08, +0.55] | +0.13 [−0.02, +0.27] |
| `terrain` | +0.23 [+0.02, +0.46] | −0.06 [−0.23, +0.09] |
| `half_terrain` | +0.16 [+0.05, +0.28] | +0.01 [−0.08, +0.09] |
| `analogue` | +0.16 [−0.03, +0.35] | −0.02 [−0.17, +0.11] |
| `terrain_weights` | +0.04 [+0.02, +0.07] | +0.02 [−0.01, +0.05] |
| ERA5, challenger (possibly circular) | +0.10 [−0.10, +0.33] | −0.21 [−0.48, +0.01] |
| URMA, challenger (possibly circular, 10 US sites) | +0.23 [−0.08, +0.60] | −0.02 [−0.18, +0.12] |

- Even `local`, the station's own correction, does not show a gain on the winter low. Winter lows are hard to correct from recent errors anywhere, not only at no-station places.
- Against `local`, every no-station method loses on the high, and half terrain loses by −0.13 (interval −0.28 to −0.01). Full rows are in `results/subsets.csv` and `results/panel.csv`.
- Challengers against half terrain:
  - ERA5 is worse on the low: −0.23, interval −0.51 to +0.02.
  - URMA is not different: high +0.02, low −0.07, both intervals span 0.
  - Under the plan, challengers cannot pass the rule.

## Rain or dry (wet = 1.0 mm [0.04 in] or more; `results/rain_or_dry.csv`)
- Base rates (18 sites, all leads):
  - 26.4% of station-days were wet.
  - "Always dry" scores 73.6%.
  - The plain mean scores 81.7%, with hit rate 0.89 and false alarm ratio 0.40.

| Method | Correct | Gain, points [95%] |
| --- | --- | --- |
| `mean` | 81.7% | 0 |
| `local` | 82.3% | +0.61 [+0.16, +1.05] |
| `terrain` | 82.1% | +0.44 [+0.04, +0.88] |
| `analogue` | 82.1% | +0.41 [+0.05, +0.81] |
| `half_terrain` | 81.8% | +0.17 [−0.11, +0.47] |
| ERA5, challenger | 81.9% | +0.20 [−0.15, +0.56] |
| URMA, challenger (10 US sites) | 84.2% | +0.29 [−0.06, +0.70] |
| RDPA, challenger (8 Canadian sites) | 79.5% | +0.66 [−0.12, +1.55] |

- Terrain and analogue improve rain or dry calls by the plan's own definition. These are secondary results, and both gains are under half a point.
- Precipitation MAE: half terrain +0.01 mm (interval −0.00 to +0.02) against the mean.
- Brier score of the plain model vote: 0.111 over all leads, rising from 0.076 at day 1 to 0.147 at day 7 (`results/wet.csv`).
- Caution from the audit: automatic gauges undercatch snow, so winter rain scores are weaker evidence than temperature.

## Deviations from the plan
1. **Retries on server errors and timeouts.** The plan retried only HTTP 429. During the fetch, Open-Meteo returned 502 Bad Gateway once, and several requests timed out after 150 s. I added retries of the same query, unchanged, after 65 s, at most 3 times:
   - 502, 503 and 504 in commit d7cdac3;
   - timeouts and dropped connections in commit 8ae93a0.

   8 attempts failed and each succeeded on retry. They are counted in the ledger as 440 units reserved but not charged. This changes no query and no result, so there are no before and after numbers to report.
2. **Smoke test on partial data.** Before the fetch finished, `prepare` and `score` were run once on 12 complete stations to check the code end to end. Its output was deleted without being read, and no rule was changed afterwards.
3. **Subset label.** "12 outside step 29 pilot" has 11 sites, for the reason given under the subset table. The plan's wording is kept so the label matches the code.
4. **Paused and resumed.** The fetch was stopped on request between requests on 30 Nov and resumed later. Every cached response was reused.

## Open-Meteo use (ledger: `data/cache/no_station_winter/usage.jsonl`, git-ignored)
- **Charged:** 2,886.3 weighted calls in 72 requests, equal to the estimate for 18 stations (`winter.py cost`). The ledger also counts 440 reserved by failed attempts, for a total of 3,326.3.
- **Peaks, measured from the ledger:**

| Measure | Peak | Limit |
| --- | --- | --- |
| Rolling 24 h, this study | 2,514.3 | 2,550 |
| Rolling 24 h, this study plus summer | 4,889.4 | 4,900 |
| Rolling hour | 2,405.1 | 4,000 |
| Rolling minute | 491.8 | 500 |

- **Concurrency:** one request in flight at a time, using a file lock.
- **Repeats:** none. Every response is cached by its exact query.
- ECCC, NOAA, GeoMet and the URMA bucket are free and not counted.

## Rerun
The daily inputs (`forecasts.csv.gz`, `observations.csv.gz`, `analyses.csv.gz`) are not on main. They are on branch `audit/37-40` at commit `37d972f`; copy them in with `git checkout 37d972f -- docs/research/no_station/winter/*.csv.gz`. Then, from the repo root, `uv run python docs/research/no_station/winter/winter.py score` uses only those daily inputs and writes `results/`. Checked: with the raw cache hidden, a rerun wrote identical `results/` files.
