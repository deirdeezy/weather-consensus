"""Sky phase 2: how far above our median can sky accuracy go? (research, 11 Dec 2026)

Pre-registered in docs/ALGORITHM.md, "Sky scoring, phase 2" (time split: fit
on 2024 and 2025, report 2026 only). Research only; nothing here changes the
app. Builds on backend/scripts/sky_backtest.py (phase 1) and its cache.

Steps (each saves to the git-ignored data/cache/sky/ and resumes):
  uv run --with h5py python backend/scripts/sky_models.py goes-hours   # every daylit hour: cloud mask + radiation
  uv run python backend/scripts/sky_models.py fields                   # Open-Meteo Previous Runs, extra fields
  uv run python backend/scripts/sky_models.py layers                   # Open-Meteo Single Runs, ECMWF IFS cloud layers
  uv run --with scikit-learn python backend/scripts/sky_models.py run  # experiments -> docs/research/sky_scoring/
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import json
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import sky_backtest as sb  # noqa: E402
from wxc import openmeteo as om  # noqa: E402
from wxc import sky  # noqa: E402
from wxc.goes import DSR_RADIUS_KM, read_hour  # noqa: E402
from wxc.refresh import api_id  # noqa: E402

CACHE = sb.CACHE
MID = (54.26, -128.60)      # middle of the four places, for the daylit-hour list
MIN_ELEV = 5.0


# --- truth: every daylit hour (read_hour in wxc.goes) ------------------------------


def cmd_goes_hours(args):
    path = CACHE / "goes" / "hours.jsonl"
    done = set()
    if path.exists():
        done = {json.loads(line)["time"] for line in path.read_text().splitlines() if line.strip()}
    have_acm = set()
    for line in (CACHE / "goes" / "acm.jsonl").read_text().splitlines():
        rec = json.loads(line)
        if rec.get("points"):
            have_acm.add(rec["time"])
    pts = sb.places()
    todo = []
    day = sb.START
    while day <= sb.end_date():
        for h in sky.daylit_hours(*MID, day, MIN_ELEV):
            t = f"{day.isoformat()}T{h:02d}:00"
            if t not in done:
                todo.append((day, h, t not in have_acm))
        day += dt.timedelta(days=1)
    print(f"{len(todo)} daylit hours to read", flush=True)
    with open(path, "a") as f, cf.ProcessPoolExecutor(args.workers) as ex:
        futs = {ex.submit(read_hour, d_, h, pts, need): (d_, h) for d_, h, need in todo}
        for k, fut in enumerate(cf.as_completed(futs)):
            try:
                rec = fut.result()
            except Exception as e:
                print("failed", futs[fut], e, flush=True)
                continue
            f.write(json.dumps(rec) + "\n")
            f.flush()
            if k % 500 == 0:
                print(k, rec["time"], flush=True)


# --- forecasts: extra Previous Runs fields ---------------------------------------------

# Checked live 11 Dec 2026 (Previous Runs, previous_day1, one week of June 2025 at Kitimat):
# no model returns cloud_cover_low/mid/high; pressure-level fields (relative_humidity_850hPa)
# are refused as invalid. These return values for most models (JMA has no radiation or
# sunshine; UK Met Office and Meteo-France miss some).
FIELDS = ("sunshine_duration", "shortwave_radiation", "direct_radiation", "precipitation",
          "relative_humidity_2m", "wind_direction_10m", "wind_speed_10m", "pressure_msl")
FIELD_POINTS = ("terrace-airport", "kitimat")
# Interior point for the coast-to-interior pressure difference (outflow vs onshore flow):
# Prince George airport area. Three models with the full 2024 to 2026 record.
INTERIOR = {"id": "interior-pg", "lat": 53.88, "lon": -122.68, "elevation_m": 691}
INTERIOR_MODELS = ("gfs_seamless", "icon_seamless", "gem_seamless")
COST_PER_MIN = 400.0  # stay well under Open-Meteo's 600 a minute


def fields_jobs():
    cfg = sb.sources_cfg()
    pts = {p["id"]: p for p in sb.places()}
    last = sb.end_date().isoformat()
    jobs = []
    for pid in FIELD_POINTS:
        p = pts[pid]
        for m in cfg["deterministic_pool"]:
            jobs.append((f"{pid}__{m}", om.previous_runs_url(p["lat"], p["lon"], p["elevation_m"], api_id(cfg, m),
                                                           sb.START.isoformat(), last, leads=sb.LEADS,
                                                           variables=FIELDS)))
    for m in INTERIOR_MODELS:
        jobs.append((f"{INTERIOR['id']}__{m}", om.previous_runs_url(
            INTERIOR["lat"], INTERIOR["lon"], INTERIOR["elevation_m"], api_id(cfg, m), sb.START.isoformat(), last,
            leads=sb.LEADS, variables=("pressure_msl",))))
    return jobs


def weighted_cost(url: str) -> float:
    """Open-Meteo's rule as measured in phase 1 (variables / 10 x days / 14, at least 1)."""
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    nvar = len(q["hourly"][0].split(","))
    days = (dt.date.fromisoformat(q["end_date"][0]) - dt.date.fromisoformat(q["start_date"][0])).days + 1
    return max(1.0, nvar / 10 * days / 14)


def cmd_fields(args):
    d = CACHE / "fields"
    d.mkdir(parents=True, exist_ok=True)
    jobs = [(n, u) for n, u in fields_jobs() if args.refresh or not (d / f"{n}.json").exists()]
    est = sum(weighted_cost(u) for _, u in jobs)
    print(f"{len(jobs)} calls, estimated {est:.0f} weighted calls", flush=True)
    if args.estimate:
        return
    ledger = d / "usage.jsonl"
    for name, url in jobs:
        n0 = len(om.usage)
        data = om.get_json(url, log=lambda k, det: print("  ", name, k, det, flush=True))
        (d / f"{name}.json").write_text(json.dumps(data))
        with open(ledger, "a") as f:
            for u in om.usage[n0:]:
                f.write(json.dumps({"at": dt.datetime.now(dt.timezone.utc).isoformat(), **u}) + "\n")
        time.sleep(60 * weighted_cost(url) / COST_PER_MIN)
    print(om.usage_summary(), flush=True)


# --- forecasts: Single Runs ECMWF IFS cloud layers (phase 3) ---------------------------

LAYER_VARS = (
    "cloud_cover",
    "cloud_cover_low",
    "cloud_cover_mid",
    "cloud_cover_high",
    "boundary_layer_height",
    "visibility",
    "sunshine_duration",
    "shortwave_radiation",
)
LAYERS_START = dt.date(2024, 3, 14)   # Single Runs IFS archive start (open-meteo.com/en/docs/single-runs-api, checked 11 Dec 2026)
LAYERS_MODEL = "ecmwf_ifs"


def single_run_url(lat, lon, elevation, run_date: dt.date, model=LAYERS_MODEL,
                   variables=LAYER_VARS, hours=96) -> str:
    q = dict(latitude=lat, longitude=lon, elevation=elevation, models=model,
             run=f"{run_date.isoformat()}T00:00", hourly=",".join(variables),
             forecast_hours=hours, timezone="GMT")
    return om.SINGLE_RUNS + "?" + urllib.parse.urlencode(q)


def layers_jobs(first=LAYERS_START, last=None) -> list[tuple[str, str]]:
    if last is None:
        last = sb.end_date()
    jobs = []
    for p in sb.places():
        day = first
        while day <= last:
            jobs.append((f"{p['id']}/{day.isoformat()}",
                         single_run_url(p["lat"], p["lon"], p["elevation_m"], day)))
            day += dt.timedelta(days=1)
    return jobs


def cmd_layers(args):
    d = CACHE / "layers"
    d.mkdir(parents=True, exist_ok=True)
    jobs = [(n, u) for n, u in layers_jobs() if args.refresh or not (d / f"{n}.json").exists()]
    cost = 1.0  # 8 variables and 4 days, under Open-Meteo's 10-variable, 2-week unit
    est = len(jobs) * cost
    print(f"{len(jobs)} calls, estimated {est:.0f} weighted calls", flush=True)
    if args.estimate:
        return
    todo = jobs[:args.max_calls] if args.max_calls is not None else jobs
    rem = len(jobs) - len(todo)
    ledger = d / "usage.jsonl"
    for name, url in todo:
        n0 = len(om.usage)
        data = om.get_json(url, log=lambda k, det: print("  ", name, k, det, flush=True))
        out = d / f"{name}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data))
        with open(ledger, "a") as f:
            for u in om.usage[n0:]:
                f.write(json.dumps({"at": dt.datetime.now(dt.timezone.utc).isoformat(), **u}) + "\n")
        time.sleep(60 * cost / COST_PER_MIN)
    if rem:
        print(f"stopped at --max-calls {args.max_calls}; {rem} calls remain", flush=True)
    print(om.usage_summary(), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("goes-hours")
    g.add_argument("--workers", type=int, default=24)
    f = sub.add_parser("fields")
    f.add_argument("--refresh", action="store_true")
    f.add_argument("--estimate", action="store_true")
    l = sub.add_parser("layers")
    l.add_argument("--refresh", action="store_true")
    l.add_argument("--estimate", action="store_true")
    l.add_argument("--max-calls", type=int, default=2000)
    sub.add_parser("run")
    args = ap.parse_args()
    if args.cmd == "run":
        import sky_experiments  # noqa: PLC0415  (kept apart: needs scikit-learn)
        sky_experiments.main()
        return
    {"goes-hours": cmd_goes_hours, "fields": cmd_fields, "layers": cmd_layers}[args.cmd](args)


if __name__ == "__main__":
    main()
