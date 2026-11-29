"""Fetch missing public fields only. One process, serial, durable rolling-day allowance."""
import argparse
import fcntl
import gzip
import json
import math
import time
from urllib import parse, request

import pandas as pd
from study import (CACHE, CONFIG, END, LEADS, MODELS, OLD_MODELS, PAD, PILOT, PILOT_CACHE,
                   START, STATIONS, TRANSFER, api_id, eccc, openmeteo)

FIELDS = [f"{var}_previous_day{lead}" for var in ("temperature_2m", "precipitation") for lead in LEADS]
NOAA = "https://www.ncei.noaa.gov/access/services/data/v1"
ERA = "https://archive-api.open-meteo.com/v1/archive"
HOURS = pd.date_range(START, PAD + " 23:00", freq="h").strftime("%Y-%m-%dT%H:%M").tolist()


def get(name, url, reserve=0):
    path = CACHE / (name + ".json.gz")
    if path.exists():
        with gzip.open(path, "rt") as stream:
            saved = json.load(stream)
        if saved["url"] != url:
            raise ValueError(f"cache query mismatch: {name}")
        return saved["data"]
    ledger = CACHE / "usage.jsonl"
    def log(row):
        with ledger.open("a") as out:
            print(json.dumps(row), file=out, flush=True)
    if reserve:
        now = time.time()
        rows = [json.loads(s) for s in ledger.read_text().splitlines()] if ledger.exists() else []
        used = sum(r["units"] for r in rows if now - r["time"] < 86400)
        if used + reserve > 2550:
            raise RuntimeError(f"rolling study allowance reached at {used:.2f}")
        log(dict(time=now, request=name, units=reserve, basis="reservation"))
        time.sleep(1)
    req = request.Request(url, headers={"Accept-Encoding": "gzip", "User-Agent": "Weather Consensus research"})
    with request.urlopen(req, timeout=150) as reply:
        if reserve and (cost := reply.headers.get("X-RateLimit-Cost")) is not None:
            log(dict(time=now, request=name, units=float(cost)-reserve, basis="response", charge=float(cost)))
        raw = reply.read()
        data = json.loads(gzip.decompress(raw) if reply.headers.get("Content-Encoding") == "gzip" else raw)
    tmp = path.with_suffix(".part")
    with gzip.open(tmp, "wt") as out:
        json.dump({"url":url,"data":data}, out, separators=(",",":"))
    tmp.replace(path)
    print(name, flush=True)
    return data


def grid(s, models, fields, era=False):
    params = dict(latitude=s.lat, longitude=s.lon, elevation=s.height, timezone="GMT",
                  start_date=START, end_date=PAD, models=",".join(models), hourly=",".join(fields))
    url = (ERA if era else openmeteo.PREVIOUS_RUNS) + "?" + parse.urlencode(params)
    name = "-".join([s.id, *models, fields[0].split("_previous")[0]])
    days = len(HOURS) / 24
    reserve = math.ceil(days/14 * max(1, len(fields)*len(models)/10, len(models) if len(fields)>=10 else 1))
    data = get(name, url, reserve)
    if data["hourly"]["time"] != HOURS or data["utc_offset_seconds"] or abs(data["elevation"]-s.height) > .16:
        raise ValueError(f"point or time mismatch: {name}")
    for model in models:
        for f in fields:
            k = f if len(models)==1 else f"{f}_{model}"
            if len(data["hourly"][k]) != len(HOURS) or data["hourly_units"][k] != ("°C" if f.startswith("temperature") else "mm"):
                raise ValueError(f"bad units or length: {name} {k}")
    return data


def forecasts(s):
    pilot = s == PILOT[0]
    old = TRANSFER / f"models_{s.id}.json"
    if pilot:
        if not all((PILOT_CACHE / "prev" / (m+".json")).exists() for m in MODELS):
            raise FileNotFoundError("Supply the existing annual Kitimat pilot cache before fetching")
        return
    for first in range(0,len(MODELS),3):
        batch = MODELS[first:first+3]
        for cached_temp in (True,False):
            models = [api_id(CONFIG,m) for m in batch if (old.exists() and api_id(CONFIG,m) in OLD_MODELS)==cached_temp]
            if models:
                grid(s,models,FIELDS[7:] if cached_temp else FIELDS)


def truth(s):
    if not s.id.startswith("US"):
        inventory = json.loads((TRANSFER/"ca-station-inventory.json").read_bytes())["features"]
        matches = [f["properties"] for f in inventory if f["id"]==s.id]
        if len(matches)!=1 or matches[0]["ENG_STN_OPERATOR_ACRONYM"]!="MSC":
            raise ValueError(f"unverified Canadian station operator: {s.id}")
    if s.id.startswith("US"):
        has_temp = s in PILOT and (TRANSFER / "truth_us.json").exists()
        params = dict(dataset="daily-summaries", stations=s.id, dataTypes="PRCP" if has_temp else "TMAX,TMIN,PRCP",
                      units="metric", format="json", startDate=START, endDate=END, includeAttributes="true")
        return get(s.id+"-obs", NOAA+"?"+parse.urlencode(params))
    if not (TRANSFER / f"truth_{s.id}.json").exists():
        return get(s.id+"-obs", eccc.daily_url(s.id,START,END))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind",choices=["forecasts","truth","era"])
    args = ap.parse_args()
    CACHE.mkdir(parents=True,exist_ok=True)
    with (CACHE / ("truth.lock" if args.kind=="truth" else "om.lock")).open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        for s in STATIONS:
            if args.kind=="truth":
                truth(s)
            elif args.kind=="era":
                grid(s,["era5"],["temperature_2m","precipitation"],True)
            else:
                forecasts(s)


if __name__ == "__main__":
    main()
