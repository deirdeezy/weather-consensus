"""Prove default publish, scoring and pilot backtest compatibility without network access."""
import argparse
import contextlib
import datetime as dt
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILES = ("public/kitimat.json", "public/backtest/kitimat.json", "scores.json", "data/backtest/kitimat.json")


def generate(side):
    sys.path[:0] = [str(side / name) for name in ("backend", "backend/scripts", "tests")]
    import backtest
    import test_score as fixture
    from wxc import eccc, publish, refresh, score

    config = json.loads((side / "config/sources.json").read_text())
    place = json.loads((side / "config/places.json").read_text())["places"][0]
    store = side / "data/store"
    log = (store / "kitimat/now_log.jsonl").read_text().splitlines()
    now = int(dt.datetime.fromisoformat(json.loads(log[-1])["issued_at"]).timestamp())
    publish.publish(place, config, store, side / "public", now=now, backtest_dir=side / "data/backtest")

    # Use the repo's seeded offline fixture for generating fresh scores and a fresh Tested card.
    templates = [fixture.prev_payload(seed) for seed in ("steady", "middle", "wild")]
    previous = {name: templates[i % len(templates)] for i, name in enumerate(config["deterministic_pool"])}
    daily = fixture.obs_payload()
    scores = score.build_scores(eccc.parse_daily(daily), previous, list(previous), fixture.ISSUE)
    refresh._write_json(side / "scores.json", scores)
    refresh._write_json(side / "data/cache/daily_1064324.json", daily)
    for name, payload in previous.items():
        refresh._write_json(side / f"data/cache/prev/{name}.json", payload)
    with contextlib.redirect_stdout(io.StringIO()):
        backtest.scores()


def prove(base, store):
    parts = ["backend", "config", "data/backtest", "tests/test_score.py"]
    tmp = ROOT / "data/cache"
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tmp) as folder:
        before, after = [Path(folder) / name for name in ("base", "topic")]
        archive = subprocess.check_output(["git", "archive", base, *parts], cwd=ROOT)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(before, filter="data")
        for part in parts:
            src, dst = ROOT / part, after / part
            if src.is_dir():
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
            else:
                dst.parent.mkdir(parents=True)
                shutil.copy2(src, dst)
        for side in (before, after):
            shutil.copytree(store / "kitimat", side / "data/store/kitimat")
            subprocess.run([sys.executable, __file__, "--side", str(side)], cwd=ROOT, check=True)
        outputs = {}
        for name in FILES:
            a, b = [(side / name).read_bytes() for side in (before, after)]
            if a != b:
                raise AssertionError(f"bytes differ for {name}")
            outputs[name] = {"identical": True, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
        return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="088938db02eb09fc67a5df690be4ed2f288881e6")
    parser.add_argument("--store", type=Path)
    parser.add_argument("--side", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.side:
        generate(args.side)
    elif args.store:
        print(json.dumps(prove(args.base, args.store), indent=2))
    else:
        parser.error("--store is required")
