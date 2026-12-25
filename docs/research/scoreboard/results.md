# Accuracy scoreboard, past part (run by `backend/scripts/scoreboard.py`)

Rules: docs/ALGORITHM.md, "Accuracy scoreboard" (25 Dec 2026). Asked: 1 Nov 2024 to 20 Dec 2026, 12 stations, days 1, 2, 3 and 5 ahead. Counted: 44,807 of 74,880 (one station, day, lead, and high or low each).

- **Same days for everyone**: a row counts only when the station and every forecast below have a value.
- **NBM**: high from its 00Z run on the evening of the issue day, low from its 18Z run on the issue day. **NBM 12Z**: both from the 12Z run of the issue day, which is older than some of the runs we use.
- **Window rule**: the station's hourly temperatures must put the high between 12 and 06 UTC, the low between 00 and 18 UTC. The climate day runs from 06 to 06 UTC, so NBM's low window opens six hours before it: an evening colder than the climate day's low counts against NBM. The rules do not exclude such days.
- **Ours minus it**: difference in average miss, below zero is better for us. 95% interval from 10,000 draws of whole weeks. A win needs the whole interval below zero; a loss is one wholly above. No result is named under 90 different days.
- **Our forecast** is `temperature_consensus(joint=True)`. 5,000 of its counted values were made again with the live per-issue code (`temperature_stats`): largest gap 2e-08 °C. The easing of lows switched on for some places (`valley_lows`, `half_cooling_lows`) is not in it.
- NBM's bulletin holds whole °F, so its values carry up to 0.28 °C (0.5 °F) of rounding. The others are not rounded.

## By lead

| Day | Value | Forecast | Station days | Days | Weeks | Average miss, °C | Within 2 °C | Ours minus it, °C (95%) | Result |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | high | Our forecast | 6030 | 551 | 80 | 1.02 | 88% |  |  |
| 1 | high | NBM | 6030 | 551 | 80 | 1.22 | 82% | -0.20 (-0.23 to -0.16) | ours closer |
| 1 | high | NBM 12Z | 6030 | 551 | 80 | 1.26 | 81% | -0.24 (-0.27 to -0.20) | ours closer |
| 1 | high | Plain average | 6030 | 551 | 80 | 1.28 | 80% | -0.26 (-0.30 to -0.22) | ours closer |
| 1 | high | Best single source | 6030 | 551 | 80 | 1.24 | 82% | -0.22 (-0.26 to -0.19) | ours closer |
| 1 | low | Our forecast | 5131 | 551 | 80 | 1.25 | 81% |  |  |
| 1 | low | NBM | 5131 | 551 | 80 | 1.50 | 72% | -0.25 (-0.30 to -0.20) | ours closer |
| 1 | low | NBM 12Z | 5131 | 551 | 80 | 1.53 | 71% | -0.28 (-0.32 to -0.23) | ours closer |
| 1 | low | Plain average | 5131 | 551 | 80 | 1.58 | 71% | -0.33 (-0.39 to -0.26) | ours closer |
| 1 | low | Best single source | 5131 | 551 | 80 | 1.51 | 74% | -0.26 (-0.30 to -0.22) | ours closer |
| 2 | high | Our forecast | 6042 | 552 | 80 | 1.12 | 85% |  |  |
| 2 | high | NBM | 6042 | 552 | 80 | 1.31 | 80% | -0.18 (-0.22 to -0.15) | ours closer |
| 2 | high | NBM 12Z | 6042 | 552 | 80 | 1.35 | 78% | -0.23 (-0.26 to -0.19) | ours closer |
| 2 | high | Plain average | 6042 | 552 | 80 | 1.35 | 77% | -0.22 (-0.26 to -0.18) | ours closer |
| 2 | high | Best single source | 6042 | 552 | 80 | 1.40 | 78% | -0.27 (-0.31 to -0.24) | ours closer |
| 2 | low | Our forecast | 5143 | 552 | 80 | 1.33 | 78% |  |  |
| 2 | low | NBM | 5143 | 552 | 80 | 1.58 | 70% | -0.25 (-0.30 to -0.20) | ours closer |
| 2 | low | NBM 12Z | 5143 | 552 | 80 | 1.60 | 69% | -0.27 (-0.32 to -0.22) | ours closer |
| 2 | low | Plain average | 5143 | 552 | 80 | 1.63 | 68% | -0.31 (-0.37 to -0.24) | ours closer |
| 2 | low | Best single source | 5143 | 552 | 80 | 1.57 | 71% | -0.24 (-0.28 to -0.21) | ours closer |
| 3 | high | Our forecast | 6054 | 553 | 80 | 1.23 | 82% |  |  |
| 3 | high | NBM | 6054 | 553 | 80 | 1.41 | 76% | -0.18 (-0.22 to -0.13) | ours closer |
| 3 | high | NBM 12Z | 6054 | 553 | 80 | 1.46 | 74% | -0.23 (-0.27 to -0.19) | ours closer |
| 3 | high | Plain average | 6054 | 553 | 80 | 1.42 | 75% | -0.19 (-0.23 to -0.15) | ours closer |
| 3 | high | Best single source | 6054 | 553 | 80 | 1.53 | 74% | -0.31 (-0.36 to -0.25) | ours closer |
| 3 | low | Our forecast | 5155 | 553 | 80 | 1.43 | 75% |  |  |
| 3 | low | NBM | 5155 | 553 | 80 | 1.65 | 68% | -0.21 (-0.26 to -0.17) | ours closer |
| 3 | low | NBM 12Z | 5155 | 553 | 80 | 1.68 | 67% | -0.25 (-0.30 to -0.19) | ours closer |
| 3 | low | Plain average | 5155 | 553 | 80 | 1.73 | 66% | -0.30 (-0.37 to -0.23) | ours closer |
| 3 | low | Best single source | 5155 | 553 | 80 | 1.74 | 68% | -0.31 (-0.36 to -0.27) | ours closer |
| 5 | high | Our forecast | 6077 | 555 | 80 | 1.58 | 71% |  |  |
| 5 | high | NBM | 6077 | 555 | 80 | 1.72 | 67% | -0.14 (-0.19 to -0.08) | ours closer |
| 5 | high | NBM 12Z | 6077 | 555 | 80 | 1.83 | 65% | -0.24 (-0.30 to -0.18) | ours closer |
| 5 | high | Plain average | 6077 | 555 | 80 | 1.73 | 66% | -0.14 (-0.19 to -0.10) | ours closer |
| 5 | high | Best single source | 6077 | 555 | 80 | 1.95 | 63% | -0.36 (-0.42 to -0.30) | ours closer |
| 5 | low | Our forecast | 5175 | 555 | 80 | 1.76 | 64% |  |  |
| 5 | low | NBM | 5175 | 555 | 80 | 1.86 | 62% | -0.10 (-0.16 to -0.03) | ours closer |
| 5 | low | NBM 12Z | 5175 | 555 | 80 | 1.90 | 61% | -0.14 (-0.20 to -0.08) | ours closer |
| 5 | low | Plain average | 5175 | 555 | 80 | 1.97 | 61% | -0.20 (-0.27 to -0.14) | ours closer |
| 5 | low | Best single source | 5175 | 555 | 80 | 2.14 | 59% | -0.38 (-0.44 to -0.31) | ours closer |

## By station

| Station | Day | Value | Forecast | Station days | Days | Weeks | Average miss, °C | Within 2 °C | Ours minus it, °C (95%) | Result |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1018621 | 1 | high | Our forecast | 522 | 522 | 80 | 0.89 | 92% |  |  |
| 1018621 | 1 | high | NBM | 522 | 522 | 80 | 1.10 | 86% | -0.21 (-0.27 to -0.14) | ours closer |
| 1018621 | 1 | high | NBM 12Z | 522 | 522 | 80 | 1.14 | 84% | -0.25 (-0.32 to -0.19) | ours closer |
| 1018621 | 1 | high | Plain average | 522 | 522 | 80 | 1.00 | 88% | -0.12 (-0.19 to -0.04) | ours closer |
| 1018621 | 1 | high | Best single source | 522 | 522 | 80 | 1.03 | 88% | -0.14 (-0.20 to -0.08) | ours closer |
| 1018621 | 1 | low | Our forecast | 432 | 432 | 80 | 1.06 | 88% |  |  |
| 1018621 | 1 | low | NBM | 432 | 432 | 80 | 1.42 | 76% | -0.36 (-0.46 to -0.25) | ours closer |
| 1018621 | 1 | low | NBM 12Z | 432 | 432 | 80 | 1.42 | 76% | -0.36 (-0.47 to -0.25) | ours closer |
| 1018621 | 1 | low | Plain average | 432 | 432 | 80 | 1.46 | 72% | -0.40 (-0.53 to -0.26) | ours closer |
| 1018621 | 1 | low | Best single source | 432 | 432 | 80 | 1.33 | 77% | -0.26 (-0.37 to -0.17) | ours closer |
| 1018621 | 2 | high | Our forecast | 523 | 523 | 80 | 1.00 | 88% |  |  |
| 1018621 | 2 | high | NBM | 523 | 523 | 80 | 1.17 | 83% | -0.17 (-0.25 to -0.09) | ours closer |
| 1018621 | 2 | high | NBM 12Z | 523 | 523 | 80 | 1.21 | 81% | -0.21 (-0.29 to -0.13) | ours closer |
| 1018621 | 2 | high | Plain average | 523 | 523 | 80 | 1.10 | 85% | -0.10 (-0.19 to -0.01) | ours closer |
| 1018621 | 2 | high | Best single source | 523 | 523 | 80 | 1.12 | 85% | -0.12 (-0.20 to -0.04) | ours closer |
| 1018621 | 2 | low | Our forecast | 433 | 433 | 80 | 1.15 | 82% |  |  |
| 1018621 | 2 | low | NBM | 433 | 433 | 80 | 1.42 | 73% | -0.27 (-0.37 to -0.17) | ours closer |
| 1018621 | 2 | low | NBM 12Z | 433 | 433 | 80 | 1.46 | 73% | -0.31 (-0.41 to -0.21) | ours closer |
| 1018621 | 2 | low | Plain average | 433 | 433 | 80 | 1.56 | 65% | -0.41 (-0.56 to -0.26) | ours closer |
| 1018621 | 2 | low | Best single source | 433 | 433 | 80 | 1.39 | 74% | -0.24 (-0.37 to -0.12) | ours closer |
| 1018621 | 3 | high | Our forecast | 524 | 524 | 80 | 1.07 | 87% |  |  |
| 1018621 | 3 | high | NBM | 524 | 524 | 80 | 1.25 | 79% | -0.19 (-0.27 to -0.10) | ours closer |
| 1018621 | 3 | high | NBM 12Z | 524 | 524 | 80 | 1.28 | 79% | -0.21 (-0.30 to -0.13) | ours closer |
| 1018621 | 3 | high | Plain average | 524 | 524 | 80 | 1.14 | 84% | -0.07 (-0.15 to +0.01) | not certain |
| 1018621 | 3 | high | Best single source | 524 | 524 | 80 | 1.30 | 81% | -0.23 (-0.34 to -0.12) | ours closer |
| 1018621 | 3 | low | Our forecast | 434 | 434 | 80 | 1.24 | 81% |  |  |
| 1018621 | 3 | low | NBM | 434 | 434 | 80 | 1.46 | 73% | -0.23 (-0.33 to -0.12) | ours closer |
| 1018621 | 3 | low | NBM 12Z | 434 | 434 | 80 | 1.50 | 72% | -0.26 (-0.38 to -0.15) | ours closer |
| 1018621 | 3 | low | Plain average | 434 | 434 | 80 | 1.70 | 61% | -0.46 (-0.61 to -0.30) | ours closer |
| 1018621 | 3 | low | Best single source | 434 | 434 | 80 | 1.52 | 74% | -0.28 (-0.44 to -0.14) | ours closer |
| 1018621 | 5 | high | Our forecast | 526 | 526 | 80 | 1.33 | 78% |  |  |
| 1018621 | 5 | high | NBM | 526 | 526 | 80 | 1.44 | 75% | -0.11 (-0.19 to -0.02) | ours closer |
| 1018621 | 5 | high | NBM 12Z | 526 | 526 | 80 | 1.49 | 73% | -0.16 (-0.25 to -0.06) | ours closer |
| 1018621 | 5 | high | Plain average | 526 | 526 | 80 | 1.39 | 77% | -0.05 (-0.13 to +0.02) | not certain |
| 1018621 | 5 | high | Best single source | 526 | 526 | 80 | 1.49 | 74% | -0.16 (-0.29 to -0.04) | ours closer |
| 1018621 | 5 | low | Our forecast | 436 | 436 | 80 | 1.48 | 70% |  |  |
| 1018621 | 5 | low | NBM | 436 | 436 | 80 | 1.59 | 69% | -0.12 (-0.23 to -0.00) | ours closer |
| 1018621 | 5 | low | NBM 12Z | 436 | 436 | 80 | 1.62 | 67% | -0.14 (-0.25 to -0.03) | ours closer |
| 1018621 | 5 | low | Plain average | 436 | 436 | 80 | 1.81 | 61% | -0.33 (-0.49 to -0.17) | ours closer |
| 1018621 | 5 | low | Best single source | 436 | 436 | 80 | 1.84 | 61% | -0.36 (-0.50 to -0.23) | ours closer |
| 1021830 | 1 | high | Our forecast | 521 | 521 | 80 | 0.81 | 93% |  |  |
| 1021830 | 1 | high | NBM | 521 | 521 | 80 | 0.98 | 89% | -0.17 (-0.25 to -0.09) | ours closer |
| 1021830 | 1 | high | NBM 12Z | 521 | 521 | 80 | 1.01 | 88% | -0.20 (-0.27 to -0.13) | ours closer |
| 1021830 | 1 | high | Plain average | 521 | 521 | 80 | 1.01 | 90% | -0.19 (-0.26 to -0.13) | ours closer |
| 1021830 | 1 | high | Best single source | 521 | 521 | 80 | 1.03 | 89% | -0.21 (-0.29 to -0.14) | ours closer |
| 1021830 | 1 | low | Our forecast | 445 | 445 | 80 | 0.95 | 89% |  |  |
| 1021830 | 1 | low | NBM | 445 | 445 | 80 | 1.26 | 80% | -0.31 (-0.40 to -0.22) | ours closer |
| 1021830 | 1 | low | NBM 12Z | 445 | 445 | 80 | 1.27 | 79% | -0.32 (-0.42 to -0.22) | ours closer |
| 1021830 | 1 | low | Plain average | 445 | 445 | 80 | 1.01 | 91% | -0.06 (-0.11 to -0.02) | ours closer |
| 1021830 | 1 | low | Best single source | 445 | 445 | 80 | 1.18 | 84% | -0.23 (-0.31 to -0.16) | ours closer |
| 1021830 | 2 | high | Our forecast | 522 | 522 | 80 | 0.90 | 92% |  |  |
| 1021830 | 2 | high | NBM | 522 | 522 | 80 | 1.04 | 87% | -0.14 (-0.22 to -0.06) | ours closer |
| 1021830 | 2 | high | NBM 12Z | 522 | 522 | 80 | 1.09 | 87% | -0.19 (-0.27 to -0.11) | ours closer |
| 1021830 | 2 | high | Plain average | 522 | 522 | 80 | 1.08 | 85% | -0.18 (-0.25 to -0.12) | ours closer |
| 1021830 | 2 | high | Best single source | 522 | 522 | 80 | 1.10 | 85% | -0.20 (-0.29 to -0.11) | ours closer |
| 1021830 | 2 | low | Our forecast | 446 | 446 | 80 | 1.07 | 85% |  |  |
| 1021830 | 2 | low | NBM | 446 | 446 | 80 | 1.31 | 78% | -0.24 (-0.34 to -0.14) | ours closer |
| 1021830 | 2 | low | NBM 12Z | 446 | 446 | 80 | 1.34 | 76% | -0.27 (-0.37 to -0.18) | ours closer |
| 1021830 | 2 | low | Plain average | 446 | 446 | 80 | 1.07 | 87% | -0.00 (-0.04 to +0.04) | not certain |
| 1021830 | 2 | low | Best single source | 446 | 446 | 80 | 1.33 | 78% | -0.26 (-0.38 to -0.15) | ours closer |
| 1021830 | 3 | high | Our forecast | 523 | 523 | 80 | 0.98 | 88% |  |  |
| 1021830 | 3 | high | NBM | 523 | 523 | 80 | 1.13 | 85% | -0.15 (-0.23 to -0.07) | ours closer |
| 1021830 | 3 | high | NBM 12Z | 523 | 523 | 80 | 1.16 | 84% | -0.19 (-0.26 to -0.11) | ours closer |
| 1021830 | 3 | high | Plain average | 523 | 523 | 80 | 1.12 | 83% | -0.14 (-0.21 to -0.07) | ours closer |
| 1021830 | 3 | high | Best single source | 523 | 523 | 80 | 1.17 | 83% | -0.19 (-0.29 to -0.10) | ours closer |
| 1021830 | 3 | low | Our forecast | 447 | 447 | 80 | 1.13 | 85% |  |  |
| 1021830 | 3 | low | NBM | 447 | 447 | 80 | 1.40 | 75% | -0.27 (-0.36 to -0.18) | ours closer |
| 1021830 | 3 | low | NBM 12Z | 447 | 447 | 80 | 1.42 | 74% | -0.29 (-0.39 to -0.20) | ours closer |
| 1021830 | 3 | low | Plain average | 447 | 447 | 80 | 1.15 | 85% | -0.02 (-0.07 to +0.02) | not certain |
| 1021830 | 3 | low | Best single source | 447 | 447 | 80 | 1.42 | 75% | -0.29 (-0.41 to -0.18) | ours closer |
| 1021830 | 5 | high | Our forecast | 525 | 525 | 80 | 1.21 | 84% |  |  |
| 1021830 | 5 | high | NBM | 525 | 525 | 80 | 1.35 | 79% | -0.13 (-0.23 to -0.04) | ours closer |
| 1021830 | 5 | high | NBM 12Z | 525 | 525 | 80 | 1.43 | 77% | -0.22 (-0.32 to -0.11) | ours closer |
| 1021830 | 5 | high | Plain average | 525 | 525 | 80 | 1.34 | 79% | -0.13 (-0.21 to -0.05) | ours closer |
| 1021830 | 5 | high | Best single source | 525 | 525 | 80 | 1.49 | 76% | -0.28 (-0.37 to -0.18) | ours closer |
| 1021830 | 5 | low | Our forecast | 448 | 448 | 80 | 1.39 | 74% |  |  |
| 1021830 | 5 | low | NBM | 448 | 448 | 80 | 1.51 | 71% | -0.12 (-0.22 to -0.03) | ours closer |
| 1021830 | 5 | low | NBM 12Z | 448 | 448 | 80 | 1.55 | 71% | -0.16 (-0.25 to -0.07) | ours closer |
| 1021830 | 5 | low | Plain average | 448 | 448 | 80 | 1.41 | 75% | -0.02 (-0.09 to +0.05) | not certain |
| 1021830 | 5 | low | Best single source | 448 | 448 | 80 | 1.67 | 71% | -0.28 (-0.42 to -0.15) | ours closer |
| 1026271 | 1 | high | Our forecast | 530 | 530 | 80 | 0.75 | 95% |  |  |
| 1026271 | 1 | high | NBM | 530 | 530 | 80 | 0.89 | 92% | -0.15 (-0.21 to -0.08) | ours closer |
| 1026271 | 1 | high | NBM 12Z | 530 | 530 | 80 | 0.92 | 91% | -0.18 (-0.24 to -0.11) | ours closer |
| 1026271 | 1 | high | Plain average | 530 | 530 | 80 | 0.82 | 93% | -0.07 (-0.12 to -0.03) | ours closer |
| 1026271 | 1 | high | Best single source | 530 | 530 | 80 | 0.93 | 92% | -0.18 (-0.25 to -0.12) | ours closer |
| 1026271 | 1 | low | Our forecast | 415 | 415 | 80 | 1.12 | 83% |  |  |
| 1026271 | 1 | low | NBM | 415 | 415 | 80 | 1.48 | 72% | -0.36 (-0.46 to -0.26) | ours closer |
| 1026271 | 1 | low | NBM 12Z | 415 | 415 | 80 | 1.48 | 73% | -0.36 (-0.46 to -0.26) | ours closer |
| 1026271 | 1 | low | Plain average | 415 | 415 | 80 | 1.46 | 68% | -0.34 (-0.47 to -0.21) | ours closer |
| 1026271 | 1 | low | Best single source | 415 | 415 | 80 | 1.39 | 77% | -0.27 (-0.37 to -0.18) | ours closer |
| 1026271 | 2 | high | Our forecast | 531 | 531 | 80 | 0.82 | 93% |  |  |
| 1026271 | 2 | high | NBM | 531 | 531 | 80 | 0.97 | 91% | -0.15 (-0.22 to -0.08) | ours closer |
| 1026271 | 2 | high | NBM 12Z | 531 | 531 | 80 | 1.00 | 89% | -0.18 (-0.25 to -0.10) | ours closer |
| 1026271 | 2 | high | Plain average | 531 | 531 | 80 | 0.88 | 91% | -0.06 (-0.11 to -0.01) | ours closer |
| 1026271 | 2 | high | Best single source | 531 | 531 | 80 | 1.01 | 90% | -0.18 (-0.25 to -0.12) | ours closer |
| 1026271 | 2 | low | Our forecast | 416 | 416 | 80 | 1.22 | 84% |  |  |
| 1026271 | 2 | low | NBM | 416 | 416 | 80 | 1.54 | 71% | -0.33 (-0.44 to -0.22) | ours closer |
| 1026271 | 2 | low | NBM 12Z | 416 | 416 | 80 | 1.54 | 70% | -0.33 (-0.44 to -0.22) | ours closer |
| 1026271 | 2 | low | Plain average | 416 | 416 | 80 | 1.55 | 66% | -0.34 (-0.47 to -0.21) | ours closer |
| 1026271 | 2 | low | Best single source | 416 | 416 | 80 | 1.49 | 71% | -0.27 (-0.37 to -0.18) | ours closer |
| 1026271 | 3 | high | Our forecast | 532 | 532 | 80 | 0.92 | 91% |  |  |
| 1026271 | 3 | high | NBM | 532 | 532 | 80 | 1.02 | 89% | -0.10 (-0.18 to -0.03) | ours closer |
| 1026271 | 3 | high | NBM 12Z | 532 | 532 | 80 | 1.08 | 87% | -0.16 (-0.23 to -0.08) | ours closer |
| 1026271 | 3 | high | Plain average | 532 | 532 | 80 | 0.95 | 89% | -0.03 (-0.07 to +0.01) | not certain |
| 1026271 | 3 | high | Best single source | 532 | 532 | 80 | 1.08 | 87% | -0.17 (-0.26 to -0.06) | ours closer |
| 1026271 | 3 | low | Our forecast | 417 | 417 | 80 | 1.33 | 77% |  |  |
| 1026271 | 3 | low | NBM | 417 | 417 | 80 | 1.62 | 67% | -0.29 (-0.40 to -0.18) | ours closer |
| 1026271 | 3 | low | NBM 12Z | 417 | 417 | 80 | 1.62 | 67% | -0.29 (-0.40 to -0.18) | ours closer |
| 1026271 | 3 | low | Plain average | 417 | 417 | 80 | 1.68 | 65% | -0.35 (-0.48 to -0.21) | ours closer |
| 1026271 | 3 | low | Best single source | 417 | 417 | 80 | 1.64 | 68% | -0.31 (-0.42 to -0.20) | ours closer |
| 1026271 | 5 | high | Our forecast | 534 | 534 | 80 | 1.18 | 83% |  |  |
| 1026271 | 5 | high | NBM | 534 | 534 | 80 | 1.23 | 83% | -0.05 (-0.13 to +0.02) | not certain |
| 1026271 | 5 | high | NBM 12Z | 534 | 534 | 80 | 1.27 | 80% | -0.09 (-0.18 to -0.00) | ours closer |
| 1026271 | 5 | high | Plain average | 534 | 534 | 80 | 1.20 | 83% | -0.02 (-0.08 to +0.04) | not certain |
| 1026271 | 5 | high | Best single source | 534 | 534 | 80 | 1.31 | 81% | -0.14 (-0.25 to -0.02) | ours closer |
| 1026271 | 5 | low | Our forecast | 419 | 419 | 80 | 1.54 | 69% |  |  |
| 1026271 | 5 | low | NBM | 419 | 419 | 80 | 1.78 | 62% | -0.23 (-0.34 to -0.13) | ours closer |
| 1026271 | 5 | low | NBM 12Z | 419 | 419 | 80 | 1.81 | 60% | -0.27 (-0.38 to -0.15) | ours closer |
| 1026271 | 5 | low | Plain average | 419 | 419 | 80 | 1.69 | 63% | -0.15 (-0.25 to -0.04) | ours closer |
| 1026271 | 5 | low | Best single source | 419 | 419 | 80 | 1.79 | 65% | -0.25 (-0.36 to -0.12) | ours closer |
| 1064324 | 1 | high | Our forecast | 489 | 489 | 80 | 0.98 | 92% |  |  |
| 1064324 | 1 | high | NBM | 489 | 489 | 80 | 1.28 | 82% | -0.29 (-0.37 to -0.22) | ours closer |
| 1064324 | 1 | high | NBM 12Z | 489 | 489 | 80 | 1.31 | 80% | -0.33 (-0.41 to -0.25) | ours closer |
| 1064324 | 1 | high | Plain average | 489 | 489 | 80 | 1.24 | 81% | -0.26 (-0.35 to -0.16) | ours closer |
| 1064324 | 1 | high | Best single source | 489 | 489 | 80 | 1.20 | 81% | -0.22 (-0.33 to -0.11) | ours closer |
| 1064324 | 1 | low | Our forecast | 423 | 423 | 80 | 1.14 | 86% |  |  |
| 1064324 | 1 | low | NBM | 423 | 423 | 80 | 1.34 | 75% | -0.20 (-0.28 to -0.11) | ours closer |
| 1064324 | 1 | low | NBM 12Z | 423 | 423 | 80 | 1.36 | 75% | -0.22 (-0.31 to -0.13) | ours closer |
| 1064324 | 1 | low | Plain average | 423 | 423 | 80 | 1.39 | 74% | -0.24 (-0.35 to -0.13) | ours closer |
| 1064324 | 1 | low | Best single source | 423 | 423 | 80 | 1.31 | 80% | -0.17 (-0.35 to -0.01) | ours closer |
| 1064324 | 2 | high | Our forecast | 490 | 490 | 80 | 1.09 | 87% |  |  |
| 1064324 | 2 | high | NBM | 490 | 490 | 80 | 1.34 | 81% | -0.25 (-0.32 to -0.19) | ours closer |
| 1064324 | 2 | high | NBM 12Z | 490 | 490 | 80 | 1.39 | 77% | -0.31 (-0.38 to -0.23) | ours closer |
| 1064324 | 2 | high | Plain average | 490 | 490 | 80 | 1.32 | 79% | -0.23 (-0.32 to -0.14) | ours closer |
| 1064324 | 2 | high | Best single source | 490 | 490 | 80 | 1.43 | 75% | -0.34 (-0.45 to -0.23) | ours closer |
| 1064324 | 2 | low | Our forecast | 424 | 424 | 80 | 1.20 | 83% |  |  |
| 1064324 | 2 | low | NBM | 424 | 424 | 80 | 1.42 | 73% | -0.22 (-0.32 to -0.13) | ours closer |
| 1064324 | 2 | low | NBM 12Z | 424 | 424 | 80 | 1.42 | 72% | -0.22 (-0.32 to -0.12) | ours closer |
| 1064324 | 2 | low | Plain average | 424 | 424 | 80 | 1.50 | 71% | -0.31 (-0.43 to -0.18) | ours closer |
| 1064324 | 2 | low | Best single source | 424 | 424 | 80 | 1.49 | 74% | -0.29 (-0.44 to -0.14) | ours closer |
| 1064324 | 3 | high | Our forecast | 491 | 491 | 80 | 1.22 | 83% |  |  |
| 1064324 | 3 | high | NBM | 491 | 491 | 80 | 1.47 | 75% | -0.25 (-0.32 to -0.19) | ours closer |
| 1064324 | 3 | high | NBM 12Z | 491 | 491 | 80 | 1.52 | 73% | -0.30 (-0.38 to -0.23) | ours closer |
| 1064324 | 3 | high | Plain average | 491 | 491 | 80 | 1.38 | 76% | -0.16 (-0.25 to -0.07) | ours closer |
| 1064324 | 3 | high | Best single source | 491 | 491 | 80 | 1.55 | 73% | -0.33 (-0.45 to -0.21) | ours closer |
| 1064324 | 3 | low | Our forecast | 425 | 425 | 80 | 1.25 | 80% |  |  |
| 1064324 | 3 | low | NBM | 425 | 425 | 80 | 1.47 | 72% | -0.23 (-0.33 to -0.13) | ours closer |
| 1064324 | 3 | low | NBM 12Z | 425 | 425 | 80 | 1.50 | 70% | -0.26 (-0.36 to -0.16) | ours closer |
| 1064324 | 3 | low | Plain average | 425 | 425 | 80 | 1.56 | 70% | -0.31 (-0.45 to -0.18) | ours closer |
| 1064324 | 3 | low | Best single source | 425 | 425 | 80 | 1.61 | 71% | -0.37 (-0.55 to -0.19) | ours closer |
| 1064324 | 5 | high | Our forecast | 493 | 493 | 80 | 1.59 | 71% |  |  |
| 1064324 | 5 | high | NBM | 493 | 493 | 80 | 1.77 | 65% | -0.18 (-0.30 to -0.07) | ours closer |
| 1064324 | 5 | high | NBM 12Z | 493 | 493 | 80 | 1.92 | 60% | -0.33 (-0.46 to -0.22) | ours closer |
| 1064324 | 5 | high | Plain average | 493 | 493 | 80 | 1.63 | 70% | -0.04 (-0.13 to +0.06) | not certain |
| 1064324 | 5 | high | Best single source | 493 | 493 | 80 | 2.01 | 60% | -0.42 (-0.59 to -0.26) | ours closer |
| 1064324 | 5 | low | Our forecast | 426 | 426 | 80 | 1.59 | 69% |  |  |
| 1064324 | 5 | low | NBM | 426 | 426 | 80 | 1.60 | 67% | -0.01 (-0.11 to +0.10) | not certain |
| 1064324 | 5 | low | NBM 12Z | 426 | 426 | 80 | 1.66 | 65% | -0.07 (-0.18 to +0.04) | not certain |
| 1064324 | 5 | low | Plain average | 426 | 426 | 80 | 1.71 | 66% | -0.12 (-0.26 to +0.01) | not certain |
| 1064324 | 5 | low | Best single source | 426 | 426 | 80 | 2.03 | 60% | -0.44 (-0.67 to -0.22) | ours closer |
| 1068134 | 1 | high | Our forecast | 487 | 487 | 80 | 1.07 | 88% |  |  |
| 1068134 | 1 | high | NBM | 487 | 487 | 80 | 1.19 | 86% | -0.12 (-0.22 to -0.01) | ours closer |
| 1068134 | 1 | high | NBM 12Z | 487 | 487 | 80 | 1.26 | 85% | -0.19 (-0.28 to -0.09) | ours closer |
| 1068134 | 1 | high | Plain average | 487 | 487 | 80 | 1.45 | 71% | -0.38 (-0.53 to -0.24) | ours closer |
| 1068134 | 1 | high | Best single source | 487 | 487 | 80 | 1.31 | 80% | -0.24 (-0.36 to -0.12) | ours closer |
| 1068134 | 1 | low | Our forecast | 434 | 434 | 80 | 1.14 | 84% |  |  |
| 1068134 | 1 | low | NBM | 434 | 434 | 80 | 1.31 | 80% | -0.17 (-0.26 to -0.07) | ours closer |
| 1068134 | 1 | low | NBM 12Z | 434 | 434 | 80 | 1.34 | 80% | -0.20 (-0.29 to -0.11) | ours closer |
| 1068134 | 1 | low | Plain average | 434 | 434 | 80 | 1.42 | 76% | -0.28 (-0.42 to -0.16) | ours closer |
| 1068134 | 1 | low | Best single source | 434 | 434 | 80 | 1.35 | 80% | -0.21 (-0.32 to -0.10) | ours closer |
| 1068134 | 2 | high | Our forecast | 488 | 488 | 80 | 1.15 | 84% |  |  |
| 1068134 | 2 | high | NBM | 488 | 488 | 80 | 1.34 | 82% | -0.18 (-0.28 to -0.09) | ours closer |
| 1068134 | 2 | high | NBM 12Z | 488 | 488 | 80 | 1.37 | 80% | -0.22 (-0.31 to -0.13) | ours closer |
| 1068134 | 2 | high | Plain average | 488 | 488 | 80 | 1.42 | 73% | -0.27 (-0.40 to -0.14) | ours closer |
| 1068134 | 2 | high | Best single source | 488 | 488 | 80 | 1.48 | 73% | -0.33 (-0.43 to -0.23) | ours closer |
| 1068134 | 2 | low | Our forecast | 435 | 435 | 80 | 1.20 | 83% |  |  |
| 1068134 | 2 | low | NBM | 435 | 435 | 80 | 1.36 | 78% | -0.16 (-0.25 to -0.07) | ours closer |
| 1068134 | 2 | low | NBM 12Z | 435 | 435 | 80 | 1.35 | 78% | -0.16 (-0.25 to -0.07) | ours closer |
| 1068134 | 2 | low | Plain average | 435 | 435 | 80 | 1.55 | 71% | -0.36 (-0.53 to -0.20) | ours closer |
| 1068134 | 2 | low | Best single source | 435 | 435 | 80 | 1.33 | 78% | -0.14 (-0.25 to -0.03) | ours closer |
| 1068134 | 3 | high | Our forecast | 489 | 489 | 80 | 1.27 | 80% |  |  |
| 1068134 | 3 | high | NBM | 489 | 489 | 80 | 1.44 | 78% | -0.18 (-0.27 to -0.09) | ours closer |
| 1068134 | 3 | high | NBM 12Z | 489 | 489 | 80 | 1.50 | 73% | -0.24 (-0.34 to -0.14) | ours closer |
| 1068134 | 3 | high | Plain average | 489 | 489 | 80 | 1.51 | 71% | -0.24 (-0.38 to -0.12) | ours closer |
| 1068134 | 3 | high | Best single source | 489 | 489 | 80 | 1.61 | 71% | -0.34 (-0.50 to -0.18) | ours closer |
| 1068134 | 3 | low | Our forecast | 436 | 436 | 80 | 1.25 | 82% |  |  |
| 1068134 | 3 | low | NBM | 436 | 436 | 80 | 1.42 | 75% | -0.17 (-0.26 to -0.07) | ours closer |
| 1068134 | 3 | low | NBM 12Z | 436 | 436 | 80 | 1.47 | 74% | -0.21 (-0.32 to -0.11) | ours closer |
| 1068134 | 3 | low | Plain average | 436 | 436 | 80 | 1.57 | 73% | -0.32 (-0.47 to -0.17) | ours closer |
| 1068134 | 3 | low | Best single source | 436 | 436 | 80 | 1.50 | 74% | -0.25 (-0.38 to -0.12) | ours closer |
| 1068134 | 5 | high | Our forecast | 491 | 491 | 80 | 1.61 | 69% |  |  |
| 1068134 | 5 | high | NBM | 491 | 491 | 80 | 1.75 | 67% | -0.14 (-0.25 to -0.02) | ours closer |
| 1068134 | 5 | high | NBM 12Z | 491 | 491 | 80 | 1.90 | 63% | -0.29 (-0.42 to -0.17) | ours closer |
| 1068134 | 5 | high | Plain average | 491 | 491 | 80 | 1.81 | 64% | -0.20 (-0.34 to -0.05) | ours closer |
| 1068134 | 5 | high | Best single source | 491 | 491 | 80 | 2.06 | 61% | -0.45 (-0.58 to -0.31) | ours closer |
| 1068134 | 5 | low | Our forecast | 437 | 437 | 80 | 1.54 | 71% |  |  |
| 1068134 | 5 | low | NBM | 437 | 437 | 80 | 1.52 | 73% | +0.02 (-0.09 to +0.13) | not certain |
| 1068134 | 5 | low | NBM 12Z | 437 | 437 | 80 | 1.56 | 70% | -0.02 (-0.13 to +0.09) | not certain |
| 1068134 | 5 | low | Plain average | 437 | 437 | 80 | 2.06 | 62% | -0.52 (-0.76 to -0.30) | ours closer |
| 1068134 | 5 | low | Best single source | 437 | 437 | 80 | 1.71 | 69% | -0.17 (-0.32 to -0.03) | ours closer |
| 1098941 | 1 | high | Our forecast | 461 | 461 | 80 | 1.01 | 87% |  |  |
| 1098941 | 1 | high | NBM | 461 | 461 | 80 | 1.21 | 83% | -0.20 (-0.28 to -0.12) | ours closer |
| 1098941 | 1 | high | NBM 12Z | 461 | 461 | 80 | 1.26 | 80% | -0.25 (-0.33 to -0.16) | ours closer |
| 1098941 | 1 | high | Plain average | 461 | 461 | 80 | 1.02 | 89% | -0.00 (-0.04 to +0.04) | not certain |
| 1098941 | 1 | high | Best single source | 461 | 461 | 80 | 1.28 | 83% | -0.26 (-0.36 to -0.17) | ours closer |
| 1098941 | 1 | low | Our forecast | 391 | 391 | 80 | 1.13 | 85% |  |  |
| 1098941 | 1 | low | NBM | 391 | 391 | 80 | 1.29 | 79% | -0.16 (-0.25 to -0.07) | ours closer |
| 1098941 | 1 | low | NBM 12Z | 391 | 391 | 80 | 1.32 | 79% | -0.19 (-0.28 to -0.09) | ours closer |
| 1098941 | 1 | low | Plain average | 391 | 391 | 80 | 1.25 | 79% | -0.12 (-0.20 to -0.05) | ours closer |
| 1098941 | 1 | low | Best single source | 391 | 391 | 80 | 1.33 | 79% | -0.20 (-0.31 to -0.10) | ours closer |
| 1098941 | 2 | high | Our forecast | 462 | 462 | 80 | 1.14 | 85% |  |  |
| 1098941 | 2 | high | NBM | 462 | 462 | 80 | 1.35 | 78% | -0.20 (-0.29 to -0.12) | ours closer |
| 1098941 | 2 | high | NBM 12Z | 462 | 462 | 80 | 1.40 | 76% | -0.26 (-0.35 to -0.16) | ours closer |
| 1098941 | 2 | high | Plain average | 462 | 462 | 80 | 1.10 | 85% | +0.04 (-0.01 to +0.08) | not certain |
| 1098941 | 2 | high | Best single source | 462 | 462 | 80 | 1.37 | 79% | -0.23 (-0.32 to -0.13) | ours closer |
| 1098941 | 2 | low | Our forecast | 392 | 392 | 80 | 1.26 | 82% |  |  |
| 1098941 | 2 | low | NBM | 392 | 392 | 80 | 1.40 | 74% | -0.14 (-0.24 to -0.04) | ours closer |
| 1098941 | 2 | low | NBM 12Z | 392 | 392 | 80 | 1.44 | 72% | -0.17 (-0.28 to -0.07) | ours closer |
| 1098941 | 2 | low | Plain average | 392 | 392 | 80 | 1.37 | 77% | -0.10 (-0.20 to -0.01) | ours closer |
| 1098941 | 2 | low | Best single source | 392 | 392 | 80 | 1.39 | 78% | -0.13 (-0.23 to -0.03) | ours closer |
| 1098941 | 3 | high | Our forecast | 463 | 463 | 80 | 1.29 | 81% |  |  |
| 1098941 | 3 | high | NBM | 463 | 463 | 80 | 1.48 | 73% | -0.19 (-0.28 to -0.09) | ours closer |
| 1098941 | 3 | high | NBM 12Z | 463 | 463 | 80 | 1.54 | 72% | -0.25 (-0.37 to -0.15) | ours closer |
| 1098941 | 3 | high | Plain average | 463 | 463 | 80 | 1.27 | 79% | +0.02 (-0.03 to +0.08) | not certain |
| 1098941 | 3 | high | Best single source | 463 | 463 | 80 | 1.53 | 74% | -0.24 (-0.37 to -0.13) | ours closer |
| 1098941 | 3 | low | Our forecast | 393 | 393 | 80 | 1.47 | 75% |  |  |
| 1098941 | 3 | low | NBM | 393 | 393 | 80 | 1.54 | 69% | -0.07 (-0.18 to +0.04) | not certain |
| 1098941 | 3 | low | NBM 12Z | 393 | 393 | 80 | 1.60 | 67% | -0.12 (-0.24 to -0.01) | ours closer |
| 1098941 | 3 | low | Plain average | 393 | 393 | 80 | 1.61 | 72% | -0.14 (-0.25 to -0.03) | ours closer |
| 1098941 | 3 | low | Best single source | 393 | 393 | 80 | 1.56 | 76% | -0.08 (-0.21 to +0.04) | not certain |
| 1098941 | 5 | high | Our forecast | 465 | 465 | 80 | 1.86 | 65% |  |  |
| 1098941 | 5 | high | NBM | 465 | 465 | 80 | 1.95 | 61% | -0.10 (-0.24 to +0.03) | not certain |
| 1098941 | 5 | high | NBM 12Z | 465 | 465 | 80 | 2.12 | 58% | -0.26 (-0.43 to -0.09) | ours closer |
| 1098941 | 5 | high | Plain average | 465 | 465 | 80 | 1.81 | 66% | +0.05 (-0.04 to +0.14) | not certain |
| 1098941 | 5 | high | Best single source | 465 | 465 | 80 | 2.10 | 60% | -0.25 (-0.41 to -0.08) | ours closer |
| 1098941 | 5 | low | Our forecast | 395 | 395 | 80 | 2.08 | 57% |  |  |
| 1098941 | 5 | low | NBM | 395 | 395 | 80 | 1.97 | 58% | +0.11 (-0.05 to +0.28) | not certain |
| 1098941 | 5 | low | NBM 12Z | 395 | 395 | 80 | 2.03 | 58% | +0.05 (-0.11 to +0.22) | not certain |
| 1098941 | 5 | low | Plain average | 395 | 395 | 80 | 2.10 | 60% | -0.02 (-0.18 to +0.14) | not certain |
| 1098941 | 5 | low | Best single source | 395 | 395 | 80 | 2.20 | 58% | -0.12 (-0.28 to +0.04) | not certain |
| 1100031 | 1 | high | Our forecast | 518 | 518 | 80 | 0.83 | 94% |  |  |
| 1100031 | 1 | high | NBM | 518 | 518 | 80 | 1.04 | 90% | -0.21 (-0.26 to -0.16) | ours closer |
| 1100031 | 1 | high | NBM 12Z | 518 | 518 | 80 | 1.10 | 88% | -0.26 (-0.32 to -0.21) | ours closer |
| 1100031 | 1 | high | Plain average | 518 | 518 | 80 | 1.11 | 88% | -0.28 (-0.34 to -0.22) | ours closer |
| 1100031 | 1 | high | Best single source | 518 | 518 | 80 | 1.06 | 86% | -0.23 (-0.30 to -0.15) | ours closer |
| 1100031 | 1 | low | Our forecast | 430 | 430 | 80 | 0.82 | 94% |  |  |
| 1100031 | 1 | low | NBM | 430 | 430 | 80 | 1.12 | 83% | -0.30 (-0.39 to -0.21) | ours closer |
| 1100031 | 1 | low | NBM 12Z | 430 | 430 | 80 | 1.15 | 83% | -0.33 (-0.42 to -0.24) | ours closer |
| 1100031 | 1 | low | Plain average | 430 | 430 | 80 | 0.84 | 93% | -0.02 (-0.07 to +0.03) | not certain |
| 1100031 | 1 | low | Best single source | 430 | 430 | 80 | 1.04 | 89% | -0.22 (-0.29 to -0.14) | ours closer |
| 1100031 | 2 | high | Our forecast | 519 | 519 | 80 | 0.97 | 91% |  |  |
| 1100031 | 2 | high | NBM | 519 | 519 | 80 | 1.14 | 86% | -0.17 (-0.23 to -0.11) | ours closer |
| 1100031 | 2 | high | NBM 12Z | 519 | 519 | 80 | 1.19 | 83% | -0.22 (-0.28 to -0.16) | ours closer |
| 1100031 | 2 | high | Plain average | 519 | 519 | 80 | 1.23 | 84% | -0.26 (-0.34 to -0.19) | ours closer |
| 1100031 | 2 | high | Best single source | 519 | 519 | 80 | 1.27 | 82% | -0.30 (-0.38 to -0.21) | ours closer |
| 1100031 | 2 | low | Our forecast | 431 | 431 | 80 | 0.92 | 91% |  |  |
| 1100031 | 2 | low | NBM | 431 | 431 | 80 | 1.17 | 82% | -0.25 (-0.34 to -0.16) | ours closer |
| 1100031 | 2 | low | NBM 12Z | 431 | 431 | 80 | 1.20 | 82% | -0.28 (-0.37 to -0.19) | ours closer |
| 1100031 | 2 | low | Plain average | 431 | 431 | 80 | 0.94 | 90% | -0.02 (-0.07 to +0.03) | not certain |
| 1100031 | 2 | low | Best single source | 431 | 431 | 80 | 1.11 | 84% | -0.20 (-0.28 to -0.11) | ours closer |
| 1100031 | 3 | high | Our forecast | 520 | 520 | 80 | 1.06 | 89% |  |  |
| 1100031 | 3 | high | NBM | 520 | 520 | 80 | 1.23 | 80% | -0.17 (-0.24 to -0.10) | ours closer |
| 1100031 | 3 | high | NBM 12Z | 520 | 520 | 80 | 1.27 | 79% | -0.21 (-0.29 to -0.13) | ours closer |
| 1100031 | 3 | high | Plain average | 520 | 520 | 80 | 1.25 | 81% | -0.19 (-0.27 to -0.12) | ours closer |
| 1100031 | 3 | high | Best single source | 520 | 520 | 80 | 1.33 | 78% | -0.27 (-0.36 to -0.18) | ours closer |
| 1100031 | 3 | low | Our forecast | 432 | 432 | 80 | 1.02 | 88% |  |  |
| 1100031 | 3 | low | NBM | 432 | 432 | 80 | 1.26 | 80% | -0.24 (-0.32 to -0.15) | ours closer |
| 1100031 | 3 | low | NBM 12Z | 432 | 432 | 80 | 1.30 | 79% | -0.28 (-0.37 to -0.20) | ours closer |
| 1100031 | 3 | low | Plain average | 432 | 432 | 80 | 1.01 | 87% | +0.00 (-0.05 to +0.06) | not certain |
| 1100031 | 3 | low | Best single source | 432 | 432 | 80 | 1.25 | 81% | -0.23 (-0.31 to -0.15) | ours closer |
| 1100031 | 5 | high | Our forecast | 522 | 522 | 80 | 1.38 | 78% |  |  |
| 1100031 | 5 | high | NBM | 522 | 522 | 80 | 1.55 | 70% | -0.17 (-0.26 to -0.08) | ours closer |
| 1100031 | 5 | high | NBM 12Z | 522 | 522 | 80 | 1.64 | 70% | -0.26 (-0.36 to -0.16) | ours closer |
| 1100031 | 5 | high | Plain average | 522 | 522 | 80 | 1.58 | 70% | -0.20 (-0.28 to -0.11) | ours closer |
| 1100031 | 5 | high | Best single source | 522 | 522 | 80 | 1.76 | 68% | -0.38 (-0.49 to -0.27) | ours closer |
| 1100031 | 5 | low | Our forecast | 434 | 434 | 80 | 1.36 | 75% |  |  |
| 1100031 | 5 | low | NBM | 434 | 434 | 80 | 1.50 | 72% | -0.14 (-0.24 to -0.05) | ours closer |
| 1100031 | 5 | low | NBM 12Z | 434 | 434 | 80 | 1.52 | 71% | -0.16 (-0.26 to -0.07) | ours closer |
| 1100031 | 5 | low | Plain average | 434 | 434 | 80 | 1.34 | 75% | +0.02 (-0.07 to +0.10) | not certain |
| 1100031 | 5 | low | Best single source | 434 | 434 | 80 | 1.57 | 70% | -0.21 (-0.36 to -0.07) | ours closer |
| 1108395 | 1 | high | Our forecast | 500 | 500 | 80 | 0.82 | 94% |  |  |
| 1108395 | 1 | high | NBM | 500 | 500 | 80 | 0.95 | 89% | -0.14 (-0.20 to -0.08) | ours closer |
| 1108395 | 1 | high | NBM 12Z | 500 | 500 | 80 | 1.00 | 88% | -0.18 (-0.24 to -0.11) | ours closer |
| 1108395 | 1 | high | Plain average | 500 | 500 | 80 | 1.14 | 85% | -0.33 (-0.42 to -0.23) | ours closer |
| 1108395 | 1 | high | Best single source | 500 | 500 | 80 | 1.06 | 89% | -0.25 (-0.34 to -0.16) | ours closer |
| 1108395 | 1 | low | Our forecast | 418 | 418 | 80 | 1.08 | 86% |  |  |
| 1108395 | 1 | low | NBM | 418 | 418 | 80 | 1.35 | 76% | -0.26 (-0.35 to -0.18) | ours closer |
| 1108395 | 1 | low | NBM 12Z | 418 | 418 | 80 | 1.37 | 75% | -0.29 (-0.38 to -0.20) | ours closer |
| 1108395 | 1 | low | Plain average | 418 | 418 | 80 | 1.40 | 72% | -0.32 (-0.44 to -0.20) | ours closer |
| 1108395 | 1 | low | Best single source | 418 | 418 | 80 | 1.24 | 81% | -0.16 (-0.26 to -0.07) | ours closer |
| 1108395 | 2 | high | Our forecast | 501 | 501 | 80 | 0.89 | 92% |  |  |
| 1108395 | 2 | high | NBM | 501 | 501 | 80 | 1.03 | 87% | -0.14 (-0.21 to -0.07) | ours closer |
| 1108395 | 2 | high | NBM 12Z | 501 | 501 | 80 | 1.06 | 86% | -0.17 (-0.24 to -0.10) | ours closer |
| 1108395 | 2 | high | Plain average | 501 | 501 | 80 | 1.20 | 82% | -0.30 (-0.41 to -0.20) | ours closer |
| 1108395 | 2 | high | Best single source | 501 | 501 | 80 | 1.26 | 83% | -0.37 (-0.47 to -0.27) | ours closer |
| 1108395 | 2 | low | Our forecast | 419 | 419 | 80 | 1.14 | 85% |  |  |
| 1108395 | 2 | low | NBM | 419 | 419 | 80 | 1.40 | 75% | -0.26 (-0.36 to -0.17) | ours closer |
| 1108395 | 2 | low | NBM 12Z | 419 | 419 | 80 | 1.43 | 74% | -0.30 (-0.39 to -0.20) | ours closer |
| 1108395 | 2 | low | Plain average | 419 | 419 | 80 | 1.61 | 66% | -0.48 (-0.62 to -0.33) | ours closer |
| 1108395 | 2 | low | Best single source | 419 | 419 | 80 | 1.26 | 79% | -0.13 (-0.23 to -0.03) | ours closer |
| 1108395 | 3 | high | Our forecast | 502 | 502 | 80 | 0.95 | 90% |  |  |
| 1108395 | 3 | high | NBM | 502 | 502 | 80 | 1.09 | 86% | -0.13 (-0.20 to -0.06) | ours closer |
| 1108395 | 3 | high | NBM 12Z | 502 | 502 | 80 | 1.12 | 86% | -0.16 (-0.24 to -0.09) | ours closer |
| 1108395 | 3 | high | Plain average | 502 | 502 | 80 | 1.21 | 81% | -0.26 (-0.36 to -0.16) | ours closer |
| 1108395 | 3 | high | Best single source | 502 | 502 | 80 | 1.36 | 80% | -0.41 (-0.51 to -0.31) | ours closer |
| 1108395 | 3 | low | Our forecast | 420 | 420 | 80 | 1.27 | 82% |  |  |
| 1108395 | 3 | low | NBM | 420 | 420 | 80 | 1.45 | 72% | -0.18 (-0.28 to -0.09) | ours closer |
| 1108395 | 3 | low | NBM 12Z | 420 | 420 | 80 | 1.46 | 73% | -0.19 (-0.29 to -0.10) | ours closer |
| 1108395 | 3 | low | Plain average | 420 | 420 | 80 | 1.72 | 64% | -0.45 (-0.61 to -0.30) | ours closer |
| 1108395 | 3 | low | Best single source | 420 | 420 | 80 | 1.52 | 71% | -0.25 (-0.38 to -0.13) | ours closer |
| 1108395 | 5 | high | Our forecast | 503 | 503 | 80 | 1.13 | 83% |  |  |
| 1108395 | 5 | high | NBM | 503 | 503 | 80 | 1.23 | 82% | -0.10 (-0.18 to -0.01) | ours closer |
| 1108395 | 5 | high | NBM 12Z | 503 | 503 | 80 | 1.28 | 81% | -0.15 (-0.23 to -0.06) | ours closer |
| 1108395 | 5 | high | Plain average | 503 | 503 | 80 | 1.32 | 80% | -0.19 (-0.29 to -0.08) | ours closer |
| 1108395 | 5 | high | Best single source | 503 | 503 | 80 | 1.65 | 68% | -0.52 (-0.64 to -0.40) | ours closer |
| 1108395 | 5 | low | Our forecast | 421 | 421 | 80 | 1.54 | 70% |  |  |
| 1108395 | 5 | low | NBM | 421 | 421 | 80 | 1.64 | 69% | -0.10 (-0.21 to +0.00) | not certain |
| 1108395 | 5 | low | NBM 12Z | 421 | 421 | 80 | 1.66 | 68% | -0.12 (-0.23 to -0.02) | ours closer |
| 1108395 | 5 | low | Plain average | 421 | 421 | 80 | 1.86 | 63% | -0.32 (-0.47 to -0.18) | ours closer |
| 1108395 | 5 | low | Best single source | 421 | 421 | 80 | 1.81 | 61% | -0.27 (-0.42 to -0.12) | ours closer |
| 1126146 | 1 | high | Our forecast | 522 | 522 | 80 | 1.30 | 79% |  |  |
| 1126146 | 1 | high | NBM | 522 | 522 | 80 | 1.33 | 79% | -0.03 (-0.12 to +0.07) | not certain |
| 1126146 | 1 | high | NBM 12Z | 522 | 522 | 80 | 1.34 | 78% | -0.04 (-0.14 to +0.07) | not certain |
| 1126146 | 1 | high | Plain average | 522 | 522 | 80 | 1.55 | 71% | -0.24 (-0.34 to -0.15) | ours closer |
| 1126146 | 1 | high | Best single source | 522 | 522 | 80 | 1.48 | 75% | -0.18 (-0.33 to -0.04) | ours closer |
| 1126146 | 1 | low | Our forecast | 441 | 441 | 80 | 2.03 | 57% |  |  |
| 1126146 | 1 | low | NBM | 441 | 441 | 80 | 2.24 | 50% | -0.21 (-0.37 to -0.06) | ours closer |
| 1126146 | 1 | low | NBM 12Z | 441 | 441 | 80 | 2.27 | 50% | -0.23 (-0.39 to -0.08) | ours closer |
| 1126146 | 1 | low | Plain average | 441 | 441 | 80 | 3.20 | 37% | -1.17 (-1.51 to -0.82) | ours closer |
| 1126146 | 1 | low | Best single source | 441 | 441 | 80 | 2.62 | 45% | -0.59 (-0.80 to -0.39) | ours closer |
| 1126146 | 2 | high | Our forecast | 523 | 523 | 80 | 1.44 | 75% |  |  |
| 1126146 | 2 | high | NBM | 523 | 523 | 80 | 1.36 | 78% | +0.09 (-0.01 to +0.19) | not certain |
| 1126146 | 2 | high | NBM 12Z | 523 | 523 | 80 | 1.45 | 73% | -0.01 (-0.11 to +0.09) | not certain |
| 1126146 | 2 | high | Plain average | 523 | 523 | 80 | 1.67 | 65% | -0.23 (-0.35 to -0.11) | ours closer |
| 1126146 | 2 | high | Best single source | 523 | 523 | 80 | 1.58 | 72% | -0.13 (-0.26 to -0.01) | ours closer |
| 1126146 | 2 | low | Our forecast | 442 | 442 | 80 | 2.08 | 53% |  |  |
| 1126146 | 2 | low | NBM | 442 | 442 | 80 | 2.31 | 48% | -0.23 (-0.39 to -0.06) | ours closer |
| 1126146 | 2 | low | NBM 12Z | 442 | 442 | 80 | 2.30 | 49% | -0.22 (-0.38 to -0.06) | ours closer |
| 1126146 | 2 | low | Plain average | 442 | 442 | 80 | 3.09 | 36% | -1.01 (-1.35 to -0.69) | ours closer |
| 1126146 | 2 | low | Best single source | 442 | 442 | 80 | 2.49 | 49% | -0.41 (-0.63 to -0.20) | ours closer |
| 1126146 | 3 | high | Our forecast | 524 | 524 | 80 | 1.49 | 74% |  |  |
| 1126146 | 3 | high | NBM | 524 | 524 | 80 | 1.49 | 71% | +0.00 (-0.11 to +0.11) | not certain |
| 1126146 | 3 | high | NBM 12Z | 524 | 524 | 80 | 1.53 | 70% | -0.04 (-0.15 to +0.07) | not certain |
| 1126146 | 3 | high | Plain average | 524 | 524 | 80 | 1.74 | 63% | -0.24 (-0.36 to -0.13) | ours closer |
| 1126146 | 3 | high | Best single source | 524 | 524 | 80 | 1.70 | 66% | -0.21 (-0.37 to -0.05) | ours closer |
| 1126146 | 3 | low | Our forecast | 443 | 443 | 80 | 2.16 | 52% |  |  |
| 1126146 | 3 | low | NBM | 443 | 443 | 80 | 2.31 | 50% | -0.15 (-0.31 to +0.01) | not certain |
| 1126146 | 3 | low | NBM 12Z | 443 | 443 | 80 | 2.33 | 49% | -0.17 (-0.33 to -0.01) | ours closer |
| 1126146 | 3 | low | Plain average | 443 | 443 | 80 | 3.11 | 37% | -0.95 (-1.30 to -0.61) | ours closer |
| 1126146 | 3 | low | Best single source | 443 | 443 | 80 | 2.66 | 44% | -0.50 (-0.70 to -0.31) | ours closer |
| 1126146 | 5 | high | Our forecast | 526 | 526 | 80 | 1.82 | 64% |  |  |
| 1126146 | 5 | high | NBM | 526 | 526 | 80 | 1.78 | 65% | +0.04 (-0.09 to +0.19) | not certain |
| 1126146 | 5 | high | NBM 12Z | 526 | 526 | 80 | 1.87 | 61% | -0.06 (-0.20 to +0.10) | not certain |
| 1126146 | 5 | high | Plain average | 526 | 526 | 80 | 2.00 | 57% | -0.19 (-0.31 to -0.06) | ours closer |
| 1126146 | 5 | high | Best single source | 526 | 526 | 80 | 2.03 | 58% | -0.22 (-0.40 to -0.03) | ours closer |
| 1126146 | 5 | low | Our forecast | 445 | 445 | 80 | 2.43 | 46% |  |  |
| 1126146 | 5 | low | NBM | 445 | 445 | 80 | 2.52 | 48% | -0.09 (-0.27 to +0.08) | not certain |
| 1126146 | 5 | low | NBM 12Z | 445 | 445 | 80 | 2.57 | 46% | -0.14 (-0.31 to +0.03) | not certain |
| 1126146 | 5 | low | Plain average | 445 | 445 | 80 | 3.08 | 38% | -0.65 (-0.93 to -0.38) | ours closer |
| 1126146 | 5 | low | Best single source | 445 | 445 | 80 | 2.97 | 43% | -0.54 (-0.77 to -0.33) | ours closer |
| 1152105 | 1 | high | Our forecast | 500 | 500 | 80 | 1.16 | 84% |  |  |
| 1152105 | 1 | high | NBM | 500 | 500 | 80 | 1.44 | 74% | -0.28 (-0.39 to -0.18) | ours closer |
| 1152105 | 1 | high | NBM 12Z | 500 | 500 | 80 | 1.47 | 72% | -0.31 (-0.42 to -0.20) | ours closer |
| 1152105 | 1 | high | Plain average | 500 | 500 | 80 | 1.41 | 80% | -0.25 (-0.35 to -0.15) | ours closer |
| 1152105 | 1 | high | Best single source | 500 | 500 | 80 | 1.40 | 78% | -0.24 (-0.36 to -0.12) | ours closer |
| 1152105 | 1 | low | Our forecast | 426 | 426 | 80 | 1.53 | 73% |  |  |
| 1152105 | 1 | low | NBM | 426 | 426 | 80 | 1.79 | 62% | -0.26 (-0.39 to -0.13) | ours closer |
| 1152105 | 1 | low | NBM 12Z | 426 | 426 | 80 | 1.85 | 59% | -0.32 (-0.45 to -0.18) | ours closer |
| 1152105 | 1 | low | Plain average | 426 | 426 | 80 | 1.88 | 61% | -0.34 (-0.54 to -0.16) | ours closer |
| 1152105 | 1 | low | Best single source | 426 | 426 | 80 | 1.78 | 65% | -0.25 (-0.42 to -0.08) | ours closer |
| 1152105 | 2 | high | Our forecast | 501 | 501 | 80 | 1.26 | 82% |  |  |
| 1152105 | 2 | high | NBM | 501 | 501 | 80 | 1.51 | 72% | -0.25 (-0.34 to -0.15) | ours closer |
| 1152105 | 2 | high | NBM 12Z | 501 | 501 | 80 | 1.57 | 69% | -0.30 (-0.40 to -0.20) | ours closer |
| 1152105 | 2 | high | Plain average | 501 | 501 | 80 | 1.46 | 76% | -0.20 (-0.28 to -0.11) | ours closer |
| 1152105 | 2 | high | Best single source | 501 | 501 | 80 | 1.78 | 67% | -0.51 (-0.67 to -0.37) | ours closer |
| 1152105 | 2 | low | Our forecast | 427 | 427 | 80 | 1.54 | 73% |  |  |
| 1152105 | 2 | low | NBM | 427 | 427 | 80 | 1.90 | 59% | -0.36 (-0.49 to -0.23) | ours closer |
| 1152105 | 2 | low | NBM 12Z | 427 | 427 | 80 | 1.93 | 59% | -0.38 (-0.52 to -0.25) | ours closer |
| 1152105 | 2 | low | Plain average | 427 | 427 | 80 | 1.72 | 67% | -0.17 (-0.33 to -0.03) | ours closer |
| 1152105 | 2 | low | Best single source | 427 | 427 | 80 | 1.86 | 63% | -0.32 (-0.45 to -0.18) | ours closer |
| 1152105 | 3 | high | Our forecast | 502 | 502 | 80 | 1.39 | 78% |  |  |
| 1152105 | 3 | high | NBM | 502 | 502 | 80 | 1.60 | 69% | -0.21 (-0.32 to -0.10) | ours closer |
| 1152105 | 3 | high | NBM 12Z | 502 | 502 | 80 | 1.64 | 66% | -0.26 (-0.37 to -0.14) | ours closer |
| 1152105 | 3 | high | Plain average | 502 | 502 | 80 | 1.59 | 70% | -0.20 (-0.29 to -0.11) | ours closer |
| 1152105 | 3 | high | Best single source | 502 | 502 | 80 | 1.97 | 62% | -0.58 (-0.76 to -0.42) | ours closer |
| 1152105 | 3 | low | Our forecast | 428 | 428 | 80 | 1.58 | 70% |  |  |
| 1152105 | 3 | low | NBM | 428 | 428 | 80 | 1.97 | 58% | -0.38 (-0.53 to -0.25) | ours closer |
| 1152105 | 3 | low | NBM 12Z | 428 | 428 | 80 | 1.98 | 56% | -0.39 (-0.53 to -0.26) | ours closer |
| 1152105 | 3 | low | Plain average | 428 | 428 | 80 | 1.80 | 64% | -0.22 (-0.38 to -0.07) | ours closer |
| 1152105 | 3 | low | Best single source | 428 | 428 | 80 | 1.90 | 63% | -0.32 (-0.45 to -0.18) | ours closer |
| 1152105 | 5 | high | Our forecast | 504 | 504 | 80 | 1.77 | 65% |  |  |
| 1152105 | 5 | high | NBM | 504 | 504 | 80 | 1.99 | 56% | -0.22 (-0.34 to -0.10) | ours closer |
| 1152105 | 5 | high | NBM 12Z | 504 | 504 | 80 | 2.11 | 54% | -0.34 (-0.47 to -0.22) | ours closer |
| 1152105 | 5 | high | Plain average | 504 | 504 | 80 | 2.01 | 56% | -0.24 (-0.36 to -0.12) | ours closer |
| 1152105 | 5 | high | Best single source | 504 | 504 | 80 | 2.39 | 51% | -0.63 (-0.81 to -0.45) | ours closer |
| 1152105 | 5 | low | Our forecast | 430 | 430 | 80 | 1.84 | 63% |  |  |
| 1152105 | 5 | low | NBM | 430 | 430 | 80 | 2.18 | 53% | -0.34 (-0.49 to -0.19) | ours closer |
| 1152105 | 5 | low | NBM 12Z | 430 | 430 | 80 | 2.18 | 53% | -0.34 (-0.48 to -0.19) | ours closer |
| 1152105 | 5 | low | Plain average | 430 | 430 | 80 | 2.05 | 59% | -0.21 (-0.39 to -0.04) | ours closer |
| 1152105 | 5 | low | Best single source | 430 | 430 | 80 | 2.49 | 49% | -0.65 (-0.85 to -0.45) | ours closer |
| 1163781 | 1 | high | Our forecast | 516 | 516 | 80 | 1.46 | 75% |  |  |
| 1163781 | 1 | high | NBM | 516 | 516 | 80 | 1.64 | 70% | -0.18 (-0.28 to -0.08) | ours closer |
| 1163781 | 1 | high | NBM 12Z | 516 | 516 | 80 | 1.67 | 68% | -0.21 (-0.31 to -0.11) | ours closer |
| 1163781 | 1 | high | Plain average | 516 | 516 | 80 | 2.05 | 53% | -0.59 (-0.74 to -0.43) | ours closer |
| 1163781 | 1 | high | Best single source | 516 | 516 | 80 | 1.72 | 67% | -0.27 (-0.44 to -0.11) | ours closer |
| 1163781 | 1 | low | Our forecast | 452 | 452 | 80 | 1.66 | 64% |  |  |
| 1163781 | 1 | low | NBM | 452 | 452 | 80 | 1.81 | 60% | -0.15 (-0.27 to -0.04) | ours closer |
| 1163781 | 1 | low | NBM 12Z | 452 | 452 | 80 | 1.83 | 61% | -0.17 (-0.28 to -0.05) | ours closer |
| 1163781 | 1 | low | Plain average | 452 | 452 | 80 | 2.04 | 55% | -0.39 (-0.55 to -0.22) | ours closer |
| 1163781 | 1 | low | Best single source | 452 | 452 | 80 | 1.89 | 59% | -0.23 (-0.38 to -0.09) | ours closer |
| 1163781 | 2 | high | Our forecast | 517 | 517 | 80 | 1.52 | 72% |  |  |
| 1163781 | 2 | high | NBM | 517 | 517 | 80 | 1.72 | 67% | -0.20 (-0.30 to -0.11) | ours closer |
| 1163781 | 2 | high | NBM 12Z | 517 | 517 | 80 | 1.78 | 64% | -0.26 (-0.36 to -0.16) | ours closer |
| 1163781 | 2 | high | Plain average | 517 | 517 | 80 | 2.06 | 53% | -0.53 (-0.68 to -0.39) | ours closer |
| 1163781 | 2 | high | Best single source | 517 | 517 | 80 | 1.72 | 70% | -0.20 (-0.32 to -0.07) | ours closer |
| 1163781 | 2 | low | Our forecast | 453 | 453 | 80 | 1.72 | 64% |  |  |
| 1163781 | 2 | low | NBM | 453 | 453 | 80 | 1.87 | 59% | -0.15 (-0.29 to -0.01) | ours closer |
| 1163781 | 2 | low | NBM 12Z | 453 | 453 | 80 | 1.91 | 58% | -0.19 (-0.33 to -0.05) | ours closer |
| 1163781 | 2 | low | Plain average | 453 | 453 | 80 | 1.99 | 55% | -0.27 (-0.44 to -0.11) | ours closer |
| 1163781 | 2 | low | Best single source | 453 | 453 | 80 | 1.99 | 58% | -0.27 (-0.42 to -0.12) | ours closer |
| 1163781 | 3 | high | Our forecast | 518 | 518 | 80 | 1.66 | 68% |  |  |
| 1163781 | 3 | high | NBM | 518 | 518 | 80 | 1.86 | 62% | -0.20 (-0.31 to -0.09) | ours closer |
| 1163781 | 3 | high | NBM 12Z | 518 | 518 | 80 | 1.98 | 58% | -0.32 (-0.43 to -0.21) | ours closer |
| 1163781 | 3 | high | Plain average | 518 | 518 | 80 | 2.14 | 52% | -0.48 (-0.62 to -0.34) | ours closer |
| 1163781 | 3 | high | Best single source | 518 | 518 | 80 | 2.01 | 62% | -0.36 (-0.50 to -0.22) | ours closer |
| 1163781 | 3 | low | Our forecast | 454 | 454 | 80 | 1.85 | 60% |  |  |
| 1163781 | 3 | low | NBM | 454 | 454 | 80 | 1.90 | 59% | -0.05 (-0.19 to +0.08) | not certain |
| 1163781 | 3 | low | NBM 12Z | 454 | 454 | 80 | 1.94 | 59% | -0.09 (-0.22 to +0.05) | not certain |
| 1163781 | 3 | low | Plain average | 454 | 454 | 80 | 2.09 | 54% | -0.23 (-0.40 to -0.06) | ours closer |
| 1163781 | 3 | low | Best single source | 454 | 454 | 80 | 2.30 | 52% | -0.45 (-0.63 to -0.28) | ours closer |
| 1163781 | 5 | high | Our forecast | 520 | 520 | 80 | 2.09 | 58% |  |  |
| 1163781 | 5 | high | NBM | 520 | 520 | 80 | 2.31 | 51% | -0.22 (-0.35 to -0.09) | ours closer |
| 1163781 | 5 | high | NBM 12Z | 520 | 520 | 80 | 2.43 | 50% | -0.34 (-0.48 to -0.19) | ours closer |
| 1163781 | 5 | high | Plain average | 520 | 520 | 80 | 2.47 | 43% | -0.38 (-0.55 to -0.22) | ours closer |
| 1163781 | 5 | high | Best single source | 520 | 520 | 80 | 2.48 | 50% | -0.39 (-0.55 to -0.22) | ours closer |
| 1163781 | 5 | low | Our forecast | 456 | 456 | 80 | 2.16 | 51% |  |  |
| 1163781 | 5 | low | NBM | 456 | 456 | 80 | 2.19 | 52% | -0.03 (-0.16 to +0.10) | not certain |
| 1163781 | 5 | low | NBM 12Z | 456 | 456 | 80 | 2.24 | 52% | -0.08 (-0.21 to +0.05) | not certain |
| 1163781 | 5 | low | Plain average | 456 | 456 | 80 | 2.27 | 52% | -0.11 (-0.26 to +0.04) | not certain |
| 1163781 | 5 | low | Best single source | 456 | 456 | 80 | 2.79 | 44% | -0.63 (-0.81 to -0.45) | ours closer |
| 1183001 | 1 | high | Our forecast | 464 | 464 | 80 | 1.17 | 83% |  |  |
| 1183001 | 1 | high | NBM | 464 | 464 | 80 | 1.60 | 68% | -0.42 (-0.57 to -0.28) | ours closer |
| 1183001 | 1 | high | NBM 12Z | 464 | 464 | 80 | 1.69 | 67% | -0.52 (-0.66 to -0.38) | ours closer |
| 1183001 | 1 | high | Plain average | 464 | 464 | 80 | 1.54 | 70% | -0.37 (-0.49 to -0.25) | ours closer |
| 1183001 | 1 | high | Best single source | 464 | 464 | 80 | 1.46 | 78% | -0.28 (-0.42 to -0.15) | ours closer |
| 1183001 | 1 | low | Our forecast | 424 | 424 | 80 | 1.31 | 78% |  |  |
| 1183001 | 1 | low | NBM | 424 | 424 | 80 | 1.60 | 71% | -0.28 (-0.42 to -0.15) | ours closer |
| 1183001 | 1 | low | NBM 12Z | 424 | 424 | 80 | 1.65 | 70% | -0.33 (-0.48 to -0.19) | ours closer |
| 1183001 | 1 | low | Plain average | 424 | 424 | 80 | 1.53 | 71% | -0.21 (-0.33 to -0.11) | ours closer |
| 1183001 | 1 | low | Best single source | 424 | 424 | 80 | 1.60 | 72% | -0.29 (-0.42 to -0.17) | ours closer |
| 1183001 | 2 | high | Our forecast | 465 | 465 | 80 | 1.32 | 79% |  |  |
| 1183001 | 2 | high | NBM | 465 | 465 | 80 | 1.75 | 68% | -0.44 (-0.58 to -0.30) | ours closer |
| 1183001 | 2 | high | NBM 12Z | 465 | 465 | 80 | 1.76 | 65% | -0.45 (-0.59 to -0.31) | ours closer |
| 1183001 | 2 | high | Plain average | 465 | 465 | 80 | 1.65 | 68% | -0.34 (-0.45 to -0.22) | ours closer |
| 1183001 | 2 | high | Best single source | 465 | 465 | 80 | 1.70 | 70% | -0.38 (-0.53 to -0.24) | ours closer |
| 1183001 | 2 | low | Our forecast | 425 | 425 | 80 | 1.41 | 75% |  |  |
| 1183001 | 2 | low | NBM | 425 | 425 | 80 | 1.76 | 68% | -0.35 (-0.52 to -0.20) | ours closer |
| 1183001 | 2 | low | NBM 12Z | 425 | 425 | 80 | 1.82 | 67% | -0.41 (-0.58 to -0.25) | ours closer |
| 1183001 | 2 | low | Plain average | 425 | 425 | 80 | 1.59 | 70% | -0.18 (-0.29 to -0.08) | ours closer |
| 1183001 | 2 | low | Best single source | 425 | 425 | 80 | 1.65 | 71% | -0.25 (-0.41 to -0.09) | ours closer |
| 1183001 | 3 | high | Our forecast | 466 | 466 | 80 | 1.50 | 73% |  |  |
| 1183001 | 3 | high | NBM | 466 | 466 | 80 | 1.88 | 60% | -0.38 (-0.52 to -0.24) | ours closer |
| 1183001 | 3 | high | NBM 12Z | 466 | 466 | 80 | 1.95 | 60% | -0.45 (-0.61 to -0.29) | ours closer |
| 1183001 | 3 | high | Plain average | 466 | 466 | 80 | 1.74 | 65% | -0.24 (-0.36 to -0.11) | ours closer |
| 1183001 | 3 | high | Best single source | 466 | 466 | 80 | 1.85 | 68% | -0.35 (-0.50 to -0.19) | ours closer |
| 1183001 | 3 | low | Our forecast | 426 | 426 | 80 | 1.60 | 71% |  |  |
| 1183001 | 3 | low | NBM | 426 | 426 | 80 | 1.92 | 63% | -0.32 (-0.48 to -0.16) | ours closer |
| 1183001 | 3 | low | NBM 12Z | 426 | 426 | 80 | 1.98 | 62% | -0.39 (-0.56 to -0.22) | ours closer |
| 1183001 | 3 | low | Plain average | 426 | 426 | 80 | 1.75 | 67% | -0.15 (-0.26 to -0.06) | ours closer |
| 1183001 | 3 | low | Best single source | 426 | 426 | 80 | 1.99 | 65% | -0.39 (-0.64 to -0.18) | ours closer |
| 1183001 | 5 | high | Our forecast | 468 | 468 | 80 | 2.15 | 57% |  |  |
| 1183001 | 5 | high | NBM | 468 | 468 | 80 | 2.42 | 49% | -0.27 (-0.44 to -0.11) | ours closer |
| 1183001 | 5 | high | NBM 12Z | 468 | 468 | 80 | 2.59 | 46% | -0.44 (-0.64 to -0.25) | ours closer |
| 1183001 | 5 | high | Plain average | 468 | 468 | 80 | 2.29 | 50% | -0.14 (-0.27 to -0.01) | ours closer |
| 1183001 | 5 | high | Best single source | 468 | 468 | 80 | 2.69 | 46% | -0.54 (-0.76 to -0.33) | ours closer |
| 1183001 | 5 | low | Our forecast | 428 | 428 | 80 | 2.23 | 56% |  |  |
| 1183001 | 5 | low | NBM | 428 | 428 | 80 | 2.31 | 54% | -0.08 (-0.23 to +0.08) | not certain |
| 1183001 | 5 | low | NBM 12Z | 428 | 428 | 80 | 2.43 | 53% | -0.20 (-0.36 to -0.05) | ours closer |
| 1183001 | 5 | low | Plain average | 428 | 428 | 80 | 2.23 | 55% | +0.00 (-0.16 to +0.16) | not certain |
| 1183001 | 5 | low | Best single source | 428 | 428 | 80 | 2.79 | 54% | -0.56 (-0.90 to -0.25) | ours closer |

## By season

| Season | Day | Value | Forecast | Station days | Days | Weeks | Average miss, °C | Within 2 °C | Ours minus it, °C (95%) | Result |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Autumn (Sep to Nov) | 1 | high | Our forecast | 1295 | 121 | 18 | 1.08 | 87% |  |  |
| Autumn (Sep to Nov) | 1 | high | NBM | 1295 | 121 | 18 | 1.19 | 84% | -0.10 (-0.15 to -0.06) | ours closer |
| Autumn (Sep to Nov) | 1 | high | NBM 12Z | 1295 | 121 | 18 | 1.25 | 82% | -0.16 (-0.21 to -0.11) | ours closer |
| Autumn (Sep to Nov) | 1 | high | Plain average | 1295 | 121 | 18 | 1.18 | 85% | -0.10 (-0.14 to -0.05) | ours closer |
| Autumn (Sep to Nov) | 1 | high | Best single source | 1295 | 121 | 18 | 1.20 | 84% | -0.12 (-0.19 to -0.05) | ours closer |
| Autumn (Sep to Nov) | 1 | low | Our forecast | 1018 | 121 | 18 | 1.30 | 79% |  |  |
| Autumn (Sep to Nov) | 1 | low | NBM | 1018 | 121 | 18 | 1.57 | 69% | -0.26 (-0.33 to -0.18) | ours closer |
| Autumn (Sep to Nov) | 1 | low | NBM 12Z | 1018 | 121 | 18 | 1.57 | 70% | -0.27 (-0.34 to -0.19) | ours closer |
| Autumn (Sep to Nov) | 1 | low | Plain average | 1018 | 121 | 18 | 1.77 | 66% | -0.47 (-0.69 to -0.24) | ours closer |
| Autumn (Sep to Nov) | 1 | low | Best single source | 1018 | 121 | 18 | 1.64 | 71% | -0.34 (-0.43 to -0.24) | ours closer |
| Autumn (Sep to Nov) | 2 | high | Our forecast | 1295 | 121 | 18 | 1.21 | 84% |  |  |
| Autumn (Sep to Nov) | 2 | high | NBM | 1295 | 121 | 18 | 1.27 | 82% | -0.07 (-0.11 to -0.02) | ours closer |
| Autumn (Sep to Nov) | 2 | high | NBM 12Z | 1295 | 121 | 18 | 1.34 | 78% | -0.14 (-0.19 to -0.08) | ours closer |
| Autumn (Sep to Nov) | 2 | high | Plain average | 1295 | 121 | 18 | 1.28 | 81% | -0.07 (-0.13 to -0.01) | ours closer |
| Autumn (Sep to Nov) | 2 | high | Best single source | 1295 | 121 | 18 | 1.36 | 80% | -0.15 (-0.24 to -0.07) | ours closer |
| Autumn (Sep to Nov) | 2 | low | Our forecast | 1018 | 121 | 18 | 1.39 | 76% |  |  |
| Autumn (Sep to Nov) | 2 | low | NBM | 1018 | 121 | 18 | 1.65 | 67% | -0.25 (-0.33 to -0.16) | ours closer |
| Autumn (Sep to Nov) | 2 | low | NBM 12Z | 1018 | 121 | 18 | 1.66 | 66% | -0.27 (-0.34 to -0.18) | ours closer |
| Autumn (Sep to Nov) | 2 | low | Plain average | 1018 | 121 | 18 | 1.86 | 63% | -0.47 (-0.68 to -0.24) | ours closer |
| Autumn (Sep to Nov) | 2 | low | Best single source | 1018 | 121 | 18 | 1.71 | 66% | -0.31 (-0.39 to -0.24) | ours closer |
| Autumn (Sep to Nov) | 3 | high | Our forecast | 1295 | 121 | 18 | 1.33 | 80% |  |  |
| Autumn (Sep to Nov) | 3 | high | NBM | 1295 | 121 | 18 | 1.38 | 78% | -0.05 (-0.13 to +0.04) | not certain |
| Autumn (Sep to Nov) | 3 | high | NBM 12Z | 1295 | 121 | 18 | 1.46 | 75% | -0.13 (-0.23 to -0.02) | ours closer |
| Autumn (Sep to Nov) | 3 | high | Plain average | 1295 | 121 | 18 | 1.38 | 77% | -0.05 (-0.10 to +0.01) | not certain |
| Autumn (Sep to Nov) | 3 | high | Best single source | 1295 | 121 | 18 | 1.46 | 77% | -0.13 (-0.23 to -0.03) | ours closer |
| Autumn (Sep to Nov) | 3 | low | Our forecast | 1018 | 121 | 18 | 1.54 | 71% |  |  |
| Autumn (Sep to Nov) | 3 | low | NBM | 1018 | 121 | 18 | 1.76 | 63% | -0.22 (-0.30 to -0.12) | ours closer |
| Autumn (Sep to Nov) | 3 | low | NBM 12Z | 1018 | 121 | 18 | 1.80 | 62% | -0.25 (-0.34 to -0.16) | ours closer |
| Autumn (Sep to Nov) | 3 | low | Plain average | 1018 | 121 | 18 | 2.01 | 59% | -0.46 (-0.70 to -0.22) | ours closer |
| Autumn (Sep to Nov) | 3 | low | Best single source | 1018 | 121 | 18 | 1.89 | 64% | -0.35 (-0.44 to -0.24) | ours closer |
| Autumn (Sep to Nov) | 5 | high | Our forecast | 1295 | 121 | 18 | 1.64 | 70% |  |  |
| Autumn (Sep to Nov) | 5 | high | NBM | 1295 | 121 | 18 | 1.63 | 71% | +0.01 (-0.10 to +0.14) | not certain |
| Autumn (Sep to Nov) | 5 | high | NBM 12Z | 1295 | 121 | 18 | 1.72 | 68% | -0.08 (-0.20 to +0.06) | not certain |
| Autumn (Sep to Nov) | 5 | high | Plain average | 1295 | 121 | 18 | 1.68 | 69% | -0.04 (-0.14 to +0.06) | not certain |
| Autumn (Sep to Nov) | 5 | high | Best single source | 1295 | 121 | 18 | 1.85 | 66% | -0.20 (-0.31 to -0.08) | ours closer |
| Autumn (Sep to Nov) | 5 | low | Our forecast | 1018 | 121 | 18 | 1.96 | 59% |  |  |
| Autumn (Sep to Nov) | 5 | low | NBM | 1018 | 121 | 18 | 2.03 | 56% | -0.07 (-0.23 to +0.11) | not certain |
| Autumn (Sep to Nov) | 5 | low | NBM 12Z | 1018 | 121 | 18 | 2.06 | 54% | -0.10 (-0.26 to +0.07) | not certain |
| Autumn (Sep to Nov) | 5 | low | Plain average | 1018 | 121 | 18 | 2.27 | 53% | -0.31 (-0.51 to -0.11) | ours closer |
| Autumn (Sep to Nov) | 5 | low | Best single source | 1018 | 121 | 18 | 2.32 | 53% | -0.36 (-0.52 to -0.21) | ours closer |
| Spring (Mar to May) | 1 | high | Our forecast | 1779 | 158 | 25 | 0.89 | 91% |  |  |
| Spring (Mar to May) | 1 | high | NBM | 1779 | 158 | 25 | 1.23 | 82% | -0.34 (-0.41 to -0.28) | ours closer |
| Spring (Mar to May) | 1 | high | NBM 12Z | 1779 | 158 | 25 | 1.23 | 82% | -0.34 (-0.41 to -0.29) | ours closer |
| Spring (Mar to May) | 1 | high | Plain average | 1779 | 158 | 25 | 1.27 | 79% | -0.38 (-0.45 to -0.32) | ours closer |
| Spring (Mar to May) | 1 | high | Best single source | 1779 | 158 | 25 | 1.21 | 83% | -0.32 (-0.37 to -0.28) | ours closer |
| Spring (Mar to May) | 1 | low | Our forecast | 1578 | 158 | 25 | 1.19 | 83% |  |  |
| Spring (Mar to May) | 1 | low | NBM | 1578 | 158 | 25 | 1.48 | 71% | -0.29 (-0.38 to -0.20) | ours closer |
| Spring (Mar to May) | 1 | low | NBM 12Z | 1578 | 158 | 25 | 1.51 | 71% | -0.31 (-0.41 to -0.22) | ours closer |
| Spring (Mar to May) | 1 | low | Plain average | 1578 | 158 | 25 | 1.48 | 74% | -0.29 (-0.37 to -0.22) | ours closer |
| Spring (Mar to May) | 1 | low | Best single source | 1578 | 158 | 25 | 1.44 | 75% | -0.24 (-0.28 to -0.20) | ours closer |
| Spring (Mar to May) | 2 | high | Our forecast | 1791 | 159 | 25 | 0.99 | 89% |  |  |
| Spring (Mar to May) | 2 | high | NBM | 1791 | 159 | 25 | 1.32 | 80% | -0.33 (-0.38 to -0.28) | ours closer |
| Spring (Mar to May) | 2 | high | NBM 12Z | 1791 | 159 | 25 | 1.33 | 80% | -0.34 (-0.39 to -0.28) | ours closer |
| Spring (Mar to May) | 2 | high | Plain average | 1791 | 159 | 25 | 1.35 | 76% | -0.36 (-0.42 to -0.30) | ours closer |
| Spring (Mar to May) | 2 | high | Best single source | 1791 | 159 | 25 | 1.33 | 79% | -0.34 (-0.40 to -0.28) | ours closer |
| Spring (Mar to May) | 2 | low | Our forecast | 1590 | 159 | 25 | 1.24 | 81% |  |  |
| Spring (Mar to May) | 2 | low | NBM | 1590 | 159 | 25 | 1.54 | 70% | -0.30 (-0.40 to -0.20) | ours closer |
| Spring (Mar to May) | 2 | low | NBM 12Z | 1590 | 159 | 25 | 1.57 | 69% | -0.32 (-0.42 to -0.23) | ours closer |
| Spring (Mar to May) | 2 | low | Plain average | 1590 | 159 | 25 | 1.50 | 72% | -0.26 (-0.36 to -0.18) | ours closer |
| Spring (Mar to May) | 2 | low | Best single source | 1590 | 159 | 25 | 1.46 | 75% | -0.21 (-0.27 to -0.15) | ours closer |
| Spring (Mar to May) | 3 | high | Our forecast | 1803 | 160 | 25 | 1.10 | 86% |  |  |
| Spring (Mar to May) | 3 | high | NBM | 1803 | 160 | 25 | 1.39 | 77% | -0.29 (-0.36 to -0.22) | ours closer |
| Spring (Mar to May) | 3 | high | NBM 12Z | 1803 | 160 | 25 | 1.41 | 76% | -0.31 (-0.39 to -0.23) | ours closer |
| Spring (Mar to May) | 3 | high | Plain average | 1803 | 160 | 25 | 1.44 | 73% | -0.34 (-0.40 to -0.28) | ours closer |
| Spring (Mar to May) | 3 | high | Best single source | 1803 | 160 | 25 | 1.55 | 73% | -0.45 (-0.53 to -0.37) | ours closer |
| Spring (Mar to May) | 3 | low | Our forecast | 1602 | 160 | 25 | 1.33 | 78% |  |  |
| Spring (Mar to May) | 3 | low | NBM | 1602 | 160 | 25 | 1.57 | 70% | -0.24 (-0.33 to -0.16) | ours closer |
| Spring (Mar to May) | 3 | low | NBM 12Z | 1602 | 160 | 25 | 1.60 | 68% | -0.27 (-0.36 to -0.19) | ours closer |
| Spring (Mar to May) | 3 | low | Plain average | 1602 | 160 | 25 | 1.58 | 71% | -0.25 (-0.34 to -0.17) | ours closer |
| Spring (Mar to May) | 3 | low | Best single source | 1602 | 160 | 25 | 1.60 | 71% | -0.26 (-0.32 to -0.21) | ours closer |
| Spring (Mar to May) | 5 | high | Our forecast | 1826 | 162 | 25 | 1.49 | 74% |  |  |
| Spring (Mar to May) | 5 | high | NBM | 1826 | 162 | 25 | 1.75 | 66% | -0.26 (-0.38 to -0.16) | ours closer |
| Spring (Mar to May) | 5 | high | NBM 12Z | 1826 | 162 | 25 | 1.88 | 63% | -0.38 (-0.50 to -0.27) | ours closer |
| Spring (Mar to May) | 5 | high | Plain average | 1826 | 162 | 25 | 1.78 | 64% | -0.28 (-0.36 to -0.20) | ours closer |
| Spring (Mar to May) | 5 | high | Best single source | 1826 | 162 | 25 | 1.97 | 62% | -0.47 (-0.55 to -0.39) | ours closer |
| Spring (Mar to May) | 5 | low | Our forecast | 1622 | 162 | 25 | 1.63 | 68% |  |  |
| Spring (Mar to May) | 5 | low | NBM | 1622 | 162 | 25 | 1.76 | 64% | -0.13 (-0.20 to -0.07) | ours closer |
| Spring (Mar to May) | 5 | low | NBM 12Z | 1622 | 162 | 25 | 1.80 | 63% | -0.17 (-0.24 to -0.11) | ours closer |
| Spring (Mar to May) | 5 | low | Plain average | 1622 | 162 | 25 | 1.78 | 65% | -0.15 (-0.22 to -0.07) | ours closer |
| Spring (Mar to May) | 5 | low | Best single source | 1622 | 162 | 25 | 1.93 | 63% | -0.29 (-0.39 to -0.20) | ours closer |
| Summer (Jun to Aug) | 1 | high | Our forecast | 1059 | 92 | 14 | 0.98 | 89% |  |  |
| Summer (Jun to Aug) | 1 | high | NBM | 1059 | 92 | 14 | 1.19 | 85% | -0.22 (-0.27 to -0.16) | ours closer |
| Summer (Jun to Aug) | 1 | high | NBM 12Z | 1059 | 92 | 14 | 1.26 | 82% | -0.28 (-0.34 to -0.21) | ours closer |
| Summer (Jun to Aug) | 1 | high | Plain average | 1059 | 92 | 14 | 1.31 | 77% | -0.33 (-0.40 to -0.26) | ours closer |
| Summer (Jun to Aug) | 1 | high | Best single source | 1059 | 92 | 14 | 1.28 | 80% | -0.30 (-0.38 to -0.23) | ours closer |
| Summer (Jun to Aug) | 1 | low | Our forecast | 987 | 92 | 14 | 1.00 | 89% |  |  |
| Summer (Jun to Aug) | 1 | low | NBM | 987 | 92 | 14 | 1.21 | 82% | -0.21 (-0.29 to -0.14) | ours closer |
| Summer (Jun to Aug) | 1 | low | NBM 12Z | 987 | 92 | 14 | 1.24 | 81% | -0.24 (-0.33 to -0.15) | ours closer |
| Summer (Jun to Aug) | 1 | low | Plain average | 987 | 92 | 14 | 1.40 | 75% | -0.41 (-0.50 to -0.31) | ours closer |
| Summer (Jun to Aug) | 1 | low | Best single source | 987 | 92 | 14 | 1.15 | 85% | -0.15 (-0.17 to -0.13) | ours closer |
| Summer (Jun to Aug) | 2 | high | Our forecast | 1059 | 92 | 14 | 1.11 | 85% |  |  |
| Summer (Jun to Aug) | 2 | high | NBM | 1059 | 92 | 14 | 1.35 | 79% | -0.23 (-0.30 to -0.16) | ours closer |
| Summer (Jun to Aug) | 2 | high | NBM 12Z | 1059 | 92 | 14 | 1.38 | 75% | -0.26 (-0.33 to -0.19) | ours closer |
| Summer (Jun to Aug) | 2 | high | Plain average | 1059 | 92 | 14 | 1.45 | 73% | -0.33 (-0.40 to -0.26) | ours closer |
| Summer (Jun to Aug) | 2 | high | Best single source | 1059 | 92 | 14 | 1.43 | 75% | -0.32 (-0.38 to -0.27) | ours closer |
| Summer (Jun to Aug) | 2 | low | Our forecast | 987 | 92 | 14 | 1.04 | 87% |  |  |
| Summer (Jun to Aug) | 2 | low | NBM | 987 | 92 | 14 | 1.25 | 81% | -0.21 (-0.29 to -0.13) | ours closer |
| Summer (Jun to Aug) | 2 | low | NBM 12Z | 987 | 92 | 14 | 1.28 | 80% | -0.24 (-0.32 to -0.15) | ours closer |
| Summer (Jun to Aug) | 2 | low | Plain average | 987 | 92 | 14 | 1.42 | 74% | -0.38 (-0.48 to -0.28) | ours closer |
| Summer (Jun to Aug) | 2 | low | Best single source | 987 | 92 | 14 | 1.24 | 80% | -0.20 (-0.26 to -0.14) | ours closer |
| Summer (Jun to Aug) | 3 | high | Our forecast | 1059 | 92 | 14 | 1.22 | 82% |  |  |
| Summer (Jun to Aug) | 3 | high | NBM | 1059 | 92 | 14 | 1.49 | 71% | -0.28 (-0.36 to -0.20) | ours closer |
| Summer (Jun to Aug) | 3 | high | NBM 12Z | 1059 | 92 | 14 | 1.55 | 70% | -0.33 (-0.42 to -0.25) | ours closer |
| Summer (Jun to Aug) | 3 | high | Plain average | 1059 | 92 | 14 | 1.47 | 73% | -0.26 (-0.33 to -0.17) | ours closer |
| Summer (Jun to Aug) | 3 | high | Best single source | 1059 | 92 | 14 | 1.57 | 72% | -0.35 (-0.46 to -0.23) | ours closer |
| Summer (Jun to Aug) | 3 | low | Our forecast | 987 | 92 | 14 | 1.11 | 86% |  |  |
| Summer (Jun to Aug) | 3 | low | NBM | 987 | 92 | 14 | 1.30 | 79% | -0.19 (-0.27 to -0.10) | ours closer |
| Summer (Jun to Aug) | 3 | low | NBM 12Z | 987 | 92 | 14 | 1.32 | 78% | -0.21 (-0.31 to -0.12) | ours closer |
| Summer (Jun to Aug) | 3 | low | Plain average | 987 | 92 | 14 | 1.50 | 73% | -0.39 (-0.50 to -0.28) | ours closer |
| Summer (Jun to Aug) | 3 | low | Best single source | 987 | 92 | 14 | 1.30 | 80% | -0.19 (-0.26 to -0.12) | ours closer |
| Summer (Jun to Aug) | 5 | high | Our forecast | 1059 | 92 | 14 | 1.65 | 69% |  |  |
| Summer (Jun to Aug) | 5 | high | NBM | 1059 | 92 | 14 | 1.85 | 62% | -0.21 (-0.30 to -0.10) | ours closer |
| Summer (Jun to Aug) | 5 | high | NBM 12Z | 1059 | 92 | 14 | 1.95 | 59% | -0.30 (-0.44 to -0.16) | ours closer |
| Summer (Jun to Aug) | 5 | high | Plain average | 1059 | 92 | 14 | 1.82 | 62% | -0.18 (-0.25 to -0.10) | ours closer |
| Summer (Jun to Aug) | 5 | high | Best single source | 1059 | 92 | 14 | 2.08 | 59% | -0.43 (-0.57 to -0.30) | ours closer |
| Summer (Jun to Aug) | 5 | low | Our forecast | 987 | 92 | 14 | 1.22 | 80% |  |  |
| Summer (Jun to Aug) | 5 | low | NBM | 987 | 92 | 14 | 1.36 | 77% | -0.15 (-0.20 to -0.09) | ours closer |
| Summer (Jun to Aug) | 5 | low | NBM 12Z | 987 | 92 | 14 | 1.39 | 76% | -0.17 (-0.22 to -0.12) | ours closer |
| Summer (Jun to Aug) | 5 | low | Plain average | 987 | 92 | 14 | 1.45 | 73% | -0.23 (-0.30 to -0.16) | ours closer |
| Summer (Jun to Aug) | 5 | low | Best single source | 987 | 92 | 14 | 1.51 | 74% | -0.29 (-0.34 to -0.24) | ours closer |
| Winter (Dec to Feb) | 1 | high | Our forecast | 1897 | 180 | 27 | 1.12 | 85% |  |  |
| Winter (Dec to Feb) | 1 | high | NBM | 1897 | 180 | 27 | 1.24 | 80% | -0.11 (-0.17 to -0.05) | ours closer |
| Winter (Dec to Feb) | 1 | high | NBM 12Z | 1897 | 180 | 27 | 1.30 | 79% | -0.18 (-0.24 to -0.12) | ours closer |
| Winter (Dec to Feb) | 1 | high | Plain average | 1897 | 180 | 27 | 1.33 | 79% | -0.20 (-0.26 to -0.14) | ours closer |
| Winter (Dec to Feb) | 1 | high | Best single source | 1897 | 180 | 27 | 1.28 | 82% | -0.16 (-0.23 to -0.10) | ours closer |
| Winter (Dec to Feb) | 1 | low | Our forecast | 1548 | 180 | 27 | 1.44 | 74% |  |  |
| Winter (Dec to Feb) | 1 | low | NBM | 1548 | 180 | 27 | 1.68 | 67% | -0.23 (-0.34 to -0.13) | ours closer |
| Winter (Dec to Feb) | 1 | low | NBM 12Z | 1548 | 180 | 27 | 1.71 | 67% | -0.27 (-0.38 to -0.16) | ours closer |
| Winter (Dec to Feb) | 1 | low | Plain average | 1548 | 180 | 27 | 1.67 | 67% | -0.22 (-0.31 to -0.13) | ours closer |
| Winter (Dec to Feb) | 1 | low | Best single source | 1548 | 180 | 27 | 1.74 | 67% | -0.30 (-0.38 to -0.21) | ours closer |
| Winter (Dec to Feb) | 2 | high | Our forecast | 1897 | 180 | 27 | 1.20 | 81% |  |  |
| Winter (Dec to Feb) | 2 | high | NBM | 1897 | 180 | 27 | 1.29 | 79% | -0.09 (-0.14 to -0.05) | ours closer |
| Winter (Dec to Feb) | 2 | high | NBM 12Z | 1897 | 180 | 27 | 1.36 | 76% | -0.17 (-0.22 to -0.11) | ours closer |
| Winter (Dec to Feb) | 2 | high | Plain average | 1897 | 180 | 27 | 1.34 | 77% | -0.14 (-0.19 to -0.09) | ours closer |
| Winter (Dec to Feb) | 2 | high | Best single source | 1897 | 180 | 27 | 1.46 | 76% | -0.26 (-0.31 to -0.21) | ours closer |
| Winter (Dec to Feb) | 2 | low | Our forecast | 1548 | 180 | 27 | 1.55 | 71% |  |  |
| Winter (Dec to Feb) | 2 | low | NBM | 1548 | 180 | 27 | 1.76 | 64% | -0.21 (-0.32 to -0.10) | ours closer |
| Winter (Dec to Feb) | 2 | low | NBM 12Z | 1548 | 180 | 27 | 1.79 | 64% | -0.24 (-0.35 to -0.12) | ours closer |
| Winter (Dec to Feb) | 2 | low | Plain average | 1548 | 180 | 27 | 1.76 | 64% | -0.20 (-0.29 to -0.11) | ours closer |
| Winter (Dec to Feb) | 2 | low | Best single source | 1548 | 180 | 27 | 1.81 | 65% | -0.26 (-0.34 to -0.18) | ours closer |
| Winter (Dec to Feb) | 3 | high | Our forecast | 1897 | 180 | 27 | 1.29 | 79% |  |  |
| Winter (Dec to Feb) | 3 | high | NBM | 1897 | 180 | 27 | 1.38 | 76% | -0.10 (-0.15 to -0.05) | ours closer |
| Winter (Dec to Feb) | 3 | high | NBM 12Z | 1897 | 180 | 27 | 1.46 | 74% | -0.17 (-0.21 to -0.12) | ours closer |
| Winter (Dec to Feb) | 3 | high | Plain average | 1897 | 180 | 27 | 1.39 | 76% | -0.10 (-0.15 to -0.05) | ours closer |
| Winter (Dec to Feb) | 3 | high | Best single source | 1897 | 180 | 27 | 1.55 | 73% | -0.26 (-0.34 to -0.17) | ours closer |
| Winter (Dec to Feb) | 3 | low | Our forecast | 1548 | 180 | 27 | 1.66 | 68% |  |  |
| Winter (Dec to Feb) | 3 | low | NBM | 1548 | 180 | 27 | 1.86 | 62% | -0.20 (-0.31 to -0.09) | ours closer |
| Winter (Dec to Feb) | 3 | low | NBM 12Z | 1548 | 180 | 27 | 1.90 | 61% | -0.24 (-0.35 to -0.12) | ours closer |
| Winter (Dec to Feb) | 3 | low | Plain average | 1548 | 180 | 27 | 1.85 | 62% | -0.19 (-0.28 to -0.10) | ours closer |
| Winter (Dec to Feb) | 3 | low | Best single source | 1548 | 180 | 27 | 2.08 | 59% | -0.42 (-0.53 to -0.32) | ours closer |
| Winter (Dec to Feb) | 5 | high | Our forecast | 1897 | 180 | 27 | 1.60 | 71% |  |  |
| Winter (Dec to Feb) | 5 | high | NBM | 1897 | 180 | 27 | 1.67 | 69% | -0.08 (-0.12 to -0.03) | ours closer |
| Winter (Dec to Feb) | 5 | high | NBM 12Z | 1897 | 180 | 27 | 1.79 | 67% | -0.19 (-0.25 to -0.13) | ours closer |
| Winter (Dec to Feb) | 5 | high | Plain average | 1897 | 180 | 27 | 1.66 | 68% | -0.06 (-0.13 to -0.01) | ours closer |
| Winter (Dec to Feb) | 5 | high | Best single source | 1897 | 180 | 27 | 1.92 | 64% | -0.32 (-0.41 to -0.23) | ours closer |
| Winter (Dec to Feb) | 5 | low | Our forecast | 1548 | 180 | 27 | 2.12 | 54% |  |  |
| Winter (Dec to Feb) | 5 | low | NBM | 1548 | 180 | 27 | 2.17 | 55% | -0.05 (-0.20 to +0.11) | not certain |
| Winter (Dec to Feb) | 5 | low | NBM 12Z | 1548 | 180 | 27 | 2.23 | 54% | -0.11 (-0.26 to +0.04) | not certain |
| Winter (Dec to Feb) | 5 | low | Plain average | 1548 | 180 | 27 | 2.30 | 53% | -0.18 (-0.31 to -0.04) | ours closer |
| Winter (Dec to Feb) | 5 | low | Best single source | 1548 | 180 | 27 | 2.65 | 49% | -0.53 (-0.68 to -0.38) | ours closer |

## Days left out

Each row left out has one reason, the first that applies in this order: station value, hourly temperatures, window, then each forecast in turn.

- **A**: NBM: bulletin damaged (18,774)
- **B**: extreme outside NBM's window (9,252)
- **C**: no station value (1,928)
- **D**: Our forecast: no forecast (72)
- **E**: NBM: bulletin not saved (47)

| Day | Value | Asked | Counted | A | B | C | D | E |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | high | 9360 | 6030 | 2543 | 525 | 241 | 9 | 12 |
| 1 | low | 9360 | 5131 | 2191 | 1788 | 241 | 9 | 0 |
| 2 | high | 9360 | 6042 | 2531 | 525 | 241 | 9 | 12 |
| 2 | low | 9360 | 5143 | 2179 | 1788 | 241 | 9 | 0 |
| 3 | high | 9360 | 6054 | 2520 | 525 | 241 | 9 | 11 |
| 3 | low | 9360 | 5155 | 2167 | 1788 | 241 | 9 | 0 |
| 5 | high | 9360 | 6077 | 2496 | 525 | 241 | 9 | 12 |
| 5 | low | 9360 | 5175 | 2147 | 1788 | 241 | 9 | 0 |

| Station | Value | Asked | Counted | A | B | C | D | E |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1018621 | high | 3120 | 2095 | 829 | 128 | 60 | 4 | 4 |
| 1018621 | low | 3120 | 1735 | 689 | 632 | 60 | 4 | 0 |
| 1021830 | high | 3120 | 2091 | 857 | 160 | 4 | 4 | 4 |
| 1021830 | low | 3120 | 1786 | 746 | 580 | 4 | 4 | 0 |
| 1026271 | high | 3120 | 2127 | 853 | 92 | 40 | 4 | 4 |
| 1026271 | low | 3120 | 1667 | 705 | 704 | 40 | 4 | 0 |
| 1064324 | high | 3120 | 1963 | 833 | 260 | 56 | 4 | 4 |
| 1064324 | low | 3120 | 1698 | 706 | 660 | 56 | 0 | 0 |
| 1068134 | high | 3120 | 1955 | 810 | 284 | 68 | 0 | 3 |
| 1068134 | low | 3120 | 1742 | 726 | 584 | 68 | 0 | 0 |
| 1098941 | high | 3120 | 1851 | 801 | 196 | 268 | 0 | 4 |
| 1098941 | low | 3120 | 1571 | 737 | 540 | 268 | 4 | 0 |
| 1100031 | high | 3120 | 2079 | 865 | 108 | 60 | 4 | 4 |
| 1100031 | low | 3120 | 1727 | 725 | 604 | 60 | 4 | 0 |
| 1108395 | high | 3120 | 2006 | 842 | 88 | 176 | 4 | 4 |
| 1108395 | low | 3120 | 1678 | 706 | 556 | 176 | 4 | 0 |
| 1126146 | high | 3120 | 2095 | 877 | 120 | 20 | 4 | 4 |
| 1126146 | low | 3120 | 1771 | 733 | 592 | 20 | 4 | 0 |
| 1152105 | high | 3120 | 2007 | 829 | 112 | 164 | 4 | 4 |
| 1152105 | low | 3120 | 1711 | 733 | 508 | 164 | 4 | 0 |
| 1163781 | high | 3120 | 2071 | 865 | 136 | 40 | 4 | 4 |
| 1163781 | low | 3120 | 1815 | 745 | 516 | 40 | 4 | 0 |
| 1183001 | high | 3120 | 1863 | 829 | 416 | 8 | 0 | 4 |
| 1183001 | low | 3120 | 1703 | 733 | 676 | 8 | 0 | 0 |

| Season | Value | Asked | Counted | A | B | C | D | E |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Autumn (Sep to Nov) | high | 10176 | 5180 | 4068 | 664 | 264 | 0 | 0 |
| Autumn (Sep to Nov) | low | 10176 | 4072 | 3272 | 2568 | 264 | 0 | 0 |
| Spring (Mar to May) | high | 8832 | 7199 | 1093 | 320 | 220 | 0 | 0 |
| Spring (Mar to May) | low | 8832 | 6392 | 960 | 1260 | 220 | 0 | 0 |
| Summer (Jun to Aug) | high | 8832 | 4236 | 4173 | 112 | 264 | 0 | 47 |
| Summer (Jun to Aug) | low | 8832 | 3948 | 3908 | 712 | 264 | 0 | 0 |
| Winter (Dec to Feb) | high | 9600 | 7588 | 756 | 1004 | 216 | 36 | 0 |
| Winter (Dec to Feb) | low | 9600 | 6192 | 544 | 2612 | 216 | 36 | 0 |

## Chance of a wet day (reported, not ranked)

Brier score of our own chance of 1.0 mm (0.04 in) or more, on the station days above that have a gauge total. Lower is better.

| Day | Station days | Brier score |
|---|---:|---:|
| 1 | 6146 | 0.071 |
| 2 | 6158 | 0.080 |
| 3 | 6170 | 0.091 |
| 5 | 6193 | 0.124 |

No number for NBM: its chances are for 0.01 in (0.25 mm) in 12 hours ending 00 or 12 UTC, the gauge here gives one total per climate day, and the rules do not say how to turn one into the other.

## Sources

- Our forecast: Weather data by Open-Meteo.com, CC BY 4.0
- NBM: NOAA, public domain
- NBM 12Z: NOAA, public domain
- Plain average: Weather data by Open-Meteo.com, CC BY 4.0
- Best single source: Weather data by Open-Meteo.com, CC BY 4.0
- Station values: Environment and Climate Change Canada
- NBM columns and windows: https://vlab.noaa.gov/web/mdl/nbm-textcard-v5.0
