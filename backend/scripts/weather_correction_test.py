"""Scores rule T1 (weather_correction.py) once on the days and stations kept back from its builder, as written in
docs/ALGORITHM.md. Research only.

  uv run python backend/scripts/weather_correction_test.py
"""
import numpy as np
import pandas as pd

import weather_correction as wc
import wet_day as wd

HIDDEN, SPLIT = ["1018621", "1098941", "1152105"], pd.Timestamp("2026-05-01")
OUT = wd.ROOT / "docs" / "research" / "weather_correction"


def rows() -> pd.DataFrame:
    f, t = (pd.read_pickle(wd.ROOT / "data" / "cache" / f"daily_{x}.pkl") for x in ("models", "truth"))
    for x in (f, t):
        x["station"], x["date"] = x["station"].astype(str), pd.to_datetime(x["date"])
    r = wc.run(f, t)
    r = r[(r.date >= "2024-11-01") & (r.station.isin(HIDDEN) | (r.date >= SPLIT))]
    return r


def score(r: pd.DataFrame, v: str) -> dict:
    d = r.dropna(subset=[v, v + "_live", v + "_obs"])
    a, b = (d[v + "_live"] - d[v + "_obs"]).abs(), (d[v] - d[v + "_obs"]).abs()
    g = pd.DataFrame({"c": b - a, "a": a}).groupby(d.date.dt.to_period("W")).sum().to_numpy()
    pick = np.random.default_rng(42).integers(0, len(g), (10000, len(g)))
    s = g[pick].sum(1)
    lo, hi = np.percentile(100 * s[:, 0] / s[:, 1], [2.5, 97.5])
    by = pd.DataFrame({"a": a, "b": b}).groupby(d.station).mean()
    return dict(n=len(d), live=a.mean(), new=b.mean(), pct=100 * (b - a).sum() / a.sum(), lo=lo, hi=hi,
                in_live=100 * (a <= 2).mean(), in_new=100 * (b <= 2).mean(), by=by.b - by.a)


def line(name: str, s: dict) -> str:
    return (f"| {name} | {s['n']:,} | {s['live']:.3f} | {s['new']:.3f} | {s['pct']:+.2f}% ({s['lo']:+.2f} to {s['hi']:+.2f}) | "
            f"{s['in_live']:.1f}% | {s['in_new']:.1f}% |")


def main() -> None:
    r = rows()
    S = {v: score(r, v) for v in ("high", "low")}
    cold = score(r[r.low_obs < 0], "low")
    marks = {"1% or more, interval below zero": all(s["pct"] <= -1 and s["hi"] < 0 for s in S.values()),
             "9 of 12 stations better": all((s["by"] < 0).sum() >= 9 for s in S.values()),
             "no station worse by over 0.05": all(s["by"].max() <= 0.05 for s in S.values()),
             "freezing nights not worse": cold["new"] <= cold["live"]}
    head = "| | Days | Live miss °C | T1 | Change | Within 2 °C, live | T1 |\n|---|" + "---:|" * 6
    md = [f"# Rule T1 on kept-back days and stations (run by `backend/scripts/weather_correction_test.py`)", "",
          f"**{'PASS' if all(marks.values()) else 'FAIL'}**: " + "; ".join(f"{k}: {'yes' if v else 'NO'}" for k, v in marks.items()) + ".", "", head]
    for v in ("high", "low"):
        md.append(line(f"All, {v}", S[v]))
    md.append(line("Lows on days below 0 °C", cold))
    for lead in (1, 2, 3, 5):
        md += [line(f"Day {lead}, {v}", score(r[r.lead == lead], v)) for v in ("high", "low")]
    for name, d in (("New stations", r[r.station.isin(HIDDEN)]), ("Known stations", r[~r.station.isin(HIDDEN)])):
        md += [line(f"{name}, {v}", score(d, v)) for v in ("high", "low")]
    for m, d in r[r.date >= SPLIT].groupby(r.date.dt.to_period("M")):
        md += [line(f"{m}, {v}", score(d, v)) for v in ("high", "low")]
    md += ["", "| Station | High, change °C | Low, change °C |", "|---|---:|---:|"]
    md += [f"| {i} | {S['high']['by'][i]:+.3f} | {S['low']['by'][i]:+.3f} |" for i in S["high"]["by"].index]
    md += ["", "Forecasts: Weather data by Open-Meteo.com (CC BY 4.0). Truth: Environment and Climate Change Canada.", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
