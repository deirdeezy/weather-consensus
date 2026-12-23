"""Rain amount and chance of rain weighted by track record (docs/ALGORITHM.md, 23 Dec 2026).

    uv run python backend/scripts/adaptive_rain.py [--dev]
Weather data by Open-Meteo.com (CC BY 4.0); station data from ECCC.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend/scripts"), str(ROOT / "backend")]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import snow_depth as sd  # noqa: E402
import snow_phase as sp  # noqa: E402
from wxc import consensus as cs  # noqa: E402

OUT = ROOT / "docs/research/adaptive_rain"
CUT, SHRINK, RATE_DAYS = 2.0, 5, 120


def total(x, lead, days=RATE_DAYS, least=1):
    return x.shift(lead + 1).rolling(days, min_periods=least).sum()


def mix(F, error, cut=None):
    raw = (1 / error).where(F.notna())
    if cut:
        raw = raw.where(error.le(cut * error.where(F.notna()).median(axis=1), axis=0))
    w = cs.apply_guardrails(raw.div(raw.sum(axis=1), axis=0))
    return (F * w).sum(axis=1).where(w.notna().any(axis=1))


def trim(A, temp, obs, lead):
    """The live rain correction (consensus.rain_trim_stats), all days at once."""
    ok = (A < 15) & (temp > 1) & obs.notna() & A.notna()
    f = (total(obs.where(ok), lead) + 30) / (total(A.where(ok), lead) + 30)
    f = f.clip(0.5, 1).where(total(ok.astype(float), lead) >= 20, 1.0)
    r, c = ((15 - A) / 10).clip(0, 1), ((temp - 1) / 2).clip(0, 1).fillna(0)
    return A * (1 - (1 - f) * r * c)


def candidates(F, temp, obs, lead):
    miss = F.sub(obs, axis=0)
    square = cs._trailing(miss ** 2, lead, cs.WEIGHT_DAYS, 20)
    out = {"A0": cs.precip_consensus(F, obs, lead).consensus, "B1": mix(F, square), "B2": mix(F, square, CUT)}
    out = {k: trim(v, temp, obs, lead) for k, v in out.items()}
    vote = (F >= cs.WET_MM).astype(float).where(F.notna())
    wet = (obs >= cs.WET_MM).astype(float).where(obs.notna())
    brier = lambda P: cs._trailing(P.sub(wet, axis=0) ** 2, lead, cs.WEIGHT_DAYS, 20)
    base = cs._trailing(wet, lead, RATE_DAYS, 20)
    pairs = vote.notna().mul(wet.notna(), axis=0)

    def rate(call):
        said = (vote == call) & pairs
        hits = total(said.astype(float).mul(wet.fillna(0), axis=0), lead, least=20)
        return hits.add(SHRINK * base, axis=0) / (total(said.astype(float), lead, least=20) + SHRINK)

    own = rate(1).where(vote == 1, rate(0)).where(vote.notna())
    out["C0"], out["C1"] = vote.mean(axis=1), mix(vote, brier(vote) + 0.02)
    out["C5"] = (out["C0"] + mix(own, brier(own))) / 2
    return pd.DataFrame(out)


def station(cid):
    models = sd.load_kitimat_models(sd.CACHE.parent) if cid == sd.KITIMAT else sd.load_models(cid)
    obs = (sp.observations(cid) if cid in sp.PLACES else sd.station_daily(cid)).pcp
    days = pd.date_range(*sd.FETCH_SPAN).date
    obs, out = obs.reindex(days), []
    for lead in (1, 2, 3):
        get = lambda f: pd.DataFrame({m: x[lead][f] for m, x in models.items() if lead in x}).reindex(days)
        d = candidates(get("pcp"), ((get("tmax") + get("tmin")) / 2).median(axis=1), obs, lead)
        d["obs"], d["lead"], d["station"], d["date"] = obs, lead, cid, days
        out.append(d[[x.month in (11, 12, 1, 2, 3) for x in days]])
    return pd.concat(out)


def interval(diff, dates, draws=1000):
    g = diff.groupby(pd.to_datetime(dates).dt.to_period("W").astype(str)).agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(0).integers(0, len(g), (draws, len(g)))
    return np.percentile(g[pick, 0].sum(axis=1) / g[pick, 1].sum(axis=1), [2.5, 97.5])


def report(rows):
    names = sd.bc_stations()
    label = lambda c: names[c]["STATION_NAME"].title() if c in names else c
    lines = ["# Rain amount and chance of rain by track record", "",
             "Pre-registered 23 Dec 2026 in `docs/ALGORITHM.md`. Two winters, leads 1 to 3.", ""]
    x = rows.dropna(subset=["A0", "B1", "B2", "obs"])
    err = {p: (x[p] - x.obs).abs() for p in ("A0", "B1", "B2")}
    big, ratio = x.obs >= 10, {p: x[p].sum() / x.obs.sum() for p in err}
    lines += [f"## Amount ({len(x):,} station-days)", "", "| Rule | Miss, all days | 10 mm or more fell | Forecast over gauge | Change, 95% interval | Worst station | Verdict |",
              "|---|---:|---:|---:|---|---:|---|"]
    ship = {}
    for p in err:
        d = err[p] - err["A0"]
        lo, hi = interval(d, x.date) if p != "A0" else (0, 0)
        worst = d.groupby(x.station).mean().max()
        ok = hi < 0 and d[big].mean() <= 0.1 and worst <= 0.1 and abs(ratio[p] - 1) <= abs(ratio["A0"] - 1)
        ship[p] = err[p].mean() if ok else None
        lines.append(f"| {p} | {err[p].mean():.3f} mm ({err[p].mean() / 25.4:.3f} in) | {err[p][big].mean():.2f} mm | {ratio[p]:.3f} | "
                     f"{d.mean():+.3f} ({lo:+.3f} to {hi:+.3f}) | {worst:+.3f} | {'live' if p == 'A0' else 'PASS' if ok else 'FAIL'} |")
    y = rows.dropna(subset=["C0", "C1", "C5", "obs"])
    wet = y.obs >= cs.WET_MM
    b = {p: (y[p] - wet) ** 2 for p in ("C0", "C1", "C5")}
    right = {p: ((y[p] >= 0.5) == wet).mean() for p in b}
    lines += ["", f"## Chance ({len(y):,} station-days, wet {wet.mean():.0%})", "",
              "| Rule | Brier (lower is better) | Average chance said | Right side of 50% | Change, 95% interval | Worst station | Verdict |",
              "|---|---:|---:|---:|---|---:|---|"]
    for p in b:
        d = b[p] - b["C0"]
        lo, hi = interval(d, y.date) if p != "C0" else (0, 0)
        worst = d.groupby(y.station).mean().max()
        ok = hi < 0 and worst <= 0.005 and right[p] >= right["C0"] - 0.005
        ship[p] = b[p].mean() if ok else None
        lines.append(f"| {p} | {b[p].mean():.4f} | {y[p].mean():.0%} | {right[p]:.1%} | {d.mean():+.4f} ({lo:+.4f} to {hi:+.4f}) | "
                     f"{worst:+.4f} | {'live' if p == 'C0' else 'PASS' if ok else 'FAIL'} |")
    best = lambda ps: min((p for p in ps if ship[p] is not None), key=ship.get, default="nothing")
    lines[3:3] = [f"**Ships: amount {best(('B1', 'B2'))}, chance {best(('C1', 'C5'))}.**", ""]
    lines += ["", "| Station | Amount A0 | B1 | B2 | Brier C0 | C1 | C5 |", "|---|---:|---:|---:|---:|---:|---:|"]
    for c in rows.station.unique():
        lines.append(f"| {label(c)} | " + " | ".join(f"{err[p][x.station == c].mean():.2f}" for p in err) + " | "
                     + " | ".join(f"{b[p][y.station == c].mean():.4f}" for p in b) + " |")
    return "\n".join(lines + ["", "Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the "
                              "Data Server End-use Licence of Environment and Climate Change Canada.", ""])


if __name__ == "__main__":
    dev = (sd.TERRACE_A, sd.KITIMAT)
    kept = pd.read_csv(sd.OUT / "stations.csv", dtype={"climate_id": str}).query("kept").climate_id
    text = report(pd.concat(station(c) for c in (dev if "--dev" in sys.argv else [c for c in kept if c not in dev])))
    print(text)
    if "--dev" not in sys.argv:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "results.md").write_text(text)
