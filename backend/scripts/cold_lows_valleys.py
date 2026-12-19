"""Offline coastal mountain valleys cold-nights test registered in
docs/research/cold_lows/PREREGISTRATION_VALLEYS.md."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

SCRIPT = Path(__file__).resolve()
sys.path.insert(0, str(SCRIPT.parent))
import cold_lows as cl
from wxc import openmeteo as om

sd = cl.v2.sd

ROOT = cl.ROOT
OUT = cl.OUT
REG = OUT / "PREREGISTRATION_VALLEYS.md"
BASE_REG = cl.REG
RESULT = OUT / "results_valleys.md"
STATE = OUT / "verdict_valleys.json"
CACHE = ROOT / "data/cache/cold_lows_valleys"
MAP_FILE = CACHE / "map.json"
SEEN_CSV = cl.CACHE / "seen.csv"

USER_AGENT = "weather-research"
ELEVATION_URL = "http://127.0.0.1:8080/v1/elevation"
ELEVATION_BATCH = 100
RING_BEARINGS = tuple(range(0, 360, 15))
RING_DISTANCES_KM = (4.0, 6.0, 8.0, 10.0)
MAX_VALLEY_FLOOR_M = 250.0
MIN_HIGH_GROUND_M = 900.0
M_TO_FT = 3.28084

VARIABLES = ("temperature_2m",)
FRESH_STATIONS = {
    "1060844": "Bella Coola Airport",
    "1086082": "Pemberton CS",
    "1113543": "Hope Airport",
    "1100119": "Agassiz RCS",
}
SEEN_VALLEYS = {
    "kitimat": "Kitimat",
    "squamish": "Squamish",
    "terrace a": "Terrace A",
}
WINTER_MONTHS = {11, 12, 1, 2, 3}

_last_eccc = [float("-inf")]


class RateLimitedError(RuntimeError):
    """Raised immediately on HTTP 429 so --fetch stops without retrying."""


def http_get_json(url: str, timeout: float = 60.0) -> dict:
    """Single HTTP GET with the research User-Agent; raises RateLimitedError on HTTP 429."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise RateLimitedError(f"HTTP 429 on {url}") from e
        raise


def eccc_get(url: str, fetcher=http_get_json, clock=time.monotonic, pause=time.sleep) -> dict:
    """One ECCC GeoMet request, spaced at least sd.ECCC_GAP_S apart, stopping on HTTP 429."""
    wait = _last_eccc[0] + sd.ECCC_GAP_S - clock()
    if wait > 0:
        pause(wait)
    _last_eccc[0] = clock()
    return fetcher(url)


def cached_json(path: Path, fetch) -> tuple[dict, bool]:
    """Load JSON from path if present; otherwise call fetch(), save it, and return (data, True)."""
    if path.exists():
        return json.loads(path.read_text()), False
    data = fetch()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return data, True


def bc_stations(fetcher=http_get_json, clock=time.monotonic, pause=time.sleep) -> dict[str, dict]:
    """ECCC BC climate station metadata, cached under CACHE/eccc/stations_bc.json."""
    q = {
        "f": "json",
        "PROV_STATE_TERR_CODE": "BC",
        "limit": 5000,
        "skipGeometry": "true",
        "properties": (
            "CLIMATE_IDENTIFIER,STATION_NAME,LATITUDE,LONGITUDE,ELEVATION,"
            "HAS_HOURLY_DATA,HLY_LAST_DATE,DLY_LAST_DATE,STATION_TYPE,"
            "ENG_STN_OPERATOR_ACRONYM,TIMEZONE"
        ),
    }
    url = f"{sd.ECCC}/climate-stations/items?" + urllib.parse.urlencode(q)
    d, _ = cached_json(
        CACHE / "eccc" / "stations_bc.json",
        lambda: eccc_get(url, fetcher=fetcher, clock=clock, pause=pause),
    )
    return {f["properties"]["CLIMATE_IDENTIFIER"]: f["properties"] for f in d["features"]}


# --- Map check (--map) --------------------------------------------------------

def destination_point(lat_deg: float, lon_deg: float, bearing_deg: float, distance_km: float) -> tuple[float, float]:
    """Spherical Earth destination point from (lat_deg, lon_deg) at bearing_deg and distance_km."""
    r_km = 6371.0
    lat1 = math.radians(lat_deg)
    lon1 = math.radians(lon_deg)
    brng = math.radians(bearing_deg)
    ang = distance_km / r_km
    sin_lat2 = math.sin(lat1) * math.cos(ang) + math.cos(lat1) * math.sin(ang) * math.cos(brng)
    lat2 = math.asin(max(-1.0, min(1.0, sin_lat2)))
    y = math.sin(brng) * math.sin(ang) * math.cos(lat1)
    x = math.cos(ang) - math.sin(lat1) * math.sin(lat2)
    lon2 = lon1 + math.atan2(y, x)
    lon2_deg = (math.degrees(lon2) + 540.0) % 360.0 - 180.0
    return round(math.degrees(lat2), 6), round(lon2_deg, 6)


def sample_points(lat: float, lon: float) -> list[tuple[float, float]]:
    """Station point followed by 24 bearings at 4, 6, 8 and 10 km (97 points total)."""
    pts = [(round(float(lat), 6), round(float(lon), 6))]
    for dist_km in RING_DISTANCES_KM:
        for bearing in RING_BEARINGS:
            pts.append(destination_point(lat, lon, bearing, dist_km))
    return pts


def fetch_elevations(
    points: list[tuple[float, float]],
    base_url: str = ELEVATION_URL,
    fetcher=http_get_json,
) -> list[float]:
    """Query elevation service in batches of at most ELEVATION_BATCH (100) points."""
    out: list[float] = []
    for i in range(0, len(points), ELEVATION_BATCH):
        chunk = points[i : i + ELEVATION_BATCH]
        q = urllib.parse.urlencode({
            "latitude": ",".join(f"{lat:.6f}" for lat, _ in chunk),
            "longitude": ",".join(f"{lon:.6f}" for _, lon in chunk),
        })
        reply = fetcher(f"{base_url}?{q}")
        elevs = reply.get("elevation")
        if not isinstance(elevs, list) or len(elevs) != len(chunk):
            raise ValueError(f"Expected {len(chunk)} elevations, got {elevs!r}")
        out.extend(float(v) if v is not None else float("nan") for v in elevs)
    return out


def check_station_map(
    cid: str,
    name: str,
    lat: float,
    lon: float,
    eccc_elev: float | None,
    elevations: list[float],
) -> dict:
    """Apply the pre-registered height rule using elevation-model heights."""
    station_m = float(elevations[0]) if elevations and elevations[0] is not None else float("nan")
    finite = [float(v) for v in elevations if v is not None and np.isfinite(v)]
    max_m = max(finite) if finite else float("nan")
    high_ground_m = (max_m - station_m) if np.isfinite(station_m) and np.isfinite(max_m) else float("nan")
    # AMBIGUITY NOTE: Registration says "valley floor at 250 m (820 ft) or lower ...
    # The script first checks the height rule with an elevation model". Literal reading
    # checks the elevation-model height at the station point (station_m <= 250 m);
    # ECCC station metadata elevation is also recorded below.
    valley_floor_ok = bool(np.isfinite(station_m) and station_m <= MAX_VALLEY_FLOOR_M)
    high_ground_ok = bool(np.isfinite(high_ground_m) and high_ground_m >= MIN_HIGH_GROUND_M)
    return {
        "climate_id": cid,
        "name": name,
        "lat": float(lat),
        "lon": float(lon),
        "eccc_elevation_m": None if eccc_elev is None else float(eccc_elev),
        "station_elevation_m": station_m,
        "max_elevation_m": max_m,
        "high_ground_m": high_ground_m,
        "n_points": int(len(elevations)),
        "valley_floor_ok": valley_floor_ok,
        "high_ground_ok": high_ground_ok,
        "passes": bool(valley_floor_ok and high_ground_ok),
    }


def run_map(
    fetcher=http_get_json,
    base_url: str = ELEVATION_URL,
    clock=time.monotonic,
    pause=time.sleep,
) -> dict:
    """Check elevation rule for the four fresh stations and write CACHE/map.json."""
    meta = bc_stations(fetcher=fetcher, clock=clock, pause=pause)
    stations_out = {}
    for cid, name in FRESH_STATIONS.items():
        if cid not in meta:
            raise ValueError(f"Station {cid} ({name}) not found in ECCC BC station list")
        lat, lon, eccc_elev = sd.point_of(cid, meta)
        pts = sample_points(lat, lon)
        elevs = fetch_elevations(pts, base_url=base_url, fetcher=fetcher)
        rec = check_station_map(cid, name, lat, lon, eccc_elev, elevs)
        stations_out[cid] = rec
        status = "PASS" if rec["passes"] else "DROP"
        print(
            f"{cid} {name}: station {height_mf(rec['station_elevation_m'])}, "
            f"high ground {height_mf(rec['high_ground_m'])} -> {status}"
        )
    payload = {
        "elevation_url": base_url,
        "max_valley_floor_m": MAX_VALLEY_FLOOR_M,
        "min_high_ground_m": MIN_HIGH_GROUND_M,
        "bearings": list(RING_BEARINGS),
        "distances_km": list(RING_DISTANCES_KM),
        "stations": stations_out,
    }
    MAP_FILE.parent.mkdir(parents=True, exist_ok=True)
    MAP_FILE.write_text(json.dumps(cl._clean_json(payload), indent=2, allow_nan=False) + "\n")
    return payload


# --- Plan & Fetch (--plan, --fetch --max-weight N) ----------------------------

def openmeteo_weight(n_vars: int, a: dt.date, b: dt.date, n_models: int = 1) -> float:
    """Open-Meteo weighted call cost: max(1, variables/10) x max(1, days/14),
    variables counted once per model."""
    days = (b - a).days + 1
    total_vars = n_vars * n_models
    return max(1.0, total_vars / 10.0) * max(1.0, days / 14.0)


def eccc_daily_path(cid: str) -> Path:
    return CACHE / "eccc" / f"daily_{cid}.json"


def om_path(cid: str, winter: str, model: str) -> Path:
    return CACHE / "om" / cid / f"{winter}_{model}.json"


def fetch_plan(stations=None) -> list[tuple[str, str, str, dt.date, dt.date]]:
    """Planned Open-Meteo Previous Runs calls, using snow_depth spans and pool."""
    ids = list(FRESH_STATIONS) if stations is None else list(stations)
    return sd.plan(ids)


def plan_summary(stations=None) -> dict:
    """Compute call count and weighted cost of --fetch without making any network call."""
    items = fetch_plan(stations)
    n_vars = len(VARIABLES) * len(sd.LEADS)
    total_weight = 0.0
    remaining_weight = 0.0
    remaining_calls = 0
    per_station: dict[str, dict] = {}
    for cid, w, m, a, b in items:
        wt = openmeteo_weight(n_vars, a, b, n_models=1)
        total_weight += wt
        st = per_station.setdefault(
            cid,
            {
                "name": FRESH_STATIONS.get(cid, cid),
                "calls": 0,
                "weight": 0.0,
                "remaining_calls": 0,
                "remaining_weight": 0.0,
            },
        )
        st["calls"] += 1
        st["weight"] += wt
        if not om_path(cid, w, m).exists():
            remaining_calls += 1
            remaining_weight += wt
            st["remaining_calls"] += 1
            st["remaining_weight"] += wt
    return {
        "variables_per_model": n_vars,
        "total_calls": len(items),
        "total_weight": total_weight,
        "remaining_calls": remaining_calls,
        "remaining_weight": remaining_weight,
        "per_station": per_station,
    }


def run_plan() -> dict:
    """Print the weighted call cost of --fetch and make no network call."""
    s = plan_summary()
    print(f"Open-Meteo Previous Runs plan (temperature_2m, leads 1 to 5, {len(sd.POOL)} models):")
    for cid, info in s["per_station"].items():
        print(
            f"  {cid} {info['name']}: {info['calls']} calls, weight {info['weight']:.2f} "
            f"(remaining: {info['remaining_calls']} calls, weight {info['remaining_weight']:.2f})"
        )
    print(
        f"Total: {s['total_calls']} calls, weight {s['total_weight']:.2f} "
        f"(remaining: {s['remaining_calls']} calls, weight {s['remaining_weight']:.2f})"
    )
    return s


def eccc_daily_url(cid: str) -> str:
    a, b = sd.FETCH_SPAN
    q = {
        "f": "json",
        "CLIMATE_IDENTIFIER": cid,
        "datetime": f"{a}/{b}",
        "limit": 5000,
        "sortby": "LOCAL_DATE",
        "skipGeometry": "true",
        "properties": "LOCAL_DATE,TOTAL_SNOW,TOTAL_PRECIPITATION,MAX_TEMPERATURE,MIN_TEMPERATURE,SNOW_ON_GROUND",
    }
    return f"{sd.ECCC}/climate-daily/items?" + urllib.parse.urlencode(q)


def run_fetch(
    max_weight: float,
    fetcher=http_get_json,
    clock=time.monotonic,
    pause=time.sleep,
) -> dict:
    """Fetch ECCC daily truth and Open-Meteo Previous Runs temperature_2m for the four fresh stations.
    Skips saved files, makes at most one request at a time, stops before passing max_weight,
    and stops immediately on HTTP 429."""
    status = {
        "eccc_fetched": 0,
        "eccc_skipped": 0,
        "om_fetched": 0,
        "om_skipped": 0,
        "spent_weight": 0.0,
        "stopped_reason": None,
    }
    try:
        meta = bc_stations(fetcher=fetcher, clock=clock, pause=pause)
    except RateLimitedError as e:
        status["stopped_reason"] = "http_429"
        print(f"Stopped on HTTP 429 while fetching ECCC station list: {e}")
        return status

    for cid in FRESH_STATIONS:
        path = eccc_daily_path(cid)
        if path.exists():
            status["eccc_skipped"] += 1
            continue
        try:
            cached_json(
                path,
                lambda c=cid: eccc_get(eccc_daily_url(c), fetcher=fetcher, clock=clock, pause=pause),
            )
            status["eccc_fetched"] += 1
        except RateLimitedError as e:
            status["stopped_reason"] = "http_429"
            print(f"Stopped on HTTP 429 while fetching ECCC daily for {cid}: {e}")
            return status

    n_vars = len(VARIABLES) * len(sd.LEADS)
    for cid, w, m, a, b in fetch_plan():
        path = om_path(cid, w, m)
        if path.exists():
            status["om_skipped"] += 1
            continue
        wt = openmeteo_weight(n_vars, a, b, n_models=1)
        if status["spent_weight"] + wt > max_weight:
            status["stopped_reason"] = "max_weight"
            print(
                f"Stopped before passing max_weight {max_weight:.2f} "
                f"(spent {status['spent_weight']:.2f}, next call {wt:.2f})"
            )
            break
        lat, lon, elev = sd.point_of(cid, meta)
        url = om.previous_runs_url(
            lat,
            lon,
            elev,
            sd.DOCS_IDS.get(m, m),
            a.isoformat(),
            b.isoformat(),
            leads=sd.LEADS,
            variables=VARIABLES,
        )
        try:
            data = fetcher(url)
        except RateLimitedError as e:
            status["stopped_reason"] = "http_429"
            print(f"Stopped on HTTP 429 on {cid} {w} {m}: {e}")
            break
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
        status["om_fetched"] += 1
        status["spent_weight"] += wt

    print(
        f"Fetch summary: ECCC fetched {status['eccc_fetched']} (skipped {status['eccc_skipped']}), "
        f"Open-Meteo fetched {status['om_fetched']} (skipped {status['om_skipped']}), "
        f"weight {status['spent_weight']:.2f}/{max_weight:.2f}"
        + (f", stopped: {status['stopped_reason']}" if status["stopped_reason"] else "")
    )
    return status


# --- Scoring (--fresh) --------------------------------------------------------

def load_map() -> dict:
    if not MAP_FILE.exists():
        raise SystemExit(f"Map check file missing ({MAP_FILE}); run --map first")
    return json.loads(MAP_FILE.read_text())


def cached_complete(cid: str) -> bool:
    return eccc_daily_path(cid).exists() and all(
        om_path(c, w, m).exists() for c, w, m, *_ in sd.plan([cid])
    )


def load_models(cid: str) -> dict[str, dict[int, pd.DataFrame]]:
    """Every model's daily temperature values at one station, both winters joined."""
    models: dict[str, dict[int, list]] = {}
    for w in sd.WINTERS:
        for m in sd.POOL:
            p = om_path(cid, w, m)
            if not p.exists():
                continue
            for lead, d in sd.model_daily(json.loads(p.read_text())).items():
                models.setdefault(m, {}).setdefault(lead, []).append(d)
    return {
        m: {lead: pd.concat(v).sort_index().groupby(level=0).last() for lead, v in ls.items()}
        for m, ls in models.items()
    }


def fresh_rows(kept_ids: list[str]) -> pd.DataFrame:
    """Collect winter rows for the kept fresh stations only."""
    parts = []
    for cid in kept_ids:
        if not cached_complete(cid):
            raise ValueError(f"Incomplete cache at {cid}")
        obs = sd.parse_station(json.loads(eccc_daily_path(cid).read_text()))
        parts.append(cl.winter_rows(FRESH_STATIONS[cid], obs, load_models(cid)))
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=cl.ROW_COLS)


def load_seen_valleys(path: Path | None = None) -> pd.DataFrame | None:
    """Load Kitimat, Squamish and Terrace A from cold_lows seen.csv, winter months (Nov to Mar) only."""
    target = SEEN_CSV if path is None else path
    if not target.exists():
        return None
    df = pd.read_csv(target, parse_dates=["date"])
    if df.empty:
        return df
    key = df["place"].astype(str).str.strip().str.lower()
    mask = key.isin(SEEN_VALLEYS) & df["date"].dt.month.isin(WINTER_MONTHS)
    out = df.loc[mask].copy()
    out["place"] = key.loc[mask].map(SEEN_VALLEYS)
    return out.reset_index(drop=True)


def marks(frame: pd.DataFrame) -> dict:
    """Evaluate pass marks 0 to 7 per PREREGISTRATION_VALLEYS.md."""
    base = cl.marks(frame)
    items = [dict(m) for m in base["marks"]]

    # Mark 0: same as PREREGISTRATION.md except 3+ stations in place of 6+.
    m0_num = items[0]["numbers"]
    n_acted = int(m0_num["rows"])
    n_dates = int(m0_num["dates"])
    n_stations = int(m0_num["stations"])
    m0_ok = n_acted >= 300 and n_dates >= 40 and n_stations >= 3
    items[0] = {
        "number": 0,
        "name": "Enough data",
        "needed": "300+ freezing rows with B > 0, 40+ dates, 3+ stations",
        "got": f"{n_acted} rows, {n_dates} dates, {n_stations} stations",
        "pass": bool(m0_ok),
        "numbers": {"rows": n_acted, "dates": n_dates, "stations": n_stations},
    }

    # Mark 6: no fresh station more than 3% worse, and at least three quarters of them better.
    # AMBIGUITY NOTE: PREREGISTRATION_VALLEYS.md replaces mark 6 with "no fresh station more
    # than 3% worse, and at least three quarters of them better" without repeating the 30-row
    # minimum from PREREGISTRATION.md. Literal reading counts every kept fresh station with
    # freezing rows (len > 0).
    a = frame.copy()
    freezing = a[a["raw"] < 0] if not a.empty else a
    by_station = {s: g for s, g in freezing.groupby("place") if len(g) > 0} if not freezing.empty else {}
    station_changes = {s: cl.pct_change(g) for s, g in by_station.items()}
    n_total = len(by_station)
    n_better = sum(
        1 for g in by_station.values()
        if np.isfinite(cl.mae(g, "shipped")) and cl.mae(g, "eased") < cl.mae(g, "shipped")
    )
    none_worse_3 = n_total > 0 and all(
        np.isfinite(cl.mae(g, "shipped")) and cl.mae(g, "eased") <= 1.03 * cl.mae(g, "shipped")
        for g in by_station.values()
    )
    three_quarters_better = n_total > 0 and (4 * n_better >= 3 * n_total)
    m6_ok = bool(none_worse_3 and three_quarters_better)
    worst_station = max(station_changes, key=station_changes.get) if station_changes else None
    worst_change = station_changes[worst_station] if worst_station is not None else float("nan")
    m6_got = (
        f"{n_better} of {n_total} better, worst: {worst_station} {worst_change:+.2f}%"
        if worst_station is not None
        else "0 stations with freezing rows"
    )
    items[6] = {
        "number": 6,
        "name": "No station hurt",
        "needed": "no fresh station more than 3% worse on freezing rows, and at least 3/4 better",
        "got": m6_got,
        "pass": m6_ok,
        "numbers": {
            "stations_scored": n_total,
            "stations_better": n_better,
            "worst_station": worst_station,
            "worst_change_pct": worst_change,
            "stations": station_changes,
        },
    }

    if not m0_ok:
        verdict = "TOO LITTLE DATA"
    elif all(m["pass"] for m in items[1:]):
        verdict = "PASS"
    else:
        verdict = "FAIL"
    return {"verdict": verdict, "marks": items}


def height_mf(m: float | None) -> str:
    if m is None or not np.isfinite(m):
        return "n/a"
    return f"{m:.0f} m ({m * M_TO_FT:.0f} ft)"


def _station_table_row(label: str, group: str, g: pd.DataFrame) -> str:
    fg = g[g["raw"] < 0]
    chg = cl.pct_change(fg)
    chg_s = f"{chg:+.2f}%" if np.isfinite(chg) else "n/a"
    return (
        f"{label} | {group} | {len(fg):,} | {cl.diff_cf(cl.mae(fg, 'shipped'))} | "
        f"{cl.diff_cf(cl.mae(fg, 'eased'))} | {chg_s} | "
        f"{cl.diff_cf(cl.bias(fg, 'shipped'), signed=True)} | "
        f"{cl.diff_cf(cl.bias(fg, 'eased'), signed=True)} | "
        f"{len(g):,} | {cl.diff_cf(cl.mae(g, 'shipped'))} | {cl.diff_cf(cl.mae(g, 'eased'))}"
    )


def report(
    result: dict,
    a: pd.DataFrame,
    seen_df: pd.DataFrame | None = None,
    map_data: dict | None = None,
) -> str:
    """Build docs/research/cold_lows/results_valleys.md."""
    lines = [
        f"# Verdict: {result['verdict']}",
        "",
        "Mark | Needed | Got | Verdict",
        ":---|:---|:---|:---",
    ]
    for m in result["marks"]:
        lines.append(
            f"{m['number']}. {m['name']} | {m['needed']} | {m['got']} | {'PASS' if m['pass'] else 'FAIL'}"
        )

    if map_data is not None:
        lines += [
            "",
            "## Report only: map height check",
            "",
            "Station | DEM elevation | ECCC elevation | Max within 10 km | High ground | Status",
            ":---|---:|---:|---:|---:|:---",
        ]
        for cid, name in FRESH_STATIONS.items():
            rec = map_data.get("stations", {}).get(cid)
            if not rec:
                lines.append(f"{name} ({cid}) | n/a | n/a | n/a | n/a | MISSING")
                continue
            lines.append(
                f"{name} ({cid}) | {height_mf(rec.get('station_elevation_m'))} | "
                f"{height_mf(rec.get('eccc_elevation_m'))} | "
                f"{height_mf(rec.get('max_elevation_m'))} | "
                f"{height_mf(rec.get('high_ground_m'))} | "
                f"{'KEPT' if rec.get('passes') else 'DROPPED'}"
            )

    lines += [
        "",
        "## Report only: each station (fresh and seen)",
        "",
        "Station | Group | Freezing rows | Shipped MAE (freezing) | Eased MAE (freezing) | Change | "
        "Shipped bias (freezing) | Eased bias (freezing) | All rows | Shipped MAE (all) | Eased MAE (all)",
        ":---|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:",
    ]
    if not a.empty:
        for name, g in a.groupby("place"):
            lines.append(_station_table_row(name, "fresh", g))
    if seen_df is not None and not seen_df.empty:
        for place in ("Kitimat", "Squamish", "Terrace A"):
            g = seen_df[seen_df["place"] == place]
            if not g.empty:
                lines.append(_station_table_row(place, "seen (Nov to Mar)", g))
    else:
        lines += [
            "",
            "Seen rows file (`data/cache/cold_lows/seen.csv`) not present when this report was written.",
        ]

    freezing = a[a["raw"] < 0] if not a.empty else a
    acted = a[(a["raw"] < 0) & (a["raw"] > a["shipped"])] if not a.empty else a
    shift_all = a["eased"] - a["shipped"] if not a.empty else pd.Series(dtype=float)
    shift_frz = freezing["eased"] - freezing["shipped"] if not freezing.empty else pd.Series(dtype=float)
    shift_act = acted["eased"] - acted["shipped"] if not acted.empty else pd.Series(dtype=float)

    lines += [
        "",
        "## Report only: pooled all rows (fresh)",
        "",
        "Subset | Rows | Shipped MAE | Eased MAE | Change | Shipped RMS | Eased RMS | Shipped bias | Eased bias",
        ":---|---:|---:|---:|---:|---:|---:|---:|---:",
    ]
    for label, g in [("All rows", a), ("Freezing rows (R < 0 C / 32 F)", freezing)]:
        chg = cl.pct_change(g)
        chg_s = f"{chg:+.2f}%" if np.isfinite(chg) else "n/a"
        lines.append(
            f"{label} | {len(g):,} | {cl.diff_cf(cl.mae(g, 'shipped'))} | {cl.diff_cf(cl.mae(g, 'eased'))} | "
            f"{chg_s} | {cl.diff_cf(cl.rms(g, 'shipped'))} | {cl.diff_cf(cl.rms(g, 'eased'))} | "
            f"{cl.diff_cf(cl.bias(g, 'shipped'), signed=True)} | {cl.diff_cf(cl.bias(g, 'eased'), signed=True)}"
        )

    lines += [
        "",
        "## Report only: each lead (fresh)",
        "",
        "Lead | Freezing rows | Shipped MAE (freezing) | Eased MAE (freezing) | Change | "
        "Shipped bias (freezing) | Eased bias (freezing) | All rows | Shipped MAE (all) | Eased MAE (all)",
        ":---|---:|---:|---:|---:|---:|---:|---:|---:|---:",
    ]
    if not a.empty:
        for lead, g in a.groupby("lead"):
            fg = g[g["raw"] < 0]
            chg = cl.pct_change(fg)
            chg_s = f"{chg:+.2f}%" if np.isfinite(chg) else "n/a"
            lines.append(
                f"{int(lead)} | {len(fg):,} | {cl.diff_cf(cl.mae(fg, 'shipped'))} | "
                f"{cl.diff_cf(cl.mae(fg, 'eased'))} | {chg_s} | "
                f"{cl.diff_cf(cl.bias(fg, 'shipped'), signed=True)} | "
                f"{cl.diff_cf(cl.bias(fg, 'eased'), signed=True)} | "
                f"{len(g):,} | {cl.diff_cf(cl.mae(g, 'shipped'))} | {cl.diff_cf(cl.mae(g, 'eased'))}"
            )

    lines += [
        "",
        f"## Report only: nights of {cl.temp_cf(-10.0)} or lower (fresh)",
        "",
        "Subset | Rows | Shipped MAE | Eased MAE | Change | Shipped bias | Eased bias",
        ":---|---:|---:|---:|---:|---:|---:",
        cl._summary_row(f"Station low <= {cl.temp_cf(-10.0)}", a[a["low"] <= -10.0] if not a.empty else a),
        cl._summary_row(f"Shipped low <= {cl.temp_cf(-10.0)}", a[a["shipped"] <= -10.0] if not a.empty else a),
    ]

    share_all = (len(acted) / len(a)) if len(a) else float("nan")
    share_frz = (len(acted) / len(freezing)) if len(freezing) else float("nan")
    lines += [
        "",
        "## Report only: rule activity (fresh)",
        "",
        f"- Acted rows (R < 0 C and B > 0): {len(acted):,} of {len(a):,} all rows ({100 * share_all:.2f}%)"
        if np.isfinite(share_all)
        else "- Acted rows: 0 of 0 all rows",
        f"- Share of freezing rows acted on: {len(acted):,} of {len(freezing):,} ({100 * share_frz:.2f}%)"
        if np.isfinite(share_frz)
        else "- Share of freezing rows acted on: 0 of 0",
        f"- Mean adjustment on acted rows (eased minus shipped): "
        f"{cl.diff_cf(float(shift_act.mean()), signed=True) if len(acted) else 'n/a'}",
        f"- Median adjustment on acted rows: "
        f"{cl.diff_cf(float(shift_act.median()), signed=True) if len(acted) else 'n/a'}",
        f"- Max adjustment on acted rows: "
        f"{cl.diff_cf(float(shift_act.max()), signed=True) if len(acted) else 'n/a'}",
        f"- Mean adjustment across freezing rows: "
        f"{cl.diff_cf(float(shift_frz.mean()), signed=True) if len(freezing) else 'n/a'}",
        f"- Mean adjustment across all rows: "
        f"{cl.diff_cf(float(shift_all.mean()), signed=True) if len(a) else 'n/a'}",
    ]

    lines += [
        "",
        "## Limits",
        "",
        "Fresh data covers winter only (1 Nov to 31 Mar, 2024-25 and 2025-26) and BC coastal mountain "
        "valley stations that pass the map height rule (valley floor 250 m / 820 ft or lower, high ground "
        "900 m / 2,950 ft or more above the station within 10 km / 6 mi). Each winter starts with its own "
        "warm-up from 28 Aug. Seen places (Kitimat, Squamish and Terrace A, filtered to Nov to Mar from "
        "data/cache/cold_lows/seen.csv) were used to select the rule and are not independent evidence. "
        "Block bootstrap samples 7-day blocks from 1 Nov of each winter with replacement (1,000 draws, "
        "numpy default_rng(0), 2.5 and 97.5 percentiles, pooled mean per draw), including short final blocks. "
        "Decisions use unrounded values. Temperature differences in F are C x 1.8 with no +32 offset.",
        "",
        "Weather data by Open-Meteo.com (CC BY 4.0) and ECCC.",
    ]
    return "\n".join(lines) + "\n"


def fingerprints() -> dict[str, str]:
    return {
        key: hashlib.sha256(path.read_bytes()).hexdigest()
        for key, path in [
            ("script_sha256", SCRIPT),
            ("registration_sha256", REG),
            ("base_registration_sha256", BASE_REG),
        ]
        if path.exists()
    }


def run_fresh(again: bool = False) -> dict:
    marker = CACHE / "opened"
    if marker.exists() and not again:
        raise SystemExit("Fresh already opened; pass --again to rerun")
    map_data = load_map()
    kept_ids = [
        cid for cid in FRESH_STATIONS
        if map_data.get("stations", {}).get(cid, {}).get("passes")
    ]
    dropped_ids = [cid for cid in FRESH_STATIONS if cid not in kept_ids]
    a = fresh_rows(kept_ids)
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    a.to_csv(CACHE / "fresh.csv", index=False)
    result = marks(a)
    state = dict(
        **fingerprints(),
        verdict=result["verdict"],
        kept_stations={cid: FRESH_STATIONS[cid] for cid in kept_ids},
        dropped_stations={cid: FRESH_STATIONS[cid] for cid in dropped_ids},
        rows=int(len(a)),
        freezing_rows=int((a["raw"] < 0).sum()) if not a.empty else 0,
        marks=result["marks"],
    )
    STATE.write_text(json.dumps(cl._clean_json(state), indent=2, allow_nan=False) + "\n")
    seen_df = load_seen_valleys()
    RESULT.write_text(report(result, a, seen_df=seen_df, map_data=map_data))
    marker.touch()
    print(result["verdict"], f"({len(a):,} rows, {len(kept_ids)} kept stations)")
    return result


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--map", action="store_true", help="Check station heights via local elevation server")
    mode.add_argument("--plan", action="store_true", help="Print weighted Open-Meteo call cost of --fetch")
    mode.add_argument("--fetch", action="store_true", help="Fetch ECCC daily truth and Open-Meteo temperature_2m")
    mode.add_argument("--fresh", action="store_true", help="Score fresh valley stations and write results")
    parser.add_argument("--max-weight", type=float, default=None, help="Stop --fetch before passing this weight")
    parser.add_argument("--again", action="store_true", help="Allow --fresh to run again after opened")
    args = parser.parse_args(argv)
    if args.map:
        run_map()
    elif args.plan:
        run_plan()
    elif args.fetch:
        if args.max_weight is None:
            raise SystemExit("--fetch requires --max-weight N")
        run_fetch(max_weight=args.max_weight)
    else:
        run_fresh(again=args.again)


if __name__ == "__main__":
    main()
