#!/usr/bin/env bash
# Fast alerts-only job body (.github/workflows/alerts.yml), dispatched by the
# Cloudflare Worker when MSC GeoMet weather-alerts changes for any of our
# places. Run from the repo root with the data branch checked out at data/store.
# 0 Open-Meteo calls, 0 SWOB/BC Air/marine fetches.
# 1. obs.py --alerts-only: fetch ECCC city pages (backend/wxc/citypage.py).
# 2. publish.py --alerts-only: rewrite published place files with the updated
#    alerts block (no consensus_log, issue_ledger, now_log, sky/latest
#    or bc_air/checks.json writes).
# 3. publish_marine.py --restore: keep the last hourly marine file (no fetch).
# 4. Copy stations/bc.json and web/ into public/.
# 5. Save data/store to the data branch (conflict-safe on ECCC alert files).
# 6. Run warning-push (or --push-only when called by warning-push.yml).
set -uo pipefail
# Actions isolates credentials in a separate step after the publish succeeds.
if [[ "${1:-}" == --push-only ]]; then
  uv run --no-sync python backend/scripts/push.py --from-store --save-data || echo "::warning::Warning push unavailable"
  exit 0
fi
start="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
summary="${GITHUB_STEP_SUMMARY:-/dev/stdout}"
py() { uv run --no-sync python "$@"; }
marine=0  # 1 = marine file missing from public/: fail after saving data, so Pages is not deployed
source backend/ci/runner_info.sh

if ! py backend/scripts/obs.py --alerts-only; then
  echo "::warning::ECCC alerts check had errors this run (see refusals below)"
fi

py backend/scripts/publish.py --alerts-only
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

bash backend/ci/save_data.sh "Alerts $start" || exit 1
[ $published -eq 0 ] && bash backend/ci/newest_alerts.sh

{ echo "## Fast alerts $start"; py backend/scripts/refusals.py --since "$start"; } >> "$summary"
[ $marine -eq 0 ] || exit 1
if [[ $published == 0 && "${1:-}" != --separate-push ]]; then
  py backend/scripts/push.py --save-data || echo "::warning::Warning push unavailable"
fi
exit $published
