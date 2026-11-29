"""Fetch the latest station observation for each live place with an approved
station (config/places.json `obs_station`) and save data/store/<place>/now.json.

Run from the repo root, before publish.py:
    uv run python backend/scripts/obs.py
    uv run python backend/scripts/obs.py --place kitimat

How and why: backend/wxc/obs.py. Failed tries go to data/store/refusals.jsonl.
Exit code 1 if an approved station could not be read (the last block stays).

Also saves the station's hourly records to data/store/<place>/swob/ (shadow
only, never published; backend/wxc/swob_archive.py). A refused archive
request is logged and does not change the exit code: it is filled in on a
later run.

Also fetches the Province's current-hour air station file once and saves the
approved nearby stations' rows to data/store/<place>/bc_air/ (owner decision
28 Nov 2026; backend/wxc/bcair.py), for the blended "now" (publish.py). A
refused file is logged and does not change the exit code: "now" then falls
back to the station alone.

Also fetches Environment Canada's public city forecast for places with
`eccc_city_forecast` (backend/wxc/citypage.py; one directory listing a run,
the file only when it changed) and saves data/store/<place>/eccc_forecast.json
for the "fog" block. A refused fetch is logged and does not change the exit
code: the saved forecast stays until it is MAX_AGE_H old, then the place
file shows no fog block.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import bcair, citypage  # noqa: E402
from wxc.obs import fetch_now  # noqa: E402
from wxc.swob_archive import archive  # noqa: E402

STORE = ROOT / "data" / "store"
LIVE = {"stage1"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--place")
    args = ap.parse_args()
    places = json.loads((ROOT / "config" / "places.json").read_text())["places"]
    places = ([p for p in places if p["id"] == args.place] if args.place
              else [p for p in places if p.get("status") in LIVE])
    if not places:
        sys.exit(f"unknown place: {args.place}")

    ok = True
    for place in places:
        if place.get("eccc_city_forecast"):
            c = citypage.fetch(place, STORE)
            print(f"{place['name']}: ECCC city forecast: "
                  + (f"{c['file']} ({'new' if c['new'] else 'unchanged'}), issued {c['issued_at']}"
                     if c else "not received (logged)"))
        st = place.get("obs_station")
        if not st:
            print(f"{place['name']}: no approved station, no observations")
            continue
        b = fetch_now(place, STORE)
        a = archive(place, STORE)
        if place.get("nearby_stations"):
            n = bcair.fetch(place, STORE)
            print(f"{place['name']}: nearby stations (Province file): "
                  + (f"{n['rows']} rows, newest {n['newest']}, added {n['added']}, changed {n['changed']}"
                     + (f", missing {', '.join(n['missing'])}" if n["missing"] else "")
                     if n else "not received (logged); now falls back to the station alone"))
        print(f"{place['name']}: hourly record archive (shadow): "
              + (f"asked from {a['asked_from']}, received {a['received']}, "
                 f"added {a['added']}, changed {a['changed']}" if a else "request refused (logged)"))
        if b is None:
            print(f"{place['name']}: {st['name']}: nothing new saved")
            ok = False
            continue
        print(f"{place['name']}: {st['name']} ({b['station']['distance_km']} km), "
              f"observed {b['observed_at']} ({b['values_from']['temp']} record): "
              f"{b['temp']} deg C, wind {b['wind_kmh']} km/h ({b['values_from']['wind']}), "
              f"so far high {b['high_so_far']} low {b['low_so_far']} "
              f"precip {b['precip_so_far_mm']} mm ({b['so_far_hours']} h)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
