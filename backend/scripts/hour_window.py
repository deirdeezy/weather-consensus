"""Hourly temperature: the newest days in the habit fix (H1) and rule R1 for the hours (H2), as written in
docs/ALGORITHM.md, 25 Dec 2026. Research only.

  WXC_HISTORY=<folder of history_fetch.py> uv run python backend/scripts/hour_window.py
Weather data by Open-Meteo.com (CC BY 4.0); station data from ECCC.
"""
from __future__ import annotations

import gzip
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend/scripts"), str(ROOT / "backend")]
import adaptive_air as air  # noqa: E402
from wxc import consensus as cs  # noqa: E402

LEADS, START = (1, 2, 3, 5), "2024-11-01"
OUT = ROOT / "docs" / "research" / "hour_window"


def forecasts(cid: str) -> dict:
    parts: dict = {}
    for f in sorted((Path(os.environ["WXC_HISTORY"]) / "om" / cid).glob("water_*")):
        m = re.match(r"water_(.+)_\d{4}-", f.name)[1]
        h = json.loads(gzip.decompress(f.read_bytes())).get("hourly") or {}
        for lead in LEADS:
            if v := h.get(f"temperature_2m_previous_day{lead}"):
                parts.setdefault(lead, {}).setdefault(m, []).append(pd.Series(v, pd.to_datetime(h["time"]), dtype=float))
    return {lead: pd.DataFrame({m: pd.concat(v).groupby(level=0).last() for m, v in p.items()}).asfreq("h")
            for lead, p in parts.items()}


def station(cid: str) -> pd.DataFrame:
    T, out = air.truth(cid, "TEMP"), []
    daily = pd.read_pickle(ROOT / "data/cache/daily_truth.pkl").query("station == @cid").set_index("date")
    models = pd.read_pickle(ROOT / "data/cache/daily_models.pkl").query("station == @cid")
    for lead, F in forecasts(cid).items():
        o = T.reindex(F.index)
        E = F.sub(o, axis=0)
        habit = {k: pd.concat([E[E.index.hour == h].shift(k).rolling(30, min_periods=10).mean() for h in range(24)]).sort_index()
                 for k in (2 * lead + 1, lead + 1)}
        days = pd.date_range(models.date.min(), models.date.max()).date
        misses = []
        for var in ("tmax", "tmin"):
            D = models[models.lead == lead].pivot(index="date", columns="model", values=var).reindex(index=days, columns=F.columns)
            e = D.sub(daily[var].reindex(days), axis=0)
            misses.append(e - cs._trailing(e, lead, cs.BIAS_DAYS, 10))
        error = sum(cs._trailing(r ** 2, lead, cs.WEIGHT_DAYS, 20) for r in misses) / 2
        hour_day = pd.Index((F.index - pd.Timedelta(hours=6)).date)
        w = (1 / error).reindex(hour_day).set_axis(F.index)
        J = np.full((len(days), F.shape[1], F.shape[1]), np.nan)
        for i in range(lead + 1, len(days)):
            stop = i - lead
            J[i] = sum(cs.joint_matrix(r.to_numpy(float)[max(0, stop - cs.WEIGHT_DAYS):stop]) for r in misses) / 2
        at = pd.Index(days).get_indexer(hour_day)

        def run(bias, joint=False):
            G = F - bias
            W = w.where(G.notna()).to_numpy(float, copy=True)
            if joint:
                memo = {}
                for i in range(len(W)):
                    use = np.flatnonzero(np.isfinite(W[i]))
                    if at[i] < 0 or len(use) < 2:
                        continue
                    key = (at[i], use.tobytes())
                    if key not in memo:
                        memo[key] = cs.joint_shares(J[at[i]][np.ix_(use, use)])
                    if memo[key] is not None:
                        W[i, use] = memo[key]
            W = cs.apply_guardrails(pd.DataFrame(W, F.index, F.columns))
            return (G * W).sum(axis=1).where(W.notna().any(axis=1))

        d = pd.DataFrame({"H0": run(habit[2 * lead + 1]), "H1": run(habit[lead + 1]), "H2": run(habit[lead + 1], True), "obs": o})
        out.append(d[d.index >= START].dropna().assign(station=cid, lead=lead))
    return pd.concat(out)


def main() -> None:
    ids = sorted(pd.read_pickle(ROOT / "data/cache/daily_truth.pkl").station.unique())
    with ProcessPoolExecutor(6) as ex:
        x = pd.concat(ex.map(station, ids))
    for h in ("H0", "H1", "H2"):
        x[h] = (x[h] - x.obs).abs()
    x["week"] = x.index.to_period("W").astype(str)
    rng, verdict = np.random.default_rng(42), []
    for a, b in (("H0", "H1"), ("H1", "H2")):
        c = x[b] - x[a]
        g = c.groupby(x.week).agg(["sum", "size"]).to_numpy()
        pick = rng.integers(0, len(g), (10000, len(g)))
        lo, hi = np.percentile(g[pick, 0].sum(1) / g[pick, 1].sum(1), [2.5, 97.5])
        by, cold = c.groupby(x.station).mean(), c[x.obs <= 0].mean()
        ok = hi < 0 and by.max() <= 0.05 and cold <= 0
        verdict.append(f"- {b} against {a}: **{'PASS' if ok else 'FAIL'}**, change {c.mean():+.4f} °C ({lo:+.4f} to {hi:+.4f}), "
                       f"better at {(by < 0).sum()} of {len(by)} stations (worst {by.max():+.4f}), at 0 °C or below {cold:+.4f}")
    md = ["# Hourly temperature: newest days, and rule R1 for the hours (run by `backend/scripts/hour_window.py`)", "",
          f"{len(x):,} station-hours. Average miss in °C.", "", *verdict, "", "| | H0 | H1 | H2 |", "|---|---:|---:|---:|"]
    for name, k in ((f"Day {L}", x.lead == L) for L in LEADS):
        md.append(f"| {name} | " + " | ".join(f"{x.loc[k, h].mean():.3f}" for h in ("H0", "H1", "H2")) + " |")
    for s, g in x.groupby("station"):
        md.append(f"| {s} | " + " | ".join(f"{g[h].mean():.3f}" for h in ("H0", "H1", "H2")) + " |")
    md += ["", "Weather data by Open-Meteo.com (CC BY 4.0). Observations: Environment and Climate Change Canada.", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
