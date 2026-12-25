"""Rule N1: NOAA's NBM as one more source in the live high and low, as written in docs/ALGORITHM.md. Research only.

  uv run python backend/scripts/nbm_source.py --data <folder> --nbe <bulletin folder> [--workers 6]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import scoreboard as sb

START, END = pd.Timestamp("2024-11-01"), pd.Timestamp("2026-12-20")
OUT = sb.ROOT / "docs" / "research" / "nbm_source" / "results.md"


def change(d: pd.DataFrame) -> tuple[float, float, float]:
    c = d.new.abs() - d.now.abs()
    g = c.groupby(d.day.dt.to_period("W")).agg(["sum", "size"]).to_numpy()
    s = g[np.random.default_rng(42).integers(0, len(g), (10000, len(g)))].sum(1)
    return c.mean(), *np.percentile(s[:, 0] / s[:, 1], [2.5, 97.5])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--nbe", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    data = sb.load(a.data, a.nbe, workers=a.workers)
    n = data.bulletins
    n = n[(n.issued.dt.hour == 12)].assign(station=lambda x: x.station.map({v: k for k, v in data.names.items()}).fillna(x.station))
    out, share = [], []
    for station in sorted(data.names):
        for lead in sb.LEADS:
            for value, var in sb.VALUES.items():
                F, obs = data.table(station, lead, var)
                x = n[(n.station == station) & (n.lead == lead)].dropna(subset=[value]).drop_duplicates("day", keep="last").set_index("day")[value]
                x.index = pd.to_datetime(x.index)
                G = F.assign(nbm=x.reindex(F.index))
                new = sb.cs.temperature_consensus(G, obs, lead, joint=True)
                out.append(pd.DataFrame({"now": sb.our_forecast(F, obs, lead) - obs, "new": new.consensus - obs, "had": G.nbm.notna()})
                           .rename_axis("day").reset_index().assign(station=station, lead=lead, value=value))
                share.append(new.w_nbm.mean())
    d = pd.concat(out).dropna(subset=["now", "new"])
    d = d[(d.day >= START) & (d.day <= END)]
    ok, rows, text = True, [], []
    for value in sb.VALUES:
        x = d[d.value == value]
        m, lo, hi = change(x)
        base = x.now.abs().mean()
        by = x.groupby("station").apply(lambda g: g.new.abs().mean() - g.now.abs().mean(), include_groups=False)
        good = 100 * m / base <= -1 and hi < 0 and (by < 0).sum() >= 9 and by.max() <= 0.05
        ok &= good
        text.append(f"- {value.capitalize()}: {base:.3f} to {x.new.abs().mean():.3f} °C ({100 * m / base:+.2f}%, {100 * lo / base:+.2f} to {100 * hi / base:+.2f}); "
                    f"better at {(by < 0).sum()} of {len(by)} stations, worst {by.max():+.3f} °C")
        for lead, g in x.groupby("lead"):
            m, lo, hi = change(g)
            rows.append(f"| {value} | {lead} | {len(g):,} | {g.now.abs().mean():.3f} | {g.new.abs().mean():.3f} | {m:+.3f} ({lo:+.3f} to {hi:+.3f}) |")
        rows += [f"| {value} | {s}, all | {len(g):,} | {g.now.abs().mean():.3f} | {g.new.abs().mean():.3f} | {by[s]:+.3f} |" for s, g in x.groupby("station")]
    md = ["# Rule N1: NBM as one more source (run by `backend/scripts/nbm_source.py`)", "", f"**{'PASS' if ok else 'FAIL'}**", "", *text,
          f"- NBM present on {100 * d.had.mean():.1f}% of the days; its average weight {100 * np.nanmean(share):.0f}%.", "",
          "| Value | Day ahead or station | Station days | Now, °C | With NBM | Change |", "|---|---|---:|---:|---:|---:|", *rows, "",
          "Forecasts: Weather data by Open-Meteo.com (CC BY 4.0); NBM: NOAA, public domain. Stations: Environment and Climate Change Canada.", ""]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
