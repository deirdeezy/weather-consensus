# Accuracy scoreboard, past part (run by `backend/scripts/scoreboard.py`)

Rules: docs/ALGORITHM.md, "Accuracy scoreboard" (25 Dec 2026). Asked: 1 Nov 2024 to 20 Dec 2026, 12 stations, days 1, 2, 3 and 5 ahead. Counted: 63,581 of 74,880 (one station, day, lead, and high or low each).

- **Same days for everyone**: a row counts only when the station and every forecast below have a value.
- **NBM**: high from its 00Z run on the evening of the issue day, low from its 18Z run on the issue day. **NBM 12Z**: both from the 12Z run of the issue day, which is older than some of the runs we use.
- **Window rule**: the station's hourly temperatures must put the high between 12 and 06 UTC, the low between 00 and 18 UTC. The climate day runs from 06 to 06 UTC, so NBM's low window opens six hours before it: an evening colder than the climate day's low counts against NBM. The rules do not exclude such days.
- **Ours minus it**: difference in average miss, below zero is better for us. 95% interval from 10,000 draws of whole weeks. A win needs the whole interval below zero; a loss is one wholly above. No result is named under 90 different days.
- **Our forecast** is `temperature_consensus(joint=True)`. 5,000 of its counted values were made again with the live per-issue code (`temperature_stats`): largest gap 1e-08 °C. The easing of lows switched on for some places (`valley_lows`, `half_cooling_lows`) is not in it.
- NBM's bulletin holds whole °F, so its values carry up to 0.28 °C (0.5 °F) of rounding. The others are not rounded.

## By lead

| Day | Value | Forecast | Station days | Days | Weeks | Average miss, °C | Within 2 °C | Ours minus it, °C (95%) | Result |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | high | Our forecast | 8573 | 778 | 112 | 1.01 | 88% |  |  |
| 1 | high | NBM | 8573 | 778 | 112 | 1.22 | 82% | -0.21 (-0.24 to -0.18) | ours closer |
| 1 | high | NBM 12Z | 8573 | 778 | 112 | 1.27 | 81% | -0.26 (-0.28 to -0.23) | ours closer |
| 1 | high | Plain average | 8573 | 778 | 112 | 1.27 | 80% | -0.26 (-0.29 to -0.23) | ours closer |
| 1 | high | Best single source | 8573 | 778 | 112 | 1.24 | 82% | -0.23 (-0.26 to -0.20) | ours closer |
| 1 | low | Our forecast | 7322 | 779 | 112 | 1.20 | 82% |  |  |
| 1 | low | NBM | 7322 | 779 | 112 | 1.48 | 73% | -0.28 (-0.31 to -0.24) | ours closer |
| 1 | low | NBM 12Z | 7322 | 779 | 112 | 1.51 | 72% | -0.30 (-0.35 to -0.27) | ours closer |
| 1 | low | Plain average | 7322 | 779 | 112 | 1.56 | 72% | -0.35 (-0.41 to -0.30) | ours closer |
| 1 | low | Best single source | 7322 | 779 | 112 | 1.46 | 75% | -0.25 (-0.28 to -0.22) | ours closer |
| 2 | high | Our forecast | 8573 | 778 | 112 | 1.11 | 85% |  |  |
| 2 | high | NBM | 8573 | 778 | 112 | 1.31 | 80% | -0.20 (-0.23 to -0.17) | ours closer |
| 2 | high | NBM 12Z | 8573 | 778 | 112 | 1.37 | 77% | -0.26 (-0.29 to -0.23) | ours closer |
| 2 | high | Plain average | 8573 | 778 | 112 | 1.34 | 78% | -0.22 (-0.26 to -0.19) | ours closer |
| 2 | high | Best single source | 8573 | 778 | 112 | 1.39 | 78% | -0.28 (-0.31 to -0.25) | ours closer |
| 2 | low | Our forecast | 7322 | 779 | 112 | 1.27 | 80% |  |  |
| 2 | low | NBM | 7322 | 779 | 112 | 1.54 | 71% | -0.27 (-0.31 to -0.23) | ours closer |
| 2 | low | NBM 12Z | 7322 | 779 | 112 | 1.58 | 70% | -0.31 (-0.35 to -0.26) | ours closer |
| 2 | low | Plain average | 7322 | 779 | 112 | 1.59 | 70% | -0.32 (-0.37 to -0.26) | ours closer |
| 2 | low | Best single source | 7322 | 779 | 112 | 1.51 | 73% | -0.24 (-0.27 to -0.21) | ours closer |
| 3 | high | Our forecast | 8574 | 778 | 112 | 1.22 | 82% |  |  |
| 3 | high | NBM | 8574 | 778 | 112 | 1.43 | 75% | -0.21 (-0.24 to -0.17) | ours closer |
| 3 | high | NBM 12Z | 8574 | 778 | 112 | 1.49 | 73% | -0.27 (-0.30 to -0.23) | ours closer |
| 3 | high | Plain average | 8574 | 778 | 112 | 1.41 | 75% | -0.18 (-0.21 to -0.15) | ours closer |
| 3 | high | Best single source | 8574 | 778 | 112 | 1.53 | 74% | -0.30 (-0.34 to -0.26) | ours closer |
| 3 | low | Our forecast | 7322 | 779 | 112 | 1.37 | 77% |  |  |
| 3 | low | NBM | 7322 | 779 | 112 | 1.63 | 68% | -0.25 (-0.30 to -0.21) | ours closer |
| 3 | low | NBM 12Z | 7322 | 779 | 112 | 1.67 | 67% | -0.29 (-0.34 to -0.25) | ours closer |
| 3 | low | Plain average | 7322 | 779 | 112 | 1.69 | 67% | -0.32 (-0.37 to -0.26) | ours closer |
| 3 | low | Best single source | 7322 | 779 | 112 | 1.66 | 70% | -0.29 (-0.33 to -0.25) | ours closer |
| 5 | high | Our forecast | 8573 | 778 | 112 | 1.57 | 71% |  |  |
| 5 | high | NBM | 8573 | 778 | 112 | 1.74 | 66% | -0.17 (-0.22 to -0.12) | ours closer |
| 5 | high | NBM 12Z | 8573 | 778 | 112 | 1.85 | 64% | -0.27 (-0.32 to -0.22) | ours closer |
| 5 | high | Plain average | 8573 | 778 | 112 | 1.71 | 66% | -0.14 (-0.18 to -0.10) | ours closer |
| 5 | high | Best single source | 8573 | 778 | 112 | 1.91 | 64% | -0.34 (-0.38 to -0.29) | ours closer |
| 5 | low | Our forecast | 7322 | 779 | 112 | 1.68 | 67% |  |  |
| 5 | low | NBM | 7322 | 779 | 112 | 1.83 | 63% | -0.15 (-0.20 to -0.10) | ours closer |
| 5 | low | NBM 12Z | 7322 | 779 | 112 | 1.88 | 61% | -0.19 (-0.24 to -0.15) | ours closer |
| 5 | low | Plain average | 7322 | 779 | 112 | 1.90 | 62% | -0.21 (-0.26 to -0.16) | ours closer |
| 5 | low | Best single source | 7322 | 779 | 112 | 2.04 | 61% | -0.36 (-0.41 to -0.31) | ours closer |

## By station

| Station | Day | Value | Forecast | Station days | Days | Weeks | Average miss, °C | Within 2 °C | Ours minus it, °C (95%) | Result |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1018621 | 1 | high | Our forecast | 731 | 731 | 112 | 0.92 | 91% |  |  |
| 1018621 | 1 | high | NBM | 731 | 731 | 112 | 1.14 | 84% | -0.22 (-0.28 to -0.17) | ours closer |
| 1018621 | 1 | high | NBM 12Z | 731 | 731 | 112 | 1.17 | 83% | -0.25 (-0.31 to -0.20) | ours closer |
| 1018621 | 1 | high | Plain average | 731 | 731 | 112 | 1.03 | 87% | -0.11 (-0.18 to -0.05) | ours closer |
| 1018621 | 1 | high | Best single source | 731 | 731 | 112 | 1.06 | 87% | -0.14 (-0.20 to -0.08) | ours closer |
| 1018621 | 1 | low | Our forecast | 606 | 606 | 112 | 1.03 | 89% |  |  |
| 1018621 | 1 | low | NBM | 606 | 606 | 112 | 1.43 | 75% | -0.40 (-0.49 to -0.31) | ours closer |
| 1018621 | 1 | low | NBM 12Z | 606 | 606 | 112 | 1.45 | 74% | -0.42 (-0.51 to -0.32) | ours closer |
| 1018621 | 1 | low | Plain average | 606 | 606 | 112 | 1.48 | 71% | -0.45 (-0.56 to -0.33) | ours closer |
| 1018621 | 1 | low | Best single source | 606 | 606 | 112 | 1.31 | 77% | -0.28 (-0.36 to -0.19) | ours closer |
| 1018621 | 2 | high | Our forecast | 731 | 731 | 112 | 1.03 | 87% |  |  |
| 1018621 | 2 | high | NBM | 731 | 731 | 112 | 1.21 | 81% | -0.18 (-0.25 to -0.12) | ours closer |
| 1018621 | 2 | high | NBM 12Z | 731 | 731 | 112 | 1.25 | 80% | -0.23 (-0.29 to -0.16) | ours closer |
| 1018621 | 2 | high | Plain average | 731 | 731 | 112 | 1.13 | 84% | -0.10 (-0.18 to -0.03) | ours closer |
| 1018621 | 2 | high | Best single source | 731 | 731 | 112 | 1.15 | 84% | -0.12 (-0.18 to -0.06) | ours closer |
| 1018621 | 2 | low | Our forecast | 606 | 606 | 112 | 1.14 | 84% |  |  |
| 1018621 | 2 | low | NBM | 606 | 606 | 112 | 1.47 | 72% | -0.33 (-0.42 to -0.24) | ours closer |
| 1018621 | 2 | low | NBM 12Z | 606 | 606 | 112 | 1.50 | 71% | -0.36 (-0.45 to -0.28) | ours closer |
| 1018621 | 2 | low | Plain average | 606 | 606 | 112 | 1.58 | 65% | -0.44 (-0.56 to -0.32) | ours closer |
| 1018621 | 2 | low | Best single source | 606 | 606 | 112 | 1.37 | 76% | -0.23 (-0.33 to -0.13) | ours closer |
| 1018621 | 3 | high | Our forecast | 731 | 731 | 112 | 1.11 | 85% |  |  |
| 1018621 | 3 | high | NBM | 731 | 731 | 112 | 1.29 | 78% | -0.18 (-0.25 to -0.11) | ours closer |
| 1018621 | 3 | high | NBM 12Z | 731 | 731 | 112 | 1.31 | 78% | -0.21 (-0.28 to -0.13) | ours closer |
| 1018621 | 3 | high | Plain average | 731 | 731 | 112 | 1.18 | 83% | -0.07 (-0.14 to -0.00) | ours closer |
| 1018621 | 3 | high | Best single source | 731 | 731 | 112 | 1.33 | 80% | -0.22 (-0.30 to -0.14) | ours closer |
| 1018621 | 3 | low | Our forecast | 606 | 606 | 112 | 1.21 | 82% |  |  |
| 1018621 | 3 | low | NBM | 606 | 606 | 112 | 1.50 | 70% | -0.29 (-0.39 to -0.20) | ours closer |
| 1018621 | 3 | low | NBM 12Z | 606 | 606 | 112 | 1.54 | 69% | -0.33 (-0.43 to -0.23) | ours closer |
| 1018621 | 3 | low | Plain average | 606 | 606 | 112 | 1.71 | 61% | -0.49 (-0.63 to -0.36) | ours closer |
| 1018621 | 3 | low | Best single source | 606 | 606 | 112 | 1.49 | 74% | -0.28 (-0.40 to -0.16) | ours closer |
| 1018621 | 5 | high | Our forecast | 731 | 731 | 112 | 1.36 | 77% |  |  |
| 1018621 | 5 | high | NBM | 731 | 731 | 112 | 1.47 | 74% | -0.11 (-0.18 to -0.04) | ours closer |
| 1018621 | 5 | high | NBM 12Z | 731 | 731 | 112 | 1.53 | 71% | -0.17 (-0.25 to -0.09) | ours closer |
| 1018621 | 5 | high | Plain average | 731 | 731 | 112 | 1.41 | 76% | -0.05 (-0.12 to +0.01) | not certain |
| 1018621 | 5 | high | Best single source | 731 | 731 | 112 | 1.58 | 72% | -0.22 (-0.33 to -0.12) | ours closer |
| 1018621 | 5 | low | Our forecast | 606 | 606 | 112 | 1.44 | 72% |  |  |
| 1018621 | 5 | low | NBM | 606 | 606 | 112 | 1.61 | 67% | -0.18 (-0.28 to -0.08) | ours closer |
| 1018621 | 5 | low | NBM 12Z | 606 | 606 | 112 | 1.64 | 66% | -0.20 (-0.31 to -0.10) | ours closer |
| 1018621 | 5 | low | Plain average | 606 | 606 | 112 | 1.79 | 61% | -0.36 (-0.48 to -0.23) | ours closer |
| 1018621 | 5 | low | Best single source | 606 | 606 | 112 | 1.83 | 61% | -0.39 (-0.49 to -0.29) | ours closer |
| 1021830 | 1 | high | Our forecast | 737 | 737 | 112 | 0.81 | 93% |  |  |
| 1021830 | 1 | high | NBM | 737 | 737 | 112 | 1.01 | 88% | -0.20 (-0.26 to -0.14) | ours closer |
| 1021830 | 1 | high | NBM 12Z | 737 | 737 | 112 | 1.05 | 88% | -0.24 (-0.30 to -0.18) | ours closer |
| 1021830 | 1 | high | Plain average | 737 | 737 | 112 | 1.04 | 89% | -0.22 (-0.28 to -0.17) | ours closer |
| 1021830 | 1 | high | Best single source | 737 | 737 | 112 | 1.04 | 88% | -0.23 (-0.29 to -0.17) | ours closer |
| 1021830 | 1 | low | Our forecast | 633 | 633 | 112 | 0.92 | 91% |  |  |
| 1021830 | 1 | low | NBM | 633 | 633 | 112 | 1.27 | 79% | -0.35 (-0.43 to -0.27) | ours closer |
| 1021830 | 1 | low | NBM 12Z | 633 | 633 | 112 | 1.29 | 78% | -0.37 (-0.45 to -0.29) | ours closer |
| 1021830 | 1 | low | Plain average | 633 | 633 | 112 | 0.95 | 92% | -0.04 (-0.07 to -0.00) | ours closer |
| 1021830 | 1 | low | Best single source | 633 | 633 | 112 | 1.15 | 85% | -0.23 (-0.29 to -0.17) | ours closer |
| 1021830 | 2 | high | Our forecast | 737 | 737 | 112 | 0.90 | 91% |  |  |
| 1021830 | 2 | high | NBM | 737 | 737 | 112 | 1.07 | 86% | -0.17 (-0.23 to -0.10) | ours closer |
| 1021830 | 2 | high | NBM 12Z | 737 | 737 | 112 | 1.14 | 84% | -0.24 (-0.31 to -0.17) | ours closer |
| 1021830 | 2 | high | Plain average | 737 | 737 | 112 | 1.10 | 86% | -0.20 (-0.26 to -0.14) | ours closer |
| 1021830 | 2 | high | Best single source | 737 | 737 | 112 | 1.15 | 85% | -0.25 (-0.32 to -0.17) | ours closer |
| 1021830 | 2 | low | Our forecast | 633 | 633 | 112 | 1.04 | 87% |  |  |
| 1021830 | 2 | low | NBM | 633 | 633 | 112 | 1.32 | 76% | -0.28 (-0.36 to -0.21) | ours closer |
| 1021830 | 2 | low | NBM 12Z | 633 | 633 | 112 | 1.36 | 75% | -0.32 (-0.40 to -0.24) | ours closer |
| 1021830 | 2 | low | Plain average | 633 | 633 | 112 | 1.04 | 88% | -0.00 (-0.04 to +0.03) | not certain |
| 1021830 | 2 | low | Best single source | 633 | 633 | 112 | 1.25 | 81% | -0.22 (-0.31 to -0.13) | ours closer |
| 1021830 | 3 | high | Our forecast | 737 | 737 | 112 | 1.00 | 87% |  |  |
| 1021830 | 3 | high | NBM | 737 | 737 | 112 | 1.17 | 83% | -0.16 (-0.23 to -0.10) | ours closer |
| 1021830 | 3 | high | NBM 12Z | 737 | 737 | 112 | 1.21 | 82% | -0.21 (-0.27 to -0.15) | ours closer |
| 1021830 | 3 | high | Plain average | 737 | 737 | 112 | 1.16 | 82% | -0.15 (-0.21 to -0.09) | ours closer |
| 1021830 | 3 | high | Best single source | 737 | 737 | 112 | 1.19 | 83% | -0.18 (-0.25 to -0.11) | ours closer |
| 1021830 | 3 | low | Our forecast | 633 | 633 | 112 | 1.10 | 85% |  |  |
| 1021830 | 3 | low | NBM | 633 | 633 | 112 | 1.41 | 74% | -0.31 (-0.39 to -0.24) | ours closer |
| 1021830 | 3 | low | NBM 12Z | 633 | 633 | 112 | 1.43 | 73% | -0.33 (-0.41 to -0.25) | ours closer |
| 1021830 | 3 | low | Plain average | 633 | 633 | 112 | 1.11 | 85% | -0.01 (-0.05 to +0.03) | not certain |
| 1021830 | 3 | low | Best single source | 633 | 633 | 112 | 1.34 | 77% | -0.24 (-0.33 to -0.16) | ours closer |
| 1021830 | 5 | high | Our forecast | 737 | 737 | 112 | 1.23 | 82% |  |  |
| 1021830 | 5 | high | NBM | 737 | 737 | 112 | 1.38 | 77% | -0.16 (-0.23 to -0.08) | ours closer |
| 1021830 | 5 | high | NBM 12Z | 737 | 737 | 112 | 1.47 | 75% | -0.24 (-0.32 to -0.16) | ours closer |
| 1021830 | 5 | high | Plain average | 737 | 737 | 112 | 1.39 | 77% | -0.16 (-0.24 to -0.08) | ours closer |
| 1021830 | 5 | high | Best single source | 737 | 737 | 112 | 1.53 | 75% | -0.30 (-0.39 to -0.21) | ours closer |
| 1021830 | 5 | low | Our forecast | 633 | 633 | 112 | 1.37 | 76% |  |  |
| 1021830 | 5 | low | NBM | 633 | 633 | 112 | 1.52 | 71% | -0.15 (-0.23 to -0.07) | ours closer |
| 1021830 | 5 | low | NBM 12Z | 633 | 633 | 112 | 1.55 | 70% | -0.18 (-0.27 to -0.10) | ours closer |
| 1021830 | 5 | low | Plain average | 633 | 633 | 112 | 1.37 | 76% | -0.00 (-0.06 to +0.06) | not certain |
| 1021830 | 5 | low | Best single source | 633 | 633 | 112 | 1.61 | 73% | -0.24 (-0.35 to -0.14) | ours closer |
| 1026271 | 1 | high | Our forecast | 745 | 745 | 112 | 0.75 | 95% |  |  |
| 1026271 | 1 | high | NBM | 745 | 745 | 112 | 0.93 | 91% | -0.18 (-0.23 to -0.13) | ours closer |
| 1026271 | 1 | high | NBM 12Z | 745 | 745 | 112 | 0.97 | 90% | -0.21 (-0.26 to -0.16) | ours closer |
| 1026271 | 1 | high | Plain average | 745 | 745 | 112 | 0.85 | 92% | -0.09 (-0.13 to -0.06) | ours closer |
| 1026271 | 1 | high | Best single source | 745 | 745 | 112 | 0.95 | 91% | -0.19 (-0.25 to -0.13) | ours closer |
| 1026271 | 1 | low | Our forecast | 593 | 593 | 112 | 1.12 | 84% |  |  |
| 1026271 | 1 | low | NBM | 593 | 593 | 112 | 1.52 | 71% | -0.40 (-0.49 to -0.32) | ours closer |
| 1026271 | 1 | low | NBM 12Z | 593 | 593 | 112 | 1.53 | 72% | -0.41 (-0.49 to -0.32) | ours closer |
| 1026271 | 1 | low | Plain average | 593 | 593 | 112 | 1.48 | 68% | -0.36 (-0.47 to -0.25) | ours closer |
| 1026271 | 1 | low | Best single source | 593 | 593 | 112 | 1.37 | 77% | -0.25 (-0.33 to -0.18) | ours closer |
| 1026271 | 2 | high | Our forecast | 745 | 745 | 112 | 0.84 | 93% |  |  |
| 1026271 | 2 | high | NBM | 745 | 745 | 112 | 1.00 | 90% | -0.16 (-0.21 to -0.11) | ours closer |
| 1026271 | 2 | high | NBM 12Z | 745 | 745 | 112 | 1.04 | 87% | -0.20 (-0.25 to -0.14) | ours closer |
| 1026271 | 2 | high | Plain average | 745 | 745 | 112 | 0.93 | 89% | -0.09 (-0.14 to -0.04) | ours closer |
| 1026271 | 2 | high | Best single source | 745 | 745 | 112 | 1.03 | 88% | -0.19 (-0.24 to -0.13) | ours closer |
| 1026271 | 2 | low | Our forecast | 593 | 593 | 112 | 1.21 | 83% |  |  |
| 1026271 | 2 | low | NBM | 593 | 593 | 112 | 1.58 | 70% | -0.37 (-0.46 to -0.28) | ours closer |
| 1026271 | 2 | low | NBM 12Z | 593 | 593 | 112 | 1.59 | 69% | -0.38 (-0.47 to -0.28) | ours closer |
| 1026271 | 2 | low | Plain average | 593 | 593 | 112 | 1.56 | 67% | -0.34 (-0.45 to -0.23) | ours closer |
| 1026271 | 2 | low | Best single source | 593 | 593 | 112 | 1.48 | 71% | -0.27 (-0.34 to -0.19) | ours closer |
| 1026271 | 3 | high | Our forecast | 745 | 745 | 112 | 0.93 | 90% |  |  |
| 1026271 | 3 | high | NBM | 745 | 745 | 112 | 1.07 | 88% | -0.14 (-0.20 to -0.08) | ours closer |
| 1026271 | 3 | high | NBM 12Z | 745 | 745 | 112 | 1.11 | 86% | -0.18 (-0.24 to -0.12) | ours closer |
| 1026271 | 3 | high | Plain average | 745 | 745 | 112 | 0.98 | 88% | -0.05 (-0.09 to -0.01) | ours closer |
| 1026271 | 3 | high | Best single source | 745 | 745 | 112 | 1.10 | 86% | -0.17 (-0.24 to -0.09) | ours closer |
| 1026271 | 3 | low | Our forecast | 593 | 593 | 112 | 1.32 | 77% |  |  |
| 1026271 | 3 | low | NBM | 593 | 593 | 112 | 1.66 | 66% | -0.33 (-0.43 to -0.24) | ours closer |
| 1026271 | 3 | low | NBM 12Z | 593 | 593 | 112 | 1.68 | 65% | -0.36 (-0.45 to -0.26) | ours closer |
| 1026271 | 3 | low | Plain average | 593 | 593 | 112 | 1.67 | 64% | -0.35 (-0.46 to -0.23) | ours closer |
| 1026271 | 3 | low | Best single source | 593 | 593 | 112 | 1.60 | 69% | -0.27 (-0.36 to -0.18) | ours closer |
| 1026271 | 5 | high | Our forecast | 745 | 745 | 112 | 1.18 | 84% |  |  |
| 1026271 | 5 | high | NBM | 745 | 745 | 112 | 1.24 | 81% | -0.07 (-0.13 to -0.01) | ours closer |
| 1026271 | 5 | high | NBM 12Z | 745 | 745 | 112 | 1.29 | 79% | -0.11 (-0.19 to -0.04) | ours closer |
| 1026271 | 5 | high | Plain average | 745 | 745 | 112 | 1.20 | 82% | -0.03 (-0.08 to +0.02) | not certain |
| 1026271 | 5 | high | Best single source | 745 | 745 | 112 | 1.34 | 80% | -0.17 (-0.26 to -0.07) | ours closer |
| 1026271 | 5 | low | Our forecast | 593 | 593 | 112 | 1.52 | 71% |  |  |
| 1026271 | 5 | low | NBM | 593 | 593 | 112 | 1.82 | 60% | -0.29 (-0.38 to -0.20) | ours closer |
| 1026271 | 5 | low | NBM 12Z | 593 | 593 | 112 | 1.86 | 59% | -0.33 (-0.43 to -0.23) | ours closer |
| 1026271 | 5 | low | Plain average | 593 | 593 | 112 | 1.68 | 64% | -0.16 (-0.25 to -0.07) | ours closer |
| 1026271 | 5 | low | Best single source | 593 | 593 | 112 | 1.79 | 65% | -0.26 (-0.36 to -0.17) | ours closer |
| 1064324 | 1 | high | Our forecast | 699 | 699 | 112 | 0.95 | 93% |  |  |
| 1064324 | 1 | high | NBM | 699 | 699 | 112 | 1.21 | 83% | -0.26 (-0.32 to -0.20) | ours closer |
| 1064324 | 1 | high | NBM 12Z | 699 | 699 | 112 | 1.27 | 81% | -0.32 (-0.38 to -0.25) | ours closer |
| 1064324 | 1 | high | Plain average | 699 | 699 | 112 | 1.20 | 84% | -0.25 (-0.32 to -0.17) | ours closer |
| 1064324 | 1 | high | Best single source | 699 | 699 | 112 | 1.19 | 82% | -0.24 (-0.32 to -0.15) | ours closer |
| 1064324 | 1 | low | Our forecast | 601 | 601 | 112 | 1.08 | 88% |  |  |
| 1064324 | 1 | low | NBM | 601 | 601 | 112 | 1.32 | 78% | -0.24 (-0.32 to -0.16) | ours closer |
| 1064324 | 1 | low | NBM 12Z | 601 | 601 | 112 | 1.34 | 76% | -0.26 (-0.34 to -0.18) | ours closer |
| 1064324 | 1 | low | Plain average | 601 | 601 | 112 | 1.31 | 77% | -0.23 (-0.31 to -0.15) | ours closer |
| 1064324 | 1 | low | Best single source | 601 | 601 | 112 | 1.21 | 84% | -0.13 (-0.26 to -0.02) | ours closer |
| 1064324 | 2 | high | Our forecast | 699 | 699 | 112 | 1.07 | 88% |  |  |
| 1064324 | 2 | high | NBM | 699 | 699 | 112 | 1.30 | 81% | -0.23 (-0.28 to -0.18) | ours closer |
| 1064324 | 2 | high | NBM 12Z | 699 | 699 | 112 | 1.39 | 77% | -0.32 (-0.38 to -0.26) | ours closer |
| 1064324 | 2 | high | Plain average | 699 | 699 | 112 | 1.27 | 81% | -0.20 (-0.27 to -0.13) | ours closer |
| 1064324 | 2 | high | Best single source | 699 | 699 | 112 | 1.41 | 76% | -0.34 (-0.43 to -0.26) | ours closer |
| 1064324 | 2 | low | Our forecast | 601 | 601 | 112 | 1.11 | 86% |  |  |
| 1064324 | 2 | low | NBM | 601 | 601 | 112 | 1.38 | 74% | -0.26 (-0.35 to -0.18) | ours closer |
| 1064324 | 2 | low | NBM 12Z | 601 | 601 | 112 | 1.39 | 74% | -0.28 (-0.37 to -0.19) | ours closer |
| 1064324 | 2 | low | Plain average | 601 | 601 | 112 | 1.38 | 75% | -0.27 (-0.37 to -0.18) | ours closer |
| 1064324 | 2 | low | Best single source | 601 | 601 | 112 | 1.35 | 79% | -0.24 (-0.35 to -0.13) | ours closer |
| 1064324 | 3 | high | Our forecast | 699 | 699 | 112 | 1.19 | 84% |  |  |
| 1064324 | 3 | high | NBM | 699 | 699 | 112 | 1.45 | 75% | -0.26 (-0.32 to -0.21) | ours closer |
| 1064324 | 3 | high | NBM 12Z | 699 | 699 | 112 | 1.54 | 72% | -0.35 (-0.42 to -0.28) | ours closer |
| 1064324 | 3 | high | Plain average | 699 | 699 | 112 | 1.35 | 77% | -0.16 (-0.23 to -0.09) | ours closer |
| 1064324 | 3 | high | Best single source | 699 | 699 | 112 | 1.56 | 72% | -0.37 (-0.47 to -0.27) | ours closer |
| 1064324 | 3 | low | Our forecast | 601 | 601 | 112 | 1.18 | 84% |  |  |
| 1064324 | 3 | low | NBM | 601 | 601 | 112 | 1.42 | 74% | -0.25 (-0.33 to -0.17) | ours closer |
| 1064324 | 3 | low | NBM 12Z | 601 | 601 | 112 | 1.47 | 72% | -0.30 (-0.38 to -0.21) | ours closer |
| 1064324 | 3 | low | Plain average | 601 | 601 | 112 | 1.48 | 71% | -0.30 (-0.41 to -0.20) | ours closer |
| 1064324 | 3 | low | Best single source | 601 | 601 | 112 | 1.46 | 76% | -0.29 (-0.42 to -0.15) | ours closer |
| 1064324 | 5 | high | Our forecast | 699 | 699 | 112 | 1.57 | 71% |  |  |
| 1064324 | 5 | high | NBM | 699 | 699 | 112 | 1.77 | 65% | -0.20 (-0.30 to -0.11) | ours closer |
| 1064324 | 5 | high | NBM 12Z | 699 | 699 | 112 | 1.92 | 60% | -0.35 (-0.46 to -0.25) | ours closer |
| 1064324 | 5 | high | Plain average | 699 | 699 | 112 | 1.63 | 68% | -0.06 (-0.13 to +0.01) | not certain |
| 1064324 | 5 | high | Best single source | 699 | 699 | 112 | 1.95 | 62% | -0.39 (-0.51 to -0.26) | ours closer |
| 1064324 | 5 | low | Our forecast | 601 | 601 | 112 | 1.46 | 74% |  |  |
| 1064324 | 5 | low | NBM | 601 | 601 | 112 | 1.54 | 69% | -0.08 (-0.17 to +0.01) | not certain |
| 1064324 | 5 | low | NBM 12Z | 601 | 601 | 112 | 1.60 | 68% | -0.14 (-0.23 to -0.05) | ours closer |
| 1064324 | 5 | low | Plain average | 601 | 601 | 112 | 1.58 | 70% | -0.12 (-0.22 to -0.02) | ours closer |
| 1064324 | 5 | low | Best single source | 601 | 601 | 112 | 1.80 | 67% | -0.34 (-0.52 to -0.18) | ours closer |
| 1068134 | 1 | high | Our forecast | 691 | 691 | 112 | 1.00 | 89% |  |  |
| 1068134 | 1 | high | NBM | 691 | 691 | 112 | 1.15 | 87% | -0.15 (-0.23 to -0.07) | ours closer |
| 1068134 | 1 | high | NBM 12Z | 691 | 691 | 112 | 1.22 | 84% | -0.22 (-0.29 to -0.15) | ours closer |
| 1068134 | 1 | high | Plain average | 691 | 691 | 112 | 1.41 | 73% | -0.41 (-0.52 to -0.30) | ours closer |
| 1068134 | 1 | high | Best single source | 691 | 691 | 112 | 1.26 | 81% | -0.26 (-0.35 to -0.17) | ours closer |
| 1068134 | 1 | low | Our forecast | 617 | 617 | 112 | 1.13 | 84% |  |  |
| 1068134 | 1 | low | NBM | 617 | 617 | 112 | 1.28 | 80% | -0.15 (-0.23 to -0.07) | ours closer |
| 1068134 | 1 | low | NBM 12Z | 617 | 617 | 112 | 1.31 | 79% | -0.18 (-0.26 to -0.10) | ours closer |
| 1068134 | 1 | low | Plain average | 617 | 617 | 112 | 1.33 | 78% | -0.20 (-0.30 to -0.11) | ours closer |
| 1068134 | 1 | low | Best single source | 617 | 617 | 112 | 1.34 | 80% | -0.21 (-0.30 to -0.12) | ours closer |
| 1068134 | 2 | high | Our forecast | 691 | 691 | 112 | 1.10 | 85% |  |  |
| 1068134 | 2 | high | NBM | 691 | 691 | 112 | 1.28 | 82% | -0.18 (-0.25 to -0.11) | ours closer |
| 1068134 | 2 | high | NBM 12Z | 691 | 691 | 112 | 1.36 | 79% | -0.26 (-0.33 to -0.19) | ours closer |
| 1068134 | 2 | high | Plain average | 691 | 691 | 112 | 1.41 | 74% | -0.31 (-0.41 to -0.21) | ours closer |
| 1068134 | 2 | high | Best single source | 691 | 691 | 112 | 1.45 | 74% | -0.34 (-0.43 to -0.26) | ours closer |
| 1068134 | 2 | low | Our forecast | 617 | 617 | 112 | 1.18 | 83% |  |  |
| 1068134 | 2 | low | NBM | 617 | 617 | 112 | 1.32 | 79% | -0.14 (-0.22 to -0.06) | ours closer |
| 1068134 | 2 | low | NBM 12Z | 617 | 617 | 112 | 1.33 | 78% | -0.15 (-0.23 to -0.07) | ours closer |
| 1068134 | 2 | low | Plain average | 617 | 617 | 112 | 1.45 | 73% | -0.27 (-0.40 to -0.15) | ours closer |
| 1068134 | 2 | low | Best single source | 617 | 617 | 112 | 1.36 | 78% | -0.18 (-0.28 to -0.08) | ours closer |
| 1068134 | 3 | high | Our forecast | 692 | 692 | 112 | 1.21 | 82% |  |  |
| 1068134 | 3 | high | NBM | 692 | 692 | 112 | 1.44 | 77% | -0.22 (-0.30 to -0.15) | ours closer |
| 1068134 | 3 | high | NBM 12Z | 692 | 692 | 112 | 1.52 | 72% | -0.30 (-0.39 to -0.21) | ours closer |
| 1068134 | 3 | high | Plain average | 692 | 692 | 112 | 1.50 | 71% | -0.28 (-0.39 to -0.18) | ours closer |
| 1068134 | 3 | high | Best single source | 692 | 692 | 112 | 1.60 | 71% | -0.38 (-0.51 to -0.25) | ours closer |
| 1068134 | 3 | low | Our forecast | 617 | 617 | 112 | 1.25 | 81% |  |  |
| 1068134 | 3 | low | NBM | 617 | 617 | 112 | 1.40 | 76% | -0.15 (-0.23 to -0.06) | ours closer |
| 1068134 | 3 | low | NBM 12Z | 617 | 617 | 112 | 1.44 | 74% | -0.19 (-0.28 to -0.10) | ours closer |
| 1068134 | 3 | low | Plain average | 617 | 617 | 112 | 1.48 | 75% | -0.23 (-0.35 to -0.12) | ours closer |
| 1068134 | 3 | low | Best single source | 617 | 617 | 112 | 1.51 | 74% | -0.26 (-0.37 to -0.16) | ours closer |
| 1068134 | 5 | high | Our forecast | 691 | 691 | 112 | 1.58 | 70% |  |  |
| 1068134 | 5 | high | NBM | 691 | 691 | 112 | 1.74 | 66% | -0.16 (-0.26 to -0.06) | ours closer |
| 1068134 | 5 | high | NBM 12Z | 691 | 691 | 112 | 1.88 | 63% | -0.30 (-0.42 to -0.19) | ours closer |
| 1068134 | 5 | high | Plain average | 691 | 691 | 112 | 1.83 | 63% | -0.25 (-0.36 to -0.14) | ours closer |
| 1068134 | 5 | high | Best single source | 691 | 691 | 112 | 2.02 | 62% | -0.44 (-0.55 to -0.33) | ours closer |
| 1068134 | 5 | low | Our forecast | 617 | 617 | 112 | 1.49 | 72% |  |  |
| 1068134 | 5 | low | NBM | 617 | 617 | 112 | 1.51 | 73% | -0.02 (-0.11 to +0.08) | not certain |
| 1068134 | 5 | low | NBM 12Z | 617 | 617 | 112 | 1.53 | 70% | -0.04 (-0.13 to +0.05) | not certain |
| 1068134 | 5 | low | Plain average | 617 | 617 | 112 | 1.89 | 66% | -0.41 (-0.59 to -0.25) | ours closer |
| 1068134 | 5 | low | Best single source | 617 | 617 | 112 | 1.75 | 68% | -0.27 (-0.40 to -0.14) | ours closer |
| 1098941 | 1 | high | Our forecast | 663 | 663 | 112 | 0.98 | 88% |  |  |
| 1098941 | 1 | high | NBM | 663 | 663 | 112 | 1.20 | 83% | -0.22 (-0.29 to -0.16) | ours closer |
| 1098941 | 1 | high | NBM 12Z | 663 | 663 | 112 | 1.26 | 81% | -0.28 (-0.35 to -0.21) | ours closer |
| 1098941 | 1 | high | Plain average | 663 | 663 | 112 | 1.01 | 89% | -0.03 (-0.07 to +0.01) | not certain |
| 1098941 | 1 | high | Best single source | 663 | 663 | 112 | 1.26 | 83% | -0.29 (-0.37 to -0.21) | ours closer |
| 1098941 | 1 | low | Our forecast | 577 | 577 | 112 | 1.12 | 85% |  |  |
| 1098941 | 1 | low | NBM | 577 | 577 | 112 | 1.25 | 81% | -0.14 (-0.21 to -0.06) | ours closer |
| 1098941 | 1 | low | NBM 12Z | 577 | 577 | 112 | 1.29 | 80% | -0.17 (-0.24 to -0.10) | ours closer |
| 1098941 | 1 | low | Plain average | 577 | 577 | 112 | 1.20 | 82% | -0.08 (-0.14 to -0.03) | ours closer |
| 1098941 | 1 | low | Best single source | 577 | 577 | 112 | 1.32 | 79% | -0.20 (-0.28 to -0.12) | ours closer |
| 1098941 | 2 | high | Our forecast | 663 | 663 | 112 | 1.10 | 86% |  |  |
| 1098941 | 2 | high | NBM | 663 | 663 | 112 | 1.33 | 78% | -0.24 (-0.31 to -0.16) | ours closer |
| 1098941 | 2 | high | NBM 12Z | 663 | 663 | 112 | 1.40 | 75% | -0.31 (-0.39 to -0.23) | ours closer |
| 1098941 | 2 | high | Plain average | 663 | 663 | 112 | 1.08 | 86% | +0.01 (-0.03 to +0.05) | not certain |
| 1098941 | 2 | high | Best single source | 663 | 663 | 112 | 1.34 | 79% | -0.24 (-0.32 to -0.17) | ours closer |
| 1098941 | 2 | low | Our forecast | 577 | 577 | 112 | 1.23 | 83% |  |  |
| 1098941 | 2 | low | NBM | 577 | 577 | 112 | 1.38 | 76% | -0.16 (-0.23 to -0.08) | ours closer |
| 1098941 | 2 | low | NBM 12Z | 577 | 577 | 112 | 1.45 | 72% | -0.23 (-0.31 to -0.14) | ours closer |
| 1098941 | 2 | low | Plain average | 577 | 577 | 112 | 1.29 | 79% | -0.06 (-0.13 to +0.01) | not certain |
| 1098941 | 2 | low | Best single source | 577 | 577 | 112 | 1.36 | 79% | -0.13 (-0.21 to -0.06) | ours closer |
| 1098941 | 3 | high | Our forecast | 663 | 663 | 112 | 1.25 | 83% |  |  |
| 1098941 | 3 | high | NBM | 663 | 663 | 112 | 1.50 | 72% | -0.25 (-0.34 to -0.17) | ours closer |
| 1098941 | 3 | high | NBM 12Z | 663 | 663 | 112 | 1.56 | 71% | -0.31 (-0.41 to -0.22) | ours closer |
| 1098941 | 3 | high | Plain average | 663 | 663 | 112 | 1.23 | 81% | +0.02 (-0.03 to +0.06) | not certain |
| 1098941 | 3 | high | Best single source | 663 | 663 | 112 | 1.54 | 74% | -0.29 (-0.38 to -0.20) | ours closer |
| 1098941 | 3 | low | Our forecast | 577 | 577 | 112 | 1.43 | 75% |  |  |
| 1098941 | 3 | low | NBM | 577 | 577 | 112 | 1.53 | 70% | -0.09 (-0.18 to -0.01) | ours closer |
| 1098941 | 3 | low | NBM 12Z | 577 | 577 | 112 | 1.61 | 67% | -0.17 (-0.26 to -0.08) | ours closer |
| 1098941 | 3 | low | Plain average | 577 | 577 | 112 | 1.51 | 73% | -0.08 (-0.16 to -0.00) | ours closer |
| 1098941 | 3 | low | Best single source | 577 | 577 | 112 | 1.51 | 76% | -0.08 (-0.17 to +0.01) | not certain |
| 1098941 | 5 | high | Our forecast | 663 | 663 | 112 | 1.79 | 66% |  |  |
| 1098941 | 5 | high | NBM | 663 | 663 | 112 | 2.02 | 59% | -0.23 (-0.37 to -0.11) | ours closer |
| 1098941 | 5 | high | NBM 12Z | 663 | 663 | 112 | 2.18 | 56% | -0.39 (-0.55 to -0.24) | ours closer |
| 1098941 | 5 | high | Plain average | 663 | 663 | 112 | 1.75 | 66% | +0.04 (-0.03 to +0.11) | not certain |
| 1098941 | 5 | high | Best single source | 663 | 663 | 112 | 2.06 | 60% | -0.27 (-0.39 to -0.14) | ours closer |
| 1098941 | 5 | low | Our forecast | 577 | 577 | 112 | 1.94 | 60% |  |  |
| 1098941 | 5 | low | NBM | 577 | 577 | 112 | 1.93 | 59% | +0.01 (-0.11 to +0.13) | not certain |
| 1098941 | 5 | low | NBM 12Z | 577 | 577 | 112 | 2.02 | 58% | -0.08 (-0.20 to +0.05) | not certain |
| 1098941 | 5 | low | Plain average | 577 | 577 | 112 | 1.95 | 63% | -0.01 (-0.12 to +0.10) | not certain |
| 1098941 | 5 | low | Best single source | 577 | 577 | 112 | 2.07 | 60% | -0.13 (-0.25 to -0.01) | ours closer |
| 1100031 | 1 | high | Our forecast | 736 | 736 | 112 | 0.85 | 93% |  |  |
| 1100031 | 1 | high | NBM | 736 | 736 | 112 | 1.08 | 88% | -0.22 (-0.27 to -0.18) | ours closer |
| 1100031 | 1 | high | NBM 12Z | 736 | 736 | 112 | 1.12 | 87% | -0.27 (-0.32 to -0.22) | ours closer |
| 1100031 | 1 | high | Plain average | 736 | 736 | 112 | 1.15 | 87% | -0.29 (-0.34 to -0.24) | ours closer |
| 1100031 | 1 | high | Best single source | 736 | 736 | 112 | 1.08 | 86% | -0.23 (-0.29 to -0.16) | ours closer |
| 1100031 | 1 | low | Our forecast | 613 | 613 | 112 | 0.81 | 94% |  |  |
| 1100031 | 1 | low | NBM | 613 | 613 | 112 | 1.13 | 83% | -0.32 (-0.40 to -0.25) | ours closer |
| 1100031 | 1 | low | NBM 12Z | 613 | 613 | 112 | 1.17 | 82% | -0.36 (-0.44 to -0.28) | ours closer |
| 1100031 | 1 | low | Plain average | 613 | 613 | 112 | 0.83 | 94% | -0.02 (-0.06 to +0.02) | not certain |
| 1100031 | 1 | low | Best single source | 613 | 613 | 112 | 1.01 | 90% | -0.20 (-0.26 to -0.14) | ours closer |
| 1100031 | 2 | high | Our forecast | 736 | 736 | 112 | 0.98 | 90% |  |  |
| 1100031 | 2 | high | NBM | 736 | 736 | 112 | 1.18 | 84% | -0.20 (-0.25 to -0.15) | ours closer |
| 1100031 | 2 | high | NBM 12Z | 736 | 736 | 112 | 1.23 | 81% | -0.25 (-0.30 to -0.19) | ours closer |
| 1100031 | 2 | high | Plain average | 736 | 736 | 112 | 1.25 | 82% | -0.27 (-0.33 to -0.21) | ours closer |
| 1100031 | 2 | high | Best single source | 736 | 736 | 112 | 1.26 | 82% | -0.28 (-0.35 to -0.21) | ours closer |
| 1100031 | 2 | low | Our forecast | 613 | 613 | 112 | 0.90 | 92% |  |  |
| 1100031 | 2 | low | NBM | 613 | 613 | 112 | 1.18 | 82% | -0.28 (-0.36 to -0.21) | ours closer |
| 1100031 | 2 | low | NBM 12Z | 613 | 613 | 112 | 1.22 | 81% | -0.32 (-0.40 to -0.24) | ours closer |
| 1100031 | 2 | low | Plain average | 613 | 613 | 112 | 0.92 | 90% | -0.02 (-0.06 to +0.01) | not certain |
| 1100031 | 2 | low | Best single source | 613 | 613 | 112 | 1.08 | 86% | -0.18 (-0.24 to -0.12) | ours closer |
| 1100031 | 3 | high | Our forecast | 736 | 736 | 112 | 1.08 | 88% |  |  |
| 1100031 | 3 | high | NBM | 736 | 736 | 112 | 1.27 | 79% | -0.18 (-0.25 to -0.12) | ours closer |
| 1100031 | 3 | high | NBM 12Z | 736 | 736 | 112 | 1.33 | 78% | -0.24 (-0.31 to -0.17) | ours closer |
| 1100031 | 3 | high | Plain average | 736 | 736 | 112 | 1.29 | 79% | -0.20 (-0.26 to -0.14) | ours closer |
| 1100031 | 3 | high | Best single source | 736 | 736 | 112 | 1.38 | 77% | -0.30 (-0.38 to -0.21) | ours closer |
| 1100031 | 3 | low | Our forecast | 613 | 613 | 112 | 1.00 | 88% |  |  |
| 1100031 | 3 | low | NBM | 613 | 613 | 112 | 1.28 | 80% | -0.28 (-0.36 to -0.20) | ours closer |
| 1100031 | 3 | low | NBM 12Z | 613 | 613 | 112 | 1.33 | 77% | -0.33 (-0.41 to -0.25) | ours closer |
| 1100031 | 3 | low | Plain average | 613 | 613 | 112 | 1.00 | 87% | +0.00 (-0.04 to +0.04) | not certain |
| 1100031 | 3 | low | Best single source | 613 | 613 | 112 | 1.19 | 83% | -0.19 (-0.26 to -0.13) | ours closer |
| 1100031 | 5 | high | Our forecast | 736 | 736 | 112 | 1.41 | 76% |  |  |
| 1100031 | 5 | high | NBM | 736 | 736 | 112 | 1.62 | 69% | -0.22 (-0.29 to -0.14) | ours closer |
| 1100031 | 5 | high | NBM 12Z | 736 | 736 | 112 | 1.74 | 67% | -0.33 (-0.42 to -0.24) | ours closer |
| 1100031 | 5 | high | Plain average | 736 | 736 | 112 | 1.64 | 68% | -0.23 (-0.31 to -0.15) | ours closer |
| 1100031 | 5 | high | Best single source | 736 | 736 | 112 | 1.76 | 67% | -0.35 (-0.46 to -0.25) | ours closer |
| 1100031 | 5 | low | Our forecast | 613 | 613 | 112 | 1.30 | 77% |  |  |
| 1100031 | 5 | low | NBM | 613 | 613 | 112 | 1.50 | 72% | -0.20 (-0.28 to -0.12) | ours closer |
| 1100031 | 5 | low | NBM 12Z | 613 | 613 | 112 | 1.54 | 69% | -0.23 (-0.32 to -0.15) | ours closer |
| 1100031 | 5 | low | Plain average | 613 | 613 | 112 | 1.30 | 77% | -0.00 (-0.07 to +0.06) | not certain |
| 1100031 | 5 | low | Best single source | 613 | 613 | 112 | 1.49 | 73% | -0.19 (-0.30 to -0.08) | ours closer |
| 1108395 | 1 | high | Our forecast | 712 | 712 | 112 | 0.83 | 94% |  |  |
| 1108395 | 1 | high | NBM | 712 | 712 | 112 | 0.97 | 89% | -0.14 (-0.19 to -0.09) | ours closer |
| 1108395 | 1 | high | NBM 12Z | 712 | 712 | 112 | 1.01 | 88% | -0.18 (-0.24 to -0.13) | ours closer |
| 1108395 | 1 | high | Plain average | 712 | 712 | 112 | 1.13 | 86% | -0.30 (-0.38 to -0.23) | ours closer |
| 1108395 | 1 | high | Best single source | 712 | 712 | 112 | 1.09 | 87% | -0.26 (-0.34 to -0.19) | ours closer |
| 1108395 | 1 | low | Our forecast | 596 | 596 | 112 | 1.04 | 89% |  |  |
| 1108395 | 1 | low | NBM | 596 | 596 | 112 | 1.34 | 77% | -0.31 (-0.38 to -0.23) | ours closer |
| 1108395 | 1 | low | NBM 12Z | 596 | 596 | 112 | 1.37 | 76% | -0.33 (-0.41 to -0.26) | ours closer |
| 1108395 | 1 | low | Plain average | 596 | 596 | 112 | 1.37 | 73% | -0.33 (-0.43 to -0.23) | ours closer |
| 1108395 | 1 | low | Best single source | 596 | 596 | 112 | 1.18 | 84% | -0.15 (-0.22 to -0.07) | ours closer |
| 1108395 | 2 | high | Our forecast | 712 | 712 | 112 | 0.91 | 91% |  |  |
| 1108395 | 2 | high | NBM | 712 | 712 | 112 | 1.03 | 87% | -0.13 (-0.18 to -0.07) | ours closer |
| 1108395 | 2 | high | NBM 12Z | 712 | 712 | 112 | 1.09 | 85% | -0.18 (-0.24 to -0.12) | ours closer |
| 1108395 | 2 | high | Plain average | 712 | 712 | 112 | 1.18 | 83% | -0.27 (-0.35 to -0.20) | ours closer |
| 1108395 | 2 | high | Best single source | 712 | 712 | 112 | 1.26 | 82% | -0.36 (-0.44 to -0.28) | ours closer |
| 1108395 | 2 | low | Our forecast | 596 | 596 | 112 | 1.08 | 88% |  |  |
| 1108395 | 2 | low | NBM | 596 | 596 | 112 | 1.39 | 76% | -0.31 (-0.39 to -0.23) | ours closer |
| 1108395 | 2 | low | NBM 12Z | 596 | 596 | 112 | 1.43 | 76% | -0.34 (-0.43 to -0.26) | ours closer |
| 1108395 | 2 | low | Plain average | 596 | 596 | 112 | 1.54 | 68% | -0.46 (-0.58 to -0.35) | ours closer |
| 1108395 | 2 | low | Best single source | 596 | 596 | 112 | 1.18 | 82% | -0.10 (-0.18 to -0.02) | ours closer |
| 1108395 | 3 | high | Our forecast | 712 | 712 | 112 | 0.97 | 89% |  |  |
| 1108395 | 3 | high | NBM | 712 | 712 | 112 | 1.10 | 86% | -0.13 (-0.19 to -0.07) | ours closer |
| 1108395 | 3 | high | NBM 12Z | 712 | 712 | 112 | 1.13 | 85% | -0.17 (-0.23 to -0.11) | ours closer |
| 1108395 | 3 | high | Plain average | 712 | 712 | 112 | 1.20 | 82% | -0.24 (-0.32 to -0.16) | ours closer |
| 1108395 | 3 | high | Best single source | 712 | 712 | 112 | 1.32 | 81% | -0.35 (-0.43 to -0.28) | ours closer |
| 1108395 | 3 | low | Our forecast | 596 | 596 | 112 | 1.20 | 85% |  |  |
| 1108395 | 3 | low | NBM | 596 | 596 | 112 | 1.46 | 73% | -0.25 (-0.34 to -0.17) | ours closer |
| 1108395 | 3 | low | NBM 12Z | 596 | 596 | 112 | 1.47 | 73% | -0.26 (-0.35 to -0.18) | ours closer |
| 1108395 | 3 | low | Plain average | 596 | 596 | 112 | 1.68 | 65% | -0.48 (-0.61 to -0.35) | ours closer |
| 1108395 | 3 | low | Best single source | 596 | 596 | 112 | 1.39 | 75% | -0.19 (-0.29 to -0.10) | ours closer |
| 1108395 | 5 | high | Our forecast | 712 | 712 | 112 | 1.15 | 84% |  |  |
| 1108395 | 5 | high | NBM | 712 | 712 | 112 | 1.24 | 81% | -0.10 (-0.17 to -0.02) | ours closer |
| 1108395 | 5 | high | NBM 12Z | 712 | 712 | 112 | 1.29 | 80% | -0.15 (-0.23 to -0.07) | ours closer |
| 1108395 | 5 | high | Plain average | 712 | 712 | 112 | 1.33 | 79% | -0.18 (-0.26 to -0.10) | ours closer |
| 1108395 | 5 | high | Best single source | 712 | 712 | 112 | 1.57 | 70% | -0.42 (-0.53 to -0.32) | ours closer |
| 1108395 | 5 | low | Our forecast | 596 | 596 | 112 | 1.45 | 74% |  |  |
| 1108395 | 5 | low | NBM | 596 | 596 | 112 | 1.63 | 69% | -0.18 (-0.27 to -0.09) | ours closer |
| 1108395 | 5 | low | NBM 12Z | 596 | 596 | 112 | 1.65 | 68% | -0.20 (-0.29 to -0.12) | ours closer |
| 1108395 | 5 | low | Plain average | 596 | 596 | 112 | 1.80 | 64% | -0.35 (-0.46 to -0.23) | ours closer |
| 1108395 | 5 | low | Best single source | 596 | 596 | 112 | 1.72 | 66% | -0.27 (-0.39 to -0.17) | ours closer |
| 1126146 | 1 | high | Our forecast | 743 | 743 | 112 | 1.33 | 78% |  |  |
| 1126146 | 1 | high | NBM | 743 | 743 | 112 | 1.40 | 77% | -0.06 (-0.14 to +0.02) | not certain |
| 1126146 | 1 | high | NBM 12Z | 743 | 743 | 112 | 1.42 | 76% | -0.09 (-0.18 to +0.01) | not certain |
| 1126146 | 1 | high | Plain average | 743 | 743 | 112 | 1.56 | 71% | -0.23 (-0.31 to -0.14) | ours closer |
| 1126146 | 1 | high | Best single source | 743 | 743 | 112 | 1.50 | 74% | -0.17 (-0.28 to -0.06) | ours closer |
| 1126146 | 1 | low | Our forecast | 626 | 626 | 112 | 1.94 | 59% |  |  |
| 1126146 | 1 | low | NBM | 626 | 626 | 112 | 2.23 | 51% | -0.29 (-0.42 to -0.17) | ours closer |
| 1126146 | 1 | low | NBM 12Z | 626 | 626 | 112 | 2.26 | 51% | -0.32 (-0.45 to -0.19) | ours closer |
| 1126146 | 1 | low | Plain average | 626 | 626 | 112 | 3.38 | 33% | -1.44 (-1.74 to -1.15) | ours closer |
| 1126146 | 1 | low | Best single source | 626 | 626 | 112 | 2.48 | 49% | -0.54 (-0.71 to -0.37) | ours closer |
| 1126146 | 2 | high | Our forecast | 743 | 743 | 112 | 1.45 | 75% |  |  |
| 1126146 | 2 | high | NBM | 743 | 743 | 112 | 1.44 | 76% | +0.01 (-0.08 to +0.10) | not certain |
| 1126146 | 2 | high | NBM 12Z | 743 | 743 | 112 | 1.52 | 72% | -0.07 (-0.17 to +0.02) | not certain |
| 1126146 | 2 | high | Plain average | 743 | 743 | 112 | 1.65 | 66% | -0.21 (-0.30 to -0.11) | ours closer |
| 1126146 | 2 | high | Best single source | 743 | 743 | 112 | 1.63 | 69% | -0.18 (-0.28 to -0.08) | ours closer |
| 1126146 | 2 | low | Our forecast | 626 | 626 | 112 | 1.99 | 55% |  |  |
| 1126146 | 2 | low | NBM | 626 | 626 | 112 | 2.29 | 49% | -0.30 (-0.44 to -0.17) | ours closer |
| 1126146 | 2 | low | NBM 12Z | 626 | 626 | 112 | 2.32 | 49% | -0.33 (-0.47 to -0.19) | ours closer |
| 1126146 | 2 | low | Plain average | 626 | 626 | 112 | 3.22 | 34% | -1.23 (-1.51 to -0.95) | ours closer |
| 1126146 | 2 | low | Best single source | 626 | 626 | 112 | 2.42 | 51% | -0.43 (-0.60 to -0.27) | ours closer |
| 1126146 | 3 | high | Our forecast | 743 | 743 | 112 | 1.51 | 73% |  |  |
| 1126146 | 3 | high | NBM | 743 | 743 | 112 | 1.57 | 69% | -0.06 (-0.16 to +0.03) | not certain |
| 1126146 | 3 | high | NBM 12Z | 743 | 743 | 112 | 1.60 | 69% | -0.09 (-0.19 to +0.01) | not certain |
| 1126146 | 3 | high | Plain average | 743 | 743 | 112 | 1.72 | 65% | -0.20 (-0.30 to -0.12) | ours closer |
| 1126146 | 3 | high | Best single source | 743 | 743 | 112 | 1.69 | 68% | -0.18 (-0.30 to -0.06) | ours closer |
| 1126146 | 3 | low | Our forecast | 626 | 626 | 112 | 2.08 | 55% |  |  |
| 1126146 | 3 | low | NBM | 626 | 626 | 112 | 2.33 | 49% | -0.25 (-0.38 to -0.12) | ours closer |
| 1126146 | 3 | low | NBM 12Z | 626 | 626 | 112 | 2.35 | 49% | -0.28 (-0.42 to -0.14) | ours closer |
| 1126146 | 3 | low | Plain average | 626 | 626 | 112 | 3.27 | 33% | -1.19 (-1.48 to -0.90) | ours closer |
| 1126146 | 3 | low | Best single source | 626 | 626 | 112 | 2.62 | 45% | -0.54 (-0.70 to -0.38) | ours closer |
| 1126146 | 5 | high | Our forecast | 743 | 743 | 112 | 1.82 | 65% |  |  |
| 1126146 | 5 | high | NBM | 743 | 743 | 112 | 1.81 | 64% | +0.01 (-0.11 to +0.14) | not certain |
| 1126146 | 5 | high | NBM 12Z | 743 | 743 | 112 | 1.89 | 61% | -0.07 (-0.19 to +0.06) | not certain |
| 1126146 | 5 | high | Plain average | 743 | 743 | 112 | 1.94 | 59% | -0.12 (-0.23 to -0.01) | ours closer |
| 1126146 | 5 | high | Best single source | 743 | 743 | 112 | 2.01 | 60% | -0.19 (-0.33 to -0.04) | ours closer |
| 1126146 | 5 | low | Our forecast | 626 | 626 | 112 | 2.38 | 48% |  |  |
| 1126146 | 5 | low | NBM | 626 | 626 | 112 | 2.54 | 47% | -0.16 (-0.30 to -0.03) | ours closer |
| 1126146 | 5 | low | NBM 12Z | 626 | 626 | 112 | 2.59 | 46% | -0.21 (-0.34 to -0.08) | ours closer |
| 1126146 | 5 | low | Plain average | 626 | 626 | 112 | 3.22 | 35% | -0.84 (-1.09 to -0.60) | ours closer |
| 1126146 | 5 | low | Best single source | 626 | 626 | 112 | 3.01 | 41% | -0.63 (-0.82 to -0.43) | ours closer |
| 1152105 | 1 | high | Our forecast | 709 | 709 | 112 | 1.16 | 83% |  |  |
| 1152105 | 1 | high | NBM | 709 | 709 | 112 | 1.45 | 74% | -0.29 (-0.38 to -0.21) | ours closer |
| 1152105 | 1 | high | NBM 12Z | 709 | 709 | 112 | 1.49 | 73% | -0.33 (-0.41 to -0.24) | ours closer |
| 1152105 | 1 | high | Plain average | 709 | 709 | 112 | 1.38 | 80% | -0.22 (-0.30 to -0.15) | ours closer |
| 1152105 | 1 | high | Best single source | 709 | 709 | 112 | 1.33 | 80% | -0.17 (-0.26 to -0.08) | ours closer |
| 1152105 | 1 | low | Our forecast | 611 | 611 | 112 | 1.44 | 76% |  |  |
| 1152105 | 1 | low | NBM | 611 | 611 | 112 | 1.66 | 68% | -0.22 (-0.32 to -0.12) | ours closer |
| 1152105 | 1 | low | NBM 12Z | 611 | 611 | 112 | 1.72 | 65% | -0.28 (-0.38 to -0.18) | ours closer |
| 1152105 | 1 | low | Plain average | 611 | 611 | 112 | 1.83 | 62% | -0.39 (-0.54 to -0.25) | ours closer |
| 1152105 | 1 | low | Best single source | 611 | 611 | 112 | 1.69 | 67% | -0.25 (-0.38 to -0.12) | ours closer |
| 1152105 | 2 | high | Our forecast | 709 | 709 | 112 | 1.28 | 82% |  |  |
| 1152105 | 2 | high | NBM | 709 | 709 | 112 | 1.54 | 72% | -0.26 (-0.34 to -0.18) | ours closer |
| 1152105 | 2 | high | NBM 12Z | 709 | 709 | 112 | 1.61 | 69% | -0.33 (-0.41 to -0.25) | ours closer |
| 1152105 | 2 | high | Plain average | 709 | 709 | 112 | 1.46 | 76% | -0.18 (-0.25 to -0.11) | ours closer |
| 1152105 | 2 | high | Best single source | 709 | 709 | 112 | 1.73 | 69% | -0.45 (-0.58 to -0.33) | ours closer |
| 1152105 | 2 | low | Our forecast | 611 | 611 | 112 | 1.46 | 75% |  |  |
| 1152105 | 2 | low | NBM | 611 | 611 | 112 | 1.76 | 64% | -0.30 (-0.40 to -0.19) | ours closer |
| 1152105 | 2 | low | NBM 12Z | 611 | 611 | 112 | 1.82 | 62% | -0.36 (-0.47 to -0.25) | ours closer |
| 1152105 | 2 | low | Plain average | 611 | 611 | 112 | 1.63 | 69% | -0.17 (-0.29 to -0.06) | ours closer |
| 1152105 | 2 | low | Best single source | 611 | 611 | 112 | 1.78 | 65% | -0.32 (-0.43 to -0.21) | ours closer |
| 1152105 | 3 | high | Our forecast | 709 | 709 | 112 | 1.42 | 77% |  |  |
| 1152105 | 3 | high | NBM | 709 | 709 | 112 | 1.67 | 67% | -0.25 (-0.35 to -0.16) | ours closer |
| 1152105 | 3 | high | NBM 12Z | 709 | 709 | 112 | 1.72 | 64% | -0.30 (-0.39 to -0.20) | ours closer |
| 1152105 | 3 | high | Plain average | 709 | 709 | 112 | 1.57 | 71% | -0.15 (-0.23 to -0.08) | ours closer |
| 1152105 | 3 | high | Best single source | 709 | 709 | 112 | 1.97 | 62% | -0.54 (-0.67 to -0.42) | ours closer |
| 1152105 | 3 | low | Our forecast | 611 | 611 | 112 | 1.52 | 73% |  |  |
| 1152105 | 3 | low | NBM | 611 | 611 | 112 | 1.89 | 61% | -0.37 (-0.48 to -0.27) | ours closer |
| 1152105 | 3 | low | NBM 12Z | 611 | 611 | 112 | 1.91 | 59% | -0.39 (-0.50 to -0.28) | ours closer |
| 1152105 | 3 | low | Plain average | 611 | 611 | 112 | 1.74 | 66% | -0.22 (-0.34 to -0.10) | ours closer |
| 1152105 | 3 | low | Best single source | 611 | 611 | 112 | 1.88 | 64% | -0.36 (-0.49 to -0.24) | ours closer |
| 1152105 | 5 | high | Our forecast | 709 | 709 | 112 | 1.81 | 64% |  |  |
| 1152105 | 5 | high | NBM | 709 | 709 | 112 | 2.05 | 56% | -0.24 (-0.34 to -0.14) | ours closer |
| 1152105 | 5 | high | NBM 12Z | 709 | 709 | 112 | 2.19 | 54% | -0.38 (-0.48 to -0.27) | ours closer |
| 1152105 | 5 | high | Plain average | 709 | 709 | 112 | 1.99 | 58% | -0.18 (-0.27 to -0.09) | ours closer |
| 1152105 | 5 | high | Best single source | 709 | 709 | 112 | 2.39 | 52% | -0.58 (-0.72 to -0.44) | ours closer |
| 1152105 | 5 | low | Our forecast | 611 | 611 | 112 | 1.78 | 64% |  |  |
| 1152105 | 5 | low | NBM | 611 | 611 | 112 | 2.11 | 54% | -0.32 (-0.44 to -0.20) | ours closer |
| 1152105 | 5 | low | NBM 12Z | 611 | 611 | 112 | 2.13 | 55% | -0.35 (-0.47 to -0.22) | ours closer |
| 1152105 | 5 | low | Plain average | 611 | 611 | 112 | 1.95 | 61% | -0.17 (-0.31 to -0.05) | ours closer |
| 1152105 | 5 | low | Best single source | 611 | 611 | 112 | 2.34 | 52% | -0.56 (-0.72 to -0.40) | ours closer |
| 1163781 | 1 | high | Our forecast | 734 | 734 | 112 | 1.45 | 76% |  |  |
| 1163781 | 1 | high | NBM | 734 | 734 | 112 | 1.65 | 69% | -0.21 (-0.29 to -0.13) | ours closer |
| 1163781 | 1 | high | NBM 12Z | 734 | 734 | 112 | 1.68 | 67% | -0.24 (-0.32 to -0.15) | ours closer |
| 1163781 | 1 | high | Plain average | 734 | 734 | 112 | 1.98 | 56% | -0.53 (-0.65 to -0.41) | ours closer |
| 1163781 | 1 | high | Best single source | 734 | 734 | 112 | 1.67 | 70% | -0.22 (-0.35 to -0.10) | ours closer |
| 1163781 | 1 | low | Our forecast | 640 | 640 | 112 | 1.56 | 68% |  |  |
| 1163781 | 1 | low | NBM | 640 | 640 | 112 | 1.79 | 62% | -0.23 (-0.32 to -0.14) | ours closer |
| 1163781 | 1 | low | NBM 12Z | 640 | 640 | 112 | 1.81 | 61% | -0.25 (-0.34 to -0.15) | ours closer |
| 1163781 | 1 | low | Plain average | 640 | 640 | 112 | 2.08 | 54% | -0.52 (-0.66 to -0.38) | ours closer |
| 1163781 | 1 | low | Best single source | 640 | 640 | 112 | 1.87 | 60% | -0.31 (-0.43 to -0.19) | ours closer |
| 1163781 | 2 | high | Our forecast | 734 | 734 | 112 | 1.51 | 72% |  |  |
| 1163781 | 2 | high | NBM | 734 | 734 | 112 | 1.74 | 66% | -0.23 (-0.31 to -0.15) | ours closer |
| 1163781 | 2 | high | NBM 12Z | 734 | 734 | 112 | 1.81 | 64% | -0.31 (-0.39 to -0.23) | ours closer |
| 1163781 | 2 | high | Plain average | 734 | 734 | 112 | 1.98 | 56% | -0.48 (-0.59 to -0.37) | ours closer |
| 1163781 | 2 | high | Best single source | 734 | 734 | 112 | 1.72 | 70% | -0.21 (-0.31 to -0.12) | ours closer |
| 1163781 | 2 | low | Our forecast | 640 | 640 | 112 | 1.62 | 67% |  |  |
| 1163781 | 2 | low | NBM | 640 | 640 | 112 | 1.84 | 60% | -0.22 (-0.32 to -0.11) | ours closer |
| 1163781 | 2 | low | NBM 12Z | 640 | 640 | 112 | 1.90 | 59% | -0.28 (-0.39 to -0.17) | ours closer |
| 1163781 | 2 | low | Plain average | 640 | 640 | 112 | 1.99 | 55% | -0.37 (-0.51 to -0.24) | ours closer |
| 1163781 | 2 | low | Best single source | 640 | 640 | 112 | 1.94 | 59% | -0.32 (-0.44 to -0.21) | ours closer |
| 1163781 | 3 | high | Our forecast | 734 | 734 | 112 | 1.63 | 69% |  |  |
| 1163781 | 3 | high | NBM | 734 | 734 | 112 | 1.90 | 61% | -0.26 (-0.36 to -0.17) | ours closer |
| 1163781 | 3 | high | NBM 12Z | 734 | 734 | 112 | 2.02 | 57% | -0.39 (-0.48 to -0.30) | ours closer |
| 1163781 | 3 | high | Plain average | 734 | 734 | 112 | 2.03 | 56% | -0.40 (-0.51 to -0.29) | ours closer |
| 1163781 | 3 | high | Best single source | 734 | 734 | 112 | 1.94 | 64% | -0.31 (-0.42 to -0.20) | ours closer |
| 1163781 | 3 | low | Our forecast | 640 | 640 | 112 | 1.74 | 63% |  |  |
| 1163781 | 3 | low | NBM | 640 | 640 | 112 | 1.92 | 57% | -0.18 (-0.29 to -0.07) | ours closer |
| 1163781 | 3 | low | NBM 12Z | 640 | 640 | 112 | 1.96 | 58% | -0.22 (-0.33 to -0.11) | ours closer |
| 1163781 | 3 | low | Plain average | 640 | 640 | 112 | 2.08 | 54% | -0.34 (-0.48 to -0.20) | ours closer |
| 1163781 | 3 | low | Best single source | 640 | 640 | 112 | 2.12 | 56% | -0.39 (-0.52 to -0.26) | ours closer |
| 1163781 | 5 | high | Our forecast | 734 | 734 | 112 | 2.05 | 57% |  |  |
| 1163781 | 5 | high | NBM | 734 | 734 | 112 | 2.34 | 51% | -0.29 (-0.41 to -0.18) | ours closer |
| 1163781 | 5 | high | NBM 12Z | 734 | 734 | 112 | 2.44 | 49% | -0.40 (-0.53 to -0.26) | ours closer |
| 1163781 | 5 | high | Plain average | 734 | 734 | 112 | 2.35 | 47% | -0.30 (-0.43 to -0.17) | ours closer |
| 1163781 | 5 | high | Best single source | 734 | 734 | 112 | 2.36 | 53% | -0.31 (-0.45 to -0.17) | ours closer |
| 1163781 | 5 | low | Our forecast | 640 | 640 | 112 | 2.06 | 55% |  |  |
| 1163781 | 5 | low | NBM | 640 | 640 | 112 | 2.19 | 52% | -0.13 (-0.24 to -0.02) | ours closer |
| 1163781 | 5 | low | NBM 12Z | 640 | 640 | 112 | 2.24 | 51% | -0.19 (-0.30 to -0.07) | ours closer |
| 1163781 | 5 | low | Plain average | 640 | 640 | 112 | 2.19 | 53% | -0.13 (-0.24 to -0.01) | ours closer |
| 1163781 | 5 | low | Best single source | 640 | 640 | 112 | 2.57 | 48% | -0.52 (-0.67 to -0.37) | ours closer |
| 1183001 | 1 | high | Our forecast | 673 | 673 | 112 | 1.07 | 85% |  |  |
| 1183001 | 1 | high | NBM | 673 | 673 | 112 | 1.48 | 73% | -0.41 (-0.51 to -0.30) | ours closer |
| 1183001 | 1 | high | NBM 12Z | 673 | 673 | 112 | 1.55 | 72% | -0.47 (-0.58 to -0.37) | ours closer |
| 1183001 | 1 | high | Plain average | 673 | 673 | 112 | 1.51 | 72% | -0.44 (-0.53 to -0.34) | ours closer |
| 1183001 | 1 | high | Best single source | 673 | 673 | 112 | 1.42 | 78% | -0.35 (-0.46 to -0.24) | ours closer |
| 1183001 | 1 | low | Our forecast | 609 | 609 | 112 | 1.21 | 81% |  |  |
| 1183001 | 1 | low | NBM | 609 | 609 | 112 | 1.46 | 74% | -0.25 (-0.36 to -0.15) | ours closer |
| 1183001 | 1 | low | NBM 12Z | 609 | 609 | 112 | 1.51 | 74% | -0.30 (-0.41 to -0.20) | ours closer |
| 1183001 | 1 | low | Plain average | 609 | 609 | 112 | 1.35 | 77% | -0.14 (-0.22 to -0.06) | ours closer |
| 1183001 | 1 | low | Best single source | 609 | 609 | 112 | 1.50 | 74% | -0.29 (-0.39 to -0.20) | ours closer |
| 1183001 | 2 | high | Our forecast | 673 | 673 | 112 | 1.20 | 82% |  |  |
| 1183001 | 2 | high | NBM | 673 | 673 | 112 | 1.63 | 71% | -0.44 (-0.54 to -0.33) | ours closer |
| 1183001 | 2 | high | NBM 12Z | 673 | 673 | 112 | 1.67 | 68% | -0.48 (-0.58 to -0.37) | ours closer |
| 1183001 | 2 | high | Plain average | 673 | 673 | 112 | 1.60 | 71% | -0.40 (-0.49 to -0.31) | ours closer |
| 1183001 | 2 | high | Best single source | 673 | 673 | 112 | 1.59 | 73% | -0.39 (-0.50 to -0.28) | ours closer |
| 1183001 | 2 | low | Our forecast | 609 | 609 | 112 | 1.29 | 78% |  |  |
| 1183001 | 2 | low | NBM | 609 | 609 | 112 | 1.58 | 72% | -0.29 (-0.41 to -0.17) | ours closer |
| 1183001 | 2 | low | NBM 12Z | 609 | 609 | 112 | 1.64 | 70% | -0.35 (-0.48 to -0.23) | ours closer |
| 1183001 | 2 | low | Plain average | 609 | 609 | 112 | 1.41 | 75% | -0.12 (-0.20 to -0.04) | ours closer |
| 1183001 | 2 | low | Best single source | 609 | 609 | 112 | 1.51 | 74% | -0.22 (-0.34 to -0.11) | ours closer |
| 1183001 | 3 | high | Our forecast | 673 | 673 | 112 | 1.39 | 77% |  |  |
| 1183001 | 3 | high | NBM | 673 | 673 | 112 | 1.78 | 64% | -0.39 (-0.49 to -0.28) | ours closer |
| 1183001 | 3 | high | NBM 12Z | 673 | 673 | 112 | 1.86 | 62% | -0.46 (-0.58 to -0.34) | ours closer |
| 1183001 | 3 | high | Plain average | 673 | 673 | 112 | 1.66 | 68% | -0.27 (-0.36 to -0.17) | ours closer |
| 1183001 | 3 | high | Best single source | 673 | 673 | 112 | 1.74 | 69% | -0.35 (-0.47 to -0.24) | ours closer |
| 1183001 | 3 | low | Our forecast | 609 | 609 | 112 | 1.44 | 76% |  |  |
| 1183001 | 3 | low | NBM | 609 | 609 | 112 | 1.73 | 67% | -0.28 (-0.41 to -0.17) | ours closer |
| 1183001 | 3 | low | NBM 12Z | 609 | 609 | 112 | 1.78 | 66% | -0.34 (-0.47 to -0.22) | ours closer |
| 1183001 | 3 | low | Plain average | 609 | 609 | 112 | 1.54 | 73% | -0.10 (-0.18 to -0.02) | ours closer |
| 1183001 | 3 | low | Best single source | 609 | 609 | 112 | 1.77 | 71% | -0.33 (-0.50 to -0.17) | ours closer |
| 1183001 | 5 | high | Our forecast | 673 | 673 | 112 | 2.02 | 60% |  |  |
| 1183001 | 5 | high | NBM | 673 | 673 | 112 | 2.31 | 51% | -0.30 (-0.42 to -0.16) | ours closer |
| 1183001 | 5 | high | NBM 12Z | 673 | 673 | 112 | 2.43 | 50% | -0.41 (-0.56 to -0.27) | ours closer |
| 1183001 | 5 | high | Plain average | 673 | 673 | 112 | 2.17 | 54% | -0.16 (-0.25 to -0.06) | ours closer |
| 1183001 | 5 | high | Best single source | 673 | 673 | 112 | 2.48 | 49% | -0.47 (-0.63 to -0.31) | ours closer |
| 1183001 | 5 | low | Our forecast | 609 | 609 | 112 | 2.00 | 61% |  |  |
| 1183001 | 5 | low | NBM | 609 | 609 | 112 | 2.07 | 58% | -0.07 (-0.19 to +0.04) | not certain |
| 1183001 | 5 | low | NBM 12Z | 609 | 609 | 112 | 2.18 | 57% | -0.18 (-0.29 to -0.06) | ours closer |
| 1183001 | 5 | low | Plain average | 609 | 609 | 112 | 2.00 | 60% | +0.01 (-0.11 to +0.12) | not certain |
| 1183001 | 5 | low | Best single source | 609 | 609 | 112 | 2.49 | 57% | -0.48 (-0.72 to -0.25) | ours closer |

## By season

| Season | Day | Value | Forecast | Station days | Days | Weeks | Average miss, °C | Within 2 °C | Ours minus it, °C (95%) | Result |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Autumn (Sep to Nov) | 1 | high | Our forecast | 2312 | 212 | 32 | 1.08 | 87% |  |  |
| Autumn (Sep to Nov) | 1 | high | NBM | 2312 | 212 | 32 | 1.24 | 82% | -0.16 (-0.21 to -0.12) | ours closer |
| Autumn (Sep to Nov) | 1 | high | NBM 12Z | 2312 | 212 | 32 | 1.28 | 80% | -0.20 (-0.24 to -0.15) | ours closer |
| Autumn (Sep to Nov) | 1 | high | Plain average | 2312 | 212 | 32 | 1.21 | 83% | -0.13 (-0.16 to -0.09) | ours closer |
| Autumn (Sep to Nov) | 1 | high | Best single source | 2312 | 212 | 32 | 1.21 | 83% | -0.13 (-0.17 to -0.09) | ours closer |
| Autumn (Sep to Nov) | 1 | low | Our forecast | 1836 | 212 | 32 | 1.27 | 80% |  |  |
| Autumn (Sep to Nov) | 1 | low | NBM | 1836 | 212 | 32 | 1.60 | 69% | -0.33 (-0.40 to -0.26) | ours closer |
| Autumn (Sep to Nov) | 1 | low | NBM 12Z | 1836 | 212 | 32 | 1.62 | 69% | -0.35 (-0.42 to -0.27) | ours closer |
| Autumn (Sep to Nov) | 1 | low | Plain average | 1836 | 212 | 32 | 1.74 | 67% | -0.47 (-0.61 to -0.32) | ours closer |
| Autumn (Sep to Nov) | 1 | low | Best single source | 1836 | 212 | 32 | 1.57 | 72% | -0.29 (-0.37 to -0.22) | ours closer |
| Autumn (Sep to Nov) | 2 | high | Our forecast | 2312 | 212 | 32 | 1.18 | 84% |  |  |
| Autumn (Sep to Nov) | 2 | high | NBM | 2312 | 212 | 32 | 1.31 | 80% | -0.13 (-0.19 to -0.08) | ours closer |
| Autumn (Sep to Nov) | 2 | high | NBM 12Z | 2312 | 212 | 32 | 1.40 | 77% | -0.22 (-0.27 to -0.16) | ours closer |
| Autumn (Sep to Nov) | 2 | high | Plain average | 2312 | 212 | 32 | 1.28 | 81% | -0.10 (-0.13 to -0.06) | ours closer |
| Autumn (Sep to Nov) | 2 | high | Best single source | 2312 | 212 | 32 | 1.36 | 80% | -0.18 (-0.23 to -0.13) | ours closer |
| Autumn (Sep to Nov) | 2 | low | Our forecast | 1836 | 212 | 32 | 1.35 | 78% |  |  |
| Autumn (Sep to Nov) | 2 | low | NBM | 1836 | 212 | 32 | 1.67 | 67% | -0.32 (-0.39 to -0.24) | ours closer |
| Autumn (Sep to Nov) | 2 | low | NBM 12Z | 1836 | 212 | 32 | 1.71 | 65% | -0.36 (-0.46 to -0.28) | ours closer |
| Autumn (Sep to Nov) | 2 | low | Plain average | 1836 | 212 | 32 | 1.78 | 65% | -0.44 (-0.57 to -0.30) | ours closer |
| Autumn (Sep to Nov) | 2 | low | Best single source | 1836 | 212 | 32 | 1.62 | 70% | -0.28 (-0.33 to -0.22) | ours closer |
| Autumn (Sep to Nov) | 3 | high | Our forecast | 2312 | 212 | 32 | 1.30 | 80% |  |  |
| Autumn (Sep to Nov) | 3 | high | NBM | 2312 | 212 | 32 | 1.44 | 76% | -0.14 (-0.20 to -0.07) | ours closer |
| Autumn (Sep to Nov) | 3 | high | NBM 12Z | 2312 | 212 | 32 | 1.50 | 73% | -0.20 (-0.26 to -0.13) | ours closer |
| Autumn (Sep to Nov) | 3 | high | Plain average | 2312 | 212 | 32 | 1.36 | 77% | -0.06 (-0.10 to -0.03) | ours closer |
| Autumn (Sep to Nov) | 3 | high | Best single source | 2312 | 212 | 32 | 1.46 | 76% | -0.17 (-0.23 to -0.10) | ours closer |
| Autumn (Sep to Nov) | 3 | low | Our forecast | 1836 | 212 | 32 | 1.48 | 72% |  |  |
| Autumn (Sep to Nov) | 3 | low | NBM | 1836 | 212 | 32 | 1.80 | 61% | -0.32 (-0.42 to -0.22) | ours closer |
| Autumn (Sep to Nov) | 3 | low | NBM 12Z | 1836 | 212 | 32 | 1.83 | 60% | -0.35 (-0.46 to -0.25) | ours closer |
| Autumn (Sep to Nov) | 3 | low | Plain average | 1836 | 212 | 32 | 1.93 | 61% | -0.45 (-0.60 to -0.29) | ours closer |
| Autumn (Sep to Nov) | 3 | low | Best single source | 1836 | 212 | 32 | 1.80 | 66% | -0.32 (-0.39 to -0.25) | ours closer |
| Autumn (Sep to Nov) | 5 | high | Our forecast | 2312 | 212 | 32 | 1.58 | 71% |  |  |
| Autumn (Sep to Nov) | 5 | high | NBM | 2312 | 212 | 32 | 1.69 | 68% | -0.11 (-0.20 to -0.00) | ours closer |
| Autumn (Sep to Nov) | 5 | high | NBM 12Z | 2312 | 212 | 32 | 1.75 | 67% | -0.17 (-0.26 to -0.07) | ours closer |
| Autumn (Sep to Nov) | 5 | high | Plain average | 2312 | 212 | 32 | 1.62 | 70% | -0.04 (-0.10 to +0.02) | not certain |
| Autumn (Sep to Nov) | 5 | high | Best single source | 2312 | 212 | 32 | 1.80 | 67% | -0.21 (-0.28 to -0.13) | ours closer |
| Autumn (Sep to Nov) | 5 | low | Our forecast | 1836 | 212 | 32 | 1.83 | 62% |  |  |
| Autumn (Sep to Nov) | 5 | low | NBM | 1836 | 212 | 32 | 2.03 | 55% | -0.20 (-0.32 to -0.07) | ours closer |
| Autumn (Sep to Nov) | 5 | low | NBM 12Z | 1836 | 212 | 32 | 2.06 | 54% | -0.23 (-0.35 to -0.11) | ours closer |
| Autumn (Sep to Nov) | 5 | low | Plain average | 1836 | 212 | 32 | 2.13 | 56% | -0.30 (-0.43 to -0.17) | ours closer |
| Autumn (Sep to Nov) | 5 | low | Best single source | 1836 | 212 | 32 | 2.20 | 56% | -0.37 (-0.47 to -0.26) | ours closer |
| Spring (Mar to May) | 1 | high | Our forecast | 2073 | 184 | 28 | 0.89 | 91% |  |  |
| Spring (Mar to May) | 1 | high | NBM | 2073 | 184 | 28 | 1.22 | 82% | -0.33 (-0.39 to -0.27) | ours closer |
| Spring (Mar to May) | 1 | high | NBM 12Z | 2073 | 184 | 28 | 1.24 | 82% | -0.35 (-0.40 to -0.29) | ours closer |
| Spring (Mar to May) | 1 | high | Plain average | 2073 | 184 | 28 | 1.28 | 79% | -0.39 (-0.44 to -0.34) | ours closer |
| Spring (Mar to May) | 1 | high | Best single source | 2073 | 184 | 28 | 1.20 | 83% | -0.31 (-0.36 to -0.27) | ours closer |
| Spring (Mar to May) | 1 | low | Our forecast | 1838 | 184 | 28 | 1.17 | 83% |  |  |
| Spring (Mar to May) | 1 | low | NBM | 1838 | 184 | 28 | 1.46 | 73% | -0.29 (-0.37 to -0.21) | ours closer |
| Spring (Mar to May) | 1 | low | NBM 12Z | 1838 | 184 | 28 | 1.48 | 72% | -0.31 (-0.39 to -0.23) | ours closer |
| Spring (Mar to May) | 1 | low | Plain average | 1838 | 184 | 28 | 1.47 | 74% | -0.30 (-0.36 to -0.23) | ours closer |
| Spring (Mar to May) | 1 | low | Best single source | 1838 | 184 | 28 | 1.42 | 76% | -0.24 (-0.29 to -0.20) | ours closer |
| Spring (Mar to May) | 2 | high | Our forecast | 2073 | 184 | 28 | 1.00 | 89% |  |  |
| Spring (Mar to May) | 2 | high | NBM | 2073 | 184 | 28 | 1.31 | 80% | -0.31 (-0.36 to -0.27) | ours closer |
| Spring (Mar to May) | 2 | high | NBM 12Z | 2073 | 184 | 28 | 1.35 | 79% | -0.35 (-0.40 to -0.30) | ours closer |
| Spring (Mar to May) | 2 | high | Plain average | 2073 | 184 | 28 | 1.35 | 77% | -0.35 (-0.41 to -0.30) | ours closer |
| Spring (Mar to May) | 2 | high | Best single source | 2073 | 184 | 28 | 1.34 | 79% | -0.35 (-0.41 to -0.29) | ours closer |
| Spring (Mar to May) | 2 | low | Our forecast | 1838 | 184 | 28 | 1.22 | 82% |  |  |
| Spring (Mar to May) | 2 | low | NBM | 1838 | 184 | 28 | 1.52 | 71% | -0.30 (-0.38 to -0.21) | ours closer |
| Spring (Mar to May) | 2 | low | NBM 12Z | 1838 | 184 | 28 | 1.55 | 70% | -0.32 (-0.41 to -0.24) | ours closer |
| Spring (Mar to May) | 2 | low | Plain average | 1838 | 184 | 28 | 1.48 | 73% | -0.26 (-0.34 to -0.19) | ours closer |
| Spring (Mar to May) | 2 | low | Best single source | 1838 | 184 | 28 | 1.45 | 75% | -0.23 (-0.29 to -0.17) | ours closer |
| Spring (Mar to May) | 3 | high | Our forecast | 2073 | 184 | 28 | 1.11 | 86% |  |  |
| Spring (Mar to May) | 3 | high | NBM | 2073 | 184 | 28 | 1.42 | 76% | -0.31 (-0.38 to -0.24) | ours closer |
| Spring (Mar to May) | 3 | high | NBM 12Z | 2073 | 184 | 28 | 1.46 | 75% | -0.35 (-0.43 to -0.26) | ours closer |
| Spring (Mar to May) | 3 | high | Plain average | 2073 | 184 | 28 | 1.43 | 74% | -0.32 (-0.38 to -0.27) | ours closer |
| Spring (Mar to May) | 3 | high | Best single source | 2073 | 184 | 28 | 1.54 | 73% | -0.43 (-0.50 to -0.36) | ours closer |
| Spring (Mar to May) | 3 | low | Our forecast | 1838 | 184 | 28 | 1.31 | 79% |  |  |
| Spring (Mar to May) | 3 | low | NBM | 1838 | 184 | 28 | 1.56 | 70% | -0.25 (-0.33 to -0.17) | ours closer |
| Spring (Mar to May) | 3 | low | NBM 12Z | 1838 | 184 | 28 | 1.60 | 68% | -0.29 (-0.37 to -0.21) | ours closer |
| Spring (Mar to May) | 3 | low | Plain average | 1838 | 184 | 28 | 1.56 | 72% | -0.25 (-0.33 to -0.17) | ours closer |
| Spring (Mar to May) | 3 | low | Best single source | 1838 | 184 | 28 | 1.58 | 71% | -0.27 (-0.32 to -0.22) | ours closer |
| Spring (Mar to May) | 5 | high | Our forecast | 2073 | 184 | 28 | 1.53 | 73% |  |  |
| Spring (Mar to May) | 5 | high | NBM | 2073 | 184 | 28 | 1.80 | 65% | -0.28 (-0.39 to -0.18) | ours closer |
| Spring (Mar to May) | 5 | high | NBM 12Z | 2073 | 184 | 28 | 1.93 | 62% | -0.40 (-0.52 to -0.30) | ours closer |
| Spring (Mar to May) | 5 | high | Plain average | 2073 | 184 | 28 | 1.82 | 63% | -0.29 (-0.37 to -0.21) | ours closer |
| Spring (Mar to May) | 5 | high | Best single source | 2073 | 184 | 28 | 1.97 | 62% | -0.44 (-0.52 to -0.36) | ours closer |
| Spring (Mar to May) | 5 | low | Our forecast | 1838 | 184 | 28 | 1.63 | 69% |  |  |
| Spring (Mar to May) | 5 | low | NBM | 1838 | 184 | 28 | 1.77 | 64% | -0.14 (-0.21 to -0.08) | ours closer |
| Spring (Mar to May) | 5 | low | NBM 12Z | 1838 | 184 | 28 | 1.81 | 63% | -0.19 (-0.25 to -0.12) | ours closer |
| Spring (Mar to May) | 5 | low | Plain average | 1838 | 184 | 28 | 1.78 | 65% | -0.15 (-0.22 to -0.08) | ours closer |
| Spring (Mar to May) | 5 | low | Best single source | 1838 | 184 | 28 | 1.93 | 63% | -0.30 (-0.40 to -0.21) | ours closer |
| Summer (Jun to Aug) | 1 | high | Our forecast | 2102 | 183 | 28 | 0.96 | 89% |  |  |
| Summer (Jun to Aug) | 1 | high | NBM | 2102 | 183 | 28 | 1.20 | 84% | -0.24 (-0.27 to -0.20) | ours closer |
| Summer (Jun to Aug) | 1 | high | NBM 12Z | 2102 | 183 | 28 | 1.27 | 81% | -0.31 (-0.36 to -0.26) | ours closer |
| Summer (Jun to Aug) | 1 | high | Plain average | 2102 | 183 | 28 | 1.29 | 79% | -0.33 (-0.39 to -0.28) | ours closer |
| Summer (Jun to Aug) | 1 | high | Best single source | 2102 | 183 | 28 | 1.27 | 81% | -0.32 (-0.37 to -0.27) | ours closer |
| Summer (Jun to Aug) | 1 | low | Our forecast | 1964 | 184 | 28 | 0.97 | 89% |  |  |
| Summer (Jun to Aug) | 1 | low | NBM | 1964 | 184 | 28 | 1.23 | 82% | -0.25 (-0.30 to -0.20) | ours closer |
| Summer (Jun to Aug) | 1 | low | NBM 12Z | 1964 | 184 | 28 | 1.26 | 80% | -0.29 (-0.35 to -0.23) | ours closer |
| Summer (Jun to Aug) | 1 | low | Plain average | 1964 | 184 | 28 | 1.39 | 76% | -0.42 (-0.49 to -0.34) | ours closer |
| Summer (Jun to Aug) | 1 | low | Best single source | 1964 | 184 | 28 | 1.16 | 85% | -0.18 (-0.21 to -0.15) | ours closer |
| Summer (Jun to Aug) | 2 | high | Our forecast | 2102 | 183 | 28 | 1.10 | 85% |  |  |
| Summer (Jun to Aug) | 2 | high | NBM | 2102 | 183 | 28 | 1.34 | 78% | -0.24 (-0.29 to -0.19) | ours closer |
| Summer (Jun to Aug) | 2 | high | NBM 12Z | 2102 | 183 | 28 | 1.40 | 75% | -0.30 (-0.36 to -0.25) | ours closer |
| Summer (Jun to Aug) | 2 | high | Plain average | 2102 | 183 | 28 | 1.42 | 75% | -0.32 (-0.38 to -0.26) | ours closer |
| Summer (Jun to Aug) | 2 | high | Best single source | 2102 | 183 | 28 | 1.44 | 76% | -0.34 (-0.38 to -0.29) | ours closer |
| Summer (Jun to Aug) | 2 | low | Our forecast | 1964 | 184 | 28 | 1.04 | 88% |  |  |
| Summer (Jun to Aug) | 2 | low | NBM | 1964 | 184 | 28 | 1.28 | 80% | -0.25 (-0.30 to -0.19) | ours closer |
| Summer (Jun to Aug) | 2 | low | NBM 12Z | 1964 | 184 | 28 | 1.33 | 78% | -0.30 (-0.37 to -0.23) | ours closer |
| Summer (Jun to Aug) | 2 | low | Plain average | 1964 | 184 | 28 | 1.39 | 76% | -0.35 (-0.43 to -0.28) | ours closer |
| Summer (Jun to Aug) | 2 | low | Best single source | 1964 | 184 | 28 | 1.22 | 81% | -0.18 (-0.22 to -0.15) | ours closer |
| Summer (Jun to Aug) | 3 | high | Our forecast | 2103 | 183 | 28 | 1.22 | 82% |  |  |
| Summer (Jun to Aug) | 3 | high | NBM | 2103 | 183 | 28 | 1.48 | 72% | -0.26 (-0.32 to -0.20) | ours closer |
| Summer (Jun to Aug) | 3 | high | NBM 12Z | 2103 | 183 | 28 | 1.57 | 70% | -0.34 (-0.41 to -0.27) | ours closer |
| Summer (Jun to Aug) | 3 | high | Plain average | 2103 | 183 | 28 | 1.46 | 73% | -0.24 (-0.30 to -0.18) | ours closer |
| Summer (Jun to Aug) | 3 | high | Best single source | 2103 | 183 | 28 | 1.59 | 71% | -0.37 (-0.46 to -0.28) | ours closer |
| Summer (Jun to Aug) | 3 | low | Our forecast | 1964 | 184 | 28 | 1.11 | 86% |  |  |
| Summer (Jun to Aug) | 3 | low | NBM | 1964 | 184 | 28 | 1.36 | 77% | -0.24 (-0.31 to -0.18) | ours closer |
| Summer (Jun to Aug) | 3 | low | NBM 12Z | 1964 | 184 | 28 | 1.40 | 76% | -0.29 (-0.38 to -0.21) | ours closer |
| Summer (Jun to Aug) | 3 | low | Plain average | 1964 | 184 | 28 | 1.49 | 73% | -0.38 (-0.46 to -0.30) | ours closer |
| Summer (Jun to Aug) | 3 | low | Best single source | 1964 | 184 | 28 | 1.28 | 81% | -0.16 (-0.20 to -0.12) | ours closer |
| Summer (Jun to Aug) | 5 | high | Our forecast | 2102 | 183 | 28 | 1.62 | 69% |  |  |
| Summer (Jun to Aug) | 5 | high | NBM | 2102 | 183 | 28 | 1.83 | 63% | -0.21 (-0.30 to -0.12) | ours closer |
| Summer (Jun to Aug) | 5 | high | NBM 12Z | 2102 | 183 | 28 | 1.95 | 59% | -0.32 (-0.44 to -0.21) | ours closer |
| Summer (Jun to Aug) | 5 | high | Plain average | 2102 | 183 | 28 | 1.79 | 63% | -0.17 (-0.22 to -0.11) | ours closer |
| Summer (Jun to Aug) | 5 | high | Best single source | 2102 | 183 | 28 | 2.02 | 60% | -0.40 (-0.49 to -0.31) | ours closer |
| Summer (Jun to Aug) | 5 | low | Our forecast | 1964 | 184 | 28 | 1.26 | 80% |  |  |
| Summer (Jun to Aug) | 5 | low | NBM | 1964 | 184 | 28 | 1.45 | 74% | -0.19 (-0.24 to -0.15) | ours closer |
| Summer (Jun to Aug) | 5 | low | NBM 12Z | 1964 | 184 | 28 | 1.50 | 72% | -0.24 (-0.30 to -0.19) | ours closer |
| Summer (Jun to Aug) | 5 | low | Plain average | 1964 | 184 | 28 | 1.48 | 73% | -0.22 (-0.27 to -0.18) | ours closer |
| Summer (Jun to Aug) | 5 | low | Best single source | 1964 | 184 | 28 | 1.53 | 73% | -0.27 (-0.31 to -0.23) | ours closer |
| Winter (Dec to Feb) | 1 | high | Our forecast | 2086 | 199 | 30 | 1.10 | 86% |  |  |
| Winter (Dec to Feb) | 1 | high | NBM | 2086 | 199 | 30 | 1.23 | 81% | -0.12 (-0.17 to -0.07) | ours closer |
| Winter (Dec to Feb) | 1 | high | NBM 12Z | 2086 | 199 | 30 | 1.28 | 80% | -0.17 (-0.23 to -0.12) | ours closer |
| Winter (Dec to Feb) | 1 | high | Plain average | 2086 | 199 | 30 | 1.30 | 79% | -0.20 (-0.26 to -0.14) | ours closer |
| Winter (Dec to Feb) | 1 | high | Best single source | 2086 | 199 | 30 | 1.26 | 82% | -0.16 (-0.22 to -0.10) | ours closer |
| Winter (Dec to Feb) | 1 | low | Our forecast | 1684 | 199 | 30 | 1.42 | 75% |  |  |
| Winter (Dec to Feb) | 1 | low | NBM | 1684 | 199 | 30 | 1.65 | 68% | -0.23 (-0.33 to -0.13) | ours closer |
| Winter (Dec to Feb) | 1 | low | NBM 12Z | 1684 | 199 | 30 | 1.69 | 67% | -0.27 (-0.37 to -0.17) | ours closer |
| Winter (Dec to Feb) | 1 | low | Plain average | 1684 | 199 | 30 | 1.64 | 68% | -0.21 (-0.30 to -0.13) | ours closer |
| Winter (Dec to Feb) | 1 | low | Best single source | 1684 | 199 | 30 | 1.73 | 67% | -0.30 (-0.38 to -0.22) | ours closer |
| Winter (Dec to Feb) | 2 | high | Our forecast | 2086 | 199 | 30 | 1.17 | 82% |  |  |
| Winter (Dec to Feb) | 2 | high | NBM | 2086 | 199 | 30 | 1.27 | 80% | -0.10 (-0.15 to -0.06) | ours closer |
| Winter (Dec to Feb) | 2 | high | NBM 12Z | 2086 | 199 | 30 | 1.35 | 77% | -0.18 (-0.23 to -0.13) | ours closer |
| Winter (Dec to Feb) | 2 | high | Plain average | 2086 | 199 | 30 | 1.31 | 78% | -0.14 (-0.19 to -0.09) | ours closer |
| Winter (Dec to Feb) | 2 | high | Best single source | 2086 | 199 | 30 | 1.43 | 76% | -0.26 (-0.31 to -0.22) | ours closer |
| Winter (Dec to Feb) | 2 | low | Our forecast | 1684 | 199 | 30 | 1.53 | 72% |  |  |
| Winter (Dec to Feb) | 2 | low | NBM | 1684 | 199 | 30 | 1.74 | 65% | -0.22 (-0.32 to -0.11) | ours closer |
| Winter (Dec to Feb) | 2 | low | NBM 12Z | 1684 | 199 | 30 | 1.77 | 65% | -0.24 (-0.35 to -0.14) | ours closer |
| Winter (Dec to Feb) | 2 | low | Plain average | 1684 | 199 | 30 | 1.72 | 65% | -0.20 (-0.28 to -0.11) | ours closer |
| Winter (Dec to Feb) | 2 | low | Best single source | 1684 | 199 | 30 | 1.79 | 66% | -0.27 (-0.34 to -0.19) | ours closer |
| Winter (Dec to Feb) | 3 | high | Our forecast | 2086 | 199 | 30 | 1.26 | 80% |  |  |
| Winter (Dec to Feb) | 3 | high | NBM | 2086 | 199 | 30 | 1.37 | 76% | -0.12 (-0.17 to -0.06) | ours closer |
| Winter (Dec to Feb) | 3 | high | NBM 12Z | 2086 | 199 | 30 | 1.43 | 75% | -0.18 (-0.22 to -0.14) | ours closer |
| Winter (Dec to Feb) | 3 | high | Plain average | 2086 | 199 | 30 | 1.36 | 77% | -0.11 (-0.15 to -0.06) | ours closer |
| Winter (Dec to Feb) | 3 | high | Best single source | 2086 | 199 | 30 | 1.51 | 74% | -0.26 (-0.33 to -0.18) | ours closer |
| Winter (Dec to Feb) | 3 | low | Our forecast | 1684 | 199 | 30 | 1.64 | 69% |  |  |
| Winter (Dec to Feb) | 3 | low | NBM | 1684 | 199 | 30 | 1.84 | 63% | -0.20 (-0.31 to -0.10) | ours closer |
| Winter (Dec to Feb) | 3 | low | NBM 12Z | 1684 | 199 | 30 | 1.87 | 62% | -0.24 (-0.35 to -0.13) | ours closer |
| Winter (Dec to Feb) | 3 | low | Plain average | 1684 | 199 | 30 | 1.82 | 63% | -0.18 (-0.26 to -0.10) | ours closer |
| Winter (Dec to Feb) | 3 | low | Best single source | 1684 | 199 | 30 | 2.05 | 60% | -0.41 (-0.52 to -0.31) | ours closer |
| Winter (Dec to Feb) | 5 | high | Our forecast | 2086 | 199 | 30 | 1.56 | 73% |  |  |
| Winter (Dec to Feb) | 5 | high | NBM | 2086 | 199 | 30 | 1.66 | 69% | -0.10 (-0.16 to -0.04) | ours closer |
| Winter (Dec to Feb) | 5 | high | NBM 12Z | 2086 | 199 | 30 | 1.76 | 67% | -0.20 (-0.27 to -0.14) | ours closer |
| Winter (Dec to Feb) | 5 | high | Plain average | 2086 | 199 | 30 | 1.63 | 69% | -0.07 (-0.13 to -0.01) | ours closer |
| Winter (Dec to Feb) | 5 | high | Best single source | 2086 | 199 | 30 | 1.88 | 65% | -0.32 (-0.40 to -0.24) | ours closer |
| Winter (Dec to Feb) | 5 | low | Our forecast | 1684 | 199 | 30 | 2.09 | 55% |  |  |
| Winter (Dec to Feb) | 5 | low | NBM | 1684 | 199 | 30 | 2.14 | 56% | -0.05 (-0.19 to +0.10) | not certain |
| Winter (Dec to Feb) | 5 | low | NBM 12Z | 1684 | 199 | 30 | 2.19 | 55% | -0.11 (-0.24 to +0.03) | not certain |
| Winter (Dec to Feb) | 5 | low | Plain average | 1684 | 199 | 30 | 2.26 | 54% | -0.17 (-0.30 to -0.04) | ours closer |
| Winter (Dec to Feb) | 5 | low | Best single source | 1684 | 199 | 30 | 2.60 | 49% | -0.51 (-0.66 to -0.37) | ours closer |

## Days left out

Each row left out has one reason, the first that applies in this order: station value, hourly temperatures, window, then each forecast in turn.

- **A**: extreme outside NBM's window (9,252)
- **B**: no station value (1,928)
- **C**: Our forecast: no forecast (72)
- **D**: NBM: bulletin not saved (47)

| Day | Value | Asked | Counted | A | B | C | D |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | high | 9360 | 8573 | 525 | 241 | 9 | 12 |
| 1 | low | 9360 | 7322 | 1788 | 241 | 9 | 0 |
| 2 | high | 9360 | 8573 | 525 | 241 | 9 | 12 |
| 2 | low | 9360 | 7322 | 1788 | 241 | 9 | 0 |
| 3 | high | 9360 | 8574 | 525 | 241 | 9 | 11 |
| 3 | low | 9360 | 7322 | 1788 | 241 | 9 | 0 |
| 5 | high | 9360 | 8573 | 525 | 241 | 9 | 12 |
| 5 | low | 9360 | 7322 | 1788 | 241 | 9 | 0 |

| Station | Value | Asked | Counted | A | B | C | D |
|---|---|---:|---:|---:|---:|---:|---:|
| 1018621 | high | 3120 | 2924 | 128 | 60 | 4 | 4 |
| 1018621 | low | 3120 | 2424 | 632 | 60 | 4 | 0 |
| 1021830 | high | 3120 | 2948 | 160 | 4 | 4 | 4 |
| 1021830 | low | 3120 | 2532 | 580 | 4 | 4 | 0 |
| 1026271 | high | 3120 | 2980 | 92 | 40 | 4 | 4 |
| 1026271 | low | 3120 | 2372 | 704 | 40 | 4 | 0 |
| 1064324 | high | 3120 | 2796 | 260 | 56 | 4 | 4 |
| 1064324 | low | 3120 | 2404 | 660 | 56 | 0 | 0 |
| 1068134 | high | 3120 | 2765 | 284 | 68 | 0 | 3 |
| 1068134 | low | 3120 | 2468 | 584 | 68 | 0 | 0 |
| 1098941 | high | 3120 | 2652 | 196 | 268 | 0 | 4 |
| 1098941 | low | 3120 | 2308 | 540 | 268 | 4 | 0 |
| 1100031 | high | 3120 | 2944 | 108 | 60 | 4 | 4 |
| 1100031 | low | 3120 | 2452 | 604 | 60 | 4 | 0 |
| 1108395 | high | 3120 | 2848 | 88 | 176 | 4 | 4 |
| 1108395 | low | 3120 | 2384 | 556 | 176 | 4 | 0 |
| 1126146 | high | 3120 | 2972 | 120 | 20 | 4 | 4 |
| 1126146 | low | 3120 | 2504 | 592 | 20 | 4 | 0 |
| 1152105 | high | 3120 | 2836 | 112 | 164 | 4 | 4 |
| 1152105 | low | 3120 | 2444 | 508 | 164 | 4 | 0 |
| 1163781 | high | 3120 | 2936 | 136 | 40 | 4 | 4 |
| 1163781 | low | 3120 | 2560 | 516 | 40 | 4 | 0 |
| 1183001 | high | 3120 | 2692 | 416 | 8 | 0 | 4 |
| 1183001 | low | 3120 | 2436 | 676 | 8 | 0 | 0 |

| Season | Value | Asked | Counted | A | B | C | D |
|---|---|---:|---:|---:|---:|---:|---:|
| Autumn (Sep to Nov) | high | 10176 | 9248 | 664 | 264 | 0 | 0 |
| Autumn (Sep to Nov) | low | 10176 | 7344 | 2568 | 264 | 0 | 0 |
| Spring (Mar to May) | high | 8832 | 8292 | 320 | 220 | 0 | 0 |
| Spring (Mar to May) | low | 8832 | 7352 | 1260 | 220 | 0 | 0 |
| Summer (Jun to Aug) | high | 8832 | 8409 | 112 | 264 | 0 | 47 |
| Summer (Jun to Aug) | low | 8832 | 7856 | 712 | 264 | 0 | 0 |
| Winter (Dec to Feb) | high | 9600 | 8344 | 1004 | 216 | 36 | 0 |
| Winter (Dec to Feb) | low | 9600 | 6736 | 2612 | 216 | 36 | 0 |

## Chance of a wet day (reported, not ranked)

Brier score of our own chance of 1.0 mm (0.04 in) or more, on the station days above that have a gauge total. Lower is better.

| Day | Station days | Brier score |
|---|---:|---:|
| 1 | 8733 | 0.071 |
| 2 | 8734 | 0.080 |
| 3 | 8734 | 0.090 |
| 5 | 8734 | 0.120 |

No number for NBM: its chances are for 0.01 in (0.25 mm) in 12 hours ending 00 or 12 UTC, the gauge here gives one total per climate day, and the rules do not say how to turn one into the other.

## Sources

- Our forecast: Weather data by Open-Meteo.com, CC BY 4.0
- NBM: NOAA, public domain
- NBM 12Z: NOAA, public domain
- Plain average: Weather data by Open-Meteo.com, CC BY 4.0
- Best single source: Weather data by Open-Meteo.com, CC BY 4.0
- Station values: Environment and Climate Change Canada
- NBM columns and windows: https://vlab.noaa.gov/web/mdl/nbm-textcard-v5.0
