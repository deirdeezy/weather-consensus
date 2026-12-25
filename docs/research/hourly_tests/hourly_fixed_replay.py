"""Simulate the production hourly temperature method using archived 00 UTC runs at noon UTC."""
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

from wxc import consensus, daily, hourly, nowcast, score

DAY = dt.timedelta(days=1)
HOUR = dt.timedelta(hours=1)


def temperature_history(store, pool, read_json):
    """Index each model temperature by run date and UTC valid time."""
    parts = []
    for model in pool:
        directory = Path(store) / "kitimat/single" / model
        for path in sorted(directory.glob("*.json*")):
            run = pd.Timestamp(path.name[:10], tz="UTC")
            payload = read_json(path)["hourly"]
            times = pd.to_datetime(payload["time"], utc=True)
            temps = pd.DataFrame({"model": model, "run": run, "valid": times,
                                  "temp": payload["temperature_2m"]})
            # A noon issue's 47-hour forecast crosses at most two climate-day boundaries.
            stop = run + 3 * DAY - daily.CLIMATE_DAY_OFFSET_H * HOUR
            parts.append(temps[temps.valid < stop])
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts).pivot(index=["run", "valid"], columns="model", values="temp")


def training_stats(forecasts, station, daily_truth):
    """Construct the two production score inputs at each simulated issue, using only prior targets."""
    if forecasts.empty:
        return {}, {}
    issues = forecasts.index.get_level_values("run")
    times = forecasts.index.get_level_values("valid")
    targets = (times + daily.CLIMATE_DAY_OFFSET_H * HOUR).normalize()
    leads = (targets - issues).days
    days = pd.date_range(issues.min(), targets.max())
    daily_scores, hour_scores = {}, {}
    for lead in (1, 2):
        select = leads == lead
        block = forecasts[select].copy()
        if block.empty:
            continue
        block.index = times[select]
        climate_day = targets[select]
        grouped = block.groupby(climate_day)
        enough = grouped.count() >= daily.MIN_HOURS
        for variable, extrema in [("tmax", grouped.max()), ("tmin", grouped.min())]:
            # Same two rolling windows and precision as consensus.temperature_stats and score.build_scores.
            errors = extrema.where(enough).reindex(days).sub(daily_truth[variable], axis=0).reindex(days)
            bias = consensus._trailing(errors, lead, consensus.BIAS_DAYS, 10)
            mse = consensus._trailing((errors - bias).pow(2), lead, consensus.WEIGHT_DAYS, 20)
            for target in days:
                issue = target - lead * DAY
                stats = daily_scores.setdefault(issue, {"leads": {}})["leads"].setdefault(str(lead), {})
                stats[variable] = {"sources": {
                    model: {"habit_fix": score._num(b), "mse": score._num(m)}
                    for model, b, m in zip(block.columns, bias.loc[target], mse.loc[target])}}
        errors = block.sub(station.obs, axis=0).reindex(block.index)
        for hour, group in errors.groupby(errors.index.hour):
            group = group.copy()
            group.index = (group.index + daily.CLIMATE_DAY_OFFSET_H * HOUR).normalize()
            # hourly_habit at issue I accepts climate dates through I minus one (25 Dec 2026; before, I minus lead minus one).
            fitted = group.reindex(days).shift(1).rolling(hourly.HABIT_DAYS,
                                                         min_periods=hourly.HABIT_MIN).mean()
            for issue, values in fitted.iterrows():
                models = hour_scores.setdefault(issue, {"sources": {}})["sources"]
                for model, value in values.dropna().items():
                    cell = models.setdefault(model, {}).setdefault(str(lead), {"bias": [None] * 24})
                    cell["bias"][hour] = round(value, 2)
    return daily_scores, hour_scores


def simulate(forecasts, station, daily_truth):
    """Use production blend, daily fallback and fading observation nudge on each issue's own inputs."""
    daily_scores, hour_scores = training_stats(forecasts, station, daily_truth)
    rows = []
    if forecasts.empty:
        return pd.DataFrame()
    for day, group in forecasts.groupby(level="run"):
        scores = daily_scores.get(day, {})
        hscores = hour_scores.get(day, {})
        if not scores:
            continue
        issue = day.date()
        issued = day + 12 * HOUR
        group = group.droplevel("run")
        group = group[(group.index >= issued - HOUR) & (group.index < issued + hourly.HOURS * HOUR)]
        sources = {}
        for model in group:
            series = group[model].dropna()
            if not series.empty:
                sources[model] = {"temp": dict(zip(series.index.strftime("%Y-%m-%dT%H:00"), series))}
        prior = issued - HOUR
        observed = station.obs.get(prior)
        now = {"observed_at": prior.strftime("%Y-%m-%dT%H:%M:%SZ"), "temp": observed} if pd.notna(observed) else None
        hourly._WEIGHTS.clear()
        offsets = [hourly.nudge_offset(now, sources, issue, scores, fix) for fix in (hscores, {})]
        for valid, raw in group.iterrows():
            if valid <= issued:
                continue
            t = valid.tz_localize(None).to_pydatetime()
            entry = {"issued": issued, "valid": valid, "lead": (valid - issued) // HOUR,
                     "obs": station.obs.get(valid, np.nan), "median": raw.median(), **raw.to_dict()}
            for name, fix, offset in zip(("beta", "daily_fix"), (hscores, {}), offsets):
                temp = hourly.blend_temp(sources, nowcast.hour_key(t), t, hourly._lead(t, issue), scores, fix)
                entry[name] = hourly._r(hourly.nudged(temp, t, *offset))
                if name == "beta":
                    entry["without_nudge"] = hourly._r(temp)
            rows.append(entry)
    return pd.DataFrame(rows)
