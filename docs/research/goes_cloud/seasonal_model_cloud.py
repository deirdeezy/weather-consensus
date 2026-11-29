"""Replay prior-day 00 UTC model runs against seasonal GOES and station observations."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import itertools
import json
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from goes_cloud import ROOT, PLACES, season
from score_goes_cloud import finite, read_points
from wxc import hourly, nowcast, openmeteo

MODELS = ("ecmwf_ifs", "gfs_seamless", "gem_seamless")
VARIABLES = ("cloud_cover", "precipitation", "snowfall", "weather_code")
ECCC = "https://api.weather.gc.ca/collections/climate-hourly/items"


def dates():
    winter = [dt.date(2025, 12, 18), dt.date(2026, 1, 18), dt.date(2026, 2, 18)]
    other = [dt.date(2026, month, day) for month in range(4, 12)
             for day in ((4, 11, 18, 25) if month in (6, 7, 8) else (18,))]
    return winter + other


def plan():
    points = {p["id"]: p for p in json.loads((ROOT / "config/places.json").read_text())["places"]}
    ids = json.loads((ROOT / "config/sources.json").read_text())["docs_ids"]
    for day in dates():
        run = (day - dt.timedelta(days=1)).isoformat() + "T00:00"
        for site in PLACES:
            p = points[site]
            for m in (MODELS if day >= dt.date(2026, 4, 2) else MODELS[:1]):
                url = openmeteo.single_run_url(p["lat"], p["lon"], p["elevation_m"],
                                                ids.get(m, m), run, forecast_days=2, variables=VARIABLES)
                yield day, site, m, url


def station_url(day):
    keys = ("UTC_DATE", "CLIMATE_IDENTIFIER", "TEMP", "TEMP_FLAG", "DEW_POINT_TEMP",
            "DEW_POINT_TEMP_FLAG", "PRECIP_AMOUNT", "PRECIP_AMOUNT_FLAG")
    previous = day - dt.timedelta(days=1)
    params = {"f": "json", "CLIMATE_IDENTIFIER": "1064324", "limit": 100, "properties": ",".join(keys),
              "datetime": f"{previous}T00:00:00Z/{day}T23:59:59Z"}
    return ECCC + "?" + urllib.parse.urlencode(params)


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj, separators=(",", ":")))
    temp.replace(path)


def file_for(cache, day, site, model):
    return cache / day.isoformat() / f"{site}-{model}.json"


def get(url):
    with urllib.request.urlopen(url, timeout=35) as handle:
        return json.load(handle), handle.headers.get("X-RateLimit-Cost")


def stations(cache):
    for day in dates():
        path = file_for(cache, day, "kitimat", "station")
        if path.exists() and json.loads(path.read_bytes()).get("requested_utc_day") == str(day):
            continue
        result, _ = get(station_url(day))
        if len(result["features"]) < result.get("numberMatched", 0):
            raise ValueError("Incomplete station response")
        if any(str(f["properties"]["CLIMATE_IDENTIFIER"]) != "1064324" for f in result["features"]):
            raise ValueError("Unexpected station")
        # The ECCC collection's datetime filter may select local standard dates.
        # Read both local days, then match the explicit UTC_DATE field.
        features = [f for f in result["features"] if f["properties"]["UTC_DATE"][:10] == str(day)]
        save(path, {"type": "FeatureCollection", "requested_utc_day": str(day), "features": features})


def fetch_forecast(cache, task):
    day, site, model, url = task
    path = file_for(cache, day, site, model)
    try:
        result, cost = get(url)
    except urllib.error.HTTPError as exc:
        reason = exc.read()[:1500].decode(errors="replace")
        save(path.with_suffix(".error"), {"status": exc.code, "reason": reason, "url": url})
        print(day, site, model, exc.code, reason, flush=True)
        if exc.code != 400:
            raise
        return exc.headers.get("X-RateLimit-Cost")
    validate_hours(result, day)
    save(path, {"url": url, "cost": cost, "hourly": result["hourly"], "hourly_units": result["hourly_units"]})
    print(day, site, model, cost, flush=True)
    return cost


def forecasts(cache, budget, workers=1):
    cache.mkdir(parents=True, exist_ok=True)
    log = cache / "attempts.jsonl"
    rows = [json.loads(s) for s in log.read_text().splitlines()] if log.exists() else []
    reserved = sum(r["units"] for r in rows)
    missing = (task for task in plan() if not file_for(cache, *task[:3]).exists())
    # One owner writes the budget ledger. Reserve the entire batch before
    # starting either request, including interrupted and rejected attempts.
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for batch in itertools.batched(missing, workers):
            if reserved + len(batch) > budget:
                raise SystemExit("Open-Meteo allocation reached")
            with log.open("a") as stream:
                for day, site, model, _ in batch:
                    stream.write(json.dumps(dict(day=str(day), site=site, model=model, units=1,
                                                 attempted=dt.datetime.now(dt.UTC).isoformat())) + "\n")
            reserved += len(batch)
            jobs = [pool.submit(fetch_forecast, cache, task) for task in batch]
            for job in jobs:
                cost = job.result()
                if cost is not None and float(cost) > 1:
                    extra = float(cost) - 1
                    with log.open("a") as stream:
                        stream.write(json.dumps(dict(units=extra, adjustment=True)) + "\n")
                    reserved += extra
            time.sleep(2)


def observed(props, cloud):
    if not props:
        return None
    mm = props.get("PRECIP_AMOUNT")
    if not finite(mm) or mm < 0 or props.get("PRECIP_AMOUNT_FLAG") not in (None, "", "T"):
        return None
    if mm < nowcast.WET_MM:
        return nowcast.sky_class(cloud)
    t, dew = props.get("TEMP"), props.get("DEW_POINT_TEMP")
    if (not finite(t) or not finite(dew) or dew > t
            or any(props.get(k) not in (None, "") for k in ("TEMP_FLAG", "DEW_POINT_TEMP_FLAG"))):
        return None
    # A wet bulb lies between dew point and air temperature. Classify only
    # when the full interval is inside one specified wet-bulb phase band.
    if dew >= 2:
        return "rain"
    if t <= 0.5:
        return "snow"
    if dew > 0.5 and t < 2:
        return "mixed"
    return None


def model_condition(records):
    wet = [r for r in records if r["precipitation"] >= nowcast.WET_MM]
    shares = [nowcast.snow_share(r["precipitation"], r["snowfall"]) for r in wet
              if finite(r["snowfall"]) and r["snowfall"] >= 0]
    return hourly.condition_of(len(wet) / len(records), statistics.median(shares) if shares else None,
                               None, statistics.median(r["cloud_cover"] for r in records))


def weather_class(code):
    if code in (0, 1, 2, 3):
        return ("clear", "clear", "partly", "cloudy")[int(code)]
    if code in (51, 53, 55, 61, 63, 65, 80, 81, 82):
        return "rain"
    if code in (71, 73, 75, 77, 85, 86):
        return "snow"
    return None


def validate_hours(result, day):
    units = {"time": "iso8601", "cloud_cover": "%", "precipitation": "mm",
             "snowfall": "cm", "weather_code": "wmo code"}
    if any(result["hourly_units"].get(k) != v for k, v in units.items()):
        raise ValueError("Unexpected units for the fixed-vintage replay")
    issued = dt.datetime.combine(day - dt.timedelta(days=1), dt.time())
    axis = [(issued + dt.timedelta(hours=i)).isoformat(timespec="minutes") for i in range(48)]
    h = result["hourly"]
    if h["time"] != axis or any(len(h.get(v, [])) != len(axis) for v in VARIABLES):
        raise ValueError("Incomplete or shifted issue-time series")
    return h


def read_forecast(path, day, expected_url):
    if not path.exists():
        return {}
    record = json.loads(path.read_bytes())
    expected = urllib.parse.urlsplit(expected_url)
    actual = urllib.parse.urlsplit(record["url"])
    if (actual[:3] != expected[:3] or urllib.parse.parse_qs(actual.query) != urllib.parse.parse_qs(expected.query)):
        raise ValueError("Cached forecast has different point, model, run, variables or archive endpoint")
    h = validate_hours(record, day)
    return {dt.datetime.fromisoformat(t).replace(tzinfo=dt.UTC): {v: h[v][i] for v in VARIABLES}
            for i, t in enumerate(h["time"])}


def score(cache, goes, rounded_full=False):
    points, _ = read_points(goes, planned_only=True, rounded_full=rounded_full)
    results = defaultdict(list)
    urls = {(day, site, m): url for day, site, m, url in plan()}
    for day in dates():
        station_path = file_for(cache, day, "kitimat", "station")
        rows = json.loads(station_path.read_bytes())["features"] if station_path.exists() else []
        station = {}
        for feature in rows:
            props = feature["properties"]
            stamp = dt.datetime.fromisoformat(props["UTC_DATE"])
            # ECCC names this field UTC_DATE and may omit the zone designator.
            valid = stamp.replace(tzinfo=dt.UTC) if stamp.tzinfo is None else stamp.astimezone(dt.UTC)
            if valid in station:
                raise ValueError("Duplicate station hour")
            station[valid] = props
        for site in PLACES:
            expected = MODELS if day >= dt.date(2026, 4, 2) else MODELS[:1]
            forecast = {m: read_forecast(file_for(cache, day, site, m), day, urls[day, site, m])
                        for m in expected}
            cohorts = {"ifs": MODELS[:1]}
            if day >= dt.date(2026, 4, 2):
                cohorts["matched"] = MODELS
            for hour in range(0, 24, 3):
                valid = dt.datetime.combine(day, dt.time(hour), dt.UTC)
                truth = points.get(valid, {}).get(site)
                for cohort, members in cohorts.items():
                    all_fc = [forecast[m].get(valid) for m in members]
                    if any(not f or not finite(f["cloud_cover"]) or not 0 <= f["cloud_cover"] <= 100 for f in all_fc):
                        continue
                    blends = {m: [f] for m, f in zip(members, all_fc)}
                    if len(members) > 1:
                        blends["median"] = all_fc
                    for m, predictions in blends.items():
                        key = site, season(valid), cohort, m
                        fc = statistics.median(f["cloud_cover"] for f in predictions)
                        if finite(truth):
                            label = nowcast.sky_class(truth)
                            results[*key, "sky"].append((day, abs(fc-truth), nowcast.sky_class(fc) == label, label, False))
                        if site != "kitimat" or any(not finite(f["precipitation"]) or f["precipitation"] < 0
                                                    for f in predictions):
                            continue
                        label = observed(station.get(valid), truth)
                        pred = model_condition(predictions)
                        if label is None or pred is None:
                            continue
                        results[*key, "condition"].append((day, 0, pred == label, label, not finite(truth)))
                        votes = Counter(weather_class(f["weather_code"]) for f in predictions)
                        ranks = votes.most_common()
                        if None not in votes and (len(ranks) == 1 or ranks[0][1] > ranks[1][1]):
                            for how, value in (("derived_pair", pred), ("code_pair", ranks[0][0])):
                                results[*key, how].append((day, 0, value == label, label, not finite(truth)))
    if not results:
        raise SystemExit("No matched cases")
    out = []
    for (site, s, cohort, m, metric), rows in sorted(results.items()):
        out.append(dict(site=site, season=s, cohort=cohort, model=m, metric=metric, n=len(rows),
                        dates=len({r[0] for r in rows}), mae_pp=statistics.mean(r[1] for r in rows)
                        if metric == "sky" else None, correct=sum(r[2] for r in rows),
                        obs=dict(Counter(r[3] for r in rows)),
                        station_only_wet=sum(r[4] for r in rows),
                        correct_by_class=dict(Counter(r[3] for r in rows if r[2]))))
    return out


def inventory(cache):
    """Validate all successful responses and fingerprint the data used by the replay."""
    header_units = 0
    with_header = completed = 0
    missing = []
    nulls = Counter()
    fingerprints = hashlib.sha256()
    for day, site, model, url in plan():
        path = file_for(cache, day, site, model)
        if not path.is_file():
            missing.append([str(day), site, model])
            continue
        record = json.loads(path.read_bytes())
        views = read_forecast(path, day, url)
        completed += 1
        if record.get("cost") is not None:
            header_units += float(record["cost"])
            with_header += 1
        for hour in range(0, 24, 3):
            valid = dt.datetime.combine(day, dt.time(hour), dt.UTC)
            values = views[valid]
            nulls.update(v for v in VARIABLES if not finite(values[v]))
            fingerprints.update(json.dumps([str(valid), site, model, values], sort_keys=True).encode())
    station_rows = 0
    station_days = 0
    for day in dates():
        path = file_for(cache, day, "kitimat", "station")
        if path.is_file():
            obs = json.loads(path.read_bytes())
            if obs.get("requested_utc_day") != str(day):
                raise ValueError("Station file predates the UTC selection")
            records = sorted((f["properties"] for f in obs["features"]), key=lambda r: r["UTC_DATE"])
            timestamps = [r["UTC_DATE"] for r in records]
            if any(t[:10] != str(day) for t in timestamps) or len(timestamps) != len(set(timestamps)):
                raise ValueError("Duplicate or wrong-date station hours")
            station_days += 1
            station_rows += len(records)
            for r in records:
                fingerprints.update(json.dumps(r, sort_keys=True).encode())
    ledger = cache / "attempts.jsonl"
    attempts = [json.loads(s) for s in ledger.read_text().splitlines()] if ledger.exists() else []
    return dict(valid_dates=len(dates()), model_files=completed, missing=missing,
                station_days=station_days, station_hours=station_rows,
                missing_values_at_sampled_times=dict(nulls), sample_sha256=fingerprints.hexdigest(),
                successful_with_rate_header=with_header, confirmed_success_units=header_units,
                local_reserved_units=sum(r["units"] for r in attempts))


def report_tables(cache, goes):
    """Print the three report tables from the same eligible rows as the JSON output."""
    strict, sensitivity = (score(cache, goes, flag) for flag in (False, True))
    def index(rows):
        return {(r["site"], r["season"], r["cohort"], r["model"], r["metric"]): r for r in rows}
    strict_idx, sens_idx = index(strict), index(sensitivity)
    seasons = ("DJF", "MAM", "JJA", "SON")
    labels = {"ecmwf_ifs": "IFS", "gfs_seamless": "GFS", "gem_seamless": "GEM", "median": "Three-model median"}
    def fraction(r, cloudy_baseline=False):
        if not r:
            return "—"
        hits = r["obs"].get("cloudy", 0) if cloudy_baseline else r["correct"]
        return f"{hits}/{r['n']}"
    print("| Site | Season | Source | Dates | Strict correct | Always cloudy | Cloud error (points) | Sensitivity correct | Sensitivity always cloudy |")
    print("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for site in PLACES:
        for s in seasons:
            cohort, m = ("ifs", "ecmwf_ifs") if s == "DJF" else ("matched", "median")
            key = site, s, cohort, m, "sky"
            r = strict_idx.get(key, {})
            sens = sens_idx.get(key)
            mae = f"{r['mae_pp']:.1f}" if r else "—"
            print(f"| {site.title()} | {s} | {labels[m]} | {r.get('dates', 0)} | {fraction(r)} | "
                  f"{fraction(r, True)} | {mae} | {fraction(sens)} | {fraction(sens, True)} |")
    print("\n| Site | Source | Matched hours | Mean cloud error (points) | Correct sky classes |")
    print("| --- | --- | ---: | ---: | ---: |")
    for site in PLACES:
        for m in (*MODELS, "median"):
            selected = [r for r in strict if r["site"] == site and r["cohort"] == "matched"
                        and r["model"] == m and r["metric"] == "sky"]
            n = sum(r["n"] for r in selected)
            mae = f"{sum(r['mae_pp'] * r['n'] for r in selected) / n:.1f}" if n else "n/a"
            correct = sum(r["correct"] for r in selected)
            print(f"| {site.title()} | {labels[m]} | {n} | {mae} | {correct}/{n} |")
    print("\n| Kitimat season | Source | Derived correct | Station-only wet cases | Derived, paired | WMO code, paired | Observed classes |")
    print("| --- | --- | ---: | ---: | ---: | ---: | --- |")
    for s in seasons:
        cohort, m = ("ifs", "ecmwf_ifs") if s == "DJF" else ("matched", "median")
        k = "kitimat", s, cohort, m
        r = strict_idx.get((*k, "condition"), {})
        observations = ", ".join(f"{k} {v}" for k, v in sorted(r.get("obs", {}).items())) or "none"
        print(f"| {s} | {labels[m]} | {fraction(r)} | {r.get('station_only_wet', 0)} | "
              f"{fraction(strict_idx.get((*k, 'derived_pair')))} | {fraction(strict_idx.get((*k, 'code_pair')))} | {observations} |")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("plan", "forecasts", "stations", "score", "inventory", "tables"))
    p.add_argument("--cache", type=Path, default=ROOT / "data/cache/model_cloud")
    p.add_argument("--goes", type=Path, default=ROOT / "docs/research/goes_cloud/goes-cloud-points.jsonl.gz")
    p.add_argument("--rounded-full", action="store_true", help="sensitivity: count one raw step above 100% as 100%")
    p.add_argument("--budget", type=int, default=398)
    p.add_argument("--workers", type=int, choices=(1, 2), default=1)
    args = p.parse_args()
    if args.action == "plan":
        work = list(plan())
        print(len(work), "requests over", len(dates()), "dates; forecast leads 24 to 45 hours")
        for day, site, m, url in work:
            print(day, site, m, url)
    elif args.action == "tables":
        report_tables(args.cache, args.goes)
    elif args.action == "inventory":
        print(json.dumps(inventory(args.cache), indent=2))
    elif args.action == "stations":
        stations(args.cache)
    elif args.action == "forecasts":
        forecasts(args.cache, args.budget, args.workers)
    else:
        print(json.dumps(score(args.cache, args.goes, args.rounded_full), indent=2))


if __name__ == "__main__":
    main()
