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

KEEP = 0.5
OUT = ROOT / "docs" / "research" / "joint_weights"


def joint_consensus(F: pd.DataFrame, obs: pd.Series, lead: int) -> pd.Series:
    E = F.sub(obs, axis=0)
    bias = cs._trailing(E, lead, cs.BIAS_DAYS, 10)
    R, G = (E - bias).to_numpy(float), F - bias
    w = (1.0 / cs._trailing((E - bias).pow(2), lead, cs.WEIGHT_DAYS, 20)).where(G.notna())
    w = w.div(w.sum(axis=1), axis=0).to_numpy(float, copy=True)
    for i in range(len(F)):
        stop = i - lead                                    # last day known: i - lead - 1
        use = np.flatnonzero(np.isfinite(w[i]))
        if stop <= 0 or len(use) < 2:
            continue
        P = R[max(0, stop - cs.WEIGHT_DAYS):stop, use]
        ok = np.isfinite(P)
        n = ok.T.astype(float) @ ok
        if n.min() < 20:
            continue
        Z = np.where(ok, P, 0.0)
        C = (Z.T @ Z) / n
        C = np.where(np.eye(len(use), dtype=bool), C, KEEP * C)
        try:
            x = np.linalg.solve(C, np.ones(len(use)))
        except np.linalg.LinAlgError:
            continue
        x = np.clip(x, 0, None)
        if x.sum() > 0:
            w[i, use] = x / x.sum()
    W = cs.apply_guardrails(pd.DataFrame(w, F.index, F.columns))
    return (G * W).sum(axis=1).where(W.notna().any(axis=1))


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
