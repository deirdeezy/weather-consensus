# No-station verification inputs

The [decision report](../../handoff/37-40-no-station.md) and tables use the daily data shipped here. The study has no runtime role in the app. Python, NumPy and pandas are the existing project environment.

**Inputs live on another branch.** The six daily input files (`forecasts.csv.gz`, `observations.csv.gz` and `analyses.csv.gz`, here and in `winter/`) are not on main. They are on branch `audit/37-40` at commit `37d972f`. To rerun scoring, check out that commit, or copy those six files from it into the same paths here: `git checkout 37d972f -- docs/research/no_station/*.csv.gz docs/research/no_station/winter/*.csv.gz`.

## Offline reproduction

From the repository root, run the following commands in order.

```sh
uv run python docs/research/no_station/score.py panel
uv run python docs/research/no_station/score.py air
uv run python docs/research/no_station/audit.py
uv run python docs/research/no_station/tables.py --check
```

- `forecasts.csv.gz` contains the available per-model, per-lead daily high, low and precipitation amount. The Forest Ave and named-place series extend beyond the cross-border panel for the hourly-proxy study. A missing cell means the source did not supply enough hourly values. Blank precipitation at Terrace and the marina is outside the temperature-only proxy study.
- `observations.csv.gz` holds official daily extrema and precipitation, and separately identified extrema of complete days of BC hourly-average temperatures. The Forest Ave and BC records have different source identifiers. The named-place series retain their own forecast coordinates.
- `analyses.csv.gz` holds the daily grid values supplied to each fallback. Sources have separate rows. RDPA supplies precipitation, ERA5 supplies all three elements, and URMA supplies the US synoptic extrema and precipitation. The URMA background rows identify the actual pre-assimilation extrema used for the parent diagnostic. The broader screen retains Yoho inputs so its missing pre-test observations can be inspected. It contributes neither targets nor donors to the scored panel.
- `results/panel.csv` gives paired model-mean and local-benchmark comparisons, including MAE intervals. `station_leads.csv` gives the corresponding point estimates and denominators for each site. `paired_fallbacks.csv` compares the alternatives directly against the geographic fallback on matched cases. `station_gains.csv` averages paired gains over each site’s test dates. `coverage.csv` records local verification coverage. `donors.csv` records all transfers. `parent.csv` and `wet.csv` give analysis-family agreement and wet-day scores.
- `results/air.csv` compares each proxy with the matched raw forecast and, in Kitimat, the Forest Ave fit. `certainty.csv` reports the forecast and observed hit rates, Brier score and interval for overconfidence. At Terrace and the marina the hit is on the proxy extreme. `proxy_bias.csv` is the directly measured proxy minus Forest Ave difference.
- `results/usage.csv` freezes the actual Open-Meteo response-header charges. The audit checks for a matching, reconciled reservation for every response. The usage total covers this study only.

## Raw input reconstruction

Scoring above requires no HTTP requests. To rebuild daily inputs from the original sources, run the following from the repository root.

1. Supply the already recovered annual Forest Ave pilot under `data/cache/prev` and the prior pilot's `ca-station-inventory.json`, `models_*.json` and `truth_*.json` files under `data/cache/transfer`. The reader also recognizes the research checkout's previous handoff cache paths. Supply the existing Terrace and MK Bay Marina catalogue archives under `data/cache/catalogue-20261129`. See the [verified annual pilot](../ANNUAL_REPLAY.md), [transfer pilot](../PLACES_LOCATION.md) and [catalogue archive](../../handoff/30-places.md).
2. Run `fetch.py truth`, `fetch.py forecasts`, then `fetch.py era` with the same Python environment. The queries specify station coordinates, elevation, model, element, date and UTC. Existing archive fields are reused. Open-Meteo requests are serial, locked across forecast and ERA runs, and subject to a rolling study allowance. Each successful response is reconciled to its rate-limit header. The open ECCC and NOAA observations and download caches go under the ignored `data/cache/no_station`. Read the [Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api), [Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) and [request limits](https://open-meteo.com/en/pricing).
3. Run `rdpa.py`, `urma.py` and `urma.py --background`. RDPA uses dated GeoMet WMS feature information for the final accumulation at the station pixel. The first returned band is precipitation and the second is confidence. URMA uses the public NOAA bucket, its GRIB index and station points in the native Lambert grid. It reads only the selected temperature messages and precipitation products. The point extractor checks the grid, packing and parameters. The optional `--check-eccodes` switch decodes each new message with ECMWF's reference library, independently finds the nearest grid points, and requires matching values before recording the field. The check used a temporary ecCodes environment. Its sampled dates and field counts are in [decoder checks](results/decoder_checks.csv). GRIB details are in [grid template 3.30](https://codes.ecmwf.int/grib/format/grib2/templates/3/30/), [complex packing template 5.3](https://codes.ecmwf.int/grib/format/grib2/templates/5/3/) and [data template 7.3](https://codes.ecmwf.int/grib/format/grib2/templates/7/3/). [ECCC WMS](https://eccc-msc.github.io/open-data/msc-geomet/wms_en/) · [NOAA public archive](https://registry.opendata.aws/noaa-rtma/)
4. Run `prepare.py --air-dir <bc-station-csv-directory> --forest <full-ECCC-Forest-Ave-GeoJSON> --forest-hourly-dir <Forest-Ave-hourly-archive>` with the existing archives. BC input is the preliminary station-specific CSV archive, limited to the EMS identifiers in the study and Terrace Skeena Middle School. Only timestamp, temperature, units and station ID are read. The Forest Ave daily GeoJSON must include station identifier, element values and quality flags. The same-site hourly spot control uses the existing `fa_2025.json` and `fa_2026.json` climate-hourly extracts from the [Now stations study](../NOW_STATIONS.md). Then run `prepare.py --analyses` and `audit.py --account`. Run `audit.py --decoder-log` to summarize a completed independent decoder check. Re-run the offline steps. Revised archives can change results. [BC preliminary source](https://catalogue.data.gov.bc.ca/dataset/air-quality-and-climate-monitoring-unverified-hourly-air-quality-and-meteorological-data) · [ECCC daily source](https://api.weather.gc.ca/collections/climate-daily) · [NOAA daily summaries](https://www.ncei.noaa.gov/support/access-data-service-api-user-documentation)

## Source credits

Weather data by Open-Meteo.com (CC BY 4.0). Forecast and analysis values have been aggregated and scored by this project. [Open-Meteo data licence](https://open-meteo.com/en/licence)

Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. Canadian station observations and RDPA are sourced from ECCC. [ECCC licence](https://eccc-msc.github.io/open-data/licence/readme_en/)

Contains information licensed under the Open Government Licence – British Columbia. [BC licence](https://www2.gov.bc.ca/gov/content/data/policy-standards/open-data/open-government-licence-bc)

US daily observations come from NOAA NCEI GHCN-Daily, version 3.35 metadata, accessed 29 November 2026. URMA comes from NOAA NWS/NCEP. See the [station data citation and flags](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt), [station coordinates](https://www.ncei.noaa.gov/pub/data/ghcn/daily/ghcnd-stations.txt) and [URMA record and public-domain dedication](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC01581).

Contains modified Copernicus Climate Change Service information (ERA5, accessed 2026). Neither the European Commission nor ECMWF is responsible for any use made of this information. [ERA5 data, DOI and licence](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels)
