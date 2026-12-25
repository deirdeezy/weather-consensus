# Weather Consensus: data branch

Saved state for the hourly and nightly jobs on `main` (`.github/workflows/`). The jobs check this branch out at `data/store/`, run, and commit back. Nothing here is edited by hand; this README is copied from `backend/ci/data_branch/README.md` on `main` by every job. Design and growth figures: `docs/HOSTING.md` on `main`.

## Layout
- `<place>/state.json`: refresh state. The newest run pulled from each source.
- `<place>/<YYYY-MM-DD>/<HHMMSS>Z_<source>.json`: every raw pull, as Open-Meteo sent it (deterministic models and ensembles). This is our own forecast record, including the ensemble record (Open-Meteo keeps no history of past ensemble runs).
- `<place>/single/<source>/<YYYY-MM-DD>.json`: archived 00 UTC runs (Open-Meteo Single Runs) for days 8 to 14. A `.missing` file marks a run Open-Meteo does not have.
- `<place>/history/normal_records_<id>.json`: station records for the 1991 to 2020 normal.
- `<place>/scores.json`: nightly habit fixes, errors and weights per source, lead and variable.
- `<place>/weather_rows.json`, `weather_slopes.json` (from 25 Dec 2026): rule T1. Each place's days for the weather-day correction, and the slopes pooled from all places scored that night (`score.pool_weather`), read by the hourly publish.
- `<place>/now.json`: the latest observation at the place's approved station (ECCC real-time SWOB), replaced every hour; places without an approved station have none.
- `<place>/hourly/<YYYY-MM-DD>/<HHMMSS>Z_<source>.json`: shadow collection (from 27 Nov 2026), the extra hourly variables (wind, gusts, cloud, weather code, snowfall, humidity, visibility) for lead 0 to 144 h of each deterministic run pulled. Not used by the forecast yet.
- `<place>/swob/`: shadow collection (from 27 Nov 2026), every field of every hourly record from the place's approved station (ECCC real-time SWOB keeps only about 30 days). `fields.json` plus `hourly-<YYYY-MM>.jsonl`; format in `docs/JSON_SCHEMA.md` on `main`.
- `<place>/bc_air/` (from 28 Nov 2026): the approved nearby BC air network stations (owner decision; `config/places.json` `nearby_stations`). `hourly-<YYYY-MM>.jsonl`: each station's meteorological columns from the Province's current-hour file, as sent, one line per station and hour (`t` = end of the hour, UTC). `checks.json`: the quality-check state between runs (recent readings, pass or fail per hour for 7 days, daily sums of buddy-check gaps for 30 days). Used for the blended "now"; format in `docs/JSON_SCHEMA.md` on `main`.
- `<place>/now_log.jsonl`, `<place>/live_now.csv`, `<place>/now_scores.json` (from 28 Nov 2026): what the place file said "now" and a shadow 6-hour strip on every run, matched nightly to the station's hourly records and scored; from 28 Nov 2026 evening also the blend's readings and a nightly hide-a-station score. Not shown in the app until verified.
- `<place>/live_scores.csv`: every stored pull scored against the station by lead (the shadow-run record).
- `refusals.jsonl`: every refused or failed call, one line each.

- `<place>/eccc_forecast.json` (from 29 Nov 2026): Environment Canada's newest public city forecast for the place (`config/places.json` `eccc_city_forecast`): the file's name, when we read it, its issue time and UTC offset, each period's name and text, and the city page's alerts, as sent. Rewritten when ECCC sends a new file. Used for the place file's `fog` and `alerts` blocks (`backend/wxc/citypage.py`).
- `<place>/eccc_checked.json` (from 30 Nov 2026): when the city page was last checked successfully, for the `alerts` block's freshness. Rewritten on every check.
- `<place>/alerts_shadow.jsonl` (from 19 Dec 2026, shadow only, never published): where MSC GeoMet `weather-alerts` and the city page disagree on the alerts in effect, plus one line a day (`backend/wxc/geomet_alerts.py`, report: `backend/scripts/alerts_compare.py`). At most 2,000 lines.
- `eccc_forecast_log/<site>/<YYYY-MM>.jsonl` (from 30 Nov 2026): every new ECCC city forecast issue for the site, with the XML's structured values (temperatures, chance and amounts of precipitation, winds, wind chill), append-only. Shadow only: never published. Format in `docs/JSON_SCHEMA.md` on `main`.
- `<place>/eccc_shadow.csv`, `<place>/eccc_shadow.json` (from 30 Nov 2026): ECCC's city forecast scored nightly against the place's station on the same issue times as our Consensus (`backend/wxc/eccc_shadow.py`). Zero weight, not published.

Downloads the nightly job fetches again every night (Previous Runs, station observations) are not kept here; they live in the Actions cache as a fallback copy.

## Credits and licences
- Weather data by Open-Meteo.com, licensed CC BY 4.0: https://open-meteo.com/ and https://creativecommons.org/licenses/by/4.0/
- UK Met Office forecast data (served by Open-Meteo) are licensed CC BY-SA 4.0: https://open-meteo.com/en/docs/ukmo-api and https://creativecommons.org/licenses/by-sa/4.0/. Raw pulls in this branch that include UK Met Office values are shared under the same licence.
- Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada: https://eccc-msc.github.io/open-data/licence/readme_en/ (Data Source: Environment and Climate Change Canada; includes the city forecast text in `eccc_forecast.json` and the city forecasts in `eccc_forecast_log/`)
- Contains information licensed under the Open Government Licence – British Columbia: https://www2.gov.bc.ca/gov/content/data/policy-standards/open-data/open-government-licence-bc (the `bc_air/` station readings, from the BC Data Catalogue record "Air Quality and Climate Monitoring: Unverified Hourly Air Quality and Meteorological Data")

Not stored here, by owner decision (not openly licensed): BC Wildfire Service and BC Ministry of Transportation station data, and NAV CANADA observations.
