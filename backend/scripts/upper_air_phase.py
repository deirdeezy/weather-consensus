"""Rain or snow near freezing from 925 hPa temperature.

Pre-registered in docs/research/upper_air_phase/PREREGISTRATION.md.

Modes:
    --fetch-truth               Fetch ECCC climate-stations and climate-hourly (raw)
    --fetch-models --base URL   Fetch 00 UTC model runs from local Open-Meteo server
    --develop                   Score 16 candidates on development stations only
    --fresh [--again]           Evaluate chosen candidate once on fresh stations
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import statistics
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

SCRIPT = Path(__file__).resolve()
ROOT = SCRIPT.parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(SCRIPT.parent))

import replay_archive as replay  # noqa: E402
from wxc import phase  # noqa: E402

OUT = ROOT / "docs/research/upper_air_phase"
REG = OUT / "PREREGISTRATION.md"
DEV_JSON = OUT / "development.json"
RESULT = OUT / "results.md"
STATE = OUT / "verdict.json"

CACHE = ROOT / "data/cache/upper_air_phase"
TRUTH_DIR = CACHE / "truth"
MODELS_DIR = CACHE / "models"
OPENED = CACHE / "opened"

GEOMET_BASE = "https://api.weather.gc.ca/collections"
GEOMET_USER_AGENT = "weather-research"
GEOMET_PAGE_LIMIT = 1000
GEOMET_GAP_S = 1.0

DEV_STATIONS: dict[str, str] = {
    "1068134": "Terrace",
    "1066482": "Prince Rupert",
    "1067741": "Stewart",
}

FRESH_STATIONS: dict[str, str] = {
    "1026271": "Port Hardy",
    "1113542": "Hope",
    "1100031": "Abbotsford",
    "1108395": "Vancouver Intl",
    "1018621": "Victoria Intl",
    "1021267": "Campbell River",
    "1126146": "Penticton",
    "1176745": "Revelstoke",
    "1021830": "Comox",
    "1163781": "Kamloops",
    "1192946": "Fort Nelson",
    "1025369": "Nanaimo",
    "1060845": "Bella Coola",
    "1141456": "Castlegar",
    "1046395": "Powell River",
    "1057052": "Sandspit",
    "1114738": "Lytton",
    "1123939": "Kelowna",
    "1054921": "Masset",
    "1038204": "Tofino",
}

ALL_STATIONS: dict[str, str] = {**DEV_STATIONS, **FRESH_STATIONS}
MAX_ELEV_M = 500.0

TRUTH_FETCH_START = date(2026, 10, 1)
TRUTH_FETCH_END = date(2026, 12, 19)
TRUTH_SCORE_START = date(2026, 10, 1)
TRUTH_SCORE_END = date(2026, 12, 18)

MODEL_RUN_START = date(2026, 9, 28)
MODEL_RUN_END = date(2026, 12, 18)
FORECAST_DAYS = 4
BATCH = replay.BATCH  # 35

MODEL_VARS = ("temperature_2m", "relative_humidity_2m", "temperature_925hPa", "precipitation")
IFS_FAMILY = "ecmwf_ifs"
IFS_SURFACE_VARS = ("temperature_2m", "relative_humidity_2m", "precipitation")
IFS_UPPER_MODEL = "ecmwf_ifs025"
IFS_UPPER_VAR = "temperature_925hPa"

TEMP_MIN_C = -1.0
TEMP_MAX_C = 3.0
MIN_MODELS = 5

A_VALUES = (0.5, 1.0, 1.5, 2.0)
B_VALUES: tuple[float | None, ...] = (-4.0, -3.0, -2.0, None)


def candidate_key(a: float, b: float | None) -> str:
    b_str = "never" if b is None else f"{b:g}"
    return f"U({a:g},{b_str})"


CANDIDATES: dict[str, tuple[float, float | None]] = {
    candidate_key(a, b): (a, b) for a in A_VALUES for b in B_VALUES
}

KITIMAT_ID = "kitimat"
KITIMAT_DATES = (date(2026, 12, 12), date(2026, 12, 14))

BOOT_ORIGIN = date(2026, 10, 1)
BOOT_BLOCK_DAYS = 3
BOOT_DRAWS = 1000
BOOT_SEED = 0

_last_geomet = [float("-inf")]


def deterministic_pool() -> list[str]:
    cfg = json.loads((ROOT / "config/sources.json").read_text())
    return list(cfg["deterministic_pool"])


def kitimat_point() -> dict:
    places = json.loads((ROOT / "config/places.json").read_text())["places"]
    for p in places:
        if p.get("id") == KITIMAT_ID:
            return {
                "id": KITIMAT_ID,
                "lat": float(p["lat"]),
                "lon": float(p["lon"]),
                "elevation_m": p.get("elevation_m"),
            }
    return {"id": KITIMAT_ID, "lat": 54.0536, "lon": -128.6336, "elevation_m": 98.0}


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8")
    part = Path(stream.name)
    try:
        with stream:
            stream.write(text)
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)


def _clean_json(obj):
    if isinstance(obj, float):
        return None if not math.isfinite(obj) else obj
    if isinstance(obj, np.floating):
        v = float(obj)
        return None if not math.isfinite(v) else v
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, dict):
        return {k: _clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean_json(v) for v in obj]
    return obj


def fingerprints() -> dict[str, str]:
    return {
        key: hashlib.sha256(path.read_bytes()).hexdigest()
        for key, path in [("script_sha256", SCRIPT), ("registration_sha256", REG)]
        if path.exists()
    }


def temp_cf(c: float | None, nd: int = 1) -> str:
    if c is None or not math.isfinite(c):
        return "n/a"
    return f"{c:.{nd}f} C ({c * 1.8 + 32.0:.{nd}f} F)"


def diff_cf(c: float | None, nd: int = 2, signed: bool = False) -> str:
    if c is None or not math.isfinite(c):
        return "n/a"
    fmt = f"+.{nd}f" if signed else f".{nd}f"
    return f"{c:{fmt}} C ({c * 1.8:{fmt}} F)"


# --- GeoMet truth fetch -------------------------------------------------------


def geomet_get(url: str, tries: int = 4) -> dict:
    """One public GeoMet request with User-Agent: weather-research."""
    for attempt in range(tries):
        wait = _last_geomet[0] + GEOMET_GAP_S - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_geomet[0] = time.monotonic()
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": GEOMET_USER_AGENT, "Accept": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.load(resp)
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("unreachable")


def _dms_to_deg(v: float) -> float:
    x = abs(v) / 1000.0
    d = int(x // 10000)
    m = int((x // 100) % 100)
    sec = x - d * 10000 - m * 100
    return (1.0 if v >= 0 else -1.0) * (d + m / 60.0 + sec / 3600.0)


def parse_station_feature(feature: dict, cid: str, name: str, group: str) -> dict:
    props = feature.get("properties") or {}
    geom = feature.get("geometry") or {}
    coords = geom.get("coordinates") if isinstance(geom, dict) else None
    lat = lon = None
    if isinstance(coords, (list, tuple)) and len(coords) >= 2 and coords[0] is not None and coords[1] is not None:
        lon, lat = float(coords[0]), float(coords[1])
    else:
        raw_lat, raw_lon = props.get("LATITUDE"), props.get("LONGITUDE")
        if raw_lat is not None and raw_lon is not None:
            rlat, rlon = float(raw_lat), float(raw_lon)
            lat = _dms_to_deg(rlat) if abs(rlat) > 90 else rlat
            lon = _dms_to_deg(rlon) if abs(rlon) > 180 else rlon
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError(f"missing or invalid coordinates for station {cid}")
    raw_elev = props.get("ELEVATION")
    elev = None if raw_elev in (None, "") else float(raw_elev)
    over = bool(elev is not None and elev > MAX_ELEV_M)
    return {
        "id": cid,
        "name": name,
        "station_name": props.get("STATION_NAME") or name,
        "group": group,
        "lat": round(lat, 6),
        "lon": round(lon, 6),
        "elevation_m": elev,
        "over_500m": over,
    }


def fetch_station_meta(cid: str, name: str, group: str, fetch=geomet_get) -> dict:
    q = urllib.parse.urlencode({"f": "json", "CLIMATE_IDENTIFIER": cid, "limit": 10})
    payload = fetch(f"{GEOMET_BASE}/climate-stations/items?{q}")
    features = payload.get("features") or []
    if not features:
        raise ValueError(f"station {cid} ({name}) not found in climate-stations")
    return parse_station_feature(features[0], cid, name, group)


def fetch_station_hourly(
    cid: str,
    fetch=geomet_get,
    start: date = TRUTH_FETCH_START,
    end: date = TRUTH_FETCH_END,
) -> dict:
    """Fetch all climate-hourly pages for one station, paged by 1000."""
    features: list[dict] = []
    offset = 0
    dt_span = f"{start.isoformat()}T00:00:00Z/{end.isoformat()}T23:59:59Z"
    while True:
        q = urllib.parse.urlencode({
            "f": "json",
            "CLIMATE_IDENTIFIER": cid,
            "datetime": dt_span,
            "limit": GEOMET_PAGE_LIMIT,
            "offset": offset,
            "sortby": "UTC_DATE",
            "skipGeometry": "true",
        })
        page = fetch(f"{GEOMET_BASE}/climate-hourly/items?{q}")
        batch = page.get("features") or []
        features.extend(batch)
        matched = page.get("numberMatched")
        offset += len(batch)
        if len(batch) < GEOMET_PAGE_LIMIT:
            break
        if matched is not None and offset >= int(matched):
            break
    return {
        "type": "FeatureCollection",
        "climate_identifier": cid,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "features": features,
    }


def fetch_truth(fetch=geomet_get, truth_dir: Path | None = None, again: bool = False) -> dict:
    """Fetch station metadata and raw climate-hourly truth for all dev and fresh stations.

    Prints row counts only, never weather words. Lists stations over 500 m.
    """
    tdir = TRUTH_DIR if truth_dir is None else truth_dir
    tdir.mkdir(parents=True, exist_ok=True)
    meta_path = tdir / "stations.json"
    existing_meta = json.loads(meta_path.read_text()) if (meta_path.exists() and not again) else {}
    stations_meta: dict[str, dict] = {}
    counts: dict[str, int] = {}

    for group, mapping in (("development", DEV_STATIONS), ("fresh", FRESH_STATIONS)):
        for cid, name in mapping.items():
            if cid in existing_meta and not again:
                meta = existing_meta[cid]
            else:
                meta = fetch_station_meta(cid, name, group, fetch=fetch)
            stations_meta[cid] = meta
            out_path = tdir / f"{cid}.json"
            if out_path.is_file() and out_path.stat().st_size > 0 and not again:
                raw = json.loads(out_path.read_text())
                n_rows = len(raw.get("features") or [])
            else:
                raw = fetch_station_hourly(cid, fetch=fetch)
                n_rows = len(raw["features"])
                replay.write_json(out_path, raw)
            counts[cid] = n_rows
            elev_str = "n/a" if meta["elevation_m"] is None else f"{meta['elevation_m']:.1f} m"
            flag = " [over 500 m, left out]" if meta["over_500m"] else ""
            print(f"{cid} {name} ({group}, {elev_str}): {n_rows} rows{flag}")

    replay.write_json(meta_path, stations_meta)
    over = [m for m in stations_meta.values() if m["over_500m"]]
    if over:
        listed = ", ".join(f"{m['id']} {m['name']} ({m['elevation_m']:.1f} m)" for m in over)
        print(f"Stations over {MAX_ELEV_M:.0f} m (left out): {listed}")
    else:
        print(f"Stations over {MAX_ELEV_M:.0f} m (left out): none")
    return {"stations": stations_meta, "counts": counts}


# --- Local Open-Meteo model fetch ---------------------------------------------


def load_model_points(truth_dir: Path | None = None, include_kitimat: bool = True) -> list[dict]:
    tdir = TRUTH_DIR if truth_dir is None else truth_dir
    meta_path = tdir / "stations.json"
    if not meta_path.exists():
        raise FileNotFoundError(f"missing {meta_path}; run --fetch-truth first")
    meta = json.loads(meta_path.read_text())
    points = [
        {"id": cid, "lat": float(info["lat"]), "lon": float(info["lon"])}
        for cid, info in sorted(meta.items())
    ]
    if include_kitimat:
        kp = kitimat_point()
        points.append({"id": kp["id"], "lat": kp["lat"], "lon": kp["lon"]})
    return points


def _request_batch(run: str, model: str, variables: tuple[str, ...], batch: list[dict], base: str, get):
    query = urllib.parse.urlencode({
        "latitude": ",".join(str(p["lat"]) for p in batch),
        "longitude": ",".join(str(p["lon"]) for p in batch),
        "hourly": ",".join(variables),
        "models": model,
        "forecast_days": FORECAST_DAYS,
        "run": run,
    })
    reply = get(f"{base}/v1/forecast?{query}")
    rows = reply if isinstance(reply, list) else [reply]
    replay.check_order(batch, rows)
    return rows


def collect_model_run(run: str, model: str, points: list[dict], base: str, get) -> dict:
    """Collect one 00 UTC run for one model family across all points in batches of 35.

    For ecmwf_ifs, requests surface variables from ecmwf_ifs and temperature_925hPa
    from ecmwf_ifs025, then merges them under family ecmwf_ifs.
    """
    saved: dict[str, dict] = {}
    axis = None
    units: dict[str, str] = {}
    missing: list[str] = []

    is_ifs = model == IFS_FAMILY
    primary_vars = IFS_SURFACE_VARS if is_ifs else MODEL_VARS

    for offset in range(0, len(points), BATCH):
        batch = points[offset:offset + BATCH]
        rows = _request_batch(run, model, primary_vars, batch, base, get)
        upper_rows = (
            _request_batch(run, IFS_UPPER_MODEL, (IFS_UPPER_VAR,), batch, base, get)
            if is_ifs else None
        )

        for idx, (point, row) in enumerate(zip(batch, rows)):
            hourly = row["hourly"]
            if axis is None:
                axis = hourly["time"]
                if not isinstance(axis, list) or not axis or axis[0] != run:
                    raise ValueError("time axis must start at run hour")
                row_units = row.get("hourly_units")
                if not isinstance(row_units, dict) or not all(v in row_units for v in primary_vars):
                    raise ValueError("missing hourly units")
                units.update({v: row_units[v] for v in primary_vars})
            elif hourly["time"] != axis:
                raise ValueError("inconsistent time axis")

            key = point["id"]
            rec = {
                "grid_lat": row["latitude"],
                "grid_lon": row["longitude"],
                "elevation": row.get("elevation"),
            }
            for var in primary_vars:
                vals = hourly[var]
                if not isinstance(vals, list) or len(vals) != len(axis):
                    raise ValueError(f"wrong length for {key} {var}")
                rec[var] = vals

            if is_ifs:
                urow = upper_rows[idx]
                uhourly = urow["hourly"]
                uaxis = uhourly["time"]
                uvals = uhourly[IFS_UPPER_VAR]
                if not isinstance(uaxis, list) or not uaxis or uaxis[0] != run:
                    raise ValueError("ecmwf_ifs025 time axis must start at run hour")
                if not isinstance(uvals, list) or len(uvals) != len(uaxis):
                    raise ValueError(f"wrong length for {key} {IFS_UPPER_VAR}")
                uunits = urow.get("hourly_units") or {}
                if IFS_UPPER_VAR in uunits:
                    units[IFS_UPPER_VAR] = uunits[IFS_UPPER_VAR]
                by_time = dict(zip(uaxis, uvals))
                rec[IFS_UPPER_VAR] = [by_time.get(t) for t in axis]

            if all(v is None for v in rec["temperature_2m"]):
                missing.append(key)
            saved[key] = rec

    return {
        "run": run,
        "model": model,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "units": units,
        "time": axis,
        "points": saved,
        "missing": missing,
    }


def _fetch_with_retry(url: str, fetch):
    for delay in (0, 10, 60):
        if delay:
            time.sleep(delay)
        try:
            return fetch(url)
        except replay.Unavailable:
            raise
        except Exception:
            if delay == 60:
                raise


def fetch_models(
    base: str,
    fetch=replay.http_fetch,
    models: list[str] | None = None,
    since: date = MODEL_RUN_START,
    until: date = MODEL_RUN_END,
    truth_dir: Path | None = None,
    models_dir: Path | None = None,
) -> dict[str, int]:
    """Fetch 00 UTC runs one request at a time, skipping saved and unavailable runs."""
    base = replay.local_url(base)
    mdir = MODELS_DIR if models_dir is None else models_dir
    mdir.mkdir(parents=True, exist_ok=True)
    points = load_model_points(truth_dir=truth_dir)
    pool = deterministic_pool() if models is None else list(models)

    ledger = mdir / "unavailable.json"
    unavailable = set(json.loads(ledger.read_text())) if ledger.exists() else set()

    counts = {"points": len(points), "already": 0, "skipped_unavailable": 0,
              "saved": 0, "unavailable": 0, "failed": 0}

    def get(url):
        return _fetch_with_retry(url, fetch)

    total_days = (until - since).days + 1
    for offset in range(total_days):
        day = since + timedelta(days=offset)
        run = f"{day.isoformat()}T00:00"
        for model in pool:
            key = f"{model}/{day.isoformat()}"
            target = mdir / f"{key}.json.gz"
            if target.is_file() and target.stat().st_size > 0:
                counts["already"] += 1
                continue
            if key in unavailable:
                counts["skipped_unavailable"] += 1
                continue
            try:
                data = collect_model_run(run, model, points, base, get)
            except replay.Unavailable:
                unavailable.add(key)
                replay.write_json(ledger, sorted(unavailable))
                counts["unavailable"] += 1
                continue
            except Exception as err:
                print(f"upper_air_phase: failed {key}: {err}", file=sys.stderr)
                counts["failed"] += 1
                continue
            replay.write_json(target, data)
            counts["saved"] += 1

    print("upper_air_phase fetch-models: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    return counts


# --- Weather word parsing and time alignment ----------------------------------


_RE_RAIN = re.compile(r"\b(?:rain|drizzle)\b")
_RE_SNOW = re.compile(r"\b(?:snow|flurries)\b")
_RE_FREEZING = re.compile(r"\bfreezing\b")
_RE_ICE_PELLETS = re.compile(r"\bice\s+pellets\b")
_RE_ICE = re.compile(r"\bice\b")


def parse_weather_word(raw) -> tuple[str | None, str]:
    """Classify ECCC climate-hourly WEATHER_ENG_DESC into (phase, category).

    Literal reading of PREREGISTRATION.md:
    - Rain hour: names rain, rain showers or drizzle, and no snow, ice or freezing word.
    - Snow hour: names snow, snow showers, snow grains or flurries, and no rain,
      drizzle, ice or freezing word.
    - Everything else (mixed, freezing, ice pellets, NA, missing) is left out and counted.
    """
    if raw is None or (isinstance(raw, float) and math.isnan(raw)):
        return None, "missing"
    text = str(raw).strip()
    if not text:
        return None, "missing"
    if text.upper() == "NA":
        return None, "na"
    low = text.lower()
    has_rain = bool(_RE_RAIN.search(low))
    has_snow = bool(_RE_SNOW.search(low))
    has_freezing = bool(_RE_FREEZING.search(low))
    has_ice_pellets = bool(_RE_ICE_PELLETS.search(low))
    has_ice = bool(_RE_ICE.search(low))

    if has_freezing:
        return None, "freezing"
    if has_ice_pellets:
        return None, "ice_pellets"
    if has_ice:
        return None, "ice"
    if has_rain and has_snow:
        return None, "mixed"
    if has_rain:
        return "rain", "rain"
    if has_snow:
        return "snow", "snow"
    return None, "other"


def parse_utc_hour(raw) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip().replace(" ", "T")
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.replace(minute=0, second=0, microsecond=0)


def day_ahead_of(lead_h: int) -> int | None:
    """Hours 6 to 29 -> day 1, 30 to 53 -> day 2, 54 to 77 -> day 3."""
    if 6 <= lead_h <= 29:
        return 1
    if 30 <= lead_h <= 53:
        return 2
    if 54 <= lead_h <= 77:
        return 3
    return None


def run_for_valid_hour(valid_dt: datetime, day: int) -> tuple[date, int]:
    """Return (00 UTC run date, lead_h) for a valid UTC hour and day ahead (1, 2, or 3)."""
    if day not in (1, 2, 3):
        raise ValueError(f"day must be 1, 2, or 3, got {day}")
    base_day = (valid_dt - timedelta(hours=6)).date()
    run_day = base_day - timedelta(days=day - 1)
    run_dt = datetime(run_day.year, run_day.month, run_day.day, 0, 0, tzinfo=timezone.utc)
    lead_h = int((valid_dt - run_dt).total_seconds() // 3600)
    assert day_ahead_of(lead_h) == day
    return run_day, lead_h


def load_truth_station(
    cid: str,
    truth_dir: Path,
    start: date = TRUTH_SCORE_START,
    end: date = TRUTH_SCORE_END,
) -> tuple[dict[datetime, dict], dict[str, int]]:
    """Read one station's raw truth JSON and keep near-freezing rain/snow hours.

    Returns (valid_hours_by_utc, excluded_counts).
    """
    raw = json.loads((truth_dir / f"{cid}.json").read_text())
    excluded: dict[str, int] = {
        "mixed": 0, "freezing": 0, "ice_pellets": 0, "ice": 0,
        "na": 0, "missing": 0, "other": 0, "temp_out_of_range": 0,
    }
    hours: dict[datetime, dict] = {}
    seen: set[datetime] = set()
    for feat in raw.get("features") or []:
        props = feat.get("properties") if isinstance(feat, dict) else None
        if not isinstance(props, dict):
            continue
        utc_dt = parse_utc_hour(props.get("UTC_DATE"))
        if utc_dt is None:
            continue
        d = utc_dt.date()
        if d < start or d > end or utc_dt in seen:
            continue
        seen.add(utc_dt)

        raw_word = props.get("WEATHER_ENG_DESC")
        if raw_word is None and "WEATHER" in props:
            raw_word = props.get("WEATHER")
        truth_phase, category = parse_weather_word(raw_word)
        if truth_phase is None:
            excluded[category] = excluded.get(category, 0) + 1
            continue

        raw_temp = props.get("TEMP")
        try:
            temp = None if raw_temp in (None, "") else float(raw_temp)
        except (TypeError, ValueError):
            temp = None
        if temp is None or not math.isfinite(temp) or not (TEMP_MIN_C <= temp <= TEMP_MAX_C):
            excluded["temp_out_of_range"] += 1
            continue

        hours[utc_dt] = {"truth": truth_phase, "temp": temp}
    return hours, excluded


def load_model_runs(
    models_dir: Path,
    point_ids: set[str],
    models: list[str],
) -> dict[tuple[str, date], dict[str, dict[datetime, dict[str, float | None]]]]:
    """Load saved .json.gz model runs for the requested point_ids only.

    Returns {(model, run_date): {point_id: {valid_dt: {var: val}}}}.
    """
    out: dict[tuple[str, date], dict[str, dict[datetime, dict[str, float | None]]]] = {}
    for model in models:
        mdir = models_dir / model
        if not mdir.is_dir():
            continue
        for gz in sorted(mdir.glob("*.json.gz")):
            try:
                run_day = date.fromisoformat(gz.name[:-len(".json.gz")])
            except ValueError:
                continue
            doc = json.loads(gzip.decompress(gz.read_bytes()))
            axis = [parse_utc_hour(t) for t in doc.get("time") or []]
            pts = doc.get("points") or {}
            per_point: dict[str, dict[datetime, dict[str, float | None]]] = {}
            for pid in point_ids:
                rec = pts.get(pid)
                if not isinstance(rec, dict):
                    continue
                by_hour: dict[datetime, dict[str, float | None]] = {}
                for i, dt_h in enumerate(axis):
                    if dt_h is None:
                        continue
                    vals = {}
                    for var in MODEL_VARS:
                        seq = rec.get(var)
                        v = seq[i] if isinstance(seq, list) and i < len(seq) else None
                        vals[var] = None if v is None or not math.isfinite(float(v)) else float(v)
                    by_hour[dt_h] = vals
                per_point[pid] = by_hour
            out[(model, run_day)] = per_point
    return out


# --- Methods: P and Challenger U(a, b) ----------------------------------------


def p_word_from_tw(tw: float | None) -> str | None:
    """Shipped-style word P using wxc.phase.hour_share (snow <= 0.5 C, rain >= 1.5 C, mixed between)."""
    share = phase.hour_share(tw)
    if share is None:
        return None
    if share == 1.0:
        return "snow"
    if share == 0.0:
        return "rain"
    return "mixed"


def challenger_word(p_word: str, w925: float | None, a: float, b: float | None) -> str:
    """Challenger U(a, b):
    - Where P says snow or mixed and W >= a: rain.
    - Where P says rain or mixed and W <= b (if b is not None): snow.
    - Otherwise P.
    """
    if w925 is None or not math.isfinite(w925):
        return p_word
    if p_word in ("snow", "mixed") and w925 >= a:
        return "rain"
    if b is not None and p_word in ("rain", "mixed") and w925 <= b:
        return "snow"
    return p_word


def right_value(word: str, truth: str) -> float:
    """1.0 if exact match, 0.5 if mixed, 0.0 otherwise."""
    if word == truth:
        return 1.0
    if word == "mixed":
        return 0.5
    return 0.0


def build_rows(
    station_ids: list[str],
    stations_meta: dict[str, dict],
    truth_dir: Path,
    models_dir: Path,
    models: list[str],
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Build pooled days 1 to 3 rows for the requested station_ids ONLY.

    Never opens any truth file outside station_ids.
    """
    model_runs = load_model_runs(models_dir, set(station_ids), models)
    total_excluded: dict[str, int] = {
        "mixed": 0, "freezing": 0, "ice_pellets": 0, "ice": 0,
        "na": 0, "missing": 0, "other": 0, "temp_out_of_range": 0,
    }
    records: list[dict] = []

    for cid in station_ids:
        hours, exc = load_truth_station(cid, truth_dir)
        for k, v in exc.items():
            total_excluded[k] = total_excluded.get(k, 0) + v
        st_name = stations_meta.get(cid, {}).get("name") or ALL_STATIONS.get(cid, cid)

        for valid_dt, obs in sorted(hours.items()):
            for day in (1, 2, 3):
                run_day, lead_h = run_for_valid_hour(valid_dt, day)
                vals_by_var: dict[str, list[float]] = {v: [] for v in MODEL_VARS}
                per_model_925: dict[str, float | None] = {}
                for m in models:
                    rec = model_runs.get((m, run_day), {}).get(cid, {}).get(valid_dt)
                    if rec is None:
                        per_model_925[m] = None
                        continue
                    per_model_925[m] = rec["temperature_925hPa"]
                    for var in MODEL_VARS:
                        if rec[var] is not None:
                            vals_by_var[var].append(rec[var])

                # PREREGISTRATION: "An hour needs 5 or more models with each value."
                if not all(len(vals_by_var[v]) >= MIN_MODELS for v in MODEL_VARS):
                    continue

                t2m = float(statistics.median(vals_by_var["temperature_2m"]))
                rh2m = float(statistics.median(vals_by_var["relative_humidity_2m"]))
                w925 = float(statistics.median(vals_by_var["temperature_925hPa"]))
                precip = float(statistics.median(vals_by_var["precipitation"]))
                tw = float(phase.wet_bulb(t2m, rh2m))
                p_word = p_word_from_tw(tw)
                if p_word is None:
                    continue

                row = {
                    "station": cid,
                    "station_name": st_name,
                    "utc_time": valid_dt.strftime("%Y-%m-%dT%H:%MZ"),
                    "date": valid_dt.date().isoformat(),
                    "day": day,
                    "lead_h": lead_h,
                    "truth": obs["truth"],
                    "obs_temp": obs["temp"],
                    "t2m": t2m,
                    "rh2m": rh2m,
                    "tw": tw,
                    "w925": w925,
                    "precip": precip,
                    "p_word": p_word,
                    "n_models_t2m": len(vals_by_var["temperature_2m"]),
                    "n_models_rh2m": len(vals_by_var["relative_humidity_2m"]),
                    "n_models_t925": len(vals_by_var["temperature_925hPa"]),
                    "n_models_precip": len(vals_by_var["precipitation"]),
                }
                for m in models:
                    row[f"m925_{m}"] = per_model_925[m]
                records.append(row)

    return pd.DataFrame(records), total_excluded


def build_kitimat_rows(
    models_dir: Path,
    models: list[str],
    dates: tuple[date, ...] = KITIMAT_DATES,
) -> pd.DataFrame:
    """Build report-only hourly rows for Kitimat on 12 and 14 Dec 2026 (days 1 to 3)."""
    model_runs = load_model_runs(models_dir, {KITIMAT_ID}, models)
    records: list[dict] = []
    for d in dates:
        for h in range(24):
            valid_dt = datetime(d.year, d.month, d.day, h, 0, tzinfo=timezone.utc)
            for day in (1, 2, 3):
                run_day, lead_h = run_for_valid_hour(valid_dt, day)
                vals_by_var: dict[str, list[float]] = {v: [] for v in MODEL_VARS}
                for m in models:
                    rec = model_runs.get((m, run_day), {}).get(KITIMAT_ID, {}).get(valid_dt)
                    if rec is None:
                        continue
                    for var in MODEL_VARS:
                        if rec[var] is not None:
                            vals_by_var[var].append(rec[var])
                if not all(len(vals_by_var[v]) >= MIN_MODELS for v in MODEL_VARS):
                    continue
                t2m = float(statistics.median(vals_by_var["temperature_2m"]))
                rh2m = float(statistics.median(vals_by_var["relative_humidity_2m"]))
                w925 = float(statistics.median(vals_by_var["temperature_925hPa"]))
                precip = float(statistics.median(vals_by_var["precipitation"]))
                tw = float(phase.wet_bulb(t2m, rh2m))
                p_word = p_word_from_tw(tw)
                if p_word is None:
                    continue
                records.append({
                    "utc_time": valid_dt.strftime("%Y-%m-%dT%H:%MZ"),
                    "date": d.isoformat(),
                    "day": day,
                    "lead_h": lead_h,
                    "t2m": t2m,
                    "rh2m": rh2m,
                    "tw": tw,
                    "w925": w925,
                    "precip": precip,
                    "p_word": p_word,
                })
    return pd.DataFrame(records)


# --- Scoring, candidate selection, and fresh pass marks -----------------------


def _right_series(df: pd.DataFrame, word_col: str) -> pd.Series:
    words = df[word_col].to_numpy()
    truth = df["truth"].to_numpy()
    return pd.Series(
        np.where(words == truth, 1.0, np.where(words == "mixed", 0.5, 0.0)),
        index=df.index,
        dtype=float,
    )


def apply_challenger(df: pd.DataFrame, a: float, b: float | None) -> pd.Series:
    return pd.Series(
        [challenger_word(pw, w, a, b) for pw, w in zip(df["p_word"], df["w925"])],
        index=df.index,
        dtype=object,
    )


def score_frame(df: pd.DataFrame, word_col: str) -> dict:
    """Compute rain share, snow share, and balanced score (all in 0..100 points)."""
    if df.empty:
        return {
            "rows": 0, "rain_rows": 0, "snow_rows": 0,
            "rain_share": float("nan"), "snow_share": float("nan"), "score": float("nan"),
        }
    r = _right_series(df, word_col)
    is_rain = df["truth"] == "rain"
    is_snow = df["truth"] == "snow"
    n_rain = int(is_rain.sum())
    n_snow = int(is_snow.sum())
    rain_share = float(100.0 * r[is_rain].mean()) if n_rain else float("nan")
    snow_share = float(100.0 * r[is_snow].mean()) if n_snow else float("nan")
    score = (
        0.5 * (rain_share + snow_share)
        if math.isfinite(rain_share) and math.isfinite(snow_share)
        else float("nan")
    )
    return {
        "rows": int(len(df)),
        "rain_rows": n_rain,
        "snow_rows": n_snow,
        "rain_share": rain_share,
        "snow_share": snow_share,
        "score": score,
    }


def choose_candidate(df: pd.DataFrame) -> tuple[str | None, dict, dict]:
    """Evaluate P and all 16 U(a, b) candidates on development rows.

    Tie-breaking (PREREGISTRATION.md): larger a, then lower b.
    Note: b = None ("never") corresponds to b = -inf (the most conservative
    lower bound in W <= b), so it is ordered as the lowest b.
    """
    baseline = score_frame(df, "p_word")
    candidates_info: dict[str, dict] = {}
    eligible: list[tuple[tuple[float, float, float], str]] = []

    for key, (a, b) in CANDIDATES.items():
        u_col = apply_challenger(df, a, b)
        sc = score_frame(df.assign(u_word=u_col), "u_word")
        diff = sc["score"] - baseline["score"]
        rain_diff = sc["rain_share"] - baseline["rain_share"]
        snow_diff = sc["snow_share"] - baseline["snow_share"]
        guard_ok = bool(
            math.isfinite(rain_diff) and rain_diff >= -2.0
            and math.isfinite(snow_diff) and snow_diff >= -2.0
        )
        beats_p = bool(math.isfinite(diff) and diff > 0.0)
        qualifies = guard_ok and beats_p
        candidates_info[key] = {
            "a": a,
            "b": b,
            "score": sc["score"],
            "rain_share": sc["rain_share"],
            "snow_share": sc["snow_share"],
            "diff_points": diff,
            "rain_diff_points": rain_diff,
            "snow_diff_points": snow_diff,
            "guardrails_ok": guard_ok,
            "beats_p": beats_p,
            "qualifies": qualifies,
        }
        if qualifies:
            # Larger a, then lower b (with b=None / "never" as -inf -> -b = +inf).
            b_neg = float("inf") if b is None else -float(b)
            eligible.append(((sc["score"], float(a), b_neg), key))

    chosen = max(eligible, key=lambda item: item[0])[1] if eligible else None
    return chosen, baseline, candidates_info


def bootstrap_score_diff(
    df: pd.DataFrame,
    word_col: str,
    draws: int = BOOT_DRAWS,
    seed: int = BOOT_SEED,
) -> tuple[float, float]:
    """95% block bootstrap interval for (score_u - score_p) in percentage points.

    3-day blocks of dates from 1 Oct 2026 kept together across stations,
    1,000 draws, numpy default_rng(0), 2.5 and 97.5 percentiles.
    """
    if df.empty:
        return float("nan"), float("nan")
    rp = _right_series(df, "p_word").to_numpy()
    ru = _right_series(df, word_col).to_numpy()
    is_rain = (df["truth"] == "rain").to_numpy()
    is_snow = (df["truth"] == "snow").to_numpy()
    dates = pd.to_datetime(df["date"]).dt.date
    blocks = np.array([(d - BOOT_ORIGIN).days // BOOT_BLOCK_DAYS for d in dates], dtype=int)
    codes, uniq = pd.factorize(blocks)
    n_blocks = len(uniq)
    if n_blocks == 0:
        return float("nan"), float("nan")

    r_diff_sum = np.bincount(codes, weights=(ru - rp) * is_rain, minlength=n_blocks)
    r_cnt = np.bincount(codes, weights=is_rain.astype(float), minlength=n_blocks)
    s_diff_sum = np.bincount(codes, weights=(ru - rp) * is_snow, minlength=n_blocks)
    s_cnt = np.bincount(codes, weights=is_snow.astype(float), minlength=n_blocks)

    rng = np.random.default_rng(seed)
    picks = rng.integers(0, n_blocks, size=(draws, n_blocks))
    r_num = r_diff_sum[picks].sum(axis=1)
    r_den = r_cnt[picks].sum(axis=1)
    s_num = s_diff_sum[picks].sum(axis=1)
    s_den = s_cnt[picks].sum(axis=1)

    with np.errstate(divide="ignore", invalid="ignore"):
        stats = 100.0 * 0.5 * (r_num / r_den + s_num / s_den)
    valid = stats[np.isfinite(stats)]
    if len(valid) == 0:
        return float("nan"), float("nan")
    lo, hi = np.percentile(valid, [2.5, 97.5])
    return float(lo), float(hi)


def change_precision(df: pd.DataFrame, word_col: str) -> dict:
    """Mark 5: of words U changes, share of non-mixed rows that become right."""
    if df.empty:
        return {
            "changed_total": 0, "changed_mixed_left_out": 0,
            "changed_to_right": 0, "changed_from_right": 0, "precision": float("nan"),
        }
    changed = df[df[word_col] != df["p_word"]]
    mixed_out = changed[(changed["p_word"] == "mixed") | (changed[word_col] == "mixed")]
    non_mixed = changed[(changed["p_word"] != "mixed") & (changed[word_col] != "mixed")]
    to_right = int((non_mixed[word_col] == non_mixed["truth"]).sum())
    from_right = int((non_mixed["p_word"] == non_mixed["truth"]).sum())
    denom = to_right + from_right
    prec = float(to_right / denom) if denom > 0 else float("nan")
    return {
        "changed_total": int(len(changed)),
        "changed_mixed_left_out": int(len(mixed_out)),
        "changed_to_right": to_right,
        "changed_from_right": from_right,
        "precision": prec,
    }


def evaluate_marks(df: pd.DataFrame, a: float, b: float | None) -> dict:
    """Evaluate Fresh pass marks 0 to 5 and return verdict (PASS, FAIL, TOO LITTLE DATA)."""
    work = df.copy()
    if work.empty:
        work["u_word"] = pd.Series(dtype=object)
    else:
        work["u_word"] = apply_challenger(work, a, b)

    # Mark 0: Enough data
    # Literal reading: pooled days 1 to 3 table has one row per (station, hour, day_ahead);
    # PREREGISTRATION consistently calls rain/snow rows "rain hours" / "snow hours".
    # Unique (station, utc_time) counts are also recorded for transparency.
    rain_df = work[work["truth"] == "rain"] if not work.empty else work
    snow_df = work[work["truth"] == "snow"] if not work.empty else work
    n_rain = int(len(rain_df))
    n_snow = int(len(snow_df))
    rain_stations = int(rain_df["station"].nunique()) if n_rain else 0
    snow_stations = int(snow_df["station"].nunique()) if n_snow else 0
    rain_dates = int(rain_df["date"].nunique()) if n_rain else 0
    snow_dates = int(snow_df["date"].nunique()) if n_snow else 0
    uniq_rain_hours = (
        int(rain_df[["station", "utc_time"]].drop_duplicates().shape[0])
        if n_rain and "utc_time" in rain_df.columns else n_rain
    )
    uniq_snow_hours = (
        int(snow_df[["station", "utc_time"]].drop_duplicates().shape[0])
        if n_snow and "utc_time" in snow_df.columns else n_snow
    )
    m0_ok = (
        n_rain >= 150 and n_snow >= 150
        and rain_stations >= 6 and snow_stations >= 6
        and rain_dates >= 15 and snow_dates >= 15
    )

    # Mark 1: Score at least 3.0 points above P, 95% CI above 0
    sc_p = score_frame(work, "p_word")
    sc_u = score_frame(work, "u_word")
    score_diff = sc_u["score"] - sc_p["score"]
    lo, hi = bootstrap_score_diff(work, "u_word")
    m1_ok = bool(
        math.isfinite(score_diff) and score_diff >= 3.0
        and math.isfinite(lo) and lo > 0.0
    )

    # Mark 2: Rain and snow shares no more than 2 points lower than P
    rain_diff = sc_u["rain_share"] - sc_p["rain_share"]
    snow_diff = sc_u["snow_share"] - sc_p["snow_share"]
    m2_ok = bool(
        math.isfinite(rain_diff) and rain_diff >= -2.0
        and math.isfinite(snow_diff) and snow_diff >= -2.0
    )

    # Mark 3: Score no lower than P on each of day 1, day 2, day 3
    days_info = {}
    for d in (1, 2, 3):
        sub = work[work["day"] == d] if not work.empty else work
        dp = score_frame(sub, "p_word")
        du = score_frame(sub, "u_word")
        dd = du["score"] - dp["score"]
        days_info[str(d)] = {
            "rows": dp["rows"],
            "rain_rows": dp["rain_rows"],
            "snow_rows": dp["snow_rows"],
            "p_score": dp["score"],
            "u_score": du["score"],
            "diff_points": dd,
            "ok": bool(math.isfinite(dd) and dd >= 0.0),
        }
    m3_ok = all(v["ok"] for v in days_info.values())

    # Mark 4: No station with 20+ rows of each kind loses more than 5 points
    station_diffs: dict[str, dict] = {}
    if not work.empty:
        for cid, g in work.groupby("station"):
            gp = score_frame(g, "p_word")
            if gp["rain_rows"] >= 20 and gp["snow_rows"] >= 20:
                gu = score_frame(g, "u_word")
                station_diffs[str(cid)] = {
                    "name": str(g["station_name"].iloc[0]) if "station_name" in g.columns else str(cid),
                    "rain_rows": gp["rain_rows"],
                    "snow_rows": gp["snow_rows"],
                    "p_score": gp["score"],
                    "u_score": gu["score"],
                    "diff_points": gu["score"] - gp["score"],
                }
    worst_cid = min(station_diffs, key=lambda k: station_diffs[k]["diff_points"]) if station_diffs else None
    worst_diff = station_diffs[worst_cid]["diff_points"] if worst_cid is not None else float("nan")
    m4_ok = all(v["diff_points"] >= -5.0 for v in station_diffs.values())

    # Mark 5: Change precision >= 0.65 (mixed left out)
    cp = change_precision(work, "u_word")
    m5_ok = bool(math.isfinite(cp["precision"]) and cp["precision"] >= 0.65)

    def item(number, name, needed, got, passed, numbers):
        return {
            "number": number,
            "name": name,
            "needed": needed,
            "got": got,
            "pass": bool(passed),
            "numbers": numbers,
        }

    ci_text = f"[{lo:+.2f}, {hi:+.2f}] pts" if math.isfinite(lo) and math.isfinite(hi) else "n/a"
    days_text = ", ".join(
        f"day {d}: {v['diff_points']:+.2f} pts" if math.isfinite(v["diff_points"]) else f"day {d}: n/a"
        for d, v in days_info.items()
    )
    worst_text = (
        f"worst of {len(station_diffs)}: {station_diffs[worst_cid]['name']} ({worst_cid}) {worst_diff:+.2f} pts"
        if worst_cid is not None else "0 stations with 20+ rows of each kind"
    )
    m5_text = (
        f"{cp['changed_to_right']}/{cp['changed_to_right'] + cp['changed_from_right']} "
        f"({100.0 * cp['precision']:.1f}%), {cp['changed_mixed_left_out']} mixed left out"
        if math.isfinite(cp["precision"])
        else f"0/0 (n/a), {cp['changed_mixed_left_out']} mixed left out"
    )

    items = [
        item(
            0, "Enough data",
            "150+ rain and 150+ snow hours, each from 6+ stations and 15+ dates",
            f"rain {n_rain} ({rain_stations} stns, {rain_dates} dates); "
            f"snow {n_snow} ({snow_stations} stns, {snow_dates} dates)",
            m0_ok,
            {
                "rain_rows": n_rain, "snow_rows": n_snow,
                "rain_unique_hours": uniq_rain_hours, "snow_unique_hours": uniq_snow_hours,
                "rain_stations": rain_stations, "snow_stations": snow_stations,
                "rain_dates": rain_dates, "snow_dates": snow_dates,
            },
        ),
        item(
            1, "Score gain",
            "score >= +3.0 pts over P and 95% CI > 0",
            f"{sc_p['score']:.2f} to {sc_u['score']:.2f} ({score_diff:+.2f} pts), 95% CI {ci_text}"
            if math.isfinite(score_diff) else "n/a",
            m1_ok,
            {
                "p_score": sc_p["score"], "u_score": sc_u["score"],
                "diff_points": score_diff, "ci95_low": lo, "ci95_high": hi,
            },
        ),
        item(
            2, "Rain and snow shares",
            "neither rain nor snow share more than 2.0 pts below P",
            f"rain {sc_p['rain_share']:.2f}% to {sc_u['rain_share']:.2f}% ({rain_diff:+.2f} pts); "
            f"snow {sc_p['snow_share']:.2f}% to {sc_u['snow_share']:.2f}% ({snow_diff:+.2f} pts)"
            if math.isfinite(rain_diff) and math.isfinite(snow_diff) else "n/a",
            m2_ok,
            {
                "p_rain_share": sc_p["rain_share"], "u_rain_share": sc_u["rain_share"],
                "rain_diff_points": rain_diff,
                "p_snow_share": sc_p["snow_share"], "u_snow_share": sc_u["snow_share"],
                "snow_diff_points": snow_diff,
            },
        ),
        item(
            3, "Each day ahead",
            "score no lower than P on each of day 1, day 2 and day 3",
            days_text,
            m3_ok,
            days_info,
        ),
        item(
            4, "No station hurt",
            "no station with 20+ rain and 20+ snow rows loses > 5.0 pts",
            worst_text,
            m4_ok,
            {
                "eligible_stations": len(station_diffs),
                "worst_station": worst_cid,
                "worst_diff_points": worst_diff,
                "stations": station_diffs,
            },
        ),
        item(
            5, "Changed words",
            "(changed to right) / (changed to right + changed from right) >= 0.65, mixed left out",
            m5_text,
            m5_ok,
            cp,
        ),
    ]

    if not m0_ok:
        verdict = "TOO LITTLE DATA"
    elif all(m["pass"] for m in items[1:]):
        verdict = "PASS"
    else:
        verdict = "FAIL"
    return {"verdict": verdict, "marks": items}


# --- Report formatting --------------------------------------------------------


def _fmt_pt(val: float | None, signed: bool = False) -> str:
    if val is None or not math.isfinite(val):
        return "n/a"
    return f"{val:+.2f}" if signed else f"{val:.2f}"


def render_development_section(dev_state: dict) -> list[str]:
    base = dev_state["baseline"]
    chosen = dev_state.get("chosen")
    lines = [
        "## Development",
        "",
        f"Baseline P: score {_fmt_pt(base['score'])} (rain {_fmt_pt(base['rain_share'])}%, "
        f"snow {_fmt_pt(base['snow_share'])}%, {base['rain_rows']} rain rows, {base['snow_rows']} snow rows). "
        f"Choice: {chosen or 'none'}.",
        "",
        "Candidate | a | b | Score | Diff (pts) | Rain (%) | Rain diff | Snow (%) | Snow diff | Qualifies",
        ":---|:---|:---|---:|---:|---:|---:|---:|---:|:---",
    ]
    for key, info in dev_state["candidates"].items():
        a_s = temp_cf(info["a"], 1)
        b_s = "never" if info["b"] is None else temp_cf(info["b"], 1)
        mark = " (chosen)" if key == chosen else ""
        lines.append(
            f"{key}{mark} | {a_s} | {b_s} | {_fmt_pt(info['score'])} | {_fmt_pt(info['diff_points'], True)} | "
            f"{_fmt_pt(info['rain_share'])} | {_fmt_pt(info['rain_diff_points'], True)} | "
            f"{_fmt_pt(info['snow_share'])} | {_fmt_pt(info['snow_diff_points'], True)} | "
            f"{'Yes' if info['qualifies'] else 'No'}"
        )
    return lines


def render_results_md(
    dev_state: dict,
    fresh_result: dict | None = None,
    fresh_df: pd.DataFrame | None = None,
    over500_df: pd.DataFrame | None = None,
    kitimat_df: pd.DataFrame | None = None,
    models: list[str] | None = None,
    fresh_excluded: dict[str, int] | None = None,
    stations_meta: dict[str, dict] | None = None,
) -> str:
    chosen = dev_state.get("chosen")
    if fresh_result is None:
        verdict = dev_state.get("verdict", "FAIL")
        lines = [f"# Verdict: {verdict}", ""]
        if chosen is None:
            lines.append("Development chose no candidate. Fresh stations stayed closed.")
            lines.append("")
        else:
            lines.append(f"Development chose {chosen}. Fresh stations not yet opened.")
            lines.append("")
        lines.extend(render_development_section(dev_state))
        lines.extend([
            "",
            "## Limits",
            "",
            "Development stations only (Terrace, Prince Rupert, Stewart, elevation 500 m or less). "
            "No habit fix. One autumn only (1 Oct to 18 Dec 2026). "
            "Weather data by Open-Meteo.com (CC BY 4.0) and ECCC.",
        ])
        return "\n".join(lines) + "\n"

    a, b = CANDIDATES[chosen]
    lines = [
        f"# Verdict: {fresh_result['verdict']}",
        "",
        f"Chosen challenger from development: {chosen} (a = {temp_cf(a, 1)}, "
        f"b = {'never' if b is None else temp_cf(b, 1)}).",
        "",
        "Mark | Needed | Got | Verdict",
        ":---|:---|:---|:---",
    ]
    for m in fresh_result["marks"]:
        lines.append(
            f"{m['number']}. {m['name']} | {m['needed']} | {m['got']} | {'PASS' if m['pass'] else 'FAIL'}"
        )

    work = fresh_df.copy() if fresh_df is not None else pd.DataFrame()
    if not work.empty:
        work["u_word"] = apply_challenger(work, a, b)

    # Report only: each station and day ahead
    lines += [
        "",
        "## Report only: each station and day ahead",
        "",
        "Station | Day | Rain rows | Snow rows | P score | U score | Diff (pts)",
        ":---|---:|---:|---:|---:|---:|---:",
    ]
    if not work.empty:
        for cid, g in work.groupby("station"):
            sname = str(g["station_name"].iloc[0])
            gp, gu = score_frame(g, "p_word"), score_frame(g, "u_word")
            lines.append(
                f"{sname} ({cid}) | All | {gp['rain_rows']} | {gp['snow_rows']} | "
                f"{_fmt_pt(gp['score'])} | {_fmt_pt(gu['score'])} | {_fmt_pt(gu['score'] - gp['score'], True)}"
            )
            for d in (1, 2, 3):
                gd = g[g["day"] == d]
                gdp, gdu = score_frame(gd, "p_word"), score_frame(gd, "u_word")
                lines.append(
                    f"{sname} ({cid}) | {d} | {gdp['rain_rows']} | {gdp['snow_rows']} | "
                    f"{_fmt_pt(gdp['score'])} | {_fmt_pt(gdu['score'])} | {_fmt_pt(gdu['score'] - gdp['score'], True)}"
                )

    # Report only: each model's 925 hPa temperature alone
    lines += [
        "",
        "## Report only: each model's 925 hPa temperature alone",
        "",
        "Model | Rain rows | Snow rows | P score | U score | Diff (pts) | Rain (%) | Snow (%)",
        ":---|---:|---:|---:|---:|---:|---:|---:",
    ]
    pool = models or deterministic_pool()
    if not work.empty:
        for m in pool:
            col = f"m925_{m}"
            if col not in work.columns:
                continue
            sub = work[work[col].notna()].copy()
            if sub.empty:
                lines.append(f"{m} | 0 | 0 | n/a | n/a | n/a | n/a | n/a")
                continue
            sub["m_word"] = [challenger_word(pw, w, a, b) for pw, w in zip(sub["p_word"], sub[col])]
            mp, mu = score_frame(sub, "p_word"), score_frame(sub, "m_word")
            lines.append(
                f"{m} | {mp['rain_rows']} | {mp['snow_rows']} | {_fmt_pt(mp['score'])} | "
                f"{_fmt_pt(mu['score'])} | {_fmt_pt(mu['score'] - mp['score'], True)} | "
                f"{_fmt_pt(mu['rain_share'])} | {_fmt_pt(mu['snow_share'])}"
            )

    # Report only: 12 and 14 Dec 2026 at Kitimat
    lines += [
        "",
        "## Report only: 12 and 14 Dec 2026 at Kitimat",
        "",
    ]
    if kitimat_df is None or kitimat_df.empty:
        lines.append("0 rows for Kitimat on 12 and 14 Dec 2026.")
    else:
        kdf = kitimat_df.copy()
        kdf["u_word"] = apply_challenger(kdf, a, b)
        lines += [
            "Date | Day | Hours | P rain | P mixed | P snow | U rain | U mixed | U snow | "
            "Mean 2m temp | Mean wet-bulb | Mean 925 hPa temp",
            ":---|---:|---:|---:|---:|---:|---:|---:|---:|:---|:---|:---",
        ]
        for (d_str, day), g in kdf.groupby(["date", "day"]):
            lines.append(
                f"{d_str} | {int(day)} | {len(g)} | "
                f"{int((g['p_word'] == 'rain').sum())} | {int((g['p_word'] == 'mixed').sum())} | "
                f"{int((g['p_word'] == 'snow').sum())} | "
                f"{int((g['u_word'] == 'rain').sum())} | {int((g['u_word'] == 'mixed').sum())} | "
                f"{int((g['u_word'] == 'snow').sum())} | "
                f"{temp_cf(float(g['t2m'].mean()))} | {temp_cf(float(g['tw'].mean()))} | "
                f"{temp_cf(float(g['w925'].mean()))}"
            )

    # Report only: all 16 candidates on development
    lines.append("")
    lines.extend(render_development_section(dev_state))

    # Report only: score with stations above 500 m
    lines += [
        "",
        "## Report only: score with stations above 500 m",
        "",
    ]
    over_meta = [
        m for m in (stations_meta or {}).values()
        if m.get("group") == "fresh" and m.get("over_500m")
    ]
    if not over_meta:
        lines.append("0 fresh stations had elevation above 500 m (1,640 ft).")
    else:
        listed = ", ".join(f"{m['name']} ({m['id']}, {m['elevation_m']:.1f} m)" for m in over_meta)
        lines.append(f"Fresh stations above 500 m: {listed}.")
        lines.append("")
        lines += [
            "Subset | Rain rows | Snow rows | P score | U score | Diff (pts)",
            ":---|---:|---:|---:|---:|---:",
        ]
        odf = over500_df.copy() if over500_df is not None else pd.DataFrame()
        if not odf.empty:
            odf["u_word"] = apply_challenger(odf, a, b)
        both = pd.concat([work, odf], ignore_index=True) if not odf.empty else work
        for label, sub in (("Stations above 500 m only", odf), ("Fresh stations including above 500 m", both)):
            sp, su = score_frame(sub, "p_word"), score_frame(sub, "u_word")
            lines.append(
                f"{label} | {sp['rain_rows']} | {sp['snow_rows']} | "
                f"{_fmt_pt(sp['score'])} | {_fmt_pt(su['score'])} | {_fmt_pt(su['score'] - sp['score'], True)}"
            )

    # Excluded weather word counts
    if fresh_excluded:
        lines += [
            "",
            "## Report only: excluded fresh truth hours",
            "",
            "Category | Hours",
            ":---|---:",
        ]
        for k, v in fresh_excluded.items():
            lines.append(f"{k} | {v}")

    lines += [
        "",
        "## Limits",
        "",
        "One autumn only (1 Oct to 18 Dec 2026) and BC stations only, elevation 500 m (1,640 ft) or less. "
        "No habit fix for P or U. Near-freezing filter keeps station temperatures from "
        f"{temp_cf(TEMP_MIN_C)} to {temp_cf(TEMP_MAX_C)}. "
        "Block bootstrap keeps 3-day blocks from 1 Oct 2026 together across stations "
        "(1,000 draws, numpy default_rng(0), 2.5 and 97.5 percentiles). "
        "Temperature differences in F are C x 1.8 with no +32 offset. "
        "Decisions use unrounded values.",
        "",
        "Weather data by Open-Meteo.com (CC BY 4.0) and ECCC.",
    ]
    return "\n".join(lines) + "\n"


# --- Runners: --develop and --fresh -------------------------------------------


def _load_stations_meta(truth_dir: Path) -> dict[str, dict]:
    meta_path = truth_dir / "stations.json"
    if not meta_path.exists():
        raise FileNotFoundError(f"missing {meta_path}; run --fetch-truth first")
    return json.loads(meta_path.read_text())


def run_develop(
    truth_dir: Path | None = None,
    models_dir: Path | None = None,
    out_dir: Path | None = None,
    cache_dir: Path | None = None,
    models: list[str] | None = None,
) -> dict:
    """Open development stations only, evaluate 16 candidates, write development.json and report."""
    tdir = TRUTH_DIR if truth_dir is None else truth_dir
    mdir = MODELS_DIR if models_dir is None else models_dir
    odir = OUT if out_dir is None else out_dir
    cdir = CACHE if cache_dir is None else cache_dir
    odir.mkdir(parents=True, exist_ok=True)
    cdir.mkdir(parents=True, exist_ok=True)

    meta = _load_stations_meta(tdir)
    pool = deterministic_pool() if models is None else list(models)

    dev_used = [
        cid for cid in DEV_STATIONS
        if cid in meta and not meta[cid].get("over_500m", False)
    ]
    dev_over = [
        cid for cid in DEV_STATIONS
        if cid in meta and meta[cid].get("over_500m", False)
    ]

    # Strictly passes ONLY development station IDs; fresh station truth files are never opened.
    dev_df, excluded = build_rows(dev_used, meta, tdir, mdir, pool)
    dev_df.to_csv(cdir / "development_rows.csv", index=False)

    chosen, baseline, candidates_info = choose_candidate(dev_df)
    a_val, b_val = CANDIDATES[chosen] if chosen is not None else (None, None)
    verdict = "PENDING" if chosen is not None else "FAIL"

    dev_state = {
        **fingerprints(),
        "verdict": verdict,
        "chosen": chosen,
        "a": a_val,
        "b": b_val,
        "stations_used": dev_used,
        "stations_over_500m": dev_over,
        "excluded_counts": excluded,
        "baseline": baseline,
        "candidates": candidates_info,
    }
    _atomic_write_text(odir / "development.json", json.dumps(_clean_json(dev_state), indent=2, allow_nan=False) + "\n")
    _atomic_write_text(odir / "results.md", render_results_md(dev_state))
    if chosen is None:
        fail_state = {
            **fingerprints(),
            "verdict": "FAIL",
            "chosen": None,
            "reason": "No development candidate beat P within guardrails; fresh stations stayed closed.",
            "marks": [],
        }
        _atomic_write_text(odir / "verdict.json", json.dumps(_clean_json(fail_state), indent=2, allow_nan=False) + "\n")
    print(f"develop: {verdict} (chosen={chosen}, rows={len(dev_df)})")
    return dev_state


def run_fresh(
    again: bool = False,
    truth_dir: Path | None = None,
    models_dir: Path | None = None,
    out_dir: Path | None = None,
    cache_dir: Path | None = None,
    models: list[str] | None = None,
) -> dict:
    """Evaluate the chosen development candidate once on fresh stations."""
    tdir = TRUTH_DIR if truth_dir is None else truth_dir
    mdir = MODELS_DIR if models_dir is None else models_dir
    odir = OUT if out_dir is None else out_dir
    cdir = CACHE if cache_dir is None else cache_dir
    odir.mkdir(parents=True, exist_ok=True)
    cdir.mkdir(parents=True, exist_ok=True)

    marker = cdir / "opened"
    if marker.exists() and not again:
        raise SystemExit("Fresh already opened; pass --again to rerun")

    dev_path = odir / "development.json"
    if not dev_path.exists():
        raise SystemExit("development.json not found; run --develop first")
    dev_state = json.loads(dev_path.read_text())
    chosen = dev_state.get("chosen")
    if chosen not in CANDIDATES:
        raise SystemExit("Development chose no candidate; fresh stations stay closed")

    meta = _load_stations_meta(tdir)
    pool = deterministic_pool() if models is None else list(models)
    a_val, b_val = CANDIDATES[chosen]

    fresh_used = [
        cid for cid in FRESH_STATIONS
        if cid in meta and not meta[cid].get("over_500m", False)
    ]
    fresh_over = [
        cid for cid in FRESH_STATIONS
        if cid in meta and meta[cid].get("over_500m", False)
    ]

    fresh_df, fresh_excluded = build_rows(fresh_used, meta, tdir, mdir, pool)
    fresh_df.to_csv(cdir / "fresh_rows.csv", index=False)

    over500_df = pd.DataFrame()
    if fresh_over:
        over500_df, _ = build_rows(fresh_over, meta, tdir, mdir, pool)

    kitimat_df = build_kitimat_rows(mdir, pool)
    result = evaluate_marks(fresh_df, a_val, b_val)

    verdict_state = {
        **fingerprints(),
        "verdict": result["verdict"],
        "chosen": chosen,
        "a": a_val,
        "b": b_val,
        "rows": int(len(fresh_df)),
        "stations_used": fresh_used,
        "stations_over_500m": fresh_over,
        "excluded_counts": fresh_excluded,
        "marks": result["marks"],
    }
    _atomic_write_text(
        odir / "verdict.json",
        json.dumps(_clean_json(verdict_state), indent=2, allow_nan=False) + "\n",
    )
    _atomic_write_text(
        odir / "results.md",
        render_results_md(
            dev_state=dev_state,
            fresh_result=result,
            fresh_df=fresh_df,
            over500_df=over500_df,
            kitimat_df=kitimat_df,
            models=pool,
            fresh_excluded=fresh_excluded,
            stations_meta=meta,
        ),
    )
    marker.touch()
    print(f"fresh: {result['verdict']} (chosen={chosen}, rows={len(fresh_df)})")
    return verdict_state


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fetch-truth", action="store_true")
    mode.add_argument("--fetch-models", action="store_true")
    mode.add_argument("--develop", action="store_true")
    mode.add_argument("--fresh", action="store_true")
    parser.add_argument("--base", type=replay.local_url, default="http://127.0.0.1:8080")
    parser.add_argument("--again", action="store_true")
    args = parser.parse_args(argv)

    if args.fetch_truth:
        fetch_truth(again=args.again)
    elif args.fetch_models:
        fetch_models(base=args.base)
    elif args.develop:
        run_develop()
    else:
        run_fresh(again=args.again)
    return 0


if __name__ == "__main__":
    sys.exit(main())
