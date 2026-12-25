# Published JSON (schema version 1)

One file per place: `public/<place>.json` (for example `public/kitimat.json`), written by `backend/scripts/publish.py`. In Stage 2 it is served by GitHub Pages and read by the app. Formal schema: `docs/place-v1.schema.json` (JSON Schema 2020-12); the tests check every published file against it.

## Rules for readers (the app)
- **Ignore unknown fields.** New fields are added without changing `schema_version`. Swift `Codable` ignores unknown keys by default; keep it that way (no strict decoding).
- **Treat every number as optional.** Any forecast value can be `null` (a source missing, no track record yet). Show a dash, never crash.
- **Decode `tier` as a string,** not a closed enum. Unknown values: fall back to the tier the app works out from `certainty`.
- **`schema_version` changes only for a breaking change** (a field removed, renamed, or its type or meaning changed). If that ever happens, version 1 keeps being published at the old path until old app versions are gone, and the new version goes to a new path (`public/v2/<place>.json`). An app that sees a `schema_version` it does not know should show "Update the app" rather than guess.
- **Units are metric.** The app converts (deg F = deg C x 1.8 + 32; in = mm / 25.4).
- **`track_record` is optional.** Older files and places scored before 27 Nov 2026 do not have it. Never fill it from anything else. Its two parts, `archive` and `live`, are different kinds of numbers: show which one a number is, and never put them side by side as if they were the same.
- **`now` is optional.** Only places with an approved station have it. If it is missing, hide every observed value; never fill them from a forecast.
- **Work out staleness yourself as well.** If the backend stops, no new file is written, so `stale` can never turn true. The app should also treat data as stale when `issued_at` or `fresh_data_at` is older than `stale_after_hours`.

## Top level
| Field | Type | Meaning |
|---|---|---|
| `schema_version` | integer | `1`. |
| `place` | object | See below. |
| `issued_at` | UTC time | When this file was written (`YYYY-MM-DDTHH:MM:SSZ`). |
| `issue_date` | date | The ECCC climate day (UTC minus 6 h) the forecast was issued on. Day N = `issue_date` + N. A searched place outside British Columbia uses its own day instead (`docs/ALGORITHM.md`, Daily values). |
| `newest_run_at` | UTC time or null | Start time of the newest model run used. Not for "Updated X hours ago": a run starts hours before its data is available. |
| `fresh_data_at` | UTC time or null | When the backend last pulled any new run. Use it for "Updated X hours ago"; if it is null, use `issued_at`. |
| `stale` | boolean | True when no new run was pulled for more than `stale_after_hours`. The app shows it and lowers Certainty. |
| `stale_after_hours` | number | `6` today. |
| `weights_as_of` | date or null | Issue date of the nightly scores the weights and habit fixes come from. |
| `scores_computed_at` | UTC time or null, optional | When those nightly scores were computed (`scores.json` `computed_at`). Added 27 Nov 2026 without a version change; null or absent for scores from before then. Normally within a day of `issued_at`; older means the last nightly scoring failed or its new scores were rejected (not good enough for days 1 to 7) and the last good scores are still in use. |
| `units` | object | `{"temperature": "degC", "precipitation": "mm", "chance": "percent"}`. |
| `sources` | array | Every source that has weight on any day: `{"id", "label"}`. Colour in the source bar is chosen by `id` in the app. |
| `days` | array | Days 1 to 14 in order. See below. |
| `credits` | array | `{"text", "licence", "url", "licence_url"}`. Show every `text` in About. |
| `now` | object, optional | Latest station observation (see below). Added 25 Nov 2026 without a version change. |
| `track_record` | object, optional | How each source has done against the station, its weight today and its habit fix (see below). Added 27 Nov 2026 without a version change. |
| `backtest_file` | object, optional | Pointer to the place's backtest file (see below): `{"path", "sha256", "bytes"}`. Added 27 Nov 2026 without a version change. |

The final forecast credit identifies the changes to Open-Meteo model data. Station-checked places describe temperature bias correction where history supports it. Model-only places identify their uncorrected average. Forecast data containing UK Met Office inputs carry the share-alike notice. Existing credit entries retain their original order and content. [Model source](https://open-meteo.com/en/docs/ukmo-api) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

## `place`
| Field | Type | Meaning |
|---|---|---|
| `id`, `name` | string | From `config/places.json`. |
| `lat`, `lon` | number | Forecast point (the truth station's location). |
| `elevation_m` | number or null | Metres (1 m = 3.28 ft). |
| `timezone` | string or null | IANA name, for local display. |
| `truth_station` | object or null | `{"network", "id", "name"}`: the station each source is scored against (ECCC climate id in Canada; `BC-ENV-AQ` and the Province's station id at MK Bay Marina, 0.8 km from its station, since 23 Dec 2026). |
| `truth_station.town_correction` | object, optional | `{"network", "id", "name"}`. Added 4 Dec 2026 (to-do #71) without a version change. Present only at a town blend place (Terrace: Terrace A (airport), ECCC 1068134, with the town correction from Terrace Skeena Middle School, BC-ENV-AQ E300350). Each source's weight comes from its record at the airport; its habit fix and Certainty from the town station's daily highs and lows, corrected to true extremes. The forecast point stays in town. Only the values `days[].scored` marks true are scored. |
| `consensus_only` | boolean | True when the place has no station of its own: weights are borrowed, so its numbers are not checked locally. Show the "Consensus only" label. |

## `days[]`
| Field | Type | Meaning |
|---|---|---|
| `day` | integer | Lead day, 1 to 14. |
| `date` | date | The climate day forecast (local day, UTC minus 6 h boundaries, as ECCC reports it), or the searched place's own day. |
| `high`, `low` | number or null | Consensus high and low, deg C, 1 decimal. |
| `precip_mm` | number or null | Consensus precipitation amount, mm, 1 decimal. Fully gauge-scored places can correct excess rain on days 1 to 5. Each hour uses its climate day's multiplier before rounding and three-hour totals. Source amounts and chances stay raw. |
| `precip_chance` | integer or null | Chance of 1 mm or more, percent. Days 1 to 7: the sources' votes, each weighted by its own 60-day record (23 Dec 2026). |
| `certainty` | integer or null | Chance the day's high lands within 2 deg C (3.6 deg F) of `high`, percent. Shown and published at most 99% (owner decision 6 Dec 2026, to-do #100): no forecast is certain. Always null when `high` is null (since 27 Nov 2026; the formal schema refuses a file that breaks this). |
| `tier` | string or null | `High` (75+), `Medium` (50 to 74), `Low` (under 50), from the rounded `certainty`. Null when `certainty` is null. |
| `high_by_source` | array, optional | Added 20 Dec 2026 without a version change. Display only for the waves. Each `{"id", "high", "weight"}` gives the high after the usual error correction (deg C, 1 decimal), in the same order and with the same shares as `weights` (3 decimals), including the 1991 to 2020 normal when weighted. Unscored highs use plain values and equal shares. Omitted when the high is null. |
| `weights` | array | `{"id", "weight"}` for the high, largest first; weights are shares (0 to 1, 3 decimals) and add to about 1. Scale bar lengths by their sum. |
| `source_counts` | object, optional | `{"high", "low", "precip"}`: how many sources (the normal included) went into each value that day. Added 27 Nov 2026 without a version change, for calibrating Certainty by source count later. 0 means no value (`high` null, and so no Certainty). |
| `scored` | object, optional | `{"high", "low", "precip"}`, each true or false. Added 4 Dec 2026 (to-do #71) without a version change. Present only at a town blend place. True: the value comes from the place's track record (habit fix and weights). False: a plain average of the sources, with equal `weights`. `certainty` and `tier` are null on any day whose `high` is not scored; show an empty ring there. Terrace: high and low scored on days 1 to 7, nothing on days 8 to 14, precipitation never. Absent: every value is scored when `truth_station` is set, none when it is null (as before). |
| `normal` | object, optional | `{"high", "low"}`: the 1991 to 2020 normal for the date, deg C, 1 decimal (see `normals`). Added 29 Nov 2026 without a version change. For comparison only: the same values the forecast uses as a source from day 8; days 1 to 7 are not changed by it. |
| `by_source` | array, optional | `{"id", "high", "low", "precip_mm"}`: each deterministic source's raw daily numbers for that day, in the place's source pool order (`sources` order), never including the 1991 to 2020 normal. Added 10 Dec 2026 without a version change. Values are raw model outputs (not habit-fixed), rounded to 1 decimal (`precip_mm` floored at 0), with `null` for a missing value; a source with all three missing is left out. For display only (such as rain spread and frost count); the day's consensus numbers stay the ones to quote. |

Notes:
- Day 1 is the next climate day: the first day the backtest scores (lead 1). Today is not in version 1.
- Weights are for the high only. Sources whose run does not reach a day get no weight that day (for example ICON and UK Met Office stop near day 6, Meteo-France near day 3), so `weights` can change length from day to day.
- `normal` is the 1991 to 2020 climate normal, one more source from day 8 (highs and lows) as set by the horizon test (`docs/ALGORITHM.md`).
- Precipitation weights are not published (version 1 has one source bar per day, for the high).

## `normals` (optional, added 29 Nov 2026)
Where each day's `normal` comes from. Present when the days carry a normal.
| Field | Type | Meaning |
|---|---|---|
| `station` | object | `{"network", "id", "name"}`: the ECCC climate station whose daily records give the normal (Kitimat: Kitimat Townsite, 1064320). |
| `years` | array | `[1991, 2020]`. |
| `window_days` | integer | 15: each date's normal is the mean of the station's daily highs (lows) on the 15 calendar days centred on it, over those years. |
| `method` | string | The same in words. |

Not ECCC's published Canadian Climate Normals table: computed by us from ECCC's daily records (`backend/wxc/horizon.py` `daily_normal`). On 29 Nov 2026 Kitimat's was high 2.0, low -2.3 for 30 Nov; ECCC's city page showed a regional normal of high 2, low -3 that day.

## `named_weather` (optional, added 25 Dec 2026)
Other weather that Environment and Climate Change Canada's public city forecast names for the place, repeated as issued (`backend/wxc/citypage.py`, `words_block`). Same source, age limit and fields as `fog` below, without `alerts`, plus:
- `mentions[].kind`: `freezing rain`, `freezing drizzle`, `ice pellets`, `thunderstorm`, `hail`, `squalls`, `blowing snow`, `smoke`, `haze`, `drizzle`, `showers` or `flurries` today; accept other values.
- `mentions[].safety`: true for the first nine. Show those whatever our own word for the day is. `drizzle`, `showers` and `flurries` may only make our own wet word more exact ("Rain" to "Showers"), never turn a dry day wet.
- `mentions[].risk`: true when the forecast gives it as a risk or a chance ("Risk of freezing rain").
- One entry per kind and sentence. Where a sentence's timing is unclear the longer span is given.

## `fog` (optional, added 29 Nov 2026)
Fog and mist as Environment and Climate Change Canada's public city forecast for the place states them, and ECCC fog advisories for it, repeated as issued (`backend/wxc/citypage.py`). No Kitimat station measures fog or visibility, so nothing here is scored and no accuracy claim is made (`verified` is always false). Model visibility and model weather codes are not used.
- Absent: the forecast could not be read, or the newest one read was issued more than 24 hours ago. Readers show nothing about fog then.
- `mentions` empty: the forecast names no fog or mist from now on.

| Field | Type | Meaning |
|---|---|---|
| `source`, `credit`, `licence_url` | string | "Environment and Climate Change Canada", "Data Source: Environment and Climate Change Canada", the ECCC licence page. Show the credit with anything taken from this block. |
| `product`, `site`, `site_name` | string | "public city forecast", ECCC's site code (Kitimat `s0000756`) and name. |
| `issued_at` | UTC time | When ECCC issued the forecast (its `forecastIssue`). |
| `fetched_at` | UTC time or null | When we read it. |
| `verified` | false | Always false. |
| `note` | string | Plain-language note: repeated as issued, not checked, no accuracy claim. |
| `mentions[]` | array | One per forecast sentence that names fog or mist, in forecast order. |
| `mentions[].date`, `.period`, `.period_name` | | The ECCC period: its date, `day` (about 6 AM to 6 PM local) or `night` (6 PM to 6 AM the next morning), and its name as ECCC gives it ("Tonight", "Monday night"). |
| `mentions[].kind` | string or null | `fog`, `fog patches`, `mist`, `ice fog` or `freezing fog` today; accept other values. |
| `mentions[].text` | string | The sentence exactly as ECCC sent it, for example "Fog patches dissipating in the morning." |
| `mentions[].parts[]` | array | `{"date", "part"}`: the app's parts of the day it covers (`night` 0 to 6, `morning` 6 to 12, `afternoon` 12 to 18, `evening` 18 to 24, local). From the sentence's own words: "dissipating X" from the period's start to X, "developing X" from X to the period's end, a time alone the part holding it, no time the whole period. Parts that have ended are left out. |
| `mentions[].from`, `.to` | UTC time | Start of the first part and end of the last. |
| `alerts[]` | array | Fog advisories (and any other ECCC alert whose description names fog) on the city page, not ended and not expired: `{"type", "colour", "description", "issued_at", "expires_at", "url"}`. `description` exactly as sent ("YELLOW ADVISORY - FOG"); `url` is ECCC's page for the alert. The licence asks that alerts are not altered: show the description as is and link to ECCC for the text. |

## `alerts` (optional, added 30 Nov 2026)
Places without this block: from 25 Dec 2026 the website (`web/js/us-warnings.js`) and the app (`UsWarnings.swift`) ask the US National Weather Service themselves for a place in the US ([API](https://www.weather.gov/documentation/services-web-api)), and say "Warnings are not covered here yet" for a place anywhere else. Neither writes to this file.

Every event on Environment and Climate Change Canada's public city page for the place, passed through exactly as sent, and when that page was last checked (`backend/wxc/citypage.py`, `alerts_block`). Owner decision 30 Nov 2026: an ECCC warning is never hidden by the blend. Present for every place with a city page (`config/places.json` `eccc_city_forecast`; Kitimat and MK Bay Marina use Kitimat's page `s0000756`, Terrace and Lakelse Lake Terrace's `s0000757`), even before any check has worked; absent for other places.

Safety rule for readers (owner, 30 Nov 2026; to-do #56, 1 Dec 2026): show or imply "no alerts" only after a complete, recent, verified check: `check_verified` true, `stale` false, `checked_at` recent on your own clock, and every event readable. Anything less: say the alerts were not checked and may be in effect, point to `page_url`, and still show every event you could read. The app compares `checked_at` with the phone's clock, because the file on a phone can itself be old, and reads events one by one so one bad event never drops a valid warning.

How the backend binds a check (to-do #56): a city file is accepted only forward in time for its site (Kitimat and MK Bay Marina share `s0000756`, so a file older than either place's saved one is refused), it is parsed and checked (right site, an issue time, never an older forecast issue) before the saved copy is replaced, and the check receipt names the site, the file and a SHA-256 of the saved events. A receipt that does not match the saved copy, a missing saved copy, or an event that could not be fully read makes `check_verified` false and `stale` true, so older app builds show "not checked" too.

| Field | Type | Meaning |
|---|---|---|
| `source`, `credit`, `licence_url` | string | "Environment and Climate Change Canada", "Data Source: Environment and Climate Change Canada", the ECCC licence page. Show the credit with the alerts. |
| `product`, `site`, `site_name` | string | "public city page alerts", ECCC's site code and name. |
| `page_url` | string | ECCC's own page for the place's coordinates (`https://weather.gc.ca/en/location/index.html?coords=<lat>,<lon>`). |
| `checked_at` | UTC time or null | Last successful check: the newest city page file was found and read, or found unchanged. Null: never. |
| `file_sent_at` | UTC time or null | When ECCC sent the saved city file the events come from (from its name). Only moves forward. |
| `stale_after_minutes` | integer | 90. Why: the checks run at about minute 11 (hourly run) and minute 56 (light run), so the longest normal gap is about 45 minutes, plus up to about 8 minutes for the run and the Pages deploy and up to 10 minutes of Pages caching (`max-age=600`): about an hour. 90 minutes allows one late or missed run, and flags two. |
| `stale` | boolean | At publish time, `checked_at` null or older than `stale_after_minutes`, or `check_verified` false. |
| `check_verified` | boolean | Added 1 Dec 2026. True only when the receipt is bound to the saved city file (site, file and events hash match) and every event was fully readable. |
| `check_problem` | string or null | Why `check_verified` is false: `never_checked`, `no_saved_file`, `site_mismatch`, `receipt_mismatch`, `not_validated` (a city file saved before 1 Dec 2026; the next check re-reads it once), `malformed_event`. Null when verified. |
| `note` | string | Repeated from ECCC as sent; we are not ECCC and do not issue alerts. |
| `events[]` | array | Events in effect at publish time (type not `ended`, `expires_at` not passed), in ECCC's order: `{"type", "priority", "colour", "description", "issued_at", "expires_at", "url"}`, each exactly as on the city page. `type`: warning, watch, advisory, statement (accept others). `colour`: ECCC's `alertColourLevel` (yellow, orange, red). `description` as sent ("YELLOW ADVISORY - FOG"). `url`: ECCC's page with the full alert. Readers check `expires_at` again on their own clock. Optional fields (added 22 Dec 2026 without a version change, from ECCC's MSC GeoMet `weather-alerts` for the same place in the same run when exactly one GeoMet event matches the same type, `name_key(description)` and overlapping times, and has the same colour and issue time (from 24 Dec 2026, so an older bulletin's text is never shown under a newer headline); omitted on no match or multiple matches): `text` (full bulletin text as ECCC sent it, internal line breaks kept, only trailing whitespace stripped), `impact`, `confidence`, and `area`. |
| `ended[]` | array | Events ECCC lists as `ended`, as sent. Never show these as in effect. |

The city page decides which alerts exist and carries each alert's headline, times and link (`url`). When a single matching GeoMet `weather-alerts` event is present in the same run, the published event also includes its full bulletin `text`, `impact`, `confidence` and `area` as ECCC sent them. The ECCC licence asks that alerts are reproduced without changing their content or intent, and that nothing suggests official status or endorsement: show the description and text unaltered, credit ECCC, link to ECCC, and do not call the alerts ours or official.

Example (SAMPLE, not a real alert for Kitimat):
```json
"alerts": {"source": "Environment and Climate Change Canada", "credit": "Data Source: Environment and Climate Change Canada",
  "licence_url": "https://eccc-msc.github.io/open-data/licence/readme_en/", "product": "public city page alerts",
  "site": "s0000756", "site_name": "Kitimat", "page_url": "https://weather.gc.ca/en/location/index.html?coords=54.054,-128.634",
  "checked_at": "2026-11-30T17:56:00Z", "file_sent_at": "2026-11-30T17:41:12Z", "stale_after_minutes": 90, "stale": false,
  "check_verified": true, "check_problem": null, "note": "...", "events": [{"type": "advisory", "priority": "medium", "colour": "yellow", "description": "SAMPLE - YELLOW ADVISORY - FOG",
  "issued_at": "2026-11-30T14:24:00Z", "expires_at": "2026-11-30T20:00:00Z", "url": "https://weather.gc.ca/..."}], "ended": []}
```

The `fog` block above keeps its own `alerts[]` (fog advisories only) unchanged for older readers.

## `track_record` (optional)
What the Consensus tab shows in step 2 ("We check their homework") and step 3 ("We fix their habits"). Written by `backend/wxc/publish.py` from the nightly `scores.json` (`backend/wxc/score.py`). Temperatures are deg C (a miss or a bias converts as x 1.8 for deg F, with no +32); rain is mm (in = mm / 25.4).

Two kinds of numbers, each labelled by `basis`:
- `archive`: each source's archived forecasts (Open-Meteo Previous Runs for days 1 to 7, Single Runs from 00 UTC for days 8 to 14) scored against the place's truth station by the nightly job. These are the numbers today's weights and habit fixes come from. A rolling backtest on archived data, not our own record.
- `live`: our own saved forecasts (every hourly pull since `since`) and our own published consensus (logged from 27 Nov 2026) scored against the same station. A miss is given only once there are `min_days` days; before that only the count. The record started on 25 Nov 2026, so it is too short to mean anything until about the end of December 2026.

| Field | Type | Meaning |
|---|---|---|
| `leads` | array of integers | Lead days covered: `[1, 7, 13]` today (as the day 1, 7 and 13 bars on the Consensus tab). |
| `scored_on` | date or null | Issue date of the nightly scores (same as `weights_as_of`). |
| `station_through` | date or null | Last day the station had reported when scored (ECCC posts a day or two late). |
| `archive.basis` | string | `archive`. |
| `archive.miss_window` | object | `{"from", "to", "days"}`: the target dates a miss covers (60 days ending the day before `scored_on`). The same window at every lead. |
| `archive.bias_window` | object | The same for the habit fix (30 days). |
| `archive.min_days` | integer | `20`: a 60-day window needs this many days before it gives a miss (the algorithm's own minimum). |
| `archive.consensus[]` | array | Per lead: `{"lead", "high", "low", "rain"}`, each `{"miss", "days"}`: the consensus's own average miss when rebuilt on the same archived forecasts. Rain uses the amount before correction. |
| `archive.sources[]` | array | Per source and lead: `{"id", "lead", "high", "low", "rain"}`. A variable is missing when the source has no score for it at that lead. |
| `...high`, `...low` | object | `weight`: share in today's published consensus for that lead and variable (0 to 1, 3 decimals; `high` equals `days[].weights`), null if the source has no forecast in today's blend (its run does not reach that day, it is late, or the normal before it joins). `miss`: average absolute miss of the raw forecast before the habit fix, deg C, null with fewer than `min_days` days. `days`: days behind the miss. `bias`: the habit, the average of forecast minus observed over `bias_window`, deg C: positive runs warm (the habit fix takes it off), negative runs cold (the fix adds it). `bias_days`: days behind it (the fix needs 10). |
| `...rain` | object | `weight`, `miss` (mm) and `days`, as above. Source rain amounts stay raw. Only the consensus can receive the rain correction. |
| `live.basis` | string | `live`. |
| `live.since` | date or null | Issue date of our first saved forecast. |
| `live.window` | object | Same 60 days as `archive.miss_window`. |
| `live.min_days` | integer | `20`, as for the archive. |
| `live.days[]` | array | `{"lead", "days"}`: how many target days our own record has scored at that lead. Fewer than `min_days`: show "too few days" with the count, never a number from `archive` in its place. |
| `live.consensus` | array or null | Our own published consensus scored like the sources: per lead `{"lead", "high", "low", "rain"}`, each `{"miss", "days"}`, `miss` null under `min_days`. Null until the first nightly scoring after 27 Nov 2026. From `consensus_log.jsonl` (below). |
| `live.sources[]` | array | `{"id", "lead", "high", "low", "rain"}`, each `{"miss", "days"}`; `miss` null under `min_days`. Deterministic sources only; one forecast per source, issue date and target: the last pull of the issue date. |

Notes:
- A miss is the plain average absolute error (the canvas's "average miss"). Weights come from the error left after the habit fix (inverse 60-day squared error), so a source with a steady habit can have a large miss and still a fair weight.
- `normal` appears with a weight from day 8 (highs and lows) and day 10 (rain), as in `days[].weights`; it is scored and has a bias at every lead it is in.
- `scored_on` can be a day behind `issue_date` before the nightly run.

Example (real data, Kitimat, scored on issue date 26 Nov 2026 from the `data` branch; day 1 shortened to two sources):

```json
"track_record": {"leads": [1, 7, 13], "scored_on": "2026-11-26", "station_through": "2026-11-24",
  "archive": {"basis": "archive", "miss_window": {"from": "2026-09-27", "to": "2026-11-25", "days": 60}, "bias_window": {"from": "2026-10-27", "to": "2026-11-25", "days": 30}, "min_days": 20,
    "consensus": [{"lead": 1, "high": {"miss": 0.96, "days": 59}, "low": {"miss": 0.78, "days": 59}, "rain": {"miss": 3.03, "days": 59}}, ...],
    "sources": [
      {"id": "gem_seamless", "lead": 1, "high": {"weight": 0.146, "miss": 1.03, "days": 59, "bias": 0.57, "bias_days": 29}, "low": {"weight": 0.107, "miss": 1.14, "days": 59, "bias": 0.51, "bias_days": 29}, "rain": {"weight": 0.132, "miss": 3.33, "days": 59}},
      {"id": "meteofrance_seamless", "lead": 1, "high": {"weight": 0.093, "miss": 2.83, "days": 59, "bias": 3.49, "bias_days": 29}, "low": {"weight": 0.082, "miss": 4.13, "days": 59, "bias": 4.44, "bias_days": 29}, "rain": {"weight": 0.084, "miss": 5.22, "days": 59}},
      ...]},
  "live": {"basis": "live", "since": "2026-11-25", "window": {"from": "2026-09-27", "to": "2026-11-25", "days": 60}, "min_days": 20,
    "days": [{"lead": 1, "days": 0}, {"lead": 7, "days": 0}, {"lead": 13, "days": 0}], "consensus": null, "sources": []}}
```

### Our own consensus record (not in the place file)
`publish.py` keeps one line per issue date in `data/store/<place>/consensus_log.jsonl` on the `data` branch: the last publish of that issue date (as the sources' live record keeps the last pull), replaced on each hourly run, earlier days kept. About 407 bytes per place per day. A scored place published as a plain average because its first `scores.json` is not there yet (see "A scored place before its first scoring" below) writes no line.

```json
{"issue_date":"2026-11-26","issued_at":"2026-11-27T01:39:10Z","days":[[1,6.7,4.0,10.3,100,91],[2,5.0,1.7,1.3,56,92],...]}
```

Each `days` entry is `[lead, high, low, precip_mm, precip_chance, certainty]`, exactly as published (deg C, mm, percent; null stays null). `precip_mm` is kept as well as the chance so the rain miss can be compared with the backtest's. The nightly `score.py` matches every line to the station (`live_consensus.csv`) and sums it up in `scores.json` `live.consensus` per lead: high, low and rain average miss, the chance of precipitation's Brier score (wet = 1 mm or more), and Certainty said vs came true (high within 2 deg C), each with its days, over the same 60 target days and with the same 20-day minimum. The same measures `backtest.py` reports, so the live record can be set against the backtest.

### The issue ledger (not in the place file)
The consensus log above keeps only the last publish of each issue date, so its lead time drifts with the hour of the last run. The issue ledger records what was published at two fixed times a day, for scoring at a fixed lead time. `publish.py` appends to `data/store/<place>/issue_ledger.jsonl` on the `data` branch (added 27 Nov 2026):

- `morning`: the first publish from 13:00 UTC (05:00 in Kitimat on PST) until 01:00 UTC.
- `evening`: the first publish from 01:00 UTC (17:00 the day before in Kitimat) until 13:00 UTC.
- Both belong to the same issue date (the climate day, UTC minus 6 h). A slot whose runs all failed has no line; a late run fills its slot, and `issued_at` shows how late.
- Append-only: a line is never changed or removed; a slot that already has a line gets no second one.
- A scored place published as a plain average before its first scoring (below) gets no line for that run; the other places' lines are recorded as usual, and a later run in the same slot, once scored, records the place's line.

One line per slot, compact (no spaces). Real values, but this line was made on the development Mac from a copy of the `data` branch on 27 Nov 2026 with the publish time set to 13:10 UTC to show a morning slot; it is not from the live ledger. Shortened (`...`):

```json
{"slot":"morning","slot_start":"2026-11-27T13:00:00Z","issue_date":"2026-11-27","issued_at":"2026-11-27T13:10:00Z","weights_as_of":"2026-11-27","scores_computed_at":"2026-11-27T09:56:36Z","stale":false,"src":["ecmwf_ifs","ecmwf_aifs025_single","gfs_seamless","gem_seamless","icon_seamless","ukmo_seamless","jma_seamless","cma_grapes_global","meteofrance_seamless","normal"],"run":["2026-11-27T06:00:00Z","2026-11-27T06:00:00Z","2026-11-27T06:00:00Z","2026-11-27T06:00:00Z","2026-11-27T06:00:00Z","2026-11-27T00:00:00Z","2026-11-27T00:00:00Z","2026-11-27T00:00:00Z","2026-11-27T06:00:00Z",null],
 "days":[[1,5.3,2.5,3.5,89,95,[102,149,89,144,145,165,68,44,93,null],[120,168,75,109,137,161,75,72,83,null],[130,102,85,130,107,114,134,111,87,null]],...,
         [14,1.7,-2.6,20.8,60,46,[null,350,300,null,null,null,null,null,null,350],[null,350,300,null,null,null,null,null,null,350],[null,null,430,null,null,null,null,null,null,570]]]}
```

- `src`: every source with a saved run, in pool order, then `normal` if it had weight on any day. `run`: each one's newest run start (UTC), null for the normal. A source with a run but no weight on any day was late (its run more than 24 h behind the newest).
- `days`: `[lead, high, low, precip_mm, precip_chance, certainty, high weights, low weights, precip weights]`. Values exactly as published. Weights in thousandths, in `src` order, null where the source had no weight that day.
- `precip_before_trim_mm` (optional, ledger only) aligns with `days`. Each entry is the amount that would have been published before rain correction in mm to one decimal, or null when the multiplier is 1 or the day is ineligible. The field is absent without enabled rain correction and compatible scores. Nightly scoring still reads the published amount from `days`.
- `low_before_halving_c` (optional, ledger only) follows `days` in order. Each entry is the scored low rounded to 0.1 °C before halving cooling, or null if unchanged or ineligible. Absent if no low was evaluated. Valley easing runs next.
- `low_before_easing_c` (optional, ledger only) aligns with `days`: the low in °C that would have been published before the valley lows rule, or null when the rule changed nothing. Absent where the rule is off. The published low is in `days`.
- `high_weather_correction_c`, `low_weather_correction_c` (optional, ledger only, added 25 Dec 2026) align with `days`: rule T1's weather-day correction as applied, in °C to two decimals (positive warms; never beyond 1.5 either way). Null when the rule ran on its faded habit alone or did not run that day. Absent when no day had the rule's numbers. A low is corrected after any halving or easing.
- Optional `weather` stores three arrays in the same order as `days`. `condition` and `snow_share` copy each issued value, with null for an unavailable value. `wind_max_kmh` is the maximum published hourly sustained speed over the complete climate day, null if any hour is unavailable. An absent `weather` means the issue has no archived weather columns. [Offline verification](handoff/41-overall-weather.md)
- `weights_as_of`, `scores_computed_at`, `stale`: as in the place file at that moment.
- Kitimat's first production morning row with `weather` measured 3,119 bytes including its newline (30 November 2026, data snapshot `a7728c3`). Two rows of that size would occupy 6,238 bytes per day, about 2.28 MB per year. The snapshot contained only the morning row for that date. Actual sizes vary with available sources, nulls and slots recorded. The preceding complete day used 5,648 bytes without the new columns.
- Scored nightly by `score.py` exactly like the consensus log, per slot: `live_issues.csv` (one row per line and lead, with `slot` and `slot_start`) and `scores.json` `live.issues.morning` and `live.issues.evening` (same measures, window and 20-day minimum as `live.consensus`).

### Shadow collection (not in the place file)
Saved on the `data` branch from 27 Nov 2026 for hourly forecasts, gusts and conditions later (`docs/research/HOURLY_AND_CONDITIONS.md`). Nothing below is published, scored or read by `publish.py`.

**Extra hourly variables**, `data/store/<place>/hourly/<YYYY-MM-DD>/<HHMMSS>Z_<source>.json` (`backend/wxc/refresh.py`), one file per deterministic pull:

| Field | Meaning |
|---|---|
| `source`, `api_model` | Pilot key and the id sent to Open-Meteo, as in the main pull. |
| `kind` | `extra_hourly`. |
| `fetched_at` | UTC time of the call (same as the main pull it follows). |
| `run` | The run's start (UTC): the newest run time of the source's metadata paths, or the fetch time when no metadata could be read. |
| `window` | `{"start", "end"}`: lead 0 to 144 h of that run, whole UTC hours (`start_hour`, `end_hour`). |
| `variables` | `wind_speed_10m`, `wind_direction_10m`, `wind_gusts_10m`, `cloud_cover`, `cloud_cover_low`, `cloud_cover_mid`, `cloud_cover_high`, `weather_code`, `snowfall`, `relative_humidity_2m`, `visibility`. A model without one sends nulls. |
| `runs`, `url`, `credit` | As in the main pull. |
| `response` | Open-Meteo's answer as sent (hourly, UTC). |

**Station hourly records**, `data/store/<place>/swob/` (`backend/wxc/swob_archive.py`), every field of every hourly SWOB record from the place's approved station:
- `fields.json`: `const` (the first value seen for each field that is almost always the same: units `-uom`, quality flags `-qa`, data flags, station names and ids, provider, dataset), `sets` (lists of the `const` keys known when records were written) and `geometry` (the station's coordinates as sent).
- `hourly-<YYYY-MM>.jsonl`: one line per observation hour, sorted, `{"t", "c", "v", "absent"?, "geometry"?}`. `t` is the observation time (UTC); `c` indexes `sets`; `v` holds every other field as sent, plus any constant field whose value differs; `absent` lists `sets[c]` keys the record did not carry; `geometry` only if it differs.
- Full record = `const` values for the keys in `sets[c]`, less `absent`, updated with `v` (`expand()`). Checked on 696 real records (29 Oct to 27 Nov 2026): every one rebuilt exactly.

### The "now" log and its scores (not in the place file)
From 28 Nov 2026 (`backend/wxc/nowcast.py`). Not shown in the app until verified.
- `data/store/<place>/now_log.jsonl`: one line per publish (every hourly run, and from 28 Nov 2026 evening the light "now only" run): `issued_at`, `method` (`median_v0`), `now` (what the file said: `observed_at`, `temp`, `precip_1h_mm`, `precip_now`, `condition`, `basis`; with a blend also `dew_point`, `humidity`, `station_values`, `blend` as published, and `blend_detail` `{fields, readings}`: per reading `[id, observed_at, temp, first_guess, age_h, error_share, status]`, the first guess at the reading's time and height, so the nightly can hide each station and redo the blend; null for a place without a station) and `strip`, a shadow hourly strip for the next 6 whole hours that is **not published**: per hour `h` (1 to 6), `valid` (UTC), `temp` (median of the sources), `precip_mm` (median, the hour ending then), `chance` (percent of sources with 0.2 mm or more), `wet` (chance 50% or more), `phase` (median snow share of the wet sources: 0.8 or more snow, 0.2 or less rain, between mixed), `cloud`, and `by_source` (`[temp, precip_mm, snowfall_cm, cloud_pct]` per source, in `by_source_fields` order, so other methods can be scored on the same record). About 3.4 KB a line.
- `data/store/<place>/live_now.csv` (nightly): every logged value next to the station's saved hourly record (`swob/`): `issued_at`, `lead` (0 = the published now, 1 to 6 = hours ahead), `valid`, `temp`, `obs_temp`, `wet`, `obs_wet` (0.2 mm or more in the hour), `phase`, `obs_phase` (wet-bulb rule). Lead 0: temperature against the hourly record nearest the issue time, falling against the hour that contains it.
- `data/store/<place>/now_scores.json` (nightly): per lead 0 to 6, `temp` `{miss, bias, n}` (deg C), `rain_or_snow` `{hit_rate, false_alarm_ratio, right, wet_hours, n}`, `phase` `{right, n}`; plus `since`, `issues`, `shown_in_app: false`. From 28 Nov 2026 evening also `hide_a_station` (last 30 days): `all` and per station `{n, miss, within_2c, n_vs_station_only, miss_same_readings, station_only_miss}` (deg C): each used station hidden in turn and estimated from the others as the run did, each reading counted once, next to the place's own station's reading as the estimate.

### Nearby station readings (not in the place file)
From 28 Nov 2026 evening (`backend/wxc/bcair.py`), on the `data` branch:
- `data/store/<place>/bc_air/hourly-<YYYY-MM>.jsonl`: one line per approved station and hour, sorted: `t` (UTC end of the hour the values average) and the Province file's meteorological columns as sent (strings): `EMS_ID`, `STATION_NAME`, `DATE_PST` (end of the hour, Pacific Standard Time all year), `TEMP`/`TEMP_UNIT` (`Deg.C`), `HUMIDITY`/`HUMIDITY_UNIT` (`% RH`), `WSPD_SCLR`/`WSPD_UNIT` (`m/s`), `WDIR_VEC`/`WDIR_UNIT`, `STATUS`. A row sent again with other content replaces the line.
- `data/store/<place>/bc_air/checks.json`: the checks' state between runs: per station id, `readings` (last 8 h), `hours` (1 failed or 0 passed per hour, 7 days), `gaps` (per day `[n, sum, sum of squares]` of buddy-check gaps, 30 days), `counted`, `set_aside`; `updated_at`.
- Licence: Open Government Licence - British Columbia; credit "Contains information licensed under the Open Government Licence – British Columbia."

## The backtest file and `backtest_file` (optional)
The numbers behind the "Tested on real Kitimat weather" card live in their own file on the same site, `backtest/<place>.json` (for example `https://deirdeezy.github.io/weather-consensus/backtest/kitimat.json`), because they change only when the backtest is run again. Formal schema: `docs/backtest-v1.schema.json`. Written by `backend/scripts/backtest.py` to `data/backtest/<place>.json` (committed) and published by `publish.py` compact with sorted keys, so the same results always give the same bytes. Only places with a backtest have it (Kitimat today). Every number is computed by that script; nothing is added by hand.

The place file carries only the pointer:

| Field | Type | Meaning |
|---|---|---|
| `backtest_file.path` | string | `backtest/<place id>.json`, relative to the place file. |
| `backtest_file.sha256` | string | SHA-256 of the file's exact bytes, lowercase hex. A reader downloads the file again only when this differs from its saved copy, and keeps a download only if its hash matches. |
| `backtest_file.bytes` | integer | The file's size. |

Readers: no pointer, no card (older place files, places without a backtest). A missing or unreadable backtest file hides the card and never touches the forecast. Readers that do not know `backtest_file` ignore it. The backtest file's fields:

How it was tested: the consensus is rebuilt day by day on each source's archived forecasts (Open-Meteo Previous Runs), with the same habit fix (30 days), weights (60 days) and guardrails as live, and each day uses only data from before it (`method.past_data_only`). Then every scored day is compared with the station.

| Field | Type | Meaning |
|---|---|---|
| `basis` | string | `backtest`. |
| `station` | object | `{"network", "id", "name"}`: the station scored against. |
| `scored_from`, `scored_to` | date | First and last day scored: 1 Jan to 30 Oct 2026 for Kitimat (10 months, not a full year). |
| `warmup_from` | date or null | Earliest forecast used; days before `scored_from` only fill the rolling windows. |
| `method` | object | `past_data_only` (true), `history`, `habit_days`, `weight_days`. |
| `baseline` | string | The one model alone it is compared with: `ecmwf_ifs`. |
| `leads[]` | array | Days 1 to 7: `{"lead", "high", "low", "rain"}`. `high` and `low`: `consensus`, `baseline` and `equal_weights` (average miss, deg C) and `days` scored. `rain`: `consensus` and `baseline` (average miss, mm), `days`, `brier_chance` (our chance of 1 mm or more) and `brier_climatology` (always saying the period's wet-day share); lower is better. |
| `...sources[]` | array | In `high`, `low` and `rain`: every single source alone against the consensus, `{"id", "miss", "consensus", "days"}`: the source's raw forecast miss and the consensus's miss on the same days (the consensus's scored days where that source has a forecast; fewer where its run stops short of that lead). The consensus wins only when its miss is strictly lower. |

Not in it: "a common free default" (a claim about other apps, not something we test).

## Beta: `today`, `hourly`, `blocks`, `days[].condition`, `verification` (optional)
Added 28 Nov 2026 without a version change. **All unverified**: the app shows them as a beta and makes no accuracy claim; methods in `docs/ALGORITHM.md`, "Hourly and conditions (beta)". Readers must accept other condition values and treat every value as optional.

Condition values: `clear`, `partly` (partly cloudy), `cloudy`, `rain`, `snow`, `mixed` (rain and snow), or null.

| Field | Type | Meaning |
|---|---|---|
| `days[].condition` | string or null | The day's general weather over its climate day (06 to 06 UTC, the same 24 hours as `high`, `low`, `precip_mm`). |
| `days[].snow_share` | number, optional | Added 29 Nov 2026. On wet days the share of `precip_mm` falling as snow (0 to 1) sets `condition` before rounding (0.8 or more snow, 0.2 or less rain, between mixed). Published places use P1 precipitation-weighted hourly phases where daily fixes and wet-bulb inputs permit, otherwise the median share from wet sources with snowfall data. Snow water is `precip_mm` × `snow_share`. Rain is the rest. The app shows snow depth at 10 to 1 (1 mm water ≈ 1 cm). Absent on dry days. |
| `days[].snow_cm` | number, optional | Added 22 Dec 2026 (beta). New snow expected in cm: each hour's snow water at 10 to 1, less melting near freezing (`docs/ALGORITHM.md`, 22 Dec 2026). Present with `snow_share`. Readers use it for the snow amount and fall back to `precip_mm` × `snow_share` in older files. |
| `days[].sky_breaks` | boolean, optional | Added 11 Dec 2026 (beta, unverified in the app). Present and only `true` when `condition` is `cloudy` on leads 1 to 3 and at least `k` of the 9 deterministic models show a sunny spell in daylight (daylit mean cloud 70% or less, with at least half of the daylit hours and at least 5 models present). App word: "Cloudy with sunny breaks". |
| Live sky word (days 1 to 3) | | From 12 Dec 2026 (owner approved 11 Dec 2026; beta, a live trial pre-registered in `docs/ALGORITHM.md`, "Sky word: equal weights after the pooled habit fix"). At the starting places, on days 1 to 3 when the shipped `condition` is `clear`, `partly` or `cloudy`, `condition` and `sky_breaks` come from the plain mean of each model's daylit cloud after its habit fix against GOES-18 (`verification.sky_method` `equal-habit-v1`); `sky_breaks` uses the same count and `k` over the models with a habit fix. A wet day, fewer than 5 models with a habit fix, today and days 4 to 14 keep the rule above. Searched-place documents are unchanged for now. |
| `today` | object | The current climate day (a searched place's own day outside British Columbia): `date`, `hours` `{from, to}` (UTC), `high`, `low` (deg C), `high_from`, `low_from` (`observed`: the station so far, or `forecast`: the rest of the day), `precip_so_far_mm` (the station, from `now`), `precip_rest_mm` (the forecast hours after the station's last one), `precip_mm` (both), `precip_chance_rest` (percent of sources with 1 mm or more in the rest of the day), `condition`, `verified` (false). |
| `hourly` | object | 48 hours from the current UTC hour, one array per field, all as long as `time`: `time` (UTC, the hour; temperature is instant, precipitation is the hour ending then), `condition`, `temp`, `feels_like` (deg C; from 25 Dec 2026 the official wind chill and humidex rules, and the US National Weather Service rules for a place in the US, see `docs/ALGORITHM.md`), `precip_chance` (percent of sources with 0.2 mm or more), `precip_mm`, `cloud_pct`, `wind_kmh`, `wind_dir_deg` (where the wind blows from; best effort), `snow_share` and `snow_cm` (added 22 Dec 2026, as in `days`, null when unknown, absent where no hour has a corrected wet-bulb, such as searched places). Plus `from`, `step_h` (1), `method`, `verified` (false). |
| `blocks` | object | The same for 3-hour blocks from 48 h to 96 h (16 blocks): `time` is the block's start, `temp` the mean of its 3 hours, `precip_mm` its total, `precip_chance` the share of sources with 0.2 mm or more in it; `step_h` 3. |

From 4 Dec 2026 (to-do #75) every place has these blocks. Where no station scores the hours (a catalogue place, or a town blend such as Terrace), `method` is `plain_average_beta_v1`: a plain average of the sources, no habit fix, no nudge. Elsewhere it stays `beta_v1`. Readers must accept other method values.
| `verification` | object | `verified` and `unverified` (lists of the beta fields: `days.condition`, `days.snow_share`, `days.sky_breaks`, `today`, `hourly`, `blocks`, `now.condition`), `conditions_verified` (condition classes that passed their backtest; empty today), `day_condition_hours`, `note`, and optional `sky_method` (added 12 Dec 2026, files from `publish.py` only): `equal-habit-v1` while the live sky word is on (days where it cannot be made still carry the shipped word), `shipped` after the nightly trial switched back. Readers must accept other values. A field moves to `verified` only after its backtest passes (docs/BUILD_PLAN.md). |

Size: Kitimat's file was 19.5 to 20.0 KB with the beta blocks (28 Nov 2026), up from about 14.7 KB.

**Agreement** (added 5 Dec 2026, to-do #93; optional, schema version unchanged; `docs/ALGORITHM.md`, "Agreement"). `hourly` and `blocks` each also carry:

| Field | Type | Meaning |
|---|---|---|
| `agreement` | array of integer or null | As long as `time`. Share of the models present whose temperature is within 2 deg C of the published `temp`, whole percent (0 to 99). Shown and published at most 99% (owner decision 6 Dec 2026, to-do #100): no forecast is certain. Null with fewer than 3 models. Tiers: High 75 and up, Medium 50 to 74, Low under 50. How closely the models match each other, not how right they are: never label it Certainty or an accuracy. |
| `by_source` | object | Keyed by source id (the ids in `sources[]`). Each value `{"temp": [...], "precip_mm": [...]}`, arrays as long as `time`, null where that model has no value: temperature in deg C (a block: the mean of its 3 hours; as the blend used it, after the habit fix where the place has one and the same nudge), precipitation in mm (a block: its total). 1 decimal. A source with no value at all is left out. |

Readers must accept files without either field (no badge). with 9 models `agreement` and `by_source` add about 5.8 KB to a place file (measured on a 9-model synthetic fixture, compact JSON: hourly 2,974 to 7,199 bytes, blocks 1,042 to 2,643).

## `now` (optional)
The latest observation at the place's approved station (the newest minute or hourly record, value by value), and what the station has seen so far in the current climate day. Written by `backend/wxc/obs.py` from ECCC's real-time SWOB (MSC GeoMet `swob-realtime`). Observations, not a forecast: the name `today` is kept for a later lead 0 forecast, and `days` still starts at day 1.

Station rule: a place has `now` only if `config/places.json` approves a station for it (`obs_station`), the station is run by ECCC itself (no NAV CANADA or partner stations), and it is within 10 km of the place. Today only Kitimat (Kitimat Forest Ave, 2.0 km).

From 28 Nov 2026 evening (owner decision), `temp`, `dew_point` and `humidity` can be **blended** from the place's own station and nearby openly licensed stations (`config/places.json` `nearby_stations`: the BC air network, Open Government Licence - British Columbia). `blend` says how and from which stations; `basis` marks those values `blended` and `values_from` names them `blend`; `station_values` keeps the station's own. Every other value stays the station's. When the blend falls back (`blend.status` `station_only`), the three values are the station's and `blend.reason` says why. Method: `docs/ALGORITHM.md`, "Now from several stations".

| Field | Type | Meaning |
|---|---|---|
| `observed_at` | UTC time | Time of the newest record any current value came from: `values_from.minute_at` if any value came from the minute record, otherwise `values_from.hourly_at`. Show its age; the app dims values after 3 h and hides them after 12 h. |
| `values_from` | object, optional | Which SWOB record the current values came from (added 26 Nov 2026; absent in older blocks, which are all hourly). `minute_at`: time of the minute record used, or null if none was used. `hourly_at`: time of the newest hourly record (pressure, tendency, `precip_1h_mm` and the so-far values always come from hourly records). `temp`, `dew_point`, `humidity`, `wind`, `gust`: `"minute"` or `"hourly"` each, or `"blend"` (from 28 Nov 2026 evening: the value is the blend, see `blend`). Readers must accept other values. |
| `fetched_at` | UTC time | When the backend last got a good answer from ECCC. After a refusal the previous block is published again, unchanged. |
| `source` | string | `ECCC SWOB real-time (MSC GeoMet swob-realtime)`. |
| `station` | object | `{"network", "id", "name", "distance_km"}`: ECCC climate id (`network` `NOAA`: GHCN id, for a US place read from api.weather.gov, `backend/wxc/noaa_obs.py`, from 22 Dec 2026; hourly reports, `precip_now` always null), display name, distance from the place's point (km, 1 decimal; 1 km = 0.62 mi). |
| `temp`, `dew_point` | number or null | deg C, 1 decimal (SWOB `air_temp`, `dwpt_temp`), from the record named in `values_from`. |
| `humidity` | integer or null | Relative humidity, percent (`rel_hum`). |
| `wind_kmh`, `wind_dir_deg` | number, integer or null | 2-minute mean wind at 10 m (1 km/h = 0.62 mph) and the direction it blows from, degrees true, 0 to 359 (`avg_wnd_spd_10m_pst2mts`, `avg_wnd_dir_10m_pst2mts`; the 10-minute mean if those are missing). |
| `gust_kmh` | number or null | Highest wind speed in the last 10 minutes (`max_wnd_spd_10m_pst10mts`). |
| `pressure_kpa` | number or null | Mean sea level pressure, kPa, 2 decimals (`mslp` / 10; 1 kPa = 0.2953 inHg). |
| `pressure_tendency` | string or null | `rising`, `falling` or `steady` over 3 h, from the WMO tendency code (table 0200: 0 to 3 rising, 4 steady, 5 to 8 falling; a net change of 0 is steady). Readers must accept other values. |
| `pressure_change_3h_kpa` | number or null | Net change over 3 h, kPa (`pres_tend_amt_pst3hrs` / 10). |
| `precip_1h_mm` | number or null | Precipitation in the hour ending at `values_from.hourly_at` (`observed_at` in older blocks), mm (`pcpn_amt_pst1hr`). |
| `high_so_far`, `low_so_far` | number or null | Highest and lowest temperature in the hourly records after `so_far_since` (`max_air_temp_pst1hr`, `min_air_temp_pst1hr`), deg C. Null before the first hour is in. |
| `precip_so_far_mm` | number or null | Sum of the hourly amounts after `so_far_since`. Null if any of those hours is missing, as a value or as a whole record (a station gap), because the sum would undercount. |
| `snow_1h_cm`, `snow_so_far_cm` | number, optional | Added 23 Dec 2026. New snow in cm in the last hour and since `so_far_since`, present only when snow alone fell: every hour that measured 0.1 mm or more had a wet-bulb of 0.5 deg C (32.9 deg F) or less, from the station's own temperature and humidity. An estimate from measured water at 10 to 1, less melting near freezing (`wxc.phase.fell_as_snow`); not a snow ruler. `snow_1h_cm` is 0 after a dry hour on a day of snow alone. ECCC stations only. |
| `so_far_since` | UTC time | Start of the climate day: 06 UTC, the same day boundary scoring uses. Start of the place's own day for a searched place outside British Columbia. Show it in the phone's own time zone. |
| `so_far_hours` | integer | How many hourly records the so-far values cover (0 to 24). |
| `precip_now` | object or null, optional | Added 28 Nov 2026. Precipitation falling now, **measured**, from the minute records of the last 15 minutes: `observed_at` (newest minute record), `falling` (true when the weighing gauge's 10-minute amount `pcpn_amt_pst10mts`, used only with data flag 1, is 0.1 mm or more, or the tipping bucket `rnfl_amt_pst1mt` tipped in the last 10 minutes; null when neither is readable), `phase` (`rain`, `snow`, `mixed` or null; only when falling: wet-bulb 2.0 deg C or more rain, 0.5 or less snow, between mixed, a tip in that band means rain; without a wet-bulb, air above 4.5 deg C rain, 0 or below snow), `gauge_10min_mm`, `rain_gauge_10min_mm` (sum of the last 10 minutes' tips, null with fewer than 8 minutes), `wet_bulb`, `wet_bulb_from` (`minute` or `hourly`), `air_temp`. Null when no minute record is 20 minutes old or newer. |
| `condition` | object, optional | `class` is `clear`, `partly`, `cloudy`, `rain`, `snow`, `mixed` or null. When a station precipitation reading exists, `falling` requires at least two independent signals to agree among: the weighing gauge (0.1 mm or more in 10 minutes), the tipping bucket (0.2 mm or more in 10 minutes, after `obs.py`'s cold lone-tip rule), and the forecast hour models (`wet`, chance 50% or more, or precipitation 0.2 mm or more; all model fields count as one signal). Exception: the weighing gauge alone at 0.5 mm or more in 10 minutes confirms falling. When only one signal fires and is not confirmed, `falling` is false, `class` uses `cloud_pct`, `basis.falling` is `"unconfirmed"`, and optional `override` (`{"said", "by", "missing"}`, added 21 Dec 2026) records the overridden phase, signal name and missing confirming signals. Without a station precipitation reading, the forecast models decide. When falling and daily fixes exist, `phase` uses P1 on the final station temperature and humidity or dew point (basis `measured`), then the nearest forecast hour (basis `forecast`). Without P1, the measured phase takes priority over the forecast. Dry hours use `cloud_pct`, the median at `forecast_hour` (under 30% clear, 30 to 70% partly, over 70% cloudy). The `method` remains `median_v0`. Readers must accept other class values. |
| `fog_hint` | object, optional | Added 13 Dec 2026 (beta). Present when the gauge station's own latest measured reading meets rule D2 (`docs/ALGORITHM.md`: relative humidity 97% or more, air temperature minus dew point 1.0 deg C or less, wind 10 km/h or less), whether or not precipitation is falling, and, since 19 Dec 2026, ECCC's public forecast names fog or mist for the current part of the day or a fog alert is in force. Uses `station_values` when a blend is active, never blended or model values. Shown as "Possible fog", not a forecast: `{"basis": "station", "humidity": <int>, "spread_c": <number, 1 decimal>, "wind_kmh": <number, 1 decimal>, "observed_at": <UTC time>, "rule": "D2, docs/ALGORITHM.md"}`, plus optional `"while_falling": true` when precipitation is falling (`precip_now.falling` or `condition.falling` is true, or `condition.class` is `rain`, `snow` or `mixed`). |
| `basis` | object, optional | Added 28 Nov 2026. For every value of the block that has one, `"measured"` (the station), `"blended"` (from 28 Nov 2026 evening: several stations and the forecast, see `blend`), `"forecast"` or `"unconfirmed"` (added 21 Dec 2026: `falling` when a single precipitation signal lacked a second confirming signal); keys are this block's field names and, for the condition, `condition`, `falling`, `phase`, `cloud_pct`. A null value has no entry. Readers must accept other values. |
| `station_values` | object, optional | Added 28 Nov 2026 evening, only when `blend.status` is `blended`: the station's own `temp`, `dew_point`, `humidity` before the blend. |
| `blend` | object, optional | Added 28 Nov 2026 evening, for a place with nearby stations (`backend/wxc/nowblend.py`). `status`: `blended` or `station_only` (readers must accept others); `reason`: why it fell back, or null; `method` (`oi_v1`); `at`: when the blend was made (UTC); `first_guess`: our forecast for the place at `at`, deg C; `station_count`: stations used for temperature; `oldest_at`, `newest_at`: the oldest and newest reading used (show their ages, not `at`); `credit`: the Province's licence statement; `stations`: every station considered, in order (the place's own first): `id`, `name`, `network`, `role` (`station` or `nearby`), `distance_km` from the place's point, `observed_at` (for the BC air stations the end of the hour the values average), `age_min` at `at`, `temp`, `dew_point` (deg C; for BC air stations from temperature and humidity), `status` (`used`, `failed`, `set aside`, `too old`, `missing`, `not used`), `checks_failed` (`range`, `dew_range`, `internal`, `step`, `stuck`, `buddy`, `dew_buddy`), `weight` (share of the temperature blend, or null), `used_for_dew_point`. About 2.2 KB. |

Notes:
- Current values (temp, dew point, humidity, wind, gust) come from whichever record is newer, the minute or the hourly one. A minute value is used only if it has a quality flag and the flag is "passed" (100); otherwise the hourly value is used, so a value is not left blank just because the minute record lacks it. Minute records carry no flag on dew point, wind or gust (checked on 200 records, 25 and 26 Nov 2026), so today those come from the hourly record.
- An hourly value whose SWOB quality flag is there and not "passed" (100) is published as null.
- Which SWOB fields measure precipitation (SWOB-ML User Guide v8.17, 15 Jul 2026, section 5.2.3, https://dd.weather.gc.ca/today/observations/doc/SWOB-ML_Product_User_Guide_v8.17_e.pdf): "precipitation" elements come from the all-weather weighing gauge (rain and snow); "rainfall" elements from the tipping bucket (liquid only). Kitimat Forest Ave has no precipitation-type sensor and no cloud sensor.
- The observation's feels like is not published: the app works it out from `temp`, `wind_kmh` and `dew_point` by the rule for the place's country (docs/ALGORITHM.md, "Feels like").

Example (real data, Kitimat Forest Ave, fetched 26 Nov 2026 01:07 UTC; saved answers in `tests/fixtures/`). Temperature and humidity are from the 01:07 minute record, the rest from the 01:00 hourly record. The 22:00 record is missing (a station gap), so there is no precipitation total. Tendency is null because the station's hourly records since the gap (23:00 to 01:00) carry no tendency:

```json
"now": {"observed_at": "2026-11-26T01:07:00Z", "fetched_at": "2026-11-26T01:07:44Z", "source": "ECCC SWOB real-time (MSC GeoMet swob-realtime)", "station": {"network": "ECCC", "id": "1064324", "name": "Kitimat Forest Ave", "distance_km": 2.0}, "values_from": {"minute_at": "2026-11-26T01:07:00Z", "hourly_at": "2026-11-26T01:00:00Z", "temp": "minute", "dew_point": "hourly", "humidity": "minute", "wind": "hourly", "gust": "hourly"}, "temp": 3.7, "dew_point": 3.7, "humidity": 100, "wind_kmh": 0.3, "wind_dir_deg": 190, "gust_kmh": 2.6, "pressure_kpa": 99.98, "pressure_tendency": null, "pressure_change_3h_kpa": null, "precip_1h_mm": 0.0, "high_so_far": 4.0, "low_so_far": 1.9, "precip_so_far_mm": null, "so_far_since": "2026-11-25T06:00:00Z", "so_far_hours": 18}
```

## Example
Day 1 and day 14 from the first live run, Kitimat (real data, issued 25 Nov 2026 03:42 UTC). Shortened (`...`) and spaced for reading; the published file has no spaces or line breaks.

```json
{
  "schema_version": 1,
  "place": {"id": "kitimat", "name": "Kitimat", "lat": 54.0536, "lon": -128.6336, "elevation_m": 98, "timezone": "America/Vancouver", "truth_station": {"network": "ECCC", "id": "1064324", "name": "Kitimat Forest Ave"}, "consensus_only": false},
  "issued_at": "2026-11-25T03:42:27Z",
  "issue_date": "2026-11-24",
  "newest_run_at": "2026-11-24T18:00:00Z",
  "fresh_data_at": "2026-11-25T03:42:10Z",
  "stale": false,
  "stale_after_hours": 6,
  "weights_as_of": "2026-11-24",
  "units": {"temperature": "degC", "precipitation": "mm", "chance": "percent"},
  "sources": [...],
  "days": [
    {"day": 1, "date": "2026-11-25", "high": 6.3, "low": 2.4, "precip_mm": 21.2, "precip_chance": 100, "certainty": 91, "tier": "High",
      "weights": [
        {"id": "ukmo_seamless", "weight": 0.167},
        {"id": "icon_seamless", "weight": 0.147},
        {"id": "ecmwf_aifs025_single", "weight": 0.146},
        {"id": "gem_seamless", "weight": 0.14},
        {"id": "ecmwf_ifs", "weight": 0.105},
        {"id": "meteofrance_seamless", "weight": 0.093},
        {"id": "gfs_seamless", "weight": 0.09},
        {"id": "jma_seamless", "weight": 0.069},
        {"id": "cma_grapes_global", "weight": 0.044}
      ]},
    ...,
    {"day": 14, "date": "2026-12-08", "high": 2.1, "low": -3.5, "precip_mm": 5.6, "precip_chance": 66, "certainty": 67, "tier": "Medium",
      "weights": [
        {"id": "ecmwf_aifs025_single", "weight": 0.35},
        {"id": "normal", "weight": 0.35},
        {"id": "gfs_seamless", "weight": 0.3}
      ]}
  ],
  "credits": [...]
}
```

When the optional named-place catalogue is enabled, `places.json` contains version 1 and a `places` array with id, name, coordinates, timezone and `station_checked`. Model-only place files carry `place.verification_note` with “local track record unavailable”. Their high, low and precipitation amount are the separate arithmetic means of available deterministic models. Certainty and tier are null.

A scored place before its first scoring (added 4 Dec 2026): a place with a truth station whose nightly `scores.json` does not exist yet (Terrace on 4 Dec 2026, the hours between becoming a town blend and its first nightly scoring) is published exactly as a model-only place: `truth_station` null, `consensus_only` true, `verification_note`, `weights_as_of` and `scores_computed_at` null, equal weights, no Certainty, no normal, no `track_record`, no beta blocks and no `now`, and only the Open-Meteo credits. `publish.py` logs a refusal (kind `publish`, "no scores.json yet: published as a plain average until scoring runs"), prints a GitHub Actions warning and does not fail the run. The next hourly publish after the nightly scoring writes the scored file. No saved pulls is still an error that fails the run.


## ECCC forecast log (data branch only, not published; added 30 Nov 2026)
`eccc_forecast_log/<site>/<YYYY-MM>.jsonl` on the `data` branch: one line per new ECCC city forecast issue for the site (`backend/wxc/citypage.py`, `log_forecast`), append-only, deduplicated by issue time plus content. Used only by the shadow score (`backend/wxc/eccc_shadow.py`, `<place>/eccc_shadow.json` and `.csv`), never published or shown.

| Field | Meaning |
|---|---|
| `format` | 1. |
| `site`, `name` | ECCC site code and name. |
| `issued_at`, `utc_offset_h` | ECCC's `forecastIssue` (UTC) and the local offset it states. |
| `amendment` | 0 for the first content seen for this issue time; 1, 2 ... for later different content with the same issue time. |
| `file`, `file_sent_at`, `fetched_at` | The Datamart file it came from, when ECCC sent it (from the name), when we first read it. |
| `forecast_hash` | First 16 hex digits of SHA-256 over the periods (the deduplication key with `issued_at`). |
| `regional_normals` | `[{"class", "value"}]` as sent. |
| `periods[]` | Per forecast period: `name` (textForecastName: Today, Tonight, Tuesday...), `label`, `text` (textSummary as sent), and the XML's structured values: `temperatures` `[{"class": "high"/"low", "value"}]`, `pop` (percent or null when ECCC states none), `precip` `{"type", "start", "end", "accumulation": [{"name", "amount", "units"}]}` (start and end as sent: on 30 Nov 2026 they read as hours from 00 UTC of the issue date; not documented by MSC, not used), `winds` `[{"index", "rank", "speed", "gust", "direction", "bearing"}]` (km/h), `wind_chill` and `humidex` `[{"class", "value"}]`, `frostbite`, `icon` (ECCC icon code), `summary` (abbreviated forecast), `humidity`. |
| `recovered` | Only on lines added later by `backend/scripts/eccc_backfill.py`: where the line came from. On lines from the MSC Datamart's dated folders (`--datamart`), `fetched_at` is the send time of the file read, at or after the issue's first file (never earlier), because we did not read it live. |

Size: about 5.2 KB a line raw, 1.0 KB compressed (Kitimat, 30 Nov 2026 12:00 UTC issue).

## Nightly sky truth and issued sky log (data branch only, not published; added 11 Dec 2026)
Saved on the `data` branch by `backend/scripts/sky_nightly.py` for scoring sky rules (including "Cloudy with sunny breaks") on 2027 data. Neither file is published to Pages or read by the app.

- `data/store/<place>/sky/truth.jsonl`: one JSON line per `(date, source)`, sorted and replaced on `(date, source)`. Fields: `date`, `source` (`"goes"` or `"observer"`), `cloud` (mean cloud %, 1 decimal), `cls` (`"clear"`, `"partly"`, `"cloudy"`), `sun` (boolean), `word` (`"sunny"`, `"partly"`, `"breaks"`, `"cloudy"`), `sun_dsr` (boolean or null), `hours` (sample count), `scans_missing` (integer). Raw satellite values and observer rows are not saved.
- `data/store/<place>/sky/issued.jsonl`: one JSON line per `(issue_date, date)` for leads 1 to 3 from `public/<place>.json`, sorted and replaced on `(issue_date, date)`. Fields: `issue_date`, `date`, `lead` (1 to 3), `condition`, `sky_breaks` (boolean). From 12 Dec 2026, when the same publish wrote `sky/latest.json`, also: `sky_method`, `dry` (the shipped class was clear, partly or cloudy), `habit_word` (the live rule made a word), `shipped_condition`, `shipped_sky_breaks` (the shipped rule's word, computed in the same publish, not published).

### Live sky word records (data branch only, not published; added 12 Dec 2026)
- `data/store/<place>/sky/models.jsonl` (the four starting places): one line per date, upserted by date (a value already saved is kept when a later run lacks it): `{"date", "lead": {"1": {model: cloud %}, "2": {...}, "3": {...}}}`. Each deterministic-pool model's mean cloud over the local day's daylit hours (sun 5 degrees or more, at least half the hours), from the Open-Meteo Previous Runs API (`cloud_cover_previous_day1` to `3`), 1 decimal. Written nightly for yesterday by `sky_nightly.py`; `--backfill DAYS` fills earlier days.
- `data/store/<place>/sky/latest.json`: written by every publish from the store: `issued_at`, `issue_date`, `sky_method`, and `days[]` for days 1 to 3 with `day`, `date`, `dry`, `published` and `shipped` (`condition`, `sky_breaks`), and `habit` (the live rule's `condition`, `sky_breaks`, `cloud`, `models`, or null). `sky_nightly.py` copies the shipped word into `issued.jsonl` when its `issued_at` matches the place file's.
- `data/store/sky/trial.json`: the nightly trial score (`backend/scripts/sky_trial.py`): `method`, `first_live_day`, `days` (scored days, at most 60), `words`, `published` and `shipped` (share right, 0 to 1), `difference`, `interval95` (`[low, high]` once 30 days are scored, else null), `early_check` (the one look at 30 days), `state` (`running`, `switched_back` or `kept`; a verdict is final), `verdict`, `updated_at`, `bootstrap`, `rule`. `publish.py` uses the shipped rule when `state` is `switched_back`.

## `public/sky/habit.json` (published; added 12 Dec 2026)
Written by `publish.py` on every run beside the place files, for the phone and the website to use for searched places later (not read by them yet). Beta, unverified.

| Field | Meaning |
|---|---|
| `version` | 1 |
| `method` | `equal-habit-v1` (docs/ALGORITHM.md, "Sky word: equal weights after the pooled habit fix") |
| `in_force` | `equal-habit-v1`, or `shipped` after the trial switched back (then readers should use the shipped word) |
| `issue_date`, `computed_at` | The issue date the habit fix applies to (forecasts issued that day) and when the file was written (UTC) |
| `window_days`, `min_days` | 30 (the target dates before `issue_date`) and 10 (fewest place-days for a value) |
| `places` | The four starting places the values are pooled over |
| `leads` | `{"1": {model: {"b", "days"}}, "2": ..., "3": ...}`: `b` the habit fix in cloud percent (mean of model minus GOES-18 day cloud over the four places, null with fewer than 10 place-days), `days` the place-days used. A searched place subtracts `b` from each model's daylit cloud, then takes the plain mean of the models that have one (5 or more). |
| `note` | Plain-language summary |
