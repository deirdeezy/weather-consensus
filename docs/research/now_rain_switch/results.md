FAIL

## Registered Rain switch, 14 December 2026

| Gate | Sample | Result | Mark |
| :-: | :-: | :-: | :-: |
| 1a | Kitimat | 13/13 regression checks | PASS |
| 1b | Kitimat | 0/5 switches with a depth rise at the limit or above (4 distinct hours) | PASS |
| 2a | 2024-25 | 6 rain corrections vs 0 snow losses | PASS |
| 2b | 2024-25 | 0/397 snow calls lost (0.00%) | PASS |
| 2a | 2025-26 | 0 rain corrections vs 0 snow losses | FAIL |
| 2b | 2025-26 | 0/688 snow calls lost (0.00%) | PASS |

Gate 2a requires a strict win in each winter. A tie fails. Gate 2b allows at most 3% loss per winter.

## Counts and exclusions

Kitimat Forest Ave (1064324), UTC. From the 27 November archive start, the log covers 28 November 05:10 to 14 December 17:11. 901 issues, 84 repeats removed, 817 first observations. Of these, 574 were dry, 201 had another falling phase and 42 had measured precipitation with baseline Snow. The 15:55 repeat counts only in 1a. The two December storms used to design R are regression checks.

The replay uses each publication's Git tree for minute provenance, completed hours and paired pulls. It recalculates 30 older wet-bulbs from minute air and humidity using the shipped fallback, including 12 December 22:55. Snow depth is used only for scoring. The limit is a rise of 1 cm [0.4 in] in either the observation hour or the following hour.

Terrace A (1068134), 1 November to 31 March UTC. Absent hours, unknown descriptions and dry hours are excluded from phase scoring. The light-snow classes count snow, flurries or ice pellets without rain or drizzle as snow. Rain or drizzle without a snow term counts as rain. Mixed descriptions earn no correction. Hourly wet-bulb uses station air and humidity without rounding.

| Winter | Hours | Absent | NA | Dry | Precipitation | True snow | True snow called Snow |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 2024-25 | 3624 | 2 | 1208 | 1021 | 1393 | 412 | 397 |
| 2025-26 | 3624 | 7 | 829 | 873 | 1915 | 716 | 688 |

| Winter | Precipitation missing Tw | Baseline Snow | Air above freezing | Under 5 valid | Wet model missing snowfall | Switched |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 2024-25 | 0 | 504 | 119 | 0 | 38 | 6 |
| 2025-26 | 0 | 812 | 195 | 0 | 176 | 0 |

The last two model checks count hours with baseline Snow and air above 0 °C [32 °F]. A wet model needs an explicit zero for snowfall. The airport test omits gauges and codes. Every hour with positive air still needs a strict wet majority among at least five valid precipitation readings. Wet starts at 0.2 mm [0.008 in].

## Kitimat switches, report only

Times are December UTC. Gauge pairs show bucket / weighing in mm [in], first over ten minutes and then for the two completed hours, older first. Depth in cm [in] runs from the start of the observation hour through the next two hour ends.

| Observed | Issued | Air °C [°F] | 10 min | Older hour | Latest hour | Depth |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 09T20:12 | 20:13:06 | 0.5 [32.90] | 0.8 [0.031] / 0.8 [0.031] | 2.8 [0.110] / 2.6 [0.102] | 4.4 [0.173] / 5 [0.197] | ? → 0 [0.000] → 0 [0.000] |
| 14T12:55 | 12:56:19 | 0.1 [32.18] | 0.4 [0.016] / 0.3 [0.012] | 2.6 [0.102] / 3.9 [0.154] | 2.2 [0.087] / 3.3 [0.130] | 8 [3.150] → 8 [3.150] → 8 [3.150] |
| 14T14:55 | 14:56:27 | 0.1 [32.18] | 0.2 [0.008] / 0.1 [0.004] | 2.2 [0.087] / 3.3 [0.130] | 2.4 [0.094] / 1.6 [0.063] | 8 [3.150] → 8 [3.150] → 8 [3.150] |
| 14T15:09 | 15:10:59 | 0.1 [32.18] | 0.2 [0.008] / 0 [0.000] | 2.4 [0.094] / 1.6 [0.063] | 1.2 [0.047] / 0.5 [0.020] | 8 [3.150] → 8 [3.150] → 7 [2.756] |
| 14T15:58 | 15:59:02 | 0.2 [32.36] | 0 [0.000] / 0.1 [0.004] | 2.4 [0.094] / 1.6 [0.063] | 1.2 [0.047] / 0.5 [0.020] | 8 [3.150] → 8 [3.150] → 7 [2.756] |

The question mark is the 9 December 20:00 starting depth. Its archived zero has QA 0. The 21:00 and 22:00 readings both passed QA at 0 cm [0 in]. No nonnegative starting depth can rise to zero, so this case is decidable without imputing a value.

Model entries show precipitation in mm [in] / snowfall in cm [in] / weather code at the forecast hour ending UTC. Columns follow the deterministic pool.

| Observed | End | IFS | AIFS | GFS | GEM | ICON | UK | JMA | CMA | MF |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 09T20:12 | 20:00 | 3.9 [0.154] / 0 [0.000] / 81 | 4.98 [0.196] / 0 [0.000] / 81 | 7.1 [0.280] / 0 [0.000] / 63 | 4.5 [0.177] / 0 [0.000] / 63 | 5.5 [0.217] / 0 [0.000] / 65 | 6 [0.236] / 0 [0.000] / 63 | 4.75 [0.187] / 0 [0.000] / 63 | 4 [0.157] / 0 [0.000] / 81 | 5.8 [0.228] / 0 [0.000] / 63 |
| 14T12:55 | 13:00 | 1.2 [0.047] / 0 [0.000] / 55 | 1.73 [0.068] / 0 [0.000] / 80 | 7.5 [0.295] / 0 [0.000] / 63 | 1.3 [0.051] / 0 [0.000] / 80 | 6.7 [0.264] / 0 [0.000] / 65 | 4.8 [0.189] / 0 [0.000] / 63 | 1.48 [0.058] / 0 [0.000] / 61 | 0.93 [0.037] / 0 [0.000] / 53 | 5.9 [0.232] / 0 [0.000] / 63 |
| 14T14:55 | 15:00 | 1.5 [0.059] / 0 [0.000] / 80 | 1.95 [0.077] / 0 [0.000] / 80 | 0.7 [0.028] / 0 [0.000] / 53 | 1.7 [0.067] / 0 [0.000] / 61 | 0.6 [0.024] / 0 [0.000] / 80 | 0.1 [0.004] / 0 [0.000] / 51 | 1.48 [0.058] / 0 [0.000] / 61 | 1.1 [0.043] / 0 [0.000] / 55 | 1.9 [0.075] / 0 [0.000] / 61 |
| 14T15:09 | 15:00 | 1.5 [0.059] / 0 [0.000] / 80 | 1.95 [0.077] / 0 [0.000] / 80 | 0.7 [0.028] / 0 [0.000] / 53 | 1.7 [0.067] / 0 [0.000] / 61 | 0.6 [0.024] / 0 [0.000] / 80 | 0.1 [0.004] / 0 [0.000] / 51 | 1.48 [0.058] / 0 [0.000] / 61 | 1.1 [0.043] / 0 [0.000] / 55 | 1.9 [0.075] / 0 [0.000] / 61 |
| 14T15:58 | 16:00 | 0.3 [0.012] / 0 [0.000] / 51 | 1.95 [0.077] / 0 [0.000] / 80 | 0.4 [0.016] / 0 [0.000] / 51 | 0.1 [0.004] / 0 [0.000] / 51 | 0.7 [0.028] / 0 [0.000] / 80 | 0.3 [0.012] / 0 [0.000] / 51 | 1.48 [0.058] / 0 [0.000] / 61 | 0.5 [0.020] / 0 [0.000] / 53 | 0.5 [0.020] / 0 [0.000] / 53 |

## Terrace A, report only

All six switches came from one six-hour period. The second winter had no switches.

| Hour ending UTC | Weather description | Valid precipitation models |
| :-: | :-: | :-: |
| 2024-12-21 02:00 | Rain,Fog | 6 |
| 2024-12-21 03:00 | Rain,Fog | 6 |
| 2024-12-21 04:00 | Rain,Fog | 6 |
| 2024-12-21 05:00 | Rain,Fog | 6 |
| 2024-12-21 06:00 | Rain,Fog | 6 |
| 2024-12-21 07:00 | Rain,Fog | 6 |

Counts include descriptions with more than one term.

| Winter | Term | Hours | Baseline Snow | Switched to Rain |
| :-: | :-: | :-: | :-: | :-: |
| 2024-25 | Freezing Rain | 17 | 17 | 0 |
| 2024-25 | Freezing Drizzle | 11 | 11 | 0 |
| 2024-25 | Ice Pellets | 2 | 2 | 0 |
| 2025-26 | Freezing Rain | 18 | 18 | 0 |
| 2025-26 | Freezing Drizzle | 11 | 11 | 0 |
| 2025-26 | Ice Pellets | 0 | 0 | 0 |

Missing lead-one model values in all UTC hours. The last column counts wet predictions without a snowfall amount. One hour can affect several models.

| Winter | Model | Missing precipitation | Missing snowfall | Wet missing snowfall |
| :-: | :-: | :-: | :-: | :-: |
| 2024-25 | IFS | 3624 | 3624 | 0 |
| 2024-25 | AIFS | 2611 | 3624 | 396 |
| 2024-25 | GFS | 0 | 858 | 399 |
| 2024-25 | GEM | 0 | 0 | 0 |
| 2024-25 | ICON | 0 | 0 | 0 |
| 2024-25 | UK | 965 | 965 | 0 |
| 2024-25 | JMA | 0 | 0 | 0 |
| 2024-25 | CMA | 0 | 0 | 0 |
| 2024-25 | MF | 0 | 0 | 0 |
| 2025-26 | IFS | 0 | 144 | 22 |
| 2025-26 | AIFS | 0 | 3624 | 1987 |
| 2025-26 | GFS | 0 | 0 | 0 |
| 2025-26 | GEM | 0 | 0 | 0 |
| 2025-26 | ICON | 0 | 0 | 0 |
| 2025-26 | UK | 0 | 0 | 0 |
| 2025-26 | JMA | 0 | 0 | 0 |
| 2025-26 | CMA | 294 | 294 | 0 |
| 2025-26 | MF | 0 | 0 | 0 |

## Reproduction

Run `uv run python backend/scripts/now_rain_switch.py` with the local data history at `1df0ba94c025ac38305ed3cc1bee6e6294e0907c` and the original `data/cache/now_snow` and `data/cache/snow_depth/om/1068134` files. [Registration](../../ALGORITHM.md). Data Source: Environment and Climate Change Canada. Weather data by Open-Meteo.com (CC BY 4.0).
