# 6. Forecast retention and variable trim

> **Review (29 Nov 2026, merge audit).** Written by ChatGPT on `chatgpt/06-retention` (`246d313`). Merged: nothing runs the export, and `refresh.py --trim-shadow` is off by default (no workflow passes it).
> - Rerun: `retain.py` on data snapshot `9621709` reproduces the storage table exactly (aged and current). Nightly live scores on the raw and the compacted store: 942 rows, identical. The merge proof (fixed clock, offline inputs, 2,509 output files) is byte-identical to main.
> - Read the headline with care: 6.46 MB is working-tree bytes. In Git, where the `data` branch actually lives, a fresh pack saves 83 KB (2.8%), and migrating existing history would add 0.8 MB. Retention is not worth doing today.

Keep live storage as it is. The proposed 30-day raw window saves nothing on this four-day snapshot. Once those same pulls age out, the offline export saves 6.46 MB of working files. A Git pack containing both the old and the compacted trees is 0.80 MB larger than the original tree alone. A migration on the existing branch would retain the original objects in history.

Candidate branch `chatgpt/06-retention`, review base `088938d`, Kitimat data snapshot `9621709`. No Open-Meteo requests. No workflow or real data-branch change.

## What the candidate keeps

- Keep the most recent 30 UTC calendar days of dated main and shadow pulls in their original form. Keep each source's current state pointer and its target raw even during a long outage.
- After the window, keep each pull's original forecast point, issue and model-run times, units, credit, valid times and forecast arrays in a standard XZ-compressed JSON file. Remove the request URL and API generation time. Deterministic and ensemble archives preserve every hourly value, including each ensemble member. This allows future lead, wet-threshold and climate-day tests to use the original forecasts.
- In old shadow pulls, drop visibility and the low, middle and high cloud layers. Keep total cloud, weather code, gusts, wind speed and direction, snowfall and humidity. The separate opt-in `refresh.py --trim-shadow` requests these seven variables going forward. It leaves the main and ensemble request URLs untouched. This substitution has an opportunity cost if a future layer or fog experiment needs local history. See the owner decisions, variable table and condition design in [Hourly forecasts and conditions](HOURLY_AND_CONDITIONS.md).
- Carry station observations, the issue ledger, computed scores, normals, Single Runs and unrecognized files through byte for byte. The latest main-pull paths still resolve. Nightly scoring and the hourly shadow lookup read old and new records together. The exporter writes to a new local directory and fails before installing a partial tree on a malformed input.
- No job schedules this export. The variable trim defaults off. For a research reader that only opens plain JSON, first make a fresh disposable copy of the export. In that copy run `find . -name '*.json.xz' -type f -exec xz -d {} +`. This restores the retained JSON with its original filename. Fields intentionally trimmed from shadow pulls require the original raw copy.

## Storage measurement

Kitimat's 2,419 files at the pinned data revision. Bytes are file-content bytes. The aged run advances the UTC cutoff to 1 Jan 2027, using the exact same inputs and state pointers. It measures how these files compact and provides no estimate of future traffic.

| Data selected for compaction | Files | Original bytes | Aged export bytes |
| --- | ---: | ---: | ---: |
| Deterministic pulls | 148 | 1,881,447 | 200,968 |
| Ensemble pulls | 37 | 4,913,297 | 518,200 |
| Shadow hourly pulls | 44 | 450,560 | 66,844 |
| Files carried through | 2,190 | 36,433,858 | 36,433,858 |
| **Total** | **2,419** | **43,679,162** | **37,219,870** |

Measured saving past the cutoff was 6,459,292 bytes (14.8%). At the real snapshot date, 28 Nov 2026, the export used all 43,679,162 bytes. The fixture covers a single place and a short collection period.

| Isolated Git pack, using one packing thread | Bytes |
| --- | ---: |
| Original snapshot tree | 3,001,547 |
| Aged export tree alone | 2,918,390 |
| Original and aged trees together | 3,797,483 |

A fresh packed tree saved 83,157 bytes (2.8%). Keeping both trees cost 795,936 additional bytes relative to the original. These are local Git tree and blob measurements using the same Git executable. Existing remote history, other places, checkout filesystem allocation and hosting-provider storage were outside this experiment.

## Verification

The proof compares three independent runs using the original code and raw tree, the candidate and raw tree, and the candidate and forced-aged tree. It fixes the issue time and re-runs the publishing, nightly scoring and backtest writers. All three runs were byte-identical across 13 output files, including the public day forecast, public backtest, nightly score tables, 471 live source score rows, and the 14-day horizon backtest's CSV and full report.

| Output | Bytes | SHA-256 prefix shared by all three runs |
| --- | ---: | --- |
| Published place | 22,584 | `48d090d23a153bf5` |
| Published backtest | 13,045 | `f9e8a90b62bbea8b` |
| Nightly scores | 18,556 | `d31050d7ce3d89dd` |
| Live source scores | 43,251 | `cda34d1e6e8af646` |
| Horizon scores CSV | 6,762 | `f57a985ededdf85b` |
| Full horizon results, including rain | 6,743 | `6ae002268201fbf7` |

The horizon run uses the saved 00 UTC Single Runs, the real saved normal, and 241 daily ECCC records for Kitimat Forest Ave. The published backtest uses the repository's committed result. The short-lead Previous Runs downloads are absent from the data revision. Nightly training and the separate regenerated short-lead backtest use two deterministic forecast fixtures and the actual station data for a software-equivalence check. To regenerate the historical pilot instead, also pass `--pilot-cache` with the original pilot inputs. These comparisons assess retention and do not establish new forecast skill.

The backend suite passed 283 tests, with the same two pilot-cache skips as the baseline (278 passed, two skipped). The focused retention and shadow-collection suite passed all 34 tests.

## Reproduce

From the task branch, with the review-base and data objects present locally, run:

```sh
uv sync --locked
mkdir -p data/cache
curl -fsSG https://api.weather.gc.ca/collections/climate-daily/items \
  --data-urlencode 'f=json' --data-urlencode 'CLIMATE_IDENTIFIER=1064324' \
  --data-urlencode 'datetime=2026-04-01/2026-11-27' --data-urlencode 'limit=500' \
  --data-urlencode 'properties=LOCAL_DATE,MAX_TEMPERATURE,MIN_TEMPERATURE,TOTAL_PRECIPITATION' \
  -o data/cache/retention-station.json
uv run python docs/research/retention/retention_proof.py --station-daily data/cache/retention-station.json
uv run pytest -q
```

The proof prints the complete SHA-256 digests, sample counts and sizes. The fixed station data digest is `5f3ba3fd4b63838806a74cad6fff6b84c971228d6c59add670b96a53f82ac102` after sorting dates and extracting the four input properties. The source may revise observations. Running the proof without a station file uses the regression fixtures and skips the real horizon run. [ECCC climate-daily collection](https://api.weather.gc.ca/collections/climate-daily)

For a stand-alone export, use an existing offline store copy and a new output directory:

```sh
uv run python backend/scripts/retain.py data/cache/raw-store data/cache/compact-store --as-of 2026-11-28 --raw-days 30
```

## Decisions for the owner

1. Keep the production archive intact while shadow verification is running. Approve the 30-day window if an offline working copy needs compaction.
2. Decide whether to stop collecting visibility and cloud layers after the seasonal cloud experiment confirms its inputs. Keep gusts and weather code for their planned comparisons.
3. If long-term Git storage becomes the constraint, test writing the retained representation from the first commit and keeping the rolling raw window outside long-lived Git history. Establish separate recovery and availability requirements before changing hosting.
