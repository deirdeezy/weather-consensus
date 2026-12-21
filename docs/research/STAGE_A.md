# Stage A: Nightly Scorer and Publisher for BC Station Towns

`backend/scripts/stage_a.py` scores and publishes every tested British Columbia ECCC climate station from `docs/research/bc_wide2/split.json` (87 stations in DEV plus HOLDOUT, skipping the 5 stations already published in `config/places.json`, leaving 82 places) using only archived files on disk and the local Open-Meteo server on `http://127.0.0.1:8080`. It makes zero calls to public Open-Meteo or any other internet service and never writes to the archive.

## What It Does

- **Station roster:** Reads all 87 station ids from `docs/research/bc_wide2/split.json` and metadata (name, coordinates, elevation) from `data/store/stations/bc.json`. Skips any station already covered by a truth station in `config/places.json` (currently Kitimat `1064324`, Victoria `1018611`, Powell River `1046392`, Squamish `10476F0`, and Vancouver/Burnaby `1108446`, leaving 82 stations).
- **Place ids and names:** Each place id is `bc-<climate id lowercased>` (for example `bc-1012475`). Each name keeps ECCC's station name in title case without stripping suffixes such as `A`, `CS`, `RCS`, or `(AUT)`.
- **Weighted highs and lows:** Scores the 9 deterministic pool models from `config/sources.json` against each station's own ECCC daily highs and lows using the shipped algorithm (30-day habit fix, 60-day inverse squared error weights, 2% floor, 35% cap). Lows on leads 1 to 5 apply `wxc.consensus.half_cooling` as verified in `docs/research/bc_wide2/results.md`. No `valley_lows` override is enabled on these places.
- **Unverified fields:** Everything not tested station by station (precipitation amount and chance, sky word, wind, hourly series, and 3-hour blocks) follows the existing publisher's unscored path (`plain_average_beta_v1`, `scored.precip = false`, no `rain_trim`, no `obs_station`, no new accuracy claims).
- **Reuse of the flagship publisher:** Writes `scores.json`, `state.json`, raw forecast pulls, and live score CSVs under `--store/<place_id>/` in the exact formats written by `score.py` and `refresh.py`, then calls `wxc.publish.publish(...)` so Certainty, track record, credits, and schema validation (`docs/place-v1.schema.json`) stay aligned with the 12 flagship places without changing flagship output.
- **Staleness handling:** Flags `stale: true` (and reflects stale model age in `fresh_data_at`) without dropping a place whenever the newest model run started more than 12 hours ago (runs come out about 4 to 6 hours after they start, so this is about 6 hours with no new run, the flagship rule) or a station's newest ECCC truth date is older than 3 days.

## Inputs (Read Only)

- **Station metadata:** `data/store/stations/bc.json` and `docs/research/bc_wide2/split.json`.
- **Flagship skip list and model pool:** `config/places.json` and `config/sources.json`.
- **Station truth:** Daily ECCC snapshots saved by `backend/scripts/bc_stations.py` under `<archive>/stations/daily/<YYYY-MM-DD>/eccc/climate-daily.json.gz` (read oldest first so later snapshots fill in late values). If an older read-only seed cache exists at `<archive>/stations/truth`, `<archive>/truth`, or `<archive>/../cache/bc_wide/truth`, it is read before the daily snapshots so full 60-day weights are available immediately before 60 days of daily snapshots accumulate.
- **Past model runs:** 00 UTC runs saved by `backend/scripts/replay_archive.py` under `<archive>/replay-bc/<model>/<YYYY-MM-DD>.json.gz` (supports points keyed either by climate id or `eccc-<climate id>`).
- **Today's forecast:** Local Open-Meteo `/v1/forecast` (16 days, 7 main hourly variables, all 9 deterministic pool models per call) and `/data/<path>/static/meta.json` on `http://127.0.0.1:8080`, guarded by `replay_archive.local_url` so any host other than `127.0.0.1` or `localhost` is refused.

## Outputs

- **Per-station store (`--store`, default `data/store-a`):** `<store>/<place_id>/scores.json`, `state.json`, `<YYYY-MM-DD>/<HHMMSS>Z_<model>.json`, `live_scores.csv`, `live_consensus.csv`, `live_issues.csv`, `consensus_log.jsonl`, `issue_ledger.jsonl`, and `now_log.jsonl`.
- **Published place files (`--out`, default `public-a`):** `<out>/<place_id>.json` for every published BC station place, validated against `docs/place-v1.schema.json`.
- **Station index:** `<out>/stations/bc.json`, a compact list with one entry per published place (`id`, `climate_id`, `name`, `lat`, `lon`, `elevation_m`, `file`, `scored_days` for `tmax` and `tmin`, `last_truth_date`, `last_model_run`, and `stale`).

## Nightly Command

Dry run (no local server calls, no writes):

```bash
uv run python backend/scripts/stage_a.py \
  --archive /Volumes/DevData/weather-consensus/data/archive \
  --store data/store-a \
  --out public-a \
  --dry-run
```

Full nightly run on the always-on Mac (reads the SSD archive read-only, writes to `data/store-a` and `public-a`):

```bash
uv run python backend/scripts/stage_a.py \
  --archive /Volumes/DevData/weather-consensus/data/archive \
  --store data/store-a \
  --out public-a \
  --max-minutes 30
```

Single-station check (optional `--only` accepts climate ids or `bc-<id>` place ids, comma separated):

```bash
uv run python backend/scripts/stage_a.py \
  --archive /Volumes/DevData/weather-consensus/data/archive \
  --store data/store-a \
  --out public-a \
  --only 1012475,1012710
```

## Measured Runtime and Size

Measured by the lead on 20 Dec 2026 (issue date 2026-12-20), all numbers from one real run of the command below. Model run times come from Open-Meteo's open data bucket on AWS (`static/meta.json`, metadata only, no API call counted), because the local server reads that bucket and does not serve its own meta.json.

- Stations published: 82 of 87 (5 skipped because they are already places in `config/places.json`)
- Wall-clock runtime (full run): 197 s on the always-on Mac, while a Canada backfill was also using the local server
- Total `public-a/` size: 2.4 MB uncompressed, 0.31 MB gzipped
- `public-a/stations/bc.json` size: 22.1 kB
- Total `data/store-a/` size after first run: 21 MB
- Stale count on first run: 0. Day 1 Certainty across the 82 places: median 80%, range 44 to 99%.

## Not Yet Done

- **Pages deploy:** Publishing `public-a/` to GitHub Pages (keeping multi-station raw history off the `data` branch).
- **launchd scheduling:** Installing and monitoring the nightly `launchd` job on the always-on Mac.
- **Hourly obs snapshot:** Publishing `public/obs/bc-now.json` from ECCC SWOB real-time so apps never query ECCC directly.
- **App and web place list:** Wiring `stations/bc.json` and `bc-*` place files into iOS, macOS, and `web/`, including the 6-hour staleness fallback and 30-day live shadow check before Stage A launch (`docs/research/CANADA_ROLLOUT.md`).
