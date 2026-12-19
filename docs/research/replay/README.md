# Local forecast replay archive

Save past Open-Meteo model runs before they expire. These are individual forecasts, not the published consensus. The initial sample covers only 00 UTC runs, about three months of one autumn and at most 104 points. The rolling window limits what can be recovered.

## Run from the repository root

```sh
.venv/bin/python backend/scripts/replay_archive.py \
  --out data/archive/replay --stations data/store/stations/bc.json \
  --max-minutes 60 --dry-run
```

Remove `--dry-run` to save files. The preview counts requests before retries and makes no requests or writes. Use a disk with at least 100 GB free. Only loopback is allowed. The default is `http://127.0.0.1:8080`.

- The inclusive range runs from 92 days ago through yesterday in UTC. Set `--since 2026-09-18 --until 2026-12-17` for a fixed range. The oldest dates go first across all models.
- By default every name in `config/sources.json` under `deterministic_pool` is both the request ID and the folder name. To select models use `--models ecmwf_ifs gem_seamless`.
- The 12 places in `config/places.json` and all stations are sorted by ID in `points.json`. Places take precedence on duplicate IDs. If IDs or coordinates change, pass `--new-points-dir data/archive/replay-v2` to use that directory instead of the original output. Use the same directory for subsequent runs.
- Rerun to fill gaps. Completed files are skipped. A time limit stops work between requests. An unfinished run for a model starts over next time. Omit the limit to run through the range.

## Measured on the local server on 18 December 2026

```text
GET http://127.0.0.1:8080/v1/forecast?latitude=a,b&longitude=a,b&hourly=...&models=<one>&forecast_days=16&run=YYYY-MM-DDT00:00
```

- The response was a JSON list with one object per point, or a single object for one point. With 50 points and five variables, a request took 24 to 48 seconds and returned 0.8 MB.
- The server honoured `run`. Two runs returned different values for the same valid hour. The `previous_dayN` fields were empty.
- Runs from 18 September 2026 worked. Requests for 10 September and earlier returned HTTP 400 with “The requested model run is not available”. This suggests about 91 days of retention. The oldest runs may disappear daily. The precise cutoff is unknown.

## Files and checks

Each `<model>/<YYYY-MM-DD>.json.gz` holds the run, model, fetch timestamp, shared hourly units and times, and points keyed by ID. Each point includes grid coordinates, elevation and arrays for `temperature_2m`, `precipitation`, `snowfall`, `cloud_cover`, `wind_speed_10m` and `weather_code`. Units are the server defaults. Only trailing hours empty across all points and variables are removed. The `missing` list identifies points with no temperature.

Requests run one at a time in batches of 35 with a 180 second timeout and retry waits of 10 and 60 seconds. Only complete runs with matching axes, units, lengths and counts are saved. Order is checked against batch indices when supplied. Without indices, the script checks for swapped grid centres. Coordinates alone cannot prove order for points sharing a grid cell.

An explicit unavailable run goes in `unavailable.json` by model and date. It is checked again on later invocations only while at most five days old. Connection failures leave gaps for the next invocation.

Exit 0 means completion or a clean time stop, 1 indicates a failure, 2 indicates three consecutive connection failures or invalid command arguments, and 3 indicates low disk space.
