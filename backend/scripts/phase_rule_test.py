"""Scores rule P2 (phase_rule.py) once on hidden months and airports, as written in docs/ALGORITHM.md.

  WXC_HISTORY=<folder of history_fetch.py> uv run python backend/scripts/phase_rule_test.py
Weather data by Open-Meteo.com (CC BY 4.0); station data from ECCC.
"""
from __future__ import annotations

import gzip
import json
import re
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import adaptive_air as air
import history_fetch as hf
import phase_nudge as pn
import phase_rule as pr

HIDDEN, SPLIT = ("1126146", "1152105"), pd.Timestamp("2026-05-01")
OUT = pn.hw.ROOT / "docs" / "research" / "phase_rule"
VARS = (("water", "temperature_2m", "t_"), ("water", "precipitation", "p_"), ("water", "snowfall", "s_"), ("air", "relative_humidity_2m", "rh_"))


def models(cid: str, group: str, name: str) -> pd.DataFrame:
    parts: dict = {}
    for f in sorted((hf.CACHE / "om" / cid).glob(group + "_*")):
        h = json.loads(gzip.decompress(f.read_bytes())).get("hourly") or {}
        if v := h.get(f"{name}_previous_day1"):
            parts.setdefault(re.match(group + r"_(.+)_\d{4}-", f.name)[1], []).append(pd.Series(v, pd.to_datetime(h["time"]), dtype=float))
    return pd.DataFrame({m: pd.concat(v).groupby(level=0).last() for m, v in parts.items()})


def tables(cid: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    F = {k: models(cid, g, n).add_prefix(k) for g, n, k in VARS}
    tidy = lambda d: d.assign(station=cid).rename_axis("hour_utc").reset_index()
    p = pd.concat([pn.reports(cid).rename("snow_share"), *F.values()], axis=1)
    p = p[p.snow_share.notna() & (p.index >= pn.hw.START) & p.filter(like="t_").notna().any(axis=1)]
    s = pd.concat([air.truth(cid, "TEMP").rename("obs_temp"), air.truth(cid, "RELATIVE_HUMIDITY").rename("obs_rh"), F["t_"]], axis=1)
    return tidy(p), tidy(s)


def station(cid: str) -> pd.DataFrame:
    p, s = tables(cid)
    p = p if cid in HIDDEN else p[p.hour_utc >= SPLIT]
    f = pr.features(p, s, pr.AGES)
    return f.assign(live=pr.call(f.tw), new=pr.frozen(f))[["id", "time", "age", "y", "tw", "live", "new"]]


def main() -> None:
    with ProcessPoolExecutor(6) as ex:
        x = pd.concat(ex.map(station, pn.STATIONS)).dropna(subset=["tw", "y"])
    x["a"], x["b"], x["week"] = (x.live - x.y).abs(), (x.new - x.y).abs(), x.time.dt.to_period("W").astype(str)
    c = x.b - x.a
    g = c.groupby(x.week).agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(42).integers(0, len(g), (10000, len(g)))
    lo, hi = np.percentile(100 * g[pick, 0].sum(1) / g[pick, 1].sum(1), [2.5, 97.5])
    n = x[(x.y == 1) & (x.age == 1)].id.value_counts()
    by = c.groupby(x.id).mean()
    snow = x[x.y == 1]
    ok = hi < 0 and by[n[n >= 100].index].max() <= 0 and (snow.new == 0).mean() <= (snow.live == 0).mean()

    def row(name, d):
        s, r = d[d.y == 1], d[d.y == 0]
        pct = lambda v: "" if not len(v) else f"{100 * v.mean():.2f}%"
        k = d.age.nunique()  # each hour is scored once per reading age
        return (f"| {name} | {len(d) // k:,} | {len(s) // k:,} | {100 * d.a.mean():.2f} | {100 * d.b.mean():.2f} | "
                f"{pct(s.live == 0)} | {pct(s.new == 0)} | {pct(r.live == 1)} | {pct(r.new == 1)} |")
    md = ["# Rain or snow by the hour: rule P2 on hidden data (run by `backend/scripts/phase_rule_test.py`)", "",
          f"**{'PASS' if ok else 'FAIL'}**: error per 100 hours {100 * c.mean():+.2f} ({lo:+.2f} to {hi:+.2f}).", "",
          "| | Hours | Snow hours | Error, live | New | Snow called rain, live | New | Rain called snow, live | New |", "|---|" + "---:|" * 8,
          row("All", x), row("Hidden airports, all months", x[x.id.isin(HIDDEN)]), row("The other nine, from May 2026", x[~x.id.isin(HIDDEN)]),
          *(row(f"Reading {h} h old", x[x.age == h]) for h in pr.AGES), *(row(s, d) for s, d in x.groupby("id")), "",
          "Weather data by Open-Meteo.com (CC BY 4.0). Observations: Environment and Climate Change Canada.", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
