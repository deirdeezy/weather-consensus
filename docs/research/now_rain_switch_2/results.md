FAIL

## Registered Rain switch, second attempt on unseen stations, 14 December 2026

| Gate | Sample | Result | Mark |
| :-: | :-: | :-: | :-: |
| 2a | 2024-25 (pooled) | 0 rain corrections vs 0 snow losses | FAIL |
| 2b | 2024-25 (pooled) | 0/295 snow calls lost (0.00%) | PASS |
| 2a | 2025-26 (pooled) | 1 rain correction vs 0 snow losses | PASS |
| 2b | 2025-26 (pooled) | 0/579 snow calls lost (0.00%) | PASS |

Pre-registered in `docs/ALGORITHM.md` (14 December 2026). Both gates must pass in each winter on Prince Rupert A (1066482) and Smithers A (1077498) pooled. Gate 2a requires strictly more rain corrections than snow losses (a tie fails). Gate 2b allows at most 3% snow calls lost per winter. Kitimat checks 1a and 1b already passed in the first attempt and are unchanged.

## Counts and exclusions

1 November to 31 March UTC in both winters. Absent hours, unknown descriptions (NA) and dry hours are excluded from phase scoring. Classes and hourly wet-bulb match Test 2 of the first attempt: snow, flurries or ice pellets without rain or drizzle count as snow; rain or drizzle without a snow term count as rain; mixed descriptions earn no correction. The airport form of R uses positive air temperature (above 0.0 °C [32.0 °F]), at least 5 valid models, a strict wet majority at 0.2 mm [0.008 in] or more, and explicit zero snowfall on every wet model (no gauges or weather codes).

| Station | Climate ID | ECCC name | Lat | Lon | Elevation |
| :-: | :-: | :-: | :-: | :-: | :-: |
| Prince Rupert A | 1066482 | PRINCE RUPERT | 54.2861 | -130.4447 | 35.4 m [116 ft] |
| Smithers A | 1077498 | SMITHERS A | 54.8253 | -127.1828 | 523.0 m [1716 ft] |

| Winter | Sample | Hours | Absent | NA | Dry | Precipitation | True snow | True snow called Snow |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 2024-25 | Pooled | 7248 | 1521 | 3542 | 722 | 1463 | 300 | 295 |
| 2024-25 | Prince Rupert A | 3624 | 0 | 2492 | 63 | 1069 | 23 | 23 |
| 2024-25 | Smithers A | 3624 | 1521 | 1050 | 659 | 394 | 277 | 272 |
| 2025-26 | Pooled | 7248 | 1515 | 3139 | 619 | 1975 | 588 | 579 |
| 2025-26 | Prince Rupert A | 3624 | 0 | 2230 | 49 | 1345 | 177 | 174 |
| 2025-26 | Smithers A | 3624 | 1515 | 909 | 570 | 630 | 411 | 405 |

| Winter | Sample | Precipitation missing Tw | Baseline Snow | Air above freezing | Under 5 valid | Wet model missing snowfall | Switched |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 2024-25 | Pooled | 0 | 351 | 79 | 0 | 28 | 0 |
| 2024-25 | Prince Rupert A | 0 | 47 | 39 | 0 | 16 | 0 |
| 2024-25 | Smithers A | 0 | 304 | 40 | 0 | 12 | 0 |
| 2025-26 | Pooled | 0 | 736 | 225 | 0 | 170 | 1 |
| 2025-26 | Prince Rupert A | 0 | 284 | 163 | 0 | 133 | 0 |
| 2025-26 | Smithers A | 0 | 452 | 62 | 0 | 37 | 1 |

## Each station alone, report only

Report only; the pass rule uses the two stations pooled per winter.

| Winter | Station | 2a (rain vs snow loss) | 2b (snow calls lost) |
| :-: | :-: | :-: | :-: |
| 2024-25 | Prince Rupert A | 0 rain vs 0 snow (FAIL) | 0/23 (0.00%, PASS) |
| 2024-25 | Smithers A | 0 rain vs 0 snow (FAIL) | 0/272 (0.00%, PASS) |
| 2025-26 | Prince Rupert A | 0 rain vs 0 snow (FAIL) | 0/174 (0.00%, PASS) |
| 2025-26 | Smithers A | 1 rain vs 0 snow (PASS) | 0/405 (0.00%, PASS) |

All switched hours (air and wet-bulb in °C [°F]):

| Winter | Station | Hour ending UTC | Weather description | Air °C [°F] | Tw °C [°F] | Valid models | Outcome |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 2025-26 | Smithers A | 2025-12-04 00:00 | Rain | 0.2 [32.4] | -0.10 [31.83] | 9 | rain |

## Freezing precipitation and pellets, report only

Counts include descriptions with more than one term.

| Winter | Sample | Term | Hours | Baseline Snow | Switched to Rain |
| :-: | :-: | :-: | :-: | :-: | :-: |
| 2024-25 | Pooled | Freezing Rain | 1 | 1 | 0 |
| 2024-25 | Pooled | Freezing Drizzle | 0 | 0 | 0 |
| 2024-25 | Pooled | Ice Pellets | 0 | 0 | 0 |
| 2024-25 | Prince Rupert A | Freezing Rain | 0 | 0 | 0 |
| 2024-25 | Prince Rupert A | Freezing Drizzle | 0 | 0 | 0 |
| 2024-25 | Prince Rupert A | Ice Pellets | 0 | 0 | 0 |
| 2024-25 | Smithers A | Freezing Rain | 1 | 1 | 0 |
| 2024-25 | Smithers A | Freezing Drizzle | 0 | 0 | 0 |
| 2024-25 | Smithers A | Ice Pellets | 0 | 0 | 0 |
| 2025-26 | Pooled | Freezing Rain | 5 | 5 | 0 |
| 2025-26 | Pooled | Freezing Drizzle | 1 | 1 | 0 |
| 2025-26 | Pooled | Ice Pellets | 1 | 1 | 0 |
| 2025-26 | Prince Rupert A | Freezing Rain | 5 | 5 | 0 |
| 2025-26 | Prince Rupert A | Freezing Drizzle | 0 | 0 | 0 |
| 2025-26 | Prince Rupert A | Ice Pellets | 0 | 0 | 0 |
| 2025-26 | Smithers A | Freezing Rain | 0 | 0 | 0 |
| 2025-26 | Smithers A | Freezing Drizzle | 1 | 1 | 0 |
| 2025-26 | Smithers A | Ice Pellets | 1 | 1 | 0 |

## Missing snowfall by model and span, report only

Lead-1 Open-Meteo Previous Runs precipitation and snowfall in all 3,624 UTC hours per winter. Wet missing snowfall counts hours where a model had 0.2 mm [0.008 in] or more precipitation and no snowfall value.

| Winter | Station | Model | Missing precipitation | Missing snowfall | Wet missing snowfall | Missing snowfall span (UTC) |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 2024-25 | Prince Rupert A | IFS | 3624 | 3624 | 0 | all (2024-11-01 00:00 to 2025-03-31 23:00) |
| 2024-25 | Prince Rupert A | AIFS | 2611 | 3624 | 528 | all (2024-11-01 00:00 to 2025-03-31 23:00) |
| 2024-25 | Prince Rupert A | GFS | 0 | 858 | 424 | 2024-11-01 00:00 to 2024-12-06 17:00 |
| 2024-25 | Prince Rupert A | GEM | 0 | 0 | 0 | none |
| 2024-25 | Prince Rupert A | ICON | 0 | 0 | 0 | none |
| 2024-25 | Prince Rupert A | UK | 965 | 965 | 0 | 5 spans (2024-11-12 20:00 to 2025-03-21 11:00) |
| 2024-25 | Prince Rupert A | JMA | 0 | 0 | 0 | none |
| 2024-25 | Prince Rupert A | CMA | 0 | 0 | 0 | none |
| 2024-25 | Prince Rupert A | MF | 0 | 0 | 0 | none |
| 2024-25 | Smithers A | IFS | 3624 | 3624 | 0 | all (2024-11-01 00:00 to 2025-03-31 23:00) |
| 2024-25 | Smithers A | AIFS | 2611 | 3624 | 174 | all (2024-11-01 00:00 to 2025-03-31 23:00) |
| 2024-25 | Smithers A | GFS | 0 | 858 | 143 | 2024-11-01 00:00 to 2024-12-06 17:00 |
| 2024-25 | Smithers A | GEM | 0 | 0 | 0 | none |
| 2024-25 | Smithers A | ICON | 0 | 0 | 0 | none |
| 2024-25 | Smithers A | UK | 965 | 965 | 0 | 5 spans (2024-11-12 20:00 to 2025-03-21 11:00) |
| 2024-25 | Smithers A | JMA | 0 | 0 | 0 | none |
| 2024-25 | Smithers A | CMA | 0 | 0 | 0 | none |
| 2024-25 | Smithers A | MF | 0 | 0 | 0 | none |
| 2025-26 | Prince Rupert A | IFS | 0 | 144 | 38 | 2026-03-26 00:00 to 2026-03-31 23:00 |
| 2025-26 | Prince Rupert A | AIFS | 0 | 3624 | 2077 | all (2025-11-01 00:00 to 2026-03-31 23:00) |
| 2025-26 | Prince Rupert A | GFS | 0 | 0 | 0 | none |
| 2025-26 | Prince Rupert A | GEM | 0 | 0 | 0 | none |
| 2025-26 | Prince Rupert A | ICON | 0 | 0 | 0 | none |
| 2025-26 | Prince Rupert A | UK | 0 | 0 | 0 | none |
| 2025-26 | Prince Rupert A | JMA | 0 | 0 | 0 | none |
| 2025-26 | Prince Rupert A | CMA | 294 | 294 | 0 | 2026-01-21 22:00 to 2026-02-03 03:00 |
| 2025-26 | Prince Rupert A | MF | 0 | 0 | 0 | none |
| 2025-26 | Smithers A | IFS | 0 | 144 | 10 | 2026-03-26 00:00 to 2026-03-31 23:00 |
| 2025-26 | Smithers A | AIFS | 0 | 3624 | 1075 | all (2025-11-01 00:00 to 2026-03-31 23:00) |
| 2025-26 | Smithers A | GFS | 0 | 0 | 0 | none |
| 2025-26 | Smithers A | GEM | 0 | 0 | 0 | none |
| 2025-26 | Smithers A | ICON | 0 | 0 | 0 | none |
| 2025-26 | Smithers A | UK | 0 | 0 | 0 | none |
| 2025-26 | Smithers A | JMA | 0 | 0 | 0 | none |
| 2025-26 | Smithers A | CMA | 294 | 294 | 0 | 2026-01-21 22:00 to 2026-02-03 03:00 |
| 2025-26 | Smithers A | MF | 0 | 0 | 0 | none |

## Reproduction and API usage

Fresh Open-Meteo Previous Runs fetch logged 36 calls and 77.66 weighted calls (from `X-RateLimit-Cost` headers; limit 400 weighted calls).

Run `uv run python backend/scripts/now_rain_switch.py --test unseen --fetch` then `uv run python backend/scripts/now_rain_switch.py --test unseen`. [Registration](../../ALGORITHM.md). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. Weather data by Open-Meteo.com (CC BY 4.0).
