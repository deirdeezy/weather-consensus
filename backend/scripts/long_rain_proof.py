"""Compare default outputs from the base revision and this checkout on identical inputs."""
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
from pathlib import Path

BASE = "088938db02eb09fc67a5df690be4ed2f288881e6"
SNAPSHOT = "9621709fdcc2c2323b2f0736e74232ea3776c6b8"
ROOT = Path(__file__).resolve().parents[2]
PUBLICATION_TIME = int(dt.datetime(2026, 11, 28, 22, tzinfo=dt.timezone.utc).timestamp())


def extract(revision: str, paths: list[str], destination: Path) -> None:
    archive = subprocess.check_output(["git", "archive", revision, *paths], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(destination, filter="data")


def produce(tree: Path, scratch: Path, snapshot: Path) -> None:
    sys.path.insert(0, str(tree / "backend"))
    from wxc import eccc, publish, score

    # Actual snapshot, including the beta conditions and public backtest pointer.
    store = scratch / "store"
    shutil.copytree(snapshot, store)
    out = scratch / "public"
    place = next(p for p in json.loads((tree / "config/places.json").read_text())["places"]
                 if p["id"] == "kitimat")
    cfg = json.loads((tree / "config/sources.json").read_text())
    publish.publish(place, cfg, store, out, now=PUBLICATION_TIME, backtest_dir=tree / "data/backtest")

    # Exercise the scoring and backtest math on the repo's deterministic fixture.
    # The full private Previous Runs pilot cache is not a prerequisite.
    fixtures = runpy.run_path(str(tree / "tests/test_score.py"))
    pool = ["ecmwf_ifs", "wild"]
    prev = {m: fixtures["prev_payload"](source) for m, source in zip(pool, ["steady", "wild"])}
    truth = eccc.parse_daily(fixtures["obs_payload"]())
    long = {m: {lead: truth.assign(pcp=2.5) for lead in score.LONG_LEADS} for m in pool}
    normal = publish.load_normal(store, place)
    trained = score.build_scores(truth, prev, pool, fixtures["ISSUE"], long, normal)
    (out / "score-ingredients.json").write_text(json.dumps(trained, separators=(",", ":")))
    # Run the normal nightly entry point, including the stored live score files.
    # Every download is injected locally, with a fixed clock.
    score.hz.PACE_S = 0
    nightly = scratch / "nightly"
    fake_get = fixtures["fake_get"]
    score.score(fixtures["PLACE"], fixtures["CFG"], nightly, issue=fixtures["ISSUE"],
                get=fake_get, fetch_obs=fixtures["obs_payload"], fetch_normal=lambda cid: [],
                echo=lambda *args: None, now=PUBLICATION_TIME)
    for name in ("scores.json", "live_scores.csv", "live_consensus.csv", "live_issues.csv"):
        shutil.copyfile(nightly / "kitimat" / name, out / name)
    backtest = runpy.run_path(str(tree / "backend/scripts/backtest.py"))["scores"]
    suite = backtest.__globals__
    (scratch / "data/backtest").mkdir(parents=True)
    suite["ROOT"] = scratch
    suite["RESULTS"] = scratch / "data/backtest/kitimat.json"
    suite["load"] = lambda: (truth, {m: score.previous_runs_daily(p) for m, p in prev.items()})
    with contextlib.redirect_stdout(io.StringIO()):
        backtest()
    shutil.copyfile(suite["RESULTS"], out / "rebuilt-test-backtest.json")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--produce", nargs=3, type=Path, metavar=("TREE", "WORK", "SNAPSHOT"),
                        help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.produce:
        produce(*args.produce)
        return
    cache = ROOT / "data/cache"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        work = Path(temp)
        before, store = work / "base", work / "snapshot"
        extract(BASE, ["backend", "tests", "config", "data/backtest"], before)
        extract(SNAPSHOT, ["kitimat"], store)
        for label, tree in (("before", before), ("after", ROOT)):
            subprocess.run([sys.executable, __file__, "--produce", tree, work / label, store], check=True)
        for path in ("kitimat.json", "backtest/kitimat.json", "scores.json", "score-ingredients.json",
                     "live_scores.csv", "live_consensus.csv", "live_issues.csv", "rebuilt-test-backtest.json"):
            first, second = [(work / label / "public" / path).read_bytes() for label in ("before", "after")]
            print(path, len(second), hashlib.sha256(second).hexdigest(), "equal" if first == second else "DIFFERENT")
            if first != second:
                raise SystemExit(1)


if __name__ == "__main__":
    main()
