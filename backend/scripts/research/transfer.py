"""Station-to-station temperature calibration pilot. No production imports this module."""
from __future__ import annotations

import argparse
from collections.abc import Callable
import datetime as dt
import hashlib
import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import consensus, daily, eccc, openmeteo

START = dt.date(2026, 4, 1)
END = dt.date(2026, 10, 31)
EVAL_START = dt.date(2026, 7, 1)
PAD_END = END + dt.timedelta(days=1)
CACHE = ROOT / "data/cache/transfer"
MODELS = ("ncep_gfs_seamless", "cmc_gem_seamless", "dwd_icon_seamless", "ecmwf_ifs")
LEADS = range(1, 8)


@dataclass(frozen=True)
class Station:
    id: str
    name: str
    terrain: str
    lat: float
    lon: float
    height: float
    start_utc: int


# Canadian IDs are the ECCC climate identifiers. US IDs are NCEI GHCN-Daily.
STATIONS = (
    Station("1064324", "Kitimat Forest Ave", "coastal valley", 54.0536, -128.6336, 98, 6),
    Station("3050519", "Banff CS", "mountain valley", 51.193358, -115.552236, 1396.9, 6),
    Station("5023262", "Winnipeg The Forks", "urban prairie", 49.88833, -97.12944, 230, 6),
    Station("USW00024233", "Seattle Tacoma", "coastal metro", 47.44467, -122.31442, 112.5, 8),
    Station("USW00024234", "Seattle Boeing Field", "coastal metro", 47.54554, -122.31475, 7.6, 8),
    Station("USW00024227", "Olympia", "coastal lowland", 46.97371, -122.90493, 60.9, 8),
    Station("USW00003017", "Denver International", "high plains", 39.84657, -104.65623, 1647.2, 7),
    Station("USW00014914", "Fargo Hector", "prairie", 46.92424, -96.81186, 272.8, 6),
)


def distance(a: Station, b: Station) -> float:
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    h = (math.sin((lat2-lat1)/2)**2
         + math.cos(lat1)*math.cos(lat2)*math.sin(math.radians(b.lon-a.lon)/2)**2)
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def requests():
    for station in STATIONS:
        if not station.id.startswith("US"):
            yield f"truth_{station.id}.json", eccc.daily_url(station.id, str(START), str(PAD_END)), 0
    query = dict(dataset="daily-summaries", dataTypes="TMAX,TMIN", units="metric", format="json",
                 stations=",".join(s.id for s in STATIONS if s.id.startswith("US")),
                 startDate=str(START), endDate=str(END), includeAttributes="true")
    yield "truth_us.json", "https://www.ncei.noaa.gov/access/services/data/v1?" + urllib.parse.urlencode(query), 0
    for s in STATIONS:
        url, units = model_request(s, START, PAD_END)
        yield f"models_{s.id}.json", url, units


def model_request(station, start, end):
    query = dict(latitude=station.lat, longitude=station.lon, elevation=station.height, timezone="GMT",
                 hourly=",".join(f"temperature_2m_previous_day{i}" for i in LEADS),
                 models=",".join(MODELS), start_date=str(start), end_date=str(end))
    duration = (end - start).days + 1
    units = math.ceil(max(1, len(LEADS) * len(MODELS) / 10 * max(1, duration / 14)))
    return openmeteo.PREVIOUS_RUNS + "?" + urllib.parse.urlencode(query), units


def validate_model(payload, station, start, end):
    if payload.get("error"):
        raise ValueError(f"Forecast refused for {station.id}: {payload.get('reason')}")
    if payload["utc_offset_seconds"] != 0 or not math.isclose(payload["elevation"], station.height, abs_tol=.15):
        raise ValueError(f"Unexpected time zone or elevation for {station.id}")
    expected_times = pd.date_range(start, end + dt.timedelta(days=1), inclusive="left", freq="h")
    fields = {f"temperature_2m_previous_day{lead}_{model}" for lead in LEADS for model in MODELS}
    hourly = payload["hourly"]
    units = payload["hourly_units"]
    if set(hourly) != fields | {"time"} or set(units) != set(hourly):
        raise ValueError("Unexpected model, variable or unit fields")
    if units["time"] != "iso8601" or not pd.DatetimeIndex(pd.to_datetime(hourly["time"])).equals(expected_times):
        raise ValueError("Missing, duplicate or out-of-order UTC forecast hours")
    for field in fields:
        if units[field] != "°C" or len(hourly[field]) != len(expected_times):
            raise ValueError(f"Incorrect units or hourly length for {field}")
        if any(v is not None and (type(v) not in (float, int) or not math.isfinite(v)) for v in hourly[field]):
            raise ValueError(f"Invalid temperature in {field}")


def validate_truth(payload):
    if isinstance(payload, list):
        if not payload:
            raise ValueError("Empty US daily response")
    elif (not payload.get("features") or payload.get("error")
          or any(x.get("rel") == "next" for x in payload.get("links", []))):
        raise ValueError("Empty, incomplete or refused station response")


def download(dest: Path, ledger: Path, url: str, reserve: int, budget: int, validate: Callable):
    if dest.exists():
        obj = json.loads(dest.read_bytes())
        validate(obj)
        return obj
    day = dt.datetime.now(dt.timezone.utc).date().isoformat()
    def record(units, basis):
        with ledger.open("a") as f:
            print(json.dumps(dict(utc_day=day, file=str(dest.relative_to(ledger.parent)), units=units, basis=basis)), file=f)
    if reserve:
        used = sum(r["units"] for r in map(json.loads, ledger.read_text().splitlines())
                   if r["utc_day"] == day) if ledger.exists() else 0
        if used + reserve > budget:
            raise SystemExit(f"{dest.name}: {reserve} units exceed remaining budget {budget - used:g}")
        record(reserve, "reservation before request")
        time.sleep(1)
    def reconcile(headers):
        actual = headers.get("X-RateLimit-Cost")
        if reserve and actual is not None:
            record(float(actual) - reserve, f"header cost {actual}")
    try:
        with urllib.request.urlopen(url, timeout=150) as response:
            reconcile(response.headers)
            raw = response.read()
    except urllib.error.HTTPError as error:
        reconcile(error.headers)
        raise
    obj = json.loads(raw)
    validate(obj)
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = dest.with_suffix(".part")
    temp.write_bytes(raw)
    temp.replace(dest)
    print(dest.name, "bytes", len(raw), flush=True)
    return obj


def fetch_chunks(cache, station, days, budget, start=START, end=PAD_END):
    """Validate and cache each dated response. Publish a full file only after validation."""
    first = start
    joined = None
    while first <= end:
        last = min(end, first + dt.timedelta(days=days - 1))
        url, units = model_request(station, first, last)
        path = cache / "chunks" / station.id / f"{first}_{last}.json"
        payload = download(path, cache / "usage.jsonl", url, units, budget,
                           lambda data: validate_model(data, station, first, last))
        if joined is None:
            joined = payload
        else:
            for key in ("latitude", "longitude", "elevation", "utc_offset_seconds", "timezone", "hourly_units"):
                if joined[key] != payload[key]:
                    raise ValueError(f"{station.id}: incompatible {key} in chunk starting {first}")
            for key, values in payload["hourly"].items():
                joined["hourly"][key].extend(values)
            joined["generationtime_ms"] = joined.get("generationtime_ms", 0) + payload.get("generationtime_ms", 0)
        first = last + dt.timedelta(days=1)
    validate_model(joined, station, start, end)
    dest = cache / f"models_{station.id}.json"
    temp = dest.with_suffix(".part")
    temp.write_text(json.dumps(joined, separators=(",", ":")))
    temp.replace(dest)


def fetch(cache: Path, budget: int, stations, chunk_days=None):
    """One downloader per cache; overlapping processes would share the same allowance."""
    import fcntl
    cache.mkdir(exist_ok=True, parents=True)
    by_name = {f"models_{s.id}.json": s for s in stations}
    with (cache / "fetch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for name, url, reserve in requests():
            dest = cache / name
            if reserve == 0:
                download(dest, cache / "usage.jsonl", url, 0, budget, validate_truth)
            elif name in by_name:
                station = by_name[name]
                if chunk_days and not dest.exists():
                    fetch_chunks(cache, station, chunk_days, budget)
                else:
                    download(dest, cache / "usage.jsonl", url, reserve, budget,
                             lambda data: validate_model(data, station, START, PAD_END))


def read_obs(cache, station):
    if station.id.startswith("US"):
        rows = [x for x in json.loads((cache / "truth_us.json").read_text()) if x["STATION"] == station.id]
        def value(row, key):
            flags = row.get(key+"_ATTRIBUTES", "").split(",")
            if len(flags) < 3 or flags[1].strip() or flags[2].strip() not in {"A", "W", "1", "D", "d", "X"}:
                return None
            if len(flags) > 3 and flags[3].strip() not in {"", "0000", "2400"}:
                return None  # A different observation hour does not match this station day.
            return row.get(key)
        records = [(r["DATE"][:10], value(r, "TMAX"), value(r, "TMIN")) for r in rows]
    else:
        obj = json.loads((cache / f"truth_{station.id}.json").read_text())
        if any(x.get("rel") == "next" for x in obj.get("links", [])):
            raise ValueError("Incomplete Canadian station response")
        rows = [f["properties"] for f in obj["features"]]
        if any(str(r["CLIMATE_IDENTIFIER"]) != station.id for r in rows):
            raise ValueError("Incorrect station")
        def value(row, key):
            return row.get(key) if not (row.get(key+"_FLAG") or "").strip() else None
        records = [(r["LOCAL_DATE"][:10], value(r,"MAX_TEMPERATURE"), value(r,"MIN_TEMPERATURE")) for r in rows]
    if not records:
        raise ValueError(f"No truth records for {station.id}")
    df = pd.DataFrame(records, columns=["date","tmax","tmin"]).set_index("date").apply(pd.to_numeric, errors="coerce")
    df.index = pd.Index(pd.to_datetime(df.index).date)
    if not df.index.is_unique:
        raise ValueError("Duplicate station date")
    return df


def read_forecasts(cache, station):
    obj = json.loads((cache / f"models_{station.id}.json").read_text())
    validate_model(obj, station, START, PAD_END)
    hourly = obj["hourly"]
    outputs = {}
    for lead in LEADS:
        high, low = {}, {}
        for model in MODELS:
            key = f"temperature_2m_previous_day{lead}_{model}"
            values = hourly[key]
            frame = daily.hourly_to_daily(hourly["time"], values, offset_h=-station.start_utc)
            high[model], low[model] = frame.tmax, frame.tmin
        outputs[lead,"tmax"] = pd.DataFrame(high)
        outputs[lead,"tmin"] = pd.DataFrame(low)
    return outputs


def train(forecast, obs, lead):
    # Continuous calendar index is essential because shift and rolling count rows.
    error = forecast.sub(obs, axis=0)
    bias = consensus._trailing(error, lead, consensus.BIAS_DAYS, 10)
    mse = consensus._trailing((error-bias).pow(2), lead, consensus.WEIGHT_DAYS, 20)
    return bias, mse


def donor_at_issue(stats, donor, target):
    # Yesterday's donor observations can end a few hours after the target's
    # first hour minus this lead. Use the last complete donor climate day.
    if donor.start_utc > target.start_utc:
        return tuple(frame.shift(1) for frame in stats)
    return stats


def absolute_errors(forecast, truth, own, donor, first=EVAL_START):
    own_bias, own_mse = own
    bias, mse = donor
    present = (forecast.notna() & bias.notna() & own_bias.notna() & mse.gt(0) & own_mse.gt(0)
               & np.isfinite(mse) & np.isfinite(own_mse))
    mask = present.sum(axis=1).ge(3) & truth.notna() & (forecast.index >= first)
    if not mask.any():
        return pd.DataFrame()
    f = forecast[mask].where(present)
    w = consensus.apply_guardrails((1/mse.loc[f.index]).where(f.notna()))
    local_w = consensus.apply_guardrails((1/own_mse.loc[f.index]).where(f.notna()))
    estimates = {
        "transfer": ((f-bias.loc[f.index])*w).sum(axis=1),
        "own": ((f-own_bias.loc[f.index])*local_w).sum(axis=1),
        "equal": f.mean(axis=1),
        "transfer_weights_only": (f*w).sum(axis=1),
        "transfer_bias_only": (f-bias.loc[f.index]).mean(axis=1),
    }
    return pd.DataFrame(estimates).sub(truth.loc[f.index], axis=0).abs()


def compare(forecast, truth, own, donor, first=EVAL_START):
    errors = absolute_errors(forecast, truth, own, donor, first)
    if errors.empty:
        return {"days": 0}
    summary = {"days": len(errors), "first": str(errors.index.min()), "last": str(errors.index.max())}
    for name, miss in errors.mean().items():
        summary[f"{name}_mae_c"], summary[f"{name}_mae_f"] = miss, miss*1.8
    return summary


def score(cache, stations=STATIONS):
    dates = pd.Index(pd.date_range(START, END, freq="D").date)
    obs = {s.id: read_obs(cache, s).reindex(dates) for s in stations}
    models = {s.id: read_forecasts(cache, s) for s in stations}
    rows = []
    for lead in LEADS:
        for variable in ("tmax", "tmin"):
            frames = {s.id: models[s.id][lead, variable].reindex(dates) for s in stations}
            stats = {s.id: train(frames[s.id], obs[s.id][variable], lead) for s in stations}
            for b in stations:
                for a in stations:
                    if a == b:
                        continue
                    d = distance(a,b)
                    h = abs(a.height-b.height)
                    donor = donor_at_issue(stats[a.id], a, b)
                    result = compare(frames[b.id], obs[b.id][variable], stats[b.id], donor)
                    rows.append(dict(donor=a.id, target=b.id, donor_terrain=a.terrain, target_terrain=b.terrain,
                                     distance_km=round(d,1), elevation_difference_m=round(h,1),
                                     lead=lead, variable=variable, **result))
    return pd.DataFrame(rows)


def summarize(rows, by, pool_leads=False):
    """Weight MAE by paired days; keep sites and directions visible in each bin."""
    positive = rows.loc[rows.days.gt(0)].copy()
    if positive.empty:
        raise ValueError("No paired days in the supplied scores")
    if by == "distance":
        positive["band"] = pd.cut(positive.distance_km, [0, 25, 100, 500, np.inf],
                                  labels=["0-25", "25-100", "100-500", "500+"], right=False)
    elif by == "elevation":
        positive["band"] = pd.cut(positive.elevation_difference_m, [0, 100, 500, np.inf],
                                  labels=["0-100", "100-500", "500+"], right=False)
    elif by == "pair":
        positive["band"] = positive.donor.astype(str) + " to " + positive.target.astype(str)
    else:
        positive["band"] = "all"
    if pool_leads:
        positive["lead"] = "1-7"

    result = []
    for (band, lead, variable), group in positive.groupby(["band", "lead", "variable"], observed=True):
        weights = group.days
        entry = dict(band=band, lead=lead, variable=variable,
                     directed_pairs=len(group[["donor", "target"]].drop_duplicates()),
                     targets=group.target.nunique(), pair_leads=len(group), pair_days=int(weights.sum()),
                     wins_vs_equal=int(group.transfer_mae_c.lt(group.equal_mae_c).sum()),
                     wins_vs_own=int(group.transfer_mae_c.lt(group.own_mae_c).sum()))

        for name in ("transfer", "own", "equal", "transfer_weights_only", "transfer_bias_only"):
            entry[name] = float(np.average(group[f"{name}_mae_c"], weights=weights))
        result.append(entry)
    return pd.DataFrame(result)


def block_indices(length, block_days, repeats=10000, seed=29):
    """Resample consecutive days, wrapping the series to give each date equal weight."""
    if not 1 <= block_days <= length:
        raise ValueError("Block size exceeds available dates or is not positive")
    blocks = math.ceil(length / block_days)
    starts = np.random.default_rng(seed).integers(length, size=(repeats, blocks, 1))
    return ((starts + np.arange(block_days)) % length).reshape(repeats, -1)[:, :length]


def pair_intervals(cache, stations, block_days):
    """Conditional paired uncertainty with all seven leads kept together for each date."""
    a, b = stations
    dates = pd.Index(pd.date_range(START, END, freq="D").date)
    scored_dates = pd.Index(pd.date_range(EVAL_START, END, freq="D").date)
    truth = {s.id: read_obs(cache, s).reindex(dates) for s in stations}
    forecasts = {s.id: read_forecasts(cache, s) for s in stations}
    samples = block_indices(len(scored_dates), block_days)
    rows = []
    for donor, target in ((a, b), (b, a)):
        for variable in ("tmax", "tmin"):
            daily_deltas = []
            for lead in LEADS:
                target_forecast = forecasts[target.id][lead, variable].reindex(dates)
                donor_forecast = forecasts[donor.id][lead, variable].reindex(dates)
                own = train(target_forecast, truth[target.id][variable], lead)
                transferred = train(donor_forecast, truth[donor.id][variable], lead)
                errors = absolute_errors(target_forecast, truth[target.id][variable], own,
                                         donor_at_issue(transferred, donor, target))
                if not errors.index.equals(scored_dates):
                    raise ValueError("Block comparison needs complete shared dates at every lead")
                daily_deltas.append(pd.DataFrame({baseline: errors.transfer - errors[baseline]
                                                  for baseline in ("equal", "own")}))
            day_means = sum(daily_deltas) / len(LEADS)
            for baseline, delta in day_means.items():
                boot = delta.to_numpy()[samples].mean(axis=1)
                low, high = np.quantile(boot, [.025, .975])
                rows.append(dict(donor=donor.id, target=target.id, variable=variable, baseline=baseline,
                                 days=len(delta), block_days=block_days, mean_delta_c=delta.mean(),
                                 lower_95_c=low, upper_95_c=high))
    return pd.DataFrame(rows)


def input_hashes(cache, stations=STATIONS):
    """Hash scientific inputs independently of API generation times and formatting."""
    rows = []
    for station in stations:
        forecast = json.loads((cache / f"models_{station.id}.json").read_text())
        used_fields = {key: forecast[key] for key in
                       ("hourly", "hourly_units", "latitude", "longitude", "elevation", "utc_offset_seconds")}
        model_bytes = json.dumps(used_fields, sort_keys=True, separators=(",", ":")).encode()
        truth_bytes = read_obs(cache, station).sort_index().to_csv(float_format="%.1f").encode()
        rows.append({"station": station.id, "forecast_sha256": hashlib.sha256(model_bytes).hexdigest(),
                     "daily_truth_sha256": hashlib.sha256(truth_bytes).hexdigest()})
    return pd.DataFrame(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["plan","fetch","score","summary","inventory","hashes","intervals"])
    p.add_argument("--cache", type=Path, default=CACHE)
    p.add_argument("--budget", type=int, default=490)
    p.add_argument("--block-days", type=int, default=7, help="Target dates per bootstrap block for intervals")
    p.add_argument("--chunk-days", type=int, help="Fetch missing forecasts in cached date chunks instead of one call")

    p.add_argument("--pairs", type=Path, help="Paired CSV previously written by score")
    p.add_argument("--by", choices=["all", "distance", "elevation", "pair"], default="all")
    p.add_argument("--pool-leads", action="store_true", help="Pool paired errors across leads 1 to 7")
    p.add_argument("--station", dest="station_ids", choices=[s.id for s in STATIONS], action="append",
                   help="Limit forecast downloads, comparisons or input hashes to these station ids (repeatable)")
    args = p.parse_args()
    stations = [s for s in STATIONS if not args.station_ids or s.id in args.station_ids]
    if args.station_ids and args.action not in {"score", "fetch", "hashes", "intervals"}:
        p.error("--station is supported by fetch, score, hashes and intervals")
    if args.action == "intervals" and len(stations) != 2:
        p.error("intervals needs exactly two distinct --station IDs")
    if args.action == "score" and len(stations) < 2:
        p.error("score needs at least two stations")
    if args.chunk_days is not None and (args.action != "fetch" or args.chunk_days < 1):
        p.error("--chunk-days requires fetch and must be positive")

    if args.action == "summary":
        if args.pairs is None:
            p.error("summary needs --pairs")
        rows = pd.read_csv(args.pairs, dtype={"target": str, "donor": str})
        print(summarize(rows, args.by, args.pool_leads).to_csv(index=False), end="")
        return

    if args.action == "intervals":
        print(pair_intervals(args.cache, stations, args.block_days).to_csv(index=False), end="")
    elif args.action == "hashes":
        print(input_hashes(args.cache, stations).to_csv(index=False), end="")
    elif args.action == "plan":
        for name,url,units in requests():
            print(name, units, url)
    elif args.action == "fetch":
        fetch(args.cache, args.budget, stations, args.chunk_days)
    elif args.action == "inventory":
        found = [name for name,_,_ in requests() if (args.cache/name).is_file()]
        print("Present", len(found), "of", len(list(requests())), "planned public data files.")
        print("Pilot stations", len(STATIONS), "models", len(MODELS), "directed pairs", len(STATIONS)*(len(STATIONS)-1))
        print("Planned weighted forecast units including rounding", sum(x[2] for x in requests()))
        print("Station pairs range km", min(distance(a,b) for a in STATIONS for b in STATIONS if a!=b),
              "to", max(distance(a,b) for a in STATIONS for b in STATIONS))
    else:
        print(score(args.cache, stations).to_csv(index=False), end="")


if __name__ == "__main__":
    main()
