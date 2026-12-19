# Verdict: PASS

Mark | Needed | Got | Verdict
:---|:---|:---|:---
0. Enough data | 300+ freezing rows with B > 0, 40+ dates, 3+ stations | 1335 rows, 164 dates, 4 stations | PASS
1. Closer | MAE at least 2% lower on freezing rows and 95% CI below 0 | 2.501 C (4.502 F) to 2.151 C (3.871 F) (-14.01%), 95% CI [-0.5741, -0.1463] C ([-1.0334, -0.2634] F) | PASS
2. Both winters | lower MAE on freezing rows in each winter | 2024-25: 2.615 C (4.707 F) to 2.287 C (4.116 F) (-12.55%), 2025-26: 2.360 C (4.247 F) to 1.982 C (3.567 F) (-16.02%) | PASS
3. Less lopsided | mean signed miss nearer to 0 on rows with S <= -2.0 C (28.4 F) | -1.887 C (-3.397 F) to -0.994 C (-1.790 F) (1307 rows) | PASS
4. Truly cold nights | MAE no worse on station low <= -2.0 C (28.4 F) | 2.535 C (4.563 F) to 2.267 C (4.080 F) (1150 rows) | PASS
5. Frost still called | share <= 0.0 C (32.0 F) falls by at most 2 points on station low <= 0.0 C | 79.90% to 79.90% (+0.00 points, 2020 rows) | PASS
6. No station hurt | no fresh station more than 3% worse on freezing rows, and at least 3/4 better | 4 of 4 better, worst: Pemberton CS -11.26% | PASS
7. Root mean square | RMS no worse on freezing rows | 3.117 C (5.611 F) to 2.673 C (4.812 F) | PASS

## Report only: map height check

Station | DEM elevation | ECCC elevation | Max within 10 km | High ground | Status
:---|---:|---:|---:|---:|:---
Bella Coola Airport (1060844) | 38 m (125 ft) | 36 m (119 ft) | 1821 m (5974 ft) | 1783 m (5850 ft) | KEPT
Pemberton CS (1086082) | 207 m (679 ft) | 204 m (670 ft) | 2322 m (7618 ft) | 2115 m (6939 ft) | KEPT
Hope Airport (1113543) | 37 m (121 ft) | 39 m (128 ft) | 1803 m (5915 ft) | 1766 m (5794 ft) | KEPT
Agassiz RCS (1100119) | 17 m (56 ft) | 18 m (58 ft) | 1775 m (5823 ft) | 1758 m (5768 ft) | KEPT

## Report only: each station (fresh and seen)

Station | Group | Freezing rows | Shipped MAE (freezing) | Eased MAE (freezing) | Change | Shipped bias (freezing) | Eased bias (freezing) | All rows | Shipped MAE (all) | Eased MAE (all)
:---|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:
Agassiz RCS | fresh | 172 | 2.212 C (3.982 F) | 1.902 C (3.423 F) | -14.04% | -1.292 C (-2.326 F) | -0.818 C (-1.472 F) | 1,500 | 1.319 C (2.375 F) | 1.284 C (2.310 F)
Bella Coola Airport | fresh | 575 | 2.784 C (5.011 F) | 2.305 C (4.148 F) | -17.22% | -1.850 C (-3.330 F) | -0.997 C (-1.795 F) | 1,475 | 2.333 C (4.199 F) | 2.146 C (3.863 F)
Hope Airport | fresh | 269 | 2.209 C (3.976 F) | 1.955 C (3.520 F) | -11.48% | -1.734 C (-3.121 F) | -1.360 C (-2.448 F) | 1,465 | 1.386 C (2.495 F) | 1.339 C (2.411 F)
Pemberton CS | fresh | 542 | 2.437 C (4.387 F) | 2.163 C (3.893 F) | -11.26% | -1.318 C (-2.372 F) | -0.381 C (-0.686 F) | 1,420 | 1.982 C (3.568 F) | 1.878 C (3.380 F)
Kitimat | seen (Nov to Mar) | 249 | 1.759 C (3.166 F) | 1.548 C (2.787 F) | -11.96% | -0.612 C (-1.102 F) | +0.019 C (+0.034 F) | 455 | 1.372 C (2.469 F) | 1.257 C (2.262 F)
Squamish | seen (Nov to Mar) | 278 | 1.909 C (3.436 F) | 1.583 C (2.850 F) | -17.06% | -1.434 C (-2.581 F) | -0.214 C (-0.386 F) | 1,835 | 1.524 C (2.743 F) | 1.475 C (2.654 F)
Terrace A | seen (Nov to Mar) | 985 | 1.643 C (2.957 F) | 1.640 C (2.951 F) | -0.20% | -0.469 C (-0.843 F) | -0.464 C (-0.835 F) | 1,465 | 1.476 C (2.658 F) | 1.474 C (2.654 F)

## Report only: pooled all rows (fresh)

Subset | Rows | Shipped MAE | Eased MAE | Change | Shipped RMS | Eased RMS | Shipped bias | Eased bias
:---|---:|---:|---:|---:|---:|---:|---:|---:
All rows | 5,860 | 1.752 C (3.153 F) | 1.659 C (2.985 F) | -5.32% | 2.303 C (4.146 F) | 2.150 C (3.870 F) | -0.181 C (-0.325 F) | +0.021 C (+0.037 F)
Freezing rows (R < 0 C / 32 F) | 1,558 | 2.501 C (4.502 F) | 2.151 C (3.871 F) | -14.01% | 3.117 C (5.611 F) | 2.673 C (4.812 F) | -1.583 C (-2.850 F) | -0.826 C (-1.487 F)

## Report only: each lead (fresh)

Lead | Freezing rows | Shipped MAE (freezing) | Eased MAE (freezing) | Change | Shipped bias (freezing) | Eased bias (freezing) | All rows | Shipped MAE (all) | Eased MAE (all)
:---|---:|---:|---:|---:|---:|---:|---:|---:|---:
1 | 277 | 2.335 C (4.203 F) | 2.017 C (3.630 F) | -13.63% | -1.380 C (-2.484 F) | -0.519 C (-0.934 F) | 1,172 | 1.569 C (2.824 F) | 1.494 C (2.689 F)
2 | 282 | 2.356 C (4.240 F) | 1.940 C (3.492 F) | -17.65% | -1.574 C (-2.833 F) | -0.590 C (-1.061 F) | 1,172 | 1.611 C (2.900 F) | 1.511 C (2.719 F)
3 | 271 | 2.465 C (4.436 F) | 1.995 C (3.590 F) | -19.07% | -1.613 C (-2.904 F) | -0.507 C (-0.912 F) | 1,172 | 1.687 C (3.037 F) | 1.579 C (2.841 F)
4 | 366 | 2.506 C (4.511 F) | 2.216 C (3.988 F) | -11.58% | -1.574 C (-2.834 F) | -1.062 C (-1.911 F) | 1,172 | 1.855 C (3.338 F) | 1.764 C (3.175 F)
5 | 362 | 2.763 C (4.974 F) | 2.468 C (4.442 F) | -10.70% | -1.732 C (-3.118 F) | -1.245 C (-2.242 F) | 1,172 | 2.037 C (3.667 F) | 1.946 C (3.502 F)

## Report only: nights of -10.0 C (14.0 F) or lower (fresh)

Subset | Rows | Shipped MAE | Eased MAE | Change | Shipped bias | Eased bias
:---|---:|---:|---:|---:|---:|---:
Station low <= -10.0 C (14.0 F) | 155 | 3.229 C (5.813 F) | 3.191 C (5.744 F) | -1.18% | -0.843 C (-1.517 F) | +0.824 C (+1.483 F)
Shipped low <= -10.0 C (14.0 F) | 199 | 3.828 C (6.891 F) | 2.959 C (5.327 F) | -22.69% | -3.219 C (-5.794 F) | -1.470 C (-2.646 F)

## Report only: rule activity (fresh)

- Acted rows (R < 0 C and B > 0): 1,335 of 5,860 all rows (22.78%)
- Share of freezing rows acted on: 1,335 of 1,558 (85.69%)
- Mean adjustment on acted rows (eased minus shipped): +0.884 C (+1.591 F)
- Median adjustment on acted rows: +0.666 C (+1.199 F)
- Max adjustment on acted rows: +3.254 C (+5.857 F)
- Mean adjustment across freezing rows: +0.757 C (+1.363 F)
- Mean adjustment across all rows: +0.201 C (+0.362 F)

## Limits

Fresh data covers winter only (1 Nov to 31 Mar, 2024-25 and 2025-26) and BC coastal mountain valley stations that pass the map height rule (valley floor 250 m / 820 ft or lower, high ground 900 m / 2,950 ft or more above the station within 10 km / 6 mi). Each winter starts with its own warm-up from 28 Aug. Seen places (Kitimat, Squamish and Terrace A, filtered to Nov to Mar from data/cache/cold_lows/seen.csv) were used to select the rule and are not independent evidence. Block bootstrap samples 7-day blocks from 1 Nov of each winter with replacement (1,000 draws, numpy default_rng(0), 2.5 and 97.5 percentiles, pooled mean per draw), including short final blocks. Decisions use unrounded values. Temperature differences in F are C x 1.8 with no +32 offset.

Weather data by Open-Meteo.com (CC BY 4.0) and ECCC.
