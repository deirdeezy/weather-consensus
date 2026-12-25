"""Rule R1, temperature weights that allow for sources missing together, as written in docs/ALGORITHM.md.
Research only. Reads the daily tables made from the history folder (data/cache/daily_models.pkl, daily_truth.pkl).

  uv run python backend/scripts/joint_weights.py <station left out> ...
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import consensus as cs  # noqa: E402

OUT = ROOT / "docs" / "research" / "joint_weights"


def joint_consensus(F: pd.DataFrame, obs: pd.Series, lead: int) -> pd.Series:
    return cs.temperature_consensus(F, obs, lead, joint=True).consensus


def station(cid: str) -> pd.DataFrame:
    M = pd.read_pickle(ROOT / "data" / "cache" / "daily_models.pkl").query("station == @cid")
    T = pd.read_pickle(ROOT / "data" / "cache" / "daily_truth.pkl").query("station == @cid").set_index("date")
    days = pd.date_range(M.date.min(), M.date.max()).date
    out = []
    for lead in (1, 2, 3, 5):
        for var in ("tmax", "tmin"):
            F = M[M.lead == lead].pivot(index="date", columns="model", values=var).reindex(days)
            o = T[var].reindex(days)
            d = pd.DataFrame({"now": cs.temperature_consensus(F, o, lead).consensus, "new": joint_consensus(F, o, lead),
                              "obs": o, "low": T.tmin.reindex(days)}).dropna()
            out.append(d.assign(station=cid, lead=lead, var=var).rename_axis("date").reset_index())
    return pd.concat(out)


def main() -> None:
    skip = set(sys.argv[1:])
    ids = [s for s in pd.read_pickle(ROOT / "data" / "cache" / "daily_truth.pkl").station.unique() if s not in skip]
    with ProcessPoolExecutor(6) as ex:
        d = pd.concat(ex.map(station, ids))
    d["a"], d["b"] = (d.now - d.obs).abs(), (d.new - d.obs).abs()
    d["change"], d["week"] = d.b - d.a, pd.to_datetime(d.date).dt.to_period("W").astype(str)
    rng, rows = np.random.default_rng(42), []
    for var, g in d.groupby("var"):
        w = g.groupby("week").change.agg(["sum", "size"]).to_numpy()
        pick = rng.integers(0, len(w), (10000, len(w)))
        lo, hi = np.percentile(w[pick, 0].sum(1) / w[pick, 1].sum(1), [2.5, 97.5])
        s, cold = g.groupby("station").change.mean(), g[g.low < 0].change.mean()
        ok = -g.change.mean() >= 0.01 * g.a.mean() and hi < 0 and (s < 0).mean() >= 0.75 and s.max() <= 0.05 and cold <= 0
        rows.append({"value": var, "forecasts": len(g), "stations": len(s), "now": g.a.mean(), "new": g.b.mean(), "change": g.change.mean(),
                     "low95": lo, "high95": hi, "stations_better": int((s < 0).sum()), "worst_station": s.max(),
                     "nights_below_0": cold, "result": "PASS" if ok else "FAIL"})
    R = pd.DataFrame(rows).round(3)
    L = d.groupby(["var", "lead"])[["a", "b"]].mean().round(3).reset_index().rename(columns={"a": "now", "b": "new"})
    OUT.mkdir(parents=True, exist_ok=True)
    md = ["# Weights that allow for sources missing together (run by `backend/scripts/joint_weights.py`)", "",
          "Average miss in deg C. Stations: " + ", ".join(ids) + ".", ""]
    for f in (R, L):
        md += ["| " + " | ".join(f.columns) + " |", "|" + "---|" * len(f.columns)]
        md += ["| " + " | ".join(str(v) for v in r) + " |" for r in f.itertuples(index=False)] + [""]
    md += ["Forecasts: Weather data by Open-Meteo.com (CC BY 4.0). Observations: Environment and Climate Change Canada.", ""]
    (OUT / "results.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
