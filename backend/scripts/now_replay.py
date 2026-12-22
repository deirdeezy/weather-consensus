"""Read-only audit of saved now calls. All times UTC, amounts in mm."""
import argparse
import json
import os
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from wxc import nowcast, obs, swob_archive, swob_minutes

MINUTE_WINDOW_MIN = 10
MINUTE_MIN_COVERAGE = 8


def end_hour(issue):
    start = datetime.fromisoformat(issue).replace(minute=0, second=0)
    return (start + timedelta(hours=1)).strftime("%Y-%m-%dT%H:00:00Z")


def amount(props, sensor):
    name = sensor + "_amt_pst1hr"
    if props.get(name + "-data_flag-value") not in (None, 1):
        return None
    value = obs._num(props, name)
    return value if value is not None and value >= 0 else None


def score(falling, mm):
    if falling is None or mm is None:
        return "unknown"
    if 0 < mm < 0.2:
        return "trace"
    if falling == (mm >= 0.2):
        return "agree"
    return "false" if falling else "miss"


def model(strip):
    # Reuse the production vote, including how it handles ties and nulls.
    sources = {}
    for name, values in strip.get("by_source", {}).items():
        sources[name] = {field: {} if v is None else {"h": v}
                         for field, v in zip(("temp", "precip", "snowfall", "cloud"), values)}
    return nowcast.forecast_hour(sources, "h")


def rerun(gauge, bucket, wb, air, *, origin="minute", values=None, cloud=None):
    """Equivalent inputs for falling only. Minute order and flags were lost."""
    t = datetime(2000, 1, 1, tzinfo=UTC)
    minutes = [{"date_tm-value": (t - timedelta(minutes=i)).isoformat(),
                "rnfl_amt_pst1mt": None if bucket is None else (bucket if i == 0 else 0),
                "rnfl_amt_pst1mt-qa": 100} for i in range(10)]
    minutes[0].update({"pcpn_amt_pst10mts": gauge, "pcpn_amt_pst10mts-data_flag-value": 1,
                       "air_temp": air, "air_temp-qa": 100})
    wet = {"wetblb_temp": wb, "wetblb_temp-data_flag-value": 1}
    if origin == "minute":
        minutes[0].update(wet)
    pn = obs.precip_now(minutes, wet if origin == "hourly" else None, int(t.timestamp()))
    return nowcast.condition({"precip_now": pn}, {"cloud": cloud}, station_values=values or {})[0]


def fallback(fc):
    return nowcast.condition({}, fc)[0]["falling"]


def pulls(folder):
    """Index deterministic runs by fetch time, retaining only precipitation."""
    runs = defaultdict(list)
    valid = set()
    for day in sorted(folder.glob("????-??-??")):
        for path in nowcast.pull_paths(day, "*Z_*.json"):
            rec = nowcast.read_pull(path)
            if rec.get("kind") != "deterministic":
                continue
            precip = nowcast._series(nowcast._hourly(rec), "precipitation")
            runs[rec["source"]].append((rec["fetched_at"], precip))
            valid.update(precip)
    for series in runs.values():
        series.sort(key=lambda item: item[0])
    return runs, valid


def prior_vote(runs, issue, strips, nearest):
    """Recover the preceding hour only if every participating run matches
    the logged precipitation strip. Never substitute a later fetch."""
    if not strips or not nearest:
        return None
    by_source = {}
    for name in next(iter(strips.values()))["by_source"]:
        series = runs.get(name, [])
        i = bisect_right(series, issue, key=lambda item: item[0])
        if not i:
            return None
        precip = series[i - 1][1]
        for valid, strip in strips.items():
            if precip.get(valid[:16]) != strip["by_source"][name][1]:
                return None
        by_source[name] = [None, precip.get(nearest[:16]), None, None]
    return model({"by_source": by_source})["wet"]


def _station_data(folder, since):
    fields = swob_archive.load_fields(folder.parent, folder.name)
    hours, props_by_hour = {}, {}
    for path in sorted((folder / "swob").glob("hourly-*.jsonl")):
        if since and path.stem[-7:] < since[:7]:
            continue
        for valid, record in swob_archive.read_month(path).items():
            props, _ = swob_archive.expand(record, fields)
            hours[valid] = amount(props, "pcpn"), amount(props, "rnfl")
            props_by_hour[valid] = props
    return hours, props_by_hour


def station(folder, since):
    return _station_data(folder, since)[0]


def minute_records(folder, since):
    since_dt = (datetime.fromisoformat(since).astimezone(UTC) - timedelta(hours=2)) if since else None
    return swob_minutes.load_minutes(folder.parent, folder.name, since=since_dt)


def minute_truth(minutes, issue):
    """Exact precipitation timing truth around `issue` from archived minute records.

    Checks the 11 minute timestamps `[t0, t0 + 10 min]` whose 10-minute rolling
    intervals sweep `(t0 - 10 min, t0 + 10 min]` across `issue`. Requires at
    least MINUTE_MIN_COVERAGE valid readings so gaps fall back to hourly truth.
    """
    if not minutes:
        return None, None
    t0 = datetime.fromisoformat(issue).astimezone(UTC).replace(second=0, microsecond=0)
    gauge_vals, bucket_windows = [], []
    for k in range(MINUTE_WINDOW_MIN + 1):
        u = t0 + timedelta(minutes=k)
        rec = minutes.get(u.strftime("%Y-%m-%dT%H:%M:%SZ"))
        if rec is not None:
            g = obs._flagged(rec, "pcpn_amt_pst10mts")
            if g is not None and g >= 0:
                gauge_vals.append(g)
        tips = []
        for j in range(MINUTE_WINDOW_MIN):
            m_rec = minutes.get((u - timedelta(minutes=j)).strftime("%Y-%m-%dT%H:%M:%SZ"))
            if m_rec is not None:
                tip = obs._num_flagged(m_rec, "rnfl_amt_pst1mt")
                if tip is not None and tip >= 0:
                    tips.append(tip)
        if len(tips) >= MINUTE_MIN_COVERAGE:
            bucket_windows.append(round(sum(tips), 1))
    mm = round(max(gauge_vals), 1) if len(gauge_vals) >= MINUTE_MIN_COVERAGE else None
    rain = max(bucket_windows) if len(bucket_windows) >= MINUTE_MIN_COVERAGE else None
    return mm, rain


def rerun_minutes(minutes, issue, *, hourly=None, values=None, cloud=None):
    """Replay obs.precip_now and nowcast.condition directly on archived minutes."""
    if not minutes:
        return None
    issue_dt = datetime.fromisoformat(issue).astimezone(UTC)
    t_end = issue_dt.replace(second=0, microsecond=0)
    recs = []
    for k in range(obs.MINUTE_FRESH_MIN + 1):
        rec = minutes.get((t_end - timedelta(minutes=k)).strftime("%Y-%m-%dT%H:%M:%SZ"))
        if rec is not None:
            recs.append(swob_minutes.to_swob_props(rec))
    if not recs:
        return None
    pn = obs.precip_now(recs, hourly, int(issue_dt.timestamp()))
    if pn is None or (pn.get("gauge_10min_mm") is None and pn.get("rain_gauge_10min_mm") is None):
        return None
    return nowcast.condition({"precip_now": pn}, {"cloud": cloud}, station_values=values or {})[0]


def span(times):
    return f"{min(times)} to {max(times)} ({len(times)})" if times else "none"


def read(store, since=None, until=None):
    coverage, rows = [], []
    for path in sorted(store.glob("*/now_log.jsonl")):
        place = path.parent.name
        hours, hour_props = _station_data(path.parent, since)
        hour_keys = sorted(hour_props)
        minutes = minute_records(path.parent, since)
        calls, forecasts = [], set()
        runs, valid = pulls(path.parent) if not since else ({}, set())
        with path.open() as stream:
            for line in stream:
                if not line.strip():
                    continue
                entry = json.loads(line)
                issue = entry["issued_at"]
                end = end_hour(issue)
                if since and not since < end <= until:
                    continue
                strips = {s["valid"]: s for s in entry["strip"] if s.get("by_source")}
                forecasts.update(strips)
                now = entry.get("now") or {}
                cond = now.get("condition")
                if not cond:
                    continue
                calls.append(issue)
                pn = now.get("precip_now") or {}
                gauge, bucket = pn.get("gauge_10min_mm"), pn.get("rain_gauge_10min_mm")
                wb, air = pn.get("wet_bulb"), pn.get("air_temp")
                band = "?" if wb is None else ("<=0" if wb <= 0 else ">0")
                m_mm, m_rain = minute_truth(minutes, issue) if minutes else (None, None)
                if m_mm is not None:
                    mm, rain, truth_src = m_mm, m_rain, "minutes"
                else:
                    mm, rain = hours.get(end, (None, None))
                    truth_src = "hourly"
                fc = model(strips.get(end, {}))
                current = None
                mode = "missing"
                h_idx = bisect_right(hour_keys, issue) if hour_keys else 0
                latest_h = hour_props[hour_keys[h_idx - 1]] if h_idx else None
                replayed = (
                    rerun_minutes(
                        minutes, issue, hourly=latest_h,
                        values=now.get("station_values") or now,
                        cloud=cond.get("cloud_pct"),
                    )
                    if minutes else None
                )
                if replayed is not None:
                    mode = "minutes"
                    current = replayed["falling"]
                elif gauge is not None or bucket is not None:
                    mode = "totals"
                    current = rerun(gauge, bucket, wb, air, origin=pn.get("wet_bulb_from"),
                                    values=now.get("station_values") or now,
                                    cloud=cond.get("cloud_pct"))["falling"]
                elif cond.get("forecast_hour") == end and fc["wet"] is not None:
                    mode = "forecast"
                    current = fallback(fc)
                elif runs:
                    vote = prior_vote(runs, issue, strips, cond.get("forecast_hour"))
                    if vote is not None:
                        mode = "pull"
                        current = fallback({"wet": vote})
                falling = cond["falling"]
                rows.append(dict(place=place, issue=issue, end=end, band=band, wb=wb, air=air,
                                 gauge=gauge, bucket=bucket, mm=mm, rain=rain, truth=truth_src,
                                 cls=cond["class"], phase=cond["phase"], falling=falling,
                                 mode=mode, chance=fc["chance"], vote=fc["wet"], model_phase=fc["phase"], current=current,
                                 result=score(falling, mm)))
        coverage.append((place, span(calls), span(hours), span(forecasts), span(valid)))
    return coverage, sorted(rows, key=lambda r: (r["issue"], r["place"]))


def table(headers, records):
    print("| " + " | ".join(headers) + " |")
    print("|" + "---|" * len(headers))
    for record in records:
        print("| " + " | ".join(str(x) if x is not None else "?" for x in record) + " |")
    print()


def counts(rows):
    totals = Counter(r["result"] for r in rows)
    return [len(rows)] + [totals[k] for k in ("false", "miss", "agree", "trace", "unknown")]


def rescore(rows, call, sensor):
    return [dict(r, result=score(r[call], r[sensor])) for r in rows]


def examples(rows):
    for result, limit in (("false", 10), ("miss", 5)):
        candidates = [r for r in rows if r["result"] == result and r["current"] is not None
                      and r["rain"] is not None and (r["rain"] == 0 if result == "false"
                                                    else r["rain"] >= 0.2)]
        seen = set()
        for r in sorted(candidates, key=lambda r: (
                r["mode"] == "pull", r["mode"] not in ("minutes", "totals"), r["vote"] != (result == "miss"),
                r["chance"] if result == "false" and r["chance"] is not None else 101, -min(r["mm"], r["rain"]),
                -(r["gauge"] or 0), -(r["bucket"] or 0), r["issue"])):
            key = r["place"], r["end"]
            if key not in seen:
                yield r
                seen.add(key)
                if len(seen) == limit:
                    break


def report(coverage, rows):
    table(["Place", "Condition issues", "SWOB ends", "Strip valid hours", "Pull valid hours (UTC)"], coverage)
    groups = defaultdict(list)
    latest = {}
    for r in rows:
        groups[r["place"], r["issue"][:7], r["band"]].append(r)
        latest[r["place"], r["end"]] = r
    headers = ["Calls", "False", "Miss", "Agree", "Trace", "Unknown"]
    table(["Place", "Month", "WB"] + headers + ["Model wet", "Model dry", "Vote differs"],
          [(*key, *counts(g), sum(r["vote"] is True for r in g),
            sum(r["vote"] is False for r in g),
            sum(r["vote"] != r["falling"] for r in g if None not in (r["vote"], r["falling"])))
           for key, g in sorted(groups.items())])
    hourly = defaultdict(list)
    for r in latest.values():
        hourly[r["place"], r["issue"][:7], r["band"]].append(r)
    print("Last issue in each place and hour\n")
    table(["Place", "Month", "WB"] + headers,
          [(*key, *counts(g)) for key, g in sorted(hourly.items())])
    measured = [r for r in rows if r["mode"] in ("minutes", "totals")]
    forecasts = [r for r in rows if r["mode"] in ("forecast", "pull")]
    minute_scored = [r for r in rows if r.get("truth") == "minutes"]
    comparison = [
        ("All issues", *counts(rows)),
        ("Last issue per place and hour", *counts(latest.values())),
        ("Published with gauge totals", *counts(measured)),
        ("Reconstructed from totals", *counts(rescore(measured, "current", "mm"))),
        ("Published with matching forecast", *counts(forecasts)),
        ("Reconstructed from matching forecast", *counts(rescore(forecasts, "current", "mm"))),
        ("Model vote vs weighing gauge", *counts(rescore(rows, "vote", "mm"))),
        ("Published vs rain sensor", *counts(rescore(rows, "falling", "rain"))),
    ]
    if minute_scored:
        comparison.append(("Scored from minute archive", *counts(minute_scored)))
    table(["Comparison"] + headers, comparison)
    alarms = defaultdict(list)
    for r in rows:
        if r["result"] == "false":
            alarms[r["cls"], r["phase"]].append(r)
    table(["Published class", "Phase", "False", "Rain sensor zero", "Rain sensor positive"],
          [(cls, phase, len(g), sum(r["rain"] == 0 for r in g),
            sum((r["rain"] or 0) > 0 for r in g)) for (cls, phase), g in alarms.items()])
    scored = [r for r in rows if r["result"] in ("agree", "false", "miss")]
    wet = sum(r["falling"] for r in scored)
    false = sum(r["result"] == "false" for r in scored)
    if wet:
        print(f"False alarms among scorable falling calls: {false}/{wet} ({false/wet:.1%})\n")
    print("Replay inputs by place\n")
    table(["Place", "Minutes", "Totals", "Same strip", "Matched pulls", "Missing"],
          [(place, *(sum(r["place"] == place and r["mode"] == mode for r in rows)
                     for mode in ("minutes", "totals", "forecast", "pull", "missing")))
           for place in sorted({r["place"] for r in rows})])
    old = [(r["gauge"] or 0) >= 0.1 or (r["bucket"] or 0) >= 0.2 for r in measured]
    print("Pre-fix threshold mismatches with published falling:",
          sum(wet != r["falling"] for wet, r in zip(old, measured)))
    print("\nForecast replay mismatches:", sum(r["falling"] != r["current"] for r in forecasts))
    print("\nFalse alarms with zero on both gauges:", sum(r["result"] == "false" and r["rain"] == 0 for r in rows))
    print("\nFalse alarms removed:", sum(r["result"] == "false" and r["current"] is False for r in measured))
    print("\nFalse alarms removed with both sensors zero:",
          sum(r["result"] == "false" and r["rain"] == 0 and r["current"] is False for r in measured))
    print("\nNew misses:", sum(r["falling"] and r["current"] is False and r["result"] == "agree"
                                for r in measured))
    print("\nChanged falling calls\n")
    fields = "place issue cls phase falling current mm rain gauge bucket wb air vote chance".split()
    table(fields, [[r[k] for k in fields] for r in measured if r["current"] != r["falling"]])
    print("Selected fixtures\n")
    fields = ["result"] + fields
    table(fields, [[r[k] for k in fields] for r in examples(rows)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--last", choices=["24h"])
    parser.add_argument("--store", type=Path, default=os.getenv("DATA_DIR", "data/store"))
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    now = datetime.now(UTC)
    since = (now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ") if args.last else None
    coverage, rows = read(args.store, since, now.strftime("%Y-%m-%dT%H:%M:%SZ"))
    if args.details:
        for r in rows:
            print(json.dumps(r))
    elif args.last:
        for r in rows:
            if r["result"] in ("false", "miss"):
                print("{place} {issue} {result} class={cls} falling={falling} phase={phase} "
                      "end={end} gauge={mm}mm rain={rain}mm WB={wb}C models={vote} {model_phase} "
                      "truth={truth}".format(**r))
    else:
        report(coverage, rows)


if __name__ == "__main__":
    main()
