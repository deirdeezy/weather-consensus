"""Sample GOES-18 full-disk cloud-cover layers into a resumable, point-only cache."""

import argparse
import datetime as dt
import io
import json
import math
import os
import re
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = "https://noaa-goes18.s3.amazonaws.com"
PRODUCT = "ABI-L2-CCLF"
START = dt.date(2023, 5, 17)
PLACES = ("kitimat", "terrace")


def season(when):
    return ("DJF", "MAM", "JJA", "SON")[(when.month % 12) // 3]


def schedule(start, end, every_day=False):
    if start < START or end < start:
        raise ValueError("Use dates in archive order, from 2023-05-17.")
    for offset in range((end - start).days + 1):
        day = start + dt.timedelta(days=offset)
        if every_day or day.day == 18 or (season(day) == "JJA" and day.day in (4, 11, 25)):
            for hour in range(0, 24, 3):
                yield dt.datetime.combine(day, dt.time(hour), dt.UTC)


def scan_angles(lat, lon, attrs):
    """Geodetic point to ABI fixed-grid radians (GOES sweep about x)."""
    axis = attrs["sweep_angle_axis"]
    if np.asarray(axis).item() not in (b"x", "x", b"X", "X"):
        raise ValueError("Unexpected sweep axis")
    a = float(np.asarray(attrs["semi_major_axis"]).item())
    b = float(np.asarray(attrs["semi_minor_axis"]).item())
    h = a + float(np.asarray(attrs["perspective_point_height"]).item())
    origin = float(np.asarray(attrs["longitude_of_projection_origin"]).item())
    phi = math.radians(lat)
    delta = math.radians(lon - origin)
    e2 = 1 - (b / a) ** 2
    n = a / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    x = n * math.cos(phi) * math.cos(delta)
    y = n * math.cos(phi) * math.sin(delta)
    z = n * (1 - e2) * math.sin(phi)
    if x * (h - x) <= y * y + (a / b * z) ** 2:
        raise ValueError("Point is outside the visible Earth disk")
    return math.asin(y / math.hypot(h - x, y, z)), math.atan2(z, h - x)


def unpack(var, raw):
    value = np.asarray(raw, dtype=float)
    scale = np.asarray(var.attrs.get("scale_factor", 1)).item()
    offset = np.asarray(var.attrs.get("add_offset", 0)).item()
    return value * scale + offset


def pixel_index(var, angle):
    axis = unpack(var, var[:])
    if angle < axis.min() or angle > axis.max():
        raise ValueError("Point is outside the product grid")
    return int(np.abs(axis - angle).argmin())


def cloud_percent(var, raw):
    if raw == np.asarray(var.attrs["_FillValue"]).item():
        return None
    lo, hi = var.attrs["valid_range"]
    if not lo <= raw <= hi:
        return None
    value = float(unpack(var, raw))
    # Early products store whole percentages. New packed fractions use 0 to 1.
    maximum = float(unpack(var, hi))
    if 0.99 <= maximum <= 1.01:
        value *= 100
    elif not 99 <= maximum <= 101:
        raise ValueError("Unknown TCF scaling")
    return round(min(100.0, max(0.0, value)), 4)


def pixels(payload, places):
    import h5py  # Optional research dependency.

    with h5py.File(io.BytesIO(payload), "r") as file:
        result = {}
        for place in places:
            x, y = scan_angles(place["lat"], place["lon"], file["goes_imager_projection"].attrs)
            col, row = pixel_index(file["x"], x), pixel_index(file["y"], y)
            q = int(file["DQF"][row, col])
            cloud = cloud_percent(file["TCF"], file["TCF"][row, col]) if q == 0 else None
            result[place["id"]] = dict(x=col, y=row, dqf=q, cloud_pct=cloud)
        return result


def fetch(url):
    with urllib.request.urlopen(url, timeout=35) as response:
        return response.read()


def fetch_scan(hour, places):
    prefix = f"{PRODUCT}/{hour:%Y/%j/%H}/"
    query = urllib.parse.urlencode({"list-type": "2", "prefix": prefix})
    listing = ET.fromstring(fetch(f"{ARCHIVE}/?{query}"))
    if listing.findtext("{*}IsTruncated") == "true":
        raise ValueError("Incomplete hourly product listing")
    keys = []
    for element in listing.findall(".//{*}Key"):
        key = element.text or ""
        stamp = re.search(r"_G18_s(\d{14})_", key)
        if key.startswith(prefix + "OR_" + PRODUCT + "-") and stamp and key.endswith(".nc"):
            if stamp[1].startswith(hour.strftime("%Y%j%H")):
                keys.append((stamp[1], key))
    if not keys:
        return None
    first_scan = min(stamp for stamp, key in keys)
    key = max(key for stamp, key in keys if stamp == first_scan)
    return {"hour": hour.isoformat(), "key": key, "pixels": pixels(fetch(f"{ARCHIVE}/{key}"), places)}


def save_scan(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as tmp:
        json.dump(record, tmp, sort_keys=True, allow_nan=False)
        tmp.write("\n")
    os.replace(tmp.name, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "fetch"))
    parser.add_argument("--start", type=dt.date.fromisoformat, default=START)
    parser.add_argument("--end", type=dt.date.fromisoformat, required=True)
    parser.add_argument("--every-day", action="store_true", help="All dates within the requested interval")
    parser.add_argument("--cache", type=Path, default=ROOT / "data/cache/goes")
    args = parser.parse_args()
    hours = list(schedule(args.start, args.end, args.every_day))
    places = [p for p in json.loads((ROOT / "config/places.json").read_text())["places"]
              if p["id"] in PLACES]
    counts = Counter(season(h) for h in hours)
    print(json.dumps({"hours_requested": len(hours), "by_season": counts, "places": list(PLACES)}))
    if args.mode == "fetch":
        gaps = 0
        for hour in hours:
            path = args.cache / hour.strftime("%Y-%m/%d-%H.json")
            if path.exists():
                continue
            # Network or decoding errors stop here. Previous points survive and reruns retry the gap.
            record = fetch_scan(hour, places)
            if record is None:
                gaps += 1
                print(f"Missing scan {hour.isoformat()}")
            else:
                save_scan(path, record)
        print(f"Missing archive hours on this attempt: {gaps}")


if __name__ == "__main__":
    main()
