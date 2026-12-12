# 32. Days 8 to 14 for the 7 test places: paced Single Runs backfill and full scoring

Switched Victoria, Powell River, Squamish, Burnaby, Vancouver, Ottawa and Yuma from `"light": true` (days 1 to 7 only) to full 14-day scoring in `config/places.json`, and added a paced Single Runs backfill script (`backend/scripts/backfill_long.py`) so the lead can populate the `data` branch over two days before merging to `main`. Tsawwassen stays unchanged (no station truth, `"archive": "pending"`).

## What changed

- **`backend/wxc/score.py`**: extracted `long_days(issue)` from `fetch_long` so nightly scoring and the backfill script share the exact same 200-day run list (`max(SINGLE_RUNS_FROM, issue - 200 days)` through `issue - 1 day`). No algorithm change.
- **`backend/scripts/backfill_long.py`**: new paced Single Runs backfill CLI (`--store`, `--places`, `--max-calls`, `--dry-run`, `--issue`).
  - Reuses `wxc.score.long_days`, `config/sources.json` (`deterministic_pool` and `docs_ids`), and `wxc.horizon.fetch_single_runs` (no reimplemented URLs).
  - Skips runs already saved as `.json` or marked `.missing`.
  - Pacing via `Pacer` + `wxc.openmeteo` hooks (`clock`, `pause`, `MIN_GAP_S`, `pace`): stays under **550 calls/min** and **4,500 calls/h** (minimum 0.81 s gap between call starts, about 74/min and 4,444/h, plus sliding-window guards).
  - Stops cleanly at `--max-calls N` (exit 0) or immediately on an Open-Meteo rate-limit refusal (exit 2), printing per-place `saved`, `already there`, and `left`.
  - Writes nothing outside `--store` (and writes nothing at all on `--dry-run`).
- **`config/places.json`**: removed `"light": true` from `victoria`, `powell-river`, `squamish`, `burnaby`, `vancouver`, `ottawa` and `yuma`.
- **`backend/wxc/places.py`**: `refresh_plain()` now returns `True` for every `status: "catalogue"` place (as well as town blends and light places) so removing `"light": true` switches these 7 places to full 14-day scoring without turning on ensembles or shadow hourly pulls during hourly refreshes (Kitimat remains the only `stage1` place pulling ensembles and shadow hourly variables).
- **`backend/scripts/backtest.py`**: `_config_places()` now selects `status == "catalogue"` places with `truth` (rather than `p.get("light")`), keeping all 7 test places in `backtest.PLACES`.
- **`tests/test_test_places.py`** and **`tests/test_backfill_long.py`**: updated for full 14-day scoring with and without `normal` (including Yuma/NOAA), and added unit tests for `backfill_long.py` with a fake `get` (dry-run, skip saved, `--max-calls`, rate-limit stop, expected gap, pacing).

## Verified code paths (`score.py` and `publish.py`)

- Non-light catalogue places with `truth` now enter `fetch_long` in `wxc.score.score()`, leave `scores["scored"]` unset, require all 14 leads in `why_unusable()`, and publish days 1 to 14 with weights, habit fixes and Certainty (`partial` is `False` in `wxc.publish.build()`).
- Places without a `normal` (`victoria`, `squamish`, `burnaby`, `yuma`) keep `normal = None` through `fetch_long`, `build_scores` (`normal_from_lead`, `pcp_normal_from_lead`, `pop_mix_from_lead` all `None`), `load_normal`, and `build` (no `normals` block, no per-day `normal`, no `normal` source in `sources` or `weights`), while scoring and publishing Certainty for all 14 days.
- Places with a `normal` (`powell-river`, `vancouver`, `ottawa`) download ECCC `normal_records_<cid>.json` once on the first nightly and include the 1991 to 2020 normal from day 8 (precipitation from day 10).

## Call budget and storage

Open-Meteo free limits per internet address: 600/min, 5,000/h, 10,000/day, 300,000/month (`CLAUDE.md`, `backend/wxc/openmeteo.py`). One Single Run (2 variables, 16 days) costs **1.0 weighted unit** (`docs/HOSTING.md`).

| Step | Calls | Weighted units | Time at 0.81 s/call | Notes |
| --- | ---: | ---: | --- | --- |
| Backfill Day 1 (`victoria`, `powell-river`, `squamish`, `burnaby`) | 7,200 | 7,200.0 | ~97 min (~1.6 h) | 4 places x 9 models x 200 days; under 4,500/h and 10,000/day |
| Backfill Day 2 (`vancouver`, `ottawa`, `yuma`) | 5,400 | 5,400.0 | ~73 min (~1.2 h) | 3 places x 9 models x 200 days; run after UTC midnight reset |
| **Backfill total (one-time)** | **12,600** | **12,600.0** | **~170 min (~2.8 h)** | ~12 to 13 MiB packed added to the `data` branch (~1 KiB/run) |
| Steady-state warm nightly addition (7 places) | +63/day | +63.0/day | <1 min | 9 new 00 UTC Single Runs/place/night; matches the 21.6 u/place/day budget in `31-test-places.md` |
| Steady-state hourly refresh (all 12 places) | unchanged | ~712/day | unchanged | `refresh_plain()` keeps all 11 catalogue places deterministic-only (~46 u/place/day) |
| **Steady-state all 12 places total** | | **~885 to 928/day** | | Under 10% of Open-Meteo's 10,000/day limit (~27,400 to 28,800/month) |

## Normals status for the 4 places without one (report only, no config change)

Checked `config/` and `docs/research/` only (no online lookup):

- **Victoria** (`48.4284, -123.3656`, truth `1018611` Victoria Gonzales CS): **no 1991 to 2020 normals station known in the repo.** `docs/research/snow_depth/stations.csv` lists nearby ECCC stations (`1018621` Victoria Intl A about 24.8 km / 15.4 mi north, `1015105` Metchosin, `1016RM0` Saanichton Mt Newton) for recent snow depth, not 1991 to 2020 normal coverage.
- **Squamish** (`49.7016, -123.1558`, truth `10476F0` Squamish Airport): **no 1991 to 2020 normals station known in the repo.** No Squamish station appears in `docs/research/snow_depth/stations.csv` or other research files.
- **Burnaby** (`49.2488, -122.9805`, truth `1108446` Vancouver Harbour CS, 11.5 km / 7.1 mi away): **yes, a nearby 1991 to 2020 normals station is already configured in `config/places.json`** for Vancouver: ECCC **`1105669` N Vancouver Wharves** (`49.3148, -123.1153`, 7.0 m, in `docs/research/snow_depth/stations.csv`), about 12.2 km (7.6 mi) from Burnaby's point and across the harbour from Burnaby's truth station. `snow_depth/stations.csv` also lists closer stations (`1106CL2` Port Moody Glenayre, ~8.0 km / 5.0 mi, 129.5 m) without verified 1991 to 2020 coverage.
- **Yuma** (`32.6927, -114.6277`, truth NOAA `USW00003145` Yuma MCAS): **no 1991 to 2020 normals station known in the repo.** Also note `wxc.horizon.fetch_normal_records()` and `wxc.score.fetch_long()` currently fetch ECCC normals (`climate_id`) only; a US/NOAA normal would require adding a NOAA normal-fetch path in code later.

## Exact commands for the lead

Run the backfill into the `data` branch checkout and push `data` **before** merging this branch to `main`, so the next GitHub Actions nightly does not attempt to fetch 12,600 Single Runs itself.

### 0. Prepare a clean checkout of the `data` branch

If you do not already have a worktree for `data` (see `docs/HOSTING.md`):

```sh
git fetch origin data
git worktree add ../weather-consensus-data data
```

If it already exists, pull the latest `data` branch first:

```sh
git -C ../weather-consensus-data pull --ff-only origin data
```

### 1. Dry run (0 network calls, writes nothing)

```sh
uv run python backend/scripts/backfill_long.py \
  --store ../weather-consensus-data \
  --places victoria,powell-river,squamish,burnaby,vancouver,ottawa,yuma \
  --dry-run
```

Confirm 1,800 missing runs (1,800.0 weighted units) per place, 12,600 total.

### 2. Day 1 paced run (4 places, 7,200 calls)

```sh
uv run python backend/scripts/backfill_long.py \
  --store ../weather-consensus-data \
  --places victoria,powell-river,squamish,burnaby \
  --max-calls 7200
```

Commit and push Day 1's files to the `data` branch (note `save_data.sh` rebases if an hourly GitHub Actions run moved `data` while the backfill ran; set your noreply identity if you prefer not to commit as `github-actions[bot]`):

```sh
DATA_DIR=../weather-consensus-data \
  GIT_AUTHOR_NAME="deirdeezy" \
  GIT_AUTHOR_EMAIL="69664129+deirdeezy@users.noreply.github.com" \
  bash backend/ci/save_data.sh "Backfill Single Runs (days 8 to 14): Victoria, Powell River, Squamish, Burnaby"
```

Or with plain git in `../weather-consensus-data`:

```sh
git -C ../weather-consensus-data add victoria/single powell-river/single squamish/single burnaby/single
git -C ../weather-consensus-data commit -m "Backfill Single Runs (days 8 to 14): Victoria, Powell River, Squamish, Burnaby"
git -C ../weather-consensus-data pull --rebase origin data
git -C ../weather-consensus-data push origin data
```

### 3. Day 2 paced run (after UTC midnight reset; remaining 3 places, 5,400 calls)

Pull latest `data` first, then run the remaining 3 places (plus any new day for Day 1's places if desired, or let the next nightly fetch those 9 runs/place):

```sh
git -C ../weather-consensus-data pull --ff-only origin data

uv run python backend/scripts/backfill_long.py \
  --store ../weather-consensus-data \
  --places vancouver,ottawa,yuma \
  --max-calls 5400
```

Verify 0 left across all 7 places (dry run):

```sh
uv run python backend/scripts/backfill_long.py \
  --store ../weather-consensus-data \
  --places victoria,powell-river,squamish,burnaby,vancouver,ottawa,yuma \
  --dry-run
```

Commit and push Day 2's files to `data`:

```sh
DATA_DIR=../weather-consensus-data \
  GIT_AUTHOR_NAME="deirdeezy" \
  GIT_AUTHOR_EMAIL="69664129+deirdeezy@users.noreply.github.com" \
  bash backend/ci/save_data.sh "Backfill Single Runs (days 8 to 14): Vancouver, Ottawa, Yuma"
```

### 4. Merge to `main`

Once both batches are on `origin/data`, merge this branch into `main` and push. The next nightly run will score days 1 to 14 for all 7 places (fetching only that day's 9 new Single Runs per place, plus one-time ECCC normals for Powell River, Vancouver and Ottawa) and publish Certainty across all 14 days.
