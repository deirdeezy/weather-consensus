"""Replay the Kitimat beta from archived issue states and independently score fixed runs.

No network calls. Pass a frozen copy of the data branch and its Git revision.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import eccc, hourly as hr, nowcast, obs, publish, swob_archive as sa  # noqa: E402

PLACE = "kitimat"
STATION = "1064324"
BLOCKS = [(1, 6), (7, 12), (13, 24), (25, 47), (48, 69), (72, 93)]


def read_json(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as stream:
        return json.load(stream)


def git_bytes(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def swob_truth(store):
    rows = []
    fields = sa.load_fields(store, PLACE)
    for path in sorted(sa.folder(store, PLACE).glob("hourly-*.jsonl")):
        for valid, record in sa.read_month(path).items():
            props, _ = sa.expand(record, fields)
            if str(props.get("clim_id-value")) != STATION or props.get("data_pvdr-value") != obs.ECCC_PROVIDER:
                raise ValueError("unexpected station or provider")
            pcp = obs._num(props, "pcpn_amt_pst1hr")
            if props.get("pcpn_amt_pst1hr-data_flag-value") not in (None, 1):
                pcp = None
            wind, _ = obs._wind(props, obs._num)
            rows.append({"valid": pd.Timestamp(valid), "obs": obs._num_flagged(props, "air_temp"),
                         "pcp": pcp, "obs_wind": wind, "obs_rh": obs._num(props, "rel_hum"),
                         "processed": pd.to_datetime(props.get("processed_date_tm"), utc=True)})
    return pd.DataFrame(rows).set_index("valid").sort_index()


def climate_truth(path):
    """Accept station GeoMet items (one or more pages) or a CSV with GeoMet property names."""
    if path.suffix == ".csv":
        data = pd.read_csv(path, dtype={"CLIMATE_IDENTIFIER": str})
    else:
        payload = read_json(path)
        pages = payload if isinstance(payload, list) else [payload]
        data = pd.DataFrame([f["properties"] for page in pages for f in page["features"]])
    if set(data.CLIMATE_IDENTIFIER.astype(str)) != {STATION}:
        raise ValueError("the climate input must contain only Kitimat Forest Ave")
    result = pd.DataFrame(index=pd.to_datetime(data.UTC_DATE, utc=True))
    for key, out in [("TEMP", "obs"), ("PRECIP_AMOUNT", "pcp")]:
        values = pd.to_numeric(data[key], errors="coerce")
        flags = data.get(key + "_FLAG", pd.Series("", index=data.index)).astype("string").fillna("")
        result[out] = values.where(flags.eq("")).to_numpy()
    if result.index.has_duplicates:
        raise ValueError("duplicate climate-hourly times")
    return result.sort_index()


def issue_states(store, ref):
    """Get the exact issue's score, station block and pointer files, never today's scores."""
    logs = [json.loads(line) for line in (store / PLACE / nowcast.NOW_LOG).read_text().splitlines()]
    if (store / PLACE / nowcast.NOW_LOG).read_bytes() != git_bytes("show", f"{ref}:{PLACE}/now_log.jsonl"):
        raise ValueError("the supplied data tree and its Git revision disagree")
    count = len(logs)
    seen_hours = set()
    first_in_hour = {}
    for row in logs:
        hour = row["issued_at"][:13]
        if row["method"] == "published_beta_v1" and hour not in seen_hours:
            seen_hours.add(hour)
            first_in_hour[row["issued_at"]] = row
    commits = git_bytes("log", "--first-parent", "--format=%H", ref, "--", f"{PLACE}/now_log.jsonl").decode().split()
    all_commits = {}
    for commit in commits:
        blob = git_bytes("show", f"{commit}:{PLACE}/now_log.jsonl").splitlines()
        latest = json.loads(blob[-1])["issued_at"]
        if latest in first_in_hour:
            all_commits[latest] = commit
        if len(blob) == 1:
            break
    if set(first_in_hour) != set(all_commits):
        raise ValueError("missing issue states, check that the store matches the supplied revision")
    return [(r, all_commits[t]) for t, r in first_in_hour.items()], count


def snapshot_files(work, commit):
    names = set(git_bytes("ls-tree", "--name-only", f"{commit}:{PLACE}").decode().splitlines())
    for name in ["state.json", "now.json", "scores.json", "hourly_scores.json"]:
        path = work / name
        if name in names:
            path.write_bytes(git_bytes("show", f"{commit}:{PLACE}/{name}"))
        else:
            path.unlink(missing_ok=True)


def live_replay(store, ref, pool):
    issues, log_count = issue_states(store, ref)
    rows = []
    checked = 0
    tmp = ROOT / "data/cache"
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tmp) as folder:
        work = Path(folder) / PLACE
        work.mkdir()
        for path in (store / PLACE).iterdir():
            if path.is_dir() and (path.name == "hourly" or path.name[:4].isdigit()):
                (work / path.name).symlink_to(path.resolve(), target_is_directory=True)
        for line, commit in issues:
            snapshot_files(work, commit)
            issued = pd.Timestamp(line["issued_at"])
            now = int(issued.timestamp())
            issue = publish.issue_date_at(now)
            sources = nowcast.load_sources(work.parent, PLACE, pool, now)
            scores = read_json(work / "scores.json")
            hscores = hr.load_scores(work.parent, PLACE)
            station = read_json(work / "now.json")
            h0 = issued.floor("h")
            hr._WEIGHTS.clear()
            offset, observed_at = hr.nudge_offset(station, sources, issue, scores, hscores)
            # Use the production builder, including the observation nudge and final display rounding.
            beta = hr.build(sources, scores, hscores, now, issue, station, [])
            daily = hr.build(sources, scores, {}, now, issue, station, [])
            logged = {s["valid"]: s for s in line["strip"]}
            for h, (entry, fallback) in enumerate(zip(beta["hourly"], daily["hourly"])):
                if entry["time"] in logged:
                    strip = logged[entry["time"]]
                    if (entry["temp"], entry["precip_chance"]) != (strip["temp"], strip["chance"]):
                        raise ValueError(f"issue replay disagrees with logged beta at {entry['time']}")
                    checked += 1
                if not h:
                    continue  # its valid time is already in the past at publication
                when = h0 + pd.Timedelta(hours=h)
                key = nowcast.hour_key(when)
                valid_dt = when.tz_localize(None).to_pydatetime()
                blended = hr.blend_temp(sources, key, valid_dt, hr._lead(valid_dt, issue), scores, hscores)
                full_temp = hr.nudged(blended, valid_dt, offset, observed_at)
                raw = {m: s["temp"].get(key) for m, s in sources.items()}
                vals = [v for v in raw.values() if v is not None]
                wind = hr._median([s["wind"].get(key) for s in sources.values()])
                rh = hr._median([s["rh"].get(key) for s in sources.values()])
                rows.append({"issued": issued, "lead": h, "valid": when,
                             "temp": entry["temp"], "daily_fix": fallback["temp"],
                             "median": statistics.median(vals) if vals else None,
                             "p": entry["precip_chance"] / 100 if entry["precip_chance"] is not None else None,
                             "wind": wind, "rh": rh, "feels": entry["feels_like"], "full_temp": full_temp, **raw})
    return pd.DataFrame(rows), {"issues": len(issues), "logged_issues_all_methods": log_count,
                                "logged_hour_pairs_reproduced": checked}


def fit_wind(rows, cutoff):
    # One forecast per valid time, at a consistent lead, gives every station hour one vote.
    select = rows[(rows.lead == 1) & (rows.valid > cutoff - hr.WIND_WINDOW) &
                  (rows.valid < cutoff) & (rows.processed <= cutoff)]
    pairs = select.dropna(subset=["wind", "obs_wind"]).drop_duplicates("valid")
    if len(pairs) < hr.WIND_MIN_HOURS:
        return None
    return {"method": "sheltered_wind_v1", "place": PLACE, "station": STATION,
            "hours": len(pairs), "available_at": cutoff.isoformat(),
            "median_error_kmh": float((pairs.wind - pairs.obs_wind).median())}


def wind_trial(data):
    rows = []
    for issue, group in data.groupby("issued"):
        fit = fit_wind(data, issue)
        if fit is None:
            continue
        for row in group.dropna(subset=["wind", "obs_wind", "temp", "obs", "rh", "obs_rh", "feels"]).itertuples():
            corrected = hr.corrected_wind(row.wind, fit["median_error_kmh"])
            target = hr.feels_like(row.obs, row.obs_wind, row.obs_rh)
            # Apply the production display rounding after evaluating feels like with unrounded temperature.
            fixed_proxy = hr._r(hr.feels_like(row.full_temp, corrected, row.rh))
            rows.append({"issue": issue, "valid": row.valid, "obs": row.obs, "wind_raw": abs(row.wind-row.obs_wind),
                         "wind_fixed": abs(corrected-row.obs_wind), "feels_raw": abs(row.feels-target),
                         "feels_fixed": abs(fixed_proxy-target), "bias_raw": row.wind-row.obs_wind,
                         "bias_fixed": corrected-row.obs_wind})
    if not rows:
        return {"n": 0}
    frame = pd.DataFrame(rows)
    stats = {"n": len(frame), "unique_hours": frame.valid.nunique(), "issues": frame.issue.nunique(),
             "freezing_targets": int((frame.obs <= 0).sum())}
    for metric in ["wind_raw", "wind_fixed", "bias_raw", "bias_fixed", "feels_raw", "feels_fixed"]:
        value = frame[metric].mean()
        stats[metric] = round(value, 4)
        if metric.startswith("feels_"):
            stats[metric + "_f"] = round(value * 1.8, 4)
        else:
            stats[metric + "_mph"] = round(value / 1.609344, 4)
    return stats


def fixed_runs(store, truth, pool):
    """Simulate one noon UTC issue using that day's saved 00 UTC run of each source."""
    rows = []
    first, last = truth.index.min().normalize() - pd.Timedelta(days=4), truth.index.max().normalize()
    for date in pd.date_range(first, last):
        issued = date + pd.Timedelta(hours=12)
        by_model = {}
        for m in pool:
            path = store / PLACE / "single" / m / f"{date:%Y-%m-%d}.json"
            if not path.exists():
                path = path.with_suffix(".json.gz")
            if path.exists():
                h = read_json(path)["hourly"]
                by_model[m] = {t: (v, p) for t, v, p in zip(h["time"], h["temperature_2m"], h["precipitation"])}
        if not by_model:
            continue
        for h in [*range(1, 48), *range(48, 96, 3)]:
            times = [issued + pd.Timedelta(hours=k) for k in range(h, h + (1 if h < 48 else 3))]
            if any(t not in truth.index for t in times):
                continue
            keys = [nowcast.hour_key(t) for t in times]
            temps, totals = {}, []
            for model, series in by_model.items():
                pairs = [series.get(k, (None, None)) for k in keys]
                if all(t is not None for t, _ in pairs):
                    temps[model] = statistics.mean(t for t, _ in pairs)
                # The beta sums available amounts per source. Gauge truth requires the complete block.
                amounts = [p for _, p in pairs if p is not None]
                if amounts:
                    totals.append(sum(amounts))
            station = truth.loc[times]
            amount = station.pcp.sum(min_count=len(times))
            rows.append({"issued": issued, "valid": times[-1], "lead": h,
                         "obs": station.obs.mean() if station.obs.notna().all() else np.nan,
                         "wet": float(amount >= hr.WET_HOUR_MM) if pd.notna(amount) else np.nan,
                         "p": round(100 * sum(p >= hr.WET_HOUR_MM for p in totals)/len(totals))/100 if totals else np.nan,
                         "median": statistics.median(temps.values()) if temps else np.nan, **temps})
    cols = ["issued", "valid", "lead", "obs", "wet", "p", "median", *pool]
    return pd.DataFrame(rows, columns=cols)


def fixed_habit(frame, pool):
    """Controlled historical ablation on fixed runs. Use identical models with and without hour-specific bias."""
    hourly = frame[frame.lead < 48].copy()
    if hourly.empty:
        return {}
    # One midday issue per day, so a given lead always verifies at the same UTC hour.
    # The station target date matches the production 06 UTC climate-day boundary.
    daily_issue = hourly.issued.dt.normalize()
    hourly["climate_lead"] = ((hourly.valid - pd.Timedelta(hours=6)).dt.normalize() - daily_issue).dt.days
    hourly = hourly.set_index("issued")
    models = [m for m in pool if m in hourly]
    parts = []
    for day_lead, block in hourly.groupby("climate_lead"):
        first, last = block.index.min(), block.index.max()
        days = pd.date_range(first, last)
        # The shipped hourly fitter ends on issue date minus effective lead and one more day.
        lag = int(day_lead + max(day_lead, 1) + 1)
        errors = block[models].sub(block.obs, axis=0)
        day_error = errors.groupby(level=0).mean().reindex(days)
        daily_bias = day_error.shift(lag).rolling(hr.HABIT_DAYS, min_periods=hr.HABIT_MIN).mean()
        for _, group in block.groupby("lead"):
            raw = group[models]
            error = raw.sub(group.obs, axis=0).reindex(days)
            bias = error.shift(lag).rolling(hr.HABIT_DAYS, min_periods=hr.HABIT_MIN).mean().reindex(raw.index)
            pooled = daily_bias.reindex(raw.index)
            common = raw.notna() & bias.notna() & pooled.notna()
            rec = group[["lead", "obs", "valid"]].copy()
            rec["raw"] = raw.where(common).median(axis=1)
            rec["pooled_fix"] = (raw-pooled).where(common).median(axis=1)
            rec["hour_fix"] = (raw-bias).where(common).median(axis=1)
            parts.append(rec)
    result = pd.concat(parts).dropna(subset=["raw","obs"])
    return {"issues": result.index.nunique(), "valid_hours": result.valid.nunique(),
            "overall": paired_temperatures(result, ["raw", "pooled_fix", "hour_fix"], "raw"),
            "by_hour": temperature_report(result, ["raw", "pooled_fix", "hour_fix"], "raw")}


def reliability_bins(test, lo, hi, probability):
    """Group by the chance actually being evaluated, including 100% in the last bin."""
    result = []
    for i in range(5):
        chance = test[probability]
        group = test[(chance >= i / 5) & ((chance < (i + 1) / 5) if i < 4 else (chance <= 1))]
        if group.empty:
            continue
        cell = {"leads": [lo, hi], "forecast": "raw" if probability == "p" else "calibrated",
                "bin_lower": i / 5, "n": len(group), "mean_chance": round(group[probability].mean(), 4),
                "observed": round(group.wet.mean(), 4)}
        if probability == "p" and "fitted" in group:
            cell["mean_calibrated_in_raw_bin"] = round(group.fitted.mean(), 4)
        result.append(cell)
    return result


def rain_scores(frame, calibrate):
    """Fit a monotone affine mapping on earlier resolved outcomes. Score later issues."""
    rows, bins = [], []
    data = frame.dropna(subset=["p", "wet"])
    if data.empty:
        return rows, bins
    dates = sorted(data.issued.dt.normalize().unique())
    cutoff = dates[len(dates)//2]
    for lo, hi in BLOCKS:
        sub = data[data.lead.between(lo, hi)]
        if sub.empty:
            continue
        if calibrate:
            train = sub[sub.valid < cutoff]
            test = sub[sub.issued >= cutoff].copy()
            if train.empty or test.empty:
                continue
            variance = ((train.p - train.p.mean())**2).mean()
            slope = max(0., ((train.p - train.p.mean()) * (train.wet-train.wet.mean())).mean()/variance) if variance else 0
            test["fitted"] = (train.wet.mean() + slope*(test.p-train.p.mean())).clip(0, 1)
        else:
            test = sub
        row = {"leads": [lo, hi], "n": len(test), "unique_hours": test.valid.nunique(), "wet": int(test.wet.sum()),
               "brier": round(((test.p - test.wet)**2).mean(), 5)}
        if calibrate:
            row.update({"train": len(train), "test_from": str(cutoff.date()),
                        "calibrated": round(((test.fitted-test.wet)**2).mean(), 5),
                        "training_frequency": round(((train.wet.mean()-test.wet)**2).mean(), 5)})
        rows.append(row)
        bins.extend(reliability_bins(test, lo, hi, "p"))
        if calibrate:
            bins.extend(reliability_bins(test, lo, hi, "fitted"))
    return rows, bins


def paired_temperatures(frame, names, reference):
    rows = []
    for name in names:
        if name not in frame:
            continue
        pairs = frame.dropna(subset=list({name, reference, "obs"}))
        if pairs.empty:
            continue
        mae = (pairs[name] - pairs.obs).abs().mean()
        rows.append({"method": name, "n": len(pairs), "mae_c": round(mae, 4),
                     "mae_f": round(mae * 1.8, 4),
                     "paired_reference_c": round((pairs[reference] - pairs.obs).abs().mean(), 4)})
    return rows


def temperature_report(frame, names, reference):
    out = []
    for lead, group in frame.groupby("lead"):
        out.extend({"h": int(lead), **row} for row in paired_temperatures(group, names, reference))
    return out


def analyze(store, ref, climate=None, wind_file=None, daily_file=None, climate_through=None):
    pool = read_json(ROOT / "config/sources.json")["deterministic_pool"]
    truth = swob_truth(store)
    live, info = live_replay(store, ref, pool)
    matched = live.join(truth, on="valid")
    matched["wet"] = (matched.pcp >= hr.WET_HOUR_MM).where(matched.pcp.notna())
    latest = truth.processed.max() + pd.Timedelta(seconds=1)
    final_fit = fit_wind(matched, latest)
    if wind_file:
        if final_fit is None:
            raise ValueError("too few station hours to fit wind")
        wind_file.write_text(json.dumps(final_fit, indent=2) + "\n")
    same = matched.dropna(subset=["obs", "temp", "daily_fix", "median"])
    summary = {"n": len(same), "unique_hours": same.valid.nunique(), "first": str(same.valid.min()),
               "last": str(same.valid.max()), **{c: round((same[c]-same.obs).abs().mean(), 4)
                                                 for c in ["temp", "daily_fix", "median"]}}
    result = {"evidence": "observational", "snapshot": git_bytes("rev-parse", ref).decode().strip(),
              "open_meteo_calls": 0, "replay": info,
              "station_inputs": {"swob": "scored", "climate_hourly": "scored" if climate else "not supplied"}, "published_vs_swob": summary,
              "published_vs_models": paired_temperatures(matched, ["temp", "daily_fix", "median", *pool], "temp"),
              "published_by_hour": temperature_report(matched, ["temp", "daily_fix", "median", *pool], "temp"),
              "published_precip": rain_scores(matched, False), "wind": wind_trial(matched), "final_wind_fit": final_fit}
    inputs = {"swob": truth}
    if climate:
        station = climate_truth(climate)
        if climate_through:
            station = station.loc[:pd.to_datetime(climate_through, utc=True)]
        if station.empty:
            raise ValueError("no hourly climate rows in the selected period")
        inputs["climate"] = station
        result["climate_hourly_checksum"] = hashlib.sha256(station.to_csv().encode()).hexdigest()
        both = matched.drop(columns=["obs","pcp"]).join(inputs["climate"], on="valid")
        both["wet"] = (both.pcp >= hr.WET_HOUR_MM).where(both.pcp.notna())
        result["published_precip_vs_climate"] = rain_scores(both, False)
        result["published_vs_climate"] = paired_temperatures(both, ["temp", "daily_fix", "median", *pool], "temp")
        result["published_vs_climate_by_hour"] = temperature_report(both, ["temp","daily_fix","median",*pool], "temp")
    for name, station in inputs.items():
        fixed = fixed_runs(store, station, pool)
        result["fixed_"+name] = {"first": str(station.index.min()), "last": str(station.index.max()),
                                 "station_rows": len(station), "issues": fixed.issued.nunique(),
                                 "rain": rain_scores(fixed, True), "habit": fixed_habit(fixed, pool),
                                 "temperature": temperature_report(fixed, ["median", *pool], "median")}
    if daily_file:
        from hourly_fixed_replay import temperature_history, simulate
        if not climate:
            raise ValueError("--daily requires --climate for hourly station observations")
        daily_truth = eccc.parse_daily(read_json(daily_file))
        daily_truth.index = pd.to_datetime(daily_truth.index, utc=True)
        result["climate_daily_checksum"] = hashlib.sha256(daily_truth.to_csv().encode()).hexdigest()
        forecasts = temperature_history(store, pool, read_json)
        trial = simulate(forecasts, inputs["climate"], daily_truth)
        names = ["beta", "daily_fix", "without_nudge", "median", *pool]
        if trial.empty:
            result["historical_hourly_method"] = {"pairs": 0}
        else:
            scored = trial.dropna(subset=["beta", "obs"])
            result["historical_hourly_method"] = {
                "pairs": len(scored), "issues": scored.issued.nunique(), "targets": scored.valid.nunique(),
                "first": str(scored.valid.min()), "last": str(scored.valid.max()),
                "overall": paired_temperatures(trial, names, "beta"),
                "by_lead_hour": temperature_report(trial, names, "beta"),
            }
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--data-ref", required=True)
    ap.add_argument("--climate", type=Path)
    ap.add_argument("--climate-through", help="last UTC valid hour in the historical station snapshot")
    ap.add_argument("--daily", type=Path, help="Forest Ave GeoMet daily observations for the weighted method replay")
    ap.add_argument("--write-wind-fit", type=Path)
    args = ap.parse_args()
    print(json.dumps(analyze(args.store, args.data_ref, args.climate, args.write_wind_fit, args.daily,
                             args.climate_through),
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
