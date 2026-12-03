"""Measure the 29 November Kitimat warm night in a fresh, isolated copy of the store.

Use --live only after the offline preflight. Ledger entries precede each HTTP
attempt. Each approved model URL can be used once, even after an interruption.
"""
import argparse
import datetime as dt
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import shutil
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import eccc, horizon, hourly, openmeteo as om, previous_history as history, score
from wxc.refresh import _write_json, api_id

ISSUE = dt.date(2026, 11, 29)
DAY = dt.timedelta(days=1)
FIRST = ISSUE - score.HISTORY_DAYS * DAY
TAIL = ISSUE - (history.OVERLAP_DAYS - 1) * DAY
LAST_ARCHIVED = dt.date(2026, 10, 31)
LIMIT = Decimal(50)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def requests_for(place, cfg, cache, snapshot):
    manifest = json.loads((cache / "manifest.json").read_bytes())
    plan, previous = {}, {}
    for source in cfg["deterministic_pool"]:
        path = f"prev/{source}.json"
        raw = (cache / path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest[path]:
            raise ValueError(f"invalid digest for {source}")
        payload = json.loads(raw)
        if not history._complete(payload, dt.date(2025, 11, 1), LAST_ARCHIVED):
            raise ValueError(f"incomplete annual archive for {source}")
        previous[source] = payload
        model = api_id(cfg, source)
        args = (place["lat"], place["lon"], place["elevation_m"], model)
        for phase, first, last, reserve in [
            ("prepare", LAST_ARCHIVED + DAY, TAIL - DAY, "2.4"),
            ("warm", TAIL, ISSUE, "1.6"),
        ]:
            url = om.previous_runs_url(*args, str(first), str(last))
            plan[url] = (phase, source, Decimal(reserve))
        for i in range(score.HISTORY_DAYS):
            day = FIRST + i * DAY
            saved = horizon.single_run_path(snapshot, place["id"], source, day)
            if not saved.is_file() and not saved.with_suffix(".missing").is_file():
                url = om.single_run_url(*args, str(day) + horizon.RUN_HOUR)
                plan[url] = ("single", source, Decimal("1.2"))
    if sum(item[2] for item in plan.values()) >= LIMIT:
        raise ValueError("preflight exceeds the strict 50-unit ceiling")
    return plan, previous


class Transport:
    def __init__(self, plan, ledger):
        self.plan = dict(plan)
        self.ledger = ledger
        self.spent = Decimal(0)
        self.stopped = False
        self.opener = urllib.request.build_opener(NoRedirect)

    def record(self, **fields):
        with self.ledger.open("a") as log:
            print(json.dumps(fields), file=log, flush=True)

    def get(self, url, log=None):
        if self.stopped or url not in self.plan:
            self.stopped = True
            raise ValueError("unexpected or repeated request blocked before dispatch")
        phase, model, reserve = self.plan.pop(url)
        if self.spent + reserve >= LIMIT:
            self.stopped = True
            raise ValueError("research budget exhausted")
        self.stopped = True
        self.spent += reserve
        self.record(phase=phase, model=model, url=url, reserved=str(reserve))
        request = urllib.request.Request(url, headers={"User-Agent": "Weather Consensus research"})
        try:
            with om.pace(url), self.opener.open(request, timeout=90) as response:
                cost = response.headers.get("X-RateLimit-Cost")
                self.record(phase=phase, model=model, status=response.status, cost=cost)
                if cost is None or not Decimal(0) <= Decimal(cost) <= reserve:
                    raise ValueError("missing or unexpected cost header")
                data = json.load(response)
        except urllib.error.HTTPError as error:
            self.record(phase=phase, model=model, status=error.code,
                        cost=error.headers.get("X-RateLimit-Cost"))
            raise
        self.spent += Decimal(cost) - reserve
        self.stopped = False
        return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    place = next(p for p in json.loads((ROOT / "config/places.json").read_bytes())["places"]
                 if p["id"] == "kitimat")
    cfg = {**json.loads((ROOT / "config/sources.json").read_bytes()),
           "freshest_day": True, "fast_nightly": True,
           # 29 Nov 2026 was a Sunday: keep the measured warm night (no weekly rebuild).
           "weekly_rebuild": False}
    plan, previous = requests_for(place, cfg, args.cache, args.snapshot)
    print("preflight", {phase: sum(v[0] == phase for v in plan.values())
                        for phase in ("prepare", "warm", "single")},
          "maximum reserved", sum(v[2] for v in plan.values()), flush=True)
    if not args.live:
        return
    args.output.mkdir(exist_ok=False)
    store = args.output / "store"
    shutil.copytree(args.snapshot / "kitimat", store / "kitimat")
    network = Transport(plan, args.output / "headers.jsonl")
    station = eccc.fetch_daily(place["truth"]["climate_id"], str(FIRST), str(ISSUE))
    if not station["features"]:
        raise ValueError("station returned no records")
    for source, payload in previous.items():
        model = api_id(cfg, source)
        query = (place["lat"], place["lon"], place["elevation_m"], model)
        bridge = network.get(om.previous_runs_url(*query, str(LAST_ARCHIVED + DAY), str(TAIL - DAY)))
        if (not history._complete(bridge, LAST_ARCHIVED + DAY, TAIL - DAY)
                or any(payload[k] != bridge[k] for k in history.GRID)):
            raise ValueError(f"incompatible history for {source}")
        offset = payload["hourly"]["time"].index(f"{FIRST}T00:00")
        prefix = {key: column[offset:] + bridge["hourly"][key] for key, column in payload["hourly"].items()}
        seed = {**payload, "hourly": prefix}
        key = om.previous_runs_url(*query, "START", "END")
        saved = history.update(None, key, str(FIRST), str(TAIL - DAY), lambda *_: seed)
        path = store / "kitimat" / "history" / f"prev_{source}.json"
        _write_json(path, saved)
        if history.read_saved(path, key) is None:
            raise ValueError(f"invalid prepared history for {source}")

    now = int(dt.datetime.now(dt.timezone.utc).timestamp())
    result = score.score(place, cfg, store, issue=ISSUE, now=now, get=network.get,
                         fetch_obs=lambda *_: station)
    if network.stopped or network.plan or result["scores"]["downloads_stale"]:
        raise ValueError("incomplete warm run: inspect headers and refusal log")
    hourly.score(store, place, cfg, ISSUE, now)
    print("completed, charged including preparation", network.spent)


if __name__ == "__main__":
    main()
