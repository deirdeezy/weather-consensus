"""Fetch the latest station observation for each live place with an approved
station (config/places.json `obs_station`) and save data/store/<place>/now.json.

Run from the repo root, before publish.py:
    uv run python backend/scripts/obs.py
    uv run python backend/scripts/obs.py --place kitimat

How and why: backend/wxc/obs.py. Failed tries go to data/store/refusals.jsonl.
Exit code 1 if an approved station could not be read (the last block stays).

Also saves the station's hourly records to data/store/<place>/swob/ (shadow
only, never published; backend/wxc/swob_archive.py) and its minute
precipitation records (last 75 minutes, UTC day files, past days gzipped;
backend/wxc/swob_minutes.py). Refused archive requests are logged and do not
change the exit code.

Also fetches the Province's current-hour air station file once and saves the
approved nearby stations' rows to data/store/<place>/bc_air/ (owner decision
28 Nov 2026; backend/wxc/bcair.py), for the blended "now" (publish.py). A
refused file is logged and does not change the exit code: "now" then falls
back to the station alone.

After the city pages (also with --alerts-only), reads MSC GeoMet
weather-alerts once for every place in shadow and appends differences to
data/store/<place>/alerts_shadow.jsonl (backend/wxc/geomet_alerts.py). Never
published, never changes the exit code. With --alerts-only, a city page older
than an alert GeoMet already lists is read again (recheck).

Also fetches Environment Canada's public city forecast for places with
`eccc_city_forecast` (backend/wxc/citypage.py; one directory listing a run
shared by every place, each site's file only when it changed; every place
before the first station read) and saves
data/store/<place>/eccc_forecast.json and eccc_checked.json for the "fog"
and "alerts" blocks, and appends each new forecast issue to
data/store/eccc_forecast_log/<site>/ (shadow only). Runs in the hourly job and
in the light "now only" job at minute 55, so alerts are checked twice an hour.
A refused fetch is logged and does not change the exit code: the saved
forecast stays until it is MAX_AGE_H old, then the place file shows no fog
block, and the alerts block says the last check is old.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import places as catalogue_places
from wxc import bcair, citypage, geomet_alerts, noaa_obs, swob_minutes  # noqa: E402
from wxc.obs import fetch_now  # noqa: E402
from wxc.swob_archive import archive  # noqa: E402

STORE = ROOT / "data" / "store"
RECHECK_WAIT_S = 30     # --alerts-only: pause before reading a city page again that GeoMet is ahead of
RECHECK_UNTIL_S = 100   # no new read after this many seconds of the run (alerts.yml stops at 5 minutes)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--place")
    ap.add_argument("--alerts-only", action="store_true",
                    help="fetch ECCC city pages only (skip SWOB, archive and BC air)")
    args = ap.parse_args()
    places = catalogue_places.selected(args.place)

    ok = True
    started = time.monotonic()
    city_pages = citypage.RunCache()
    minutes_spent = 0.0
    # Every place's alerts before any station: now.sh and hourly.sh stop this script after OBS_LIMIT_S, and on
    # 20 Dec 2026 slow station reads left the last places unchecked for up to 9 hours.
    for place in places:
        if place.get("eccc_city_forecast"):
            c = citypage.fetch(place, STORE, cache=city_pages)
            print(f"{place['name']}: ECCC city forecast: "
                  + (f"{c['file']} ({'new' if c['new'] else 'unchanged'}), issued {c['issued_at']}"
                     + (", new issue logged" if c.get("logged") else "")
                     if c else "not received (logged)"))
    for place in places if not args.alerts_only else ():
        if place.get("noaa_station"):
            b = noaa_obs.fetch_now(place, STORE)
            print(f"{place['name']}: {place['noaa_station']['name']} (NOAA): "
                  + (f"observed {b['observed_at']}: {b['temp']} deg C, wind {b['wind_kmh']} km/h" if b
                     else "nothing new saved (logged)"))
            ok = ok and b is not None
            continue
        st = place.get("obs_station")
        if not st:
            print(f"{place['name']}: no approved station, no observations")
            continue
        b = fetch_now(place, STORE)
        a = archive(place, STORE)
        t_min = time.monotonic()
        m = swob_minutes.archive(
            place, STORE, deadline=t_min + max(0.0, swob_minutes.BUDGET_S - minutes_spent)
        )
        minutes_spent += time.monotonic() - t_min
        if place.get("nearby_stations"):
            n = bcair.fetch(place, STORE)
            print(f"{place['name']}: nearby stations (Province file): "
                  + (f"{n['rows']} rows, newest {n['newest']}, added {n['added']}, changed {n['changed']}"
                     + (f", missing {', '.join(n['missing'])}" if n["missing"] else "")
                     if n else "not received (logged); now falls back to the station alone"))
        print(f"{place['name']}: hourly record archive (shadow): "
              + (f"asked from {a['asked_from']}, received {a['received']}, "
                 f"added {a['added']}, changed {a['changed']}" if a else "request refused (logged)"))
        print(f"{place['name']}: minute record archive (shadow): "
              + (f"skipped ({m['reason']})" if m and m.get("skipped")
                 else f"asked from {m['asked_from']}, received {m['received']}, "
                      f"added {m['added']}, changed {m['changed']}" if m
                 else "request refused (logged)"))
        if b is None:
            print(f"{place['name']}: {st['name']}: nothing new saved")
            ok = False
            continue
        print(f"{place['name']}: {st['name']} ({b['station']['distance_km']} km), "
              f"observed {b['observed_at']} ({b['values_from']['temp']} record): "
              f"{b['temp']} deg C, wind {b['wind_kmh']} km/h ({b['values_from']['wind']}), "
              f"so far high {b['high_so_far']} low {b['low_so_far']} "
              f"precip {b['precip_so_far_mm']} mm ({b['so_far_hours']} h)")
    if city_pages.requests:
        print(f"ECCC city page: {city_pages.requests} requests this run (listings and files, retries not counted)")
    alerts_shadow(places)
    if args.alerts_only:
        recheck(places, started)
    return 0 if ok else 1


def recheck(places, started) -> None:
    """The fast job starts on GeoMet's change, sometimes before the Datamart lists the new city page
    (23 Dec 2026: one of two places missed the wind warning until the next run, 45 minutes later).
    Read those places again, one try a request, until the page has caught up or RECHECK_UNTIL_S."""
    def behind(place):
        return geomet_alerts.ahead_of_city_page(citypage.load_alerts(STORE, place, int(time.time())),
                                                geomet_alerts.load_latest(STORE, place))
    todo = [p for p in places if p.get("eccc_city_forecast") and behind(p)]
    while todo and time.monotonic() - started + RECHECK_WAIT_S <= RECHECK_UNTIL_S:
        print(f"GeoMet has a newer alert than the city page, reading again: {', '.join(p['name'] for p in todo)}")
        time.sleep(RECHECK_WAIT_S)
        again = citypage.RunCache()
        for place in todo:
            citypage.fetch(place, STORE, get=lambda url: citypage.get_bytes(url, tries=1), cache=again)
        todo = [p for p in todo if behind(p)]


def alerts_shadow(places) -> None:
    """GeoMet weather-alerts beside the city pages (shadow only, to-do #54;
    backend/wxc/geomet_alerts.py). Nothing here can fail the job."""
    try:
        s = geomet_alerts.shadow_run(places, STORE)
        if s["places"]:
            print(f"GeoMet alerts (shadow): {'checked' if s['ok'] else 'not checked: ' + str(s['problem'])}, "
                  f"{s['lines']} shadow line(s) for {s['places']} place(s)"
                  + (f", failed: {'; '.join(s['failed'])}" if s["failed"] else ""))
    except Exception as e:
        print(f"GeoMet alerts (shadow): skipped ({e})")


if __name__ == "__main__":
    sys.exit(main())
