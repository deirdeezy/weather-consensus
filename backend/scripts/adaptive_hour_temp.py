"""Hourly temperature with the full method against a plain average (docs/ALGORITHM.md, 23 Dec 2026).

    WXC_HISTORY=<folder of history_fetch.py> uv run python backend/scripts/adaptive_hour_temp.py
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


def hourly(cid, lead):
    parts = {}
    for w in sd.WINTERS:
        for m in sd.POOL:
            p = sd.prev_path(cid, w, m)
            if p.exists():
                h = json.loads(p.read_text())["hourly"]
                if v := h.get(f"temperature_2m_previous_day{lead}"):
                    parts.setdefault(m, []).append(pd.Series(v, pd.to_datetime(h["time"]), dtype=float))
    return pd.DataFrame({m: pd.concat(v).groupby(level=0).last() for m, v in parts.items()}).asfreq("h")


def station(cid):
    T, models = air.truth(cid, "TEMP"), sd.load_models(cid)
    days = sp.observations(cid) if cid in sp.PLACES else sd.station_daily(cid)
    out = []
    for lead in (1, 2, 3):
        F = hourly(cid, lead)
        o = T.reindex(F.index)
        E = F.sub(o, axis=0)
        # hourly.hourly_habit: same UTC hour, the 30 days known at issue time, 10 at least
        bias = pd.concat([E[E.index.hour == h].shift(lead + 1).rolling(30, min_periods=10).mean() for h in range(24)]).sort_index()
        errors = []
        for var in ("tmax", "tmin"):
            D = pd.DataFrame({m: x[lead][var] for m, x in models.items() if lead in x})
            D = D.reindex(pd.date_range(F.index.min(), F.index.max()).date)
            e = D.sub(days[var].reindex(D.index), axis=0)
            errors.append(cs._trailing((e - cs._trailing(e, lead, cs.BIAS_DAYS, 10)) ** 2, lead, cs.WEIGHT_DAYS, 20))
        error = ((errors[0] + errors[1]) / 2).reindex(pd.Index((F.index - pd.Timedelta(hours=6)).date)).set_axis(F.index)
        G = F - bias
        w = cs.apply_guardrails((1 / error).where(G.notna()))
        d = pd.DataFrame({"T0": F.mean(axis=1), "T1": (G * w).sum(axis=1).where(w.notna().any(axis=1)), "obs": o})
        out.append(d[d.index.month.isin((11, 12, 1, 2, 3))].dropna().assign(station=cid, lead=lead))
    return pd.concat(out)


if __name__ == "__main__":
    kept = pd.read_csv(sd.OUT / "stations.csv", dtype={"climate_id": str}).query("kept").climate_id
    with ProcessPoolExecutor(4) as pool:
        x = pd.concat(pool.map(station, [c for c in kept if c != sd.KITIMAT]))
    names = sd.bc_stations()
    a = {p: (x[p] - x.obs).abs() for p in ("T0", "T1")}
    d = a["T1"] - a["T0"]
    lo, hi = ar.interval(d.reset_index(drop=True), pd.Series(x.index))
    by, cold = d.groupby(x.station).mean(), x.obs <= 0
    ok = hi < 0 and by.max() <= 0.05 and d[cold].mean() <= 0
    f = lambda v: f"{v:.2f} °C ({v * 1.8:.2f} °F)"
    lines = ["# Hourly temperature: plain average against the full method", "",
             f"Pre-registered 23 Dec 2026 in `docs/ALGORITHM.md`. Two winters, leads 1 to 3, {len(x):,} station-hours.", "",
             f"**{'PASS: T1 ships.' if ok else 'FAIL.'}** Change {d.mean():+.3f} °C (95% interval {lo:+.3f} to {hi:+.3f}).", "",
             "| | Plain average (T0) | Full method (T1) |", "|---|---:|---:|",
             f"| All hours | {f(a['T0'].mean())} | {f(a['T1'].mean())} |",
             f"| At 0 °C (32 °F) or below | {f(a['T0'][cold].mean())} | {f(a['T1'][cold].mean())} |"]
    lines += [f"| Day {L} | {f(a['T0'][x.lead == L].mean())} | {f(a['T1'][x.lead == L].mean())} |" for L in (1, 2, 3)]
    for c in x.station.unique():
        lines.append(f"| {names[c]['STATION_NAME'].title() if c in names else c} | {f(a['T0'][x.station == c].mean())} | {f(a['T1'][x.station == c].mean())} |")
    text = "\n".join(lines + ["", "Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server "
                              "End-use Licence of Environment and Climate Change Canada.", ""])
    print(text)
    air.OUT.mkdir(parents=True, exist_ok=True)
    (air.OUT / "temperature.md").write_text(text)
