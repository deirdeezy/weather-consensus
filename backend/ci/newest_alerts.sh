#!/usr/bin/env bash
# Put the newest saved ECCC alerts into the place files in public/, after save_data.sh.
# alerts.yml runs beside the hourly, now and nightly jobs. Its warning can reach the data
# branch and Pages after this job read its city pages, and this job's upload replaces the
# whole site: without this step it would take that warning off Pages until the next run.
# Only the alerts block is rewritten; 0 weather requests. A failure keeps what was published.
set -uo pipefail
branch="${DATA_BRANCH:-data}"
uv run --no-sync python backend/scripts/sync_eccc_alerts.py --fetch --branch "$branch" \
  --from-ref "origin/$branch" --store "${DATA_DIR:-data/store}" &&
  uv run --no-sync python backend/scripts/publish.py --alerts-only ||
  echo "::warning::Could not bring the published alerts up to date before the upload"
