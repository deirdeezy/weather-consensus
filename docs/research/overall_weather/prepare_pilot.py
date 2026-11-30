"""Repack local forecasts, or explicitly download only serial ECCC GeoMet point values."""
import argparse
import csv
from datetime import timedelta
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys
from urllib import parse, request

from design import HERE, ROOT, PILOT_DAYS, PILOT_HISTORY, PILOT_MODELS, PILOT_POINT

LAT, LON, HEIGHT = PILOT_POINT
LAYER = "RDPA.24F_PR"
FORECAST = HERE / "pilot_hours.csv"
ANALYSIS = HERE / "pilot_rdpa.csv"


def pack(cache):
    sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "docs/research/goes_cloud")]
    from seasonal_model_cloud import validate_hours
    from wxc.openmeteo import single_run_url
    cfg = json.loads((ROOT / "config/sources.json").read_text())
    buf = io.StringIO(newline="")
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(["target", "model", "time", "precip_mm", "snow_cm", "cloud_pct"])
    manifest = []
    for target in PILOT_DAYS:
        folder = target + timedelta(days=1)
        for model in PILOT_MODELS:
            path = cache / str(folder) / f"terrace-{model}.json"
            raw = path.read_bytes()
            item = json.loads(raw)
            url = single_run_url(LAT, LON, HEIGHT, cfg["docs_ids"].get(model, model),
                                 f"{target}T00:00", forecast_days=2,
                                 variables=("cloud_cover", "precipitation", "snowfall", "weather_code"))
            if parse.urlsplit(url) != parse.urlsplit(item["url"]):
                raise ValueError(f"unexpected point, issue or query: {path.name}")
            hours = validate_hours(item, folder)
            for i in range(6, 30):
                out.writerow([target, model, hours["time"][i], hours["precipitation"][i],
                              hours["snowfall"][i], hours["cloud_cover"][i]])
            manifest.append(f"{hashlib.sha256(raw).hexdigest()}  {folder}/{path.name}")
    FORECAST.write_text(buf.getvalue())
    (HERE / "pilot_sha256.txt").write_text("\n".join(manifest) + "\n")


def rdpa(cache):
    cache.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO(newline="")
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(["start_date", "end_utc", "grid_lon", "grid_lat", "precip_mm"])
    for year in (*PILOT_HISTORY, PILOT_DAYS[0].year):
        for target in PILOT_DAYS:
            day = target.replace(year=year)
            end = f"{day + timedelta(days=1)}T06:00:00Z"
            params = dict(service="WMS", version="1.3.0", request="GetFeatureInfo", layers=LAYER,
                          query_layers=LAYER, crs="EPSG:4326",
                          bbox=f"{LAT-.01},{LON-.01},{LAT+.01},{LON+.01}", width=3, height=3,
                          i=1, j=1, info_format="text/plain", time=end, styles="", format="image/png")
            path = cache / f"terrace-{day}.txt"
            if path.exists():
                raw = path.read_bytes()
            else:
                url = "https://geo.weather.gc.ca/geomet?" + parse.urlencode(params)
                with request.urlopen(url, timeout=45) as reply:
                    raw = reply.read()
            values = dict(re.findall(r"^\s*(x|y|value_0) = '([^']+)'", raw.decode(), re.M))
            lon, lat, amount = (float(values[k]) for k in ("x", "y", "value_0"))
            if not (abs(lon-LON) < .2 and abs(lat-LAT) < .1 and math.isfinite(amount) and amount >= 0):
                raise ValueError(f"invalid grid point or amount for {day}")
            if not path.exists():
                path.write_bytes(raw)
            out.writerow([day, end, lon, lat, amount])
    ANALYSIS.write_text(buf.getvalue())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("pack-local", "download-eccc"))
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    (pack if args.action == "pack-local" else rdpa)(args.cache)
