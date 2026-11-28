"""Compare day 10 to 14 rain chances on matched Kitimat target dates, offline."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import consensus as cs, eccc, horizon as hz, publish  # noqa: E402


def evaluate(store: Path, observations: Path, start: dt.date, end: dt.date) -> pd.DataFrame:
    place = next(p for p in json.loads((ROOT / "config/places.json").read_text())["places"]
                 if p["id"] == "kitimat")
    if observations.suffix == ".csv":
        truth = pd.read_csv(observations, parse_dates=["date"]).set_index("date")["pcp"]
        truth.index = truth.index.date
    else:
        truth = eccc.parse_daily(json.loads(observations.read_text()))["pcp"]
    if truth.index.has_duplicates:
        raise ValueError("duplicate station target dates")
    pool = json.loads((ROOT / "config/sources.json").read_text())["deterministic_pool"]
    leads = range(hz.RAIN_TEST_FROM_LEAD, 15)
    models = {m: hz.single_runs_daily(store, place["id"], m, leads) for m in pool}
    normal = publish.load_normal(store, place)
    if normal is None:
        raise ValueError("missing Townsite normal")
    wet_normal = hz.normal_for(normal, truth.index)["wet_share"]
    rows = []
    for lead in leads:
        rain = pd.DataFrame({m: series[lead]["pcp"] for m, series in models.items()
                             if lead in series and "pcp" in series[lead]})
        votes = hz.model_wet_vote(rain)
        daily = pd.concat({"wet_normal": wet_normal, "vote": votes, "obs": truth}, axis=1).dropna()
        for target, row in daily.iterrows():
            if not start <= target <= end:
                continue
            issue = target - dt.timedelta(days=lead)
            share = hz.fit_rain_vote_share(votes, wet_normal, truth, issue)
            operational_share = 0.5 if share is None else share
            values = {"shipped": (row.vote + row.wet_normal) / 2, "normal": row.wet_normal,
                      "learned": operational_share * row.vote + (1 - operational_share) * row.wet_normal}
            wet = int(row.obs >= cs.WET_MM)
            errs = {name: (publish._pct(p) / 100 - wet) ** 2 for name, p in values.items()}
            raw = {"raw_" + name: (p - wet) ** 2 for name, p in values.items()}
            rows.append(dict(date=target, lead=lead, share=share, wet=wet,
                             models=rain.loc[target].count(), **errs, **raw))
    if not rows:
        raise ValueError("no matched target dates")
    return pd.DataFrame(rows)


def report(rows: pd.DataFrame, start: dt.date, end: dt.date) -> None:
    split = start + dt.timedelta(days=((end - start).days + 2) // 2)
    width = 7
    groups = {"first": rows[rows.date < split], "second": rows[rows.date >= split], "all": rows}
    rng = np.random.default_rng(43014)
    for label, group in groups.items():
        if group.empty:
            print(label, "no matched target dates")
            continue
        print(f"{label}: {group.date.min()} to {group.date.max()}, "
              f"{group.date.nunique()} distinct dates, {len(group)} lead-days")
        stats = group.groupby("lead").agg(n=("wet", "size"), wet=("wet", "sum"),
                                          model_min=("models", "min"), model_max=("models", "max"),
                                          fits=("share", "count"), vote_share=("share", "mean"),
                                          shipped=("shipped", "mean"), normal=("normal", "mean"),
                                          learned=("learned", "mean"))
        print(stats.round(5).to_string())
        print("Mean per lead-day:")
        print(group[["shipped", "normal", "learned"]].mean().round(5).to_string())
        print("Before publication rounding:")
        print(group.groupby("lead")[["raw_shipped", "raw_normal", "raw_learned"]].mean().round(5).to_string())
        # Sample consecutive target dates jointly across leads. Omit intervals
        # for incomplete daily panels instead of treating missing dates as adjacent.
        blocks = group.pivot(index="date", columns="lead", values="shipped")
        if (blocks.isna().any().any() or len(blocks) < 2 * width
                or len(blocks) != (blocks.index.max() - blocks.index.min()).days + 1):
            continue
        samples = rng.integers(len(blocks), size=(5000, (len(blocks) + width - 1) // width))
        indices = ((samples[:, :, None] + np.arange(width)) % len(blocks)).reshape(5000, -1)[:, :len(blocks)]
        for method, comparator in (("normal", "shipped"), ("learned", "shipped"), ("learned", "normal")):
            series = (group[method] - group[comparator]).groupby(group.date).mean().sort_index().to_numpy()
            lo, hi = np.quantile(series[indices].mean(axis=1), [0.025, 0.975])
            print(f"Paired Brier {method} minus {comparator}: {series.mean():.5f} "
                  f"(95% circular {width}-day block bootstrap {lo:.5f}, {hi:.5f})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, default=ROOT / "data/store")
    parser.add_argument("--truth", type=Path, default=ROOT / "docs/handoff/fixtures/04-forest-precip.csv")
    parser.add_argument("--start", type=dt.date.fromisoformat, default=dt.date(2026, 7, 1))
    parser.add_argument("--end", type=dt.date.fromisoformat, default=dt.date(2026, 11, 23))
    args = parser.parse_args()
    report(evaluate(args.store, args.truth, args.start, args.end), args.start, args.end)
