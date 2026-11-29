"""Offline verification on fixed 00 UTC runs and optional Previous Runs downloads."""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import consensus as cs, eccc, horizon as hz
from wxc.daily import previous_runs_daily
from wxc.refresh import api_id
from wxc.score import ledger_scores

CONFIG = json.loads((ROOT / "config/sources.json").read_text())
POOL = CONFIG["deterministic_pool"]
VARIABLES = ("tmax", "tmin", "pcp")
LEADS = range(1, 8)
BLOCK = 7
DRAWS = 4000
SEED = 302


def block_interval(loss: pd.Series, block=BLOCK):
    """Paired, calendar-day circular moving blocks; missing pairs remain missing."""
    a = loss.to_numpy(dtype=float)
    n = len(a)
    if np.isfinite(a).sum() < 4 * block:
        return None, None
    rng = np.random.default_rng(SEED)
    starts = rng.integers(n, size=(DRAWS, (n + block - 1) // block))
    idx = ((starts[:, :, None] + np.arange(block)) % n).reshape(DRAWS, -1)[:, :n]
    samples = a[idx]
    counts = np.isfinite(samples).sum(axis=1)
    means = np.nansum(samples, axis=1)[counts > 0] / counts[counts > 0]
    return tuple(np.quantile(means, [.025, .975]))


def compare(obs, blend, other):
    """Series align on the test calendar. A different comparator gets its own mask."""
    mask = obs.notna() & blend.notna() & other.notna()
    a = (blend - obs).abs().where(mask)
    b = (other - obs).abs().where(mask)
    delta = b - a
    lo, hi = block_interval(delta)
    return dict(days=int(mask.sum()), obs_days=int(obs.count()), blend_days=int((obs.notna() & blend.notna()).sum()),
                source_days=int((obs.notna() & other.notna()).sum()), consensus=a.mean(), comparator=b.mean(),
                improvement=delta.mean(), lower=lo, upper=hi)


def evaluate(models, obs, start, end):
    # Calendar continuity matters: shift(lead+1) must mean calendar days even
    # when the station skips observations. Include warm-up through the test.
    idx = pd.Index(pd.date_range(obs.index.min(), end, freq="D").date)
    obs = obs.reindex(idx)
    series, rows = {}, []
    for lead in LEADS:
        for var in VARIABLES:
            o = obs[var]
            F = pd.DataFrame({m: d[lead][var] for m, d in models.items() if lead in d and var in d[lead]})
            F = F.reindex(index=idx, columns=POOL)
            if not F.notna().any().any():
                continue
            c = (cs.precip_consensus(F, o, lead) if var == "pcp" else cs.temperature_consensus(F, o, lead)).consensus
            o, c, F = o.loc[start:end], c.loc[start:end], F.loc[start:end]
            series[lead, var] = c
            for m, single in [*F.items(), ("equal", F.mean(axis=1))]:
                rows.append(dict(lead=lead, var=var, source=m, **compare(o, c, single)))
    return series, pd.DataFrame(rows)


def load_previous(path):
    """Accept individual model responses or one response with model-suffixed fields."""
    if path.is_dir():
        return {m: previous_runs_daily(json.loads((path / f"{m}.json").read_text())) for m in POOL}
    hourly = json.loads(path.read_text())["hourly"]
    models = {}
    for model in POOL:
        suffix = "_" + api_id(CONFIG, model)
        fields = {k.removesuffix(suffix): v for k, v in hourly.items() if k.endswith(suffix)}
        if not fields:
            raise ValueError(f"no fields for {model} in combined Previous Runs response")
        models[model] = previous_runs_daily({"hourly": {"time": hourly["time"], **fields}})
    return models


def audit_boundary(store, day):
    """Apply the real request end times to a saved fixed-vintage hourly sequence."""
    m = "ecmwf_ifs"
    target = day - dt.timedelta(days=1)
    run = target - dt.timedelta(days=1)
    h = json.loads(hz.single_run_path(store, "kitimat", m, run).read_text())["hourly"]
    rows = []
    for corrected in (False, True):
        end = day if corrected else target
        times = [t for t in h["time"] if t[:10] <= end.isoformat()]
        pseudo = {"hourly": {"time": times, **{k + "_previous_day1": h[k][:len(times)]
                  for k in ("temperature_2m", "precipitation")}}}
        d = previous_runs_daily(pseudo, leads=[1], hour_ending_rain=corrected)[1]
        rain_hours = [t for t in times if (dt.datetime.fromisoformat(t) - dt.timedelta(hours=7 if corrected else 6)).date() == target]
        temp_hours = [t for t in times if (dt.datetime.fromisoformat(t) - dt.timedelta(hours=6)).date() == target]
        rows.append(dict(corrected=corrected, temp_hours=len(temp_hours), rain_hours=len(rain_hours),
                         tmax=d.at[target, "tmax"], tmin=d.at[target, "tmin"], precip=d.at[target, "pcp"]))
    return pd.DataFrame(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--store", type=Path, required=True, help="parent of kitimat/single")
    p.add_argument("--observations", type=Path, required=True, help="ECCC climate-daily GeoJSON")
    p.add_argument("--previous", type=Path, help="folder of <model>.json or a multi-model Previous Runs JSON file")
    p.add_argument("--ifs-probe", type=Path, help="IFS temperature day 1 on both sides of 1 Oct 2025")
    p.add_argument("--start", type=dt.date.fromisoformat, default=dt.date(2026, 7, 1))
    p.add_argument("--end", type=dt.date.fromisoformat, default=dt.date(2026, 10, 30))
    p.add_argument("--out", type=Path, required=True, help="directory for audit CSVs")
    args = p.parse_args()
    if args.ifs_probe:
        h = json.loads(args.ifs_probe.read_text())["hourly"]
        values = pd.Series(h["temperature_2m_previous_day1"], index=pd.to_datetime(h["time"]))
        print("IFS finite hourly records by UTC day:", values.groupby(values.index.date).count().to_dict())
        print("First valid time in this probe:", values.first_valid_index())
    obs = eccc.parse_daily(json.loads(args.observations.read_text()))
    if not obs.index.is_unique or args.start > args.end or args.end > obs.index.max():
        p.error("observations must have unique dates and cover the test end")
    args.out.mkdir(parents=True, exist_ok=True)
    series = {}
    for method in ("fixed", "fixed_corrected", "mixed"):
        if method == "mixed":
            if args.previous is None:
                continue
            models = load_previous(args.previous)
        else:
            models = {m: hz.single_runs_daily(args.store, "kitimat", m, LEADS,
                      hour_ending_rain=method == "fixed_corrected") for m in POOL}
        s, results = evaluate(models, obs, args.start, args.end)
        series[method] = s
        results.to_csv(args.out / f"{method}_comparisons.csv", index=False, float_format="%.7f")
        for vs in (("tmax", "tmin"), ("pcp",)):
            pairs = results[(results.days > 0) & results["var"].isin(vs) & (results.source != "equal")]
            print(method, vs, "wins/pairs/lower bound positive:",
                  (pairs.improvement > 0).sum(), len(pairs), (pairs.lower > 0).sum())
            if not pairs.empty:
                print("Matched days per comparison:", pairs.days.min(), "to", pairs.days.max())
                losses = pairs[pairs.improvement <= 0]
                if not losses.empty:
                    print("Ties or losses:", losses.round(5).to_string(index=False))
        print(results[(results.lead == 1) & (results.source == "ecmwf_ifs")].round(5).to_string(index=False))
    comparison = []
    for method in sorted(set(series) - {"fixed"}):
        for (lead, var), other in series[method].items():
            if (lead, var) in series["fixed"]:
                c = series["fixed"][lead, var]
                o = obs[var].reindex(c.index)
                comparison.append(dict(variant=method, lead=lead, var=var, **compare(o, c, other)))
    pd.DataFrame(comparison).sort_values(["variant","var","lead"]).to_csv(
        args.out / "paired_methods.csv", index=False, float_format="%.7f")
    boundary_run = args.end - dt.timedelta(days=2)
    if hz.single_run_path(args.store, "kitimat", "ecmwf_ifs", boundary_run).exists():
        print("Date boundary probe, issue", args.end)
        print(audit_boundary(args.store, args.end).round(3).to_string(index=False))
    else:
        print("No saved IFS run for boundary probe on", boundary_run)
    # This ledger includes actual run/fetch choices at a live publication slot.
    # The Single Runs archive does not retain historical delivery timestamps.
    ledger = ledger_scores(args.store, "kitimat", obs)
    print("Live morning/evening high comparisons through station end:",
          int(ledger[["high", "obs_high"]].dropna().shape[0]) if not ledger.empty else 0)
    card = json.loads((ROOT / "data/backtest/kitimat.json").read_text())
    pairs = [v for d in card["leads"] for var in ("high", "low") for v in d[var]["sources"]]
    print("Committed card:", card["warmup_from"], card["scored_from"], card["scored_to"],
          [(k,card["leads"][0][k]["consensus"]) for k in ("high","low")],
          "published pair wins", sum(v["consensus"] < v["miss"] for v in pairs), "/", len(pairs))


if __name__ == "__main__":
    main()
