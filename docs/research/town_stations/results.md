# Tuned to the town (run by `backend/scripts/town_test.py`)

Average miss at the town station, °C. False single-hour readings are dropped (docs/ALGORITHM.md, second look for Burnaby).

## Squamish, at Squamish Elementary: PASS

| | Days | Now | Lean | Town method | Lean | Change | Within 2 °C, now | Town method |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| High, days 1 to 5 | 2,995 | 1.68 | +0.13 | 1.54 | +0.07 | -0.14 (-0.22 to -0.05) | 67% | 71% |
| High, day 1 | 599 | 1.44 | +0.11 | 1.30 | +0.05 | -0.14 (-0.22 to -0.05) | 75% | 79% |
| High, day 2 | 599 | 1.60 | +0.15 | 1.46 | +0.08 | -0.15 (-0.23 to -0.07) | 70% | 73% |
| High, day 3 | 599 | 1.68 | +0.13 | 1.55 | +0.06 | -0.13 (-0.22 to -0.05) | 67% | 70% |
| High, day 4 | 599 | 1.76 | +0.12 | 1.62 | +0.05 | -0.14 (-0.22 to -0.05) | 64% | 68% |
| High, day 5 | 599 | 1.91 | +0.14 | 1.78 | +0.08 | -0.13 (-0.22 to -0.04) | 60% | 63% |
| Low, days 1 to 5 | 2,995 | 1.70 | -0.81 | 1.58 | +0.01 | -0.12 (-0.21 to -0.02) | 64% | 69% |
| Low, day 1 | 599 | 1.55 | -0.80 | 1.42 | +0.02 | -0.13 (-0.22 to -0.04) | 72% | 74% |
| Low, day 2 | 599 | 1.61 | -0.80 | 1.48 | +0.02 | -0.13 (-0.23 to -0.03) | 67% | 72% |
| Low, day 3 | 599 | 1.71 | -0.81 | 1.59 | +0.01 | -0.12 (-0.22 to -0.01) | 63% | 69% |
| Low, day 4 | 599 | 1.79 | -0.83 | 1.66 | -0.00 | -0.13 (-0.23 to -0.03) | 60% | 67% |
| Low, day 5 | 599 | 1.86 | -0.82 | 1.77 | +0.02 | -0.09 (-0.19 to +0.01) | 60% | 63% |

## Burnaby, at Burnaby South: FAIL

| | Days | Now | Lean | Town method | Lean | Change | Within 2 °C, now | Town method |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| High, days 1 to 5 | 2,895 | 1.13 | +0.19 | 1.10 | +0.03 | -0.03 (-0.07 to +0.01) | 84% | 85% |
| High, day 1 | 579 | 0.93 | +0.17 | 0.90 | +0.01 | -0.03 (-0.07 to +0.01) | 91% | 91% |
| High, day 2 | 579 | 1.04 | +0.19 | 1.01 | +0.03 | -0.03 (-0.07 to +0.01) | 89% | 89% |
| High, day 3 | 579 | 1.10 | +0.17 | 1.08 | +0.01 | -0.02 (-0.06 to +0.02) | 86% | 86% |
| High, day 4 | 579 | 1.21 | +0.22 | 1.17 | +0.06 | -0.04 (-0.09 to +0.01) | 81% | 83% |
| High, day 5 | 579 | 1.38 | +0.20 | 1.35 | +0.05 | -0.03 (-0.08 to +0.01) | 75% | 76% |
| Low, days 1 to 5 | 2,895 | 1.02 | +0.12 | 1.02 | -0.00 | -0.00 (-0.05 to +0.04) | 89% | 89% |
| Low, day 1 | 579 | 0.96 | +0.10 | 0.95 | -0.01 | -0.01 (-0.06 to +0.04) | 91% | 91% |
| Low, day 2 | 579 | 0.99 | +0.12 | 0.99 | +0.00 | -0.01 (-0.06 to +0.04) | 90% | 90% |
| Low, day 3 | 579 | 1.00 | +0.12 | 1.00 | -0.00 | -0.00 (-0.06 to +0.05) | 89% | 89% |
| Low, day 4 | 579 | 1.04 | +0.12 | 1.04 | -0.00 | -0.00 (-0.05 to +0.05) | 89% | 88% |
| Low, day 5 | 579 | 1.10 | +0.13 | 1.11 | +0.01 | +0.01 (-0.05 to +0.05) | 85% | 85% |

Forecasts: Weather data by Open-Meteo.com (CC BY 4.0). Stations: Environment and Climate Change Canada; Province of British Columbia (Open Government Licence - British Columbia).
