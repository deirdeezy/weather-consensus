"""Offline proof for the weekly full rebuild (to-do #14, review of 30 Nov 2026).

No network access: Previous Runs, Single Runs and station data come from local
files through a fake transport that answers exactly the requests the scorer
makes. Weighted units are estimates from the provider's formula, never live
X-RateLimit-Cost readings.

Inputs (read only):
  --data     a copy of the data branch (kitimat/ inside it)
  --archive  real Previous Runs and station data for the window: a folder with
             prev/<model>.json and daily_<station>.json (the annual pilot cache)
             and, optionally, --recent with prev_<model>.json files that extend it
  --code     the repository whose backend/ is scored (main or this branch)

Three nights at fixed clocks (09:47 UTC, the nightly's first run): Saturday 21,
Sunday 22 and Monday 23 November 2026, with fast_nightly and freshest_day on.
The real archive is used unchanged, so a full download equals the stitched
history; --revise adds a synthetic provider revision before the Sunday night.

    run      score the three nights and copy the score files after each night
    compare  byte-compare two run folders
"""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
import datetime as dt
import hashlib
import importlib
import json
from pathlib import Path
import shutil
import sys
from urllib.parse import parse_qs, urlsplit

DAY = dt.timedelta(days=1)
NIGHTS = (dt.date(2026, 11, 21), dt.date(2026, 11, 22), dt.date(2026, 11, 23))
FILES = ("scores.json", "hourly_scores.json", "live_scores.csv", "live_consensus.csv",
         "live_issues.csv")
# Synthetic revision (--revise): the provider rewrites one model's day 1
# temperatures on ten old days (inside the 60-day weight window, older than the
# seven-day overlap) by -1.5 deg C (-2.7 deg F). Not a real revision.
REVISED_MODEL = "gem_seamless"
REVISED_DAYS = (dt.date(2026, 10, 10), dt.date(2026, 10, 19))
REVISED_FIELD = "temperature_2m_previous_day1"
REVISED_BY = -1.5


def load_code(root: Path):
    sys.path.insert(0, str(root / "backend"))
    names = ("hourly", "horizon", "openmeteo", "score", "refresh")
    return {n: importlib.import_module(f"wxc.{n}") for n in names}


class Archive:
    """Answers Previous Runs, Single Runs and station requests from local files."""

    def __init__(self, wxc, archive: Path, recent: Path | None, data: Path, place, cfg):
        self.wxc, self.data, self.place = wxc, data, place
        self.station = place["truth"]["climate_id"]
        self.truth = json.loads((archive / f"daily_{self.station}.json").read_bytes())
        api = wxc["refresh"].api_id
        self.names = {api(cfg, m): m for m in cfg["deterministic_pool"]}
        self.models = {}
        for m in cfg["deterministic_pool"]:
            year = json.loads((archive / "prev" / f"{m}.json").read_bytes())
            late = recent / f"prev_{m}.json" if recent else None
            if late and late.exists():
                year = merge(year, json.loads(late.read_bytes()), m)
            self.models[m] = year
        self.requests: list[tuple] = []
        self.revised = False

    def revise(self):
        data = self.models[REVISED_MODEL]
        column = data["hourly"][REVISED_FIELD]
        first, last = REVISED_DAYS
        n = 0
        for i, hour in enumerate(data["hourly"]["time"]):
            if str(first) <= hour[:10] <= str(last) and column[i] is not None:
                column[i] = round(column[i] + REVISED_BY, 1)
                n += 1
        self.revised = True
        return n

    def station_data(self, cid, first, last):
        assert cid == self.station
        rows = [f for f in self.truth["features"] if first <= f["properties"]["LOCAL_DATE"][:10] <= last]
        return {"type": "FeatureCollection", "features": rows}

    def get(self, url, log=None):
        om = self.wxc["openmeteo"]
        q = parse_qs(urlsplit(url).query)
        model = self.names[q["models"][0]]
        if url.startswith(om.SINGLE_RUNS):
            path = self.wxc["horizon"].single_run_path(self.data, self.place["id"], model,
                                                      dt.date.fromisoformat(q["run"][0][:10]))
            self.requests.append(("single", model, 1, 1.0))
            if not path.is_file():
                raise RuntimeError("the data branch copy lacks this Single Run")
            return json.loads(path.read_bytes())
        assert url.startswith(om.PREVIOUS_RUNS)
        first, last = (dt.date.fromisoformat(q[k][0]) for k in ("start_date", "end_date"))
        data = self.models[model]
        hours = data["hourly"]["time"]
        a, b = bisect_left(hours, f"{first}T00:00"), bisect_right(hours, f"{last}T23:00")
        days = (last - first).days + 1
        if b - a != days * 24:
            raise RuntimeError(f"archive lacks {model} {first} to {last}")
        fields = len(q["hourly"][0].split(","))
        self.requests.append(("previous", model, days, max(1, fields / 10) * max(1, days / 14)))
        return {**data, "hourly": {k: v[a:b] for k, v in data["hourly"].items()}}

    def night_counts(self):
        prev = [r for r in self.requests if r[0] == "previous"]
        out = {"previous_runs": len(prev),
               "previous_full_window": sum(r[2] > 7 for r in prev),
               "previous_seven_days": sum(r[2] == 7 for r in prev),
               "single_runs": sum(r[0] == "single" for r in self.requests),
               "estimated_weighted": round(sum(r[3] for r in self.requests), 2)}
        self.requests.clear()
        return out


def merge(year, late, model):
    for k in ("latitude", "longitude", "elevation", "utc_offset_seconds", "hourly_units"):
        if year[k] != late[k]:
            raise SystemExit(f"{model}: archive and recent copy disagree on {k}")
    hours = year["hourly"]["time"]
    start = hours.index(late["hourly"]["time"][0]) if late["hourly"]["time"][0] in hours else len(hours)
    for k, v in late["hourly"].items():
        if year["hourly"][k][start:start + len(v)] != v[:len(hours) - start]:
            raise SystemExit(f"{model}: archive and recent copy disagree on {k}")
    return {**year, "hourly": {k: year["hourly"][k][:start] + v for k, v in late["hourly"].items()}}


def prepare(data: Path, out: Path, pid: str):
    """The data branch copy, without Single Runs from the first night on (the
    nights fetch them, as on GitHub) and without any rebuild state."""
    first = NIGHTS[0] - DAY

    def omit(directory, names):
        if Path(directory).parent.name == "single":
            return {n for n in names if n[:10] >= str(first)}
        return {n for n in names if n in ("rebuild.json", "rebuild_drift.jsonl")}

    shutil.copytree(data / pid, out / pid, ignore=omit)


def run(args):
    repo = Path(__file__).resolve().parents[3]
    wxc = load_code(args.code.resolve())
    place = next(p for p in json.loads((repo / "config/places.json").read_bytes())["places"]
                 if p["id"] == "kitimat")
    cfg = {**json.loads((repo / "config/sources.json").read_bytes()),
           "freshest_day": True, "fast_nightly": True}
    wxc["horizon"].PACE_S = 0
    store = args.out / "store"
    args.out.mkdir(parents=True, exist_ok=False)
    prepare(args.data, store, place["id"])
    archive = Archive(wxc, args.archive, args.recent, args.data, place, cfg)
    report = {"code": str(args.code), "nights": {}}
    for issue in NIGHTS:
        if args.revise and issue.weekday() == 6:
            report["revised_values"] = archive.revise()
        clock = int(dt.datetime.combine(issue, dt.time(9, 47), dt.timezone.utc).timestamp())
        result = wxc["score"].score(place, cfg, store, issue=issue, now=clock, get=archive.get,
                                    fetch_obs=archive.station_data,
                                    fetch_normal=lambda _: (_ for _ in ()).throw(
                                        AssertionError("normal must come from the data branch")),
                                    echo=lambda *_: None)
        wxc["hourly"].score(store, place, cfg, issue, clock)
        night = args.out / str(issue)
        night.mkdir()
        for name in FILES:
            shutil.copy2(store / place["id"] / name, night / name)
        d1 = result["scores"]["leads"]["1"]["tmax"]["sources"]
        report["nights"][str(issue)] = {
            "weekday": issue.strftime("%A"), "requests": archive.night_counts(),
            "downloads_stale": result["scores"]["downloads_stale"],
            "day1_high_weights": {m: x["weight"] for m, x in d1.items()}}
    drift = store / place["id"] / "history" / "rebuild_drift.jsonl"
    report["rebuild_drift"] = [json.loads(x) for x in drift.read_text().splitlines()] if drift.exists() else []
    state = store / place["id"] / "history" / "rebuild.json"
    report["rebuild_state"] = json.loads(state.read_bytes()) if state.exists() else None
    report["live_open_meteo_calls"] = 0
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


def compare(args):
    out = {}
    for night in NIGHTS:
        for name in FILES:
            a, b = ((d / str(night) / name).read_bytes() for d in (args.a, args.b))
            same = a == b
            note = "identical"
            if not same and name.endswith(".json"):
                ja, jb = json.loads(a), json.loads(b)
                ja.pop("computed_at", None), jb.pop("computed_at", None)
                note = "identical apart from computed_at" if ja == jb else "DIFFERENT"
            elif not same:
                note = "DIFFERENT"
            out[f"{night} {name}"] = {"result": note, "sha256": hashlib.sha256(a).hexdigest()[:16]}
    print(json.dumps(out, indent=2))
    return 0 if all(v["result"] != "DIFFERENT" for v in out.values()) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--code", type=Path, required=True)
    r.add_argument("--data", type=Path, required=True)
    r.add_argument("--archive", type=Path, required=True)
    r.add_argument("--recent", type=Path)
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--revise", action="store_true")
    c = sub.add_parser("compare")
    c.add_argument("a", type=Path)
    c.add_argument("b", type=Path)
    args = ap.parse_args()
    if args.cmd == "run":
        run(args)
        return 0
    return compare(args)


if __name__ == "__main__":
    sys.exit(main())
