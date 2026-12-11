# Any BC place, Stage 1: the phone builds the full forecast

Spec written 11 Dec 2026 for the owner decision of the same day: any place in BC (Apple Maps search or Follow me) must work as well as Kitimat, Terrace, Lakelse Lake and MK Bay Marina. Docs only; nothing here is built yet.

## Answer first
- **The phone can build almost the whole named-place file for any BC point with one Open-Meteo call** (7 hourly variables, 9 models, about 15 days): **7.2 weighted calls** by Open-Meteo's current rule, plus 9 free metadata reads. Today's `PointForecast` costs about 2.9 and shows a plain mean of daily values only.
- **What it builds is the "plain" path the backend already uses for Lakelse Lake** (`backend/wxc/publish.py` `build()` with `unverified = True`, and `as_plain()`): equal weights, no habit fix, no Certainty, no normal. Certainty for untested places is Stage 4, out of scope.
- **Station, alerts and marine are the hard parts.** "Right now" needs a BC station list (GeoMet `swob-stations`) and a SWOB query per refresh. Alerts for an arbitrary point have no safe source yet (to-do #54 still open). Marine stays Douglas Channel only.
- **Every ported piece gets a parity test** against the Python code on the same saved Open-Meteo reply, so the two copies cannot drift silently.

## 1. Every field in a named place's file

Schema: `docs/JSON_SCHEMA.md`, `docs/place-v1.schema.json`. "Phone" column: **yes** (from the one Open-Meteo reply), **yes with a station** (needs a SWOB station), **no**.

| Field | Python (file: function) | Inputs | Phone, any BC point |
|---|---|---|---|
| `schema_version`, `units` | `publish.py`: `build()` | constants | yes |
| `place` (`id`, `name`, `lat`, `lon`, `elevation_m`, `timezone`) | `publish.py`: `build()` from `config/places.json` | config; phone: Maps result, Open-Meteo `elevation`, `timezone` | yes |
| `place.truth_station`, `town_correction` | `publish.py`: `build()`; `townblend.py` | scored ECCC station (`truth`), town station | no (null, as Lakelse Lake) |
| `place.consensus_only`, `verification_note` | `publish.py`: `build()`, `places.py` `UNVERIFIED` | no `truth` | yes (always true / "local track record unavailable") |
| `issued_at`, `issue_date` | `publish.py`: `build()`, `issue_date_at()` | clock; climate day = UTC minus 6 h | yes |
| `newest_run_at` | `publish.py`: `build()` (max `run_unix`) | per-model run time from `meta.json` (`refresh.py` `read_meta()`) | yes (free metadata reads) |
| `fresh_data_at`, `stale`, `stale_after_hours` | `publish.py`: `build()`, `STALE_AFTER_H = 6` | fetch time | yes (phone's own fetch time) |
| `weights_as_of`, `scores_computed_at` | `publish.py`: `build()` from `scores.json` | nightly scoring | no (null) |
| `sources[]` | `publish.py`: `build()` | models present after `LATE_RUN_H = 24` drop; labels from `config/sources.json` | yes |
| `days[].high`, `low`, `precip_mm` | `publish.py`: `build()` `_mean()`; daily from `score.py` `_daily_from_pull()` / `daily.py` `hourly_to_daily()` | hourly `temperature_2m`, `precipitation`, 9 models, climate day 06 to 06 UTC, 22 of 24 hours | yes (plain mean) |
| `days[].precip_chance` | `publish.py`: `build()` (share of models with 1 mm or more, `consensus.py` `WET_MM`) | daily precip per model; normal mix from day 8 needs `normal` | yes (model share only; no normal mix) |
| `days[].certainty`, `tier` | `certainty.py`: `certainty()`, `tier()` | station track record, spread | no (null; Stage 4) |
| `days[].weights`, `source_counts`, `by_source` | `publish.py`: `build()` | per-model daily values | yes (equal shares) |
| `days[].normal`, `normals` | `horizon.py`: `daily_normal()`, `normal_for()` | ECCC 1991 to 2020 daily records of a named station | no (omitted, as for plain places) |
| `days[].scored` | `townblend.py`: `scored()` | town blend places only | no (omitted) |
| `days[].condition`, `snow_share` | `hourly.py`: `day_condition()`, `phase_from_share()` | hourly `precipitation`, `snowfall`, `cloud_cover`, `temperature_2m` | yes |
| `days[].sky_breaks` | `sky.py`: `breaks_count()`, `sunny_breaks()`, `daylit_hours()`, `solar_elevation()` | hourly `cloud_cover`, 9 models, per-place `sky_breaks_k` | yes, once a `k` is chosen (open question 5) |
| `today` | `hourly.py`: `today_block()` | hourly values; station so-far values from `now` | yes (forecast only); so-far parts yes with a station |
| `hourly` (48 h: `condition`, `temp`, `feels_like`, `precip_chance`, `precip_mm`, `cloud_pct`, `wind_kmh`, `wind_dir_deg`, `agreement`, `by_source`) | `hourly.py`: `build()`, `hour_values()`, `feels_like()`, `wind_chill()`, `humidex()`, `vector_dir()`, `agreement()`, `by_source()`, `condition_of()` | hourly `temperature_2m`, `precipitation`, `cloud_cover`, `snowfall`, `relative_humidity_2m`, `wind_speed_10m`, `wind_direction_10m` | yes (plain method `plain_average_beta_v1`) |
| hourly nudge to the station | `hourly.py`: `nudge_offset()`, `nudged()` | station temperature now | yes with a station within 10 km only (open question 4) |
| `blocks` (3 h, 48 to 96 h) | `hourly.py`: `build()` | as `hourly` | yes |
| `verification` | `publish.py`: `add_beta()`, `BETA_BLOCKS` | constants | yes |
| `now` (temp, dew point, humidity, wind, gust, pressure, tendency, so-far, `precip_now`) | `obs.py`: `fetch_now()`, `build_now()`, `tendency()`, `precip_now()`, `phase_of()` | ECCC SWOB realtime (GeoMet `swob-realtime`) for one ECCC (`MSC`) station | yes with a station |
| `now.condition`, `now.basis` | `nowcast.py`: `condition()`, `with_condition()`, `sky_class()` | SWOB values plus the forecast hour's cloud | yes with a station |
| `now.blend`, `station_values` | `nowblend.py`: `run()`, `apply()`; `bcair.py` | BC air stations approved per place | no (Kitimat only) |
| Wind and gust levels | iOS `Marine/MarineForecast.swift` (ECCC marine levels); backend `marine/channel.py` | marine file, `wind_gusts_10m` | no: marine only; land hourly has no gusts |
| `alerts` | `citypage.py`: `fetch()`, `alerts_block()`, `load_alerts()` | ECCC city page XML for a hand-picked site (`eccc_city_forecast.site`) | no today (section 5) |
| `fog` | `citypage.py`: `fog_block()`, `load_fog()` | same city page | no today (same blocker) |
| Marine | `backend/scripts/publish_marine.py`, `marine/*.py` (own `marine-v1` file) | Douglas Channel only | no |
| `credits[]` | `publish.py`: `OPEN_METEO`, CC BY-SA text; `eccc.CREDIT` | which sources were used | yes (Open-Meteo, CC BY-SA; ECCC when `now` shows) |
| `track_record`, `backtest_file` | `publish.py`: `track_record()`, `backtest_pointer()` | nightly scores, backtest | no (omitted) |

## 2. The Open-Meteo request for one point

Read 11 Dec 2026: [api-rate-limiting.md](https://github.com/open-meteo/open-meteo/blob/main/docs/api-rate-limiting.md) gives `location weight = max(1, (V / 10) x max(1, D / 14))`, where V counts each variable once per selected model and D counts every day in the range, past days included. More than 5 concurrent requests per client gets HTTP 429 with no `Retry-After`. [Forecast docs](https://open-meteo.com/en/docs) (same date): up to 16 forecast days.

**One request** to `https://api.open-meteo.com/v1/forecast`:
- `latitude`, `longitude`: the rounded cell from `ForecastChoice.cell()` (privacy, unchanged).
- `hourly=temperature_2m,precipitation,cloud_cover,snowfall,relative_humidity_2m,wind_speed_10m,wind_direction_10m` (the 7 `openmeteo.py` `MAIN_VARIABLES`; none can go: snowfall gives snow vs rain, humidity gives humidex).
- `models=`: the 9 of `config/sources.json` `deterministic_pool`, sent as their `docs_ids` (`refresh.py` `api_id()`). Today's `PointForecast.models` uses its own spellings; piece 1 reads them from one shared list.
- `start_hour` = 06 UTC of the issue date, `end_hour` = 06 UTC of issue date + 15 (days 0 to 14 plus today's block), `timezone=GMT`.
- No `elevation`: the reply's `elevation` (Open-Meteo's terrain height) is recorded in `place.elevation_m`.

**Cost:** V = 7 x 9 = 63, D = 15 or 16 (whether a range ending at 06 UTC counts the 16th date is not stated): 6.3 x 16 / 14 = **7.2 weighted calls** at most (6.75 if 15). Nine separate 7-variable requests would cost 9 x 1.0 = 9.0, so one request is cheaper and also stays under the concurrency limit.

**Plus** 9 `meta.json` reads (`openmeteo.py` `meta_url()`), which are free, for run times: they feed `newest_run_at`, the 24 h late-run drop and "refresh only on a new run" (as `refresh.py` `decide()`). Refresh at most hourly per point and only when a run is new.

## 3. Porting plan (in order; one build job each)

Every piece: `backend/scripts/parity_fixtures.py` (to be written; one sub-command per piece) takes a saved multi-model reply from `tests/fixtures/parity/`, splits it into per-model pull records the store format uses, runs the Python named in the piece on the place made by `publish.as_plain()`, and writes `<piece>.expected.json` next to it. A Swift Testing test in `ios/WeatherConsensusTests/Parity*Tests.swift` decodes the same reply and must match. At least three fixtures: a dry summer day, a wet snow-line day, a reply with one model missing and one late run.

| # | Piece | Swift files (add or change) | Python source of truth | Parity test and tolerance |
|---|---|---|---|---|
| 1 | Request and decode | add `ios/ForecastShared/Data/PointRequest.swift` (URL, model list, multi-model decode into per-model hourly series; `meta.json` run times); change `PointForecast.swift` to use it | `openmeteo.py` `MAIN_VARIABLES`, `meta_url()`; `refresh.py` `api_id()`, `read_meta()`; `nowcast.py` `load_sources()` | URL equals the Python-built one; every per-model series equal value for value (null stays null) |
| 2 | Climate-day dailies | add `ClimateDay.swift` | `daily.py` `hourly_to_daily()` (06 UTC boundary, 22 of 24 hours); `score.py` `_daily_from_pull()` | per model and day: high, low, precip within 0.05; same days missing |
| 3 | Day values (plain) | add `PointDays.swift` | `publish.py` `build()` unverified path: `_mean()`, `LATE_RUN_H`, precip chance, `weights`, `source_counts`, `by_source`, `sources` | `days[]` equal after the 1-decimal rounding; chance exact; weights within 0.001 |
| 4 | Hourly values | add `PointHourly.swift` | `hourly.py` `build()`, `hour_values()`, `feels_like()`, `wind_chill()`, `humidex()`, `vector_dir()`, `agreement()`, `by_source()` with `hr.PLAIN` | 48 hours: temp, feels-like within 0.05 deg C; precip within 0.05 mm; chance, cloud exact; wind within 0.1 km/h; direction within 1 deg |
| 5 | 3-hour blocks and `today` | extend `PointHourly.swift` | `hourly.py` `build()` blocks, `today_block()` (no station) | 16 blocks and `today` as in piece 4 |
| 6 | Conditions and snow | add `PointConditions.swift` | `hourly.py` `condition_of()`, `day_condition()`, `phase_from_share()` | hourly and daily `condition` exact; `snow_share` within 0.01 |
| 7 | Sky breaks | add `SkyBreaks.swift` | `sky.py` `solar_elevation()`, `daylit_hours()`, `breaks_count()`, `sunny_breaks()` | daylit hours exact; model count exact; `sky_breaks` exact for the chosen `k` |
| 8 | Whole document | add `PointDocument.swift` (builds the same `PlaceForecast` value the named places decode, `ios/ForecastShared/Data/PlaceForecast.swift`); change `Freshness.swift`, `ForecastScreenModel.swift`, `PlaceBrowser.swift` to use it; retire the plain daily mean | `publish.py` `build()`, `add_beta()`, `issue_date_at()`, credits, `stale` | full document JSON equal to Python's (ignoring `issued_at` and `place.id`), and the result validates against `docs/place-v1.schema.json` |
| 9 | BC station list and nearest station | backend: a small nightly script writing `public/stations/bc.json` from GeoMet `swob-stations`; phone: add `NearestStation.swift` | `obs.py` `distance_km()`, `MAX_KM`, `ECCC_PROVIDER` | for 20 fixed BC points: same station picked, distance within 0.1 km |
| 10 | "Right now" from SWOB | add `PointNow.swift` | `obs.py` `query_url()`, `minute_query_url()`, `build_now()`, `tendency()`, `precip_now()`, `phase_of()`; `nowcast.py` `condition()` | saved SWOB replies to `now` block: values exact after rounding, `values_from` and `basis` exact |
| 11 | Network rules | change `PointRequest.swift`, `PointNow.swift` | `openmeteo.py` `get_json()`, `RETRY_AFTER_MAX_S`; `obs.py` `get_json()`, `USER_AGENT` | unit tests with stubbed replies: 429 with and without `Retry-After`, malformed reply keeps the last good document |
| 12 | Alerts for a point | depends on the owner's choice in section 5 | `citypage.py` `alerts_block()` | as that choice decides |

Pieces 1 to 8 give the full forecast screen. 9 and 10 give "Right now". 11 can ship with 1. 12 waits for a decision.

## 4. "Right now" station rule

**Rule (owner, 11 Dec 2026):** the nearest Environment Canada station within 10 km (6 mi); if none, the next nearest at any distance. Always show its name and distance.

- **Today:** `obs.py` `fetch_now()` reads one hand-picked station per place (`config/places.json` `obs_station`, Kitimat only) and refuses one over `MAX_KM = 10`. There is no BC station list in the code. `docs/research/NOW_STATIONS.md` found stations by hand from the SWOB partner list, ECCC's station list, GeoMet `climate-stations` and other networks.
- **Station list:** GeoMet `swob-stations` (read 11 Dec 2026: 938 stations, properties `name`, `msc_id`, `wmo_id`, `iata_id`, `data_provider`, `dataset_network`, `auto_man`, `province_territory`, point geometry). Keep `province_territory` BC and the ECCC provider. Use SWOB, not `climate-hourly`: climate-hourly is the archive, posted late, and SWOB is what `obs.py` already reads. The `msc_id` to climate id match must be checked for each station (`swob-realtime` is queried by `clim_id-value`).
- **Where the list lives:** a published file (piece 9), refreshed nightly, so the phone picks the nearest station offline and never sends ECCC a listing query. About 100 to 150 BC rows; a few KB.
- **Observations:** the phone queries `swob-realtime` directly for its one station: two targeted OGC feature queries (hourly records and the newest 15 minute records), as `obs.py` does. MSC lists a targeted GeoMet query as a supported access method (`docs/research/ECCC_CITYPAGE_DISCOVERY.md`).
- **ECCC usage policy** ([usage policy](https://eccc-msc.github.io/open-data/usage-policy/readme_en/), read 11 Dec 2026): a meaningful User-Agent; no `no-cache` headers; do not request directory listings to find new data; contact MSC at 86,400 requests a day or more; show the attribution the licence requires. The threshold counts the whole app, not one phone: at 2 queries an hour per phone, about 1,800 phones open all day reach it (estimate). Before launch, either cache per station (refresh at most every 10 minutes, share nothing between users) or move to a published hourly file for every BC ECCC station (one GeoMet query per hour from the backend).
- **Display:** the station's name and distance in km and mi on the "Right now" card. Over 10 km, add a plain line such as "Nearest station, 34 km (21 mi) away". Do not nudge the hourly forecast to a station over 10 km (open question 4).

## 5. Warnings for any BC point

**How it works for the four places:**
- `citypage.py` `fetch()` reads each place's hand-picked city page site (`config/places.json` `eccc_city_forecast.site`, Kitimat `s0000756`), finding the newest file through a Datamart directory listing (`newest_file()`, `file_names()`). That listing breaks the MSC rule above; it is to-do #54 and a launch blocker (`ECCC_CITYPAGE_DISCOVERY.md`).
- `alerts_block()` and `load_alerts()` put the events in the place file, with `checked_at`, `check_verified` and `stale`.
- Push: `backend/wxc/push/transitions.py` and `cloudkit.py` write `WarningTransition` records keyed by place id; the app subscribes per place in `ios/WeatherConsensus/Data/WarningSubscriptions.swift`, whose `WarningFilter.places` lists only the four ids.

**What changes for an arbitrary point:**
- ECCC issues warnings for public forecast regions, not points. A point needs a region (or the city page site that stands for it). The nearest city page site can sit in a different region; a point-in-region lookup is safer. A source for BC region boundaries is not checked yet.
- Phone-side display could query GeoMet `citypageweather-realtime` for that site (targeted query, allowed), but the discovery doc found its loader can drop English events and states no maximum lag. So a quiet answer cannot be shown as "no warnings".
- Push for arbitrary points needs the backend to watch every BC region and key transitions by region id; `WarningFilter.places` becomes a region list.
- **Stage 1 proposal:** every BC point shows the ECCC link for its coordinates (`citypage.py` `PAGE_URL`) and "Alerts not checked here"; no push. Region alerts follow once #54 is settled.

## 6. Open questions and risks

1. **Logic drift.** Python and Swift now hold the same rules. Mitigation: the parity fixtures run in CI on both sides; any change to the Python named in section 3 must regenerate fixtures, and the Swift test then fails until ported. Ask the owner if CI should block a backend merge on that.
2. **Mobile data.** One reply is 7 variables x 9 models x about 360 hours: roughly 23,000 numbers, about 150 to 250 KB as JSON (estimate; measure in piece 1). Refresh only on a new run; never in the background on cellular unless the owner agrees.
3. **Open-Meteo 429s on shared carrier addresses.** Limits are per address and application (`WORLD_MODE.md` section A); phones behind carrier NAT share addresses. 10,000 a day / 7.2 is about 1,390 refreshes a day per shared address. Keep the last good document, show "Updated X hours ago", back off with jitter, and never retry a concurrency 429 at once.
4. **Nudging to a far station.** Named places nudge hourly temperatures to their own station. Proposal: nudge only within 10 km; beyond that the station is shown but changes nothing.
5. **Sky breaks `k` for an untested point.** `sky_breaks_k` is set per place (1 to 3). Proposal: omit `sky_breaks` for unlisted points until a BC-wide `k` is backtested (`sky_breaks_check.py`); owner to decide.
6. **Certainty for untested places** is Stage 4 and out of scope; Stage 1 always shows "local track record unavailable" and no ring.
7. **Model run times on the phone** come from 9 extra requests; if `meta.json` is unreachable, use the fetch time as `refresh.py` does and say so in freshness.
8. **Recheck before building:** the weight rule, the GeoMet collections and the ECCC policy were read on 11 Dec 2026; recheck at piece 1, 9 and 10.
