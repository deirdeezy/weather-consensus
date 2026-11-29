# Climate-day switches: freshest day and hour-ending rain

**Recommendation: turn on `--freshest-day`; leave `--hour-ending-rain` off.** Owner decision 29 Nov 2026: freshest day on in `backend/ci/nightly.sh`; hour-ending rain off. Both switches were merged from `chatgpt/03-batch2` on 29 Nov 2026, off by default. Numbers below come from `climate_day/climate_day_backtest.py` (full output in `climate_day/output.txt`), on the Kitimat pilot backtest (Forest Ave, scored 1 Jan 2026 on, the same inputs as the Tested card).

## What each switch does

- **`score.py --freshest-day`.** The nightly Previous Runs request ends the day before the issue date (UTC). Yesterday's climate day runs 06 UTC to 06 UTC, so it gets 18 of 24 hours, fails the 22-hour minimum, and drops out of every habit-fix and weight window. The switch requests through the issue date. No station value from the issue date is used (training still stops at yesterday).
- **`score.py --hour-ending-rain`.** Open-Meteo precipitation stamped 06 UTC is the 05 to 06 UTC hour. Today it counts in the next climate day; the switch counts it in the day that closes at 06 UTC. Temperature timing is unchanged. `publish.py` follows the mode recorded in `scores.json`, so the hourly job needs no flag.
- ChatGPT built them as one switch (`--climate-day-fix`); they are split so each can be tested and enabled alone.

## Effect on the backtest

"Today" is production as it runs now: the newest training day removed from each window. The script checks it against production's own per-issue code (largest gap 3.6e-15 on 60 random issues). "Freshest day" equals `backend/scripts/backtest.py` exactly (gap 0): **the committed Tested card has always scored the engine with the freshest day in.**

| Consensus average miss, deg C | Today | Freshest day | Change |
| --- | ---: | ---: | ---: |
| Day 1 high | 1.015 | 1.004 | -0.010 |
| Day 1 low | 1.012 | 1.008 | -0.004 |
| Highs, days 1 to 7 averaged | 1.476 | 1.461 | -0.015 |
| Lows, days 1 to 7 averaged | 1.267 | 1.256 | -0.011 |

- Freshest day: lower miss in all 14 lead and variable cells, by 0.004 to 0.021 deg C (0.01 to 0.04 deg F). Certainty said moves by 0.001 or less; came true by up to 0.018, mostly up. Rain unchanged on average (amount 3.739 mm both ways, single leads within 0.009 mm; chance of rain identical, it uses no window). Small, consistent and expected: the most recent day is the most informative.
- Hour-ending rain: temperature identical. Rain amount miss worse at 6 of 7 leads (average 3.739 to 3.771 mm, +0.9%; 0.147 to 0.148 in), chance-of-rain Brier worse at 5 of 7 (average 0.1391 to 0.1395). This matches ChatGPT's fixed-run result (day 1 +0.059 mm, interval -0.025 to +0.162). The boundary is physically tidier but scores no better against Forest Ave's daily totals.

| Rain, days 1 to 7 averaged | Today | Hour-ending rain |
| --- | ---: | ---: |
| Amount average miss, mm | 3.739 | 3.771 |
| Chance-of-rain Brier | 0.1391 | 0.1395 |

## Cost and risk

- Freshest day: one more day on a 200-day request. By Open-Meteo's published weighting (variables / 10 x days / 14) a call goes from 20.0 to 20.1, about +0.9 weighted calls a night for 9 sources (formula, not measured). No new endpoint.
- The merge proof (fixed clock, offline inputs, 2,509 output files including the published file, scores, logs and backtest) is byte-identical to main with both switches off.

## Limits

- One station, one pilot year, Previous Runs inputs (fixed lead per hour, hour-mixed runs). No intervals were computed for the switch comparison; the freshest-day case rests on 14 of 14 cells moving the same way plus the reason it should.
- Days 8 to 14 are not affected by the freshest-day switch (Single Runs cover the whole day). Hour-ending rain at days 10 to 14 is in `RAIN_CHANCE.md` (normal still favoured).

## Turning on freshest day (done 29 Nov 2026)

1. In `backend/ci/nightly.sh`, add `--freshest-day` to the `score.py` call (the `flags` array; no workflow file change).
2. The first nightly after the change rescores even if already scored that day (`scores.json` records the mode).
3. Rerun this script after a month of live scores to confirm the live record follows the backtest.
