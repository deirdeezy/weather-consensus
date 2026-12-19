# Verdict: FAIL

Mark | Needed | Got | Verdict
:---|:---|:---|:---
0. Enough data | 300+ freezing rows with B > 0, 40+ dates, 6+ stations | 4492 rows, 302 dates, 11 stations | PASS
1. Closer | MAE at least 2% lower on freezing rows and 95% CI below 0 | 2.093 C (3.767 F) to 2.119 C (3.814 F) (+1.25%), 95% CI [-0.0250, 0.0744] C ([-0.0450, 0.1339] F) | FAIL
2. Both winters | lower MAE on freezing rows in each winter | 2024-25: 2.065 C (3.718 F) to 2.063 C (3.714 F) (-0.10%), 2025-26: 2.125 C (3.826 F) to 2.186 C (3.934 F) (+2.84%) | FAIL
3. Less lopsided | mean signed miss nearer to 0 on rows with S <= -2.0 C (28.4 F) | -0.215 C (-0.386 F) to +0.348 C (+0.626 F) (6602 rows) | FAIL
4. Truly cold nights | MAE no worse on station low <= -2.0 C (28.4 F) | 2.219 C (3.995 F) to 2.270 C (4.087 F) (6850 rows) | FAIL
5. Frost still called | share <= 0.0 C (32.0 F) falls by at most 2 points on station low <= 0.0 C | 87.74% to 87.74% (+0.00 points, 8890 rows) | PASS
6. No station hurt | no station with 30+ freezing rows more than 3% worse | worst of 11: VANCOUVER INTL A +10.58% | FAIL
7. Root mean square | RMS no worse on freezing rows | 2.724 C (4.903 F) to 2.773 C (4.991 F) | FAIL

## Report only: pooled all rows

Subset | Rows | Shipped MAE | Eased MAE | Change | Shipped RMS | Eased RMS | Shipped bias | Eased bias
:---|---:|---:|---:|---:|---:|---:|---:|---:
All rows | 16,215 | 1.777 C (3.199 F) | 1.791 C (3.223 F) | +0.74% | 2.331 C (4.195 F) | 2.359 C (4.246 F) | -0.107 C (-0.193 F) | +0.124 C (+0.224 F)
Freezing rows (R < 0 C / 32 F) | 8,128 | 2.093 C (3.767 F) | 2.119 C (3.814 F) | +1.25% | 2.724 C (4.903 F) | 2.773 C (4.991 F) | -0.107 C (-0.193 F) | +0.355 C (+0.639 F)

## Report only: each station

Station | Freezing rows | Shipped MAE (freezing) | Eased MAE (freezing) | Change | Shipped bias (freezing) | Eased bias (freezing) | All rows | Shipped MAE (all) | Eased MAE (all)
:---|---:|---:|---:|---:|---:|---:|---:|---:|---:
ABBOTSFORD A | 337 | 1.169 C (2.104 F) | 1.200 C (2.160 F) | +2.69% | +0.077 C (+0.139 F) | +0.310 C (+0.557 F) | 1,480 | 1.116 C (2.009 F) | 1.123 C (2.022 F)
COMOX A | 253 | 1.108 C (1.995 F) | 1.107 C (1.993 F) | -0.13% | -0.191 C (-0.344 F) | -0.165 C (-0.297 F) | 1,505 | 1.247 C (2.245 F) | 1.247 C (2.245 F)
CRANBROOK A | 1,261 | 2.059 C (3.707 F) | 2.001 C (3.603 F) | -2.82% | -0.262 C (-0.472 F) | -0.055 C (-0.099 F) | 1,440 | 2.026 C (3.647 F) | 1.975 C (3.555 F)
FORT NELSON A | 1,474 | 2.565 C (4.617 F) | 2.797 C (5.035 F) | +9.06% | -0.084 C (-0.151 F) | +1.586 C (+2.855 F) | 1,475 | 2.563 C (4.614 F) | 2.795 C (5.032 F)
FORT ST. JOHN A | 1,447 | 2.513 C (4.524 F) | 2.486 C (4.475 F) | -1.08% | -0.099 C (-0.179 F) | +0.083 C (+0.150 F) | 1,505 | 2.471 C (4.448 F) | 2.445 C (4.401 F)
KAMLOOPS A | 884 | 1.928 C (3.471 F) | 1.898 C (3.417 F) | -1.57% | -0.206 C (-0.370 F) | -0.024 C (-0.043 F) | 1,485 | 1.886 C (3.395 F) | 1.868 C (3.362 F)
PENTICTON A | 676 | 2.257 C (4.063 F) | 2.241 C (4.034 F) | -0.71% | -0.118 C (-0.212 F) | +0.136 C (+0.244 F) | 1,510 | 2.273 C (4.092 F) | 2.266 C (4.079 F)
PORT HARDY A | 250 | 1.287 C (2.317 F) | 1.310 C (2.357 F) | +1.72% | +0.152 C (+0.274 F) | +0.470 C (+0.847 F) | 1,500 | 1.377 C (2.478 F) | 1.380 C (2.484 F)
VANCOUVER INTL A | 138 | 1.559 C (2.807 F) | 1.724 C (3.103 F) | +10.58% | +0.233 C (+0.420 F) | +1.136 C (+2.045 F) | 1,445 | 1.426 C (2.567 F) | 1.442 C (2.596 F)
VICTORIA INTL A | 141 | 1.538 C (2.768 F) | 1.439 C (2.590 F) | -6.46% | +0.065 C (+0.116 F) | +0.644 C (+1.159 F) | 1,490 | 1.356 C (2.440 F) | 1.346 C (2.423 F)
WILLIAMS LAKE A | 1,267 | 1.844 C (3.319 F) | 1.841 C (3.314 F) | -0.16% | -0.055 C (-0.098 F) | -0.003 C (-0.005 F) | 1,380 | 1.810 C (3.258 F) | 1.807 C (3.253 F)

## Report only: each lead

Lead | Freezing rows | Shipped MAE (freezing) | Eased MAE (freezing) | Change | Shipped bias (freezing) | Eased bias (freezing) | All rows | Shipped MAE (all) | Eased MAE (all)
:---|---:|---:|---:|---:|---:|---:|---:|---:|---:
1 | 1,595 | 1.719 C (3.095 F) | 1.802 C (3.244 F) | +4.83% | +0.037 C (+0.066 F) | +0.633 C (+1.139 F) | 3,243 | 1.474 C (2.653 F) | 1.515 C (2.727 F)
2 | 1,622 | 1.851 C (3.333 F) | 1.930 C (3.473 F) | +4.22% | -0.045 C (-0.082 F) | +0.488 C (+0.879 F) | 3,243 | 1.582 C (2.848 F) | 1.621 C (2.918 F)
3 | 1,596 | 2.041 C (3.675 F) | 2.062 C (3.712 F) | +1.01% | -0.071 C (-0.128 F) | +0.402 C (+0.723 F) | 3,243 | 1.731 C (3.116 F) | 1.741 C (3.134 F)
4 | 1,671 | 2.283 C (4.109 F) | 2.267 C (4.080 F) | -0.69% | -0.190 C (-0.342 F) | +0.162 C (+0.292 F) | 3,243 | 1.937 C (3.487 F) | 1.929 C (3.472 F)
5 | 1,644 | 2.550 C (4.589 F) | 2.518 C (4.532 F) | -1.25% | -0.259 C (-0.466 F) | +0.103 C (+0.186 F) | 3,243 | 2.163 C (3.894 F) | 2.147 C (3.865 F)

## Report only: nights of -10.0 C (14.0 F) or lower

Subset | Rows | Shipped MAE | Eased MAE | Change | Shipped bias | Eased bias
:---|---:|---:|---:|---:|---:|---:
Station low <= -10.0 C (14.0 F) | 3,045 | 2.611 C (4.699 F) | 2.764 C (4.976 F) | +5.89% | +0.449 C (+0.809 F) | +1.296 C (+2.333 F)
Shipped low <= -10.0 C (14.0 F) | 2,955 | 2.549 C (4.588 F) | 2.634 C (4.741 F) | +3.33% | -0.264 C (-0.476 F) | +0.617 C (+1.111 F)

## Report only: rule activity

- Acted rows (R < 0 C and B > 0): 4,492 of 16,215 all rows (27.70%)
- Share of freezing rows acted on: 4,492 of 8,128 (55.27%)
- Mean adjustment on acted rows (eased minus shipped): +0.836 C (+1.505 F)
- Median adjustment on acted rows: +0.514 C (+0.926 F)
- Max adjustment on acted rows: +3.646 C (+6.562 F)
- Mean adjustment across freezing rows: +0.462 C (+0.832 F)
- Mean adjustment across all rows: +0.232 C (+0.417 F)

## Report only: seen places (seen, not evidence)

Subset (seen) | Rows | Shipped MAE | Eased MAE | Change | Shipped bias | Eased bias
:---|---:|---:|---:|---:|---:|---:
All seen rows | 27,190 | 1.191 C (2.144 F) | 1.184 C (2.130 F) | -0.64% | -0.027 C (-0.049 F) | +0.006 C (+0.011 F)
Seen freezing rows (R < 0 C / 32 F) | 2,861 | 1.684 C (3.031 F) | 1.612 C (2.902 F) | -4.28% | -0.596 C (-1.073 F) | -0.282 C (-0.508 F)
Seen shipped <= -2.0 C (28.4 F) | 2,167 | 1.865 C (3.357 F) | 1.770 C (3.186 F) | -5.10% | -0.807 C (-1.453 F) | -0.400 C (-0.721 F)

Place (seen) | Freezing rows | Shipped MAE (freezing) | Eased MAE (freezing) | Change | Rows S <= -2.0 C (28.4 F) | Shipped MAE (S <= -2 C) | Eased MAE (S <= -2 C)
:---|---:|---:|---:|---:|---:|---:|---:
Terrace A | 985 | 1.643 C (2.957 F) | 1.640 C (2.951 F) | -0.20% | 666 | 1.836 C (3.305 F) | 1.832 C (3.297 F)
kitimat | 264 | 1.728 C (3.110 F) | 1.533 C (2.759 F) | -11.27% | 194 | 1.867 C (3.361 F) | 1.595 C (2.871 F)
ottawa | 823 | 1.662 C (2.992 F) | 1.608 C (2.894 F) | -3.28% | 750 | 1.719 C (3.094 F) | 1.663 C (2.993 F)
powell-river | 225 | 1.508 C (2.714 F) | 1.463 C (2.634 F) | -2.94% | 161 | 1.582 C (2.848 F) | 1.505 C (2.708 F)
squamish | 285 | 1.971 C (3.547 F) | 1.633 C (2.939 F) | -17.14% | 297 | 2.066 C (3.718 F) | 1.743 C (3.138 F)
vancouver | 187 | 1.572 C (2.830 F) | 1.571 C (2.827 F) | -0.09% | 64 | 2.531 C (4.555 F) | 2.528 C (4.550 F)
victoria | 92 | 1.969 C (3.543 F) | 1.969 C (3.543 F) | +0.00% | 35 | 3.915 C (7.047 F) | 3.915 C (7.047 F)
yuma | 0 | n/a | n/a | n/a | 0 | n/a | n/a

## Limits

Fresh data covers winter only (1 Nov to 31 Mar, 2024-25 and 2025-26) and BC stations only (11 stations from the snow depth set, excluding Terrace A). Each winter starts with its own warm-up from 28 Aug. Seen places were used to select this rule from 12 variants and are not independent evidence. Block bootstrap samples 7-day blocks from 1 Nov of each winter with replacement (1,000 draws, numpy default_rng(0), 2.5 and 97.5 percentiles, pooled mean per draw), including short final blocks. Decisions use unrounded values. Temperature differences in F are C x 1.8 with no +32 offset.

Weather data by Open-Meteo.com (CC BY 4.0) and ECCC.

Note by the lead, 19 Dec 2026: the main numbers were recalculated separately from the row file and match. The registration's seen figures (1.918 to 1.828 C, 3,084 rows) came from a trial run over slightly longer seen date ranges than this script uses (1.865 to 1.770 C, 2,167 rows).
