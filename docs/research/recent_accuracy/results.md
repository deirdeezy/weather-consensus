# Recent live accuracy (snapshot `72c7e33b6`)

Morning issue (`slot=morning`), last 30 target dates with truth (evening slot and all-dates window are in `summary.csv`). Units: C (1.0 C = 1.8 F), mm (25.4 mm = 1.00 in). Signed error = ours minus seen (positive = too warm).

## Key findings (worst problem first)
- Next-day lows, places with 10+ days: terrace 1.49 C (2.67 F) miss, bias -0.27 C (-0.48 F) (n=18); kitimat 1.17 C (2.10 F) miss, bias -0.69 C (-1.23 F) (n=20).
- Next-day highs, places with 10+ days: terrace 1.04 C (1.87 F) miss, bias -0.17 C (-0.30 F) (n=18); kitimat 0.87 C (1.57 F) miss, bias -0.38 C (-0.68 F) (n=20).
- Lead-1 rain/dry (wet >= 0.2 mm (0.01 in), call >= 50%): kitimat hit 100.0%, FAR 6.2%, Brier 0.056 vs wet 0.250 / dry 0.750 (n=20).
- Certainty (pooled, not independent): widest band gap is 50 to 59% (said 55.7%, saw 63.0% within 2.00 C (3.60 F), 11d, 27 rows). Sky words (GOES-18, leads 1 to 3): 19 dry-day rows matched across all places.
- Paired highs (leads 1 to 7 pooled, not independent): our weighted consensus is ahead of the plain mean, but not clearly: -0.12 C (-0.22 F) (95% CI -0.29 C (-0.53 F) to +0.07 C (+0.13 F), 20d, 294 rows).
- Too few cold days to say whether highs run warm on cold days: kitimat leads 1 to 3 at 2.0 C (35.6 F) or lower: +0.83 C (+1.50 F) (2d, 6 rows; without 16 Dec: -0.07 C (-0.12 F) (1d)); terrace leads 1 to 3 at 2.0 C (35.6 F) or lower: +0.74 C (+1.32 F) (2d, 5 rows; without 16 Dec: +0.74 C (+1.32 F) (2d)).

## 1. High and low accuracy (morning, last 30 truth dates; MAE / bias C (n))
| Place | High L1 | High L3 | High L5 | High L7 | Low L1 | Low L3 | Low L5 | Low L7 |
|-|-|-|-|-|-|-|-|-|
| Kitimat | 0.87 / -0.38 (n=20) | 0.84 / -0.21 (n=18) | 0.84 / -0.14 (n=16) | 1.63 / -0.33 (n=14) | 1.17 / -0.69 (n=20) | 1.17 / -0.59 (n=18) | 1.03 / -0.13 (n=16) | 1.43 / +0.53 (n=14) |
| Terrace | 1.04 / -0.17 (n=18) | 0.96 / +0.09 (n=16) | 1.19 / -0.13 (n=14) | 1.82 / -0.58 (n=12) | 1.49 / -0.27 (n=18) | 1.39 / -0.04 (n=16) | 1.22 / +0.06 (n=14) | 1.64 / +0.06 (n=12) |
| Lakelse Lake | no station truth | no station truth | no station truth | no station truth | no station truth | no station truth | no station truth | no station truth |
| MK Bay Marina | no station truth | no station truth | no station truth | no station truth | no station truth | no station truth | no station truth | no station truth |
| Victoria | too few (n=4) | too few (n=2) | too few (n=0) | too few (n=0) | too few (n=4) | too few (n=2) | too few (n=0) | too few (n=0) |
| Powell River | too few (n=5) | too few (n=3) | too few (n=1) | too few (n=0) | too few (n=5) | too few (n=3) | too few (n=1) | too few (n=0) |
| Squamish | too few (n=4) | too few (n=2) | too few (n=0) | too few (n=0) | too few (n=4) | too few (n=2) | too few (n=0) | too few (n=0) |
| Burnaby | too few (n=4) | too few (n=2) | too few (n=0) | too few (n=0) | too few (n=4) | too few (n=2) | too few (n=0) | too few (n=0) |
| Vancouver | too few (n=4) | too few (n=2) | too few (n=0) | too few (n=0) | too few (n=4) | too few (n=2) | too few (n=0) | too few (n=0) |
| Tsawwassen | no station truth | no station truth | no station truth | no station truth | no station truth | no station truth | no station truth | no station truth |
| Ottawa | too few (n=5) | too few (n=3) | too few (n=1) | too few (n=0) | too few (n=5) | too few (n=3) | too few (n=1) | too few (n=0) |
| Yuma | empty | empty | empty | empty | empty | empty | empty | empty |

## 2. Paired highs vs sources (leads 1 to 7 pooled, not independent; diff = ours minus other MAE, C)
| Comparator | Ours MAE | Other MAE | Diff (95% block CI, 3d) | Days (rows) |
|-| -:| -:| -:| -:|
| Plain mean | 1.09 | 1.21 | -0.12 (-0.29 to +0.07) | 20 (294) |
| CMA | 0.97 | 1.98 | -1.01 (-1.37 to -0.57) | 19 (188) |
| ECMWF AIFS | 1.09 | 1.85 | -0.76 (-1.21 to -0.28) | 20 (294) |
| ECMWF IFS | 1.09 | 1.40 | -0.31 (-0.51 to -0.10) | 20 (294) |
| ECCC GEM (HRDPS near term) | 1.09 | 1.34 | -0.25 (-0.45 to +0.04) | 20 (294) |
| NOAA GFS | 1.09 | 1.89 | -0.80 (-1.55 to -0.24) | 20 (294) |
| DWD ICON | 1.04 | 1.38 | -0.34 (-0.70 to -0.08) | 20 (276) |
| JMA | 1.09 | 1.96 | -0.87 (-1.34 to -0.55) | 20 (294) |
| Meteo-France | 0.94 | 2.32 | -1.38 (-1.86 to -1.01) | 20 (204) |
| UK Met Office | 1.03 | 1.38 | -0.36 (-0.72 to -0.13) | 20 (268) |

## 3. Warm bias check at Kitimat and Terrace (obs high <= 2.0 C (35.6 F) vs above; pooled leads, not independent)
| Place | Leads | Obs high | Signed err C (days, rows) | Without 16 Dec 2026 |
|-|-|-|-|-|
| kitimat | 1-3 | <= 2 C | too few (n=2d, 6r; raw +0.83) | too few (n=1d, 3r; raw -0.07) |
| kitimat | 1-3 | > 2 C | -0.43 (18d, 51r) | -0.43 (18d, 51r) |
| kitimat | 4-7 | <= 2 C | too few (n=2d, 8r; raw +1.40) | too few (n=1d, 4r; raw +0.57) |
| kitimat | 4-7 | > 2 C | -0.34 (15d, 54r) | -0.34 (15d, 54r) |
| terrace | 1-3 | <= 2 C | too few (n=2d, 5r; raw +0.74) | too few (n=2d, 5r; raw +0.74) |
| terrace | 1-3 | > 2 C | -0.10 (16d, 46r) | -0.10 (15d, 43r) |
| terrace | 4-7 | <= 2 C | too few (0d, 0r) | too few (0d, 0r) |
| terrace | 4-7 | > 2 C | -0.22 (15d, 54r) | -0.27 (14d, 50r) |

## 4. Rain or dry (morning; wet >= 0.2 mm (0.01 in), call >= 50%; Hit / FAR / Brier (n))
| Place | Lead 1 | Lead 3 | Lead 5 | Lead 7 | L1 wet / dry Brier |
|-|-|-|-|-|-|
| Kitimat | 100.0% / 6.2% / 0.056 (n=20) | 100.0% / 12.5% / 0.082 (n=18) | 100.0% / 13.3% / 0.116 (n=16) | 100.0% / 7.7% / 0.066 (n=14) | 0.250 / 0.750 |
| Terrace | too few (n=0) | too few (n=0) | too few (n=0) | too few (n=0) | too few (n=0) |
| Lakelse Lake | no station truth | no station truth | no station truth | no station truth | no station truth |
| MK Bay Marina | no station truth | no station truth | no station truth | no station truth | no station truth |
| Victoria | too few (n=4) | too few (n=2) | too few (n=0) | too few (n=0) | too few (n=4) |
| Powell River | too few (n=5) | too few (n=3) | too few (n=1) | too few (n=0) | too few (n=5) |
| Squamish | too few (n=4) | too few (n=2) | too few (n=0) | too few (n=0) | too few (n=4) |
| Burnaby | too few (n=4) | too few (n=2) | too few (n=0) | too few (n=0) | too few (n=4) |
| Vancouver | too few (n=4) | too few (n=2) | too few (n=0) | too few (n=0) | too few (n=4) |
| Tsawwassen | no station truth | no station truth | no station truth | no station truth | no station truth |
| Ottawa | too few (n=5) | too few (n=3) | too few (n=1) | too few (n=0) | too few (n=5) |
| Yuma | empty | empty | empty | empty | empty |

## 5. Certainty calibration (morning, within 2.00 C (3.60 F); pooled, not independent)
| Band | All places: within 2 C (days, rows) | Starting four: within 2 C (days, rows) |
|-|-|-|
| 40 to 49% | too few (3d, 3r) | too few (3d, 3r) |
| 50 to 59% | 63.0% (11d, 27r) | 63.0% (11d, 27r) |
| 60 to 69% | 69.8% (11d, 43r) | 67.5% (11d, 40r) |
| 70 to 79% | 71.6% (16d, 74r) | 73.4% (16d, 64r) |
| 80 to 89% | 92.0% (19d, 100r) | 94.2% (19d, 86r) |
| 90 to 100% | 98.8% (15d, 82r) | 97.4% (15d, 39r) |

## 6. Sky word (leads 1 to 3 vs GOES-18; dry days only; pooled is not independent)
| Place | L1 | L2 | L3 | Pooled 1 to 3 | Most common baseline (1 to 3) |
|-|-|-|-|-|-|
| Kitimat | too few (n=0) | too few (n=0) | too few (n=0) | too few (n=0) | too few |
| Terrace | too few (n=0) | too few (n=0) | too few (n=0) | too few (n=0) | too few |
| Lakelse Lake | too few (n=0) | too few (n=0) | too few (n=0) | too few (n=0) | too few |
| MK Bay Marina | too few (n=0) | too few (n=0) | too few (n=0) | too few (n=0) | too few |
| Victoria | too few (n=0) | too few (n=0) | too few (n=0) | too few (n=0) | too few |
| Powell River | too few (n=1) | too few (n=0) | too few (n=0) | too few (n=1) | too few |
| Squamish | too few (n=0) | too few (n=0) | too few (n=0) | too few (n=0) | too few |
| Burnaby | too few (n=0) | too few (n=0) | too few (n=0) | too few (n=0) | too few |
| Vancouver | too few (n=0) | too few (n=0) | too few (n=0) | too few (n=0) | too few |
| Tsawwassen | too few (n=0) | too few (n=0) | too few (n=0) | too few (n=0) | too few |
| Ottawa | too few (n=3) | too few (n=1) | too few (n=2) | too few (n=6) | too few |
| Yuma | too few (n=5) | too few (n=4) | too few (n=3) | too few (n=12) | too few |

## Limits and follow-ups
- Sample length: live record starts late Nov 2026 for the starting places and about 12 Dec 2026 for the 8 newer places. Yuma is empty; Lakelse Lake, MK Bay Marina and Tsawwassen have no station truth (sky word scored only).
- Dependence and pull timing: pooling across leads or nearby places reuses the same weather days. Individual sources in `live_scores.csv` keep the last pull of each issue date (`wxc.score.live_summary`), while morning `live_issues.csv` is issued near 13:00 UTC.
- Follow-up: Inspect cold-day high errors at Kitimat and Terrace once 10 or more cold days accrue (evidence: kitimat leads 1 to 3 at 2.0 C (35.6 F) or lower: +0.83 C (+1.50 F) (2d, 6 rows; without 16 Dec: -0.07 C (-0.12 F) (1d)); terrace leads 1 to 3 at 2.0 C (35.6 F) or lower: +0.74 C (+1.32 F) (2d, 5 rows; without 16 Dec: +0.74 C (+1.32 F) (2d))).
- Follow-up: Re-run this report after 30 full target dates accrue for the 8 newer places and Yuma (evidence: most newer places have fewer than 10 scored days and Yuma is empty).
