"""Sky phase 2: how far above our median can sky accuracy go? (research, 11 Dec 2026)

Pre-registered in docs/ALGORITHM.md, "Sky scoring, phase 2" (time split: fit
on 2024 and 2025, report 2026 only). Research only; nothing here changes the
app. Builds on backend/scripts/sky_backtest.py (phase 1) and its cache.

Steps (each saves to the git-ignored data/cache/sky/ and resumes):
  uv run --with h5py python backend/scripts/sky_models.py goes-hours   # every daylit hour: cloud mask + radiation
  uv run python backend/scripts/sky_models.py fields                   # Open-Meteo Previous Runs, extra fields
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
from wxc.refresh import api_id  # noqa: E402

CACHE = sb.CACHE
MID = (54.26, -128.60)      # middle of the four places, for the daylit-hour list
MIN_ELEV = 5.0
DSR_RADIUS_KM = 5


# --- truth: every daylit hour -------------------------------------------------------

def read_hour(day: dt.date, hour: int, pts, need_acm: bool) -> dict:
    import h5py  # research extra

    rec = {"time": f"{day.isoformat()}T{hour:02d}:00"}
    for product, var in (("ABI-L2-ACMF", "ACM"), ("ABI-L2-DSRF", "DSR")):
        if var == "ACM" and not need_acm:
            continue
        found = sb.list_scan(day, hour, product)
        if found is None:
            rec[f"{var}_missing"] = True
            continue
        key, size = found
        with h5py.File(sb.RangeFile(f"{sb.BUCKET}/{key}", size), "r") as h5:
            if h5[var].shape != (5424, 5424):
                # Before about April 2024 DSRF was on a coarse (326 x 326) latitude-longitude grid:
                # skipped (radiation is a 2026 check only).
                rec[f"{var}_old_grid"] = True
                continue
            grid = sb.point_pixels(h5, pts)
            r0, r1, c0, c1 = grid["_box"]
            arr = h5[var][r0:r1, c0:c1]
            scale = float(h5[var].attrs.get("scale_factor", [1.0])[0])
            off = float(h5[var].attrs.get("add_offset", [0.0])[0])
            fill = int(h5[var].attrs.get("_FillValue", [65535])[0])
        out = {}
        for p in pts:
            if var == "ACM":
                cells = grid[p["id"]][sb.RADIUS_KM]
                pct, n = sky.mask_fraction([arr[r - r0, c - c0] for r, c in cells])
                out[p["id"]] = {"pct": None if pct is None else round(pct, 1), "n": n, "of": len(cells)}
            else:
                cells = grid[p["id"]][DSR_RADIUS_KM]
                vals = [int(arr[r - r0, c - c0]) for r, c in cells]
                vals = [v * scale + off for v in vals if v != fill]
                out[p["id"]] = {"wm2": round(sum(vals) / len(vals), 1) if vals else None, "n": len(vals)}
        rec[var] = out
    return rec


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


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("goes-hours")
    g.add_argument("--workers", type=int, default=24)
    f = sub.add_parser("fields")
    f.add_argument("--refresh", action="store_true")
    f.add_argument("--estimate", action="store_true")
    sub.add_parser("run")
    args = ap.parse_args()
    if args.cmd == "run":
        import sky_experiments  # noqa: PLC0415  (kept apart: needs scikit-learn)
        sky_experiments.main()
        return
    {"goes-hours": cmd_goes_hours, "fields": cmd_fields}[args.cmd](args)


if __name__ == "__main__":
    main()
