"""Pull every source that has posted a new run since our last pull.

Run from the repo root:
    uv run python backend/scripts/refresh.py              # all live places
    uv run python backend/scripts/refresh.py --dry-run    # only show what is new
    uv run python backend/scripts/refresh.py --place kitimat

Raw pulls go to data/store/<place>/<YYYY-MM-DD>/, failed tries to
data/store/refusals.jsonl. How new runs are found: backend/wxc/refresh.py.
Exit code 1 if any source could not be pulled.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import places as catalogue_places
from wxc import openmeteo as om  # noqa: E402
from wxc.refresh import refresh  # noqa: E402

STORE = ROOT / "data" / "store"
DEFAULT_MAX_SECONDS = 240.0  # cap total refresh wall time so a bad Open-Meteo run still publishes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--place", help="place id from config/places.json")
    ap.add_argument("--dry-run", action="store_true", help="check for new runs, pull nothing")
    ap.add_argument("--trim-shadow", action="store_true", help="omit visibility and cloud layers from shadow requests")
    ap.add_argument("--max-seconds", type=float, default=DEFAULT_MAX_SECONDS,
                    help="total wall-clock budget for Open-Meteo pulls across all places (0 to disable)")
    args = ap.parse_args()

    cfg = json.loads((ROOT / "config" / "sources.json").read_text())
    places = catalogue_places.selected(args.place)
    deadline = time.monotonic() + args.max_seconds if args.max_seconds and args.max_seconds > 0 else None

    failed = False
    for place in places:
        print(f"{place['name']}:")
        r = refresh(place, cfg, STORE, dry_run=args.dry_run, trim_shadow=args.trim_shadow, deadline=deadline)
        print(f"  checked {r['checked']}, new {len(r['new'])}: {', '.join(r['new']) or 'none'}")
        if not args.dry_run:
            print(f"  pulled {len(r['pulled'])}, failed {len(r['failed'])}"
                  + (f": {', '.join(r['failed'])}" if r["failed"] else ""))
            if r["unchanged"]:
                print(f"  same run as saved, not recorded: {', '.join(r['unchanged'])}")
            print(f"  extra hourly variables (shadow): saved {len(r['extra'])}, failed {len(r['extra_failed'])}"
                  + (f": {', '.join(r['extra_failed'])}" if r["extra_failed"] else ""))
        failed |= bool(r["failed"])
    print(om.usage_summary())
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
