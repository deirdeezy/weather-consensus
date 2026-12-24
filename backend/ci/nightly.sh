#!/usr/bin/env bash
# Nightly job body (.github/workflows/nightly.yml). Run from the repo root with
# the data branch checked out at data/store.
# 1. score.py --freshest-day: station truth, habit fixes, weights (scores.json, live_scores.csv).
#    With IF_NEEDED=1 (the scheduled runs) a place already scored today with
#    yesterday's station data is skipped, so the later run only redoes the work
#    if ECCC had not posted by the first.
# 2. publish.py with the new weights.
# 3. publish_marine.py --restore: put back the last hourly marine file (no fetch).
#    The retry job runs this script too, so its upload keeps the file as well.
# 4. sky_nightly.py: save yesterday's GOES-18 and Terrace observer sky truth,
#    each model's lead 1 to 3 daylit cloud at the four starting places (Open-Meteo
#    Previous Runs, 36 weighted calls) and leads 1 to 3 from public/<place>.json
#    with the shipped word under data/store/<place>/sky/. Then sky_trial.py
#    scores the live sky word against the shipped one (data/store/sky/trial.json,
#    one line in the job summary; docs/ALGORITHM.md). Neither fails the job or
#    blocks Pages.
# 5. Save data/store to the data branch.
# 6. missing.py: report downloads Open-Meteo refused for a rate limit; on
#    GitHub Actions it sets the job output om_refused, which starts the retry
#    job on a fresh runner (.github/workflows/nightly.yml). The retry job then
#    runs missing.py --fail-on-limit to fail the run if data is still missing.
# If scoring failed (for example the new scores were rejected and the last good
# ones kept) the job fails, so GitHub emails the owner. One exception: with
# RETRY_ON_LIMIT=1 (the first nightly job) and Open-Meteo rate-limit refusals
# behind it, the job passes so the retry job runs on a fresh runner; the retry
# runs this script without RETRY_ON_LIMIT and fails the run if it fails too.
# The runner's cloud and region are printed first and added to refusal lines.
set -uo pipefail
start="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
summary="${GITHUB_STEP_SUMMARY:-/dev/stdout}"
py() { uv run --no-sync python "$@"; }
marine=0  # 1 = marine file missing from public/: fail after saving data, so Pages is not deployed
source backend/ci/runner_info.sh

# --freshest-day (owner decision 29 Nov 2026): train on yesterday's complete
# climate day (docs/research/CLIMATE_DAY_SWITCHES.md). --hour-ending-rain stays off.
flags=(--freshest-day)
[ "${FAST_NIGHTLY:-0}" = "1" ] && flags+=(--fast-nightly)
[ "${IF_NEEDED:-0}" = "1" ] && flags+=(--if-needed)
py backend/scripts/score.py ${flags[@]+"${flags[@]}"}
scored=$?
py backend/scripts/now_replay.py --last 24h || echo "::warning::Now replay could not run"
[ $scored -eq 0 ] || echo "::error::Scoring failed (see refusals below); the previous scores stay in use"

# Adopt any newer ECCC alert files pushed by alerts.yml while scoring ran, so
# this nightly publish never overwrites a live warning with an older checkout.
py backend/scripts/sync_eccc_alerts.py --fetch --branch "${DATA_BRANCH:-data}" \
  --from-ref "origin/${DATA_BRANCH:-data}" --store "${DATA_DIR:-data/store}" \
  || echo "::warning::Could not sync newer ECCC alerts before nightly publish"

py backend/scripts/publish.py
published=$?

# This job's Pages upload replaces the whole site: put back the last hourly marine
# file from data/store/marine without fetching anything (no clock moves forward).
if ! py backend/scripts/publish_marine.py --state-dir data/store/marine --restore; then
  echo "::error::Marine file could not be restored; site not deployed so the last good site stays live"
  marine=1
fi

if ! py backend/scripts/sky_nightly.py >> "$summary"; then
  echo "::warning::Sky truth not saved tonight"
fi
if ! py backend/scripts/sky_trial.py >> "$summary"; then
  echo "::warning::Sky trial not scored tonight"
fi

if ! py backend/scripts/stations.py; then
  echo "::warning::BC station list not refreshed tonight (keeping previous list)"
fi
if [ -f data/store/stations/bc.json ]; then
  mkdir -p public/stations
  cp data/store/stations/bc.json public/stations/bc.json
fi

if [ -d web ]; then
  mkdir -p public/app
  cp -R web/. public/app/
fi

bash backend/ci/save_data.sh "Nightly scoring $start" || exit 1
[ $published -eq 0 ] && bash backend/ci/newest_alerts.sh

{ echo "## Nightly scoring $start"; py backend/scripts/refusals.py --since "$start"; } >> "$summary"
py backend/scripts/missing.py | tee -a "$summary"
if [ $scored -ne 0 ] && [ "${RETRY_ON_LIMIT:-0}" = "1" ]; then
  py backend/scripts/missing.py --status
  if [ $? -eq 3 ]; then
    echo "::warning::Scoring failed with Open-Meteo rate-limit refusals; the retry job on a fresh runner decides"
    scored=0
  fi
fi
[ $scored -eq 0 ] && [ $published -eq 0 ] && [ $marine -eq 0 ]
