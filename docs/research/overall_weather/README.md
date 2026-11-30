# Reproduce daily condition verification

Run from the repository root using its existing Python environment. The two scoring commands and the budget calculation are offline. The pilot needs only committed files.

```sh
.venv/bin/python docs/research/overall_weather/score.py pilot
.venv/bin/python docs/research/overall_weather/design.py
.venv/bin/python -m pytest -q tests/test_overall_weather.py tests/test_issue_ledger.py
```

## Issued forecasts

Use one station, one truth source and one issue slot per run. Pair by the UTC climate-day start date. The scorer reads immutable ledger entries, enforces issue before target, keeps leads separate, and uses a preceding station-month reference. Separate direct observations, ceilometer-only sky, nearby stations and analyses into their own input files. Preserve the source URL, operator, location, units, licence, observation/QC flags and vintage with each extract. The input must already exclude unauthorised sources, failed flags and incompatible observation periods.

```sh
.venv/bin/python docs/research/overall_weather/score.py hourly-truth station-hours.csv > station-days.csv
.venv/bin/python docs/research/overall_weather/score.py ledger issue_ledger.jsonl station-days.csv --slot morning
```

- **Hourly input CSV** uses `utc_hour_start,precip_mm,phase,cloud_lo_pct,cloud_hi_pct,wind_kmh`. Times are whole UTC hours ending in Z. Assign the gauge total to the start of the interval it measures. For example, the amount ending at 06 UTC belongs in the 05 UTC slot. Align the instantaneous sky and sustained wind samples to their own observation hours. Collapse routine/special duplicates before input. Reject duplicate timestamps. Never sum a multihour accumulation alongside single hours.
- **Phase** accepts rain or snow only if evidence resolves that water interval. Use mixed for both, unknown or blank for ambiguous/missing evidence, and excluded for hail, ice pellets or freezing precipitation. An isolated present-weather report cannot assign the entire hour's gauge water without evidence that the type persisted. Unassigned mass remains available to either phase. Blank gauge is missing. Encode a QC-accepted trace as zero for this wet-day event. The normalizer requires the whole day of gauge intervals for a measured total. A separately verified daily gauge total can also supply the daily input.
- **Sky** takes lower and upper percent of total sky coverage at the hour. Use equal bounds for a measured percentage. An absent hour contributes the full range of possible cover. **Wind** takes sustained speed in km/h, never gust. The daily maximum needs a complete strip of hourly samples. Keep height and averaging period with the source metadata.
- **Daily input CSV** uses `date,precip_mm,known_rain_mm,known_snow_we_mm,phase_excluded,cloud_lo_pct,cloud_hi_pct,wind_max_kmh`. Phase amounts are liquid-water equivalent. Use only uniquely classified mass. An independent, synchronized measurement of total and full liquid rainfall allows the residual to be assigned as snow only when other hydrometeors and incompatible gauges have been ruled out. Daily cloud bounds are bounds on the full-day mean. Blank optional fields are supported.
- **Output** includes per-lead contingency tables with observed classes down the rows, issued calls across the columns, class hit and false alarm ratios, accuracy on all eligible rows and when a forecast exists, wet Brier skill, conditional phase/sky diagnostics, absolute snow-share error where the measured fraction is exact, and windy-day counts. Null means insufficient evidence or a zero denominator. Historical ledgers without the new weather columns can still verify the published wet chance. They contribute to the archive-gap count. The ledger command covers recorded issues. Use the pre-registered issue schedule as the denominator for a full campaign and insert missing scheduled issues as abstentions.

## Pilot inputs and provenance

- `pilot_hours.csv` is an extract of the old Terrace point's existing IFS, GFS and GEM fixed runs. `pilot_sha256.txt` identifies the original cached responses. The packing script checks the exact saved query, units and full time axis, and extracts only the evaluation day. The scorer calls production `hourly.day_condition`. The pilot source roster and dates are fixed in `design.py`.
- `pilot_rdpa.csv` contains the ECCC final daily amount and returned grid coordinates. For a target label D, the request is for the accumulation ending at 06 UTC on D+1. Prior comparison samples come from the same month and sampling dates in earlier years. Attribution: Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. The published RDPA dataset is also listed under the Open Government Licence, Canada. [GeoMet layer](https://eccc-msc.github.io/open-data/msc-data/nwp_rdpa/readme_rdpa-geomet_en/) · [Dataset terms](https://open.canada.ca/data/en/dataset/fdd3446a-dc20-5bad-9755-0855e3ec9b19) · [Server licence](https://eccc-msc.github.io/open-data/licence/readme_en/)
- Weather data by Open-Meteo.com, from ECMWF IFS, NOAA GFS and ECCC GEM. Changes made: selected hours and variables, aligned to the climate day and combined model forecasts into condition calls. [Forecast attribution](https://open-meteo.com/en/licence) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- `prepare_pilot.py pack-local CACHE` reads archived responses from the previous model-cloud study. `download-eccc CACHE` is a separate, optional serial GeoMet download. Neither mode fetches forecasts. Repeat the station preflight with `coverage.py CACHE --download-government` or use `coverage.py CACHE` with its cached official CSVs and operator metadata. It counts populated fields before QC and makes no forecast comparisons.

[Owner report](../../handoff/41-overall-weather.md) · [Frozen full study protocol](PREREGISTRATION.md)
