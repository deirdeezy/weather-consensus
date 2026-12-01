# Winter 2025-26 no-station replay: pre-registration

This plan was committed and pushed before any winter observation, forecast or analysis was fetched. Every rule below is fixed. Anything changed after data is seen is reported as a deviation, with results before and after the change.

The replay asks one question: does the half-strength terrain correction (the step 37 to 40 candidate for places with no station) beat the plain model mean in a season it was never tuned on?

## 1. Dates
- Warm-up: 1 September to 30 November 2025 (91 days). Used only to train trailing corrections. Never scored.
- Test: 1 December 2025 to 28 February 2026 (90 days). Every reported number comes from these days.
- Pad: 1 March 2026, so the last climate day is complete.
- Analogue donor features use the plain mean of the day 1 forecasts up to 20 November 2025, 11 days before the first test day, the same gap as summer.

## 2. Stations
- Candidates: the 21 stations of the summer study (`study.STATIONS`), including Yoho Park, which summer excluded.
- Inclusion rule: a station is included only if its official daily record, after the summer flag rules (`prepare.station`), has both the high and the low on at least 80% of days in the warm-up and at least 80% of days in the test period.
- The rule is applied to the free ECCC and NOAA daily records before any Open-Meteo forecast is fetched. A station that fails is not fetched, is not a donor and is not scored. The result is written to `results/included.csv`.
- Truth: ECCC climate-daily in Canada (MSC-operated stations only, checked against the ECCC station list), NOAA GHCN-Daily in the US. Kitimat uses Kitimat Forest Ave (1064324), as in summer.
- Rain is scored only at included stations whose precipitation record has at least 80% of days in both periods.

## 3. Forecasts and analyses
- Open-Meteo Previous Runs API, the nine models of `config/sources.json` `deterministic_pool`, daily high, low and precipitation from `previous_day1` to `previous_day7` (leads 1 to 7), at the station's coordinates and height, in UTC. These are the same queries as summer, with the winter dates.
- Kitimat reuses the existing annual cache (1 November 2025 onward). Only 1 September to 31 October 2025 is fetched.
- Challengers: ERA5 (Open-Meteo archive) at every station, URMA analysis (NOAA, US stations, high, low and precipitation) and RDPA (ECCC GeoMet, Canadian precipitation). The URMA first-guess diagnostic is not run.

## 4. Methods (all constants as in summer, nothing retuned)
| Label | What it is | Role |
| --- | --- | --- |
| `mean` | Plain mean of the models present, needs 3 or more | Baseline. What the app shows at a no-station place today |
| `half_terrain` | Average of `mean` and `terrain` (fixed at one half) | **Primary candidate** |
| `terrain` | Habit fix (30 days) and weights (inverse 60-day squared error, 2% floor, 35% cap) pooled from the 3 nearest donors by distance, 0.3 × height difference and a 180 km penalty for a different terrain class | Secondary |
| `analogue` | Same pooling, donors chosen by forecast-climate likeness (section 1 cut-off) | Secondary |
| `terrain_weights` | Terrain weights with no habit fix (temperature only) | Secondary |
| `local` | The station's own corrections | Upper bound only. Not available at a no-station place |
| `ERA5`, `URMA`, `RDPA` | Corrections trained on an analysis instead of a station, available 5, 1 and 1 days late | **Challenger, labelled.** The scoring station may be assimilated into the analysis, so these results are upper bounds and cannot pass the rule |

- Leave-one-station-out: a station is never its own donor. Walk-forward: every correction uses only data that existed on the issue date.
- Precipitation corrections use weights only (inverse 60-day absolute error, no habit fix, no guardrails), as in summer.

## 5. Metrics and intervals
- Temperature: mean absolute error (MAE) of the daily high and low against the station, in °C. Gain = MAE(`mean`) minus MAE(method). Positive means the method is better.
- Rain or dry: a day is **wet if 1.0 mm [0.04 in] or more** falls in the station's climate day. This is the ETCCDI wet-day definition (RR ≥ 1 mm, used by SDII, CWD and PRCPTOT; [ETCCDI indices](http://etccdi.pacificclimate.org/list_27_indices.shtml)) and the app's own `WET_MM`. A method calls a day wet if its precipitation estimate is 1.0 mm or more. Score = percent of days called correctly. Gain = accuracy(method) minus accuracy(`mean`), in percentage points. Also reported, not tested: base rate of wet days, accuracy of "always dry", hit rate, false alarm ratio, precipitation MAE and the Brier score of the plain model vote.
- Cases: a station, date and lead counts only if `mean`, the method and `local` all exist (the summer rule). Errors are averaged across leads for each station and date. Stations carry equal weight.
- Intervals: 95% percentile interval from 2,000 bootstrap draws, seed 3740. Dates are resampled in 7-day circular blocks jointly across all stations, then stations are resampled with replacement (the summer `score.interval`).

## 6. Primary comparison and pass or fail rule
- Primary: `half_terrain` against `mean`, all leads 1 to 7 together, all included stations, daily high and daily low separately.
- **Pass:** the lower end of the 95% interval of the gain is above 0 for both the high and the low. Both must pass, so no multiple-test adjustment is needed (intersection-union test).
- **Fail (harm):** the upper end is below 0 for either.
- **Not shown:** anything else. This counts as a fail for adoption.
- Only a pass lets half terrain go forward, and then only as a hidden shadow run at Lakelse Lake, with the owner's approval. The app keeps the plain mean either way.

## 7. Reported but not part of the rule
- Every method against `mean`, and against `local`, by lead and for all leads.
- Subsets: Canada, US, the 12 stations outside the step 29 pilot, and all stations except Kitimat (its Forest Ave winter was scored in the annual replay).
- Rain or dry accuracy for every method. `half_terrain` is the rain comparison of interest. A method "improves rain or dry calls" only if the lower end of its interval is above 0.
- Challengers against `mean` and against `half_terrain`, always labelled as possibly circular.

## 8. Fetch rules
- Cost: about 3,386 weighted Open-Meteo calls if all 21 stations pass (`winter.py cost`), less if any fail.
- Rolling limits checked before every request from a durable local ledger: at most 2,550 in any 24 hours, 4,000 in any hour and 500 in any minute. The summer pull (2,484 units, 29 November 2026 from 21:25 UTC) may have used the same internet address, so it is counted too: this study plus summer stays at or under 4,900 in any 24 hours. Open-Meteo's free limits are 10,000 a day, 5,000 an hour and 600 a minute ([pricing](https://open-meteo.com/en/pricing)).
- One request in flight (serial process with a file lock).
- Nothing downloaded twice: every response is cached by its exact query, winter dates do not overlap the summer pulls, and the Kitimat annual cache is reused.
- A refusal (HTTP 429) waits 65 seconds and retries the same query, at most 3 times. Every reservation is counted even if the request fails.
- A response that fails a point, time, unit or length check stops the run. No query is altered to work around it.
- ECCC, NOAA, GeoMet and NOAA's public URMA bucket are free and are not counted.

## 9. Code
- `winter.py` runs the summer code unchanged with the winter dates and cache. Steps in order: `cost`, `truth`, `include`, `forecasts`, `era`, `rdpa`, `urma`, `prepare`, `score`.
- Daily inputs are committed as `forecasts.csv.gz`, `observations.csv.gz` and `analyses.csv.gz` here, so scoring can be rerun offline. Raw downloads stay in the git-ignored `data/cache/no_station_winter`.
