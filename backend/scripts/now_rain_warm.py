"""Registered warm-nose Rain switch (rule W) and offline replay. Run from the project root.

Contract: docs/ALGORITHM.md, '"Now" says Rain when the air aloft is above freezing
(rule W, pre-registered 14 Dec 2026, before any result)'.

External API docs checked 14 Dec 2026:
- Open-Meteo Historical Forecast API: https://open-meteo.com/en/docs/historical-forecast-api
- Open-Meteo pricing and call weighting: https://open-meteo.com/en/pricing
- ECCC MSC GeoMet climate-stations and climate-hourly: https://api.weather.gc.ca/collections/
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import now_rain_switch as nrs  # noqa: E402
import now_snow as ns  # noqa: E402
import snow_depth as sd  # noqa: E402
from now_rain_phase import LABELS  # noqa: E402
from snow_depth import DOCS_IDS, POOL, WINTERS  # noqa: E402
from wxc import eccc, hourly, nowcast, obs, openmeteo as om, phase  # noqa: E402
from wxc.refresh import iso  # noqa: E402

HISTORICAL_FORECAST = "https://historical-forecast-api.open-meteo.com/v1/forecast"
CACHE = ROOT / "data" / "cache" / "now_rain_warm"
OUT = ROOT / "docs" / "research" / "now_rain_warm" / "results.md"
BUDGET = 1500.0
MIN_STATIONS = 3

# Five unseen BC airports pre-registered in docs/ALGORITHM.md (14 Dec 2026).
# Staffed aviation climate-hourly IDs verified against ECCC climate-stations (14 Dec 2026).
STATIONS = (
    ("1100031", "Abbotsford A"),
    ("1021830", "Comox A"),
    ("1018621", "Victoria Int'l A"),
    ("1141456", "Castlegar A"),
    ("1163781", "Kamloops A"),
)

# Kitimat Forest Ave (1064324) coordinates from config/places.json obs_station.
KITIMAT_POINT = (54.0564, -128.6041, 106.0)
KITIMAT_SPAN = (dt.date(2026, 11, 27), dt.date(2026, 12, 14))

# Pre-registered rule W constants (docs/ALGORITHM.md, 14 Dec 2026).
FREEZING_CODES = frozenset({56, 57, 66, 67})
WARM_MIN_MODELS = 5
WARM_MEDIAN_MIN_C = 1.0
WARM_DEPTH_RISE_CM = 1.0
WARM_MIN_RAIN_CORRECTIONS = 10

# Pre-registered Wd Kitimat regression checks (11 checks, docs/ALGORITHM.md).
WD_SNOW = (
    "12T22:55 12T23:16 12T23:22 12T23:55 "
    "14T04:13 14T04:54 14T06:18 14T06:54 14T07:53"
)
WD_EXPECTED = dict.fromkeys(WD_SNOW.split(), "snow") | {
    "14T15:09": "rain",
    "14T15:58": "rain",
}

# Documented Historical Forecast API archive start dates per model (checked 14 Dec 2026,
# https://open-meteo.com/en/docs/historical-forecast-api).
DOCS_ARCHIVE_START = {
    "ecmwf_ifs": "2017-01-01 (IFS HRES) / 2024-02-03 (IFS 0.25); no temperature_925hPa served",
    "ecmwf_aifs025_single": "2025-02-20",
    "gfs_seamless": "2021-03-23 (GFS Pressure Variables)",
    "gem_seamless": "2022-11-23 (Global/Regional); 2023-03-03 (HRDPS)",
    "icon_seamless": "2022-11-24",
    "ukmo_seamless": "2022-03-01",
    "jma_seamless": "2016-01-01",
    "cma_grapes_global": "2023-12-31",
    "meteofrance_seamless": "2024-01-02 (ARPEGE World)",
}


def _finite(value) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def warm_nose_switch(
    *,
    falling,
    baseline,
    air,
    models,
    issued=None,
    observed=None,
    bucket_1h_mm=None,
    depth_change_cm=None,
    airport=False,
) -> bool:
    """Rule W (pre-registered 14 Dec 2026, docs/ALGORITHM.md).

    Shared implementation for both the airport form (airport=True) and the live
    form (airport=False).

    Parameters:
    - falling: truthy when precipitation is falling.
    - baseline: baseline condition class (must be "snow" to switch).
    - air: station air temperature in deg C (live form: QA-passed minute reading).
    - models: iterable of (t925_c, precip_mm, weather_code) tuples for the
      deterministic models.
    - issued, observed: UTC epoch seconds (live form; 0 <= issued - observed <= 20 min).
    - bucket_1h_mm: tipping-bucket rain gauge amount in mm for the latest completed
      UTC hour (live form; must be >= 0.2 mm).
    - depth_change_cm: snow-depth change in cm over the latest completed UTC hour
      (live form; blocks when >= 1.0 cm; None does not block).
    """
    if not falling or baseline != "snow":
        return False
    air_c = _finite(air)
    if air_c is None or air_c < 0.0:
        return False
    if not airport:
        if (issued is None or observed is None
                or not 0 <= issued - observed <= obs.MINUTE_FRESH_MIN * 60):
            return False
        bucket = _finite(bucket_1h_mm)
        if bucket is None or bucket < nowcast.WET_MM:
            return False
        depth_delta = _finite(depth_change_cm)
        if depth_delta is not None and depth_delta >= WARM_DEPTH_RISE_CM:
            return False

    valid_t925: list[float] = []
    for t925, mm, code in models:
        if not airport:
            mm_val = _finite(mm)
            code_val = _finite(code)
            if (mm_val is not None and mm_val >= nowcast.WET_MM
                    and code_val is not None and code_val in FREEZING_CODES):
                return False
        t_val = _finite(t925)
        if t_val is not None:
            valid_t925.append(t_val)

    n = len(valid_t925)
    if n < WARM_MIN_MODELS:
        return False
    if statistics.median(valid_t925) < WARM_MEDIAN_MIN_C:
        return False
    above_zero = sum(1 for v in valid_t925 if v > 0.0)
    if 3 * above_zero < 2 * n:
        return False
    return True


def winter_gates_w(rain: int, lost: int, baseline: int) -> tuple[bool, bool, bool]:
    """(Wa, Wb, Wc) for one winter, stations pooled."""
    wa = rain >= 2 * lost
    wb = baseline > 0 and 100 * lost <= 3 * baseline
    wc = rain >= WARM_MIN_RAIN_CORRECTIONS
    return wa, wb, wc


def is_mixed(term) -> bool:
    """True when ECCC WEATHER_ENG_DESC names both liquid and frozen precipitation."""
    if pd.isna(term):
        return False
    words = str(term).lower()
    return bool(re.search(r"\b(rain|drizzle)\b", words)
                and re.search(r"\b(snow|flurries|ice pellets)\b", words))


def api_models() -> list[str]:
    return [DOCS_IDS.get(m, m) for m in POOL]


def historical_forecast_url(lat: float, lon: float, elevation: float | None,
                            start: dt.date, end: dt.date,
                            models: list[str] | None = None,
                            variables: tuple[str, ...] = ("temperature_925hPa",)) -> str:
    q = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(variables),
        "models": ",".join(models or api_models()),
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "timezone": "GMT",
    }
    if elevation is not None:
        q["elevation"] = elevation
    return HISTORICAL_FORECAST + "?" + urlencode(q)


def computed_weight(n_models: int, n_vars: int, start: dt.date, end: dt.date) -> float:
    """Computed Open-Meteo weighted call count: max(1, (n_models * n_vars / 10) * (days / 14))."""
    days = (end - start).days + 1
    return max(1.0, (n_models * n_vars / 10.0) * (days / 14.0))


def eccc_path(cid: str, winter: str) -> Path:
    return CACHE / "eccc" / f"{cid}_{winter}.json"


def om_path(cid: str, winter: str) -> Path:
    return CACHE / "om" / f"{cid}_{winter}.json"


def kitimat_om_path() -> Path:
    return CACHE / "om" / "kitimat_forest_ave.json"


def _append_fetch_log(entries: list[dict], eccc_calls: int) -> dict:
    log_path = CACHE / "fetch_log.json"
    prior = json.loads(log_path.read_text()) if log_path.exists() else {"calls": []}
    prior["calls"].extend(entries)
    prior["total_calls"] = len(prior["calls"])
    prior["total_header_cost"] = round(
        sum(float(c.get("header_cost") or 0) for c in prior["calls"]), 4
    )
    prior["total_computed_weight"] = round(
        sum(float(c.get("computed_weight") or 0) for c in prior["calls"]), 4
    )
    prior["eccc_requests_last_run"] = eccc_calls
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(prior, indent=2))
    return prior


def fetch_all(which: str = "all", budget: float = BUDGET) -> None:
    """Fetch missing ECCC climate-hourly truth and Open-Meteo Historical Forecast 925 hPa."""
    CACHE.mkdir(parents=True, exist_ok=True)
    meta = sd.cached(
        CACHE / "stations.json",
        lambda: {cid: nrs.station_meta_by_id(cid) for cid, _ in STATIONS},
    )

    if which in ("all", "unseen"):
        for cid, name in STATIONS:
            print(f"Station {name} ({cid}): {meta[cid]['STATION_NAME']}", flush=True)
            for winter, (start, end) in WINTERS.items():
                sd.cached(
                    eccc_path(cid, winter),
                    lambda cid=cid, start=start, end=end: ns.climate(cid, start, end),
                )

    todo: list[tuple[str, float, float, float | None, dt.date, dt.date, Path]] = []
    if which in ("all", "unseen"):
        for cid, name in STATIONS:
            lat, lon, elev = sd.point_of(cid, meta)
            for winter, (start, end) in WINTERS.items():
                path = om_path(cid, winter)
                if not path.exists():
                    todo.append((f"{name} ({cid}) {winter}", lat, lon, elev, start, end, path))
    if which in ("all", "kitimat"):
        path = kitimat_om_path()
        if not path.exists():
            lat, lon, elev = KITIMAT_POINT
            todo.append(("Kitimat Forest Ave (1064324)", lat, lon, elev,
                         KITIMAT_SPAN[0], KITIMAT_SPAN[1], path))

    est = sum(computed_weight(len(POOL), 1, start, end) for *_, start, end, _ in todo)
    print(f"Open-Meteo Historical Forecast estimate: {len(todo)} calls, "
          f"{est:.2f} computed weighted calls (budget {budget:.0f})", flush=True)
    if est > budget:
        raise SystemExit(f"Estimated cost {est:.2f} exceeds budget {budget:.0f}: nothing fetched")

    recent: list[tuple[float, float]] = []
    logged: list[dict] = []
    for label, lat, lon, elev, start, end, path in todo:
        weight = computed_weight(len(POOL), 1, start, end)
        sd.throttle(recent, weight)
        url = historical_forecast_url(lat, lon, elev, start, end)
        before_n = len(om.usage)
        data = om.get_json(url)
        h = data.get("hourly") or {}
        expected = pd.date_range(start, periods=24 * ((end - start).days + 1), freq="h")
        if not pd.to_datetime(h.get("time", [])).equals(expected):
            raise ValueError(f"Incomplete Historical Forecast response for {label}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
        rec = om.usage[-1] if len(om.usage) > before_n else {}
        logged.append({
            "label": label,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "models": len(POOL),
            "variables": 1,
            "computed_weight": round(weight, 4),
            "header_cost": float(rec["cost"]) if rec.get("cost") is not None else None,
            "remaining": rec.get("remaining"),
            "limit": rec.get("limit"),
            "window": rec.get("window"),
        })

    prior = _append_fetch_log(logged, sd.eccc_requests[0])
    print(om.usage_summary(), flush=True)
    print(f"Cumulative logged Open-Meteo: {prior['total_calls']} calls, "
          f"{prior['total_header_cost']:.2f} header weighted "
          f"({prior['total_computed_weight']:.2f} computed)", flush=True)


def extract_t925_frame(payload: dict, hours: pd.DatetimeIndex) -> pd.DataFrame:
    """Extract per-model temperature_925hPa series aligned to UTC hours."""
    h = payload.get("hourly") or {}
    index = pd.to_datetime(h.get("time", []), utc=True)
    frame = pd.DataFrame(index=hours)
    for m in POOL:
        am = DOCS_IDS.get(m, m)
        vals = h.get(f"temperature_925hPa_{am}")
        if vals is None and len(POOL) == 1:
            vals = h.get("temperature_925hPa")
        frame[m] = pd.Series(vals, index=index, dtype=float) if vals is not None else float("nan")
    return frame


def airport_winter(cid: str, winter: str, *,
                   eccc_path_fn=eccc_path,
                   om_path_fn=om_path) -> tuple[pd.DataFrame, dict]:
    """Score airport form of rule W for one station and winter."""
    start, end = WINTERS[winter]
    hours = pd.date_range(start, periods=24 * ((end - start).days + 1), freq="h", tz="UTC")
    station = ns.station_frame(eccc_path_fn(cid, winter))
    if station.index.has_duplicates:
        station = station[~station.index.duplicated(keep="last")]
    rows = station.reindex(hours)
    rows["absent"] = ~hours.isin(station.index)

    om_file = om_path_fn(cid, winter)
    if not om_file.exists():
        raise FileNotFoundError(f"Missing Historical Forecast cache: {om_file}. Run with --fetch.")
    t925 = extract_t925_frame(json.loads(om_file.read_text()), hours)

    rows["tw"] = phase.wet_bulb(rows.TEMP, rows.RELATIVE_HUMIDITY)
    rows["baseline"] = rows.tw.map(phase.hour_share).eq(1)
    rows["rain"], rows["snow"] = zip(*(
        nrs.truth_classes(t) if pd.notna(t) else (False, False)
        for t in rows.WEATHER_ENG_DESC
    ))
    rows["mixed"] = [is_mixed(t) for t in rows.WEATHER_ENG_DESC]
    rows["falling"] = rows.truth.isin(["snow", "precip"])
    rows["valid_t925"] = t925.notna().sum(axis=1)
    rows["t925_median"] = t925.median(axis=1)
    rows["t925_above_zero"] = t925.gt(0.0).sum(axis=1)
    rows["switch"] = [
        warm_nose_switch(
            falling=falling,
            baseline="snow" if baseline else None,
            air=air,
            models=[(v, None, None) for v in vals],
            airport=True,
        )
        for falling, baseline, air, vals in zip(
            rows.falling, rows.baseline, rows.TEMP, t925.to_numpy(), strict=True
        )
    ]

    missing = {}
    for m in POOL:
        na_mask = t925[m].isna()
        valid_idx = hours[~na_mask]
        first_valid = valid_idx[0].strftime("%Y-%m-%d %H:%M") if len(valid_idx) else "none"
        missing[m] = (
            int(na_mask.sum()),
            len(hours) - int(na_mask.sum()),
            first_valid,
            nrs.missing_spans(hours, na_mask),
        )
    return rows, missing


def latest_hour_obs(git, rev: str, issued: int) -> tuple[float | None, float | None, float | None, float | None]:
    """From the archived hourly SWOB at rev, return (bucket_1h_mm, depth_prev, depth_curr, depth_change_cm)
    for the latest completed UTC hour ending at end = issued - issued % 3600."""
    end = issued - issued % 3600
    prev = end - 3600
    wanted = [iso(prev), iso(end)]
    by_t = {
        t: p
        for month in {s[:7] for s in wanted}
        for t, p in nrs.archive(git, rev, month, wanted)
    }
    p_end = by_t.get(end)
    p_prev = by_t.get(prev)
    bucket = obs._num_flagged(p_end, "rnfl_amt_pst1hr") if p_end else None
    d_prev = obs._num_flagged(p_prev, "avg_snw_dpth_pst5mts") if p_prev else None
    d_curr = obs._num_flagged(p_end, "avg_snw_dpth_pst5mts") if p_end else None
    delta = (d_curr - d_prev) if (d_prev is not None and d_curr is not None) else None
    return bucket, d_prev, d_curr, delta


def kitimat_replay(om_file: Path | None = None) -> dict:
    """Run Wd Kitimat replay with Historical Forecast 925 hPa and origin/data SWOB archive."""
    om_file = om_file or kitimat_om_path()
    if not om_file.exists():
        raise FileNotFoundError(f"Missing Kitimat Historical Forecast cache: {om_file}. Run with --fetch.")
    payload = json.loads(om_file.read_text())
    h = payload["hourly"]
    t925_by_hour: dict[str, dict[str, float | None]] = {}
    times = h["time"]
    for m in POOL:
        am = DOCS_IDS.get(m, m)
        vals = h.get(f"temperature_925hPa_{am}") or [None] * len(times)
        for ts, v in zip(times, vals, strict=True):
            t925_by_hour.setdefault(ts[:16], {})[m] = v

    commits = subprocess.check_output(
        ["git", "log", "--reverse", "--format=%H", nrs.DATA, "--", "kitimat/now_log.jsonl"],
        cwd=ROOT, text=True,
    ).splitlines()
    counts, seen, checks, switches = Counter(), set(), {}, []
    stale_check = None
    with subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as git:
        logs = nrs.blob(git, nrs.DATA, "now_log.jsonl").splitlines()
        depths = {
            t: obs._num_flagged(p, "avg_snw_dpth_pst5mts")
            for month in ("2026-11", "2026-12")
            for t, p in nrs.archive(git, nrs.DATA, month)
        }
        for rev, line in zip(commits, logs, strict=True):
            entry = json.loads(line)
            issue = entry["issued_at"]
            pn = entry["now"]["precip_now"]
            stamp = pn["observed_at"]
            repeat = issue.startswith("2026-12-14T15:55") and stamp.startswith("2026-12-14T15:09")
            if stamp in seen:
                counts["repeated"] += 1
                if not repeat:
                    continue
            seen.add(stamp)
            if not pn["falling"]:
                counts["dry"] += 1
                continue
            block = json.loads(nrs.blob(git, rev, "now.json"))
            if block["precip_now"] != pn:
                raise ValueError((rev, "observation mismatch"))
            vf = block["values_from"]
            air = nrs.minute_air(block, stamp)
            if pn["wet_bulb_from"] != "minute" and air is not None and vf["humidity"] == "minute":
                tw = round(float(phase.wet_bulb(air, block["humidity"])), 1)
                block["precip_now"] = dict(pn, wet_bulb=tw, wet_bulb_from="minute")
                counts["recomputed"] += 1
            sources = entry["strip"][0]["by_source"]
            scores = json.loads(nrs.blob(git, rev, "scores.json"))
            if not hourly.phase_fixes(sources, scores, 1) or block["precip_now"]["wet_bulb_from"] != "minute":
                raise ValueError((rev, "cannot use the minute baseline"))
            baseline = nowcast.condition(block, None, station_values=entry["now"])[0]["class"]
            if baseline != "snow":
                counts["other_phase"] += 1
                continue

            issued, observed = nrs.seconds(issue), nrs.seconds(stamp)
            bucket, d_prev, d_curr, d_change = latest_hour_obs(git, rev, issued)
            live_models = nrs.model_hour(git, rev, entry)
            fc_key = entry["now"]["condition"]["forecast_hour"][:16]
            hf_t925 = t925_by_hour.get(fc_key, {})

            model_tuples = []
            model_detail = {}
            for m in POOL:
                t925_val = hf_t925.get(m)
                mm, _snow, code = live_models.get(m, (None, None, None))
                model_tuples.append((t925_val, mm, code))
                model_detail[m] = (t925_val, mm, code)

            change = warm_nose_switch(
                falling=pn["falling"],
                baseline=baseline,
                air=air,
                models=model_tuples,
                issued=issued,
                observed=observed,
                bucket_1h_mm=bucket,
                depth_change_cm=d_change,
                airport=False,
            )
            valid_vals = [v for v, _, _ in model_tuples if _finite(v) is not None]
            med = statistics.median(valid_vals) if valid_vals else None
            pos = sum(1 for v in valid_vals if v > 0.0)
            row = dict(
                observed=stamp,
                issue=issue,
                baseline=baseline,
                result="rain" if change else baseline,
                air=air,
                bucket_1h_mm=bucket,
                depth_prev=d_prev,
                depth_curr=d_curr,
                depth_change_cm=d_change,
                t925_valid=len(valid_vals),
                t925_median=med,
                t925_above_zero=pos,
                models=model_detail,
                forecast=entry["now"]["condition"]["forecast_hour"],
            )
            if repeat:
                stale_check = row
                continue
            key = stamp[8:16]
            if key in WD_EXPECTED and stamp.startswith("2026-12"):
                checks[key] = row
            counts["snow"] += 1
            if change:
                start = observed - observed % 3600
                depth_seq = [depths.get(start + k * 3600) for k in range(3)]
                row["depth_seq"] = depth_seq
                row["rise"] = any(nrs.depth_rise(a, b) for a, b in zip(depth_seq, depth_seq[1:]))
                switches.append(row)
        git.stdin.close()

    if WD_EXPECTED.keys() != checks.keys():
        raise ValueError(("missing Wd regression rows", WD_EXPECTED.keys() - checks.keys()))
    hits = sum(checks[k]["baseline"] == "snow" and checks[k]["result"] == v
               for k, v in WD_EXPECTED.items())
    return dict(
        counts=counts,
        checks=checks,
        hits=hits,
        total=len(WD_EXPECTED),
        passed=hits == len(WD_EXPECTED),
        switches=switches,
        stale_check=stale_check,
        unique=len(seen),
        issues=len(logs),
    )


def evaluate_stations(winters_by_station: dict[str, dict[str, tuple[pd.DataFrame, dict]]],
                      stations=STATIONS) -> tuple[list[tuple[str, str]], list[tuple[str, str, str]]]:
    """Drop any station with no usable WEATHER_ENG_DESC; return (kept, dropped)."""
    kept = []
    dropped = []
    for cid, name in stations:
        counts = {w: int(winters_by_station[w][cid][0].truth.notna().sum()) for w in WINTERS}
        if any(c == 0 for c in counts.values()):
            reason = ", ".join(f"{w}: {c} usable descriptions" for w, c in counts.items())
            dropped.append((cid, name, reason))
        else:
            kept.append((cid, name))
    return kept, dropped


def fmt_c(value: float | None, decimals: int = 1) -> str:
    if value is None or not math.isfinite(value):
        return "?"
    return f"{value:.{decimals}f} [{32.0 + value * 1.8:.{decimals}f}]"


def build_report(
    winters_by_station: dict[str, dict[str, tuple[pd.DataFrame, dict]]],
    kitimat: dict | None = None,
    meta: dict | None = None,
    fetch_log: dict | None = None,
    stations=STATIONS,
) -> str:
    """Build docs/research/now_rain_warm/results.md for pre-registered rule W."""
    kept, dropped = evaluate_stations(winters_by_station, stations=stations)
    void = len(kept) < MIN_STATIONS

    gates: list[bool] = []
    scores: list[list] = []
    station_scores: list[list] = []
    counts_rows: list[list] = []
    exclusion_rows: list[list] = []
    hazard_rows: list[list] = []
    mixed_rows: list[list] = []
    gap_rows: list[list] = []

    def add_counts(winter: str, sample: str, rows: pd.DataFrame):
        changed = rows.switch
        baseline_snow = int((rows.baseline & rows.snow).sum())
        cand_air = rows.falling & rows.baseline & rows.TEMP.ge(0.0)
        cand_n = cand_air & rows.valid_t925.ge(WARM_MIN_MODELS)
        cand_med = cand_n & rows.t925_median.ge(WARM_MEDIAN_MIN_C)
        counts_rows.append([
            winter, sample, len(rows), int(rows.absent.sum()),
            int((rows.truth.isna() & ~rows.absent).sum()),
            int(rows.truth.eq("dry").sum()), int(rows.falling.sum()),
            int(rows.snow.sum()), baseline_snow,
        ])
        exclusion_rows.append([
            winter, sample, int((rows.falling & rows.tw.isna()).sum()),
            int((rows.falling & rows.baseline).sum()), int(cand_air.sum()),
            int((cand_air & rows.valid_t925.lt(WARM_MIN_MODELS)).sum()),
            int((cand_n & rows.t925_median.lt(WARM_MEDIAN_MIN_C)).sum()),
            int((cand_med & ~changed).sum()),
            int(changed.sum()),
        ])

    def add_hazards(winter: str, sample: str, rows: pd.DataFrame):
        changed = rows.switch
        for term in ("Freezing Rain", "Freezing Drizzle", "Ice Pellets"):
            mask = rows.WEATHER_ENG_DESC.str.contains(term, case=False, na=False)
            hazard_rows.append([
                winter, sample, term, int(mask.sum()),
                int((mask & rows.baseline).sum()), int((mask & changed).sum()),
            ])
        mixed_mask = rows.mixed
        mixed_rows.append([
            winter, sample, int(mixed_mask.sum()),
            int((mixed_mask & rows.baseline).sum()), int((mixed_mask & changed).sum()),
        ])

    for winter in WINTERS:
        station_frames = []
        for cid, name in kept:
            rows, missing = winters_by_station[winter][cid]
            station_frames.append(rows)
            changed = rows.switch
            rain = int((changed & rows.rain).sum())
            lost = int((changed & rows.snow).sum())
            mixed_sw = int((changed & rows.mixed).sum())
            baseline = int((rows.baseline & rows.snow).sum())
            wa, wb, wc = winter_gates_w(rain, lost, baseline)
            pct = f"{lost / baseline:.2%}" if baseline else "n/a"
            station_scores.append([
                winter, name,
                f"{rain} rain vs {lost} snow ({nrs.mark(wa)})",
                f"{lost}/{baseline} ({pct}, {nrs.mark(wb)})",
                f"{rain} ({nrs.mark(wc)})",
                mixed_sw,
            ])
            for m, (n_na, n_ok, first_ok, span) in missing.items():
                gap_rows.append([winter, name, LABELS[m], n_na, n_ok, first_ok, span])

        if not void:
            pooled = pd.concat(station_frames)
            changed = pooled.switch
            rain = int((changed & pooled.rain).sum())
            lost = int((changed & pooled.snow).sum())
            baseline = int((pooled.baseline & pooled.snow).sum())
            wa, wb, wc = winter_gates_w(rain, lost, baseline)
            gates.extend([wa, wb, wc])
            pct = f"{lost / baseline:.2%}" if baseline else "n/a"
            scores.extend([
                ["Wa", f"{winter} (pooled)", f"{rain} rain corrections vs {lost} snow losses (need >= 2x)", nrs.mark(wa)],
                ["Wb", f"{winter} (pooled)", f"{lost}/{baseline} snow calls lost ({pct}, limit 3%)", nrs.mark(wb)],
                ["Wc", f"{winter} (pooled)", f"{rain} corrected rain hours (need >= 10)", nrs.mark(wc)],
            ])
            add_counts(winter, "Pooled", pooled)
            add_hazards(winter, "Pooled", pooled)
            for cid, name in kept:
                rows, _ = winters_by_station[winter][cid]
                add_counts(winter, name, rows)
                add_hazards(winter, name, rows)
        else:
            scores.extend([
                ["Wa", f"{winter} (pooled)", f"VOID ({len(kept)} of {MIN_STATIONS} stations)", "VOID"],
                ["Wb", f"{winter} (pooled)", f"VOID ({len(kept)} of {MIN_STATIONS} stations)", "VOID"],
                ["Wc", f"{winter} (pooled)", f"VOID ({len(kept)} of {MIN_STATIONS} stations)", "VOID"],
            ])

    if kitimat is not None:
        gates.append(kitimat["passed"])
        scores.append([
            "Wd", "Kitimat Forest Ave",
            f"{kitimat['hits']}/{kitimat['total']} regression checks",
            nrs.mark(kitimat["passed"]),
        ])

    verdict = "VOID" if void else nrs.mark(all(gates))

    station_meta_rows = []
    if meta:
        for cid, name in stations:
            p = meta.get(cid, {})
            lat, lon, elev = sd.point_of(cid, meta) if cid in meta else (float("nan"), float("nan"), None)
            elev_s = f"{elev:.1f} m [{elev * 3.28084:.0f} ft]" if elev is not None else "?"
            status = "kept" if any(c == cid for c, _ in kept) else "dropped"
            station_meta_rows.append([name, cid, p.get("STATION_NAME", ""), f"{lat:.4f}", f"{lon:.4f}", elev_s, status])

    parts = [
        verdict,
        "## Registered warm-nose Rain switch (rule W), 14 December 2026",
        nrs.table(["Gate", "Sample", "Result", "Mark"], scores),
        "Pre-registered in `docs/ALGORITHM.md` (14 December 2026, before any result). "
        "All gates must pass in each winter (stations pooled) plus Wd on Kitimat. "
        "Wa requires corrected rain hours at least twice snow losses; Wb allows at most 3% "
        "of baseline truth-snow hours lost; Wc requires at least 10 corrected rain hours per winter; "
        "Wd checks the 11 Kitimat Forest Ave regression cases in live form.",
        "**Archive caveat:** Model 925 hPa temperatures come from the Open-Meteo Historical Forecast API "
        "(stitched short-lead runs, close to what 'now' uses live). This is not an issue-time archive.",
    ]

    if dropped:
        dropped_text = "; ".join(f"{name} ({cid}: {reason})" for cid, name, reason in dropped)
        parts.append(f"**Dropped stations (no weather descriptions):** {dropped_text}. "
                     f"Remaining: {len(kept)} (minimum required: {MIN_STATIONS}).")
    else:
        parts.append(f"All {len(kept)} pre-registered airports reported usable `WEATHER_ENG_DESC` in both winters; "
                     "no station was dropped.")

    parts.extend([
        "## Open-Meteo documentation and API usage",
        "Checked 14 December 2026 against "
        "`https://open-meteo.com/en/docs/historical-forecast-api` and `https://open-meteo.com/en/pricing`. "
        "Free tier (non-commercial): 600 calls/min, 5,000 calls/hour, 10,000 calls/day, 300,000 calls/month. "
        "Call weighting: 1 standard call covers up to 10 variables over up to 2 weeks (14 days) for 1 location; "
        "larger requests scale fractionally as `(variables / 10) * (days / 14)` (minimum 1.0 per call; e.g. "
        "15 variables over 2 weeks = 1.5 calls, 4 weeks = 3.0 calls). Multi-model requests multiply by model count.",
        nrs.table(
            ["Model", "API model ID", "Documented archive start (Historical Forecast API)"],
            [[LABELS[m], DOCS_IDS.get(m, m), DOCS_ARCHIVE_START[m]] for m in POOL],
        ),
    ])

    if fetch_log:
        parts.append(
            f"Historical Forecast fetch logged {fetch_log['total_calls']} HTTP calls: "
            f"{fetch_log['total_header_cost']:.2f} weighted calls from `X-RateLimit-Cost` headers "
            f"({fetch_log['total_computed_weight']:.2f} computed; limit {BUDGET:.0f} weighted calls)."
        )

    parts.append("## Counts and exclusions")
    if station_meta_rows:
        parts.append(nrs.table(["Station", "Climate ID", "ECCC name", "Lat", "Lon", "Elevation", "Status"],
                               station_meta_rows))
    parts.append(
        "1 November to 31 March UTC in both winters. Absent hours, unknown descriptions (NA) and dry hours "
        "are excluded from phase scoring. Truth classes and unrounded hourly wet-bulb match `now_rain_switch.py`: "
        "snow, flurries or ice pellets without rain or drizzle count as snow; rain or drizzle without a snow "
        "term count as rain; mixed descriptions earn no correction. Airport rule W requires air >= 0.0 °C [32.0 °F], "
        "at least 5 deterministic models with finite `temperature_925hPa`, median >= +1.0 °C [33.8 °F], "
        "and at least two thirds strictly above 0.0 °C [32.0 °F]."
    )
    if counts_rows:
        parts.append(nrs.table(
            ["Winter", "Sample", "Hours", "Absent", "NA", "Dry", "Precipitation", "True snow",
             "True snow called Snow"],
            counts_rows,
        ))
        parts.append(nrs.table(
            ["Winter", "Sample", "Precip missing Tw", "Baseline Snow", "Air >= 0 °C [32 °F]",
             "Under 5 valid T925", "Median < +1.0 °C [33.8 °F]", "Failed 2/3 > 0 °C [32 °F]", "Switched"],
            exclusion_rows,
        ))

    if kitimat is not None:
        c = kitimat["counts"]
        parts.append("## Kitimat Forest Ave regression (Wd) and replay")
        parts.append(
            f"Kitimat Forest Ave (1064324, 54.0564 N, 128.6041 W, 106 m [348 ft]), archived on `origin/data` "
            f"at `{nrs.DATA}` (28 November 05:10 to 14 December 17:11 UTC). {kitimat['issues']} issues, "
            f"{c['repeated']} repeats removed, {kitimat['unique']} first observations ({c['dry']} dry, "
            f"{c['other_phase']} other falling phase, {c['snow']} falling with baseline Snow; "
            f"{c['recomputed']} older wet-bulbs recomputed using the shipped minute fallback)."
        )
        wd_rows = []
        for stamp, exp in WD_EXPECTED.items():
            row = kitimat["checks"][stamp]
            wd_rows.append([
                stamp,
                row["forecast"][11:16],
                fmt_c(row["air"]),
                nrs.amount(row["bucket_1h_mm"]),
                nrs.amount(row["depth_change_cm"], 2.54),
                f"{row['t925_above_zero']}/{row['t925_valid']}",
                fmt_c(row["t925_median"], 2),
                exp,
                row["result"],
                nrs.mark(row["baseline"] == "snow" and row["result"] == exp),
            ])
        parts.append(nrs.table(
            ["Observed UTC", "Fcst hr", "Air °C [°F]", "Bucket 1h mm [in]", "Depth Δ cm [in]",
             "T925 > 0", "T925 med °C [°F]", "Expected", "Got", "Mark"],
            wd_rows,
        ))
        if kitimat.get("stale_check"):
            sc = kitimat["stale_check"]
            parts.append(
                f"Sanity check (report only): stale 14T15:55 republication of 14T15:09 stayed `{sc['result']}` "
                "(blocked by the 20-minute air freshness gate)."
            )
        rises = sum(r["rise"] for r in kitimat["switches"])
        parts.append(
            f"All Kitimat switches in the archive (report only): {len(kitimat['switches'])} observations "
            f"({rises} with a >= 1 cm [0.4 in] snow-depth rise in the observation hour or next hour)."
        )
        if kitimat["switches"]:
            sw_rows = []
            for r in kitimat["switches"]:
                sw_rows.append([
                    r["observed"][8:16],
                    r["issue"][11:19],
                    fmt_c(r["air"]),
                    nrs.amount(r["bucket_1h_mm"]),
                    nrs.amount(r["depth_change_cm"], 2.54),
                    f"{r['t925_above_zero']}/{r['t925_valid']}",
                    fmt_c(r["t925_median"], 2),
                    " -> ".join(nrs.amount(v, 2.54) for v in r["depth_seq"]),
                ])
            parts.append(nrs.table(
                ["Observed", "Issued", "Air °C [°F]", "Bucket 1h mm [in]", "Depth Δ cm [in]",
                 "T925 > 0", "T925 med °C [°F]", "Depth sequence cm [in]"],
                sw_rows,
            ))

    parts.append("## Each station alone, report only")
    parts.append("Report only; the pass rule uses the kept stations pooled per winter.")
    if station_scores:
        parts.append(nrs.table(
            ["Winter", "Station", "Wa (rain vs snow loss)", "Wb (snow calls lost)",
             "Wc (corrected rain)", "Mixed switched"],
            station_scores,
        ))

    parts.append("## Freezing precipitation, ice pellets and mixed hours, report only")
    parts.append("Freezing Rain, Freezing Drizzle and Ice Pellets counts include multi-term descriptions.")
    if hazard_rows:
        parts.append(nrs.table(
            ["Winter", "Sample", "Term", "Hours", "Baseline Snow", "Switched to Rain"],
            hazard_rows,
        ))
    parts.append("Mixed hours: ECCC description names both a liquid word (rain/drizzle) and a snow/pellet word.")
    if mixed_rows:
        parts.append(nrs.table(
            ["Winter", "Sample", "Mixed hours", "Baseline Snow", "Switched to Rain"],
            mixed_rows,
        ))

    parts.append("## Models lacking 925 hPa data, report only")
    parts.append("Open-Meteo Historical Forecast `temperature_925hPa` missing hours across all 3,624 UTC hours per winter.")
    if gap_rows:
        parts.append(nrs.table(
            ["Winter", "Station", "Model", "Missing hours", "Valid hours", "First valid UTC", "Missing span (UTC)"],
            gap_rows,
        ))

    parts.extend([
        "## Reproduction",
        "Run `uv run python backend/scripts/now_rain_warm.py --test all --fetch` then "
        "`uv run python backend/scripts/now_rain_warm.py --test all` (or `--test unseen` / `--test kitimat`). "
        "[Registration](../../ALGORITHM.md). " + eccc.CREDIT + " " + om.CREDIT + ".",
    ])
    return "\n\n".join(parts) + "\n"


def run_unseen() -> dict[str, dict[str, tuple[pd.DataFrame, dict]]]:
    return {
        winter: {cid: airport_winter(cid, winter) for cid, _ in STATIONS}
        for winter in WINTERS
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", choices=("all", "unseen", "kitimat"), default="all",
                        help="which test to run (default: all)")
    parser.add_argument("--fetch", action="store_true",
                        help="fetch missing ECCC and Open-Meteo Historical Forecast inputs")
    args = parser.parse_args(argv)

    if args.fetch:
        fetch_all(args.test)
        return

    meta_path = CACHE / "stations.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else None
    log_path = CACHE / "fetch_log.json"
    fetch_log = json.loads(log_path.read_text()) if log_path.exists() else None

    if args.test == "kitimat":
        k = kitimat_replay()
        print(f"Wd: {nrs.mark(k['passed'])} ({k['hits']}/{k['total']} regression checks, "
              f"{len(k['switches'])} total switches)")
        for stamp, exp in WD_EXPECTED.items():
            row = k["checks"][stamp]
            print(f"  {stamp}  fcst={row['forecast'][11:16]}  air={row['air']}  "
                  f"bucket={row['bucket_1h_mm']}  d_chg={row['depth_change_cm']}  "
                  f"t925={row['t925_above_zero']}/{row['t925_valid']} med={row['t925_median']}  "
                  f"exp={exp} got={row['result']}")
        return

    winters_by_station = run_unseen()
    k = kitimat_replay() if args.test == "all" else None
    result = build_report(winters_by_station, kitimat=k, meta=meta, fetch_log=fetch_log)
    if args.test == "all":
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(result)
    print(result, end="")


if __name__ == "__main__":
    main()
