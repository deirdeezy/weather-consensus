"""Cache two complete local standard years of NOAA observations per airport."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
import time
import urllib.request

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import noaa


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    tmp.replace(path)


def download(url):
    # One connection at a time, including after failures. Stop on refusal.
    time.sleep(2)
    request = urllib.request.Request(url, headers={"User-Agent": noaa.USER_AGENT})
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
        size = response.headers.get("Content-Length")
        if size and len(data) != int(size):
            raise ValueError(f"short response: {url}")
        return data


def cached(folder, url, parse):
    path = folder / url.rsplit("/", 1)[1]
    stamp = path.with_name(path.name + ".sha256")
    if path.exists() and stamp.exists():
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest().encode() == stamp.read_bytes():
            frame = parse(data)
            if not frame.dropna(how="all").empty:
                return frame
    print(url, flush=True)
    data = download(url)
    frame = parse(data)
    if frame.dropna(how="all").empty:
        raise ValueError(f"no usable observations: {url}")
    atomic(path, data)
    atomic(stamp, hashlib.sha256(data).hexdigest().encode())
    return frame


def history(folder, station, first):
    sid = station["ghcn_id"]
    start = pd.Timestamp(year=first, month=1, day=1, tz="UTC")
    stop = start + pd.DateOffset(years=2)
    shift = pd.Timedelta(hours=station["standard_offset_h"])
    raw = folder / "raw"
    daily = cached(raw, noaa.daily_file(sid),
                   lambda data: noaa.read_daily(data, sid, start.date(),
                                                (stop - pd.Timedelta(days=1)).date()))
    hours = []
    for year in range((start - shift).year, (stop - shift - pd.Timedelta(hours=1)).year + 1):
        hours.append(cached(raw, noaa.hourly_file(sid, year),
                            lambda data, y=year: noaa.read_hourly(data, sid, y)))
    hourly = pd.concat(hours)
    hourly = hourly[(hourly.index >= start - shift) & (hourly.index < stop - shift)]
    # Preserve report minutes and expose missing hours without shifting later reports.
    grid = pd.date_range(start - shift, stop - shift, freq="h", inclusive="left", name="hour_utc")
    hourly = hourly.reset_index().set_index(hourly.index.floor("h")).reindex(grid)
    target = folder / f"{first}-{first + 1}" / station["icao"]
    atomic(target / "daily.csv", daily.to_csv().encode())
    atomic(target / "hourly.csv", hourly.to_csv().encode())
    print(station["icao"], "missing", daily.isna().sum().to_dict(),
          "hourly", hourly.temp.isna().sum(), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    stations = {s["icao"]: s for s in json.loads((ROOT / "config/us_stations.json").read_text())}
    west = min(s["standard_offset_h"] for s in stations.values())
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=west)))
    parser.add_argument("--first-year", type=int, default=now.year - 2)
    parser.add_argument("--station", choices=stations, action="append")
    args = parser.parse_args()
    bad = []
    for key in args.station or stations:
        try:
            history(args.folder, stations[key], args.first_year)
        except ValueError as e:      # this airport's file; a refusal or a lost connection still stops the run
            bad.append(key)
            print(key, "skipped:", e, flush=True)
    if bad:
        sys.exit("skipped: " + ", ".join(bad))


if __name__ == "__main__":
    main()
