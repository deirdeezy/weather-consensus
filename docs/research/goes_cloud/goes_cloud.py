"""Sample GOES-18 full-disk cloud-cover layers into a resumable, point-only cache."""

import argparse
import datetime as dt
import gzip
import io
import json
import math
import os
import re
import subprocess
import tempfile
import urllib.parse
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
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
            tcf = file["TCF"]
            raw = int(tcf[row, col])
            cloud = cloud_percent(tcf, raw) if q == 0 else None
            result[place["id"]] = dict(x=col, y=row, dqf=q, cloud_pct=cloud,
                                       tcf_raw=raw, tcf_valid_max=int(tcf.attrs["valid_range"][1]),
                                       tcf_fill=int(np.asarray(tcf.attrs["_FillValue"]).item()),
                                       tcf_decoded=float(unpack(tcf, raw)))
        return result


def fetch(url):
    return subprocess.check_output(["curl", "-q", "-fsSL", "--retry", "2", "--retry-all-errors",
                                    "--retry-delay", "1", "--connect-timeout", "10", "--max-time", "45", url])


def scene_key(hour):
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
    return max(key for stamp, key in keys if stamp == first_scan)


def fetch_scan(hour, places):
    key = scene_key(hour)
    if not key:
        return None
    return {"hour": hour.isoformat(), "key": key, "pixels": pixels(fetch(f"{ARCHIVE}/{key}"), places)}


def audit_packing(hour):
    import h5py

    key = scene_key(hour)
    if not key:
        raise ValueError("No scan for this hour")
    with h5py.File(io.BytesIO(fetch(f"{ARCHIVE}/{key}")), "r") as file:
        var = file["TCF"]
        raw, q = var[:], file["DQF"][:]
        hi = int(var.attrs["valid_range"][1])
        return {"key": key, "valid_max": hi, "fill": int(np.asarray(var.attrs["_FillValue"]).item()),
                "decoded_next_code": float(unpack(var, hi + 1)),
                "good_pixels": int((q == 0).sum()),
                "good_one_above_max": int(((q == 0) & (raw == hi + 1)).sum()),
                "zero_pixels": int((raw == 0).sum()), "bad_zero_pixels": int(((q == 2) & (raw == 0)).sum())}


def save_scan(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as tmp:
        json.dump(record, tmp, sort_keys=True, allow_nan=False)
        tmp.write("\n")
    os.replace(tmp.name, path)


def sample_hours(start, end, every_day=False, log_path=None, last_valid=None):
    hours = set(schedule(start, end, every_day))
    if log_path:
        if not last_valid or last_valid.tzinfo is None:
            raise ValueError("Supply an explicit offset-aware cutoff for matching forecasts.")
        with log_path.open() as stream:
            for line in stream:
                for forecast in json.loads(line)["strip"]:
                    valid = dt.datetime.fromisoformat(forecast["valid"])
                    if start <= valid.date() and valid <= last_valid:
                        hours.add(valid)
    return sorted(hours)


def pack(cache, hours, output):
    """Compact the exact dated sample; exclude raw frames and any station records."""
    lines = []
    missing = []
    for hour in hours:
        path = cache / hour.strftime("%Y-%m/%d-%H.json")
        if not path.exists():
            missing.append(hour.isoformat())
            continue
        original = json.loads(path.read_text())
        record = {k: original[k] for k in ("hour", "key")}
        points = {}
        for name in PLACES:
            pixel = original["pixels"][name]
            small = {k: pixel[k] for k in ("x", "y", "dqf", "cloud_pct")}
            if pixel["dqf"] == 0 and pixel["cloud_pct"] is None and "tcf_raw" in pixel:
                for key in ("tcf_raw", "tcf_valid_max", "tcf_decoded"):
                    small[key] = pixel[key]
                small["tcf_fill"] = pixel.get("tcf_fill", 65535)
            points[name] = small
        record["pixels"] = points
        lines.append(json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
    if not lines:
        raise ValueError("No NOAA scans to package")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            compressed.write("".join(lines).encode())
    print(json.dumps({"stored_hours": len(lines), "unavailable_utc": missing}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "fetch", "pack", "audit"))
    parser.add_argument("--start", type=dt.date.fromisoformat, default=START)
    parser.add_argument("--end", type=dt.date.fromisoformat)
    parser.add_argument("--every-day", action="store_true", help="All dates within the requested interval")
    parser.add_argument("--cache", type=Path, default=ROOT / "data/cache/goes")
    parser.add_argument("--audit-hour", type=dt.datetime.fromisoformat, help="UTC hour for a single full-disk packing audit")
    parser.add_argument("--output", type=Path, help="Destination for the compressed NOAA-only point series")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1, help="Concurrent NOAA reads")
    parser.add_argument("--log", type=Path, help="Additionally sample the valid hours of these logged strips")
    parser.add_argument("--last-valid", type=dt.datetime.fromisoformat, help="UTC cutoff for supplemental logged hours")
    args = parser.parse_args()
    if args.mode == "audit":
        if not args.audit_hour or args.audit_hour.utcoffset() != dt.timedelta(0):
            parser.error("audit requires --audit-hour with UTC offset")
        print(json.dumps(audit_packing(args.audit_hour), sort_keys=True))
        return
    if args.end is None:
        parser.error("--end is required for sampling")
    hours = sample_hours(args.start, args.end, args.every_day, args.log, args.last_valid)
    places = [p for p in json.loads((ROOT / "config/places.json").read_text())["places"]
              if p["id"] in PLACES]
    counts = Counter(season(h) for h in hours)
    print(json.dumps({"hours_requested": len(hours), "by_season": counts, "places": list(PLACES)}))
    if args.mode == "pack":
        if not args.output:
            parser.error("pack requires --output")
        pack(args.cache, hours, args.output)
    if args.mode == "fetch":
        def fetch_hour(hour):
            path = args.cache / hour.strftime("%Y-%m/%d-%H.json")
            if path.exists():
                return True
            # Network or decoding errors stop here. Previous points survive and reruns retry the gap.
            record = fetch_scan(hour, places)
            if record is None:
                print(f"Missing scan {hour.isoformat()}")
                return False
            save_scan(path, record)
            return True

        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            gaps = sum(not ok for ok in executor.map(fetch_hour, hours))
        print(f"Missing archive hours on this attempt: {gaps}")


if __name__ == "__main__":
    main()
