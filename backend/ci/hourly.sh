#!/usr/bin/env bash
# Hourly job body (.github/workflows/refresh.yml). Run from the repo root with
# the data branch checked out at data/store.
# 1. refresh.py: pull the sources that posted a new run (refusals logged).
# 2. obs.py: latest station observation for places with an approved station,
#    the station's hourly records saved to data/store/<place>/swob/ (shadow only),
#    and the Province's air station file (nearby stations, data/store/<place>/bc_air/).
# 3. publish.py: write public/<place>.json (stale flag after 6 h without a pull;
#    "now" blended from the stations, backend/wxc/nowblend.py).
# 4. publish_marine.py: Douglas Channel marine file (public/marine/, docs/marine/README.md),
#    its source state saved in data/store/marine. Fetches ECCC and buoy each hour and
#    a model only when Open-Meteo posts a new run. A failure is a warning only.
# 5. Save data/store to the data branch.
# A source (or station) that could not be read is a warning, not a failure: the run still
# publishes and saves. The job fails only if publishing or saving fails.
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
source backend/ci/runner_info.sh  # cloud and region, also added to refusal lines

if ! py backend/scripts/refresh.py; then
  echo "::warning::Some sources were not pulled this hour (see refusals below)"
fi

if ! obs; then
  echo "::warning::No new station observation this hour (see refusals below)"
fi

py backend/scripts/publish.py
published=$?

if ! py backend/scripts/publish_marine.py --state-dir data/store/marine; then
  echo "::warning::Marine file not published this hour (the land forecast is unaffected)"
  # Keep the last good file on the site; this upload replaces the whole site.
  if ! py backend/scripts/publish_marine.py --state-dir data/store/marine --restore; then
    echo "::error::Marine file could not be restored; site not deployed so the last good site stays live"
    marine=1
  fi
fi

if [ -f data/store/stations/bc.json ]; then
  mkdir -p public/stations
  cp data/store/stations/bc.json public/stations/bc.json
fi

if [ -d web ]; then
  mkdir -p public/app
  cp -R web/. public/app/
fi

bash backend/ci/save_data.sh "Refresh $start" || exit 1
[ $published -eq 0 ] && bash backend/ci/newest_alerts.sh

{ echo "## Hourly refresh $start"; py backend/scripts/refusals.py --since "$start"; } >> "$summary"
[ $marine -eq 0 ] || exit 1
if [[ $published == 0 && "${1:-}" != --separate-push ]]; then
  py backend/scripts/push.py --save-data || echo "::warning::Warning push unavailable"
fi
exit $published
