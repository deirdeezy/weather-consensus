# Douglas Channel marine-v1

Marine is its own tab on iPhone (Weather, Radar, Consensus, **Marine**, Places) and its own page in the Mac window (owner decision, 3 Dec 2026, to-do #74). It shows one coastal area at a time, Douglas Channel for now; an area picker appears once a second area exists. Its cache, data product and model calculations are independent of the land forecast. The phone only downloads a named-area file from the existing Pages host.

## What the tab shows, top to bottom

1. **Warnings**, only when ECCC lists one, or when the warning check is not current (stale, cached, incomplete or missing). Never an all-clear or "safe".
2. **Right now**: the Nanakwa Shoal buoy as tiles (wind with compass arrow and level, waves, water temperature) and its age. Over 3 hours old, the values are hidden.
3. **ECCC forecast**: ECCC's text word for word, with its top wind as a level. The 3-day outlook folds open.
4. **Next hours**: wind chart (12 hours on iPhone, 24 when wide) with direction arrows, knots per hour, gusts, rain bars, the Now line and the ECCC level lines.
5. **Next days**: one row per local day with the wind range, level, a range bar, strongest gust and rain.
6. **Trip planner**: launch and return pickers, the wind at each end, the strongest model wind in the trip, and the same chart between the two times.
7. **Tides**: a link to the official CHS prediction (no CHS values in the app).
8. **Fishing**: sunrise and sunset, moon, water temperature, DFO subarea, what to try, and DFO links.

The info button opens **Marine details**: the wind levels and their source, model grid points and runs (ECCC HRDPS and RDPS via Open-Meteo), the file's clocks and every source and licence. Each card keeps one linked credit line.

### Wind levels

From ECCC's [Guide to marine weather forecasts](https://www.canada.ca/en/environment-climate-change/services/general-marine-weather-information/publications/guide-forecasts.html) (Marine Alerting Program; page modified 2026-10-27), applied to the mean wind, not gusts:

| Level | Mean wind |
| --- | --- |
| Light to moderate | under 20 kt |
| Strong wind | 20 to 33 kt |
| Gale force | 34 to 47 kt |
| Storm force | 48 to 63 kt |
| Hurricane force | 64 kt or more |

ECCC sets no knot boundary between light and moderate, so those are one band. Every level is shown as a word and a colour; the app never says "safe" or "go".

Gusts get their own pill when they reach 20 kt or more and a higher level than the mean wind: Strong gusts (20 to 33 kt), Gale-force gusts (34 to 47), Storm-force gusts (48 to 63), Hurricane-force gusts (64+). It sits beside the wind level in Right now, Next hours, Next days and the Trip planner, so a calm wind level never stands alone beside strong gusts. Model gusts are Open-Meteo's `wind_gusts_10m`, the highest gust in the preceding hour, while wind is the hourly mean, so gusts often run well above the wind. Speeds are in knots with km/h or mph per the app's units.

### Debug launch arguments

- `-fixture -marineFixture -now 2026-12-03T21:22:47Z -tab marine` opens the tab on the recorded 3 Dec 2026 file (`PreviewContent/preview-marine-douglas-channel-2026-12-03T2122Z.json`).
- `-marineSection now|forecast|hours|days|trip|tides|fishing|footer` scrolls to a section (add `-end` to show its bottom).

## Corrected model wind

Raw ECCC HRDPS and RDPS model winds read low inside Douglas Channel. Before blending each hourly file, the publisher adjusts each model grid using direction-sector quantile mapping fitted against buoy 46181 at Nanakwa Shoal over 19 Jan 2024 to 6 Dec 2026 UTC (`config/marine/douglas-channel-wind-fix.json`, built by `backend/scripts/build_wind_fix.py`). Separate tables cover HRDPS leads under 48 hours, RDPS leads under 48 hours, and RDPS leads 48 hours or more; HRDPS rows at 48 hours or more and rows without wind or direction keep their raw model values. Corrected wind is floored at the raw model wind so the adjustment never lowers a forecast. Raw gusts stay visible as `gust_model`, and published `gust` is `max(raw gust, corrected wind)` whenever either exists so gusts never sit below the corrected mean wind. Saved model state keeps raw grids untouched so the correction runs fresh each hour, and each blended hour keeps the mean of the raw model winds as `wind_model` alongside the corrected `wind`. ECCC's own marine forecast text, warnings and live buoy observations are never changed.

## Published file

The publisher writes `public/marine/douglas-channel.json`. All timestamps are whole Unix seconds in UTC. The app displays the selected area's IANA time zone. A date picker includes the calendar day for each trip leg. A reversed or zero-length trip requires a later return. Clocks and data ages keep updating while the tab is open. [Formal schema](marine-v1.schema.json)

| Field | Meaning |
| --- | --- |
| `version`, `area`, `published` | Schema version 1, allowlisted area ID and publication time. Readers validate the area, ECCC site, buoy and CHS reference station. |
| `official` | Nullable ECCC bulletin. `updated` is the feature update, `checked` is the last successful check, and each regular, extended or wave product retains its own issue time and area. Each job tries ECCC up to 3 times, 10 s apart. A copy of the same bulletin whose `updated` is up to 60 s behind the saved one (ECCC answers from more than one server) counts as a check. A refused check keeps the last bulletin exactly as it was, original clocks and `complete` included, so the app can tell from `checked` how old the check is (usable for 90 minutes, as on land). `complete` is false only when the warning list itself could not be read. An absent or unparseable warning list cannot yield an all-clear. |
| `official.events` | The issued English location, event name and status. The source record can omit start and expiry times. The app shows a warning snapshot only after a complete network-backed check within 90 minutes and a feature update within 12 hours. Future legs reference the last check. Neither a failed fetch nor a cached file establishes current warning status. |
| `buoy` | Nullable observation with station and measurement time. Heights are metres, water temperature °C, wind and gust m/s and direction degrees true. NDBC missing values become null. Values more than three hours old are hidden behind a stale status. |
| `model.wind_fix` | Optional metadata recording whether every active grid was wind-adjusted (`adjusted`), the reference buoy (`46181`) and the fitted end timestamp (`fit_end`, or null when unadjusted). |
| `model.grids` | Each contributing ECCC atmospheric model, its selected grid centre, the latest available model initialization according to Open-Meteo metadata, and optional `wind_adjusted` flag. The requested point is the Nanakwa Shoal buoy. The publisher rejects returned grids farther than 20 km (12 mi) away. Coastal terrain remains unresolved even inside this bound. |
| `model.hours` | Hourly wind and gust in km/h, wind direction from true north, preceding-hour precipitation in mm, visibility in metres, plus optional raw `wind_model` and `gust_model` in km/h. Numeric fields are nullable. Wind, `wind_model`, precipitation and visibility are arithmetic means of the available values; gust and `gust_model` take the highest available model value (to-do #77, 5 Dec 2026). Direction uses the speed-weighted circular mean and becomes null when the vectors cancel. A single available model supplies its own values. Each row identifies contributing models. |
| `tides` | Link-only station reference and Chart Datum. The file contains zero CHS prediction samples. The app validates the reference before offering the station link. |
| `credits` | Attribution, source and applicable licence links. The client restricts external credit links to known HTTPS hosts. |

The publisher includes the current hour and up to 72 hours ahead while source data exist. The reader hides model hours when the file exceeds six hours or a contributing model run exceeds 18 hours. The daily range covers the available hours within each local calendar day. Each trip endpoint uses the containing forecast hour. The app accepts a valid newer response, writes it atomically, and labels a recovered local file as cached. A failed or older response leaves the newer saved copy available. Buoy observations and official forecast text retain their own timestamps.

The screen uses the app's Beta pill on derived model, trip, lunar, daylight and fishing information. A Debug-only toggle illustrates tide height, high and low water and rising or falling water on a fictional gauge. Release links to the official CHS curve. Ramp thresholds remain a future user-entered feature. A verified local current product is required before displaying current or slack.

## Workflows (wired 3 Dec 2026)

- Hourly (`backend/ci/hourly.sh`, `.github/workflows/refresh.yml`): after the land publish and before the save of `data/store`, `publish_marine.py --state-dir data/store/marine`. It refreshes the fixed ECCC feature and buoy, checks the two free model metadata endpoints, and fetches a model only on a newly available run. ECCC requests wait two seconds. Model requests use the shared pacing client. A failure is a warning; the job then restores the last good file so the Pages upload keeps it.
- Now only (`now.sh`), nightly and its retry job (`nightly.sh`): the Pages upload replaces the whole site, so each runs `publish_marine.py --state-dir data/store/marine --restore` before the save. No provider is fetched and no clock moves forward. Until the first hourly snapshot exists this is a warning only.
- `tests/test_marine_ci.py` checks the order in each script.
- After rollout: confirm the marine URL returns its own schema, check the source clocks and warning state on a phone, and check that the next now-only and nightly deployments keep the file. The local default state folder is the ignored `data/cache/marine`.

For another BC area, add an explicit place-to-area mapping and verified ECCC feature, buoy, grid anchor and tide-station relationship. Verify the DFO subarea and local fishing sources before adding its guide. The decoder, model blend, cache, clock checks and trip timeline can be reused. [Source register](SOURCES.md)

## Simulator views

iPhone 17e simulator, Debug build, recorded 3 Dec 2026 file and its publication clock (2:22 PM local), light appearance. Resized to 500 px wide (Mac window 800 px), 256 colours, no metadata. The SAMPLE tide curve is the separately labelled synthetic example (Debug only).

[Top of the tab](tab.png) · [Next hours](hours.png) · [Next days](days.png) · [Trip planner](trip.png) · [Fishing](fishing.png) · [Mac window](mac.png) · [SAMPLE tide curve](tide-sample.png)
