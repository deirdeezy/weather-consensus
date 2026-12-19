"""Save 00 UTC model runs from the local Open-Meteo server, oldest first."""
from __future__ import annotations

import argparse
import gzip
import http.client
import json
import math
import shutil
import sys
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[2]
VARIABLES = ("temperature_2m", "precipitation", "snowfall", "cloud_cover",
             "wind_speed_10m", "weather_code")
BATCH = 35
MIN_FREE = 100_000_000_000


class Unavailable(Exception):
    """The server explicitly reports that the requested run is unavailable."""


class Stop(Exception):
    def __init__(self, code, reason):
        super().__init__(reason)
        self.code = code


def local_url(value):
    parts = urlsplit(value)
    if (parts.scheme not in ("http", "https") or parts.hostname not in ("127.0.0.1", "localhost")
            or parts.username is not None or parts.path not in ("", "/")
            or parts.query or parts.fragment or parts.port == 0):
        raise argparse.ArgumentTypeError("use a local origin on 127.0.0.1 or localhost")
    return value.rstrip("/")


def http_fetch(url):
    # Direct connection only. Never follow redirects or use environment proxies.
    parts = urlsplit(url)
    local_url(f"{parts.scheme}://{parts.netloc}")
    connection = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    conn = connection("127.0.0.1", parts.port, timeout=180)
    try:
        conn.request("GET", parts.path + "?" + parts.query)
        response = conn.getresponse()
        body = response.read()
        if response.status == 400 and b"requested model run is not available" in body.lower():
            raise Unavailable
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        return json.loads(body)
    finally:
        conn.close()


def write_json(path, data):
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).encode()
    if path.suffix == ".gz":
        payload = gzip.compress(payload, mtime=0)
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    part = Path(stream.name)
    try:
        with stream:
            stream.write(payload)
        if path.name == "points.json":
            # A concurrent first writer must never replace another point list.
            path.hardlink_to(part)
        else:
            part.replace(path)
    finally:
        part.unlink(missing_ok=True)


def load_points(args):
    places = json.loads(args.places.read_text())["places"]
    stations = json.loads(args.stations.read_text())["stations"]
    points = {}
    for row in places + stations:
        key = str(row["id"])
        lat, lon = float(row["lat"]), float(row["lon"])
        if not key or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("invalid point id or coordinates")
        points.setdefault(key, dict(id=key, lat=lat, lon=lon))
    if not points:
        raise ValueError("empty point list")
    return [points[key] for key in sorted(points)]


def check_disk(root):
    if shutil.disk_usage(root).free < MIN_FREE:
        raise Stop(3, "under 100 GB free")


def request(url, fetch, root, deadline):
    for delay in (0, 10, 60):
        if deadline is not None and time.monotonic() + delay >= deadline:
            raise Stop(0, "time limit")
        if delay:
            time.sleep(delay)
        check_disk(root)
        if deadline is not None and time.monotonic() >= deadline:
            raise Stop(0, "time limit")
        try:
            return fetch(url)
        except (OSError, http.client.HTTPException) as err:
            if delay == 60:
                raise Stop(2, "server unreachable three times") from err
        except ValueError:
            if delay == 60:
                raise


def check_order(batch, rows):
    if len(rows) != len(batch):
        raise ValueError("point count mismatch")

    def distance(row, point):
        lat, lon = row["latitude"], row["longitude"]
        return math.hypot(lat - point["lat"], (lon - point["lon"]) * math.cos(math.radians(lat)))

    for i, (point, row) in enumerate(zip(batch, rows)):
        if row.get("location_id", i) != i:
            raise ValueError("location_id out of order")
        if not (-90 <= row["latitude"] <= 90 and -180 <= row["longitude"] <= 180):
            raise ValueError("invalid grid coordinates")
        if "location_id" in row:
            continue
        # A grid centre need not equal the requested point. Look for a swap
        # that puts both centres closer, allowing ties on a shared grid cell.
        for j in range(i):
            if (distance(row, batch[j]) < distance(row, point)
                    and distance(rows[j], point) < distance(rows[j], batch[j])):
                raise ValueError("grid coordinates appear out of order")


def collect(run, model, points, base, get):
    saved = {}
    axis = units = None
    last = 0
    missing = []
    for offset in range(0, len(points), BATCH):
        batch = points[offset:offset + BATCH]
        query = urlencode({
            "latitude": ",".join(str(p["lat"]) for p in batch),
            "longitude": ",".join(str(p["lon"]) for p in batch),
            "hourly": ",".join(VARIABLES), "models": model, "forecast_days": 16, "run": run,
        })
        reply = get(f"{base}/v1/forecast?{query}")
        rows = reply if isinstance(reply, list) else [reply]
        check_order(batch, rows)
        for point, row in zip(batch, rows):
            hourly = row["hourly"]
            if axis is None:
                axis, units = hourly["time"], row["hourly_units"]
                if not isinstance(axis, list) or not axis or axis[0] != run:
                    raise ValueError("time axis must start at run hour")
                if not isinstance(units, dict) or not all(v in units for v in VARIABLES):
                    raise ValueError("missing hourly units")
            if hourly["time"] != axis or row["hourly_units"] != units:
                raise ValueError("inconsistent time axis or units")
            key = point["id"]
            saved[key] = dict(grid_lat=row["latitude"], grid_lon=row["longitude"],
                              elevation=row["elevation"])
            for var in VARIABLES:
                values = hourly[var]
                if not isinstance(values, list) or len(values) != len(axis):
                    raise ValueError(f"wrong length for {key} {var}")
                saved[key][var] = values
                for i in range(len(axis) - 1, last - 1, -1):
                    if values[i] is not None:
                        last = i + 1
                        break
            if all(v is None for v in hourly["temperature_2m"]):
                missing.append(key)

    for record in saved.values():
        for var in VARIABLES:
            del record[var][last:]
    return dict(run=run, model=model, fetched_at=datetime.now(timezone.utc).isoformat(),
                units=units, time=axis[:last], points=saved, missing=missing)


def archive(args, today, fetch, counts):
    root = args.new_points_dir or args.out
    points = load_points(args)
    counts["points"] = len(points)
    manifest = root / "points.json"
    ledger = root / "unavailable.json"
    if manifest.exists():
        if json.loads(manifest.read_text()) != points:
            raise ValueError("points.json differs, choose --new-points-dir DIR for a separate archive")
    elif ledger.exists() or any(root.glob("*/*.json.gz")):
        raise ValueError("existing archive has no points.json, choose a new directory")
    unavailable = set(json.loads(ledger.read_text())) if ledger.exists() else set()
    if not args.dry_run:
        root.mkdir(parents=True, exist_ok=True)
        check_disk(root)
        if not manifest.exists():
            write_json(manifest, points)

    deadline = None if args.max_minutes is None else time.monotonic() + args.max_minutes * 60

    def get(url):
        return request(url, fetch, root, deadline)

    for offset in range((args.until - args.since).days + 1):
        day = args.since + timedelta(days=offset)
        for model in args.models:
            key = f"{model}/{day}"
            target = root / f"{key}.json.gz"
            if target.is_file() and target.stat().st_size:
                counts["already"] += 1
                continue
            if key in unavailable and (today - day).days > 5:
                counts["skipped"] += 1
                continue
            if args.dry_run:
                counts["pending"] += 1
                counts["requests"] += math.ceil(len(points) / BATCH)
                continue
            try:
                data = collect(f"{day}T00:00", model, points, args.base_url, get)
            except Unavailable:
                unavailable.add(key)
                write_json(ledger, sorted(unavailable))
                counts["unavailable"] += 1
                continue
            except (KeyError, ValueError, TypeError, AttributeError) as err:
                print(f"replay_archive: failed {key}: {err}", file=sys.stderr)
                counts["failed"] += 1
                continue
            check_disk(root)
            write_json(target, data)
            counts["saved"] += 1
            if key in unavailable:
                unavailable.remove(key)
                write_json(ledger, sorted(unavailable))


def main(argv=None, *, fetch=http_fetch):
    today = datetime.now(timezone.utc).date()
    pool = json.loads((ROOT / "config/sources.json").read_text())["deterministic_pool"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--new-points-dir", type=Path, help="alternate archive for a changed point list")
    parser.add_argument("--base-url", type=local_url, default="http://127.0.0.1:8080")
    parser.add_argument("--stations", type=Path, default=ROOT / "data/store/stations/bc.json")
    parser.add_argument("--places", type=Path, default=ROOT / "config/places.json")
    parser.add_argument("--since", type=date.fromisoformat, default=today - timedelta(days=92))
    parser.add_argument("--until", type=date.fromisoformat, default=today - timedelta(days=1))
    parser.add_argument("--max-minutes", type=float)
    parser.add_argument("--models", nargs="+", choices=pool, default=pool)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.until < args.since:
        parser.error("until precedes since")
    if args.max_minutes is not None and not (0 <= args.max_minutes < math.inf):
        parser.error("max-minutes must be finite and nonnegative")
    counts = dict.fromkeys(("points", "already", "skipped", "pending", "requests") if args.dry_run
                           else ("points", "already", "skipped", "saved", "unavailable", "failed"), 0)
    status = 0
    try:
        archive(args, today, fetch, counts)
    except Stop as err:
        print(f"replay_archive: {err}", file=sys.stderr)
        status = err.code
    except (OSError, ValueError, KeyError, TypeError) as err:
        print(f"replay_archive: {err}", file=sys.stderr)
        status = 1
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    print(f"{stamp} replay_archive: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    return status or int(bool(counts.get("failed")))


if __name__ == "__main__":
    sys.exit(main())
