"""Replay a cold and warm scoring night against an existing annual pilot and frozen store.

No network access. The original station and model files are read-only. Use
--cache for the annual daily and prev/ inputs and --store for the pinned data
snapshot. Counts are requests observed by the replay transport. Weighted units
are estimates, never live X-RateLimit-Cost readings.
"""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
import datetime as dt
import json
from pathlib import Path
import shutil
import sys
import tempfile
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import hourly, horizon, openmeteo, score
from wxc.refresh import api_id

DAY = dt.timedelta(days=1)
ISSUE = dt.date(2026, 10, 31)
FILES = ("scores.json", "live_scores.csv", "live_consensus.csv", "live_issues.csv", "hourly_scores.json")


class Replay:
    def __init__(self, cache, store, place, cfg):
        self.store = store
        self.place = place
        self.station = place["truth"]["climate_id"]
        self.truth = json.loads((cache / f"daily_{self.station}.json").read_bytes())
        self.names = {api_id(cfg, model): model for model in cfg["deterministic_pool"]}
        self.models = {model: json.loads((cache / "prev" / f"{model}.json").read_bytes())
                       for model in self.names.values()}
        self.requests = []
        self.withhold = True
        self.correction = str(ISSUE - 18 * DAY)
        self.affected = 0

    def station_data(self, cid, first, last):
        assert cid == self.station
        features = []
        for feature in self.truth["features"]:
            row = feature["properties"]
            date = row["LOCAL_DATE"][:10]
            if first <= date <= last:
                if date == self.correction:
                    assert all(row[k] is not None for k in
                               ("MAX_TEMPERATURE", "MIN_TEMPERATURE", "TOTAL_PRECIPITATION"))
                    self.affected += 1
                    if self.withhold:
                        row = {**row, "MAX_TEMPERATURE": None, "MIN_TEMPERATURE": None,
                               "TOTAL_PRECIPITATION": None}
                features.append({**feature, "properties": row})
        return {"type": "FeatureCollection", "features": features}

    def get(self, url, log):
        q = parse_qs(urlsplit(url).query)
        model = self.names[q["models"][0]]
        if url.startswith(openmeteo.SINGLE_RUNS):
            path = horizon.single_run_path(self.store, self.place["id"], model,
                                           dt.date.fromisoformat(q["run"][0][:10]))
            if not path.is_file():
                raise RuntimeError("pinned snapshot lacks the requested Single Run")
            self.requests.append(("single", 1, 1))
            return json.loads(path.read_bytes())
        assert url.startswith(openmeteo.PREVIOUS_RUNS)
        first, last = (dt.date.fromisoformat(q[k][0]) for k in ("start_date", "end_date"))
        data = self.models[model]
        hours = data["hourly"]["time"]
        a, b = bisect_left(hours, f"{first}T00:00"), bisect_right(hours, f"{last}T23:00")
        days = (last - first).days + 1
        assert b - a == days * 24
        count = len(q["hourly"][0].split(","))
        self.requests.append(("previous", days, max(1, count / 10) * max(1, days / 14)))
        return {**data, "hourly": {name: values[a:b] for name, values in data["hourly"].items()}}

    def counts(self):
        return {"http_requests": len(self.requests),
                "previous_request_days": dict(Counter(days for kind, days, _ in self.requests
                                                       if kind == "previous")),
                "single_requests": sum(kind == "single" for kind, _, _ in self.requests),
                "estimated_weighted": round(sum(weight for _, _, weight in self.requests), 2)}


def prepare(root, snapshot, pid):
    def omit_future(directory, names):
        if Path(directory).parent.name == "single":
            return {name for name in names if name[:10] >= str(ISSUE - DAY)}
        return set()

    shutil.copytree(snapshot / pid, root / pid, ignore=omit_future)
    # Recompute history and scores. Live logs and the station archive are identical inputs.
    history = root / pid / "history"
    for path in history.glob("prev_*.json"):
        path.unlink()


def score_night(root, replay, cfg):
    replay.requests.clear()
    clock = int(dt.datetime.combine(ISSUE, dt.time(20), dt.timezone.utc).timestamp())
    def no_normal(_):
        raise AssertionError("normal must come from the frozen store")
    result = score.score(replay.place, cfg, root, issue=ISSUE, now=clock, get=replay.get,
                         fetch_obs=replay.station_data, fetch_normal=no_normal, echo=lambda *_: None)
    assert not result["scores"]["downloads_stale"]
    hourly.score(root, replay.place, cfg, ISSUE, clock)
    return replay.counts()


def leaves(obj):
    if isinstance(obj, dict):
        return sum(leaves(v) for v in obj.values())
    if isinstance(obj, list):
        return sum(leaves(v) for v in obj)
    return 1


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", required=True, type=Path)
    ap.add_argument("--store", required=True, type=Path)
    args = ap.parse_args()
    place = next(p for p in json.loads((ROOT / "config/places.json").read_bytes())["places"]
                 if p["id"] == "kitimat")
    cfg = {**json.loads((ROOT / "config/sources.json").read_bytes()), "freshest_day": True}
    fast = {**cfg, "fast_nightly": True}
    horizon.PACE_S = 0
    replay = Replay(args.cache, args.store, place, cfg)
    with tempfile.TemporaryDirectory() as tmp:
        full, warm = Path(tmp) / "full", Path(tmp) / "warm"
        for root in (full, warm):
            prepare(root, args.store, place["id"])
        # Prime only the model history on the preceding night. Start the measured
        # night with the same missing Single Runs on both paths.
        score.fetch_history(place, fast, warm, ISSUE - DAY, replay.get, replay.station_data, lambda *_: None)
        seed = replay.counts()
        score_night(full, replay, cfg)
        uncorrected = json.loads((full / place["id"] / "scores.json").read_bytes())["leads"]
        # Make the same one-day Single Run gap again for the measured full rebuild.
        shutil.rmtree(full)
        prepare(full, args.store, place["id"])
        replay.withhold = False
        before = score_night(full, replay, cfg)
        after = score_night(warm, replay, fast)
        assert replay.affected == 4
        for relative in FILES:
            a, b = ((root / place["id"] / relative).read_bytes() for root in (full, warm))
            if a != b:
                raise AssertionError(f"full and warm differ: {relative}")
        corrected = json.loads((full / place["id"] / "scores.json").read_bytes())
        assert uncorrected != corrected["leads"] and set(map(int, corrected["leads"])) == set(range(1, 15))
        print(json.dumps({"issue": str(ISSUE), "station_correction_simulated": replay.correction,
                          "uncorrected_scores_differ": True, "files_identical": FILES,
                          "score_leaf_values_compared": leaves(corrected),
                          "previous_seed": seed, "full_night": before, "warm_night": after,
                          "live_open_meteo_calls": 0}, indent=2))


if __name__ == "__main__":
    main()
