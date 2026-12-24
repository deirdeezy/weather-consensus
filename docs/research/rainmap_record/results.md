# Rain weights learned from ECCC's rain maps

Pre-registered 23 Dec 2026 in `docs/ALGORITHM.md`.

## A. The map against Ministry gauges: PASS

| Gauge | Days | Same side of 1 mm | Average gap | Gauge a day | Map over gauge |
|---|---:|---:|---:|---:|---:|
| Williams Lake | 496 | 92% | 0.48 mm | 0.91 mm | 0.88 |
| Grand Forks | 582 | 93% | 0.65 mm | 1.05 mm | 0.92 |
| Elkford | 580 | 88% | 0.82 mm | 1.50 mm | 0.99 |
| Endako | 599 | 88% | 0.59 mm | 1.01 mm | 0.72 |
| Attachie | 477 | 90% | 0.76 mm | 1.22 mm | 0.96 |

All five: same side on 90.2% of days.

## B. Forecasts at places with an ECCC gauge

G is the full method with the place's own gauge as its record, the best that could be hoped for.

Amount, days 1 to 5, 11,800 forecasts:

| Rule | Miss | 10 mm or more fell | Total over truth | Change, 95% interval | Worst place | Verdict |
|---|---:|---:|---:|---|---:|---|
| P0 | 3.023 mm (0.119 in) | 9.15 mm | 1.33 | +0.000 (+0.000 to +0.000) | +0.0% | live |
| M1 | 2.693 mm (0.106 in) | 8.41 mm | 1.19 | -0.330 (-0.432 to -0.237) | -3.1% | PASS |
| M2 | 2.486 mm (0.098 in) | 8.67 mm | 1.01 | -0.537 (-0.686 to -0.399) | -9.1% | PASS |
| G | 2.464 mm (0.097 in) | 8.41 mm | 1.04 | -0.559 (-0.707 to -0.422) | -7.0% | report only |

Chance, days 1 to 7, 16,506 forecasts, wet 38%:

| Rule | Brier | Right side of 50% | Change, 95% interval | Worst place | Verdict |
|---|---:|---:|---|---:|---|
| P0 | 0.1219 | 82.8% | +0.0000 (+0.0000 to +0.0000) | +0.0000 | live |
| M1 | 0.1216 | 83.2% | -0.0003 (-0.0011 to +0.0004) | +0.0005 | FAIL |
| G | 0.1214 | 83.3% | -0.0005 (-0.0013 to +0.0002) | +0.0005 | report only |

| Place | Miss P0 | Miss M1 | Miss M2 | Miss G | Brier P0 | Brier M1 | Brier G |
|---|---:|---:|---:|---:|---:|---:|---:|
| kitimat | 3.66 | 3.38 | 3.17 | 3.15 | 0.1351 | 0.1331 | 0.1316 |
| terrace | 3.20 | 2.92 | 2.51 | 2.48 | 0.1766 | 0.1750 | 0.1750 |
| squamish | 4.01 | 3.80 | 3.65 | 3.63 | 0.1049 | 0.1050 | 0.1050 |
| powell-river | 2.50 | 2.21 | 2.10 | 1.99 | 0.1233 | 0.1238 | 0.1233 |
| victoria | 1.57 | 1.52 | 1.40 | 1.46 | 0.1119 | 0.1121 | 0.1124 |
| vancouver | 3.45 | 2.64 | 2.27 | 2.25 | 0.1175 | 0.1171 | 0.1173 |

| Day | Miss P0 | Miss M1 | Miss M2 | Miss G |
|---|---:|---:|---:|---:|
| 1 | 2.33 | 2.05 | 1.88 | 1.84 |
| 2 | 2.68 | 2.33 | 2.12 | 2.08 |
| 3 | 3.09 | 2.72 | 2.46 | 2.44 |
| 4 | 3.40 | 3.07 | 2.80 | 2.81 |
| 5 | 3.62 | 3.30 | 3.17 | 3.16 |

## C. Forecasts at the Ministry gauges (decides)

Amount, days 1 to 5, 10,540 forecasts:

| Rule | Miss | 10 mm or more fell | Total over truth | Change, 95% interval | Worst place | Verdict |
|---|---:|---:|---:|---|---:|---|
| P0 | 0.995 mm (0.039 in) | 6.92 mm | 1.29 | +0.000 (+0.000 to +0.000) | +0.0% | live |
| M1 | 0.963 mm (0.038 in) | 7.02 mm | 1.23 | -0.032 (-0.045 to -0.018) | -1.1% | FAIL |
| M2 | 0.904 mm (0.036 in) | 8.09 mm | 1.08 | -0.090 (-0.115 to -0.067) | -3.0% | FAIL |
| G | 0.921 mm (0.036 in) | 7.83 mm | 1.13 | -0.073 (-0.095 to -0.051) | -3.7% | report only |

Chance, days 1 to 7, 14,742 forecasts, wet 23%:

| Rule | Brier | Right side of 50% | Change, 95% interval | Worst place | Verdict |
|---|---:|---:|---|---:|---|
| P0 | 0.1285 | 81.2% | +0.0000 (+0.0000 to +0.0000) | +0.0000 | live |
| M1 | 0.1277 | 81.8% | -0.0008 (-0.0016 to -0.0001) | +0.0004 | PASS |
| G | 0.1278 | 81.6% | -0.0007 (-0.0013 to +0.0000) | +0.0000 | report only |

| Place | Miss P0 | Miss M1 | Miss M2 | Miss G | Brier P0 | Brier M1 | Brier G |
|---|---:|---:|---:|---:|---:|---:|---:|
| Williams Lake | 0.72 | 0.70 | 0.62 | 0.65 | 0.1238 | 0.1223 | 0.1229 |
| Grand Forks | 1.06 | 1.03 | 0.92 | 0.95 | 0.1307 | 0.1301 | 0.1296 |
| Elkford | 1.19 | 1.18 | 1.15 | 1.15 | 0.1276 | 0.1267 | 0.1275 |
| Endako | 1.06 | 1.00 | 0.93 | 0.97 | 0.1424 | 0.1409 | 0.1411 |
| Attachie | 0.86 | 0.83 | 0.82 | 0.81 | 0.1124 | 0.1128 | 0.1124 |

| Day | Miss P0 | Miss M1 | Miss M2 | Miss G |
|---|---:|---:|---:|---:|
| 1 | 0.84 | 0.82 | 0.76 | 0.77 |
| 2 | 0.94 | 0.90 | 0.84 | 0.85 |
| 3 | 0.98 | 0.95 | 0.90 | 0.92 |
| 4 | 1.07 | 1.03 | 0.96 | 0.99 |
| 5 | 1.14 | 1.12 | 1.06 | 1.08 |

## Lakelse Lake against the map itself (report only)

The map judges here, so this favours M1 and M2. The saved forecasts have rain for days 1, 3 and 7 only.

Amount, days 1 to 5, 906 forecasts:

| Rule | Miss | 10 mm or more fell | Total over truth | Change, 95% interval | Worst place | Verdict |
|---|---:|---:|---:|---|---:|---|
| P0 | 2.389 mm (0.094 in) | 6.51 mm | 1.32 | +0.000 (+0.000 to +0.000) | +0.0% | live |
| M1 | 2.221 mm (0.087 in) | 6.09 mm | 1.23 | -0.169 (-0.243 to -0.098) | -7.1% | PASS |
| M2 | 1.994 mm (0.079 in) | 6.20 mm | 1.06 | -0.395 (-0.546 to -0.234) | -16.5% | PASS |

Chance, days 1 to 7, 1,359 forecasts, wet 49%:

| Rule | Brier | Right side of 50% | Change, 95% interval | Worst place | Verdict |
|---|---:|---:|---|---:|---|
| P0 | 0.1148 | 84.0% | +0.0000 (+0.0000 to +0.0000) | +0.0000 | live |
| M1 | 0.1134 | 84.2% | -0.0014 (-0.0028 to +0.0001) | -0.0014 | FAIL |

| Place | Miss P0 | Miss M1 | Miss M2 | Brier P0 | Brier M1 |
|---|---:|---:|---:|---:|---:|
| Lakelse Lake | 2.39 | 2.22 | 1.99 | 0.1148 | 0.1134 |

| Day | Miss P0 | Miss M1 | Miss M2 |
|---|---:|---:|---:|
| 1 | 2.25 | 2.01 | 1.74 |
| 3 | 2.53 | 2.43 | 2.25 |

### Only the days when Terrace airport's gauge also exists

N keeps the record at Terrace airport's gauge.

Amount, days 1 to 5, 316 forecasts:

| Rule | Miss | 10 mm or more fell | Total over truth | Change, 95% interval | Worst place | Verdict |
|---|---:|---:|---:|---|---:|---|
| P0 | 2.014 mm (0.079 in) | 5.41 mm | 1.28 | +0.000 (+0.000 to +0.000) | +0.0% | live |
| M1 | 1.970 mm (0.078 in) | 5.46 mm | 1.24 | -0.044 (-0.102 to +0.007) | -2.2% | FAIL |
| M2 | 1.698 mm (0.067 in) | 5.55 mm | 1.02 | -0.316 (-0.586 to -0.055) | -15.7% | FAIL |
| N | 1.698 mm (0.067 in) | 6.77 mm | 0.87 | -0.316 (-0.672 to +0.018) | -15.7% | report only |

Chance, days 1 to 7, 469 forecasts, wet 42%:

| Rule | Brier | Right side of 50% | Change, 95% interval | Worst place | Verdict |
|---|---:|---:|---|---:|---|
| P0 | 0.1149 | 83.8% | +0.0000 (+0.0000 to +0.0000) | +0.0000 | live |
| M1 | 0.1133 | 84.0% | -0.0015 (-0.0037 to +0.0005) | -0.0015 | FAIL |
| N | 0.1139 | 83.8% | -0.0009 (-0.0026 to +0.0006) | -0.0009 | report only |

| Place | Miss P0 | Miss M1 | Miss M2 | Miss N | Brier P0 | Brier M1 | Brier N |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lakelse Lake | 2.01 | 1.97 | 1.70 | 1.70 | 0.1149 | 0.1133 | 0.1139 |

| Day | Miss P0 | Miss M1 | Miss M2 | Miss N |
|---|---:|---:|---:|---:|
| 1 | 1.85 | 1.78 | 1.60 | 1.53 |
| 3 | 2.18 | 2.16 | 1.80 | 1.87 |

Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada, and the Open Government Licence - British Columbia.
