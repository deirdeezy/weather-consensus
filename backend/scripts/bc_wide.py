"""BC-wide weighting test registered in docs/research/bc_wide/PREREGISTRATION.md."""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import gzip
import hashlib
import json
import math
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

SCRIPT = Path(__file__).resolve()
ROOT = SCRIPT.parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import consensus as cs  # noqa: E402
from wxc.daily import hourly_to_daily  # noqa: E402
from wxc.eccc import daily_url, parse_daily  # noqa: E402

OUT = ROOT / "docs/research/bc_wide"
REG = OUT / "PREREGISTRATION.md"
RESULT = OUT / "results.md"
STATE = OUT / "verdict.json"
CACHE = ROOT / "data/cache/bc_wide"
TRUTH_DIR = CACHE / "truth"
DEFAULT_STATIONS = ROOT / "data/store/stations/bc.json"

POOL = json.loads((ROOT / "config/sources.json").read_text())["deterministic_pool"]
RUN_START = dt.date(2026, 9, 18)
RUN_END = dt.date(2026, 12, 17)
TRUTH_START = "2026-09-15"
TRUTH_END = "2026-12-18"
TRUTH_LIMIT = 1000
ALL_LEADS = tuple(range(1, 8))
SCORE_LEADS = tuple(range(1, 6))
MARK4_LEADS = (1, 3, 5)
MIN_STATION_DAYS = 60
MIN_SCORED_DAYS = 20
BOOT_DRAWS = 1000
BOOT_SEED = 0
USER_AGENT = "weather-research"
MAX_WORKERS = 4
MAX_FETCH_ERRORS = 5

ROW_COLS = [
    "station_id",
    "station_name",
    "group",
    "elevation_m",
    "var",
    "date",
    "lead",
    "obs",
    "plain",
    "habit",
    "weighted",
]

BORROW_COLS = [
    "station_id",
    "station_name",
    "donor_id",
    "donor_name",
    "distance_km",
    "height_diff_m",
    "var",
    "date",
    "lead",
    "obs",
    "plain",
    "weighted",
    "borrowed",
]


def load_stations(path: Path) -> list[dict]:
    """Load station list from JSON object with a 'stations' key."""
    payload = json.loads(Path(path).read_text())
    out = []
    for row in payload["stations"]:
        elev = row.get("elevation_m")
        out.append({
            "id": str(row["id"]),
            "name": str(row["name"]),
            "lat": float(row["lat"]),
            "lon": float(row["lon"]),
            "elevation_m": None if elev is None else float(elev),
        })
    return out


def station_group(lat: float, lon: float, elevation_m: float | None) -> str:
    """Classify a BC station into north, coast or inland."""
    if lat >= 54.0:
        return "north"
    if lon < -122.0 and elevation_m is not None and elevation_m <= 250.0:
        return "coast"
    return "inland"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometres between two coordinates."""
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def nearest_other_stations(stations: list[dict]) -> dict[str, dict]:
    """For each station id, find the nearest other station, distance_km and height_diff_m."""
    out = {}
    for a in stations:
        best = None
        best_dist = float("inf")
        for b in stations:
            if b["id"] == a["id"]:
                continue
            d = haversine_km(a["lat"], a["lon"], b["lat"], b["lon"])
            if d < best_dist:
                best_dist = d
                best = b
        if best is not None:
            if a["elevation_m"] is not None and best["elevation_m"] is not None:
                hdiff = abs(a["elevation_m"] - best["elevation_m"])
            else:
                hdiff = float("nan")
            out[a["id"]] = {
                "donor_id": best["id"],
                "donor_name": best["name"],
                "distance_km": best_dist,
                "height_diff_m": hdiff,
            }
    return out


def distance_bin(km: float) -> str:
    if km < 10.0:
        return "under 10 km"
    if km < 25.0:
        return "10 to 25 km"
    if km < 50.0:
        return "25 to 50 km"
    return "over 50 km"


def height_diff_bin(diff_m: float) -> str:
    if not np.isfinite(diff_m):
        return "unknown"
    if diff_m < 100.0:
        return "under 100 m"
    if diff_m < 300.0:
        return "100 to 300 m"
    return "300 m or more"


def _write_json_atomic(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, allow_nan=False).encode("utf-8")
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    part = Path(stream.name)
    try:
        with stream:
            stream.write(payload)
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)


def http_get(url: str, *, tries: int = 3, timeout: int = 120, sleep=time.sleep) -> dict:
    """GET JSON from a public endpoint with our User-Agent header."""
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.load(resp)
        except Exception:
            if attempt == tries - 1:
                raise
            sleep(3 * (attempt + 1))
    raise RuntimeError("unreachable")


def fetch_station_truth(climate_id: str, fetch=http_get) -> dict:
    """Fetch all GeoMet climate-daily pages for one station."""
    url = daily_url(climate_id, TRUTH_START, TRUTH_END, limit=TRUTH_LIMIT)
    features = []
    while url:
        page = fetch(url)
        features.extend(page.get("features", []))
        url = next((lk["href"] for lk in page.get("links", []) if lk.get("rel") == "next"), None)
    return {"type": "FeatureCollection", "features": features}


def fetch_truth(
    stations: list[dict],
    truth_dir: Path = TRUTH_DIR,
    *,
    fetch=http_get,
    max_workers: int = MAX_WORKERS,
    max_errors: int = MAX_FETCH_ERRORS,
) -> dict:
    """Fetch truth files for stations not yet cached, up to 4 at a time, stopping on repeated errors."""
    truth_dir.mkdir(parents=True, exist_ok=True)
    workers = max(1, min(MAX_WORKERS, int(max_workers)))
    skipped = 0
    pending = []
    for st in stations:
        target = truth_dir / f"{st['id']}.json"
        if target.is_file() and target.stat().st_size > 0:
            skipped += 1
        else:
            pending.append(st)

    saved = 0
    errors = 0
    stopped = False
    stop_event = threading.Event()
    lock = threading.Lock()

    def worker(st: dict) -> tuple[str, bool, str | None]:
        if stop_event.is_set():
            return st["id"], False, "stopped"
        try:
            data = fetch_station_truth(st["id"], fetch=fetch)
            _write_json_atomic(truth_dir / f"{st['id']}.json", data)
            return st["id"], True, None
        except Exception as err:
            return st["id"], False, str(err)

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        it = iter(pending)
        in_flight: dict[concurrent.futures.Future, dict] = {}

        def submit_next() -> bool:
            if stop_event.is_set():
                return False
            try:
                st = next(it)
            except StopIteration:
                return False
            in_flight[pool.submit(worker, st)] = st
            return True

        for _ in range(workers):
            if not submit_next():
                break

        while in_flight:
            done, _ = concurrent.futures.wait(
                in_flight, return_when=concurrent.futures.FIRST_COMPLETED
            )
            for fut in done:
                in_flight.pop(fut)
                _, ok, err = fut.result()
                with lock:
                    if ok:
                        saved += 1
                    elif err != "stopped":
                        errors += 1
                        if errors >= max_errors:
                            stopped = True
                            stop_event.set()
                if not stop_event.is_set():
                    submit_next()

    if stopped:
        raise SystemExit(f"Stopped after {errors} fetch errors (saved {saved}, skipped {skipped})")
    return {"saved": saved, "skipped": skipped, "errors": errors}


def load_truth_station(path: Path) -> pd.DataFrame:
    """Parse one cached GeoMet climate-daily JSON file using wxc.eccc.parse_daily."""
    if not path.is_file():
        return pd.DataFrame(columns=["tmax", "tmin", "pcp"])
    payload = json.loads(path.read_text())
    if not payload.get("features"):
        return pd.DataFrame(columns=["tmax", "tmin", "pcp"])
    obs = parse_daily(payload)
    if obs.index.has_duplicates:
        obs = obs[~obs.index.duplicated(keep="last")]
    return obs


def load_archive(
    archive_dir: Path,
    station_ids: list[str],
    *,
    models: list[str] = POOL,
    run_start: dt.date = RUN_START,
    run_end: dt.date = RUN_END,
    leads: tuple[int, ...] = ALL_LEADS,
) -> tuple[dict, dict]:
    """Read each archive file once, convert hourly to daily via hourly_to_daily, keep daily only.

    Returns (daily_forecasts, stats) where daily_forecasts maps:
        station_id -> var ('tmax' or 'tmin') -> lead -> target_date -> {model: value}
    """
    archive_dir = Path(archive_dir)
    station_set = set(station_ids)
    daily: dict[str, dict[str, dict[int, dict[dt.date, dict[str, float]]]]] = {
        sid: {"tmax": {L: {} for L in leads}, "tmin": {L: {} for L in leads}}
        for sid in station_ids
    }
    expected_files = 0
    read_files = 0
    missing_files = 0
    missing_by_model: dict[str, int] = {m: 0 for m in models}
    n_days = (run_end - run_start).days + 1

    for model in models:
        model_dir = archive_dir / model
        for offset in range(n_days):
            run_date = run_start + dt.timedelta(days=offset)
            expected_files += 1
            path = model_dir / f"{run_date.isoformat()}.json.gz"
            if not path.is_file():
                missing_files += 1
                missing_by_model[model] += 1
                continue
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                payload = json.load(fh)
            read_files += 1
            times_raw = payload.get("time") or []
            if not times_raw:
                continue
            times = pd.to_datetime(times_raw)
            points = payload.get("points") or {}
            for sid, rec in points.items():
                if sid not in station_set:
                    continue
                temps = rec.get("temperature_2m")
                if not temps or len(temps) != len(times):
                    continue
                dframe = hourly_to_daily(times, temps)
                for target_date, row in dframe.iterrows():
                    lead = (target_date - run_date).days
                    if lead not in leads:
                        continue
                    tmax = row["tmax"]
                    tmin = row["tmin"]
                    if pd.notna(tmax):
                        daily[sid]["tmax"][lead].setdefault(target_date, {})[model] = float(tmax)
                    if pd.notna(tmin):
                        daily[sid]["tmin"][lead].setdefault(target_date, {})[model] = float(tmin)

    stats = {
        "expected_files": expected_files,
        "read_files": read_files,
        "missing_files": missing_files,
        "missing_by_model": {m: c for m, c in missing_by_model.items() if c > 0},
    }
    return daily, stats


def build_lead_frame(
    lead_map: dict[dt.date, dict[str, float]],
    models: list[str],
    date_index: pd.Index,
) -> pd.DataFrame:
    """Build a gapless DataFrame (index=date objects, columns=models) for temperature_consensus."""
    if not lead_map:
        return pd.DataFrame(np.nan, index=date_index, columns=models, dtype=float)
    df = pd.DataFrame.from_dict(lead_map, orient="index")
    df = df.reindex(index=date_index, columns=models).astype(float)
    return df


def _station_overlap_days(daily_station: dict, obs: pd.DataFrame) -> int:
    """Count climate days with both forecast and truth (both high and low).

    PREREGISTRATION.md: 'Truth: ECCC climate-daily highs and lows for the same station
    and climate day. Stations with fewer than 60 days of both are left out and counted.'
    Literal reading implemented here: unique climate dates where the station has at least
    one forecast value and non-null truth tmax and tmin.
    """
    if obs.empty:
        return 0
    truth_both = set(obs.index[obs["tmax"].notna() & obs["tmin"].notna()])
    if not truth_both:
        return 0
    fc_high_dates: set[dt.date] = set()
    fc_low_dates: set[dt.date] = set()
    for dmap in daily_station["tmax"].values():
        fc_high_dates.update(dmap.keys())
    for dmap in daily_station["tmin"].values():
        fc_low_dates.update(dmap.keys())
    return len(truth_both & fc_high_dates & fc_low_dates)


def _date_index_for_lead(lead_map: dict[dt.date, dict[str, float]], obs: pd.DataFrame) -> pd.Index:
    """Continuous daily calendar index covering all forecast dates for this lead."""
    if not lead_map:
        return pd.Index([])
    first = min(lead_map.keys())
    last = max(lead_map.keys())
    if not obs.empty:
        first = min(first, obs.index.min())
    return pd.Index(pd.date_range(first, last, freq="D").date)


def _bias_and_mse(F: pd.DataFrame, obs_s: pd.Series, lead: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    E = F.sub(obs_s, axis=0)
    bias = cs._trailing(E, lead, cs.BIAS_DAYS, 10)
    mse = cs._trailing((E - bias).pow(2), lead, cs.WEIGHT_DAYS, 20)
    return bias, mse


def score_stations(
    stations: list[dict],
    daily: dict,
    truth: dict[str, pd.DataFrame],
    *,
    models: list[str] = POOL,
    leads: tuple[int, ...] = ALL_LEADS,
    min_station_days: int = MIN_STATION_DAYS,
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Score Weighted, Plain, Habit only, and Borrowing across all qualifying stations."""
    included = []
    excluded = []
    for st in stations:
        sid = st["id"]
        obs = truth.get(sid, pd.DataFrame(columns=["tmax", "tmin", "pcp"]))
        overlap = _station_overlap_days(daily[sid], obs)
        if overlap < min_station_days:
            excluded.append({"id": sid, "name": st["name"], "overlap_days": overlap})
        else:
            included.append(st)

    # Precompute per-station, per-var, per-lead frames, bias, mse, and consensus.
    row_parts = []
    donor_params: dict[tuple[str, str, int], tuple[pd.DataFrame, pd.DataFrame]] = {}
    recipient_frames: dict[tuple[str, str, int], tuple[pd.DataFrame, pd.Series, pd.Series]] = {}

    for st in included:
        sid = st["id"]
        grp = station_group(st["lat"], st["lon"], st["elevation_m"])
        obs = truth[sid]
        for var_name, col in (("high", "tmax"), ("low", "tmin")):
            for lead in leads:
                lead_map = daily[sid][col][lead]
                if not lead_map:
                    continue
                idx = _date_index_for_lead(lead_map, obs)
                F = build_lead_frame(lead_map, models, idx)
                obs_s = obs[col].reindex(idx).astype(float)

                tc = cs.temperature_consensus(F, obs_s, lead)
                bias, mse = _bias_and_mse(F, obs_s, lead)
                plain = F.mean(axis=1)
                habit = (F - bias).mean(axis=1)
                weighted = tc["consensus"]

                donor_params[(sid, var_name, lead)] = (bias, mse)
                recipient_frames[(sid, var_name, lead)] = (F, obs_s, weighted)

                valid = weighted.notna() & obs_s.notna()
                if not valid.any():
                    continue
                v_idx = idx[valid.to_numpy()]
                row_parts.append(pd.DataFrame({
                    "station_id": sid,
                    "station_name": st["name"],
                    "group": grp,
                    "elevation_m": np.nan if st["elevation_m"] is None else st["elevation_m"],
                    "var": var_name,
                    "date": pd.to_datetime(v_idx),
                    "lead": lead,
                    "obs": obs_s.loc[v_idx].to_numpy(dtype=float),
                    "plain": plain.loc[v_idx].to_numpy(dtype=float),
                    "habit": habit.loc[v_idx].to_numpy(dtype=float),
                    "weighted": weighted.loc[v_idx].to_numpy(dtype=float),
                }))

    rows_df = pd.concat(row_parts, ignore_index=True) if row_parts else pd.DataFrame(columns=ROW_COLS)

    # Borrowing: apply nearest other included station's habit fixes and weights.
    nearest = nearest_other_stations(included)
    borrow_parts = []
    for st in included:
        sid = st["id"]
        if sid not in nearest:
            continue
        info = nearest[sid]
        did = info["donor_id"]
        for var_name in ("high", "low"):
            for lead in SCORE_LEADS:
                rkey = (sid, var_name, lead)
                dkey = (did, var_name, lead)
                if rkey not in recipient_frames or dkey not in donor_params:
                    continue
                F_a, obs_a, weighted_a = recipient_frames[rkey]
                bias_b, mse_b = donor_params[dkey]
                bias_b = bias_b.reindex(F_a.index)
                mse_b = mse_b.reindex(F_a.index)
                Fbc = F_a - bias_b
                w = (1.0 / mse_b).where(Fbc.notna())
                w = w.where(np.isfinite(w))
                w = w.div(w.sum(axis=1), axis=0)
                w = cs.apply_guardrails(w)
                has = w.notna().any(axis=1)
                borrowed = (Fbc * w).sum(axis=1).where(has)
                plain_a = F_a.mean(axis=1)

                valid = weighted_a.notna() & obs_a.notna() & borrowed.notna()
                if not valid.any():
                    continue
                v_idx = F_a.index[valid.to_numpy()]
                borrow_parts.append(pd.DataFrame({
                    "station_id": sid,
                    "station_name": st["name"],
                    "donor_id": did,
                    "donor_name": info["donor_name"],
                    "distance_km": info["distance_km"],
                    "height_diff_m": info["height_diff_m"],
                    "var": var_name,
                    "date": pd.to_datetime(v_idx),
                    "lead": lead,
                    "obs": obs_a.loc[v_idx].to_numpy(dtype=float),
                    "plain": plain_a.loc[v_idx].to_numpy(dtype=float),
                    "weighted": weighted_a.loc[v_idx].to_numpy(dtype=float),
                    "borrowed": borrowed.loc[v_idx].to_numpy(dtype=float),
                }))

    borrow_df = (
        pd.concat(borrow_parts, ignore_index=True)
        if borrow_parts
        else pd.DataFrame(columns=BORROW_COLS)
    )
    meta = {
        "total_stations": len(stations),
        "included_stations": len(included),
        "excluded_stations": len(excluded),
        "excluded_list": excluded,
    }
    return rows_df, borrow_df, meta


def mae(df: pd.DataFrame, col: str) -> float:
    return float((df[col] - df["obs"]).abs().mean()) if len(df) else float("nan")


def bias(df: pd.DataFrame, col: str) -> float:
    return float((df[col] - df["obs"]).mean()) if len(df) else float("nan")


def pct_change(df: pd.DataFrame, col: str = "weighted", ref: str = "plain") -> float:
    r = mae(df, ref)
    c = mae(df, col)
    if not np.isfinite(r) or r == 0:
        return float("nan")
    return float(100.0 * (c / r - 1.0))


def within_2c(df: pd.DataFrame, col: str) -> float:
    if df.empty:
        return float("nan")
    return float(((df[col] - df["obs"]).abs() <= 2.0).mean())


def blocks(df: pd.DataFrame) -> pd.Series:
    """7-day calendar blocks kept together across stations."""
    dates = pd.to_datetime(df["date"])
    origin = dates.min()
    return (dates - origin).dt.days // 7


def interval(df: pd.DataFrame, col: str = "weighted", ref: str = "plain") -> np.ndarray:
    """95% block bootstrap interval for (col MAE minus ref MAE) on 7-day blocks."""
    if df.empty:
        return np.array([np.nan, np.nan])
    delta = (df[col] - df["obs"]).abs() - (df[ref] - df["obs"]).abs()
    stats = delta.groupby(blocks(df)).agg(["sum", "size"])
    draws = np.random.default_rng(BOOT_SEED).integers(len(stats), size=(BOOT_DRAWS, len(stats)))
    means = stats["sum"].to_numpy()[draws].sum(1) / stats["size"].to_numpy()[draws].sum(1)
    return np.percentile(means, [2.5, 97.5])


def diff_cf(c: float | None, nd: int = 3, signed: bool = False) -> str:
    if c is None or not np.isfinite(c):
        return "n/a"
    fmt = f"+.{nd}f" if signed else f".{nd}f"
    return f"{c:{fmt}} C ({c * 1.8:{fmt}} F)"


def marks_for_var(frame: pd.DataFrame, var_name: str) -> dict:
    """Evaluate pass marks 1 to 4 for one variable ('high' or 'low')."""
    a = frame[frame["var"] == var_name].copy()
    if not a.empty:
        a["date"] = pd.to_datetime(a["date"])
    a15 = a[a["lead"].isin(SCORE_LEADS)]

    # Mark 1: Pooled leads 1 to 5, MAE >= 10% lower than Plain and whole 95% CI < 0
    p_mae = mae(a15, "plain")
    w_mae = mae(a15, "weighted")
    chg = pct_change(a15, "weighted", "plain")
    lo, hi = interval(a15, "weighted", "plain")
    m1_ok = bool(
        len(a15) > 0
        and np.isfinite(p_mae)
        and p_mae > 0
        and w_mae <= 0.90 * p_mae
        and np.isfinite(hi)
        and hi < 0.0
    )

    # Mark 2 & Mark 3: Per-station on leads 1 to 5, stations with >= 20 scored days.
    # PREREGISTRATION.md: Mark 2 specifies stations with 20+ scored days; Mark 3 uses the
    # same eligible station set on leads 1 to 5 so tiny-sample stations do not distort %.
    eligible = {
        sid: g for sid, g in a15.groupby("station_id") if g["date"].nunique() >= MIN_SCORED_DAYS
    }
    n_elig = len(eligible)
    better_ids = [sid for sid, g in eligible.items() if mae(g, "weighted") < mae(g, "plain")]
    n_better = len(better_ids)
    share_better = (n_better / n_elig) if n_elig else float("nan")
    m2_ok = bool(n_elig > 0 and 4 * n_better >= 3 * n_elig)

    station_changes = {sid: pct_change(g, "weighted", "plain") for sid, g in eligible.items()}
    worse_ids = [
        sid
        for sid, g in eligible.items()
        if mae(g, "plain") > 0 and mae(g, "weighted") > 1.10 * mae(g, "plain")
    ]
    n_worse = len(worse_ids)
    share_worse = (n_worse / n_elig) if n_elig else float("nan")
    worst_sid = max(station_changes, key=station_changes.get) if station_changes else None
    worst_chg = station_changes[worst_sid] if worst_sid is not None else float("nan")
    m3_ok = bool(n_elig > 0 and 20 * n_worse <= n_elig)

    # Mark 4: Better than Plain on each of leads 1, 3 and 5
    lead_info = {}
    for lead in MARK4_LEADS:
        g = a[a["lead"] == lead]
        lp, lw = mae(g, "plain"), mae(g, "weighted")
        lead_info[str(lead)] = {
            "rows": int(len(g)),
            "plain_mae": lp,
            "weighted_mae": lw,
            "change_pct": pct_change(g, "weighted", "plain"),
            "better": bool(len(g) > 0 and np.isfinite(lp) and lw < lp),
        }
    m4_ok = all(v["better"] for v in lead_info.values())

    ci_text = (
        f"[{lo:.4f}, {hi:.4f}] C ([{lo * 1.8:.4f}, {hi * 1.8:.4f}] F)"
        if np.isfinite(lo) and np.isfinite(hi)
        else "n/a"
    )
    leads_text = ", ".join(
        f"lead {k}: {diff_cf(v['plain_mae'])} to {diff_cf(v['weighted_mae'])} ({v['change_pct']:+.2f}%)"
        if np.isfinite(v["change_pct"])
        else f"lead {k}: n/a"
        for k, v in lead_info.items()
    )
    m2_text = (
        f"{n_better}/{n_elig} ({100.0 * share_better:.1f}%)"
        if n_elig
        else "0 stations with 20+ scored days"
    )
    m3_text = (
        f"{n_worse}/{n_elig} ({100.0 * share_worse:.1f}%), worst {worst_chg:+.2f}%"
        if n_elig
        else "0 stations with 20+ scored days"
    )

    items = [
        {
            "number": 1,
            "name": "Pooled 10% lower",
            "needed": "MAE at least 10% lower than Plain on leads 1 to 5 and 95% CI below 0",
            "got": (
                f"{diff_cf(p_mae)} to {diff_cf(w_mae)} ({chg:+.2f}%), 95% CI {ci_text}"
                if np.isfinite(chg)
                else "n/a"
            ),
            "pass": m1_ok,
            "numbers": {
                "rows": int(len(a15)),
                "plain_mae": p_mae,
                "weighted_mae": w_mae,
                "change_pct": chg,
                "ci95_low": float(lo),
                "ci95_high": float(hi),
            },
        },
        {
            "number": 2,
            "name": "Three quarters of stations",
            "needed": "better than Plain at 75% or more of stations with 20+ scored days",
            "got": m2_text,
            "pass": m2_ok,
            "numbers": {
                "better": n_better,
                "eligible": n_elig,
                "share": share_better,
            },
        },
        {
            "number": 3,
            "name": "Few stations hurt",
            "needed": "at most 1 in 20 (5%) stations over 10% worse than Plain",
            "got": m3_text,
            "pass": m3_ok,
            "numbers": {
                "worse_over_10pct": n_worse,
                "eligible": n_elig,
                "share": share_worse,
                "worst_station_id": worst_sid,
                "worst_change_pct": worst_chg,
            },
        },
        {
            "number": 4,
            "name": "Leads 1, 3 and 5",
            "needed": "better than Plain on each of leads 1, 3 and 5",
            "got": leads_text,
            "pass": m4_ok,
            "numbers": lead_info,
        },
    ]

    verdict = "PASS" if all(m["pass"] for m in items) else "FAIL"
    return {"verdict": verdict, "marks": items}


def evaluate_marks(frame: pd.DataFrame) -> dict:
    """Evaluate pass marks for highs and lows separately, plus overall verdict."""
    highs = marks_for_var(frame, "high")
    lows = marks_for_var(frame, "low")
    overall = "PASS" if (highs["verdict"] == "PASS" and lows["verdict"] == "PASS") else "FAIL"
    return {"verdict": overall, "highs": highs, "lows": lows}


def days_to_beat_plain(frame: pd.DataFrame, var_name: str) -> dict:
    """Compute how many scored days pass before Weighted beats Plain (leads 1 to 5)."""
    a15 = frame[(frame["var"] == var_name) & (frame["lead"].isin(SCORE_LEADS))].copy()
    if a15.empty:
        return {
            "pooled_first_day": None,
            "stations_total": 0,
            "stations_ever_beat": 0,
            "stations_day1_beat": 0,
            "median_first_day": float("nan"),
            "min_first_day": None,
            "max_first_day": None,
        }
    a15["date"] = pd.to_datetime(a15["date"])
    a15["w_err"] = (a15["weighted"] - a15["obs"]).abs()
    a15["p_err"] = (a15["plain"] - a15["obs"]).abs()

    first_days = []
    per_day_frames = []
    stations_total = 0
    for _, g in a15.groupby("station_id"):
        stations_total += 1
        by_day = g.groupby("date")[["w_err", "p_err"]].agg(["sum", "count"]).sort_index()
        by_day.columns = ["w_sum", "w_n", "p_sum", "p_n"]
        by_day = by_day.reset_index(drop=True)
        by_day["day_k"] = np.arange(1, len(by_day) + 1)
        per_day_frames.append(by_day)
        cum_w = by_day["w_sum"].cumsum() / by_day["w_n"].cumsum()
        cum_p = by_day["p_sum"].cumsum() / by_day["p_n"].cumsum()
        beat = np.flatnonzero((cum_w < cum_p).to_numpy())
        if len(beat):
            first_days.append(int(beat[0] + 1))

    pooled_all = pd.concat(per_day_frames, ignore_index=True)
    pooled_by_k = pooled_all.groupby("day_k")[["w_sum", "w_n", "p_sum", "p_n"]].sum().sort_index()
    p_cum_w = pooled_by_k["w_sum"].cumsum() / pooled_by_k["w_n"].cumsum()
    p_cum_p = pooled_by_k["p_sum"].cumsum() / pooled_by_k["p_n"].cumsum()
    p_beat = np.flatnonzero((p_cum_w < p_cum_p).to_numpy())
    pooled_first = int(pooled_by_k.index[p_beat[0]]) if len(p_beat) else None

    return {
        "pooled_first_day": pooled_first,
        "stations_total": stations_total,
        "stations_ever_beat": len(first_days),
        "stations_day1_beat": sum(1 for d in first_days if d == 1),
        "median_first_day": float(np.median(first_days)) if first_days else float("nan"),
        "min_first_day": min(first_days) if first_days else None,
        "max_first_day": max(first_days) if first_days else None,
    }


def _pct_str(v: float) -> str:
    return f"{v:+.2f}%" if np.isfinite(v) else "n/a"


def report(
    result: dict,
    rows_df: pd.DataFrame,
    borrow_df: pd.DataFrame,
    archive_stats: dict,
    station_meta: dict,
) -> str:
    """Build docs/research/bc_wide/results.md. Numbers only, C with F beside it."""
    lines = [
        f"# Verdict: {result['verdict']}",
        "",
        f"Highs: {result['highs']['verdict']}. Lows: {result['lows']['verdict']}.",
        "",
        "## Pass marks: highs",
        "",
        "Mark | Needed | Got | Verdict",
        ":---|:---|:---|:---",
    ]
    for m in result["highs"]["marks"]:
        lines.append(
            f"{m['number']}. {m['name']} | {m['needed']} | {m['got']} | {'PASS' if m['pass'] else 'FAIL'}"
        )

    lines += [
        "",
        "## Pass marks: lows",
        "",
        "Mark | Needed | Got | Verdict",
        ":---|:---|:---|:---",
    ]
    for m in result["lows"]["marks"]:
        lines.append(
            f"{m['number']}. {m['name']} | {m['needed']} | {m['got']} | {'PASS' if m['pass'] else 'FAIL'}"
        )

    # Data summary
    lines += [
        "",
        "## Data counts",
        "",
        f"- Stations in list: {station_meta['total_stations']}",
        f"- Stations included (60+ days of both forecast and truth): {station_meta['included_stations']}",
        f"- Stations left out (< 60 days): {station_meta['excluded_stations']}",
        f"- Archive files read: {archive_stats['read_files']} of {archive_stats['expected_files']} "
        f"(missing: {archive_stats['missing_files']})",
    ]
    if archive_stats["missing_by_model"]:
        parts = ", ".join(f"{m}: {c}" for m, c in sorted(archive_stats["missing_by_model"].items()))
        lines.append(f"- Missing archive files by model: {parts}")

    # Report only: pooled methods (Plain, Habit only, Weighted) on leads 1 to 5
    lines += [
        "",
        "## Report only: methods pooled (leads 1 to 5)",
        "",
        "Variable | Rows | Plain MAE | Habit only MAE | Habit change | Weighted MAE | Weighted change | "
        "Plain lean | Habit lean | Weighted lean",
        ":---|---:|---:|---:|---:|---:|---:|---:|---:|---:",
    ]
    for var_name in ("high", "low"):
        g = rows_df[(rows_df["var"] == var_name) & (rows_df["lead"].isin(SCORE_LEADS))]
        lines.append(
            f"{var_name} | {len(g):,} | {diff_cf(mae(g, 'plain'))} | {diff_cf(mae(g, 'habit'))} | "
            f"{_pct_str(pct_change(g, 'habit', 'plain'))} | {diff_cf(mae(g, 'weighted'))} | "
            f"{_pct_str(pct_change(g, 'weighted', 'plain'))} | "
            f"{diff_cf(bias(g, 'plain'), signed=True)} | "
            f"{diff_cf(bias(g, 'habit'), signed=True)} | "
            f"{diff_cf(bias(g, 'weighted'), signed=True)}"
        )

    # Report only: by lead (1 to 7)
    lines += [
        "",
        "## Report only: by lead (1 to 7)",
        "",
        "Variable | Lead | Rows | Plain MAE | Habit only MAE | Weighted MAE | Weighted change | "
        "Plain lean | Weighted lean",
        ":---|---:|---:|---:|---:|---:|---:|---:|---:",
    ]
    for var_name in ("high", "low"):
        sub = rows_df[rows_df["var"] == var_name]
        for lead in ALL_LEADS:
            g = sub[sub["lead"] == lead]
            if g.empty:
                continue
            lines.append(
                f"{var_name} | {lead} | {len(g):,} | {diff_cf(mae(g, 'plain'))} | "
                f"{diff_cf(mae(g, 'habit'))} | {diff_cf(mae(g, 'weighted'))} | "
                f"{_pct_str(pct_change(g, 'weighted', 'plain'))} | "
                f"{diff_cf(bias(g, 'plain'), signed=True)} | "
                f"{diff_cf(bias(g, 'weighted'), signed=True)}"
            )

    # Report only: coast, inland, north groups (leads 1 to 5)
    lines += [
        "",
        "## Report only: coast, inland and north groups (leads 1 to 5)",
        "",
        "Variable | Group | Stations | Rows | Plain MAE | Habit only MAE | Weighted MAE | "
        "Weighted change | Plain lean | Weighted lean",
        ":---|:---|---:|---:|---:|---:|---:|---:|---:|---:",
    ]
    for var_name in ("high", "low"):
        sub = rows_df[(rows_df["var"] == var_name) & (rows_df["lead"].isin(SCORE_LEADS))]
        for grp in ("coast", "inland", "north"):
            g = sub[sub["group"] == grp]
            n_st = int(g["station_id"].nunique()) if len(g) else 0
            lines.append(
                f"{var_name} | {grp} | {n_st} | {len(g):,} | {diff_cf(mae(g, 'plain'))} | "
                f"{diff_cf(mae(g, 'habit'))} | {diff_cf(mae(g, 'weighted'))} | "
                f"{_pct_str(pct_change(g, 'weighted', 'plain'))} | "
                f"{diff_cf(bias(g, 'plain'), signed=True)} | "
                f"{diff_cf(bias(g, 'weighted'), signed=True)}"
            )

    # Report only: high within 2 C (3.6 F)
    highs15 = rows_df[(rows_df["var"] == "high") & (rows_df["lead"].isin(SCORE_LEADS))]
    lines += [
        "",
        "## Report only: highs within 2.0 C (3.6 F)",
        "",
        "Subset | Rows | Plain within 2 C | Habit only within 2 C | Weighted within 2 C",
        ":---|---:|---:|---:|---:",
    ]

    def _w2_row(label: str, g: pd.DataFrame) -> str:
        if g.empty:
            return f"{label} | 0 | n/a | n/a | n/a"
        return (
            f"{label} | {len(g):,} | {100.0 * within_2c(g, 'plain'):.2f}% | "
            f"{100.0 * within_2c(g, 'habit'):.2f}% | {100.0 * within_2c(g, 'weighted'):.2f}%"
        )

    lines.append(_w2_row("Leads 1 to 5 pooled", highs15))
    for lead in SCORE_LEADS:
        lines.append(_w2_row(f"Lead {lead}", highs15[highs15["lead"] == lead]))

    # Report only: scored days before Weighted beats Plain
    lines += [
        "",
        "## Report only: scored days before Weighted beats Plain (leads 1 to 5)",
        "",
        "Variable | Pooled first scored day | Stations beating Plain on day 1 | "
        "Stations ever beating Plain | Median first scored day | Min / Max",
        ":---|---:|---:|---:|---:|:---",
    ]
    for var_name in ("high", "low"):
        d = days_to_beat_plain(rows_df, var_name)
        pf = str(d["pooled_first_day"]) if d["pooled_first_day"] is not None else "n/a"
        med = f"{d['median_first_day']:.1f}" if np.isfinite(d["median_first_day"]) else "n/a"
        mm = (
            f"{d['min_first_day']} / {d['max_first_day']}"
            if d["min_first_day"] is not None
            else "n/a"
        )
        lines.append(
            f"{var_name} | {pf} | {d['stations_day1_beat']}/{d['stations_total']} | "
            f"{d['stations_ever_beat']}/{d['stations_total']} | {med} | {mm}"
        )

    # Report only: borrowing by distance and height difference
    lines += [
        "",
        "## Report only: borrowing from nearest other station (leads 1 to 5)",
        "",
        "Variable | Distance bin | Stations | Rows | Plain MAE | Borrowed MAE | "
        "Borrowed vs Plain | Own Weighted MAE",
        ":---|:---|---:|---:|---:|---:|---:|---:",
    ]
    dist_order = ("under 10 km", "10 to 25 km", "25 to 50 km", "over 50 km")
    if not borrow_df.empty:
        b_dist = borrow_df.assign(dist_bin=borrow_df["distance_km"].map(distance_bin))
    else:
        b_dist = borrow_df.assign(dist_bin=pd.Series(dtype=str))
    for var_name in ("high", "low"):
        sub = b_dist[b_dist["var"] == var_name]
        for label in dist_order:
            g = sub[sub["dist_bin"] == label]
            n_st = int(g["station_id"].nunique()) if len(g) else 0
            lines.append(
                f"{var_name} | {label} | {n_st} | {len(g):,} | {diff_cf(mae(g, 'plain'))} | "
                f"{diff_cf(mae(g, 'borrowed'))} | {_pct_str(pct_change(g, 'borrowed', 'plain'))} | "
                f"{diff_cf(mae(g, 'weighted'))}"
            )

    lines += [
        "",
        "Variable | Height difference | Stations | Rows | Plain MAE | Borrowed MAE | "
        "Borrowed vs Plain | Own Weighted MAE",
        ":---|:---|---:|---:|---:|---:|---:|---:",
    ]
    h_order = ("under 100 m", "100 to 300 m", "300 m or more")
    if not borrow_df.empty:
        b_h = borrow_df.assign(h_bin=borrow_df["height_diff_m"].map(height_diff_bin))
    else:
        b_h = borrow_df.assign(h_bin=pd.Series(dtype=str))
    for var_name in ("high", "low"):
        sub = b_h[b_h["var"] == var_name]
        for label in h_order:
            g = sub[sub["h_bin"] == label]
            n_st = int(g["station_id"].nunique()) if len(g) else 0
            lines.append(
                f"{var_name} | {label} | {n_st} | {len(g):,} | {diff_cf(mae(g, 'plain'))} | "
                f"{diff_cf(mae(g, 'borrowed'))} | {_pct_str(pct_change(g, 'borrowed', 'plain'))} | "
                f"{diff_cf(mae(g, 'weighted'))}"
            )

    # Report only: each station (highs and lows, leads 1 to 5)
    for var_name, heading in (("high", "highs"), ("low", "lows")):
        lines += [
            "",
            f"## Report only: each station, {heading} (leads 1 to 5)",
            "",
            "Station | Group | Height (m) | Scored days | Plain MAE | Weighted MAE | Change | "
            "Plain lean | Weighted lean",
            ":---|:---|---:|---:|---:|---:|---:|---:|---:",
        ]
        sub = rows_df[(rows_df["var"] == var_name) & (rows_df["lead"].isin(SCORE_LEADS))]
        for _, g in sub.groupby(["station_name", "station_id"]):
            name = str(g["station_name"].iloc[0])
            grp = str(g["group"].iloc[0])
            elev = g["elevation_m"].iloc[0]
            elev_s = f"{elev:.0f}" if np.isfinite(elev) else "n/a"
            s_days = int(g["date"].nunique())
            lines.append(
                f"{name} | {grp} | {elev_s} | {s_days} | {diff_cf(mae(g, 'plain'))} | "
                f"{diff_cf(mae(g, 'weighted'))} | {_pct_str(pct_change(g, 'weighted', 'plain'))} | "
                f"{diff_cf(bias(g, 'plain'), signed=True)} | "
                f"{diff_cf(bias(g, 'weighted'), signed=True)}"
            )

    lines += [
        "",
        "## Limits",
        "",
        "Autumn only (18 Sep to 17 Dec 2026 runs), one year, BC stations only. "
        "Missing model runs drop out on affected dates as in live scoring. "
        "Stations with fewer than 60 days of both forecast and truth are excluded. "
        "Block bootstrap samples 7-day blocks of dates kept together across stations with "
        "replacement (1,000 draws, numpy default_rng(0), 2.5 and 97.5 percentiles, pooled mean "
        "per draw), including any short final block. Decisions use unrounded values. "
        "Temperature differences in F are C x 1.8 with no +32 offset. "
        "Borrowing is report only and does not affect the verdict.",
        "",
        "Weather data by Open-Meteo.com (CC BY 4.0) and ECCC.",
    ]
    return "\n".join(lines) + "\n"


def _clean_json(obj):
    if isinstance(obj, float):
        return None if not np.isfinite(obj) else obj
    if isinstance(obj, np.floating):
        v = float(obj)
        return None if not np.isfinite(v) else v
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, dict):
        return {k: _clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean_json(v) for v in obj]
    return obj


def fingerprints() -> dict:
    return {
        key: hashlib.sha256(path.read_bytes()).hexdigest()
        for key, path in [("script_sha256", SCRIPT), ("registration_sha256", REG)]
        if path.exists()
    }


def run_fresh(
    archive_dir: Path,
    stations_path: Path,
    *,
    again: bool = False,
    truth_dir: Path | None = None,
    models: list[str] = POOL,
    run_start: dt.date = RUN_START,
    run_end: dt.date = RUN_END,
    min_station_days: int = MIN_STATION_DAYS,
) -> dict:
    """Run the pre-registered BC-wide evaluation and write results.md, verdict.json and fresh.csv."""
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    marker = CACHE / "opened"
    if marker.exists() and not again:
        raise SystemExit("Fresh already opened; pass --again to rerun")

    tdir = TRUTH_DIR if truth_dir is None else Path(truth_dir)
    stations = load_stations(stations_path)
    station_ids = [s["id"] for s in stations]
    daily, archive_stats = load_archive(
        archive_dir,
        station_ids,
        models=models,
        run_start=run_start,
        run_end=run_end,
    )
    truth = {sid: load_truth_station(tdir / f"{sid}.json") for sid in station_ids}
    rows_df, borrow_df, station_meta = score_stations(
        stations,
        daily,
        truth,
        models=models,
        min_station_days=min_station_days,
    )
    rows_df.to_csv(CACHE / "fresh.csv", index=False)
    borrow_df.to_csv(CACHE / "borrowing.csv", index=False)

    result = evaluate_marks(rows_df)
    state = dict(
        **fingerprints(),
        verdict=result["verdict"],
        highs_verdict=result["highs"]["verdict"],
        lows_verdict=result["lows"]["verdict"],
        rows=int(len(rows_df)),
        archive=archive_stats,
        stations=station_meta,
        highs=result["highs"],
        lows=result["lows"],
    )
    STATE.write_text(json.dumps(_clean_json(state), indent=2, allow_nan=False) + "\n")
    RESULT.write_text(report(result, rows_df, borrow_df, archive_stats, station_meta))
    marker.touch()
    print(
        f"{result['verdict']} (highs: {result['highs']['verdict']}, "
        f"lows: {result['lows']['verdict']}, {len(rows_df):,} rows)"
    )
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fetch-truth", action="store_true")
    mode.add_argument("--fresh", action="store_true")
    parser.add_argument("--archive", type=Path, help="replay archive folder (required for --fresh)")
    parser.add_argument("--stations", type=Path, default=DEFAULT_STATIONS)
    parser.add_argument("--again", action="store_true")
    args = parser.parse_args(argv)

    if args.fetch_truth:
        stations = load_stations(args.stations)
        counts = fetch_truth(stations, truth_dir=TRUTH_DIR)
        print(
            f"Truth fetch done: saved {counts['saved']}, "
            f"skipped {counts['skipped']}, errors {counts['errors']}"
        )
        return

    if args.archive is None:
        parser.error("--archive is required for --fresh")
    run_fresh(args.archive, args.stations, again=args.again)


if __name__ == "__main__":
    main()
