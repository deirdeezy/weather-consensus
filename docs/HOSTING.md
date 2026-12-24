# Hosting (Stage 2)

Everything runs on GitHub for $0: a public repo, GitHub Actions for the jobs, a `data` branch for saved state, and GitHub Pages for the published JSON.

## How it fits together
| Piece | Where | Written by |
|---|---|---|
| Code, config, docs | `main` | people |
| Saved state: refresh state, raw pulls (incl. the ensemble record), Single Runs, the normal, `scores.json`, `live_scores.csv`, our own consensus record (`<place>/consensus_log.jsonl`, one line of about 0.4 KB per issue date, and `live_consensus.csv`, its nightly scores), the issue ledger (`<place>/issue_ledger.jsonl`, append-only, two lines a day, about 5.7 KB a day, and `live_issues.csv`, its nightly scores), the last rejected scores (`<place>/scores_rejected.json`, only while a rejection stands), the weekly rebuild's state and drift record (`<place>/history/rebuild.json`, a few hundred bytes; `<place>/history/rebuild_drift.jsonl`, one line of about 0.9 KB a week), the latest station observation (`<place>/now.json`, about 0.6 KB, replaced each hour), shadow collection for hourly and conditions (`<place>/hourly/<YYYY-MM-DD>/`, the extra hourly variables with each deterministic pull; `<place>/swob/`, every field of the approved station's hourly records; neither is read by scoring or publishing, see "Shadow collection" below), `refusals.jsonl` | `data` branch (checked out at `data/store/`) | the workflows |
| Nightly re-downloads (Previous Runs, ECCC station data) | Actions cache, fallback copy only | nightly workflow |
| `kitimat.json` | GitHub Pages: `https://deirdeezy.github.io/weather-consensus/kitimat.json` | the workflows (never committed) |
| `backtest/kitimat.json` (about 13 KB; changes only when `backtest.py` is run again and its results committed) | GitHub Pages: `https://deirdeezy.github.io/weather-consensus/backtest/kitimat.json` | the workflows, from `data/backtest/kitimat.json` in `main` (never committed under `public/`) |
| Pilot cache (`data/cache/`) | the development Mac only | never pushed |

- `main` never gets data commits; `public/*.json` and `public/backtest/` stay git-ignored.
- The `data` branch has its own README with the layout and data credits (`backend/ci/data_branch/README.md`).
- Nightly re-downloads stay out of Git because `score.py` fetches them again every night (200-day windows, about 14 MB raw), so committing them would add churn for nothing.

## Jobs
| Workflow | When (UTC) | Steps | Permissions |
|---|---|---|---|
| `refresh.yml` | minute 10 every hour (Cloudflare Worker); GitHub cron minute 17 as backup | `refresh.py`, `obs.py`, `publish.py`, save `data`, warning push, deploy Pages | job 1: `contents: write`; warning-push: `contents: write`; deploy: `pages: write`, `id-token: write` |
| `now.yml` (from 28 Nov 2026) | minute 55 every hour (Cloudflare Worker, retried for 10 minutes); no GitHub cron | `obs.py`, `publish.py --now-only`, save `data`, warning push, deploy Pages. No model pulled: 0 Open-Meteo calls | as `refresh.yml` |
| `alerts.yml` (from 14 Dec 2026) | `workflow_dispatch` only (Cloudflare Worker, 1-minute change detector on MSC GeoMet `weather-alerts`) | `obs.py --alerts-only`, `publish.py --alerts-only`, restore marine, save `data`, warning push, deploy Pages. 0 Open-Meteo calls, 0 SWOB/BC Air calls | as `refresh.yml` |
| `nightly.yml` | 09:52 and 15:52 (Cloudflare Worker); GitHub cron 09:47 and 15:47 as backup | `score.py --if-needed`, sync newer ECCC alerts from `origin/data`, `publish.py`, save `data`, `missing.py`; a retry job on a fresh runner if Open-Meteo refused calls for a rate limit; deploy Pages; re-enable both workflows | job 1 and retry: `contents: write`; deploy: `pages: write`, `id-token: write`; keepalive: `actions: write` |

- Both also run by hand (Actions tab, Run workflow). Nightly has a "force" box to rescore.
- What starts them: next section.
- Job bodies are scripts (`backend/ci/hourly.sh`, `now.sh`, `nightly.sh`, `save_data.sh`) so they run the same locally.
- Default token permissions are none (`permissions: {}`); each job asks only for what it needs. The checkout of `main` keeps no credentials.
- Actions are pinned to commit SHAs (checkout v7.0.1, cache v6.1.0, setup-uv v10.4.0, upload-pages-artifact v5.0.0, deploy-pages v5.0.1; latest releases on 25 Nov 2026).

### What starts the runs
GitHub's own schedule is best effort ("can be delayed during periods of high loads"; queued jobs "may be dropped"). On its first day it fired 1 of 19 hourly slots (04:17 to 22:17 UTC, 25 Nov 2026; the one run was 9 minutes late) and one nightly run at 19:37 UTC, 3 h 50 min or more after its slot (Actions API, `event: schedule`). Manual dispatches started within a second. So the runs are started from outside, and GitHub's cron stays as a backup.

**Primary: a Cloudflare Worker cron (Workers Free plan), set up 26 Nov 2026 (updated 14 Dec 2026 for fast alerts).**
- Cron every 1 minute (`* * * * *`). Scheduled slots run on the 5-minute marks as before: `refresh.yml` at minute 10 of every hour; `nightly.yml` at 09:52 and 15:52 UTC (first tried at 09:55 and 15:55); `now.yml` at minute 55 (10-minute retry window).
- On every minute tick, the Worker also polls MSC GeoMet OGC API `weather-alerts` (`https://api.weather.gc.ca/collections/weather-alerts/items?f=json&skipGeometry=true&limit=100&bbox=...`) for our unique ECCC site bounding boxes (8 requests/min = 11,520/day, 13.3% of MSC's 86,400/day contact threshold; zero Datamart directory listings). It compares per-site SHA-256 fingerprints against a single KV key (`ALERTS_STATE`, 1 read/min, written only when a site changes after GitHub accepts the dispatch) and dispatches `alerts.yml` only on change (new, updated, upgraded or ended). Design and policy quotes: `docs/research/FAST_ALERTS.md`.
- For each scheduled slot it asks the Actions API whether a run of that workflow has started since 5 minutes before the slot (any event: schedule, dispatch, manual). If none has, it sends `workflow_dispatch` on `main`. It keeps checking for up to 45 minutes after the slot (`now.yml`: 10 minutes), so a failed dispatch is retried and a late GitHub cron run counts.
- Source and deploy steps: `infra/dispatch-worker/` (from 28 Nov 2026; deployed with wrangler, no account id or token in the repo).
- `now.yml` slot (added 28 Nov 2026): minute 55 of every hour. Same rule as the others: ask `GET /repos/{owner}/{repo}/actions/workflows/now.yml/runs?created=>=<slot minus 5 min>`; if no run has started, send `POST /repos/{owner}/{repo}/actions/workflows/now.yml/dispatches` with body `{"ref": "main"}` (no inputs), headers `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2022-11-28`, `Authorization: Bearer <GH_TOKEN>`. Keep retrying for 10 minutes only (not 45): by minute 10 the hourly refresh takes over. The existing token (Actions read and write, this repository only) covers it; the existing every-5-minutes cron covers the timing, so no new Cloudflare cron trigger.
- It only starts runs. GitHub Actions is still the only writer of the `data` branch and Pages.
- Token: a fine-grained personal access token, this repository only, repository permission Actions: read and write (Metadata: read is added by GitHub). Nothing else. Per GitHub's permission table, that covers listing runs and dispatching workflows; it cannot push code, read secrets or change settings.
- Stored only as the Worker's encrypted secret `GH_TOKEN` (hidden in the Cloudflare dashboard and Wrangler after it is set). Never in this repo, a workflow, or a GitHub secret.
- The Worker has no public address: its `workers.dev` URL is turned off, so it runs only from its cron.
- Missed runs: no failure alert yet. Staleness shows in the app ("Updated X hours ago", the 6-hour `stale` flag, the Now card's age) and on the Actions tab. The Worker's last 100 cron runs are listed in the Cloudflare dashboard (Workers & Pages, the Worker, Settings, Trigger Events).

**Backup: GitHub cron.** The `schedule` lines in both workflows are unchanged (minute 17; 09:47 and 15:47).

**Double runs are harmless.** When the cron and the Worker both start a run, the shared queue (below) runs them one after the other. A second hourly run pulls nothing new (`refresh.py` pulls only sources with a new run), reads the station again (2 requests), writes the same file and saves nothing if nothing changed; it costs about 1 runner minute. A second nightly run skips places already scored (`score.py --if-needed`; a dispatch without inputs has `force` false).

Sources (checked 25 and 26 Nov 2026):
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
- https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event
- https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens
- https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens
- https://developers.cloudflare.com/workers/configuration/cron-triggers/
- https://developers.cloudflare.com/workers/platform/limits/ (Free: 100,000 requests a day, 5 cron triggers an account)
- https://developers.cloudflare.com/workers/configuration/secrets/

### Station observations (the "now" block)
- `obs.py` makes two calls an hour per place with an approved station (Kitimat only), on ECCC's real-time SWOB on the MSC GeoMet OGC API (`https://api.weather.gc.ca/collections/swob-realtime/items`): the hourly records since 06 UTC (about 6 KB) and the newest minute records (one until 28 Nov 2026; since then the last 15, for precipitation falling now, with only the fields used). Only the fields we use. Raw answers are not kept: only the processed block in `<place>/now.json`.
- Current temp, dew point, humidity, wind and gust come from whichever record is newer, the minute or the hourly one; a minute value is used only if its quality flag is there and passed. Minute records have no flag on dew point, wind or gust, so those come from the hourly record. Pressure, tendency and the so-far values always come from hourly records. `values_from` in the block says which record each value came from (`docs/JSON_SCHEMA.md`).
- Posting delay: ECCC documents none (records can be fetched "as soon as they become available"). Datamart file times for Kitimat Forest Ave on 25 Nov 2026: hourly records posted 0 to 6 minutes after the hour (22 records); minute records median 0, 95th percentile 3 minutes. The 22:00 UTC hourly record never came: the station sent nothing from 21:25 to 22:04. So minute 10 is late enough, and the minute record keeps "now" within minutes of the run.
- MSC usage policy (https://eccc-msc.github.io/open-data/usage-policy/readme_en, checked 25 Nov 2026): a meaningful User-Agent (ours names the project and this repo, nothing else), only the data you use, no no-cache headers, contact MSC above 86,400 requests a day. We make 48 (two an hour), more if a run is doubled.
- A refused or empty hourly answer is logged (`eccc_swob`) and the last block stays; the app ages it by `observed_at`. A refused minute answer is logged ("minute record") and the block is built from hourly records alone. The app still reads only GitHub Pages.
- Third request (from 27 Nov 2026): the station's hourly records with every field, for the archive (`backend/wxc/swob_archive.py`): normally the last 3 hours (3 or 4 records, about 25 KB), back to the oldest missing hour of the last 48 hours after a refusal or a late record, back to 29 days on the first run. 72 requests a day in all. A refusal is logged (`eccc_swob_archive`) and filled in on a later run.
- Fourth request (from 22 Dec 2026): the approved station's minute precipitation, temperature, humidity and dew point records for the last 75 minutes (`backend/wxc/swob_minutes.py`), saved to `<place>/swob/minutes-<YYYY-MM-DD>.jsonl` (UTC day; whole past days gzipped as `.jsonl.gz`) so `backend/scripts/now_replay.py` can check exact within-hour rain timing. Skips any place whose newest saved minute is under 10 minutes old, caps total extra wall time under 30 s (25 s budget across all places; measured 4.9 s live across all 7 approved stations on 22 Dec 2026), and logs one refusal line (`eccc_swob_minutes`) without failing the run.

### Nearby stations and the blended "now" (built 28 Nov 2026)
Owner decision after `docs/research/NOW_STATIONS.md`: "now" for Kitimat blends Forest Ave with the 6 BC air network stations in town, openly licensed only (Open Government Licence - British Columbia). BC Wildfire, BC highways and NAV CANADA data are never fetched by the jobs, stored or published.
- **One request a run** to the Province's current-hour file (`backend/wxc/bcair.py`; https://envistaweb.env.gov.bc.ca/aqo/csv/bc_air_monitoring_stations.csv, about 46 KB, every BC station's newest hour). Our User-Agent as for ECCC. A refusal is logged (`bc_air`) and "now" falls back to Forest Ave alone (`now.blend.status` `station_only`, with the reason).
- **When it posts**: 4 to 50 minutes after the hour (three checks, 28 Nov 2026: Last-Modified 16:50, 19:49 and 20:04 UTC for the hours ending 16:00, 19:00 and 20:00; at 20:16 one station still showed the hour before). So the hourly run at minute 10 has the hour just ended or the one before; the light run at minute 55 has the hour just ended (then about 55 minutes old). The readings are hourly means either way, so the light run's main gain is a fresher Forest Ave reading.
- **Saved** (`<place>/bc_air/`): the approved stations' rows as sent (meteorological columns only, about 270 bytes a row, 6 rows an hour, about 40 KB a day raw), and `checks.json` (the quality-check state, a few KB to about 35 KB). The file holds only the newest hour, so a missed hour stays a gap.
- **Blend and checks** in `publish.py` (`backend/wxc/nowblend.py`; `docs/ALGORITHM.md`, "Now from several stations"). No extra download: the first guess is our own saved forecast. Forecasts are unchanged: the hourly nudge and today's so-far values still use Forest Ave's own reading (diff proof in `docs/BUILD_PLAN.md`, Stage 4).
- **The light run** (`now.yml`, `backend/ci/now.sh`): `obs.py` (2 ECCC requests, 1 archive request, the Province's file) and `publish.py --now-only` (the place file and the now log; the consensus log and the issue ledger are left to the hourly run). Shares the `data-branch` queue. About 1 runner minute.

### ECCC city forecast: fog, alerts and the shadow log (built 29 Nov 2026; alerts and log 30 Nov 2026)
Owner request (to-do 35): no Kitimat station measures fog or visibility, so the place file repeats what Environment Canada's own public forecast says (`backend/wxc/citypage.py`, `fog` in `docs/JSON_SCHEMA.md`). Owner decision 30 Nov 2026: also publish every alert on the city page (`alerts`), and log ECCC's forecast for a shadow score (`backend/wxc/eccc_shadow.py`).
- **Source** (checked 29 and 30 Nov 2026): MSC Datamart "Weather forecast data by city in XML format", https://eccc-msc.github.io/open-data/msc-data/citypage-weather/readme_citypageweather-datamart_en/ ; files in `https://dd.weather.gc.ca/today/citypage_weather/BC/{HH}/`. Sent at least hourly, sooner for warnings and amendments. Sites (site list linked from that page, checked 30 Nov 2026): Kitimat `s0000756` (54.05 N, 128.65 W) for Kitimat and MK Bay Marina; Terrace `s0000757` (54.52 N, 128.60 W) for Terrace and Lakelse Lake (about 14 km from Terrace's point, 38 km from Kitimat's). The GeoMet `citypageweather-realtime` collection is marked experimental, so the Datamart files are used.
- **Licence**: ECCC Data Servers End-use Licence v2.1.1 (August 2026), https://eccc-msc.github.io/open-data/licence/readme_en/ . Commercial use allowed with attribution ("Data Source: Environment and Climate Change Canada"); weather alerts must be reproduced without altering their content or intent, and nothing may suggest official status or endorsement (section 5). So alert descriptions are published and shown exactly as sent, with ECCC's link, and the app says it is independent.
- **Requests**: in `obs.py`, so both the hourly run (about minute 11) and the light run (about minute 56): one directory listing per run shared by every place (all BC sites are in the same hour folder; up to 3 more hours back only if a site's file is not there yet, from yesterday's dated folder just after midnight UTC, because `/today/` then holds the new day only), and each site's XML (about 34 KB) only when its name changed. Measured on 29 and 30 Nov 2026: about 51 runs a day (24 hourly, 24 light, about 3 GitHub schedule backups), so about 51 listings plus about 48 files (one new file per site per hour, Kitimat and Terrace): about 100 ECCC city page requests a day (about 75 before 30 Nov with Kitimat alone), plus the SWOB requests above. Worst case with every retry: 18 a run, about 920 a day. MSC's threshold is 86,400 a day (https://eccc-msc.github.io/open-data/msc-datamart/readme_en/). 0 Open-Meteo calls.
- **Refusals**: ECCC answered HTTP 429 once during local CI on 30 Nov 2026. Each request is tried 3 times, waiting 10 s then 30 s, longer when ECCC sends Retry-After (at most 60 s a wait); a refusal is logged (`eccc_citypage`, kind `limit` for 429 or 503) and the run goes on. MSC asks clients to use its AMQP notices rather than directory listings to find new files (same page); a short GitHub Actions job cannot hold a subscription, so one listing a run is the lightest polling we can do. An always-on route could subscribe instead.
- **Saved**: `<place>/eccc_forecast.json` (about 1.5 KB, periods' text and the alerts as sent, rewritten when ECCC sends a new file), `<place>/eccc_checked.json` (last successful check, rewritten every run), `eccc_forecast_log/<site>/<YYYY-MM>.jsonl` (append-only, one line per new issue: about 5.2 KB raw, 1.0 KB compressed; ECCC issued 3 or 4 Kitimat forecasts a day on 29 and 30 Nov, so about 40 KB raw and 8 KB compressed a day for the two sites, about 0.25 MB compressed a month), and `<place>/eccc_shadow.csv` and `.json` (nightly).
- **Alert freshness**: `alerts.checked_at` is the last successful check; the app warns "Alerts not checked since ..." and points to ECCC when it is more than 90 minutes old on the phone's clock (reasoning in `docs/JSON_SCHEMA.md`, `alerts`). The app now also looks for the light run's file (from minute 2 of the next hour; `RefreshPolicy.swift`).
- **How old an alert can be** (from the moment ECCC's city page file carries it): our next check comes within about 45 minutes (the gap from minute 11 to minute 56), the run and Pages deploy take up to about 8 minutes (measured), and GitHub Pages may cache the old file for up to 10 minutes. So about 1 hour at worst when both runs work, and up to about 1 hour 20 minutes when one run is missed (then the gap is about 60 minutes). After 90 minutes without a check the app says so. ECCC's own delay from issuing a warning to the city page file is not documented and is not included. The app does not refresh in the background: it picks a new file up when opened, on a tab switch or on pull to refresh.
- **Failure**: a refused or missing file is logged (`eccc_citypage`) and the last saved forecast stays; once it was issued more than 24 hours ago the place file has no `fog` block. The `alerts` block stays for every place with a city page and says when the last check was.
- **Earlier issues**: `<place>/eccc_forecast.json` was rewritten on every new file from 29 Nov 2026, so its git history on the `data` branch holds the issues before the log started; `backend/scripts/eccc_backfill.py` reads each one's original XML again from the Datamart's dated folders (`https://dd.weather.gc.ca/YYYYMMDD/WXO-DD/citypage_weather/...`, kept 30 days by MSC) and logs it. `eccc_backfill.py --datamart` (owner decision 30 Nov 2026) logs every issue still in the dated folders for each logged city page: it reads the forecast as of the end of four hours a day (05, 11, 17 and 23 UTC) and, between two reads that differ, the hours in between until each change is found, so it needs far fewer requests than reading every hourly file; at least 2 s between requests, Retry-After honoured, a clean stop after two requests in a row still refused. MSC keeps no longer archive of city forecasts that we found; the 30 dated days are the only backfill source (licence as above).

### Current condition and the "now" log (built 28 Nov 2026)
Owner decision: "now" comes from measurements first. `now.condition` takes precipitation falling now and its phase from the station's gauges (`now.precip_now`), and only the cloud from the forecast's current hour (median of the sources' newest runs) until there is an observed cloud source; `now.basis` says which is which. Every publish appends what "now" said and a shadow 6-hour strip (not published) to `<place>/now_log.jsonl`; `score.py` matches it nightly to the station's saved hourly records (`live_now.csv`, `now_scores.json`), whether or not the forecast scores are due, and never fails the run over it. No extra download: the strip uses the saved pulls, the truth the saved station records. Formats: `docs/JSON_SCHEMA.md`. Not shown in the app until verified.

The `data` branch README is copied from `backend/ci/data_branch/README.md` by `save_data.sh` on every job (from 28 Nov 2026), so it follows `main`.

### Shadow collection for hourly and conditions (built 27 Nov 2026)
Owner decision after `docs/research/HOURLY_AND_CONDITIONS.md`: save now what hourly forecasts, gusts and conditions will need, publish nothing, show nothing.
- **Station records** (`<place>/swob/`): every field of every hourly SWOB record from the approved station, including gusts, the rain sensor and snow depth (the real-time service keeps only about 30 days). Compact and lossless: constant fields (units, station names, flags) once in `fields.json`, one line per hour in `hourly-<YYYY-MM>.jsonl` (about 2.4 KB raw, 0.16 KB compressed per line, measured on 696 real records; all 696 rebuilt exactly). Format: `docs/JSON_SCHEMA.md`.
- **Extra hourly variables** (`<place>/hourly/<YYYY-MM-DD>/<HHMMSS>Z_<source>.json`): after each deterministic pull, one more call for wind speed, direction and gusts, cloud cover total, low, mid and high, weather code, snowfall, humidity and visibility, lead 0 to 144 h of that run (about 10.6 KB raw each; cost 1.1 weighted calls, measured). A refused extra call is logged (kind `extra`) and never fails the source or the run.
- Kept apart from what scoring and publishing read (`<place>/<YYYY-MM-DD>/` and `state.json`). Checked 27 Nov 2026: on the same inputs, the old and new code wrote a byte-identical place file, `scores.json`, CSV records, consensus log and issue ledger (tests: `tests/test_shadow_collection.py`, `tests/test_publish.py`).
- Airport station reports used to validate the satellite cloud stay outside the repo and the `data` branch (owner decision, until NAV CANADA rights are confirmed).

### Queueing and fast alerts (updated 14 Dec 2026)
- `refresh.yml`, `now.yml`, and `nightly.yml` share one workflow concurrency group (`data-branch`, `queue: max`, `cancel-in-progress: false`): they wait their turn and none is cancelled.
- `alerts.yml` runs in its own workflow concurrency group (**`alerts-fast`**, `queue: max`, `cancel-in-progress: false`) with a 5-minute job timeout so an ECCC warning update never sits behind a slow hourly refresh or nightly scoring run (on 14 Dec 2026, a 30-minute Open-Meteo TLS timeout in `refresh.yml` plus a queued nightly delayed a Kitimat snowfall warning by over an hour).
- Shared writers cannot clash across the two queues:
  1. **Warning push:** `warning-push.yml` serializes in its own job-level concurrency group (`warning-push`, `cancel-in-progress: false`), so two runs never race on `warning-push.json` or CloudKit creates.
  2. **Pages deployment:** every workflow's `deploy` job shares job-level concurrency group `pages-deploy` (`cancel-in-progress: false`).
  3. **`data` branch rebasing:** `save_data.sh` rebases on a refused push and resolves any conflict on `*/eccc_forecast.json` or `*/eccc_checked.json` monotonically via `backend/scripts/sync_eccc_alerts.py` (keeping whichever record has the newer file send time and receipt binding; `.jsonl` logs use `merge=union`).
  4. **Nightly protection:** `nightly.sh` syncs any newer `*/eccc_forecast.json` and `*/eccc_checked.json` from `origin/data` right before `publish.py`, so a nightly run that started before a warning does not publish the older alerts.
  5. **Newest alerts before every upload (24 Dec 2026):** `newest_alerts.sh` runs after `save_data.sh` in the hourly, now, nightly and alerts jobs. It takes any newer `*/eccc_forecast.json` and `*/eccc_checked.json` from `origin/data` and rewrites only the `alerts` block in `public/`, so a job that read its city pages before `alerts.yml` published a warning does not take it off Pages. What is left is the gap between that step and the deploy itself.
- **City page not listed yet (24 Dec 2026):** the fast job can start before the Datamart lists the new city page (23 Dec 2026, 05:12 UTC: Victoria had the wind warning, Powell River did not, and its push went out 45 minutes after ECCC's issue time). With `--alerts-only`, `obs.py` reads a site again after 30, 60 and 90 seconds while GeoMet lists an alert issued after the saved city file was sent: at most 3 more listings a province and 3 more files a site, only then.
- **Job timeouts and Open-Meteo caps (14 Dec 2026):** `refresh.yml` `timeout-minutes: 12` (was 30), `now.yml` `8` (was 15), `nightly.yml` `25` (was 60), `alerts.yml` `5`, all `deploy` jobs `5` (was 10). `openmeteo.get_json` caps per-request timeouts at 20 s (was 120 s), network retries at 3 tries and a 45 s per-call budget, and `refresh.py` enforces a total run-level Open-Meteo budget (240 s) so one hanging endpoint fails fast and the run still publishes.

### Nightly scoring after ECCC posts
ECCC does not document when a day's values appear in the climate-daily API. On 25 Nov 2026 at 03:51 UTC the row for 24 Nov existed but was empty. So scoring runs twice: 09:47 UTC (01:47 PST) and 15:47 UTC (07:47 PST). The second run rescores only if the first did not have yesterday's station values (`score.py --if-needed`). The shadow run will show which slot gets the data; move the times then. A run that had to use a saved copy for any download also does not count as scored (next section), so the second slot redoes it. The 07:47 PST backup run stops at the start when every place is already scored, so it publishes and deploys nothing (to-do #64, 6 Dec 2026).

### Refusals
- Every failed call is a line in `refusals.jsonl` on the `data` branch (kinds in `backend/scripts/refusals.py`).
- Bad answers never replace good data (to-do #57, from 3 Dec 2026). An empty, cut short or malformed answer from Open-Meteo (hourly pulls and the nightly Previous Runs), ECCC (SWOB, the archive, the nightly station data) or the Province's air station file is logged and nothing is saved from it; the last good copy stays and the usual stale handling shows its age. An Open-Meteo answer identical to the saved pull (the same run again) is not saved and its run is not recorded, so `fresh_data_at` does not move. An older SWOB reading never replaces a newer saved "now" block. The issue ledger gets a run's lines only when every place file of the run published. The nightly replaces its five score files together or not at all.
- Each run's page shows the refusals logged during that run (job summary).
- A source that could not be pulled is a warning, not a failed run: the run still publishes and saves. A run fails only if publishing, scoring or saving fails (GitHub emails the owner on failure).
- Shadow-run count: `uv run python backend/scripts/refusals.py --since <time>` on a checkout of `data`.
- Each refusal line also names the runner's cloud and region (`runner`, from `backend/ci/runner_info.sh`, which both nightly jobs and the hourly job print first). The internet address itself is not logged.

### Nightly: keep the last good scores (built 27 Nov 2026)
Why (independent review, finding 2): the nightly re-downloads live in the Actions cache, not Git. If the cache is gone (evicted after 7 days unused, or not restored) and Open-Meteo refuses the Previous Runs calls, nothing is left for days 1 to 7, and the old code wrote a `scores.json` with days 8 to 14 only over good scores; the next hourly publish then had no highs for days 1 to 7 with `stale` false.
1. New scores are a candidate. `score.py` promotes them only if every day 1 to 7 has, for highs and lows, a source with a habit fix and an error and the consensus's own recent miss, and (from 3 Dec 2026, to-do #57) every day 1 to 14 has precipitation and every day 8 to 14 has highs and lows from a source other than the normal (`why_unusable` in `backend/wxc/score.py`). A promoted candidate replaces `scores.json`, `hourly_scores.json` and the three live CSVs together: all are written to temporary files, then renamed, and a failure puts back the ones already renamed.
2. Otherwise `scores.json` is left exactly as it was (and `live_scores.csv`, `live_consensus.csv`, `live_issues.csv` too), the reasons go to `<place>/scores_rejected.json` and the refusal log (kind `scores_rejected`), and `score.py` exits 1. Publishing goes on with the last good scores; the place file's `scores_computed_at` says how old they are.
3. `already_scored` is false while a rejection for today stands, so the second slot or a manual run tries again; `missing.py` counts the rejected attempt's rate-limit losses, so `om_refused` starts the retry job.
4. Who fails the run: `nightly.sh` fails when scoring failed, except in the first job (`RETRY_ON_LIMIT=1` in `nightly.yml`) when Open-Meteo rate limits were behind it (`missing.py --status` exits 3). Then the first job passes so the retry job runs on a fresh runner; if that one still cannot score, it fails and GitHub emails the owner. A rejection with no rate-limit refusal behind it (network errors, missing data) fails the first job at once.
5. A promoted candidate deletes `scores_rejected.json`.
Tested in `tests/test_last_good_scores.py` and in `local_test.sh` (below).

### Nightly: Open-Meteo rate-limit refusals (built 26 Nov 2026)
Why: on 25 Nov 2026 the 19:37 UTC nightly got "Daily API request limit exceeded" for all 18 Open-Meteo calls (another user of the runner's shared address had used the quota). It scored on saved copies, and the 23:49 UTC nightly then skipped as "already scored", so nothing retried.
1. `score.py` lists every download it could not refresh in `scores.json` as `downloads_stale`: `download` (`previous_runs`, `single_run`, `station`, `normal`), `source`, `day` for Single Runs, `why` (`limit` for an Open-Meteo rate-limit refusal, `error` for anything else) and `used` (the saved copy, if any).
2. `already_scored` is false while that list has entries, so any later nightly (the retry job, the second slot, a manual run) rescores.
3. After saving, `missing.py` lists the `limit` entries for today's issue date and sets the job output `om_refused`.
4. `om_refused=true` starts the `retry` job: the same steps on a new runner (each job is a new VM; our first 9 runs landed in 6 cloud regions), uploaded as `github-pages-retry`. Deploy uses the retry's site when there is one.
5. The retry job ends with `missing.py --fail-on-limit`: if rate-limit refusals still left data missing, the job fails, the run fails and GitHub emails the owner. The site and data from the retry are still saved and deployed.
- Never counted: Single Runs Open-Meteo answers it does not have ("not available", "No data is available"). They are logged as `single_run` as before, are not stale and never fail a run. A rate-limit refusal is never treated as "gone" (it is asked for again next night).
- Network errors are stale (a later nightly rescores) but do not start the retry or fail the run.
- Retrying on the same runner is pointless for daily refusals: the address stays refused until Open-Meteo's daily reset (UTC midnight, `RateLimiter.swift`).
- The hourly job has no retry: the next hourly run is already on a new runner, and sources not pulled are pulled then.

### Nightly sky truth (added 11 Dec 2026)
- `backend/scripts/sky_nightly.py` runs in `nightly.sh` after `publish_marine.py --restore` and before `save_data.sh`.
- **Saved under `data/store/`**: `<place>/sky/truth.jsonl` (one line per `(date, source)`, ~150 bytes a line) and `<place>/sky/issued.jsonl` (leads 1 to 3 from `public/<place>.json`, 3 lines per place per night, ~100 bytes a line): estimated ~0.5 KB raw per place per day (~2 KB a day across four places, under 1 MB a year). Raw satellite values and observer rows are not saved.
- **Calls per night**: about 2 S3 listings (`ABI-L2-ACMF`, `ABI-L2-DSRF`) and 2 HTTP range reads per daylit hour (one scan read serves all live places together), plus 1 ECCC `climate-hourly` call for Terrace A (`1068134`).
- **GOES-18 source**: NOAA Open Data Dissemination program on AWS (`https://noaa-goes18.s3.amazonaws.com`), public, no account, no cost (`https://registry.opendata.aws/noaa-goes/`).
- **Failure handling**: stops cleanly after `--max-minutes` (default 6) and records missing scans; if the script fails, `nightly.sh` prints a warning and carries on without failing the job or blocking Pages.

### Stale data
Unchanged from Stage 1: `kitimat.json` sets `stale: true` after 6 hours without a new pull, and the app also checks the times itself (`docs/JSON_SCHEMA.md`). There is no failure alert for missed runs yet (see "What starts the runs"). Second route (home Mac or Google Cloud VM) is a plan, not built: switch only if the shadow run shows refusals above about 1 in 20. Setup guide for the always-on home Mac mini and its external SSD: `docs/MAC_MINI.md`.

## Limits (GitHub docs, checked 25 Nov 2026)
| Limit | Value | Our use |
|---|---|---|
| Repo size | ideally under 1 GB, under 5 GB strongly recommended | about 10 to 15 MB a month (below) |
| File size | warning over 50 MiB, blocked over 100 MiB | largest file 10 MB (normal records) |
| Actions minutes, public repo, standard runners | free | about 1 minute an hour |
| Job time | 6 hours per job | about 1 to 3 minutes |
| Actions cache | 10 GB per repo; entries unused for 7 days are removed | about 1 to 2 MB a night |
| `GITHUB_TOKEN` API | 1,000 requests an hour per repo | 2 a night |
| Pages | site under 1 GB; 100 GB a month bandwidth (soft); 10 builds an hour soft limit does not apply to custom Actions workflows | one 6.5 KB file, about 26 deploys a day |
| Schedule | can be delayed at high load, busiest at the top of the hour; queued jobs may be dropped; runs on the default branch only | backup only (minute 17 and 47); runs started by `workflow_dispatch` |

Sources:
- https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github
- https://docs.github.com/en/actions/reference/limits
- https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching
- https://docs.github.com/en/billing/managing-billing-for-github-actions/about-billing-for-github-actions
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
- https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/disabling-and-enabling-a-workflow
- https://docs.github.com/en/rest/actions/workflows#enable-a-workflow
- https://docs.github.com/en/actions/writing-workflows/choosing-what-your-workflow-does/control-the-concurrency-of-workflows-and-jobs
- https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits
- https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages

## Scheduled workflows and the 60-day rule
GitHub: "In a public repository, scheduled workflows are automatically disabled when no repository activity has occurred in 60 days." The docs do not define activity. Three layers:
1. The workflows commit to the `data` branch every hour.
2. The nightly `keepalive` job calls the "Enable a workflow" API for both workflows (no change while enabled).
3. Any commit to `main` by the owner counts as activity in any reading of the rule.

Not proven until day 60. Watch for: the Actions tab shows a workflow as disabled, or `kitimat.json` goes stale. Fix: Actions tab, pick the workflow, Enable workflow (or `gh workflow enable refresh.yml`).

## Expected growth
Measured on the Stage 1 store, packed by Git (25 Nov 2026):
- Starting `data` branch: 1.9 MiB (2,124 Single Runs, normal records, the first pulls, scores).
- Deterministic pull: about 0.75 KiB each; about 45 a day (most sources post every 6 hours, some have several components).
- Ensemble pull: about 16 KiB each; about 10 a day (ECMWF ENS and GEFS 4 a day, GEPS 2). NOAA HGEFS mean (from 12 Dec 2026, Kitimat only): one series, about 12 KB raw (a 16-day, 2-variable HGEFS answer measured 12 Dec 2026), up to 4 a day.
- Single Runs: about 1 KiB each, 9 a day. `live_scores.csv` grows about 30 KiB a day once scored. `consensus_log.jsonl` grows 407 bytes a day per place (measured 27 Nov 2026), about 150 KB a year; `issue_ledger.jsonl` grows 5,663 bytes a day per place (measured 27 Nov 2026 on a copy of the `data` branch, 9 models and the normal), about 2 MB a year; `live_consensus.csv` about 1 KiB a day. Commits and folder listings: about 75 KiB a day.

Beta hourly (from 28 Nov 2026): each deterministic pull file grows from about 11 KB to about 20 KB raw (7 variables instead of 2; about 2.2 to 2.8 KB compressed, measured on two answers 28 Nov 2026), about +0.35 MB a day raw over 40 pulls; `hourly_scores.json` about 20 KB, replaced nightly; the now log lines grow by the published hours (about 3.7 KB a run). Estimate, to be replaced by the measured growth after real runs.

Shadow collection, measured on the first three real hourly runs (28 Nov 2026, 00:10 to 02:10 UTC; sizes from a fresh clone of `data` packed with `git gc --aggressive`): extra-variable files 10.1 to 10.7 KB raw, 0.6 to 2.9 KB packed (mean 1.8 KB); station records 2.4 KB raw a line, 64 to 67 bytes packed per hourly update; the one-off 29-day station backfill 0.12 MB packed. With 40 to 41 deterministic pulls a day (counted on the `data` branch, 26 and 27 Nov 2026): **about 75 to 80 KB a day packed (about 2.4 MB a month), about 480 KB a day unpacked in the checkout**.

The "now" log (from 28 Nov 2026): about 3.4 KB raw a line, one per publish (about 24 a day, about 80 KB raw a day); it only grows at the end, so Git stores little more than the new lines compressed (estimate). With the blend (28 Nov 2026 evening) a line is about 6.6 KB raw, 1.5 KB compressed (measured on one real line), and the light run doubles the lines: about 48 a day, about 320 KB raw and 75 KB compressed a day. The BC station rows add about 40 KB raw a day. Estimate, to be replaced by the measured growth.

Station minute precipitation archive (`<place>/swob/minutes-<YYYY-MM-DD>.jsonl`, from 22 Dec 2026; `backend/wxc/swob_minutes.py`): measured on a live full UTC day for Kitimat Forest Ave (`1064324`, 2026-12-21, 1,438 minutes) at **379,503 bytes (370.6 KiB) a day raw** (about 264 bytes a minute; 75-minute live checks across the other full-sensor stations measured 254 to 266 bytes a minute, Tsawwassen 29 bytes a minute, Vancouver 0 records). Uncompressed, that is **138.5 MB a year per place** (over the 50 MB per place yearly threshold; about 970 MB a year across the 7 current approved stations at full-sensor rate, or 13.85 GB a year for 100 places), so whole past UTC days are gzipped (`minutes-<YYYY-MM-DD>.jsonl.gz`, `mtime=0`). Gzipped, Kitimat's full day is **8,836 bytes (8.6 KiB) a day** (42.9x compression): **3.23 MB a year per place**, **22.6 MB a year for the 7 current approved stations** (plus about 2.7 MB for the active uncompressed day; about 16.5 MB a year at the 5 full plus 1 minimal station mix seen on 22 Dec 2026), and **323 MB a year for 100 places** (plus about 38 MB for the active uncompressed day).

Estimate: **about 350 KiB a day, 10 to 15 MB a month, 120 to 180 MB a year** (about 70% of it the ensemble record). At that rate the 1 GB guideline is about 6 years away. Unpacked, the checkout grows about 55 MB a month; each run downloads the packed size. Check the real number after the first week (`git count-objects -vH` on a fresh clone of `data`). If it ever matters: archive old months as release files, or check out only recent days in the hourly job.

## Open-Meteo calls from Actions
- Now only (`now.yml`, from 28 Nov 2026): **0 calls**. The blended "now" uses the saved pulls as its first guess.
- Hourly: model-update metadata (free) plus about 55 pulls a day, and from 27 Nov 2026 one extra-variable call (1.1 weighted, measured) per deterministic pull, 40 to 41 a day (44 to 45 weighted). From 28 Nov 2026 the deterministic pulls ask for 7 variables instead of 2 at the same cost (1.0 weighted each, measured); the beta hourly blocks and the hourly habit fix add no calls (the habit fix reuses the nightly's Previous Runs copies). Upper bound about 395 weighted calls a day, before and after the beta; nightly (fast nightly, from 30 Nov 2026): 9 Previous Runs calls for the last seven days (1.4 each) and up to 9 Single Runs (1.0 each), up to 21.6 weighted; on Sundays (issue date) the weekly full rebuild asks for the full window instead (20.1 each), up to 189.9, so +168.3 once a week, and the same again on the night a refused rebuild is retried (to-do #14, 3 Dec 2026). Upper bound about 350 weighted calls a day, counting every ensemble member as a variable: under 4% of the 10,000 daily limit.
- NOAA HGEFS mean (from 12 Dec 2026, recorded with no weight): one live forecast API pull per new run at Kitimat, the only place that pulls ensembles. It updates every 6 hours (https://open-meteo.com/en/docs/gfs-api), so up to 1 more counted call per hourly refresh and up to 4 a day at 1.0 weighted each (2 variables over 16 days, by the weighting rule below; not yet measured), plus 1 free metadata call per hourly run. The hourly upper bound goes from about 395 to about 399 weighted calls a day.
- Hourly wind and humidity record (from 23 Dec 2026, `backend/wxc/airscore.py`): nightly, 9 Previous Runs calls a place at 7 scored places and Terrace. First night 6.3 weighted each (measured), about 450 in all; later nights ask for the last 5 days only, 1.4 each, about 100 in all (calculated). Downloads stop after 4 minutes a night and carry on the next. The nightly job's limit went from 25 to 35 minutes: the 21 Dec 09:52 UTC run was cancelled at 25 and the 22 Dec one took 23.
- Measured cost (Open-Meteo's `X-RateLimit-Cost` header, 26 Nov 2026): a deterministic pull 1.0, GEFS 7.09, ECMWF ENS 11.66, one Previous Runs call 20.0, one Single Run 1.0; a full nightly 18 calls, 189.0 weighted (local test run). Weighting: https://github.com/open-meteo/open-meteo/blob/main/docs/api-rate-limiting.md (calls = max(1, variables / 10 x max(1, days / 14)), every ensemble member and every model counts as variables).
- Pacing (from 27 Nov 2026): Open-Meteo answered "Too many concurrent requests" (HTTP 429) to about 10 calls in flight from one address (measured 27 Nov 2026; not in its docs). `openmeteo.get_json` keeps at most 2 counted calls in flight per process and 0.5 s between their starts (metadata files are not paced), and retries that refusal like the minutely limit.
- Every counted call prints its cost and Open-Meteo's `X-RateLimit-Remaining`, `-Limit` and `-Window` in the job log (host, path and model only, never the query); each script ends with a total. Metadata files carry no such headers (not counted). A low "remaining" on a run's first call means other users of that address.
- GitHub runners share internet addresses with other users, and Open-Meteo counts limits per address ("Usage is generally shared by requests from the same public IP address", https://github.com/open-meteo/open-meteo/blob/main/docs/api-rate-limiting.md). That is the main risk; refusals are logged and counted in the shadow run.
- It happened on 25 Nov 2026: the 19:37 UTC nightly run got "Daily API request limit exceeded" for all 18 Open-Meteo calls, from a runner whose address others had used up. Scoring fell back to the saved copies (Previous Runs saved at 04:07 UTC); the 24 Nov Single Runs it could not get are fetched on a later night. The run took 27 min 48 s instead of under a minute because each call was retried 8 times with 4 to 18 s waits (88 s a call). Since 26 Nov, `openmeteo.get_json` gives up at once on the hourly and daily limits (or a `Retry-After` over 2 minutes) and retries only the minutely one; a refused call now costs one request.
- If refusals stay common after the nightly retry: Open-Meteo's terms suggest Cloudflare Workers ("we apply limits per Cloudflare user", https://open-meteo.com/en/terms, checked 26 Nov 2026) and its rate-limit note says Worker traffic "may be grouped by Worker identity instead" of by address. Researched 26 Nov 2026 as a failover route (Actions would call the Worker only after a direct refusal); on hold by owner decision, not built. The Worker still only starts runs and fetches no weather data.

## Test locally
`backend/ci/local_test.sh` runs the job scripts against a stand-in for GitHub (a bare repo in a scratch folder), with live data:

```bash
bash backend/ci/seed_data_branch.sh /tmp/wxc-seed
```

```bash
bash backend/ci/local_test.sh /tmp/wxc-ci /tmp/wxc-seed
```

It checks: `kitimat.json` is written and matches the schema; it is not committed to `main`; nightly re-downloads are not committed; skipped and forced scoring; simulated Open-Meteo refusals (below); a push race is rebased and retried; commit identities; sizes. It cannot test GitHub's scheduler, the Actions cache, permissions, Pages deployment or runner address limits; the first runs on GitHub check those. Workflow syntax: `actionlint` (config in `.github/actionlint.yaml`; it does not know `queue` yet).

Result 25 Nov 2026: all checks passed; hourly job 11 s, forced nightly 19 s on the development Mac.

Simulated refusals (added 26 Nov 2026): `backend/ci/fake_open_meteo/sitecustomize.py`, loaded only when that folder is on `PYTHONPATH` and `WXC_FAKE_OPEN_METEO` is set (never in the workflows), answers Open-Meteo calls locally: `daily` (HTTP 429 daily limit, as on 25 Nov) or `gone-runs` (Single Runs "not available"). Checks: the first job succeeds on saved copies and reports `om_refused=true`; an `--if-needed` rerun no longer skips; a retry that is still refused fails `missing.py --fail-on-limit`; a retry on a working address rescores, leaves nothing stale and passes; the next `--if-needed` run skips again; expected Single Runs gaps leave nothing stale and do not fail. Result 26 Nov 2026: 24 of 24 checks passed, against a copy of the real `data` branch.

Added 27 Nov 2026: the review's case on the real job scripts. With the download cache emptied and every Open-Meteo call refused, the new scores (days 8 to 14 only) are rejected and `scores.json` stays byte for byte; the first job passes with `om_refused=true`; the published file keeps days 1 to 7 highs and Certainty and names when its scores were computed; a retry that is still refused rescores, rejects again and fails; the next hourly keeps the highs; recovery promotes and clears the rejection. Result 27 Nov 2026: 32 of 32 checks passed, against a copy of the real `data` branch.

## Working with the data locally
```bash
git fetch origin data && git worktree add ../weather-consensus-data data
```
A second folder next to the repo, read only: the workflows are the only writers. Do not push to `data` by hand while they run.
