"""Preflight Canadian and US government reference fields without reading forecasts."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

# Check the operator before requesting any observations. Include a northern staffed site.
STATIONS = {"1108446": "MSC", "7060400": "DND", "2400302": "DND", "1021830": "DND"}
SKY = {"Clear", "Mainly Clear", "Mostly Cloudy", "Cloudy"}


def counts(raw, station):
    rows = [f["properties"] for f in json.loads(raw)["features"]]
    if not rows or {r["CLIMATE_IDENTIFIER"] for r in rows} != {station}:
        raise ValueError("unexpected station or empty response")
    if any(r["LOCAL_YEAR"] != 2026 or r["LOCAL_MONTH"] != 7 for r in rows):
        raise ValueError("unexpected month")
    wx = Counter(r["WEATHER_ENG_DESC"] or "" for r in rows)
    return dict(rows=len(rows), wind=sum(r["WIND_SPEED"] is not None for r in rows),
                gauge=sum(r["PRECIP_AMOUNT"] is not None for r in rows),
                named_sky=sum(wx[w] for w in SKY),
                rain_reports=sum(n for w, n in wx.items() if "Rain" in w))


def main(cache, download):
    cache.mkdir(parents=True, exist_ok=True)
    result = {}
    for station, operator in STATIONS.items():
        meta = cache / f"{station}.json"
        if download and not meta.exists():
            url = f"https://api.weather.gc.ca/collections/climate-stations/items/{station}?f=json"
            with urlopen(url, timeout=30) as response:
                meta.write_bytes(response.read())
        p = json.loads(meta.read_bytes())["properties"]
        if p["CLIMATE_IDENTIFIER"] != station or p["ENG_STN_OPERATOR_ACRONYM"] != operator:
            raise ValueError("station/operator mismatch")
        # GeoMet climate-hourly (the bulk CSV page returned HTML instead of data on 10 Dec 2026).
        path = cache / f"{station}-202607.json"
        if download and not path.exists():
            params = urlencode({"f": "json", "CLIMATE_IDENTIFIER": station, "LOCAL_YEAR": 2026,
                                "LOCAL_MONTH": 7, "limit": 1000})
            url = "https://api.weather.gc.ca/collections/climate-hourly/items?" + params
            with urlopen(url, timeout=60) as response:
                raw = response.read()
            counts(raw, station)
            path.write_bytes(raw)
        result[station] = dict(name=p["STATION_NAME"], operator=operator, **counts(path.read_bytes(), station))
    return result


def lcd(cache, download):
    result = {}
    for station in ("USW00014739", "USW00014922"):
        path = cache / f"LCD_{station}_2026.csv"
        if download and not path.exists():
            url = "https://www.ncei.noaa.gov/oa/local-climatological-data/v2/access/2026/" + path.name
            with urlopen(url, timeout=60) as response:
                path.write_bytes(response.read())
        with path.open() as src:
            rows = [r for r in csv.DictReader(src) if r["DATE"].startswith("2026-07")
                    and r["REPORT_TYPE"] == "FM-15"]
        if not rows or {r["STATION"] for r in rows} != {station}:
            raise ValueError("unexpected station or missing routine reports")
        result[station] = {"routine_reports": len(rows), **{k: sum(bool(r[k]) for r in rows)
                           for k in ("HourlyWindSpeed", "HourlyPrecipitation", "HourlySkyConditions",
                                     "HourlyPresentWeatherType")}}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--download-government", action="store_true")
    args = parser.parse_args()
    result = main(args.cache, args.download_government)
    result.update(lcd(args.cache, args.download_government))
    print(json.dumps(result, indent=2))
