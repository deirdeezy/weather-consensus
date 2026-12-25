"""Save every openly licensed BC weather station's readings, once a day (the mini).

    uv run python backend/scripts/bc_stations.py --out DIR            # daily
    uv run python backend/scripts/bc_stations.py --out DIR --history  # once: the year and past seasons

Networks (docs/research/BC_STATIONS.md). Files are kept exactly as sent, gzipped:
- eccc: ECCC climate-daily for British Columbia, last 14 days (late values are filled in later files)
- air:  BC Ministry of Environment air monitoring stations, hourly, the Province's rolling 30 days
- snow: BC automated snow weather stations, hourly, the season so far
Left out: NAV CANADA, and networks with no open licence (wildfire, highways, BC Hydro's own feed and others).

DIR/stations.json lists every station once seen, with its coordinates, for replay_archive.py. A station
is added when it appears and never removed. Never published, never read by the app.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import io
import json
import math
import os
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
USER_AGENT = "WeatherConsensus-research/1.0 (station archive)"
AIR = "https://www.env.gov.bc.ca/epd/bcairquality/aqo/csv/Hourly_Raw_Air_Data/Meteorological/"
AIR_STATIONS = "https://envistaweb.env.gov.bc.ca/aqo/csv/bc_air_monitoring_stations.csv"
AIR_YEAR = "ftp://ftp.env.gov.bc.ca/pub/outgoing/AIR/Hourly_Raw_Air_Data/Year_to_Date/"
SNOW = "https://www.env.gov.bc.ca/wsd/data_searches/snow/asws/data/"
SNOW_STATIONS = ("https://openmaps.gov.bc.ca/geo/pub/WHSE_WATER_MANAGEMENT.SSL_SNOW_ASWS_STNS_SP/ows?service=WFS"
                 "&version=2.0.0&request=GetFeature&typeNames=pub:WHSE_WATER_MANAGEMENT.SSL_SNOW_ASWS_STNS_SP"
                 "&outputFormat=json&srsName=EPSG:4326")
ECCC = "https://api.weather.gc.ca/collections/climate-daily/items?"
ECCC_STATIONS = "https://api.weather.gc.ca/collections/swob-stations/items?f=json&limit=2000"
DAILY = {**{f"air/{n}": (AIR + n, b"DATE_PST,") for n in ("TEMP.csv", "PRECIP.csv", "HUMIDITY.csv", "WSPD_SCLR.csv")},
         **{f"snow/{n}": (SNOW + n, b"DATE(UTC),") for n in ("TA.csv", "PC.csv", "SD.csv", "SW.csv")}}
HISTORY = {**{f"air/{n}": (AIR_YEAR + n, b"") for n in ("TEMP_MEAN.csv", "PRECIP.csv")},
           **{f"snow/{n}": (SNOW + n, b"") for n in ("TA_Archive.csv", "PC_Archive.csv", "SD_Archive.csv")}}


def fetch(url: str, tries: int = 3, sleep=time.sleep) -> bytes:
    """GET with the system's curl: it checks certificates against macOS's own list, which has
    the Province's 2026 issuer (the Python build's list does not)."""
    for k in range(tries):
        r = subprocess.run(["/usr/bin/curl", "--fail", "--silent", "--show-error", "--location", "--compressed",
                            "--proto", "=https,ftp", "--max-time", "900", "--user-agent", USER_AGENT, url],
                           capture_output=True)
        if r.returncode == 0:
            return r.stdout
        if k < tries - 1:
            sleep(20 * (k + 1))
    raise OSError(r.stderr.decode(errors="replace").strip())


def save(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    tmp.write_bytes(payload)
    os.replace(tmp, path)


def eccc_url(day: dt.date) -> str:
    return ECCC + urllib.parse.urlencode({
        "f": "json", "PROVINCE_CODE": "BC", "limit": 10000, "datetime": f"{day}/{day}"})


def check_csv(body: bytes, start: bytes) -> None:
    if not body.lstrip(b"\xef\xbb\xbf").startswith(start) or body.count(b"\n") < 2:
        raise ValueError("not the expected table")


def eccc_daily(today: dt.date, get) -> bytes:
    """The last 14 days, one request a day: numberMatched is wrong on later pages (19 Dec 2026)."""
    rows = []
    for back in range(14, 0, -1):
        rows += check_json(get(eccc_url(today - dt.timedelta(days=back))))["features"]
    return json.dumps({"type": "FeatureCollection", "features": rows}, separators=(",", ":")).encode()


def check_json(body: bytes) -> dict:
    d = json.loads(body)
    n = len(d["features"])
    if not n or d.get("numberMatched", n) > n:
        raise ValueError(f"incomplete answer: {n} of {d.get('numberMatched')}")
    return d


def _row(network, key, name, lat, lon, elevation):
    lat, lon = float(lat), float(lon)
    if not (48 <= lat <= 60.1 and -140 <= lon <= -113.9):
        raise ValueError("outside BC")
    try:
        elevation = float(elevation)
        elevation = elevation if math.isfinite(elevation) else None
    except (TypeError, ValueError):
        elevation = None
    return {"id": f"{network}-{key}", "network": network, "name": name, "lat": lat, "lon": lon,
            "elevation_m": elevation}


def station_rows(eccc: dict, air_temp: bytes, air_list: bytes, snow_temp: bytes, snow_list: bytes):
    """Stations that report air temperature, by network. Bad coordinates are skipped and counted."""
    raw = []
    for f in eccc["features"]:
        p, xy = f["properties"], (f.get("geometry") or {}).get("coordinates") or [None] * 3
        if p.get("data_provider") == "MSC" and p.get("province_territory") == "British Columbia":
            raw.append(("eccc", p.get("msc_id"), p.get("name"), xy[1], xy[0], xy[2] if len(xy) > 2 else None))
    heights = {r["EMS_ID"]: r.get("HEIGHT(m)") for r in csv.DictReader(io.StringIO(air_list.decode("utf-8-sig")))}
    for r in csv.DictReader(io.StringIO(air_temp.decode("utf-8-sig"))):
        raw.append(("air", r["EMS_ID"], r["STATION_NAME"], r["LATITUDE"], r["LONGITUDE"], heights.get(r["EMS_ID"])))
    reporting = {h.split()[0] for h in next(csv.reader(io.StringIO(snow_temp.decode("utf-8-sig"))))[1:] if h.strip()}
    for f in json.loads(snow_list)["features"]:
        p = f["properties"]
        if p["LOCATION_ID"] in reporting:
            raw.append(("snow", p["LOCATION_ID"], p["LOCATION_NAME"], p["LATITUDE"], p["LONGITUDE"], p["ELEVATION"]))
    rows, bad = {}, set()
    for r in raw:
        try:
            if not r[1]:
                raise ValueError("no id")
            row = _row(*r)
            rows.setdefault(row["id"], row)
        except (TypeError, ValueError):
            bad.add(r[:2])
    return rows, len(bad)


def run(out: Path, today: dt.date, get=fetch, history: bool = False, log=print) -> int:
    failed, bodies = [], {}
    if history:
        for name, (url, _) in HISTORY.items():
            path = out / "history" / f"{name}.gz"
            if path.exists():
                continue
            try:
                body = get(url)
                check_csv(body, b"")
                save(path, gzip.compress(body, mtime=0))
            except Exception as e:
                failed.append(f"history/{name}: {e}")
    for name, (url, start) in DAILY.items():
        try:
            bodies[name] = get(url)
            check_csv(bodies[name], start)
            save(out / "daily" / str(today) / f"{name}.gz", gzip.compress(bodies[name], mtime=0))
        except Exception as e:
            bodies.pop(name, None)
            failed.append(f"{name}: {e}")
    try:
        body = eccc_daily(today, get)
        save(out / "daily" / str(today) / "eccc/climate-daily.json.gz", gzip.compress(body, mtime=0))
    except Exception as e:
        failed.append(f"eccc: {e}")
    path = out / "stations.json"
    known = {s["id"]: s for s in json.loads(path.read_text())["stations"]} if path.exists() else {}
    try:
        rows, bad = station_rows(check_json(get(ECCC_STATIONS)), bodies["air/TEMP.csv"], get(AIR_STATIONS),
                                 bodies["snow/TA.csv"], get(SNOW_STATIONS))
        new = {k: v for k, v in rows.items() if k not in known}
        known |= new
        save(path, json.dumps({"version": 1, "stations": [known[k] for k in sorted(known)]}, indent=1).encode())
        log(f"{today} stations: {len(known)} ({len(new)} new, {bad} skipped) " + ", ".join(
            f"{n} {sum(s['network'] == n for s in known.values())}" for n in ("eccc", "air", "snow")))
    except Exception as e:
        failed.append(f"stations: {e!r}")
    log(f"{today} files saved: {len(bodies)} of {len(DAILY)} tables; failed: {'; '.join(failed) or 'none'}")
    return 1 if failed else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--history", action="store_true")
    args = ap.parse_args(argv)
    return run(args.out, dt.datetime.now(dt.timezone.utc).date(), history=args.history)


if __name__ == "__main__":
    sys.exit(main())
