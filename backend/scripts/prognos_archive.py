"""Save Environment Canada's own station-corrected forecasts (PROGNOS), twice a day (the mini).

    uv run python backend/scripts/prognos_archive.py --out DIR

ECCC corrects its RDPS, GDPS and HRDPS models at each station with years of that station's readings.
No free archive of them exists and the query service keeps about six days, so they are saved here to be
scored against the same stations later. Shadow only: never published, never read by the app.

Source: https://eccc-msc.github.io/open-data/msc-data/nwp_rdps/readme_rdps-statpostproc-datamart_en/
Licence: https://eccc-msc.github.io/open-data/licence/readme_en/ (commercial use allowed, with credit).
Uses the query service (api.weather.gc.ca) and asks one page at a time, a second apart.

DIR/<system>/<YYYYMMDDHH>.csv.gz: var,lead_h,network,station,value (deg C, km/h), one file per run, written
only when every row arrived. DIR/stations.json: each station's coordinates.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import io
import json
import re
import sys
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bc_stations import fetch, save  # noqa: E402

API = "https://api.weather.gc.ca/collections/prognos-{}-realtime/items?"
WANT = {"rdps": ("AirTemp", "DewPoint", "WindSpeed"), "gdps": ("AirTemp",), "hrdps": ("AirTemp",)}
HOURS = (0, 12)       # runs saved each day
SETTLE_H = 9          # a run's rows keep arriving for some hours after it starts
KEPT_DAYS = 6         # how long the service keeps a run
PAGE = 10000
LEAD = re.compile(r"PT(\d+)H")


def wanted_runs(now: dt.datetime) -> list[dt.datetime]:
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    runs = [day - dt.timedelta(days=d) + dt.timedelta(hours=h) for d in range(KEPT_DAYS + 1) for h in HOURS]
    return sorted(r for r in runs if r <= now - dt.timedelta(hours=SETTLE_H))


def value_in(p: dict) -> float:
    v, unit = float(p["forecast_value"]), p["unit"]
    if unit == "K":
        return round(v - 273.15, 1)
    if unit in ("C", "°C", "km/h"):
        return round(v, 1)
    raise ValueError(f"unknown unit {unit!r}")


def pull(system: str, var: str, run: dt.datetime, get, pause) -> list[dict]:
    """Every row of one run and value. Raises unless the service's own count is reached, each row once."""
    seen, offset, matched = {}, 0, None
    while matched is None or offset < matched:
        q = {"f": "json", "limit": PAGE, "offset": offset, "variable": var,
             "reference_datetime": run.strftime("%Y-%m-%dT%H:00:00Z")}
        d = json.loads(get(API.format(system) + urllib.parse.urlencode(q)))
        if matched is None:
            matched = d["numberMatched"]
        if not d["features"]:
            break
        seen |= {f["id"]: f for f in d["features"]}
        offset += len(d["features"])
        pause(1)
    if len(seen) != matched:
        raise ValueError(f"{var}: {len(seen)} of {matched} rows")
    return list(seen.values())


def table(rows: list[dict], places: dict) -> bytes:
    out = []
    for f in rows:
        p = f["properties"]
        key = f"{p['station_network']}:{p['ade_id']}"
        if key not in places:
            places[key] = [round(x, 4) for x in f["geometry"]["coordinates"]]
        out.append((p["variable"], int(LEAD.fullmatch(p["forecast_leadtime"])[1]), p["station_network"],
                    p["ade_id"], value_in(p)))
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(("var", "lead_h", "network", "station", "value"))
    w.writerows(sorted(out))
    return s.getvalue().encode()


def run(out: Path, now: dt.datetime, get=fetch, pause=time.sleep, log=print) -> int:
    path = out / "stations.json"
    places = json.loads(path.read_text()) if path.exists() else {}
    saved, failed = 0, []
    for r in wanted_runs(now):
        for system, names in WANT.items():
            f = out / system / f"{r:%Y%m%d%H}.csv.gz"
            if f.exists():
                continue
            try:
                rows = [x for v in names for x in pull(system, v, r, get, pause)]
                if not rows:
                    continue                          # already gone from the service, or never made
                body = table(rows, places)
                save(path, json.dumps(places, sort_keys=True).encode())
                save(f, gzip.compress(body, mtime=0))
                saved += 1
            except Exception as e:
                failed.append(f"{system} {r:%Y%m%d%H}: {e}")
    log(f"{now:%Y-%m-%d %H:%M} PROGNOS: {saved} runs saved, {len(places)} stations known; "
        f"failed: {'; '.join(failed) or 'none'}")
    return 1 if failed else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    return run(ap.parse_args(argv).out, dt.datetime.now(dt.timezone.utc))


if __name__ == "__main__":
    sys.exit(main())
