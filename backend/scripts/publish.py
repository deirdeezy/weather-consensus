"""Write the latest Consensus for each live place to public/<place>.json.

Run from the repo root, after refresh.py (and score.py at least once):
    uv run python backend/scripts/publish.py                 # all live places
    uv run python backend/scripts/publish.py --place kitimat
    uv run python backend/scripts/publish.py --now-only      # light run: "now" only

--now-only (the light "now only" run, .github/workflows/now.yml): rewrite the
file and the now log from saved pulls, after obs.py has refreshed the
stations. No model is pulled, and the consensus log and the issue ledger are
left alone.

File format: docs/JSON_SCHEMA.md. How: backend/wxc/publish.py.
Problems are logged to data/store/refusals.jsonl. Exit code 1 if a place
could not be published.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc.publish import publish  # noqa: E402

STORE = ROOT / "data" / "store"
OUT = ROOT / "public"
LIVE = {"stage1"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--place")
    ap.add_argument("--now-only", action="store_true", help="leave the consensus log and issue ledger alone")
    ap.add_argument("--hourly-wind-fit", type=Path, metavar="JSON",
                    help="experimental station wind correction for feels like")
    args = ap.parse_args()
    wind_fit = json.loads(args.hourly_wind_fit.read_text()) if args.hourly_wind_fit else None

    cfg = json.loads((ROOT / "config" / "sources.json").read_text())
    places = json.loads((ROOT / "config" / "places.json").read_text())["places"]
    places = ([p for p in places if p["id"] == args.place] if args.place
              else [p for p in places if p.get("status") in LIVE])
    if not places:
        sys.exit(f"unknown place: {args.place}")

    ok = True
    for place in places:
        print(f"{place['name']}:")
        try:
            doc = publish(place, cfg, STORE, OUT, backtest_dir=ROOT / "data" / "backtest",
                          now_only=args.now_only, hourly_wind_fit=wind_fit)
        except Exception as e:
            print(f"  not published: {e}")
            ok = False
            continue
        d1 = doc["days"][0]
        size = (OUT / f"{place['id']}.json").stat().st_size
        print(f"  issued {doc['issued_at']}, newest run {doc['newest_run_at']}, "
              f"stale {doc['stale']}, weights as of {doc['weights_as_of']}")
        print(f"  day 1 ({d1['date']}): high {d1['high']}, low {d1['low']}, "
              f"precip {d1['precip_mm']} mm ({d1['precip_chance']}%), "
              f"Certainty {d1['certainty']}% {d1['tier']}")
        n = doc.get("now") or {}
        b = n.get("blend")
        if b:
            print(f"  now: {n.get('temp')} deg C ({b['status']}, {b['station_count']} stations"
                  + (f"; {b['reason']}" if b.get("reason") else "")
                  + f"), station alone {(n.get('station_values') or {}).get('temp', n.get('temp'))}")
        print(f"  wrote public/{place['id']}.json ({size:,} bytes)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
