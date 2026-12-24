#!/usr/bin/env bash
# "Now only" job body (.github/workflows/now.yml), the light run at about
# minute 55 (started by the Cloudflare Worker). Run from the repo root with the
# data branch checked out at data/store. No model is pulled: 0 Open-Meteo calls.
# 1. obs.py: the station's newest observation (ECCC SWOB, 2 requests), its
#    hourly record archive (1 request), the Province's air station file
#    (1 request; backend/wxc/bcair.py) and ECCC's city pages for the alerts
#    (backend/wxc/citypage.py: one listing shared by all places, a site's file
#    only when it changed; retries with backoff), so alerts are checked twice
#    an hour.
# 2. publish.py --now-only: rewrite public/<place>.json and the now log from
#    the saved pulls; the consensus log and the issue ledger are left alone.
# 3. publish_marine.py --restore: put back the last hourly marine file (no fetch).
# 4. Save data/store to the data branch.
# A station or file that could not be read is a warning, not a failure. The
# job fails only if publishing or saving fails.
set -uo pipefail
# Actions isolates credentials in a separate step after the publish succeeds.
if [[ "${1:-}" == --push-only ]]; then
  uv run --no-sync python backend/scripts/push.py --from-store --save-data || echo "::warning::Warning push unavailable"
  exit 0
fi
start="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
summary="${GITHUB_STEP_SUMMARY:-/dev/stdout}"
py() { uv run --no-sync python "$@"; }
# Station reads normally take about 30 s. A slow station service must cost one
# round of observations, never the forecast: 22 of 200 hourly jobs to 19 Dec 2026
# hit the job limit, and all 12 checked had stopped here.
obs() {
  local cap=(); command -v timeout >/dev/null && cap=(timeout -k 10 "${OBS_LIMIT_S:-240}")
  ${cap[@]+"${cap[@]}"} uv run --no-sync python -u backend/scripts/obs.py
}
marine=0  # 1 = marine file missing from public/: fail after saving data, so Pages is not deployed
source backend/ci/runner_info.sh

if ! obs; then
  echo "::warning::No new station observation this run (see refusals below)"
fi

py backend/scripts/publish.py --now-only
published=$?

# This job's Pages upload replaces the whole site: put back the last hourly marine
# file from data/store/marine without fetching anything (no clock moves forward).
if ! py backend/scripts/publish_marine.py --state-dir data/store/marine --restore; then
  echo "::error::Marine file could not be restored; site not deployed so the last good site stays live"
  marine=1
fi

if [ -f data/store/stations/bc.json ]; then
  mkdir -p public/stations
  cp data/store/stations/bc.json public/stations/bc.json
fi

if [ -d web ]; then
  mkdir -p public/app
  cp -R web/. public/app/
fi

bash backend/ci/save_data.sh "Now $start" || exit 1
[ $published -eq 0 ] && bash backend/ci/newest_alerts.sh

{ echo "## Now only $start"; py backend/scripts/refusals.py --since "$start"; } >> "$summary"
[ $marine -eq 0 ] || exit 1
if [[ $published == 0 && "${1:-}" != --separate-push ]]; then
  py backend/scripts/push.py --save-data || echo "::warning::Warning push unavailable"
fi
exit $published
