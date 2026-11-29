"""Fetch the catalogue's fixed-lead archive in resumable, cost-limited intervals.

One process per cache. A durable reservation precedes each serial request.
The server's charge replaces the reservation when it supplies a cost header.
"""
import argparse
from datetime import date, timedelta
import fcntl
import gzip
import json
from pathlib import Path
import sys
from urllib import error, parse, request

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import openmeteo as om
from wxc.refresh import api_id

START = date(2024, 1, 1)
END = date(2026, 11, 28)
DAY = timedelta(days=1)
FIELDS = [f"temperature_2m_previous_day{n}" for n in range(1, 8)] + [
    f"precipitation_previous_day{n}" for n in (1, 3, 7)]
SOURCES = json.loads((ROOT / "config/sources.json").read_text())
PLACES = [p for p in json.loads((ROOT / "config/places.json").read_text())["places"]
          if p["status"] == "catalogue"]


def segments():
    day = START
    while day <= END:
        end = min(day + 89 * DAY, END)
        yield day, end
        day = end + DAY


def archive_url(place, model, start, end):
    params = dict(latitude=place["lat"], longitude=place["lon"], elevation=place["elevation_m"],
                  models=api_id(SOURCES, model), hourly=",".join(FIELDS), start_date=start,
                  end_date=end, timezone="GMT")
    return om.PREVIOUS_RUNS + "?" + parse.urlencode(params)


def validate(data, start, end):
    hourly = data["hourly"]
    expected = [f"{start + DAY*i}T{h:02}:00" for i in range((end-start).days+1) for h in range(24)]
    if (hourly["time"] != expected or set(hourly) != {"time", *FIELDS}
            or any(len(col) != len(expected) for col in hourly.values())
            or data["utc_offset_seconds"] != 0):
        raise ValueError("invalid archive time axis or fields")
    for field in FIELDS:
        unit = "°C" if field.startswith("temperature") else "mm"
        if data["hourly_units"].get(field) != unit:
            raise ValueError(f"unexpected units for {field}")


def append(path, row):
    with path.open("a") as out:
        print(json.dumps(row), file=out, flush=True)


def fetch(cache, budget):
    ledger = cache / "usage.jsonl"
    attempts = {}
    if ledger.exists():
        for line in ledger.read_text().splitlines():
            row = json.loads(line)
            attempts[row["attempt"]] = row["units"]
    spent = sum(attempts.values())
    number = max(attempts, default=0)
    for start, end in segments():
        for place in PLACES:
            for model in SOURCES["deterministic_pool"]:
                path = cache / place["id"] / model / f"{start}_{end}.json.gz"
                url = archive_url(place, model, start, end)
                if path.exists():
                    with gzip.open(path, "rt") as stream:
                        saved = json.load(stream)
                    if saved["url"] != url:
                        raise ValueError("saved archive request mismatch")
                    validate(saved["response"], start, end)
                    continue
                reserve = max(1, ((end-start).days+1)/14) + 0.1
                if spent + reserve >= budget:
                    raise ValueError(f"research allowance exhausted at {spent:.2f}")
                number += 1
                row = dict(attempt=number, url=url, units=reserve)
                append(ledger, row)
                spent += reserve
                req = request.Request(url, headers={"User-Agent": "Weather Consensus catalogue research",
                                                    "Accept-Encoding": "gzip"})
                try:
                    with om.pace(url), request.urlopen(req, timeout=90) as reply:
                        charge = float(reply.headers["X-RateLimit-Cost"])
                        append(ledger, dict(row, units=charge, status=reply.status))
                        spent += charge - reserve
                        if charge > reserve:
                            raise ValueError(f"charge exceeds reservation: {charge}")
                        raw = reply.read()
                        data = json.loads(gzip.decompress(raw) if reply.headers.get("Content-Encoding") == "gzip" else raw)
                except error.HTTPError as exc:
                    charge = float(exc.headers.get("X-RateLimit-Cost", reserve))
                    append(ledger, dict(row, units=charge, status=exc.code))
                    raise
                validate(data, start, end)
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(".tmp")
                with gzip.open(tmp, "wt") as out:
                    json.dump({"url": url, "response": data}, out, separators=(",", ":"))
                tmp.replace(path)
        print("completed through", end, "charged or reserved", round(spent, 2), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--budget", type=float, default=2150)
    args = ap.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    with (args.cache / "archive.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fetch(args.cache, args.budget)


if __name__ == "__main__":
    main()
