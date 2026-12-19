# Verdict: FAIL

Highs: PASS. Lows: FAIL.

## Pass marks: highs

Mark | Needed | Got | Verdict
:---|:---|:---|:---
1. Pooled 10% lower | MAE at least 10% lower than Plain on leads 1 to 5 and 95% CI below 0 | 1.475 C (2.655 F) to 1.311 C (2.360 F) (-11.12%), 95% CI [-0.2241, -0.1132] C ([-0.4033, -0.2038] F) | PASS
2. Three quarters of stations | better than Plain at 75% or more of stations with 20+ scored days | 71/87 (81.6%) | PASS
3. Few stations hurt | at most 1 in 20 (5%) stations over 10% worse than Plain | 2/87 (2.3%), worst +13.65% | PASS
4. Leads 1, 3 and 5 | better than Plain on each of leads 1, 3 and 5 | lead 1: 1.387 C (2.497 F) to 1.239 C (2.230 F) (-10.68%), lead 3: 1.441 C (2.593 F) to 1.295 C (2.330 F) (-10.13%), lead 5: 1.669 C (3.004 F) to 1.457 C (2.623 F) (-12.69%) | PASS

## Pass marks: lows

Mark | Needed | Got | Verdict
:---|:---|:---|:---
1. Pooled 10% lower | MAE at least 10% lower than Plain on leads 1 to 5 and 95% CI below 0 | 1.597 C (2.875 F) to 1.372 C (2.470 F) (-14.11%), 95% CI [-0.2919, -0.1777] C ([-0.5255, -0.3198] F) | PASS
2. Three quarters of stations | better than Plain at 75% or more of stations with 20+ scored days | 65/87 (74.7%) | FAIL
3. Few stations hurt | at most 1 in 20 (5%) stations over 10% worse than Plain | 3/87 (3.4%), worst +17.76% | PASS
4. Leads 1, 3 and 5 | better than Plain on each of leads 1, 3 and 5 | lead 1: 1.529 C (2.753 F) to 1.233 C (2.220 F) (-19.36%), lead 3: 1.553 C (2.796 F) to 1.337 C (2.406 F) (-13.93%), lead 5: 1.771 C (3.187 F) to 1.578 C (2.841 F) (-10.85%) | PASS

## Data counts

- Stations in list: 92
- Stations included (60+ days of both forecast and truth): 87
- Stations left out (< 60 days): 5
- Archive files read: 810 of 819 (missing: 9)
- Missing archive files by model: cma_grapes_global: 3, jma_seamless: 6

## Report only: methods pooled (leads 1 to 5)

Variable | Rows | Plain MAE | Habit only MAE | Habit change | Weighted MAE | Weighted change | Plain lean | Habit lean | Weighted lean
:---|---:|---:|---:|---:|---:|---:|---:|---:|---:
high | 22,091 | 1.475 C (2.655 F) | 1.344 C (2.419 F) | -8.88% | 1.311 C (2.360 F) | -11.12% | -0.375 C (-0.674 F) | -0.211 C (-0.380 F) | -0.162 C (-0.291 F)
low | 22,101 | 1.597 C (2.875 F) | 1.427 C (2.569 F) | -10.66% | 1.372 C (2.470 F) | -14.11% | +0.310 C (+0.559 F) | -0.470 C (-0.846 F) | -0.439 C (-0.791 F)

## Report only: by lead (1 to 7)

Variable | Lead | Rows | Plain MAE | Habit only MAE | Weighted MAE | Weighted change | Plain lean | Weighted lean
:---|---:|---:|---:|---:|---:|---:|---:|---:
high | 1 | 4,924 | 1.387 C (2.497 F) | 1.285 C (2.312 F) | 1.239 C (2.230 F) | -10.68% | +0.018 C (+0.032 F) | -0.060 C (-0.109 F)
high | 2 | 4,668 | 1.391 C (2.504 F) | 1.279 C (2.303 F) | 1.241 C (2.234 F) | -10.76% | -0.184 C (-0.331 F) | -0.117 C (-0.210 F)
high | 3 | 4,411 | 1.441 C (2.593 F) | 1.332 C (2.398 F) | 1.295 C (2.330 F) | -10.13% | -0.323 C (-0.582 F) | -0.187 C (-0.337 F)
high | 4 | 4,165 | 1.527 C (2.748 F) | 1.377 C (2.479 F) | 1.354 C (2.437 F) | -11.33% | -0.674 C (-1.213 F) | -0.207 C (-0.372 F)
high | 5 | 3,923 | 1.669 C (3.004 F) | 1.474 C (2.653 F) | 1.457 C (2.623 F) | -12.69% | -0.833 C (-1.500 F) | -0.265 C (-0.477 F)
high | 6 | 3,673 | 1.901 C (3.422 F) | 1.619 C (2.914 F) | 1.602 C (2.883 F) | -15.76% | -1.219 C (-2.195 F) | -0.333 C (-0.599 F)
high | 7 | 3,412 | 2.091 C (3.763 F) | 1.804 C (3.248 F) | 1.785 C (3.212 F) | -14.63% | -1.397 C (-2.515 F) | -0.366 C (-0.660 F)
low | 1 | 4,926 | 1.529 C (2.753 F) | 1.301 C (2.342 F) | 1.233 C (2.220 F) | -19.36% | +0.526 C (+0.947 F) | -0.354 C (-0.637 F)
low | 2 | 4,670 | 1.495 C (2.691 F) | 1.334 C (2.401 F) | 1.275 C (2.294 F) | -14.75% | +0.361 C (+0.650 F) | -0.427 C (-0.769 F)
low | 3 | 4,413 | 1.553 C (2.796 F) | 1.394 C (2.509 F) | 1.337 C (2.406 F) | -13.93% | +0.387 C (+0.696 F) | -0.437 C (-0.786 F)
low | 4 | 4,167 | 1.676 C (3.018 F) | 1.537 C (2.766 F) | 1.489 C (2.679 F) | -11.21% | +0.153 C (+0.275 F) | -0.494 C (-0.889 F)
low | 5 | 3,925 | 1.771 C (3.187 F) | 1.618 C (2.912 F) | 1.578 C (2.841 F) | -10.85% | +0.061 C (+0.110 F) | -0.506 C (-0.911 F)
low | 6 | 3,675 | 1.798 C (3.236 F) | 1.700 C (3.060 F) | 1.673 C (3.011 F) | -6.96% | +0.033 C (+0.060 F) | -0.462 C (-0.831 F)
low | 7 | 3,414 | 1.934 C (3.482 F) | 1.830 C (3.295 F) | 1.804 C (3.248 F) | -6.71% | -0.158 C (-0.284 F) | -0.500 C (-0.899 F)

## Report only: coast, inland and north groups (leads 1 to 5)

Variable | Group | Stations | Rows | Plain MAE | Habit only MAE | Weighted MAE | Weighted change | Plain lean | Weighted lean
:---|:---|---:|---:|---:|---:|---:|---:|---:|---:
high | coast | 40 | 10,229 | 1.198 C (2.156 F) | 1.055 C (1.899 F) | 1.022 C (1.840 F) | -14.67% | -0.481 C (-0.865 F) | -0.209 C (-0.376 F)
high | inland | 34 | 8,628 | 1.816 C (3.270 F) | 1.724 C (3.103 F) | 1.687 C (3.036 F) | -7.14% | -0.175 C (-0.316 F) | -0.160 C (-0.289 F)
high | north | 13 | 3,234 | 1.441 C (2.593 F) | 1.245 C (2.241 F) | 1.222 C (2.200 F) | -15.17% | -0.570 C (-1.026 F) | -0.015 C (-0.027 F)
low | coast | 40 | 10,234 | 1.248 C (2.246 F) | 1.057 C (1.903 F) | 1.001 C (1.803 F) | -19.76% | +0.154 C (+0.277 F) | -0.261 C (-0.469 F)
low | inland | 34 | 8,633 | 1.887 C (3.396 F) | 1.805 C (3.249 F) | 1.751 C (3.152 F) | -7.21% | +0.385 C (+0.694 F) | -0.741 C (-1.334 F)
low | north | 13 | 3,234 | 1.931 C (3.475 F) | 1.589 C (2.860 F) | 1.534 C (2.761 F) | -20.54% | +0.606 C (+1.091 F) | -0.199 C (-0.359 F)

## Report only: highs within 2.0 C (3.6 F)

Subset | Rows | Plain within 2 C | Habit only within 2 C | Weighted within 2 C
:---|---:|---:|---:|---:
Leads 1 to 5 pooled | 22,091 | 74.09% | 77.47% | 78.32%
Lead 1 | 4,924 | 76.40% | 78.59% | 79.79%
Lead 2 | 4,668 | 76.67% | 79.05% | 80.36%
Lead 3 | 4,411 | 75.77% | 77.56% | 78.33%
Lead 4 | 4,165 | 72.12% | 76.76% | 77.36%
Lead 5 | 3,923 | 68.34% | 74.87% | 75.07%

## Report only: scored days before Weighted beats Plain (leads 1 to 5)

Variable | Pooled first scored day | Stations beating Plain on day 1 | Stations ever beating Plain | Median first scored day | Min / Max
:---|---:|---:|---:|---:|:---
high | 1 | 59/87 | 87/87 | 1.0 | 1 / 47
low | 1 | 70/87 | 86/87 | 1.0 | 1 / 23

## Report only: borrowing from nearest other station (leads 1 to 5)

Variable | Distance bin | Stations | Rows | Plain MAE | Borrowed MAE | Borrowed vs Plain | Own Weighted MAE
:---|:---|---:|---:|---:|---:|---:|---:
high | under 10 km | 11 | 2,845 | 1.551 C (2.791 F) | 1.240 C (2.232 F) | -20.04% | 1.192 C (2.145 F)
high | 10 to 25 km | 20 | 5,245 | 1.276 C (2.297 F) | 1.259 C (2.266 F) | -1.36% | 1.088 C (1.958 F)
high | 25 to 50 km | 18 | 4,245 | 1.264 C (2.275 F) | 1.234 C (2.222 F) | -2.31% | 1.172 C (2.110 F)
high | over 50 km | 38 | 9,433 | 1.632 C (2.938 F) | 1.688 C (3.038 F) | +3.42% | 1.509 C (2.716 F)
low | under 10 km | 11 | 2,845 | 1.242 C (2.235 F) | 1.432 C (2.577 F) | +15.31% | 1.167 C (2.101 F)
low | 10 to 25 km | 20 | 5,245 | 1.316 C (2.370 F) | 1.740 C (3.132 F) | +32.17% | 1.059 C (1.906 F)
low | 25 to 50 km | 18 | 4,245 | 1.390 C (2.503 F) | 1.714 C (3.084 F) | +23.24% | 1.259 C (2.266 F)
low | over 50 km | 38 | 9,448 | 1.942 C (3.495 F) | 2.293 C (4.127 F) | +18.08% | 1.638 C (2.949 F)

Variable | Height difference | Stations | Rows | Plain MAE | Borrowed MAE | Borrowed vs Plain | Own Weighted MAE
:---|:---|---:|---:|---:|---:|---:|---:
high | under 100 m | 61 | 15,297 | 1.344 C (2.418 F) | 1.291 C (2.323 F) | -3.94% | 1.172 C (2.110 F)
high | 100 to 300 m | 20 | 5,123 | 1.682 C (3.027 F) | 1.681 C (3.026 F) | -0.03% | 1.498 C (2.696 F)
high | 300 m or more | 6 | 1,348 | 2.001 C (3.601 F) | 2.178 C (3.920 F) | +8.86% | 2.006 C (3.611 F)
low | under 100 m | 61 | 15,312 | 1.478 C (2.660 F) | 1.862 C (3.352 F) | +26.02% | 1.242 C (2.235 F)
low | 100 to 300 m | 20 | 5,123 | 1.676 C (3.016 F) | 1.968 C (3.542 F) | +17.43% | 1.532 C (2.758 F)
low | 300 m or more | 6 | 1,348 | 2.577 C (4.639 F) | 2.626 C (4.727 F) | +1.91% | 2.101 C (3.781 F)

## Report only: each station, highs (leads 1 to 5)

Station | Group | Height (m) | Scored days | Plain MAE | Weighted MAE | Change | Plain lean | Weighted lean
:---|:---|---:|---:|---:|---:|---:|---:|---:
Agassiz RCS | inland | 19 | 58 | 1.242 C (2.236 F) | 1.239 C (2.230 F) | -0.29% | -0.329 C (-0.593 F) | -0.083 C (-0.150 F)
Ashcroft | inland | 328 | 58 | 2.159 C (3.886 F) | 2.005 C (3.609 F) | -7.14% | -0.488 C (-0.879 F) | -0.481 C (-0.866 F)
Ballenas Island | coast | 15 | 58 | 0.977 C (1.759 F) | 0.966 C (1.738 F) | -1.16% | -0.395 C (-0.711 F) | -0.697 C (-1.255 F)
Bella Coola Airport | coast | 38 | 59 | 1.719 C (3.094 F) | 1.711 C (3.080 F) | -0.44% | +0.621 C (+1.118 F) | -0.129 C (-0.232 F)
Blue River CS | inland | 681 | 59 | 2.256 C (4.061 F) | 2.117 C (3.811 F) | -6.15% | +1.282 C (+2.307 F) | -0.067 C (-0.121 F)
Bonilla Island (AUT) | coast | 14 | 54 | 0.958 C (1.725 F) | 0.641 C (1.154 F) | -33.10% | -0.862 C (-1.552 F) | +0.014 C (+0.026 F)
Burns Lake Decker Lake | north | 715 | 53 | 1.430 C (2.573 F) | 1.435 C (2.583 F) | +0.36% | -0.109 C (-0.196 F) | +0.204 C (+0.368 F)
Callaghan Valley | inland | 887 | 59 | 1.193 C (2.147 F) | 0.961 C (1.730 F) | -19.41% | -0.894 C (-1.609 F) | +0.093 C (+0.167 F)
Cape St James CS | coast | 89 | 53 | 0.694 C (1.249 F) | 0.668 C (1.203 F) | -3.67% | +0.405 C (+0.729 F) | +0.249 C (+0.448 F)
Cathedral Point (AUT) | coast | 27 | 54 | 1.379 C (2.483 F) | 1.395 C (2.511 F) | +1.11% | -0.423 C (-0.761 F) | -0.701 C (-1.262 F)
Clearwater Auto | inland | 456 | 59 | 2.371 C (4.268 F) | 2.327 C (4.189 F) | -1.87% | +0.031 C (+0.056 F) | -0.204 C (-0.366 F)
Clinton | inland | 1059 | 53 | 1.716 C (3.089 F) | 1.637 C (2.946 F) | -4.61% | -0.448 C (-0.807 F) | -0.289 C (-0.520 F)
Cranbrook Airport Auto | inland | 931 | 59 | 2.047 C (3.685 F) | 2.080 C (3.744 F) | +1.60% | +0.409 C (+0.736 F) | -0.070 C (-0.126 F)
Creston Campbell Scientific | inland | 642 | 59 | 1.743 C (3.137 F) | 1.642 C (2.956 F) | -5.78% | -0.716 C (-1.288 F) | -0.345 C (-0.621 F)
Cultus Lake | inland | 46 | 59 | 1.209 C (2.176 F) | 1.196 C (2.153 F) | -1.07% | +0.171 C (+0.308 F) | +0.210 C (+0.378 F)
Cumshewa Island | coast | 18 | 55 | 0.743 C (1.338 F) | 0.586 C (1.054 F) | -21.21% | -0.630 C (-1.135 F) | -0.195 C (-0.352 F)
Dease Lake (AUT) | north | 803 | 59 | 1.686 C (3.036 F) | 1.760 C (3.167 F) | +4.34% | +0.147 C (+0.264 F) | +0.331 C (+0.595 F)
Delta Burns Bog | coast | 5 | 59 | 1.095 C (1.971 F) | 0.869 C (1.564 F) | -20.64% | -0.830 C (-1.495 F) | -0.097 C (-0.175 F)
Discovery Island | coast | 21 | 57 | 0.998 C (1.797 F) | 0.745 C (1.342 F) | -25.31% | -0.822 C (-1.479 F) | -0.194 C (-0.348 F)
Entrance Island | coast | 9 | 51 | 0.987 C (1.776 F) | 0.899 C (1.618 F) | -8.92% | -0.756 C (-1.362 F) | -0.463 C (-0.833 F)
Esquimalt Harbour | coast | 5 | 58 | 1.096 C (1.974 F) | 1.038 C (1.869 F) | -5.29% | -0.704 C (-1.266 F) | -0.636 C (-1.144 F)
Estevan Point CS | coast | 8 | 59 | 0.668 C (1.202 F) | 0.685 C (1.233 F) | +2.51% | +0.168 C (+0.303 F) | -0.232 C (-0.417 F)
Fanny Island | coast | 10 | 59 | 1.529 C (2.752 F) | 1.191 C (2.143 F) | -22.11% | -1.152 C (-2.073 F) | -1.027 C (-1.848 F)
Fort Nelson | north | 380 | 59 | 2.543 C (4.578 F) | 2.694 C (4.849 F) | +5.93% | +0.752 C (+1.354 F) | +1.063 C (+1.913 F)
Fort St James Golf Club | north | 708 | 58 | 1.912 C (3.442 F) | 1.374 C (2.473 F) | -28.15% | -1.557 C (-2.803 F) | -0.222 C (-0.400 F)
Fort St John Airport | north | 693 | 56 | 1.958 C (3.524 F) | 1.455 C (2.619 F) | -25.67% | -1.613 C (-2.904 F) | -0.241 C (-0.433 F)
Golden Airport | inland | 788 | 59 | 2.159 C (3.886 F) | 2.209 C (3.977 F) | +2.33% | +1.242 C (+2.235 F) | -0.086 C (-0.155 F)
Grey Islet (AUT) | north | 11 | 59 | 1.305 C (2.350 F) | 0.705 C (1.270 F) | -45.97% | -1.230 C (-2.214 F) | -0.419 C (-0.755 F)
Herbert Island (AUT) | coast | 15 | 59 | 0.933 C (1.680 F) | 0.822 C (1.480 F) | -11.87% | -0.754 C (-1.357 F) | -0.567 C (-1.020 F)
Holland Rock | north | 7 | 59 | 1.649 C (2.967 F) | 0.941 C (1.694 F) | -42.91% | -1.626 C (-2.927 F) | -0.612 C (-1.101 F)
Hope Airport | inland | 41 | 59 | 1.678 C (3.021 F) | 1.453 C (2.616 F) | -13.41% | +0.955 C (+1.720 F) | -0.221 C (-0.397 F)
Howe Sound - Pam Rocks | coast | 9 | 59 | 1.679 C (3.023 F) | 1.688 C (3.039 F) | +0.52% | -0.960 C (-1.728 F) | -0.709 C (-1.276 F)
Kamloops AUT | inland | 346 | 59 | 1.946 C (3.502 F) | 1.710 C (3.078 F) | -12.12% | -0.899 C (-1.619 F) | -0.509 C (-0.915 F)
Kelowna UBCO | inland | 458 | 57 | 1.657 C (2.982 F) | 1.500 C (2.700 F) | -9.47% | -0.712 C (-1.282 F) | -0.259 C (-0.467 F)
Kitimat Forest Ave | north | 106 | 58 | 1.093 C (1.967 F) | 1.069 C (1.925 F) | -2.17% | +0.082 C (+0.148 F) | -0.113 C (-0.203 F)
Langara Island RCS | north | 50 | 31 | 0.607 C (1.092 F) | 0.483 C (0.869 F) | -20.45% | +0.379 C (+0.682 F) | -0.125 C (-0.225 F)
Lillooet | inland | 240 | 38 | 1.771 C (3.188 F) | 1.730 C (3.115 F) | -2.30% | -0.338 C (-0.608 F) | -0.742 C (-1.335 F)
Lucy Island Lightstation | north | 46 | 59 | 0.990 C (1.782 F) | 0.649 C (1.168 F) | -34.46% | -0.926 C (-1.666 F) | -0.266 C (-0.480 F)
Lytton RCS | inland | 227 | 59 | 1.593 C (2.868 F) | 1.488 C (2.678 F) | -6.63% | -0.203 C (-0.365 F) | -0.400 C (-0.720 F)
Mackenzie Airport Auto | north | 696 | 55 | 1.285 C (2.313 F) | 1.200 C (2.161 F) | -6.59% | -0.703 C (-1.265 F) | +0.058 C (+0.104 F)
Merritt | inland | 592 | 59 | 2.623 C (4.722 F) | 2.382 C (4.287 F) | -9.20% | -0.970 C (-1.745 F) | -0.410 C (-0.738 F)
Nakusp Airport | inland | 513 | 57 | 1.643 C (2.957 F) | 1.549 C (2.788 F) | -5.74% | +0.696 C (+1.254 F) | -0.776 C (-1.397 F)
Nelson CS | inland | 536 | 58 | 1.490 C (2.683 F) | 1.513 C (2.723 F) | +1.52% | +0.144 C (+0.259 F) | -0.073 C (-0.131 F)
North Cowichan | coast | 47 | 58 | 1.075 C (1.936 F) | 1.100 C (1.980 F) | +2.30% | -0.497 C (-0.894 F) | +0.055 C (+0.099 F)
Ootsa Lake Skins Lake | inland | 860 | 50 | 2.212 C (3.982 F) | 1.385 C (2.493 F) | -37.38% | -1.788 C (-3.219 F) | -0.427 C (-0.769 F)
Osoyoos CS | inland | 284 | 57 | 1.591 C (2.864 F) | 1.394 C (2.510 F) | -12.37% | -0.699 C (-1.258 F) | -0.345 C (-0.620 F)
Pemberton Airport (winds) | coast | 205 | 58 | 2.077 C (3.738 F) | 1.502 C (2.703 F) | -27.69% | +1.814 C (+3.266 F) | +0.251 C (+0.451 F)
Pemberton CS | coast | 207 | 58 | 2.108 C (3.794 F) | 1.491 C (2.685 F) | -29.24% | +1.858 C (+3.344 F) | +0.405 C (+0.729 F)
Pitt Meadows CS | coast | 6 | 57 | 1.535 C (2.764 F) | 1.235 C (2.224 F) | -19.54% | -1.124 C (-2.024 F) | +0.148 C (+0.266 F)
Point Atkinson | coast | 15 | 57 | 1.501 C (2.701 F) | 1.127 C (2.029 F) | -24.90% | -1.226 C (-2.207 F) | -0.539 C (-0.970 F)
Port Alberni Airport (AUT) | coast | 78 | 57 | 1.403 C (2.526 F) | 1.365 C (2.457 F) | -2.72% | +0.326 C (+0.588 F) | +0.260 C (+0.467 F)
Port Hardy Airport | coast | 20 | 53 | 0.639 C (1.150 F) | 0.726 C (1.306 F) | +13.65% | +0.008 C (+0.014 F) | -0.408 C (-0.734 F)
Port Mellon | coast | 131 | 58 | 0.902 C (1.623 F) | 0.895 C (1.611 F) | -0.71% | -0.199 C (-0.358 F) | +0.119 C (+0.213 F)
Powell River | coast | 127 | 59 | 0.960 C (1.728 F) | 0.818 C (1.472 F) | -14.82% | -0.404 C (-0.726 F) | -0.131 C (-0.236 F)
Prince George Airport Auto | inland | 680 | 59 | 1.625 C (2.924 F) | 1.577 C (2.839 F) | -2.91% | -0.728 C (-1.310 F) | +0.037 C (+0.067 F)
Prince George Massey Auto | inland | 602 | 59 | 2.007 C (3.613 F) | 1.471 C (2.647 F) | -26.73% | -1.553 C (-2.795 F) | -0.045 C (-0.082 F)
Princeton CS | inland | 698 | 59 | 2.391 C (4.304 F) | 2.046 C (3.684 F) | -14.41% | +1.451 C (+2.611 F) | +0.966 C (+1.740 F)
Puntzi Mountain Airport (AUT) | inland | 913 | 59 | 2.530 C (4.554 F) | 2.551 C (4.591 F) | +0.82% | +0.506 C (+0.912 F) | +0.626 C (+1.127 F)
Qualicum Beach Airport | coast | 60 | 59 | 1.003 C (1.806 F) | 0.949 C (1.708 F) | -5.43% | -0.304 C (-0.547 F) | -0.254 C (-0.456 F)
Quesnel Airport Auto | inland | 544 | 59 | 1.894 C (3.409 F) | 1.909 C (3.435 F) | +0.78% | -0.305 C (-0.550 F) | -0.034 C (-0.062 F)
Race Rocks | coast | 33 | 59 | 1.343 C (2.417 F) | 1.162 C (2.091 F) | -13.48% | -0.988 C (-1.779 F) | -0.462 C (-0.832 F)
Revelstoke Airport Auto | inland | 445 | 58 | 1.693 C (3.047 F) | 1.654 C (2.978 F) | -2.27% | +0.402 C (+0.724 F) | -0.681 C (-1.227 F)
Rose Spit (AUT) | north | 8 | 59 | 0.472 C (0.850 F) | 0.525 C (0.944 F) | +11.14% | +0.032 C (+0.058 F) | +0.348 C (+0.626 F)
Saanichton Cfia | coast | 26 | 57 | 1.062 C (1.911 F) | 0.960 C (1.728 F) | -9.61% | -0.623 C (-1.121 F) | -0.207 C (-0.373 F)
Salmon Arm CS | inland | 352 | 58 | 1.783 C (3.210 F) | 1.560 C (2.808 F) | -12.51% | -0.974 C (-1.752 F) | -0.223 C (-0.402 F)
Sandheads CS | coast | 13 | 58 | 1.018 C (1.833 F) | 0.932 C (1.677 F) | -8.53% | -0.647 C (-1.164 F) | -0.385 C (-0.693 F)
Sandspit Airport Auto | coast | 11 | 58 | 0.698 C (1.257 F) | 0.633 C (1.139 F) | -9.39% | -0.365 C (-0.657 F) | +0.049 C (+0.089 F)
Sartine Island (AUT) | coast | 107 | 51 | 0.464 C (0.835 F) | 0.425 C (0.764 F) | -8.47% | +0.232 C (+0.418 F) | +0.017 C (+0.030 F)
Saturna Island | coast | 25 | 57 | 0.989 C (1.781 F) | 0.819 C (1.474 F) | -17.22% | -0.696 C (-1.253 F) | -0.158 C (-0.284 F)
Sechelt AUT | coast | 87 | 58 | 1.497 C (2.694 F) | 1.296 C (2.332 F) | -13.44% | -0.805 C (-1.449 F) | -0.410 C (-0.739 F)
Sisters Island | coast | 24 | 59 | 1.275 C (2.295 F) | 1.022 C (1.840 F) | -19.84% | -1.165 C (-2.098 F) | -0.226 C (-0.407 F)
Smithers Airport Auto | north | 520 | 56 | 1.434 C (2.582 F) | 1.301 C (2.342 F) | -9.29% | -0.614 C (-1.105 F) | -0.247 C (-0.444 F)
Solander Island (AUT) | coast | 94 | 53 | 0.542 C (0.976 F) | 0.553 C (0.996 F) | +2.08% | -0.051 C (-0.092 F) | -0.012 C (-0.021 F)
Sparwood CS | inland | 1138 | 59 | 1.887 C (3.396 F) | 1.643 C (2.957 F) | -12.93% | -0.933 C (-1.679 F) | -0.146 C (-0.263 F)
Squamish Airport | coast | 57 | 58 | 1.529 C (2.752 F) | 1.503 C (2.705 F) | -1.69% | +0.224 C (+0.404 F) | -0.069 C (-0.124 F)
Summerland CS | inland | 446 | 56 | 1.654 C (2.977 F) | 1.596 C (2.873 F) | -3.50% | -0.243 C (-0.437 F) | -0.498 C (-0.896 F)
Tatlayoko Lake RCS | inland | 877 | 53 | 2.040 C (3.671 F) | 1.978 C (3.560 F) | -3.04% | -0.444 C (-0.799 F) | -0.111 C (-0.200 F)
Vancouver Harbour CS | coast | 4 | 55 | 1.374 C (2.474 F) | 1.024 C (1.843 F) | -25.51% | -1.189 C (-2.140 F) | -0.397 C (-0.715 F)
Vancouver Sea Island Ccg | coast | 4 | 58 | 1.199 C (2.159 F) | 0.956 C (1.720 F) | -20.33% | -1.022 C (-1.839 F) | -0.239 C (-0.431 F)
Vernon Auto | inland | 484 | 58 | 1.698 C (3.056 F) | 1.702 C (3.063 F) | +0.23% | +0.119 C (+0.214 F) | +0.156 C (+0.281 F)
Victoria Gonzales CS | coast | 65 | 57 | 1.266 C (2.279 F) | 0.858 C (1.545 F) | -32.23% | -1.080 C (-1.945 F) | -0.109 C (-0.196 F)
Victoria University CS | coast | 61 | 58 | 1.241 C (2.233 F) | 0.950 C (1.710 F) | -23.43% | -0.958 C (-1.725 F) | -0.106 C (-0.191 F)
Warfield RCS | inland | 574 | 58 | 1.435 C (2.582 F) | 1.370 C (2.465 F) | -4.52% | +0.397 C (+0.715 F) | -0.233 C (-0.419 F)
West Vancouver AUT | coast | 171 | 59 | 1.724 C (3.102 F) | 1.284 C (2.310 F) | -25.53% | -1.533 C (-2.759 F) | +0.121 C (+0.217 F)
Whistler - Nesters | inland | 662 | 59 | 1.235 C (2.222 F) | 1.219 C (2.195 F) | -1.24% | -0.090 C (-0.162 F) | -0.071 C (-0.127 F)
White Rock | coast | 13 | 58 | 1.738 C (3.128 F) | 1.166 C (2.099 F) | -32.88% | -1.569 C (-2.824 F) | -0.230 C (-0.414 F)
Yoho Park | inland | 1603 | 33 | 1.435 C (2.583 F) | 1.371 C (2.467 F) | -4.49% | -0.544 C (-0.979 F) | +0.055 C (+0.099 F)

## Report only: each station, lows (leads 1 to 5)

Station | Group | Height (m) | Scored days | Plain MAE | Weighted MAE | Change | Plain lean | Weighted lean
:---|:---|---:|---:|---:|---:|---:|---:|---:
Agassiz RCS | inland | 19 | 58 | 1.236 C (2.225 F) | 1.282 C (2.307 F) | +3.69% | +0.463 C (+0.833 F) | -0.284 C (-0.511 F)
Ashcroft | inland | 328 | 58 | 1.735 C (3.124 F) | 1.750 C (3.150 F) | +0.86% | -0.057 C (-0.103 F) | -0.363 C (-0.654 F)
Ballenas Island | coast | 15 | 58 | 1.433 C (2.579 F) | 0.837 C (1.506 F) | -41.62% | -1.224 C (-2.204 F) | -0.199 C (-0.359 F)
Bella Coola Airport | coast | 38 | 59 | 1.989 C (3.580 F) | 1.717 C (3.090 F) | -13.68% | +1.204 C (+2.167 F) | -0.627 C (-1.129 F)
Blue River CS | inland | 681 | 59 | 2.129 C (3.831 F) | 2.058 C (3.704 F) | -3.32% | +0.319 C (+0.574 F) | -1.488 C (-2.679 F)
Bonilla Island (AUT) | coast | 14 | 54 | 0.676 C (1.217 F) | 0.566 C (1.020 F) | -16.21% | +0.025 C (+0.045 F) | +0.000 C (+0.000 F)
Burns Lake Decker Lake | north | 715 | 53 | 3.493 C (6.288 F) | 2.414 C (4.346 F) | -30.89% | +3.000 C (+5.400 F) | -0.232 C (-0.418 F)
Callaghan Valley | inland | 887 | 59 | 1.576 C (2.838 F) | 1.333 C (2.399 F) | -15.46% | -1.235 C (-2.222 F) | -0.935 C (-1.682 F)
Cape St James CS | coast | 89 | 53 | 1.327 C (2.389 F) | 0.644 C (1.159 F) | -51.46% | +1.295 C (+2.331 F) | -0.181 C (-0.326 F)
Cathedral Point (AUT) | coast | 27 | 54 | 1.445 C (2.601 F) | 1.165 C (2.097 F) | -19.37% | -0.943 C (-1.697 F) | +0.129 C (+0.232 F)
Clearwater Auto | inland | 456 | 59 | 2.305 C (4.150 F) | 2.009 C (3.617 F) | -12.84% | +1.247 C (+2.244 F) | -1.238 C (-2.228 F)
Clinton | inland | 1059 | 53 | 1.620 C (2.916 F) | 1.460 C (2.628 F) | -9.86% | -0.945 C (-1.702 F) | -0.506 C (-0.911 F)
Cranbrook Airport Auto | inland | 931 | 59 | 1.468 C (2.643 F) | 1.577 C (2.839 F) | +7.43% | +0.383 C (+0.690 F) | -0.589 C (-1.060 F)
Creston Campbell Scientific | inland | 642 | 59 | 1.679 C (3.022 F) | 1.228 C (2.210 F) | -26.89% | -1.327 C (-2.388 F) | -0.480 C (-0.865 F)
Cultus Lake | inland | 46 | 59 | 1.167 C (2.100 F) | 1.116 C (2.008 F) | -4.39% | +0.753 C (+1.356 F) | -0.318 C (-0.573 F)
Cumshewa Island | coast | 18 | 55 | 0.895 C (1.612 F) | 0.632 C (1.138 F) | -29.39% | -0.585 C (-1.054 F) | +0.019 C (+0.034 F)
Dease Lake (AUT) | north | 803 | 59 | 3.154 C (5.677 F) | 2.158 C (3.885 F) | -31.57% | +2.833 C (+5.100 F) | +0.524 C (+0.944 F)
Delta Burns Bog | coast | 5 | 59 | 2.364 C (4.254 F) | 1.543 C (2.777 F) | -34.72% | +2.223 C (+4.002 F) | -0.549 C (-0.988 F)
Discovery Island | coast | 21 | 57 | 0.616 C (1.109 F) | 0.503 C (0.906 F) | -18.32% | -0.406 C (-0.730 F) | -0.120 C (-0.216 F)
Entrance Island | coast | 9 | 51 | 1.103 C (1.985 F) | 0.635 C (1.143 F) | -42.44% | -0.945 C (-1.701 F) | -0.132 C (-0.238 F)
Esquimalt Harbour | coast | 5 | 58 | 0.875 C (1.575 F) | 0.826 C (1.487 F) | -5.56% | -0.502 C (-0.904 F) | -0.081 C (-0.146 F)
Estevan Point CS | coast | 8 | 59 | 0.918 C (1.652 F) | 0.762 C (1.372 F) | -16.92% | +0.706 C (+1.271 F) | -0.043 C (-0.077 F)
Fanny Island | coast | 10 | 59 | 1.866 C (3.358 F) | 0.961 C (1.730 F) | -48.49% | -1.795 C (-3.231 F) | -0.179 C (-0.322 F)
Fort Nelson | north | 380 | 59 | 2.857 C (5.142 F) | 2.547 C (4.584 F) | -10.85% | +1.994 C (+3.589 F) | +0.134 C (+0.240 F)
Fort St James Golf Club | north | 708 | 58 | 1.583 C (2.849 F) | 1.692 C (3.046 F) | +6.91% | -0.346 C (-0.623 F) | -0.489 C (-0.880 F)
Fort St John Airport | north | 693 | 56 | 1.764 C (3.175 F) | 1.878 C (3.380 F) | +6.45% | -0.010 C (-0.017 F) | +0.002 C (+0.003 F)
Golden Airport | inland | 788 | 59 | 1.833 C (3.299 F) | 2.158 C (3.885 F) | +17.76% | +0.140 C (+0.253 F) | -1.451 C (-2.613 F)
Grey Islet (AUT) | north | 11 | 59 | 1.284 C (2.311 F) | 0.730 C (1.314 F) | -43.15% | -0.977 C (-1.759 F) | -0.065 C (-0.116 F)
Herbert Island (AUT) | coast | 15 | 59 | 1.273 C (2.291 F) | 0.829 C (1.492 F) | -34.87% | -1.210 C (-2.178 F) | -0.261 C (-0.470 F)
Holland Rock | north | 7 | 59 | 1.842 C (3.316 F) | 1.005 C (1.809 F) | -45.44% | -1.778 C (-3.201 F) | -0.203 C (-0.366 F)
Hope Airport | inland | 41 | 59 | 1.250 C (2.250 F) | 1.058 C (1.905 F) | -15.34% | +0.718 C (+1.292 F) | -0.289 C (-0.520 F)
Howe Sound - Pam Rocks | coast | 9 | 59 | 0.918 C (1.653 F) | 0.848 C (1.527 F) | -7.64% | -0.310 C (-0.558 F) | +0.114 C (+0.205 F)
Kamloops AUT | inland | 346 | 59 | 1.912 C (3.442 F) | 1.873 C (3.371 F) | -2.06% | +0.350 C (+0.631 F) | -0.440 C (-0.792 F)
Kelowna UBCO | inland | 458 | 57 | 1.523 C (2.742 F) | 1.486 C (2.676 F) | -2.43% | +0.487 C (+0.876 F) | -0.996 C (-1.792 F)
Kitimat Forest Ave | north | 106 | 58 | 1.146 C (2.062 F) | 1.061 C (1.911 F) | -7.34% | +0.184 C (+0.332 F) | -0.378 C (-0.680 F)
Langara Island RCS | north | 50 | 31 | 1.714 C (3.084 F) | 0.629 C (1.132 F) | -63.29% | +1.693 C (+3.047 F) | +0.054 C (+0.098 F)
Lillooet | inland | 240 | 38 | 1.848 C (3.327 F) | 1.918 C (3.453 F) | +3.79% | +0.805 C (+1.449 F) | -0.857 C (-1.542 F)
Lucy Island Lightstation | north | 46 | 59 | 0.778 C (1.400 F) | 0.582 C (1.047 F) | -25.21% | -0.414 C (-0.745 F) | -0.169 C (-0.304 F)
Lytton RCS | inland | 227 | 59 | 1.416 C (2.549 F) | 1.485 C (2.672 F) | +4.85% | +0.315 C (+0.568 F) | -0.645 C (-1.161 F)
Mackenzie Airport Auto | north | 696 | 55 | 1.603 C (2.886 F) | 1.670 C (3.007 F) | +4.17% | +0.445 C (+0.800 F) | -0.578 C (-1.041 F)
Merritt | inland | 592 | 59 | 3.078 C (5.540 F) | 2.287 C (4.117 F) | -25.68% | +2.575 C (+4.635 F) | -0.292 C (-0.526 F)
Nakusp Airport | inland | 513 | 57 | 1.418 C (2.552 F) | 1.501 C (2.702 F) | +5.88% | +0.402 C (+0.724 F) | -1.269 C (-2.284 F)
Nelson CS | inland | 536 | 58 | 1.843 C (3.317 F) | 1.794 C (3.229 F) | -2.67% | +0.079 C (+0.141 F) | -1.340 C (-2.411 F)
North Cowichan | coast | 47 | 58 | 1.532 C (2.757 F) | 1.425 C (2.564 F) | -6.99% | +0.871 C (+1.568 F) | -0.745 C (-1.340 F)
Ootsa Lake Skins Lake | inland | 860 | 50 | 1.124 C (2.023 F) | 1.119 C (2.014 F) | -0.46% | -0.378 C (-0.680 F) | -0.230 C (-0.415 F)
Osoyoos CS | inland | 284 | 57 | 1.822 C (3.280 F) | 1.843 C (3.317 F) | +1.12% | +0.488 C (+0.878 F) | -0.807 C (-1.453 F)
Pemberton Airport (winds) | coast | 205 | 58 | 1.777 C (3.198 F) | 1.735 C (3.124 F) | -2.32% | +0.977 C (+1.758 F) | -1.339 C (-2.411 F)
Pemberton CS | coast | 207 | 58 | 1.711 C (3.079 F) | 1.677 C (3.019 F) | -1.94% | +0.900 C (+1.620 F) | -1.311 C (-2.360 F)
Pitt Meadows CS | coast | 6 | 57 | 1.087 C (1.957 F) | 1.063 C (1.913 F) | -2.21% | +0.269 C (+0.483 F) | -0.164 C (-0.296 F)
Point Atkinson | coast | 15 | 57 | 0.810 C (1.457 F) | 0.635 C (1.143 F) | -21.53% | -0.621 C (-1.118 F) | -0.104 C (-0.187 F)
Port Alberni Airport (AUT) | coast | 78 | 57 | 1.555 C (2.799 F) | 1.465 C (2.637 F) | -5.80% | +0.978 C (+1.761 F) | -0.670 C (-1.206 F)
Port Hardy Airport | coast | 20 | 53 | 1.425 C (2.565 F) | 1.359 C (2.446 F) | -4.62% | +0.716 C (+1.288 F) | -0.390 C (-0.703 F)
Port Mellon | coast | 131 | 58 | 0.826 C (1.487 F) | 0.859 C (1.546 F) | +3.91% | +0.357 C (+0.643 F) | -0.234 C (-0.422 F)
Powell River | coast | 127 | 59 | 1.515 C (2.727 F) | 1.565 C (2.817 F) | +3.32% | +0.746 C (+1.342 F) | -0.526 C (-0.946 F)
Prince George Airport Auto | inland | 680 | 59 | 2.438 C (4.388 F) | 2.370 C (4.266 F) | -2.77% | +0.752 C (+1.353 F) | -0.874 C (-1.574 F)
Prince George Massey Auto | inland | 602 | 59 | 1.860 C (3.348 F) | 1.813 C (3.263 F) | -2.56% | -0.699 C (-1.258 F) | -0.412 C (-0.742 F)
Princeton CS | inland | 698 | 59 | 2.848 C (5.126 F) | 1.730 C (3.113 F) | -39.26% | +2.759 C (+4.966 F) | -0.234 C (-0.422 F)
Puntzi Mountain Airport (AUT) | inland | 913 | 59 | 4.316 C (7.769 F) | 3.009 C (5.416 F) | -30.29% | +3.848 C (+6.926 F) | +0.528 C (+0.950 F)
Qualicum Beach Airport | coast | 60 | 59 | 1.840 C (3.312 F) | 1.356 C (2.440 F) | -26.33% | +1.563 C (+2.813 F) | -0.529 C (-0.952 F)
Quesnel Airport Auto | inland | 544 | 59 | 2.546 C (4.583 F) | 2.388 C (4.299 F) | -6.20% | +1.320 C (+2.375 F) | -0.778 C (-1.400 F)
Race Rocks | coast | 33 | 59 | 1.389 C (2.500 F) | 0.769 C (1.385 F) | -44.61% | -1.293 C (-2.327 F) | -0.116 C (-0.209 F)
Revelstoke Airport Auto | inland | 445 | 58 | 1.744 C (3.138 F) | 1.730 C (3.114 F) | -0.79% | -0.730 C (-1.315 F) | -1.187 C (-2.136 F)
Rose Spit (AUT) | north | 8 | 59 | 2.145 C (3.862 F) | 1.474 C (2.653 F) | -31.29% | +2.067 C (+3.720 F) | -0.281 C (-0.505 F)
Saanichton Cfia | coast | 26 | 57 | 1.083 C (1.949 F) | 1.091 C (1.964 F) | +0.76% | +0.259 C (+0.466 F) | +0.076 C (+0.137 F)
Salmon Arm CS | inland | 352 | 58 | 1.760 C (3.167 F) | 1.754 C (3.157 F) | -0.31% | +0.749 C (+1.349 F) | -1.231 C (-2.216 F)
Sandheads CS | coast | 13 | 58 | 0.825 C (1.485 F) | 0.721 C (1.298 F) | -12.60% | -0.424 C (-0.764 F) | +0.154 C (+0.276 F)
Sandspit Airport Auto | coast | 11 | 58 | 1.066 C (1.919 F) | 0.964 C (1.735 F) | -9.61% | +0.583 C (+1.049 F) | +0.213 C (+0.384 F)
Sartine Island (AUT) | coast | 107 | 51 | 1.638 C (2.948 F) | 0.546 C (0.983 F) | -66.67% | +1.633 C (+2.939 F) | +0.085 C (+0.153 F)
Saturna Island | coast | 25 | 57 | 0.688 C (1.238 F) | 0.710 C (1.278 F) | +3.26% | -0.086 C (-0.154 F) | +0.063 C (+0.114 F)
Sechelt AUT | coast | 87 | 58 | 1.534 C (2.761 F) | 1.341 C (2.414 F) | -12.55% | +1.171 C (+2.108 F) | -0.642 C (-1.156 F)
Sisters Island | coast | 24 | 59 | 1.341 C (2.415 F) | 0.537 C (0.966 F) | -59.98% | -1.257 C (-2.262 F) | -0.095 C (-0.171 F)
Smithers Airport Auto | north | 520 | 56 | 1.770 C (3.185 F) | 1.833 C (3.299 F) | +3.55% | -0.125 C (-0.224 F) | -0.856 C (-1.541 F)
Solander Island (AUT) | coast | 94 | 54 | 1.104 C (1.988 F) | 0.736 C (1.324 F) | -33.39% | +0.672 C (+1.210 F) | +0.113 C (+0.203 F)
Sparwood CS | inland | 1138 | 59 | 2.146 C (3.864 F) | 2.414 C (4.345 F) | +12.47% | -0.822 C (-1.480 F) | -1.408 C (-2.535 F)
Squamish Airport | coast | 57 | 58 | 1.544 C (2.779 F) | 1.544 C (2.780 F) | +0.04% | +0.973 C (+1.751 F) | -0.838 C (-1.508 F)
Summerland CS | inland | 446 | 56 | 1.180 C (2.124 F) | 1.248 C (2.247 F) | +5.78% | +0.132 C (+0.238 F) | -0.607 C (-1.092 F)
Tatlayoko Lake RCS | inland | 877 | 54 | 2.614 C (4.706 F) | 2.500 C (4.500 F) | -4.38% | +1.906 C (+3.430 F) | -0.767 C (-1.380 F)
Vancouver Harbour CS | coast | 4 | 55 | 0.878 C (1.581 F) | 0.755 C (1.359 F) | -14.07% | -0.571 C (-1.028 F) | -0.245 C (-0.441 F)
Vancouver Sea Island Ccg | coast | 4 | 58 | 1.385 C (2.493 F) | 1.153 C (2.076 F) | -16.75% | +1.002 C (+1.804 F) | -0.362 C (-0.651 F)
Vernon Auto | inland | 484 | 58 | 1.330 C (2.395 F) | 1.297 C (2.334 F) | -2.54% | +0.406 C (+0.730 F) | -0.445 C (-0.800 F)
Victoria Gonzales CS | coast | 65 | 57 | 0.866 C (1.559 F) | 0.711 C (1.280 F) | -17.91% | -0.628 C (-1.130 F) | -0.012 C (-0.021 F)
Victoria University CS | coast | 61 | 58 | 1.114 C (2.005 F) | 1.119 C (2.014 F) | +0.47% | +0.550 C (+0.991 F) | -0.305 C (-0.549 F)
Warfield RCS | inland | 574 | 58 | 1.469 C (2.645 F) | 1.399 C (2.518 F) | -4.80% | -0.726 C (-1.307 F) | -0.683 C (-1.229 F)
West Vancouver AUT | coast | 171 | 59 | 0.641 C (1.153 F) | 0.613 C (1.103 F) | -4.35% | -0.247 C (-0.445 F) | -0.068 C (-0.123 F)
Whistler - Nesters | inland | 662 | 59 | 1.469 C (2.645 F) | 1.726 C (3.106 F) | +17.44% | -0.329 C (-0.592 F) | -1.230 C (-2.213 F)
White Rock | coast | 13 | 58 | 0.948 C (1.706 F) | 0.953 C (1.715 F) | +0.55% | -0.371 C (-0.668 F) | -0.170 C (-0.306 F)
Yoho Park | inland | 1603 | 33 | 2.545 C (4.581 F) | 1.770 C (3.187 F) | -30.43% | -2.162 C (-3.891 F) | -1.274 C (-2.293 F)

## Limits

Autumn only (18 Sep to 17 Dec 2026 runs), one year, BC stations only. Missing model runs drop out on affected dates as in live scoring. Stations with fewer than 60 days of both forecast and truth are excluded. Block bootstrap samples 7-day blocks of dates kept together across stations with replacement (1,000 draws, numpy default_rng(0), 2.5 and 97.5 percentiles, pooled mean per draw), including any short final block. Decisions use unrounded values. Temperature differences in F are C x 1.8 with no +32 offset. Borrowing is report only and does not affect the verdict.

Weather data by Open-Meteo.com (CC BY 4.0) and ECCC.
