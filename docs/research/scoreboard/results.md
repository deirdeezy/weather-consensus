# Accuracy scoreboard, past part (run by `backend/scripts/scoreboard.py`)

**Sample data, only to show that the script runs.**

**This proves nothing.** Only 7 different days count, in 4 weeks at 1 station(s). The numbers below must not be quoted, for us or against us, and no win or loss is named.

Rules: docs/ALGORITHM.md, "Accuracy scoreboard" (25 Dec 2026). Asked: 1 Sep 2024 to 30 Apr 2026, 9 stations, days 1, 2, 3 and 5 ahead. Counted: 12 of 43,704 (one station, day, lead, and high or low each).

- **Same days for everyone**: a row counts only when the station and every forecast below have a value.
- **NBM**: high from its 00Z run on the evening of the issue day, low from its 18Z run on the issue day. **NBM 12Z**: both from the 12Z run of the issue day, which is older than some of the runs we use.
- **Window rule**: the station's hourly temperatures must put the high between 12 and 06 UTC, the low between 00 and 18 UTC. The climate day runs from 06 to 06 UTC, so NBM's low window opens six hours before it: an evening colder than the climate day's low counts against NBM. The rules do not exclude such days.
- **Ours minus it**: difference in average miss, below zero is better for us. 95% interval from 10,000 draws of whole weeks. A win needs the whole interval below zero; a loss is one wholly above. No result is named under 90 different days.
- **Our forecast** is `temperature_consensus(joint=True)`. 12 of its counted values were made again with the live per-issue code (`temperature_stats`): largest gap 9e-10 °C. The easing of lows switched on for some places (`valley_lows`, `half_cooling_lows`) is not in it.
- NBM's bulletin holds whole °F, so its values carry up to 0.28 °C (0.5 °F) of rounding. The others are not rounded.

## By lead

| Day | Value | Forecast | Station days | Days | Weeks | Average miss, °C | Within 2 °C | Ours minus it, °C (95%) | Result |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | high | Our forecast | 1 | 1 | 1 | 0.73 | 100% |  |  |
| 1 | high | NBM | 1 | 1 | 1 | 0.70 | 100% | +0.03 (one week, no interval) | too few days |
| 1 | high | NBM 12Z | 1 | 1 | 1 | 0.70 | 100% | +0.03 (one week, no interval) | too few days |
| 1 | high | Plain average | 1 | 1 | 1 | 0.96 | 100% | -0.22 (one week, no interval) | too few days |
| 1 | high | Best single source | 1 | 1 | 1 | 0.70 | 100% | +0.03 (one week, no interval) | too few days |
| 1 | low | Our forecast | 3 | 3 | 3 | 1.58 | 100% |  |  |
| 1 | low | NBM | 3 | 3 | 3 | 1.93 | 67% | -0.35 (-0.63 to +0.06) | too few days |
| 1 | low | NBM 12Z | 3 | 3 | 3 | 1.93 | 67% | -0.35 (-0.63 to +0.06) | too few days |
| 1 | low | Plain average | 3 | 3 | 3 | 0.84 | 100% | +0.74 (+0.22 to +1.25) | too few days |
| 1 | low | Best single source | 3 | 3 | 3 | 1.27 | 100% | +0.31 (-0.17 to +1.00) | too few days |
| 2 | high | Our forecast | 1 | 1 | 1 | 1.02 | 100% |  |  |
| 2 | high | NBM | 1 | 1 | 1 | 1.54 | 100% | -0.53 (one week, no interval) | too few days |
| 2 | high | NBM 12Z | 1 | 1 | 1 | 1.54 | 100% | -0.53 (one week, no interval) | too few days |
| 2 | high | Plain average | 1 | 1 | 1 | 0.97 | 100% | +0.05 (one week, no interval) | too few days |
| 2 | high | Best single source | 1 | 1 | 1 | 0.90 | 100% | +0.12 (one week, no interval) | too few days |
| 2 | low | Our forecast | 3 | 3 | 2 | 0.67 | 100% |  |  |
| 2 | low | NBM | 3 | 3 | 2 | 1.72 | 67% | -1.05 (-1.56 to -0.80) | too few days |
| 2 | low | NBM 12Z | 3 | 3 | 2 | 1.53 | 67% | -0.87 (-1.56 to -0.52) | too few days |
| 2 | low | Plain average | 3 | 3 | 2 | 0.42 | 100% | +0.25 (+0.15 to +0.43) | too few days |
| 2 | low | Best single source | 3 | 3 | 2 | 1.07 | 100% | -0.40 (-0.90 to +0.60) | too few days |
| 3 | high | Our forecast | 1 | 1 | 1 | 1.72 | 100% |  |  |
| 3 | high | NBM | 1 | 1 | 1 | 2.93 | 0% | -1.21 (one week, no interval) | too few days |
| 3 | high | NBM 12Z | 1 | 1 | 1 | 3.49 | 0% | -1.77 (one week, no interval) | too few days |
| 3 | high | Plain average | 1 | 1 | 1 | 1.92 | 100% | -0.20 (one week, no interval) | too few days |
| 3 | high | Best single source | 1 | 1 | 1 | 2.60 | 0% | -0.88 (one week, no interval) | too few days |
| 3 | low | Our forecast | 2 | 2 | 2 | 2.51 | 50% |  |  |
| 3 | low | NBM | 2 | 2 | 2 | 3.54 | 50% | -1.03 (-1.84 to -0.23) | too few days |
| 3 | low | NBM 12Z | 2 | 2 | 2 | 3.26 | 50% | -0.76 (-1.28 to -0.23) | too few days |
| 3 | low | Plain average | 2 | 2 | 2 | 1.65 | 50% | +0.86 (+0.71 to +1.00) | too few days |
| 3 | low | Best single source | 2 | 2 | 2 | 3.65 | 50% | -1.14 (-1.50 to -0.79) | too few days |
| 5 | low | Our forecast | 1 | 1 | 1 | 1.88 | 100% |  |  |
| 5 | low | NBM | 1 | 1 | 1 | 1.86 | 100% | +0.02 (one week, no interval) | too few days |
| 5 | low | NBM 12Z | 1 | 1 | 1 | 1.86 | 100% | +0.02 (one week, no interval) | too few days |
| 5 | low | Plain average | 1 | 1 | 1 | 2.88 | 0% | -1.00 (one week, no interval) | too few days |
| 5 | low | Best single source | 1 | 1 | 1 | 1.40 | 100% | +0.48 (one week, no interval) | too few days |

## By station

| Station | Day | Value | Forecast | Station days | Days | Weeks | Average miss, °C | Within 2 °C | Ours minus it, °C (95%) | Result |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1068134 | 1 | high | Our forecast | 1 | 1 | 1 | 0.73 | 100% |  |  |
| 1068134 | 1 | high | NBM | 1 | 1 | 1 | 0.70 | 100% | +0.03 (one week, no interval) | too few days |
| 1068134 | 1 | high | NBM 12Z | 1 | 1 | 1 | 0.70 | 100% | +0.03 (one week, no interval) | too few days |
| 1068134 | 1 | high | Plain average | 1 | 1 | 1 | 0.96 | 100% | -0.22 (one week, no interval) | too few days |
| 1068134 | 1 | high | Best single source | 1 | 1 | 1 | 0.70 | 100% | +0.03 (one week, no interval) | too few days |
| 1068134 | 1 | low | Our forecast | 3 | 3 | 3 | 1.58 | 100% |  |  |
| 1068134 | 1 | low | NBM | 3 | 3 | 3 | 1.93 | 67% | -0.35 (-0.63 to +0.06) | too few days |
| 1068134 | 1 | low | NBM 12Z | 3 | 3 | 3 | 1.93 | 67% | -0.35 (-0.63 to +0.06) | too few days |
| 1068134 | 1 | low | Plain average | 3 | 3 | 3 | 0.84 | 100% | +0.74 (+0.22 to +1.25) | too few days |
| 1068134 | 1 | low | Best single source | 3 | 3 | 3 | 1.27 | 100% | +0.31 (-0.17 to +1.00) | too few days |
| 1068134 | 2 | high | Our forecast | 1 | 1 | 1 | 1.02 | 100% |  |  |
| 1068134 | 2 | high | NBM | 1 | 1 | 1 | 1.54 | 100% | -0.53 (one week, no interval) | too few days |
| 1068134 | 2 | high | NBM 12Z | 1 | 1 | 1 | 1.54 | 100% | -0.53 (one week, no interval) | too few days |
| 1068134 | 2 | high | Plain average | 1 | 1 | 1 | 0.97 | 100% | +0.05 (one week, no interval) | too few days |
| 1068134 | 2 | high | Best single source | 1 | 1 | 1 | 0.90 | 100% | +0.12 (one week, no interval) | too few days |
| 1068134 | 2 | low | Our forecast | 3 | 3 | 2 | 0.67 | 100% |  |  |
| 1068134 | 2 | low | NBM | 3 | 3 | 2 | 1.72 | 67% | -1.05 (-1.56 to -0.80) | too few days |
| 1068134 | 2 | low | NBM 12Z | 3 | 3 | 2 | 1.53 | 67% | -0.87 (-1.56 to -0.52) | too few days |
| 1068134 | 2 | low | Plain average | 3 | 3 | 2 | 0.42 | 100% | +0.25 (+0.15 to +0.43) | too few days |
| 1068134 | 2 | low | Best single source | 3 | 3 | 2 | 1.07 | 100% | -0.40 (-0.90 to +0.60) | too few days |
| 1068134 | 3 | high | Our forecast | 1 | 1 | 1 | 1.72 | 100% |  |  |
| 1068134 | 3 | high | NBM | 1 | 1 | 1 | 2.93 | 0% | -1.21 (one week, no interval) | too few days |
| 1068134 | 3 | high | NBM 12Z | 1 | 1 | 1 | 3.49 | 0% | -1.77 (one week, no interval) | too few days |
| 1068134 | 3 | high | Plain average | 1 | 1 | 1 | 1.92 | 100% | -0.20 (one week, no interval) | too few days |
| 1068134 | 3 | high | Best single source | 1 | 1 | 1 | 2.60 | 0% | -0.88 (one week, no interval) | too few days |
| 1068134 | 3 | low | Our forecast | 2 | 2 | 2 | 2.51 | 50% |  |  |
| 1068134 | 3 | low | NBM | 2 | 2 | 2 | 3.54 | 50% | -1.03 (-1.84 to -0.23) | too few days |
| 1068134 | 3 | low | NBM 12Z | 2 | 2 | 2 | 3.26 | 50% | -0.76 (-1.28 to -0.23) | too few days |
| 1068134 | 3 | low | Plain average | 2 | 2 | 2 | 1.65 | 50% | +0.86 (+0.71 to +1.00) | too few days |
| 1068134 | 3 | low | Best single source | 2 | 2 | 2 | 3.65 | 50% | -1.14 (-1.50 to -0.79) | too few days |
| 1068134 | 5 | low | Our forecast | 1 | 1 | 1 | 1.88 | 100% |  |  |
| 1068134 | 5 | low | NBM | 1 | 1 | 1 | 1.86 | 100% | +0.02 (one week, no interval) | too few days |
| 1068134 | 5 | low | NBM 12Z | 1 | 1 | 1 | 1.86 | 100% | +0.02 (one week, no interval) | too few days |
| 1068134 | 5 | low | Plain average | 1 | 1 | 1 | 2.88 | 0% | -1.00 (one week, no interval) | too few days |
| 1068134 | 5 | low | Best single source | 1 | 1 | 1 | 1.40 | 100% | +0.48 (one week, no interval) | too few days |

## By season

| Season | Day | Value | Forecast | Station days | Days | Weeks | Average miss, °C | Within 2 °C | Ours minus it, °C (95%) | Result |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Spring (Mar to May) | 1 | low | Our forecast | 1 | 1 | 1 | 1.63 | 100% |  |  |
| Spring (Mar to May) | 1 | low | NBM | 1 | 1 | 1 | 2.10 | 0% | -0.47 (one week, no interval) | too few days |
| Spring (Mar to May) | 1 | low | NBM 12Z | 1 | 1 | 1 | 2.10 | 0% | -0.47 (one week, no interval) | too few days |
| Spring (Mar to May) | 1 | low | Plain average | 1 | 1 | 1 | 0.38 | 100% | +1.25 (one week, no interval) | too few days |
| Spring (Mar to May) | 1 | low | Best single source | 1 | 1 | 1 | 1.80 | 100% | -0.17 (one week, no interval) | too few days |
| Spring (Mar to May) | 2 | low | Our forecast | 1 | 1 | 1 | 0.60 | 100% |  |  |
| Spring (Mar to May) | 2 | low | NBM | 1 | 1 | 1 | 2.17 | 0% | -1.56 (one week, no interval) | too few days |
| Spring (Mar to May) | 2 | low | NBM 12Z | 1 | 1 | 1 | 2.17 | 0% | -1.56 (one week, no interval) | too few days |
| Spring (Mar to May) | 2 | low | Plain average | 1 | 1 | 1 | 0.17 | 100% | +0.43 (one week, no interval) | too few days |
| Spring (Mar to May) | 2 | low | Best single source | 1 | 1 | 1 | 0.00 | 100% | +0.60 (one week, no interval) | too few days |
| Spring (Mar to May) | 3 | low | Our forecast | 1 | 1 | 1 | 4.20 | 0% |  |  |
| Spring (Mar to May) | 3 | low | NBM | 1 | 1 | 1 | 6.03 | 0% | -1.84 (one week, no interval) | too few days |
| Spring (Mar to May) | 3 | low | NBM 12Z | 1 | 1 | 1 | 5.48 | 0% | -1.28 (one week, no interval) | too few days |
| Spring (Mar to May) | 3 | low | Plain average | 1 | 1 | 1 | 3.20 | 0% | +1.00 (one week, no interval) | too few days |
| Spring (Mar to May) | 3 | low | Best single source | 1 | 1 | 1 | 5.70 | 0% | -1.50 (one week, no interval) | too few days |
| Spring (Mar to May) | 5 | low | Our forecast | 1 | 1 | 1 | 1.88 | 100% |  |  |
| Spring (Mar to May) | 5 | low | NBM | 1 | 1 | 1 | 1.86 | 100% | +0.02 (one week, no interval) | too few days |
| Spring (Mar to May) | 5 | low | NBM 12Z | 1 | 1 | 1 | 1.86 | 100% | +0.02 (one week, no interval) | too few days |
| Spring (Mar to May) | 5 | low | Plain average | 1 | 1 | 1 | 2.88 | 0% | -1.00 (one week, no interval) | too few days |
| Spring (Mar to May) | 5 | low | Best single source | 1 | 1 | 1 | 1.40 | 100% | +0.48 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 1 | high | Our forecast | 1 | 1 | 1 | 0.73 | 100% |  |  |
| Winter (Dec to Feb) | 1 | high | NBM | 1 | 1 | 1 | 0.70 | 100% | +0.03 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 1 | high | NBM 12Z | 1 | 1 | 1 | 0.70 | 100% | +0.03 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 1 | high | Plain average | 1 | 1 | 1 | 0.96 | 100% | -0.22 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 1 | high | Best single source | 1 | 1 | 1 | 0.70 | 100% | +0.03 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 1 | low | Our forecast | 2 | 2 | 2 | 1.56 | 100% |  |  |
| Winter (Dec to Feb) | 1 | low | NBM | 2 | 2 | 2 | 1.84 | 100% | -0.28 (-0.63 to +0.06) | too few days |
| Winter (Dec to Feb) | 1 | low | NBM 12Z | 2 | 2 | 2 | 1.84 | 100% | -0.28 (-0.63 to +0.06) | too few days |
| Winter (Dec to Feb) | 1 | low | Plain average | 2 | 2 | 2 | 1.07 | 100% | +0.48 (+0.22 to +0.74) | too few days |
| Winter (Dec to Feb) | 1 | low | Best single source | 2 | 2 | 2 | 1.00 | 100% | +0.56 (+0.11 to +1.00) | too few days |
| Winter (Dec to Feb) | 2 | high | Our forecast | 1 | 1 | 1 | 1.02 | 100% |  |  |
| Winter (Dec to Feb) | 2 | high | NBM | 1 | 1 | 1 | 1.54 | 100% | -0.53 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 2 | high | NBM 12Z | 1 | 1 | 1 | 1.54 | 100% | -0.53 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 2 | high | Plain average | 1 | 1 | 1 | 0.97 | 100% | +0.05 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 2 | high | Best single source | 1 | 1 | 1 | 0.90 | 100% | +0.12 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 2 | low | Our forecast | 2 | 2 | 1 | 0.70 | 100% |  |  |
| Winter (Dec to Feb) | 2 | low | NBM | 2 | 2 | 1 | 1.49 | 100% | -0.80 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 2 | low | NBM 12Z | 2 | 2 | 1 | 1.22 | 100% | -0.52 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 2 | low | Plain average | 2 | 2 | 1 | 0.54 | 100% | +0.15 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 2 | low | Best single source | 2 | 2 | 1 | 1.60 | 100% | -0.90 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 3 | high | Our forecast | 1 | 1 | 1 | 1.72 | 100% |  |  |
| Winter (Dec to Feb) | 3 | high | NBM | 1 | 1 | 1 | 2.93 | 0% | -1.21 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 3 | high | NBM 12Z | 1 | 1 | 1 | 3.49 | 0% | -1.77 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 3 | high | Plain average | 1 | 1 | 1 | 1.92 | 100% | -0.20 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 3 | high | Best single source | 1 | 1 | 1 | 2.60 | 0% | -0.88 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 3 | low | Our forecast | 1 | 1 | 1 | 0.81 | 100% |  |  |
| Winter (Dec to Feb) | 3 | low | NBM | 1 | 1 | 1 | 1.04 | 100% | -0.23 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 3 | low | NBM 12Z | 1 | 1 | 1 | 1.04 | 100% | -0.23 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 3 | low | Plain average | 1 | 1 | 1 | 0.10 | 100% | +0.71 (one week, no interval) | too few days |
| Winter (Dec to Feb) | 3 | low | Best single source | 1 | 1 | 1 | 1.60 | 100% | -0.79 (one week, no interval) | too few days |

## Days left out

Each row left out has one reason, the first that applies in this order: station value, hourly temperatures, window, then each forecast in turn.

- **A**: NBM: bulletin name of the station not confirmed (23,247)
- **B**: station has no hourly temperatures (9,552)
- **C**: extreme outside NBM's window (4,588)
- **D**: NBM: bulletin not saved (3,714)
- **E**: Our forecast: no forecast (1,756)
- **F**: no station value (768)
- **G**: under 22 hourly temperatures (56)
- **H**: NBM 12Z: bulletin not saved (11)

| Day | Value | Asked | Counted | A | B | C | D | E | F | G | H |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | high | 5463 | 1 | 3181 | 1194 | 268 | 494 | 219 | 96 | 7 | 3 |
| 1 | low | 5463 | 3 | 2665 | 1194 | 879 | 438 | 181 | 96 | 7 | 0 |
| 2 | high | 5463 | 1 | 3169 | 1194 | 268 | 492 | 233 | 96 | 7 | 3 |
| 2 | low | 5463 | 3 | 2658 | 1194 | 879 | 437 | 189 | 96 | 7 | 0 |
| 3 | high | 5463 | 1 | 3157 | 1194 | 268 | 491 | 246 | 96 | 7 | 3 |
| 3 | low | 5463 | 2 | 2648 | 1194 | 879 | 437 | 200 | 96 | 7 | 0 |
| 5 | high | 5463 | 0 | 3133 | 1194 | 268 | 490 | 273 | 96 | 7 | 2 |
| 5 | low | 5463 | 1 | 2636 | 1194 | 879 | 435 | 215 | 96 | 7 | 0 |

| Station | Value | Asked | Counted | A | B | C | D | E | F | G | H |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1021830 | high | 2428 | 0 | 2146 | 0 | 136 | 0 | 138 | 4 | 4 | 0 |
| 1021830 | low | 2428 | 0 | 1828 | 0 | 472 | 0 | 120 | 4 | 4 | 0 |
| 1026271 | high | 2428 | 0 | 2190 | 0 | 72 | 0 | 142 | 20 | 4 | 0 |
| 1026271 | low | 2428 | 0 | 1696 | 0 | 604 | 0 | 104 | 20 | 4 | 0 |
| 1064324 | high | 2428 | 0 | 0 | 2364 | 0 | 0 | 0 | 64 | 0 | 0 |
| 1064324 | low | 2428 | 0 | 0 | 2364 | 0 | 0 | 0 | 64 | 0 | 0 |
| 1068134 | high | 2428 | 3 | 0 | 0 | 224 | 1967 | 131 | 88 | 4 | 11 |
| 1068134 | low | 2428 | 9 | 0 | 0 | 472 | 1747 | 108 | 88 | 4 | 0 |
| 1100031 | high | 2428 | 0 | 2158 | 0 | 92 | 0 | 138 | 36 | 4 | 0 |
| 1100031 | low | 2428 | 0 | 1782 | 0 | 496 | 0 | 110 | 36 | 4 | 0 |
| 1108395 | high | 2428 | 0 | 2082 | 0 | 80 | 0 | 138 | 124 | 4 | 0 |
| 1108395 | low | 2428 | 0 | 1713 | 0 | 468 | 0 | 119 | 124 | 4 | 0 |
| 1126146 | high | 2428 | 0 | 0 | 2412 | 0 | 0 | 0 | 16 | 0 | 0 |
| 1126146 | low | 2428 | 0 | 0 | 2412 | 0 | 0 | 0 | 16 | 0 | 0 |
| 1163781 | high | 2428 | 0 | 2138 | 0 | 116 | 0 | 142 | 28 | 4 | 0 |
| 1163781 | low | 2428 | 0 | 1856 | 0 | 420 | 0 | 120 | 28 | 4 | 0 |
| 1183001 | high | 2428 | 0 | 1926 | 0 | 352 | 0 | 142 | 4 | 4 | 0 |
| 1183001 | low | 2428 | 0 | 1732 | 0 | 584 | 0 | 104 | 4 | 4 | 0 |

| Season | Value | Asked | Counted | A | B | C | D | E | F | G | H |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Autumn (Sep to Nov) | high | 6552 | 0 | 3236 | 1412 | 324 | 465 | 971 | 144 | 0 | 0 |
| Autumn (Sep to Nov) | low | 6552 | 0 | 2451 | 1412 | 1380 | 380 | 785 | 144 | 0 | 0 |
| Spring (Mar to May) | high | 5508 | 0 | 3448 | 1200 | 160 | 584 | 0 | 84 | 28 | 4 |
| Spring (Mar to May) | low | 5508 | 4 | 3044 | 1200 | 608 | 540 | 0 | 84 | 28 | 0 |
| Summer (Jun to Aug) | high | 3312 | 0 | 2136 | 732 | 32 | 348 | 0 | 64 | 0 | 0 |
| Summer (Jun to Aug) | low | 3312 | 0 | 2016 | 732 | 168 | 332 | 0 | 64 | 0 | 0 |
| Winter (Dec to Feb) | high | 6480 | 3 | 3820 | 1432 | 556 | 570 | 0 | 92 | 0 | 7 |
| Winter (Dec to Feb) | low | 6480 | 5 | 3096 | 1432 | 1360 | 495 | 0 | 92 | 0 | 0 |

## Chance of a wet day (reported, not ranked)

Brier score of our own chance of 1.0 mm (0.04 in) or more, on the station days above that have a gauge total. Lower is better.

| Day | Station days | Brier score |
|---|---:|---:|
| 1 | 3 | 0.000 |
| 2 | 3 | 0.000 |
| 3 | 2 | 0.000 |
| 5 | 1 | 0.000 |

No number for NBM: its chances are for 0.01 in (0.25 mm) in 12 hours ending 00 or 12 UTC, the gauge here gives one total per climate day, and the rules do not say how to turn one into the other.

## Sources

- Our forecast: Weather data by Open-Meteo.com, CC BY 4.0
- NBM: NOAA, public domain
- NBM 12Z: NOAA, public domain
- Plain average: Weather data by Open-Meteo.com, CC BY 4.0
- Best single source: Weather data by Open-Meteo.com, CC BY 4.0
- Station values: Environment and Climate Change Canada
- NBM columns and windows: https://vlab.noaa.gov/web/mdl/nbm-textcard-v5.0
