"""Measure Kitimat retention and replay the base and candidate offline on identical inputs."""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import hashlib
import io
import json
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.parse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
BASE = "088938db02eb09fc67a5df690be4ed2f288881e6"
DATA = "9621709fdcc2c2323b2f0736e74232ea3776c6b8"
WHEN = dt.datetime(2026, 11, 28, 22, 10, 48, tzinfo=dt.timezone.utc)
NOW = int(WHEN.timestamp())


def extract(revision, paths, destination):
    data = subprocess.check_output(["git", "archive", revision, *paths], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(destination, filter="data")


def pack_sizes(work, source, retained):
    """Measure both independent trees and the cost of retaining both in this pack."""
    bare = work / "size.git"
    subprocess.run(["git", "init", "--quiet", "--bare", bare], check=True)
    trees = []
    for folder in (source, retained):
        git = ["git", "--git-dir", str(bare), "--work-tree", str(folder)]
        subprocess.run([*git, "add", "--all", "--force", "."], cwd=folder, check=True)
        trees.append(subprocess.check_output([*git, "write-tree"], cwd=folder))
    for title, refs in zip(("raw tree", "retained tree", "both trees"), ([trees[0]], [trees[1]], trees)):
        packed = subprocess.check_output(["git", "--git-dir", bare, "pack-objects", "--stdout",
                                          "--threads=1", "--revs"], input=b"".join(refs))
        print(title, "packed bytes", len(packed))


def station_records(path):
    """Canonicalize GeoJSON properties so field ordering and geometry do not affect the comparison."""
    fields = ("MAX_TEMPERATURE", "MIN_TEMPERATURE", "TOTAL_PRECIPITATION")
    records = []
    for item in json.loads(path.read_bytes())["features"]:
        original = item["properties"]
        values = {"LOCAL_DATE": original["LOCAL_DATE"][:10]}
        for key in fields:
            values[key] = float(original[key]) if original[key] is not None else None
        records.append({"properties": values})
    return {"type": "FeatureCollection", "features": sorted(records, key=lambda f: f["properties"]["LOCAL_DATE"])}


def produce(tree, store, out, pilot_cache=None, station_daily=None):
    sys.path.insert(0, str(tree / "backend"))
    from wxc import eccc, hourly, nowcast, publish, score

    place = next(p for p in json.loads((tree / "config/places.json").read_text())["places"]
                 if p["id"] == "kitimat")
    cfg = json.loads((tree / "config/sources.json").read_text())
    here = store / "kitimat"
    publish.publish(place, cfg, store, out, now=NOW, backtest_dir=tree / "data/backtest")
    nowcast.score(store, "kitimat", NOW, place)

    # Inject the exact same two-model Previous Runs fixture into normal nightly
    # scoring. Use the snapshot's real truth where already present in live_scores.
    # The fixture fills the omitted download cache; it is no accuracy evidence.
    fixtures = runpy.run_path(str(tree / "tests/test_score.py"))
    pool = ["ecmwf_ifs", "gfs_seamless"]
    prev = {m: fixtures["prev_payload"](shape) for m, shape in zip(pool, ["steady", "wild"])}
    observed = fixtures["obs_payload"]()
    records = pd.read_csv(here / "live_scores.csv")
    pivot = records.pivot_table(index="target_date", columns="var", values="obs", aggfunc="first")
    for date, row in pivot.iterrows():
        observed["features"].append({"properties": {"LOCAL_DATE": date + " 00:00:00",
                                    "MAX_TEMPERATURE": row.tmax, "MIN_TEMPERATURE": row.tmin,
                                    "TOTAL_PRECIPITATION": row.pcp}})

    if station_daily:
        observed = station_records(station_daily)

    def offline_previous(url, **kwargs):
        if "previous-runs" not in url:
            # The actual saved Single Runs are sufficient. Fail on an unexpected
            # missing input instead of filling it with an invented forecast.
            raise AssertionError("missing saved Single Run")
        return prev[urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["models"][0]]

    with contextlib.redirect_stdout(io.StringIO()):
        score.score(place, {"deterministic_pool": pool}, store, issue=WHEN.date(), now=NOW,
                    get=offline_previous, fetch_obs=lambda *_: observed, echo=lambda *_: None)
        hourly.score(store, place, cfg, WHEN.date(), NOW)
    trained = json.loads((here / "scores.json").read_bytes())
    if trained["downloads_stale"]:
        raise ValueError(f"nightly replay has missing inputs: {trained['downloads_stale'][:2]}")
    for name in ("scores.json", "live_scores.csv", "live_consensus.csv", "live_issues.csv",
                 "hourly_scores.json", "live_now.csv", "now_scores.json"):
        shutil.copyfile(here / name, out / name)

    # Use the backtest's normal entry point and output writers. With a pilot
    # cache it reads real history; otherwise it runs on the seeded regression data.
    backtest = runpy.run_path(str(tree / "backend/scripts/backtest.py"))["scores"]
    scope = backtest.__globals__
    (out / "data/backtest").mkdir(parents=True)
    scope.update(ROOT=out, RESULTS=out / "data/backtest/recomputed.json")
    if pilot_cache:
        scope["CACHE"] = pilot_cache
    else:
        scope["load"] = lambda: (eccc.parse_daily(observed),
                                 {m: score.previous_runs_daily(p) for m, p in prev.items()})
    with contextlib.redirect_stdout(io.StringIO()):
        backtest()
    if station_daily:
        # Run the production horizon backtest against the actual 00 UTC Single
        # Runs. Both CSV and text (including precipitation results) are compared.
        local_cache = store / "horizon-inputs"
        local_cache.mkdir()
        (local_cache / "daily_1064324.json").write_text(json.dumps(observed))
        normals = json.loads((here / "history/normal_records_1064320.json").read_bytes())
        for first_year, period in zip((1991, 2001, 2011), normals, strict=True):
            (local_cache / f"clim_{first_year}.json").write_text(json.dumps(period))
        run = runpy.run_path(str(tree / "backend/scripts/horizon.py"))["run"]
        run.__globals__.update(STORE=store, CACHE=local_cache, ROOT=out)
        with (out / "horizon-results.txt").open("w") as output, contextlib.redirect_stdout(output):
            run()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot-cache", type=Path, help="optional full Previous Runs pilot cache")
    parser.add_argument("--station-daily", type=Path, help="ECCC climate-daily GeoJSON for the real horizon backtest")
    parser.add_argument("--produce", nargs=3, type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.produce:
        tree, source, out = args.produce
        if out.exists() or out.resolve().is_relative_to(source.resolve()):
            parser.error("worker output must be a new directory outside its source")
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            store = Path(tmp) / "store"
            shutil.copytree(source, store)
            produce(tree, store, out, args.pilot_cache, args.station_daily)
        return
    sys.path.insert(0, str(ROOT / "backend"))
    from wxc.retention import snapshot

    cache = ROOT / "data/cache"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        work = Path(tmp)
        base, raw = work / "base", work / "raw"
        extract(BASE, ["backend", "config", "data/backtest", "tests/test_score.py"], base)
        extract(DATA, ["kitimat"], raw)
        for label, day in (("current", WHEN.date()), ("aged", dt.date(2027, 1, 1))):
            sizes = snapshot(raw, work / label, day, raw_days=30)
            before = sum(row.original for row in sizes.values())
            after = sum(row.retained for row in sizes.values())
            print(label, "working tree bytes", before, after, "saved", before - after)
            for kind, row in sizes.items():
                print(label, kind, row.files, row.original, row.retained)
        pack_sizes(work, raw, work / "aged")
        # Each worker is a separate interpreter with its own input copy. All
        # library imports for the base run resolve to the base source tree.
        for label, tree, store in (("base", base, raw), ("default", ROOT, work / "current"),
                                   ("retained", ROOT, work / "aged")):
            command = [sys.executable, __file__, "--produce", tree, store, work / (label + "-out")]
            if args.pilot_cache:
                command += ["--pilot-cache", args.pilot_cache.resolve()]
            if args.station_daily:
                command += ["--station-daily", args.station_daily.resolve()]
            subprocess.run(command, check=True)
        outputs = sorted(p.relative_to(work / "base-out") for p in (work / "base-out").rglob("*") if p.is_file())
        for label in ("default", "retained"):
            output = work / (label + "-out")
            if outputs != sorted(p.relative_to(output) for p in output.rglob("*") if p.is_file()):
                raise ValueError(f"output file list differs: {label}")
        for name in outputs:
            values = [(work / (label + "-out") / name).read_bytes() for label in ("base", "default", "retained")]
            if values[1:] != [values[0], values[0]]:
                raise ValueError(f"output differs: {name}")
            print(name, len(values[0]), hashlib.sha256(values[0]).hexdigest(), "identical in all three runs")
        print("Live source score rows", len(pd.read_csv(work / "base-out/live_scores.csv")))
        if args.station_daily:
            station = station_records(args.station_daily)
            print("ECCC station data", len(station["features"]), "daily records",
                  hashlib.sha256(json.dumps(station).encode()).hexdigest())
        print("Previous Runs backtest inputs:", "full pilot cache" if args.pilot_cache else "deterministic fixture")


if __name__ == "__main__":
    main()
