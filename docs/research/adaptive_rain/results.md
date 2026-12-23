# Rain amount and chance of rain by track record

Pre-registered 23 Dec 2026 in `docs/ALGORITHM.md`. Two winters, leads 1 to 3.
**Ships: amount B2, chance C1.**


## Amount (9,921 station-days)

| Rule | Miss, all days | 10 mm or more fell | Forecast over gauge | Change, 95% interval | Worst station | Verdict |
|---|---:|---:|---:|---|---:|---|
| A0 | 1.670 mm (0.066 in) | 6.46 mm | 1.223 | +0.000 (+0.000 to +0.000) | +0.000 | live |
| B1 | 1.636 mm (0.064 in) | 6.33 mm | 1.202 | -0.035 (-0.050 to -0.020) | +0.029 | PASS |
| B2 | 1.628 mm (0.064 in) | 6.31 mm | 1.194 | -0.042 (-0.061 to -0.024) | +0.056 | PASS |

## Chance (9,921 station-days, wet 36%)

| Rule | Brier (lower is better) | Average chance said | Right side of 50% | Change, 95% interval | Worst station | Verdict |
|---|---:|---:|---:|---|---:|---|
| C0 | 0.1134 | 44% | 83.6% | +0.0000 (+0.0000 to +0.0000) | +0.0000 | live |
| C1 | 0.1101 | 43% | 84.6% | -0.0034 (-0.0044 to -0.0024) | +0.0006 | PASS |
| C5 | 0.1022 | 39% | 85.9% | -0.0112 (-0.0151 to -0.0070) | +0.0068 | FAIL |

| Station | Amount A0 | B1 | B2 | Brier C0 | C1 | C5 |
|---|---:|---:|---:|---:|---:|---:|
| Victoria Intl A | 1.73 | 1.70 | 1.70 | 0.1103 | 0.1096 | 0.1072 |
| Comox A | 2.57 | 2.52 | 2.52 | 0.1066 | 0.1049 | 0.1077 |
| Port Hardy A | 3.15 | 3.18 | 3.20 | 0.1352 | 0.1326 | 0.1275 |
| Williams Lake A | 0.80 | 0.80 | 0.79 | 0.1095 | 0.1068 | 0.1001 |
| Abbotsford A | 3.32 | 3.31 | 3.26 | 0.1049 | 0.1040 | 0.0979 |
| Vancouver Intl A | 3.21 | 2.94 | 2.91 | 0.1131 | 0.1121 | 0.1078 |
| Penticton A | 0.89 | 0.89 | 0.88 | 0.1500 | 0.1396 | 0.1027 |
| Cranbrook A | 0.64 | 0.63 | 0.62 | 0.1215 | 0.1158 | 0.1050 |
| Kamloops A | 0.64 | 0.61 | 0.59 | 0.1371 | 0.1246 | 0.0970 |
| Fort St. John A | 0.80 | 0.80 | 0.80 | 0.0690 | 0.0696 | 0.0758 |
| Fort Nelson A | 0.62 | 0.62 | 0.62 | 0.0905 | 0.0911 | 0.0958 |

Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.
