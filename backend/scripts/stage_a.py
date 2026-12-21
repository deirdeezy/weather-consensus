"""Stage A nightly scorer and publisher for tested BC ECCC stations.

Scores each of the 87 BC stations in docs/research/bc_wide2/split.json (DEV
plus HOLDOUT, skipping stations already published in config/places.json)
against its own ECCC climate-daily truth from <archive>/stations and past 00
UTC runs from <archive>/replay-bc. Fetches today's 16-day forecast only from
the local Open-Meteo server (127.0.0.1 or localhost), writes store files in
the score.py and refresh.py formats under --store, and calls wxc.publish.publish
to write place JSON files and stations/bc.json under --out.

Zero calls to public Open-Meteo or any internet service. Never writes to
--archive.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import http.client
import json
import math
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import numpy as np
import pandas as pd

SCRIPT = Path(__file__).resolve()
ROOT = SCRIPT.parents[2]
for _p in (str(ROOT / "backend"), str(SCRIPT.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import bc_wide  # noqa: E402
from replay_archive import local_url  # noqa: E402
from wxc import consensus as cs  # noqa: E402
from wxc import eccc  # noqa: E402
from wxc import openmeteo as om  # noqa: E402
from wxc import publish as pb  # noqa: E402
from wxc import score as sc  # noqa: E402
from wxc.daily import CLIMATE_DAY_OFFSET_H, MIN_HOURS  # noqa: E402
from wxc.refresh import (  # noqa: E402
    Source,
    _write_json,
    api_id,
    iso,
    load_state,
    pull_problem,
    same_answer,
    save_raw,
)

DEFAULT_ARCHIVE = ROOT / "data" / "archive"
DEFAULT_STORE = ROOT / "data" / "store-a"
DEFAULT_OUT = ROOT / "public-a"
DEFAULT_STATIONS = ROOT / "data" / "store" / "stations" / "bc.json"
DEFAULT_SPLIT = ROOT / "docs" / "research" / "bc_wide2" / "split.json"
DEFAULT_PLACES = ROOT / "config" / "places.json"
DEFAULT_SOURCES = ROOT / "config" / "sources.json"
DEFAULT_BASE_URL = "http://127.0.0.1:8080"

FORECAST_DAYS = 16
MODEL_BATCH_SIZE = 9
# Measured on model start (init) times: runs come out about 4 to 6 hours after they
# start, so 12 hours since the newest start is about 6 hours with no new run, the
# flagship rule (publish.STALE_AFTER_H, measured on our own fetch time).
STALE_RUN_HOURS = 12
STALE_TRUTH_DAYS = 3

# ECCC station suffixes and acronyms to keep uppercase when title-casing all-caps names.
_UPPER_TOKENS = frozenset({"A", "CS", "RCS", "AUT", "UBCO", "CCG", "CFIA", "SWOB", "AWOS", "WSC"})

# BC stations outside America/Vancouver.
_NON_PACIFIC_TZ = {
    "114B1F0": "America/Creston",
    "1152106": "America/Edmonton",
    "1157631": "America/Edmonton",
    "1173220": "America/Edmonton",
    "11790J1": "America/Edmonton",
    "1183002": "America/Dawson_Creek",
    "1192948": "America/Fort_Nelson",
}


def place_id(climate_id: str) -> str:
    """Place id for a BC ECCC station: bc-<climate id lowercased>."""
    cid = str(climate_id).strip().lower()
    if not cid or not re.fullmatch(r"[a-z0-9]+", cid):
        raise ValueError(f"invalid climate id: {climate_id!r}")
    return f"bc-{cid}"


def format_station_name(name: str) -> str:
    """Keep ECCC's station name in title case without stripping suffixes like A or CS."""
    cleaned = " ".join(str(name).split())
    if not cleaned:
        return cleaned
    has_upper = any(ch.isupper() for ch in cleaned)
    has_lower = any(ch.islower() for ch in cleaned)
    if has_upper and has_lower:
        return cleaned

    def _fix_word(match: re.Match[str]) -> str:
        token = match.group(0)
        if token.upper() in _UPPER_TOKENS:
            return token.upper()
        return token[0].upper() + token[1:].lower()

    return re.sub(r"[A-Za-z]+", _fix_word, cleaned)


def station_timezone(climate_id: str, station: dict | None = None) -> str:
    if station and station.get("timezone"):
        return str(station["timezone"])
    return _NON_PACIFIC_TZ.get(str(climate_id), "America/Vancouver")


def existing_place_ids(places_path: Path) -> tuple[set[str], set[str]]:
    """Climate ids and place ids already covered by config/places.json."""
    payload = json.loads(Path(places_path).read_text())
    station_ids: set[str] = set()
    place_ids: set[str] = set()
    for row in payload.get("places") or []:
        if row.get("id"):
            place_ids.add(str(row["id"]).lower())
        truth = row.get("truth") or {}
        for key in ("climate_id", "station_id"):
            if truth.get(key):
                station_ids.add(str(truth[key]))
    return station_ids, place_ids


def parse_only(raw: str | None) -> list[str] | None:
    if raw is None:
        return None
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if not parts:
        raise ValueError("--only requires at least one id")
    return parts


def load_target_stations(
    split_path: Path = DEFAULT_SPLIT,
    stations_path: Path = DEFAULT_STATIONS,
    places_path: Path = DEFAULT_PLACES,
    only: list[str] | None = None,
) -> tuple[list[dict], list[str]]:
    """Return (target_stations, skipped_existing_ids) from split.json and bc.json."""
    split = json.loads(Path(split_path).read_text())
    split_ids = sorted(set(split.get("DEV") or []) | set(split.get("HOLDOUT") or []))
    stations_by_id = {s["id"]: s for s in bc_wide.load_stations(Path(stations_path))}
    used_station_ids, used_place_ids = existing_place_ids(Path(places_path))

    targets: list[dict] = []
    skipped: list[str] = []
    for sid in split_ids:
        pid = place_id(sid)
        if sid in used_station_ids or pid in used_place_ids:
            skipped.append(sid)
            continue
        if sid not in stations_by_id:
            raise ValueError(f"station {sid} from split.json missing in {stations_path}")
        st = stations_by_id[sid]
        targets.append({
            "id": sid,
            "place_id": pid,
            "name": format_station_name(st["name"]),
            "lat": st["lat"],
            "lon": st["lon"],
            "elevation_m": st["elevation_m"],
            "timezone": station_timezone(sid, st),
        })

    if only is not None:
        wanted = {item.lower() for item in only}
        matched = [
            st for st in targets
            if st["id"].lower() in wanted or st["place_id"].lower() in wanted
        ]
        found_keys = {st["id"].lower() for st in matched} | {st["place_id"].lower() for st in matched}
        unknown = [item for item in only if item.lower() not in found_keys]
        if unknown:
            raise ValueError(f"--only ids not in eligible station list: {', '.join(unknown)}")
        targets = matched

    return targets, skipped


# --- local-only HTTP client ---------------------------------------------------

def check_local_url(url: str) -> str:
    """Validate that a full URL points strictly to 127.0.0.1 or localhost."""
    parts = urlsplit(url)
    local_url(f"{parts.scheme}://{parts.netloc}")
    return url


def local_fetch(url: str, *, timeout: int = 120) -> dict:
    """GET JSON from the local Open-Meteo server only. No redirects, no proxies."""
    parts = urlsplit(check_local_url(url))
    conn_cls = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    conn = conn_cls("127.0.0.1", parts.port, timeout=timeout)
    try:
        target = parts.path + (f"?{parts.query}" if parts.query else "")
        conn.request("GET", target)
        response = conn.getresponse()
        body = response.read()
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        return json.loads(body)
    finally:
        conn.close()


def _usable_meta(payload) -> bool:
    return isinstance(payload, dict) and all(
        isinstance(payload.get(k), (int, float))
        for k in ("last_run_initialisation_time", "last_run_availability_time")
    )


# The local server reads Open-Meteo's open data on AWS and does not serve meta.json,
# so model run times come from the same bucket: free, no API call counted
# (https://registry.opendata.aws/open-meteo/, CC BY 4.0). Metadata only.
META_BUCKET = "https://openmeteo.s3.amazonaws.com"


def bucket_meta_fetch(url: str, *, timeout: int = 30) -> dict:
    """GET one model's static/meta.json from the open data bucket only."""
    parts = urlsplit(url)
    if (parts.scheme, parts.netloc) != ("https", "openmeteo.s3.amazonaws.com") or not (
            parts.path.startswith("/data/") and parts.path.endswith("/static/meta.json")) or parts.query:
        raise ValueError(f"refusing metadata URL {url}")
    conn = http.client.HTTPSConnection(parts.netloc, timeout=timeout)
    try:
        conn.request("GET", parts.path, headers={"User-Agent": "weather-research"})
        response = conn.getresponse()
        body = response.read()
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        return json.loads(body)
    finally:
        conn.close()


def fetch_local_meta(base_url: str, cfg: dict, fetch=local_fetch, meta_fetch=None) -> dict[str, dict]:
    """Read /data/<path>/static/meta.json once per unique model path: the local
    server first, then (meta_fetch given) the open data bucket it reads from."""
    base = local_url(base_url)
    by_path: dict[str, dict | None] = {}
    meta_paths = cfg.get("meta_paths") or {}
    for m in cfg["deterministic_pool"]:
        for path in meta_paths.get(m, ()):
            if path in by_path:
                continue
            url = f"{base}/data/{path}/static/meta.json"
            try:
                data = fetch(url)
                by_path[path] = data if _usable_meta(data) else None
            except Exception:
                by_path[path] = None
            if by_path[path] is None and meta_fetch is not None:
                try:
                    data = meta_fetch(f"{META_BUCKET}/data/{path}/static/meta.json")
                    by_path[path] = data if _usable_meta(data) else None
                except Exception:
                    by_path[path] = None

    out: dict[str, dict] = {}
    for m in cfg["deterministic_pool"]:
        runs: dict[str, int] = {}
        avail: dict[str, int] = {}
        for path in meta_paths.get(m, ()):
            rec = by_path.get(path)
            if rec:
                runs[path] = int(rec["last_run_initialisation_time"])
                avail[path] = int(rec["last_run_availability_time"])
        out[m] = {"runs": runs, "avail": avail}
    return out


def _split_forecast_reply(reply: dict, batch: list[str], cfg: dict) -> dict[str, dict]:
    """Split a local /v1/forecast response into per-source Open-Meteo payloads."""
    if not isinstance(reply, dict):
        return {}
    hourly = reply.get("hourly")
    if not isinstance(hourly, dict):
        return {}
    times = hourly.get("time")
    if not isinstance(times, list) or not times:
        return {}

    units_all = reply.get("hourly_units") if isinstance(reply.get("hourly_units"), dict) else {}
    out: dict[str, dict] = {}
    for m in batch:
        canonical = api_id(cfg, m)
        suffix = None
        for cand in (m, canonical):
            if f"temperature_2m_{cand}" in hourly:
                suffix = f"_{cand}"
                break
        if suffix is None and len(batch) == 1 and "temperature_2m" in hourly:
            suffix = ""
        if suffix is None:
            continue
        series: dict[str, list] = {"time": list(times)}
        units: dict[str, str] = {}
        if "time" in units_all:
            units["time"] = units_all["time"]
        for var in om.MAIN_VARIABLES:
            key = f"{var}{suffix}"
            vals = hourly.get(key)
            series[var] = list(vals) if isinstance(vals, list) else [None] * len(times)
            if key in units_all:
                units[var] = units_all[key]
            elif var in units_all:
                units[var] = units_all[var]
        payload = {
            "latitude": reply.get("latitude"),
            "longitude": reply.get("longitude"),
            "elevation": reply.get("elevation"),
            "hourly_units": units,
            "hourly": series,
        }
        if pull_problem(payload) is None:
            out[m] = payload
    return out


def fetch_station_forecast(
    station: dict,
    cfg: dict,
    base_url: str,
    *,
    fetch=local_fetch,
    model_batch_size: int = MODEL_BATCH_SIZE,
) -> tuple[dict[str, dict], dict[str, str]]:
    """Fetch 16-day deterministic forecasts for one station from the local server."""
    base = local_url(base_url)
    pool = list(cfg["deterministic_pool"])
    batch_size = max(1, int(model_batch_size))
    payloads: dict[str, dict] = {}
    urls: dict[str, str] = {}
    for offset in range(0, len(pool), batch_size):
        batch = pool[offset:offset + batch_size]
        query = urlencode({
            "latitude": station["lat"],
            "longitude": station["lon"],
            "hourly": ",".join(om.MAIN_VARIABLES),
            "models": ",".join(batch),
            "forecast_days": FORECAST_DAYS,
            "timezone": "GMT",
        })
        url = check_local_url(f"{base}/v1/forecast?{query}")
        reply = fetch(url)
        split = _split_forecast_reply(reply, batch, cfg)
        for m, payload in split.items():
            payloads[m] = payload
            urls[m] = url
    return payloads, urls


# --- read-only archive loaders ------------------------------------------------

def _parse_finite(val) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        x = float(val)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _seed_truth_dirs(archive_dir: Path) -> list[Path]:
    """Optional read-only historical truth caches beside or inside <archive>."""
    candidates = [
        archive_dir / "stations" / "truth",
        archive_dir / "truth",
        archive_dir.parent / "cache" / "bc_wide" / "truth",
    ]
    return [d for d in candidates if d.is_dir()]


def load_station_truth(archive_dir: Path, station_ids: list[str]) -> tuple[dict[str, pd.DataFrame], dict]:
    """Read ECCC daily truth from <archive>/stations (bc_stations.py layout).

    Reads optional historical per-station JSON seeds first if present, then
    overlays <archive>/stations/daily/*/eccc/climate-daily.json.gz oldest first
    so later snapshots fill in late-arriving values. Never writes to archive_dir.
    """
    archive_dir = Path(archive_dir)
    station_set = set(station_ids)
    records: dict[str, dict[dt.date, dict[str, float]]] = {sid: {} for sid in station_ids}

    seed_files = 0
    for seed_dir in _seed_truth_dirs(archive_dir):
        for sid in station_ids:
            path = seed_dir / f"{sid}.json"
            if not path.is_file():
                continue
            obs = bc_wide.load_truth_station(path)
            seed_files += 1
            for day, row in obs.iterrows():
                entry = records[sid].setdefault(day, {})
                for col in ("tmax", "tmin", "pcp"):
                    val = _parse_finite(row.get(col))
                    if val is not None:
                        entry[col] = val

    daily_dir = archive_dir / "stations" / "daily"
    daily_files = sorted(daily_dir.glob("*/eccc/climate-daily.json.gz")) if daily_dir.is_dir() else []
    read_daily = 0
    for path in daily_files:
        try:
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                payload = json.load(fh)
        except Exception:
            continue
        read_daily += 1
        for feat in payload.get("features") or []:
            props = feat.get("properties") if isinstance(feat, dict) else None
            if not isinstance(props, dict):
                continue
            sid = str(props.get("CLIMATE_IDENTIFIER") or "")
            if sid not in station_set:
                continue
            raw_date = props.get("LOCAL_DATE")
            if not raw_date:
                continue
            try:
                day = dt.date.fromisoformat(str(raw_date)[:10])
            except ValueError:
                continue
            entry = records[sid].setdefault(day, {})
            for col, prop in (("tmax", "MAX_TEMPERATURE"), ("tmin", "MIN_TEMPERATURE"),
                              ("pcp", "TOTAL_PRECIPITATION")):
                val = _parse_finite(props.get(prop))
                if val is not None:
                    entry[col] = val

    truth: dict[str, pd.DataFrame] = {}
    for sid in station_ids:
        if not records[sid]:
            truth[sid] = pd.DataFrame(columns=["tmax", "tmin", "pcp"], dtype=float)
            continue
        df = pd.DataFrame.from_dict(records[sid], orient="index")
        df = df.reindex(columns=["tmax", "tmin", "pcp"]).astype(float).sort_index()
        truth[sid] = df
    stats = {"daily_files": read_daily, "seed_files": seed_files}
    return truth, stats


def load_replay_archive(
    replay_dir: Path,
    station_ids: list[str],
    models: list[str],
    issue: dt.date,
    *,
    leads: tuple[int, ...] = tuple(sc.ALL_LEADS),
    history_days: int = sc.HISTORY_DAYS,
) -> tuple[dict, dict]:
    """Read <archive>/replay-bc/<model>/<YYYY-MM-DD>.json.gz once across all stations.

    Matches station points keyed either by raw climate id (replay) or by
    'eccc-<id>' (bc_stations.py stations.json). Strictly causal: only runs
    before issue are read.
    """
    replay_dir = Path(replay_dir)
    first_run = issue - dt.timedelta(days=history_days)
    last_run = issue - dt.timedelta(days=1)
    lead_set = set(leads)

    daily: dict[str, dict[str, dict[int, dict[dt.date, dict[str, float]]]]] = {
        sid: {"tmax": {L: {} for L in leads}, "tmin": {L: {} for L in leads}}
        for sid in station_ids
    }
    read_files = 0
    files_by_model: dict[str, int] = {m: 0 for m in models}
    newest_run_date: dt.date | None = None

    for model in models:
        model_dir = replay_dir / model
        if not model_dir.is_dir():
            continue
        for path in sorted(model_dir.glob("*.json.gz")):
            stem = path.name[:-len(".json.gz")]
            try:
                run_date = dt.date.fromisoformat(stem)
            except ValueError:
                continue
            if run_date < first_run or run_date > last_run:
                continue
            try:
                with gzip.open(path, "rt", encoding="utf-8") as fh:
                    payload = json.load(fh)
            except Exception:
                continue
            read_files += 1
            files_by_model[model] += 1
            if newest_run_date is None or run_date > newest_run_date:
                newest_run_date = run_date
            times_raw = payload.get("time") or []
            if not times_raw:
                continue
            n_times = len(times_raw)
            points = payload.get("points") or {}
            cols: dict[str, np.ndarray] = {}
            for sid in station_ids:
                rec = points.get(sid)
                if rec is None:
                    rec = points.get(f"eccc-{sid}")
                if not isinstance(rec, dict):
                    continue
                temps = rec.get("temperature_2m")
                if not temps or len(temps) != n_times:
                    continue
                cols[sid] = pd.to_numeric(pd.Series(temps, dtype="object"), errors="coerce").to_numpy(dtype=float)
            if not cols:
                continue
            climate_dates = (pd.to_datetime(times_raw) + pd.Timedelta(hours=CLIMATE_DAY_OFFSET_H)).date
            frame = pd.DataFrame(cols, index=climate_dates)
            grouped = frame.groupby(level=0)
            ok = grouped.count() >= MIN_HOURS
            tmax_df = grouped.max().where(ok)
            tmin_df = grouped.min().where(ok)
            for target_date in tmax_df.index:
                lead = (target_date - run_date).days
                if lead not in lead_set:
                    continue
                hi_row = tmax_df.loc[target_date]
                lo_row = tmin_df.loc[target_date]
                for sid in cols:
                    hi_val = hi_row[sid]
                    lo_val = lo_row[sid]
                    if pd.notna(hi_val):
                        daily[sid]["tmax"][lead].setdefault(target_date, {})[model] = float(hi_val)
                    if pd.notna(lo_val):
                        daily[sid]["tmin"][lead].setdefault(target_date, {})[model] = float(lo_val)

    stats = {
        "read_files": read_files,
        "files_by_model": files_by_model,
        "newest_run_date": newest_run_date.isoformat() if newest_run_date else None,
    }
    return daily, stats


# --- store writers (exact score.py and refresh.py formats) --------------------

def build_station_scores(
    station: dict,
    daily_station: dict,
    obs: pd.DataFrame,
    pool: list[str],
    issue: dt.date,
    now: int,
    store: Path,
) -> tuple[dict, dict[str, list[int]]]:
    """Compute scores.json in wxc.score format and write score files under store."""
    pid = station["place_id"]
    sid = station["id"]
    leads_out: dict[str, dict] = {}
    scored_leads_by_var: dict[str, list[int]] = {"tmax": [], "tmin": []}
    short_models: set[str] = set()
    long_models: set[str] = set()

    for lead in sc.ALL_LEADS:
        lead_entry: dict[str, dict] = {}
        for var in ("tmax", "tmin"):
            lead_map = daily_station[var].get(lead) or {}
            for by_model in lead_map.values():
                if lead in sc.LEADS:
                    short_models.update(by_model)
                else:
                    long_models.update(by_model)
            if not lead_map or obs.empty or obs[var].dropna().empty:
                continue
            first = min(min(lead_map.keys()), obs.index.min())
            last = max(max(lead_map.keys()), issue + dt.timedelta(days=lead))
            idx = pd.Index(pd.date_range(first, last, freq="D").date)
            F = bc_wide.build_lead_frame(lead_map, pool, idx)
            st = cs.temperature_stats(F, obs[var], lead, issue)
            w = cs.weights_from_error(st["mse"])
            sources_out = {
                m: {
                    "habit_fix": sc._num(st["habit_fix"][m]),
                    "mse": sc._num(st["mse"][m]),
                    "weight": sc._num(w[m]),
                    "mae": sc._num(st["mae"][m]),
                    "days": sc._int(st["days"][m]),
                    "bias_days": sc._int(st["bias_days"][m]),
                }
                for m in pool
            }
            lead_entry[var] = {
                "consensus_mae": sc._num(st["consensus_mae"]),
                "consensus_days": sc._int(st["consensus_days"]),
                "spread_ref": sc._num(st["spread_ref"]),
                "sources": sources_out,
            }
            if any(v["habit_fix"] is not None and v["mse"] is not None for v in sources_out.values()):
                scored_leads_by_var[var].append(lead)
        if lead_entry:
            leads_out[str(lead)] = lead_entry

    seen = obs[obs.index < issue].dropna(how="all") if not obs.empty else obs
    obs_through = seen.index.max().isoformat() if len(seen) else None

    live = sc.live_scores(store, pid, obs) if not obs.empty else pd.DataFrame(
        columns=["issue_date", "fetched_at", "source", "kind", "lead", "target_date", "var",
                 "forecast", "obs", "error"])
    ours = sc.consensus_scores(store, pid, obs) if not obs.empty else pd.DataFrame(columns=sc.CONSENSUS_COLS)
    issues = sc.ledger_scores(store, pid, obs) if not obs.empty else pd.DataFrame(
        columns=["slot", "slot_start"] + sc.CONSENSUS_COLS)
    summary = sc.live_summary(store, pid, live, issue)
    summary["consensus"] = sc.consensus_summary(ours, issue)
    summary["issues"] = {
        slot: sc.consensus_summary(issues[issues["slot"] == slot], issue)
        for slot in sc.LEDGER_SLOTS
    }

    scored_union = sorted(set(scored_leads_by_var["tmax"]) | set(scored_leads_by_var["tmin"]))
    scores_doc = {
        "format": sc.SCORES_FORMAT,
        "place": pid,
        "issue_date": issue.isoformat(),
        "computed_at": iso(now),
        "obs_through": obs_through,
        "truth": {"network": "ECCC", "climate_id": sid, "station": station["name"]},
        "credit": [om.CREDIT, eccc.CREDIT],
        "windows": sc.windows(issue),
        "sources_with_history": sorted(short_models),
        "sources_missing": [m for m in pool if m not in short_models],
        "long_sources_with_history": sorted(long_models),
        "scored": {"leads": scored_union, "vars": ["tmax", "tmin"]},
        "method": {
            "history": "Local Open-Meteo 00 UTC replay archive (replay-bc)",
            "bias_days": cs.BIAS_DAYS,
            "weight_days": cs.WEIGHT_DAYS,
            "floor": cs.FLOOR,
            "cap": cs.CAP,
            "climate_day_offset_h": CLIMATE_DAY_OFFSET_H,
            "low_leads_1_to_5": "half_cooling",
            "normal_from_lead": None,
            "pcp_normal_from_lead": None,
            "pop_mix_from_lead": None,
            "unscored": "precipitation, sky word, wind and hourly: plain average / unverified",
            "weight_note": "weight = share if every source has a forecast; "
                           "publish re-splits among sources present",
        },
        "normal": None,
        "downloads_stale": [],
        "leads": leads_out,
        "live": summary,
    }

    files = {
        store / pid / "scores.json": json.dumps(scores_doc, separators=(",", ":")).encode(),
        store / pid / "live_scores.csv": live.to_csv(index=False).encode(),
        store / pid / "live_consensus.csv": ours.to_csv(index=False).encode(),
        store / pid / "live_issues.csv": issues.to_csv(index=False).encode(),
    }
    sc.replace_together(files)
    return scores_doc, scored_leads_by_var


def save_station_pulls(
    store: Path,
    station: dict,
    cfg: dict,
    payloads: dict[str, dict],
    urls: dict[str, str],
    meta: dict[str, dict],
    now: int,
) -> dict:
    """Save raw pulls and state.json in exact wxc.refresh format."""
    pid = station["place_id"]
    state = load_state(store, pid)
    meta_paths = cfg.get("meta_paths") or {}

    for m, payload in payloads.items():
        source = Source(m, "deterministic", tuple(meta_paths.get(m, (m,))), api_id(cfg, m))
        m_meta = meta.get(m) or {}
        ready_runs = dict(m_meta.get("runs") or {})
        run_unix = max(ready_runs.values()) if ready_runs else None
        prev = state.get(m) or {}

        if same_answer(store, prev, payload):
            had_runs = prev.get("runs") or {}
            runs = {p: max(t, had_runs.get(p, 0)) for p, t in {**had_runs, **ready_runs}.items()}
            fetched_unix = int(prev.get("fetched_unix", now))
            if run_unix is not None and now - run_unix > STALE_RUN_HOURS * 3600:
                fetched_unix = min(fetched_unix, run_unix)
            state[m] = {
                **prev,
                "runs": runs,
                "fetched_unix": fetched_unix,
                "fetched_at": iso(fetched_unix),
                "checked_unix": now,
            }
        else:
            path = save_raw(store, pid, source, urls[m], payload, ready_runs, now)
            had_runs = prev.get("runs") or {}
            runs = {p: max(t, had_runs.get(p, 0)) for p, t in {**had_runs, **ready_runs}.items()}
            fetched_unix = now
            if run_unix is not None and now - run_unix > STALE_RUN_HOURS * 3600:
                fetched_unix = run_unix
            state[m] = {
                "runs": runs,
                "fetched_unix": fetched_unix,
                "fetched_at": iso(fetched_unix),
                "file": str(path.relative_to(store)),
            }

    if state:
        _write_json(store / pid / "state.json", state)
    return state


def make_place_config(station: dict, scored_leads_by_var: dict[str, list[int]]) -> dict:
    """Build the place dict passed to wxc.publish.publish."""
    return {
        "id": station["place_id"],
        "name": station["name"],
        "lat": station["lat"],
        "lon": station["lon"],
        "elevation_m": station["elevation_m"],
        "timezone": station["timezone"],
        "status": "catalogue",
        "truth": {
            "network": "ECCC",
            "climate_id": station["id"],
            "station": station["name"],
        },
        "scored_leads_by_var": scored_leads_by_var,
        "half_cooling_lows": True,
        "stale_run_hours": STALE_RUN_HOURS,
        "stale_truth_days": STALE_TRUTH_DAYS,
    }


def _lead1_scored_days(scores_doc: dict, var: str) -> int:
    lead1 = (scores_doc.get("leads") or {}).get("1") or {}
    v = (lead1.get(var) or {}).get("consensus_days")
    if v is not None:
        return int(v)
    return 0


def index_entry(station: dict, scores_doc: dict, doc: dict) -> dict:
    """One compact entry for public-a/stations/bc.json."""
    pid = station["place_id"]
    return {
        "id": pid,
        "climate_id": station["id"],
        "name": doc["place"]["name"],
        "lat": doc["place"]["lat"],
        "lon": doc["place"]["lon"],
        "elevation_m": doc["place"]["elevation_m"],
        "file": f"{pid}.json",
        "scored_days": {
            "tmax": _lead1_scored_days(scores_doc, "tmax"),
            "tmin": _lead1_scored_days(scores_doc, "tmin"),
        },
        "last_truth_date": scores_doc.get("obs_through"),
        "last_model_run": doc.get("newest_run_at"),
        "stale": bool(doc["stale"]),
    }


def write_station_index(
    out_dir: Path,
    entries: list[dict],
    issue: dt.date,
    now: int,
    *,
    merge_existing: bool = False,
) -> Path:
    """Write public-a/stations/bc.json compactly."""
    path = Path(out_dir) / "stations" / "bc.json"
    by_id: dict[str, dict] = {}
    if merge_existing and path.is_file():
        try:
            old = json.loads(path.read_text())
            for row in old.get("stations") or []:
                if row.get("id") and (Path(out_dir) / row.get("file", "")).is_file():
                    by_id[row["id"]] = row
        except Exception:
            pass
    for row in entries:
        by_id[row["id"]] = row
    payload = {
        "version": 1,
        "generated_at": iso(now),
        "issue_date": issue.isoformat(),
        "stations": [by_id[k] for k in sorted(by_id)],
    }
    _write_json(path, payload)
    return path


# --- main job -----------------------------------------------------------------

def run(
    *,
    archive: Path = DEFAULT_ARCHIVE,
    store: Path = DEFAULT_STORE,
    out: Path = DEFAULT_OUT,
    base_url: str = DEFAULT_BASE_URL,
    stations_path: Path = DEFAULT_STATIONS,
    split_path: Path = DEFAULT_SPLIT,
    places_path: Path = DEFAULT_PLACES,
    sources_path: Path = DEFAULT_SOURCES,
    only: list[str] | None = None,
    dry_run: bool = False,
    max_minutes: float | None = None,
    issue: dt.date | None = None,
    now: int | None = None,
    fetch=local_fetch,
    meta_fetch=None,
    model_batch_size: int = MODEL_BATCH_SIZE,
    clock=time.monotonic,
    echo=print,
) -> dict:
    base = local_url(base_url)
    now = int(time.time() if now is None else now)
    issue = issue or pb.issue_date_at(now)
    cfg = json.loads(Path(sources_path).read_text())
    pool = list(cfg["deterministic_pool"])
    targets, skipped = load_target_stations(split_path, stations_path, places_path, only=only)

    replay_dir = Path(archive) / "replay-bc"
    stations_daily_dir = Path(archive) / "stations" / "daily"
    if dry_run:
        daily_files = sorted(stations_daily_dir.glob("*/eccc/climate-daily.json.gz")) if stations_daily_dir.is_dir() else []
        replay_files = sum(
            len(list((replay_dir / m).glob("*.json.gz")))
            for m in pool if (replay_dir / m).is_dir()
        )
        batches_per_station = math.ceil(len(pool) / max(1, int(model_batch_size)))
        meta_paths = {p for m in pool for p in (cfg.get("meta_paths") or {}).get(m, ())}
        forecast_requests = len(targets) * batches_per_station
        summary = {
            "dry_run": True,
            "issue_date": issue.isoformat(),
            "targets": len(targets),
            "skipped_existing": len(skipped),
            "forecast_requests": forecast_requests,
            "meta_requests": len(meta_paths),
            "truth_daily_files": len(daily_files),
            "replay_files": replay_files,
            "base_url": base,
            "archive": str(archive),
            "store": str(store),
            "out": str(out),
            "station_ids": [st["id"] for st in targets],
            "place_ids": [st["place_id"] for st in targets],
        }
        echo(
            f"stage_a dry-run ({issue}): {len(targets)} stations to score and publish "
            f"({len(skipped)} skipped from config/places.json); "
            f"planned local calls: {forecast_requests} forecast + {len(meta_paths)} meta to {base}; "
            f"archive files: {len(daily_files)} truth snapshots, {replay_files} replay runs"
        )
        return summary

    deadline = None if max_minutes is None else clock() + max_minutes * 60.0
    station_ids = [st["id"] for st in targets]
    truth, truth_stats = load_station_truth(Path(archive), station_ids)
    daily, replay_stats = load_replay_archive(replay_dir, station_ids, pool, issue)
    meta = fetch_local_meta(base, cfg, fetch=fetch, meta_fetch=meta_fetch)

    entries: list[dict] = []
    failed: list[str] = []
    stopped_early = False
    stale_count = 0

    for st in targets:
        if deadline is not None and clock() >= deadline:
            stopped_early = True
            echo(f"stage_a: time limit reached after {len(entries)} of {len(targets)} stations")
            break
        sid = st["id"]
        pid = st["place_id"]
        try:
            scores_doc, scored_leads = build_station_scores(
                st, daily[sid], truth[sid], pool, issue, now, Path(store)
            )
            try:
                payloads, urls = fetch_station_forecast(
                    st, cfg, base, fetch=fetch, model_batch_size=model_batch_size
                )
            except Exception as err:
                echo(f"  {pid}: local forecast fetch failed ({err}); using saved pulls if any")
                payloads, urls = {}, {}
            if payloads:
                save_station_pulls(Path(store), st, cfg, payloads, urls, meta, now)
            place = make_place_config(st, scored_leads)
            doc = pb.publish(place, cfg, Path(store), Path(out), now=now, echo=lambda *a: None,
                             backtest_dir=None)
            entry = index_entry(st, scores_doc, doc)
            entries.append(entry)
            if entry["stale"]:
                stale_count += 1
        except Exception as err:
            echo(f"  {pid}: failed: {err}")
            failed.append(pid)

    index_path = write_station_index(Path(out), entries, issue, now, merge_existing=only is not None)
    echo(
        f"stage_a ({issue}): published {len(entries)} of {len(targets)} stations "
        f"(skipped {len(skipped)} existing, stale {stale_count}, failed {len(failed)}, "
        f"stopped_early {stopped_early}); index {index_path}"
    )
    return {
        "dry_run": False,
        "issue_date": issue.isoformat(),
        "targets": len(targets),
        "skipped_existing": len(skipped),
        "published": len(entries),
        "stale": stale_count,
        "failed": failed,
        "stopped_early": stopped_early,
        "truth_stats": truth_stats,
        "replay_stats": replay_stats,
        "index_path": str(index_path),
    }


def main(argv=None, *, fetch=local_fetch, meta_fetch=bucket_meta_fetch) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE,
                        help="read-only archive root containing stations/ and replay-bc/")
    parser.add_argument("--store", type=Path, default=DEFAULT_STORE,
                        help="per-station store directory (default: data/store-a)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT,
                        help="published JSON output directory (default: public-a)")
    parser.add_argument("--base-url", type=local_url, default=DEFAULT_BASE_URL,
                        help="local Open-Meteo server origin (127.0.0.1 or localhost only)")
    parser.add_argument("--only", type=str, default=None,
                        help="comma-separated station or place ids to process")
    parser.add_argument("--dry-run", action="store_true",
                        help="report what would be done without calling the local server or writing files")
    parser.add_argument("--max-minutes", type=float, default=None,
                        help="stop cleanly after this many minutes")
    parser.add_argument("--stations", type=Path, default=DEFAULT_STATIONS,
                        help="BC station list JSON (default: data/store/stations/bc.json)")
    parser.add_argument("--split", type=Path, default=DEFAULT_SPLIT,
                        help="station split JSON (default: docs/research/bc_wide2/split.json)")
    parser.add_argument("--places", type=Path, default=DEFAULT_PLACES,
                        help="flagship places config to skip (default: config/places.json)")
    parser.add_argument("--sources", type=Path, default=DEFAULT_SOURCES,
                        help="model pool config (default: config/sources.json)")
    parser.add_argument("--issue", type=dt.date.fromisoformat, default=None,
                        help="override issue date (YYYY-MM-DD)")
    parser.add_argument("--no-bucket-meta", action="store_true",
                        help="read model run times from the local server only, not the open data bucket")
    args = parser.parse_args(argv)

    if args.max_minutes is not None and not (0 <= args.max_minutes < math.inf):
        parser.error("max-minutes must be finite and nonnegative")

    try:
        only = parse_only(args.only)
        result = run(
            archive=args.archive,
            store=args.store,
            out=args.out,
            base_url=args.base_url,
            stations_path=args.stations,
            split_path=args.split,
            places_path=args.places,
            sources_path=args.sources,
            only=only,
            dry_run=args.dry_run,
            max_minutes=args.max_minutes,
            issue=args.issue,
            fetch=fetch,
            meta_fetch=None if args.no_bucket_meta else meta_fetch,
        )
    except (ValueError, OSError, KeyError) as err:
        print(f"stage_a: {err}", file=sys.stderr)
        return 1
    return 1 if result.get("failed") else 0


if __name__ == "__main__":
    sys.exit(main())
