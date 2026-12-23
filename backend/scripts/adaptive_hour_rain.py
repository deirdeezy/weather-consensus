"""Hourly chance of rain by track record (docs/ALGORITHM.md, 23 Dec 2026).

    WXC_HISTORY=<folder of history_fetch.py> uv run python backend/scripts/adaptive_hour_rain.py [--dev]
Weather data by Open-Meteo.com (CC BY 4.0); station data from ECCC.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend/scripts"), str(ROOT / "backend")]
import pandas as pd  # noqa: E402
import adaptive_air as air  # noqa: E402
import adaptive_rain as ar  # noqa: E402
import snow_depth as sd  # noqa: E402
import snow_phase as sp  # noqa: E402
from wxc import consensus as cs  # noqa: E402

RULES = ("H0", "H1", "H2")
FALLING = "Rain|Drizzle|Snow|Ice P|Hail|Shower"


def reports(cid):
    rows = [f["properties"] for p in sorted((air.hf.CACHE / "eccc").glob(f"hourly_{cid}_*")) for f in air.read(p)["features"]]
    s = pd.Series([r["WEATHER_ENG_DESC"] or "" for r in rows], index=pd.to_datetime([r["UTC_DATE"][:16] for r in rows]))
    return s[~s.index.duplicated()].sort_index().str.contains(FALLING).astype(float)


def hourly(cid, lead):
    parts = {}
    for w in sd.WINTERS:
        for m in sd.POOL:
            p = sd.prev_path(cid, w, m)
            if p.exists():
                h = json.loads(p.read_text())["hourly"]
                if v := h.get(f"precipitation_previous_day{lead}"):
                    parts.setdefault(m, []).append(pd.Series(v, pd.to_datetime(h["time"]), dtype=float))
    return pd.DataFrame({m: pd.concat(v).groupby(level=0).last() for m, v in parts.items()})


def shares(vote, error):
    w = cs.apply_guardrails((1 / (error + cs.VOTE_PRIOR)).where(vote.notna()))
    return (vote * w).sum(axis=1).where(w.notna().any(axis=1))


def station(cid):
    wet, models = reports(cid), sd.load_models(cid)
    obs = sp.observations(cid).pcp if cid in sp.PLACES else sd.station_daily(cid).pcp
    out = []
    for lead in (1, 2, 3):
        F = hourly(cid, lead)
        o, vote = wet.reindex(F.index), (F >= 0.2).astype(float).where(F.notna())
        D = pd.DataFrame({m: x[lead]["pcp"] for m, x in models.items() if lead in x})
        D = D.reindex(pd.date_range(F.index.min(), F.index.max()).date)
        daily = cs._rain_errors(D, obs.reindex(D.index), lead)[1].reindex(columns=F.columns)
        day = pd.Index((F.index - pd.Timedelta(hours=6)).date)
        daily = daily.reindex(day).set_axis(F.index)
        d = pd.DataFrame({"H0": vote.mean(axis=1), "H1": shares(vote, daily),
                          "H2": shares(vote, air.known(vote.sub(o, axis=0) ** 2, lead)), "obs": o})
        out.append(d[d.index.month.isin((11, 12, 1, 2, 3))].dropna().assign(station=cid, lead=lead))
    return pd.concat(out)


if __name__ == "__main__":
    kept = pd.read_csv(sd.OUT / "stations.csv", dtype={"climate_id": str}).query("kept").climate_id
    dev = (sd.TERRACE_A,)
    with ProcessPoolExecutor(4) as pool:
        x = pd.concat(pool.map(station, dev if "--dev" in sys.argv else [c for c in kept if c not in (*dev, sd.KITIMAT)]))
    names = sd.bc_stations()
    b = {p: (x[p] - x.obs) ** 2 for p in RULES}
    right = {p: ((x[p] >= 0.5) == (x.obs == 1)).mean() for p in RULES}
    lines = ["# Hourly chance of rain by track record", "", "Pre-registered 23 Dec 2026 in `docs/ALGORITHM.md`. "
             f"Two winters, leads 1 to 3, {len(x):,} station-hours, wet {x.obs.mean():.0%}.", "",
             "| Rule | Brier (lower is better) | Average chance said | Right side of 50% | Change, 95% interval | Worst station | Verdict |",
             "|---|---:|---:|---:|---|---:|---|"]
    for p in RULES:
        d = b[p] - b["H0"]
        lo, hi = ar.interval(d.reset_index(drop=True), pd.Series(x.index)) if p != "H0" else (0, 0)
        worst = d.groupby(x.station).mean().max()
        ok = hi < 0 and worst <= 0.003 and right[p] >= right["H0"] - 0.005
        lines.append(f"| {p} | {b[p].mean():.4f} | {x[p].mean():.0%} | {right[p]:.1%} | {d.mean():+.4f} ({lo:+.4f} to {hi:+.4f}) | "
                     f"{worst:+.4f} | {'live' if p == 'H0' else 'PASS' if ok else 'FAIL'} |")
    lines += ["", "| Station | H0 | H1 | H2 |", "|---|---:|---:|---:|"]
    for c in x.station.unique():
        lines.append(f"| {names[c]['STATION_NAME'].title() if c in names else c} | " + " | ".join(f"{b[p][x.station == c].mean():.4f}" for p in RULES) + " |")
    text = "\n".join(lines + ["", "Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server "
                              "End-use Licence of Environment and Climate Change Canada.", ""])
    print(text)
    if "--dev" not in sys.argv:
        (ar.OUT / "hourly.md").write_text(text)
