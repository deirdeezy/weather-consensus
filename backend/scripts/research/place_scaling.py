"""Offline cost scenarios for Canadian and US coverage. No network requests."""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import gzip
import io
import json
import math
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import publish

SNAPSHOT = "9621709fdcc2c2323b2f0736e74232ea3776c6b8"
CLOCK = 1795903200  # 28 November 2026 22:00 UTC
DAYS = 30
USERS = (1_000, 10_000, 100_000, 1_000_000)
STATIONS = (100, 1_000, 5_000)
DESIGNS = ("station places", "phone", "full grid", "cell cache")
MODELS = 9
SEED_DAYS = 200
PLACE_CALLS = 395  # conservative daily envelope, including 189 for the nightly
CELLS = 32_000  # scenario dimension, independent of the measured station count


@dataclass(frozen=True)
class Sizes:
    place: int
    place_gz: int
    weights: int
    weights_gz: int
    card: int
    card_gz: int
    models_gz: int
    single_mean: float


def snapshot_sizes():
    """Measure the existing formats against a pinned read-only snapshot."""
    data = subprocess.check_output(["git", "archive", SNAPSHOT, "kitimat"], cwd=ROOT)
    cache = ROOT / "data/cache"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        root = Path(tmp)
        store = root / "store"
        with tarfile.open(fileobj=io.BytesIO(data)) as arch:
            arch.extractall(store, filter="data")
        cfg = json.loads((ROOT / "config/sources.json").read_text())
        place = next(p for p in json.loads((ROOT / "config/places.json").read_text())["places"]
                     if p["id"] == "kitimat")
        publish.publish(place, cfg, store, root / "public", now=CLOCK, echo=lambda *_: None,
                        backtest_dir=ROOT / "data/backtest")
        place_store = store / "kitimat"
        forecast = (root / "public/kitimat.json").read_bytes()
        card = (root / "public/backtest/kitimat.json").read_bytes()
        weights = (place_store / "scores.json").read_bytes()
        state = json.loads((place_store / "state.json").read_text())

        def compressed(content):
            return len(gzip.compress(content, compresslevel=6, mtime=0))

        model_bytes = 0
        for model in cfg["deterministic_pool"]:
            payload = json.loads((store / state[model]["file"]).read_text())["response"]
            model_bytes += compressed(json.dumps(payload, separators=(",", ":")).encode())
        runs = list((place_store / "single").glob("*/*.json"))
        return Sizes(len(forecast), compressed(forecast), len(weights), compressed(weights),
                     len(card), compressed(card), model_bytes,
                     sum(p.stat().st_size for p in runs) / len(runs))


def api_eur(calls):
    """Monthly public volume schedule, before tax. Confirm custom capacity separately."""
    if calls <= 300_000:
        return 0
    if calls <= 5_000_000:
        return 99  # station verification needs the history endpoints
    blocks = math.ceil(calls / 10_000_000)
    for maximum, price in ((1, 160), (2, 130), (3, 115), (4, 105), (6, 100),
                           (9, 95), (19, 90)):
        if blocks <= maximum:
            return blocks * price
    return blocks * 85


def r2_standard(stored_bytes, reads, writes):
    """US dollars. Round each excess usage dimension up to its billing unit."""
    gb = max(0, math.ceil(stored_bytes / 1e9) - 10)
    a = max(0, math.ceil(writes / 1e6) - 1)
    b = max(0, math.ceil(reads / 1e6) - 10)
    return round(.015 * gb + 4.50 * a + .36 * b, 2)


def worker_standard(requests, cpu_ms):
    """Monthly USD, including base paid subscription and excess CPU and requests."""
    extra_requests = max(0, requests - 10_000_000)
    extra_cpu = max(0, cpu_ms - 30_000_000)
    return round(5 + .30 * extra_requests / 1e6 + .02 * extra_cpu / 1e6, 2)


def scenario(design, users, stations, sizes, cells=CELLS, active_share=.2):
    """Two forecast views per daily active user and four fresh model cycles per day."""
    views = users * 2
    station_calls = stations * PLACE_CALLS
    # 60 s scoring + 1 s per hourly refresh and each of its 24 light updates.
    runner_s = stations * (60 + 48) + 50 * 30
    extra_calls = 0
    forecast_writes = stations * 48
    origin_gets = views * DAYS + users
    wire = views * DAYS * sizes.place_gz + users * sizes.card_gz
    site = stations * (sizes.place + sizes.card)
    public_storage = site
    phone_extra = 0
    worker = 0.0
    pages_egress = None
    if design == "phone":
        extra_calls = views * MODELS
        phone_extra = views * DAYS * sizes.models_gz
        # One full score object per user per day plus one tested card per month.
        wire = users * DAYS * sizes.weights_gz + users * sizes.card_gz
        site = stations * (sizes.weights + sizes.card)
        public_storage = site
        forecast_writes = stations
        origin_gets = users * DAYS + users
        # A paid API key requires a server. One view fans out to nine model
        # pulls. 20 ms CPU/view is a scenario allowance, excluding I/O wait.
        worker = worker_standard(views * DAYS, 20 * views * DAYS)
    elif design in ("full grid", "cell cache"):
        active = cells if design == "full grid" else min(cells, math.ceil(users * active_share))
        cell_writes = active * 4
        extra_calls = cell_writes * MODELS
        forecast_writes = cell_writes + stations
        public_storage = active * sizes.place + stations * sizes.card
        if design == "full grid":
            runner_s += cell_writes * 6  # upstream pacing and blend
            site = public_storage
        else:
            site = stations * sizes.card  # mutable cells served through edge storage
            pages_egress = users * sizes.card_gz
            public_storage = active * sizes.place
            forecast_writes = cell_writes
            origin_gets = views * DAYS
            # Warm lookups average 2 ms CPU, with 40 ms extra for a cold fill.
            worker = worker_standard(views * DAYS, (2 * views + 40 * cell_writes) * DAYS)
    elif design != "station places":
        raise ValueError(design)
    api_day = station_calls + extra_calls
    # Latest objects only. Data used for training, origin compute and archive
    # storage have separate budgets in the report.
    operations = r2_standard(public_storage, origin_gets, forecast_writes * DAYS)
    return dict(design=design, daily_users=users, stations=stations,
                api_day=api_day, api_month=api_day * DAYS, api_eur_month=api_eur(api_day * DAYS),
                actions_minutes_month=math.ceil(runner_s * DAYS / 60),
                delivered_GB_month=round(wire / 1e9, 3), direct_phone_GB_month=round(phone_extra / 1e9, 3),
                pages_GB_month=round((wire if pages_egress is None else pages_egress) / 1e9, 3),
                pages_origin_MB=round(site / 1e6, 3), distribution_r2_usd=operations, broker_or_fill_worker_usd=worker)


def seed(stations, sizes):
    # Previous Runs: 9 * 20. Single Runs: 9 models * 200 issue dates * 1 weighted unit.
    calls = stations * MODELS * (20 + SEED_DAYS)
    # Illustrative range-read sensitivity for the most recent ~90 days.
    # Physical grids and effective data per point must be sampled before purchase.
    combinations = 90 * MODELS * 2
    return dict(stations=stations, weighted_api_seed=calls,
                aws_recent_variable_runs=combinations,
                aws_GB_at_16KiB_point_range=round(combinations * stations * 16_384 / 1e9, 3),
                aws_GB_at_64KiB_point_range=round(combinations * stations * 65_536 / 1e9, 3),
                api_older_110_days_plus_previous=stations * MODELS * (20 + SEED_DAYS - 90),
                http_forecast_requests=stations * MODELS * (1 + SEED_DAYS),
                min_days_at_5000=math.ceil(calls / 5000), min_days_at_10000=math.ceil(calls / 10000),
                raw_single_GB=round(stations * MODELS * SEED_DAYS * sizes.single_mean / 1e9, 3))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--table", choices=["scenarios", "seed", "inputs"], default="scenarios")
    p.add_argument("--cells", type=int, default=CELLS)
    p.add_argument("--active-share", type=float, default=.2)
    args = p.parse_args()
    if args.cells < 1 or not 0 < args.active_share <= 1:
        p.error("cells must be positive and active share in (0,1]")
    sizes = snapshot_sizes()
    if args.table == "inputs":
        print(json.dumps(vars(sizes), indent=2))
        return
    rows = [seed(s, sizes) for s in STATIONS] if args.table == "seed" else [
        scenario(d, u, s, sizes, args.cells, args.active_share) for s in STATIONS for u in USERS for d in DESIGNS]
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
