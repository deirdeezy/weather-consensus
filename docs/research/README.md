# Research

Studies behind the build plan. Each report leads with its answer; scripts and tables sit in the folder named after it. Reports written by ChatGPT (28 Nov 2026) carry a review note at the top saying what was reproduced and what to read with care.

| Report | Question | Scripts and data |
| --- | --- | --- |
| `HOURLY_AND_CONDITIONS.md` | Truth sources, model variables and design for hourly values and conditions | |
| `NOW_STATIONS.md` | Which nearby stations can feed "now", and how to blend them | `now_stations/` |
| `HOURLY_TESTS.md` | Does the hourly beta beat the raw median? Rain-chance calibration, station wind fit | `hourly_tests/` |
| `GOES_CLOUD.md` | Is GOES-18 cloud good enough to verify sky conditions? | `goes_cloud/` |
| [Sky scoring](../ALGORITHM.md) ("Sky scoring" section; [owner summary](sky_scoring/OWNER_SUMMARY.md)) | Which models are right about cloud and sun at each place, is "sunny breaks possible" earned, and how far above the median can sky accuracy go (phase 2, tested on 2026)? | `backend/scripts/sky_backtest.py`, `sky_models.py`, `sky_experiments.py`; output in `sky_scoring/` |
| `GOES_CLOUD_MODELS.md` | Archived model cloud and derived conditions against GOES and the station | `goes_cloud/` |
| [Daily condition verification](../handoff/41-overall-weather.md) | Can independent observations verify the issued daily word and wind? | [Scorer, preliminary pilot and pre-registration](overall_weather/) |
| `RAIN_CHANCE.md` | Better chance of rain for days 10 to 14 | `rain_chance/` |
| `FIXED_RUNS_AND_CLIMATE_DAY.md` | Fixed 00 UTC runs vs Previous Runs; the climate-day boundary | `batch2/` |
| `ANNUAL_REPLAY.md` | Reproduce the Tested card from its inputs | `batch2/annual_pilot.py` |
| `CLIMATE_DAY_SWITCHES.md` | Effect of `--freshest-day` and `--hour-ending-rain` on the backtest | `climate_day/` |
| `RETENTION.md` | Compact old pulls on the `data` branch? | `retention/`, `backend/scripts/retain.py` |
| `PLACES_LOCATION.md` | Can one station's calibration serve another place? | `places_location/` |
| [No-station forecasts](../handoff/37-40-no-station.md) | Can neighbours' corrections serve a place with no station? Audit and pre-registered winter replay: not adopted (owner, 30 Nov 2026) | [Study, audit and winter replay](no_station/) (inputs on branch `audit/37-40`) |
| `PLACES_SCALING.md` | Cost of serving many places in Canada and the US | `places_location/place_scaling.py` |
| [Terrace truth station](terrace_station/REPORT.md) | Recheck (3 Dec 2026): can any station near Terrace be truth? Terrace A archive under OGL – Canada, owner decision pending | `terrace_station/` |
| `PLACES_SOURCES.md` | Provider terms, prices, iPhone location rules (as read 28 Nov 2026) | |
| `BRAVO_WEATHER.md` | A similar multi-model app (Dec 2026): data, method, price, privacy, and ideas worth borrowing | |
| `ECCC_CITYPAGE_DISCOVERY.md` | To-do #54: how to find new ECCC city page files without folder listings (MSC usage policy); no route passes yet, owner options | |
| `WORLD_MODE.md` | Feasibility of $0 "world mode": nightly trust map on an always-on home Mac + direct phone calls to Open-Meteo | |
| `BC_WIDE_STAGE1.md` | Any BC place, Stage 1: every place-file field, the one Open-Meteo call, the porting plan with parity tests, "Right now" station rule, alerts | `backend/scripts/parity_fixtures.py` (to be written) |
| `BC_TRUTH_SOURCES.md` | Open truth for sky, rain, snow, fog and feel at any BC point with no station; methods for places with no history; ranked next steps | |
| `replay/` | Saver for past 00 UTC forecast runs from our own Open-Meteo server (12 places and BC stations, about three months back) | `backend/scripts/replay_archive.py` |
| `rain_amount/` | Correcting a lasting too-wet habit in daily rain amounts (pre-registered 18 Dec 2026): FAIL, 14% closer on average but worse on heavy and cold days; nothing ships | `backend/scripts/rain_amount.py` |
| `rain_amount/` (version two) | Trim ordinary rain days only, leave heavy and cold forecasts alone: PASS on 11 unseen BC stations over two winters, average miss 5.1% lower; not shipped, owner decides | `backend/scripts/rain_amount_v2.py` |
| `rainmap/` | Rain or dry scored against ECCC's saved rain maps, 12 Nov to 18 Dec 2026, report only: map and gauge agree near gauges, untested far from one; 18 days at Lakelse Lake and MK Bay | `backend/scripts/rainmap_score.py` |
| `recent_accuracy/` | Our live record, last 30 days, report only: next-day lows miss most and run too cold at Kitimat; too few cold days to judge warm highs | `backend/scripts/recent_accuracy.py` |
| `case_dec2026/` | Two Kitimat days, 12 and 16 Dec 2026, report only: snow day called right and a little low; 12 Dec numbers close, words wrong | `backend/scripts/case_dec2026.py` |
| `snow_depth/` | Snow depth from each model's own snowfall (pre-registered 12 Dec 2026, amended to 12 stations on the 06 to 06 UTC day): FAIL, keep the shipped depth; Kitimat and precipitation misses report only | `backend/scripts/snow_depth.py` |
| `cold_lows/` | Easing the habit fix on freezing lows (pre-registered 19 Dec 2026): FAIL on 11 unseen BC stations, miss 2.093 to 2.119 C on freezing nights and worse on truly cold nights; helped Kitimat and Squamish only on data used to pick it; nothing ships | `backend/scripts/cold_lows.py` |
| `upper_air_phase/` | Rain or snow near freezing using 925 hPa temperature (pre-registered 19 Dec 2026): FAIL on 20 unseen stations, score 79.2 to 78.0; helped the three development stations by 5.4 points but cost snow hours elsewhere; nothing ships | `backend/scripts/upper_air_phase.py` |
| `bc_wide/` | Does our weighting work across BC stations with about three months of history (pre-registered 19 Dec 2026): FAIL overall at 87 stations. Highs pass (miss 11.1% lower). Lows 14.1% lower but better at 65 of 87 stations, one short of three quarters; borrowing a neighbour's lows made them worse | `backend/scripts/bc_wide.py` |
| `cold_lows/` (coastal mountain valleys) | Easing the habit fix on freezing lows in BC coastal mountain valleys (pre-registered 19 Dec 2026): PASS on four unseen stations (Bella Coola, Pemberton, Hope, Agassiz): miss on freezing nights 2.501 to 2.151 C, all four better; shipped 19 Dec 2026 at Kitimat and Squamish | `backend/scripts/cold_lows_valleys.py` |
| `scoreboard/` | Are we closer to the station than NOAA's NBM, the plain average and the best single source (rules of 25 Dec 2026)? First two-year replay at 12 BC stations: closer on days 1, 2, 3 and 5; not for public quoting until 90 live days are scored | `backend/scripts/scoreboard.py`, `nbe.py`; station names in `config/nbm_stations.csv` |
| `CHATGPT_HANDOFF.md` | ChatGPT's tracker for the six studies, kept as a record | |

Run any script from the repo root with `uv run python docs/research/<folder>/<script>.py`. Downloads go to the git-ignored `data/cache/`. Airport station reports (NAV CANADA) are internal validation only: never committed.
