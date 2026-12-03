# Douglas Channel marine-v1

Open Weather at Kitimat or MK Bay Marina and choose **Marine & Fishing**. Conditions, Trip and Fishing are sections of one sheet. Its cache, data product and model calculations are independent of the land forecast. The phone only downloads a named-area file from the existing Pages host.

## Published file

The publisher writes `public/marine/douglas-channel.json`. All timestamps are whole Unix seconds in UTC. The app displays the selected area's IANA time zone. A date picker includes the calendar day for each trip leg. A reversed or zero-length trip requires a later return. Clocks and data ages continue to update while the sheet is open. [Formal schema](marine-v1.schema.json)

| Field | Meaning |
| --- | --- |
| `version`, `area`, `published` | Schema version 1, allowlisted area ID and publication time. Readers validate the area, ECCC site, buoy and CHS reference station. |
| `official` | Nullable ECCC bulletin. `updated` is the feature update, `checked` is the last successful check, and each regular, extended or wave product retains its own issue time and area. A refused check retains the original clocks and sets `complete` false. An absent or unparseable warning list cannot yield an all-clear. |
| `official.events` | The issued English location, event name and status. The source record can omit start and expiry times. The app shows a warning snapshot only after a complete network-backed check within 90 minutes and a feature update within 12 hours. Future legs reference the last check. Neither a failed fetch nor a cached file establishes current warning status. |
| `buoy` | Nullable observation with station and measurement time. Heights are metres, water temperature °C, wind and gust m/s and direction degrees true. NDBC missing values become null. Values more than three hours old are hidden behind a stale status. |
| `model.grids` | Each contributing ECCC atmospheric model, its selected grid centre, and the latest available model initialization according to Open-Meteo metadata. The requested point is the Nanakwa Shoal buoy. The publisher rejects returned grids farther than 20 km (12 mi) away. Coastal terrain remains unresolved even inside this bound. |
| `model.hours` | Hourly wind and gust in km/h, wind direction from true north, preceding-hour precipitation in mm, visibility in metres. Numeric fields are nullable. Arithmetic means use the available values per variable. Direction uses the speed-weighted circular mean and becomes null when the vectors cancel. A single available model supplies its own values. Each row identifies contributing models. |
| `tides` | Link-only station reference and Chart Datum. The file contains zero CHS prediction samples. The app validates the reference before offering the station link. |
| `credits` | Attribution, source and applicable licence links. The client restricts external credit links to known HTTPS hosts. |

The publisher includes the current hour and up to 72 hours ahead while source data exist. The reader hides model hours when the file exceeds six hours or a contributing model run exceeds 18 hours. The daily range covers the available hours within each local calendar day. Each trip endpoint uses the containing forecast hour. The app accepts a valid newer response, writes it atomically, and labels a recovered local file as cached. A failed or older response leaves the newer saved copy available. Buoy observations and official forecast text retain their own timestamps.

The screen uses the app's Beta pill on derived model, trip, lunar, daylight and fishing information. A Debug-only toggle illustrates tide height, high and low water and rising or falling water on a fictional gauge. Release links to the official CHS curve. Ramp thresholds remain a future user-entered feature. A verified local current product is required before displaying current or slack.

## Workflow handoff

1. In the hourly refresh, run the following after the land work and **before** the existing save of `data/store`. Pass a persistent marine state directory. The script refreshes the fixed ECCC feature and buoy, checks the two free model metadata endpoints, and fetches a model only on a newly available run. ECCC requests wait two seconds. Model requests use the shared pacing client. A successful new cycle for both models costs two weighted units at the measured request size.

   ```sh
   uv run --no-sync python backend/scripts/publish_marine.py --state-dir data/store/marine
   ```

2. The now-only, nightly and retry deployments replace the whole Pages site. When the first hourly snapshot exists, run the following before **each** applicable Pages upload. It restores the saved marine product without fetching providers or advancing any clock.

   ```sh
   uv run --no-sync python backend/scripts/publish_marine.py --state-dir data/store/marine --restore
   ```

3. After rollout, confirm the published marine URL returns its own schema, verify the source clocks and warning state on a phone, and check that the next now-only and nightly deployments preserve the file. The local default uses the ignored `data/cache/marine` directory. Production wiring belongs to the lead.

For another BC area, add an explicit place-to-area mapping and verified ECCC feature, buoy, grid anchor and tide-station relationship. Verify the DFO subarea and local fishing sources before adding its guide. The decoder, model blend, cache, clock checks and trip timeline can be reused. [Source register](SOURCES.md)

## Simulator views

The three app screens use a recorded live marine file and its fixed publication clock. The fourth view is the separately labelled synthetic tide example. PNGs are exported from the iOS simulator test host and stripped of ancillary metadata.

[Conditions](conditions.png) · [Trip](trip.png) · [Fishing](fishing.png) · [SAMPLE tide curve](tide-sample.png)
