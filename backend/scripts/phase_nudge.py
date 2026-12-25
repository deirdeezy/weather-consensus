"""Rain or snow in the next hours from the temperature we show (N1 against N0), as written in
docs/ALGORITHM.md, 25 Dec 2026. Research only.

  WXC_HISTORY=<folder of history_fetch.py> uv run python backend/scripts/phase_nudge.py
Weather data by Open-Meteo.com (CC BY 4.0); station data from ECCC.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import adaptive_air as air
import history_fetch as hf
import hour_window as hw
from wxc import consensus as cs, phase

STATIONS = ("1068134", "1183001", "1018621", "1021830", "1026271", "1098941", "1100031", "1108395", "1126146", "1152105", "1163781")
AGO, FADE_H = (1, 2, 3, 6, 12), 6.0
OUT = hw.ROOT / "docs" / "research" / "phase_nudge"


def reports(cid: str) -> pd.Series:
    rows = [f["properties"] for p in sorted((hf.CACHE / "eccc").glob(f"hourly_{cid}_*")) for f in air.read(p)["features"]]
    s = pd.Series([r["WEATHER_ENG_DESC"] or "" for r in rows], pd.to_datetime([r["UTC_DATE"][:16] for r in rows]))
    s = s[~s.index.duplicated()].sort_index()
    snow, rain = s.str.contains("Snow") & ~s.str.contains("Drifting|Blowing"), s.str.contains("Rain|Drizzle")
    return pd.Series(np.select([snow & rain, snow, rain], [.5, 1., 0.], np.nan), s.index).dropna()


def share(tw: pd.Series) -> pd.Series:
    lo, hi = phase.BOUNDS
    return pd.Series(np.select([tw <= lo, tw >= hi], [1., 0.], .5), tw.index).where(tw.notna())


def station(cid: str) -> pd.DataFrame:
    F = hw.forecasts(cid)[1]
    rh = air.forecasts(cid, "relative_humidity_2m")[1].median(axis=1).reindex(F.index)
    daily = pd.read_pickle(hw.ROOT / "data/cache/daily_truth.pkl").query("station == @cid").set_index("date")
    models = pd.read_pickle(hw.ROOT / "data/cache/daily_models.pkl").query("station == @cid and lead == 1")
    days, fixes, errors = pd.date_range(models.date.min(), models.date.max()).date, [], []
    for var in ("tmax", "tmin"):
        e = models.pivot(index="date", columns="model", values=var).reindex(index=days, columns=F.columns).sub(daily[var].reindex(days), axis=0)
        fixes.append(cs._trailing(e, 1, cs.BIAS_DAYS, 10))
        errors.append(cs._trailing((e - fixes[-1]) ** 2, 1, cs.WEIGHT_DAYS, 20))
    at = pd.Index((F.index - pd.Timedelta(hours=6)).date)
    G = F - (sum(fixes) / 2).reindex(at).set_axis(F.index)
    err = (sum(errors) / 2).reindex(at).set_axis(F.index).where(G.notna())
    err = err.where(err.le(phase.CUT * err.median(axis=1), axis=0))          # phase.weighted_temp
    T = (G * cs.apply_guardrails(1 / err)).sum(axis=1, min_count=1)
    obs = air.truth(cid, "TEMP").reindex(F.index)
    said, out = reports(cid), []
    n0 = share(phase.wet_bulb(T, rh))
    for h in AGO:
        n1 = share(phase.wet_bulb(T + (obs - T).shift(h) * np.exp(-h / FADE_H), rh))
        d = pd.DataFrame({"N0": n0, "N1": n1, "true": said.reindex(F.index)})
        out.append(d[d.index >= hw.START].dropna().assign(station=cid, ago=h))
    return pd.concat(out)


def main() -> None:
    with ProcessPoolExecutor(6) as ex:
        x = pd.concat(ex.map(station, STATIONS))
    x["a"], x["b"], x["week"] = (x.N0 - x.true).abs(), (x.N1 - x.true).abs(), x.index.to_period("W").astype(str)
    c = x.b - x.a
    g = c.groupby(x.week).agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(42).integers(0, len(g), (10000, len(g)))
    lo, hi = np.percentile(g[pick, 0].sum(1) / g[pick, 1].sum(1), [2.5, 97.5])
    snowy = x[x.true == 1]
    many = snowy[snowy.ago == 1].station.value_counts()
    by = c.groupby(x.station).mean()
    missed = [(snowy[k] == 0).mean() for k in ("N0", "N1")]
    ok = hi < 0 and by[many[many >= 100].index].max() <= 0 and missed[1] <= missed[0]
    f = lambda d: (f"{len(d):,} | {100 * d.a.mean():.2f} | {100 * d.b.mean():.2f} | {100 * (d[d.true == 1].N0 == 0).mean():.1f}% | "
                   f"{100 * (d[d.true == 1].N1 == 0).mean():.1f}% | {100 * (d[d.true == 0].N0 == 1).mean():.2f}% | {100 * (d[d.true == 0].N1 == 1).mean():.2f}%")
    md = ["# Rain or snow in the next hours (run by `backend/scripts/phase_nudge.py`)", "",
          f"**{'PASS' if ok else 'FAIL'}**: error per 100 hours {100 * c.mean():+.2f} ({100 * lo:+.2f} to {100 * hi:+.2f}).", "",
          "| | Hours | Error before | After | Snow called rain, before | After | Rain called snow, before | After |", "|---|" + "---:|" * 7,
          f"| All | {f(x)} |", *(f"| Reading {h} h before | {f(x[x.ago == h])} |" for h in AGO),
          *(f"| {s} | {f(d)} |" for s, d in x.groupby("station")), "",
          "Weather data by Open-Meteo.com (CC BY 4.0). Observations: Environment and Climate Change Canada.", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
