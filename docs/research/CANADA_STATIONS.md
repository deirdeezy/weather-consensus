# Canadian ECCC weather stations saved every day (outside BC)

**All openly licensed ECCC (MSC) stations across the 12 provinces and territories outside BC, plus their 00 UTC model runs, saved daily on the always-on Mac** to build and test the weighting algorithm across Canada. British Columbia stays in `backend/scripts/bc_stations.py` (`docs/research/BC_STATIONS.md`). Nothing here is published or read by the app.

## What is saved and from where

| Source | Endpoint | What is kept | Licence |
|---|---|---|---|
| Environment and Climate Change Canada (MSC GeoMet) | `https://api.weather.gc.ca/collections/climate-daily/items` | Daily high, low, rain and snow for `AB`, `MB`, `NB`, `NL`, `NS`, `NT`, `NU`, `ON`, `PE`, `QC`, `SK` and `YT` (last 14 days each day; past 365 days once with `--history`). One gzipped GeoJSON file per province per day, kept as sent, paged via `limit`/`offset` and `next` links so no rows are lost. | [ECCC Data Server End-use Licence](https://eccc-msc.github.io/open-data/licence/readme_en/) and [Open Government Licence (OGL-Canada)](https://open.canada.ca/en/open-government-licence-canada) |
| Environment and Climate Change Canada (MSC GeoMet) | `https://api.weather.gc.ca/collections/swob-stations/items` | Station roster filtered to `data_provider == "MSC"` outside BC, saved to `DIR/stations.json` (id, name, province, lat, lon, elevation; added when first seen, never removed) and merged within 1 km (0.6 mi) into `DIR/points-ca-v1.json` for `replay_archive.py`. | [ECCC Data Server End-use Licence](https://eccc-msc.github.io/open-data/licence/readme_en/) |
| Local Open-Meteo server (loopback only) | `http://127.0.0.1:8080/v1/forecast` | 00 UTC runs (16 days, 6 hourly variables, all 9 deterministic models) saved oldest first by `backend/scripts/replay_archive.py` before the server's rolling ~91-day window drops them. | Local server archive for internal research; CC BY 4.0 attribution (`Weather data by Open-Meteo.com`) applies to any published use |

**Left out:** NAV CANADA (owner decision) and every partner network on ECCC's feeds. Only stations with `data_provider == "MSC"` enter `stations.json` and `points-ca-v1.json`.

**Point list stability:** `DIR/points-ca-v1.json` is written once and kept fixed so `replay_archive.py` does not halt on a changed `points.json` if ECCC adds a station later, while `DIR/stations.json` continues adding new stations.

**Politeness:** `canada_stations.py` sends one request at a time to ECCC, waits 0.5 s between requests, retries up to 3 times on failure, and uses the same user agent as `bc_stations.py`. `replay_archive.py` talks only to `127.0.0.1` or `localhost`, with up to 4 parallel requests (`--workers 4`) and a 100 GB free-disk guard.

## Disk estimate

Model runs take **2.72 MB per point per year** (all 9 deterministic models, gzipped).

- A 29 Nov 2026 inventory screen (`docs/research/PLACES_LOCATION.md`) found 540 Canadian MSC stations in total, including 91 in BC, leaving roughly 450 MSC stations outside BC before merging stations within 1 km (0.6 mi).
- At 400 to 500 merged points:
  - **Model runs (1 year):** about 1.09 GB (400 points) to 1.36 GB (500 points) per year; about 1.22 GB/year at 450 points.
  - **Initial ~91-day model backfill:** about 0.27 GB to 0.34 GB.
  - **ECCC `climate-daily` files (gzipped):** roughly 50 to 80 MB once for 365 days of history, plus roughly 0.8 GB/year for daily 14-day snapshots.

## Exact commands

Run from the repository root. Replace `DIR` with the Canadian station archive folder and `REPLAY_DIR` with the Canadian model-run replay folder on a disk with at least 100 GB free.

### 1. Urgent first run (save expiring model runs first)

Create `DIR/stations.json`, `DIR/points-ca-v1.json`, and the first 14-day ECCC pull, then immediately backfill the local Open-Meteo server's rolling ~91-day window oldest first:

```sh
uv run python backend/scripts/canada_stations.py --out DIR
uv run python backend/scripts/replay_archive.py \
  --out REPLAY_DIR --stations DIR/points-ca-v1.json \
  --workers 4 --oldest-first --dry-run
uv run python backend/scripts/replay_archive.py \
  --out REPLAY_DIR --stations DIR/points-ca-v1.json \
  --workers 4 --oldest-first
```

### 2. One-off ECCC observation history

Backfill the past 365 days of ECCC `climate-daily` files (resumable; already-saved files under `DIR/history/` are skipped):

```sh
uv run python backend/scripts/canada_stations.py --out DIR --history
```

### 3. Daily run

Save the last 14 days of ECCC `climate-daily` (catching late-arriving values), update `DIR/stations.json`, and archive yesterday's model runs:

```sh
uv run python backend/scripts/canada_stations.py --out DIR
uv run python backend/scripts/replay_archive.py \
  --out REPLAY_DIR --stations DIR/points-ca-v1.json \
  --workers 4 --oldest-first
```
