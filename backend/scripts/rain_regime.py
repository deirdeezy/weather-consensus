"""Rain and snow water corrected by kind of day, rule W against the live rule (docs/ALGORITHM.md, 23 Dec 2026).

    uv run python backend/scripts/rain_regime.py
Weather data by Open-Meteo.com (CC BY 4.0); station data from ECCC.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend/scripts"), str(ROOT / "backend")]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import adaptive_rain as ar  # noqa: E402
import backtest as bt  # noqa: E402
import rain_amount as ra  # noqa: E402
from wxc import consensus as cs  # noqa: E402

OUT = ROOT / "docs/research/rain_regime"
JUDGED, OWN = ["squamish", "powell-river", "victoria", "vancouver", "ottawa"], ["kitimat", "terrace"]
PRIOR_MM, LEAST, DAYS = 100.0, 15, 120


def factor(A, gauge, kind, lead, low, high):
    ok = kind & gauge.notna() & A.notna()
    f = (ar.total(gauge.where(ok), lead, DAYS) + PRIOR_MM) / (ar.total(A.where(ok), lead, DAYS) + PRIOR_MM)
    return f.clip(low, high).where(ar.total(ok.astype(float), lead, DAYS) >= LEAST, 1.0)


def rule_w(A, temp, gauge, lead):
    mild, cold = factor(A, gauge, temp > 1, lead, 0.5, 1.0), factor(A, gauge, temp <= 1, lead, 1.0, 1.5)
    share = (temp / 2).clip(0, 1)
    return A * (mild * share + cold * (1 - share)).fillna(1.0)


def place(name):
    obs, models = ra.inputs(name, False)
    days = pd.date_range(max(obs.index.min(), min(d.index.min() for m in models.values() for d in m.values())),
                         obs.index.max()).date
    gauge, out = obs.pcp.reindex(days), []
    for lead in range(1, 6):
        F, hi, lo = (bt.frame(models, lead, v, days) for v in ("pcp", "tmax", "tmin"))
        temp = ((hi + lo) / 2).median(axis=1)
        A = ar.mix(F, cs._trailing(F.sub(gauge, axis=0) ** 2, lead, cs.WEIGHT_DAYS, 20), ar.CUT)
        out.append(pd.DataFrame({"live": ar.trim(A, temp, gauge, lead), "W": rule_w(A, temp, gauge, lead), "temp": temp,
                                 "obs": gauge, "date": pd.to_datetime(days), "lead": lead, "place": name}))
    return pd.concat(out).query("date >= '2025-10-01'").dropna(subset=["live", "W", "obs"])


def numbers(x, p):
    e, said, fell = x[p] - x.obs, x[p] >= 20, x.obs >= 20
    return {"miss": e.abs().mean(), "rms": (e ** 2).mean() ** 0.5, "ratio": x[p].sum() / x.obs.sum(), "said20": e[said].mean(),
            "cold": e.abs()[x.temp <= 1].mean(), "hit20": (said & fell).sum() / (said | fell).sum(), "fell20": e.abs()[fell].mean()}


def main():
    rows = pd.concat(place(n) for n in JUDGED + OWN)
    x = rows[rows.place.isin(JUDGED)]
    a, b = numbers(x, "live"), numbers(x, "W")
    by = {n: (numbers(g, "live"), numbers(g, "W")) for n, g in rows.groupby("place", sort=False)}
    d = (x.W - x.obs).abs() - (x.live - x.obs).abs()
    g = d.groupby((x.date - pd.Timestamp("2025-10-01")).dt.days // 7).agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(0).integers(0, len(g), (1000, len(g)))
    lo, hi = np.percentile(g[pick, 0].sum(1) / g[pick, 1].sum(1), [2.5, 97.5])
    marks = {"1 closer": b["miss"] <= 0.98 * a["miss"] and hi < 0, "2 root mean square": b["rms"] <= a["rms"],
             "3 no place hurt": all(by[n][1]["miss"] <= 1.02 * by[n][0]["miss"] for n in JUDGED),
             "4 lean when we say 20 mm": abs(b["said20"]) <= abs(a["said20"]), "5 cold days": b["cold"] <= 1.02 * a["cold"],
             "6 hits at 20 mm": b["hit20"] >= a["hit20"] - 0.02, "7 Kitimat and Terrace": all(by[n][1]["miss"] <= by[n][0]["miss"] for n in OWN)}
    names = {"miss": "Average miss, mm", "rms": "Root mean square, mm", "ratio": "Forecast over gauge", "said20": "Lean when we say 20 mm or more, mm",
             "cold": "Miss at or below 1 deg C, mm", "hit20": "Hit score at 20 mm", "fell20": "Miss when 20 mm or more fell, mm (report only)"}
    lines = ["# Rain and snow water by kind of day", "", f"**{'PASS' if all(marks.values()) else 'FAIL'}.** Pre-registered 23 Dec 2026 in `docs/ALGORITHM.md`. "
             f"{len(x):,} forecasts at five places, leads 1 to 5. Change in average miss {d.mean():+.3f} mm (95% interval {lo:+.3f} to {hi:+.3f}).", "",
             *[f"- {k}: {'PASS' if v else 'FAIL'}" for k, v in marks.items()], "", "| | Live | W |", "|---|---:|---:|",
             *[f"| {t} | {a[k]:.3f} | {b[k]:.3f} |" for k, t in names.items()], "",
             "| Place | Miss, live | Miss, W | Over gauge, live | W |", "|---|---:|---:|---:|---:|",
             *[f"| {n} | {p['miss']:.3f} | {q['miss']:.3f} | {p['ratio']:.2f} | {q['ratio']:.2f} |" for n, (p, q) in by.items()], "",
             "Weather data by Open-Meteo.com (CC BY 4.0). Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
