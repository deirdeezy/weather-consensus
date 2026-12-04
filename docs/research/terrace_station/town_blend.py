"""To-do #71: Terrace town-point blend, scored exactly as pre-registered in
REPORT.md section 8 (committed before this script was run).

    uv run python docs/research/terrace_station/town_fetch.py   # inputs, once
    uv run python docs/research/terrace_station/town_blend.py

Reads data/cache/terrace/ only. Prints aggregates only (no station values).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import certainty as cert  # noqa: E402
from wxc import consensus as cs  # noqa: E402
from wxc.daily import hourly_to_daily, previous_runs_daily  # noqa: E402
from wxc.eccc import parse_daily  # noqa: E402

D = ROOT / "data" / "cache" / "terrace"
POOL = json.loads((ROOT / "config" / "sources.json").read_text())["deterministic_pool"]
EVAL_FROM, EVAL_TO = pd.Timestamp("2026-01-01").date(), pd.Timestamp("2026-12-01").date()
GAP = 0.063          # rule 2, section 7
MIN_BIN_DAYS = 100
TIE = 0.02
SIMPLER = ["a", "c", "b"]


def load_json(p):
    return json.loads(p.read_text())


def correction():
    """Section 8.2: monthly spot gap at Forest Ave plus the 30-day hourly-mean smoothing."""
    daily = parse_daily(load_json(D / "forest_daily.json"))
    h = pd.DataFrame([f["properties"] for f in load_json(D / "forest_hourly.json")["features"]])
    spot = hourly_to_daily(pd.to_datetime(h.UTC_DATE).dt.tz_localize(None), h.TEMP)
    j = daily.join(spot, rsuffix="_s", how="inner").dropna(subset=["tmax", "tmin", "tmax_s", "tmin_s"])
    j["gmax"], j["gmin"] = j.tmax - j.tmax_s, j.tmin - j.tmin_s
    month = pd.to_datetime(pd.Index(j.index)).month
    g = j.groupby(month)[["gmax", "gmin"]].agg(["mean", "count"])
    allm = j[["gmax", "gmin"]].mean()
    gs = {}
    for m in range(1, 13):
        ok = m in g.index and g.loc[m, ("gmax", "count")] >= 20
        gs[m] = (g.loc[m, ("gmax", "mean")] if ok else allm.gmax, g.loc[m, ("gmin", "mean")] if ok else allm.gmin)
    s = pd.DataFrame([f["properties"] for f in load_json(D / "forest_swob30.json")["features"]])
    s["t"] = pd.to_datetime(s["date_tm-value"]).dt.tz_localize(None)
    s = s[s.t.dt.minute == 0]
    s = s[s.avg_air_temp_pst1hr.notna() & s.air_temp.notna()]
    sp = hourly_to_daily(s.t, s.air_temp)
    av = hourly_to_daily(s.t - pd.Timedelta(hours=1), s.avg_air_temp_pst1hr)
    k = sp.join(av, rsuffix="_a", how="inner").dropna()
    dx_max, dx_min = (k.tmax - k.tmax_a).mean(), (k.tmin_a - k.tmin).mean()
    info = {"forest_days": len(j), "gs_all": (round(allm.gmax, 3), round(allm.gmin, 3)),
            "gs_month": {m: (round(a, 3), round(b, 3)) for m, (a, b) in gs.items()},
            "swob_days": len(k), "dx_max": round(dx_max, 3), "dx_min": round(dx_min, 3)}
    return gs, dx_max, dx_min, info


def town_truth(gs, dx_max, dx_min):
    e = pd.read_csv(D / "E300350.csv", usecols=["DATE_PST", "TEMP_MEAN"])
    E = hourly_to_daily(pd.to_datetime(e.DATE_PST) + pd.Timedelta(hours=7), e.TEMP_MEAN)
    m = pd.to_datetime(pd.Index(E.index)).month
    T = pd.DataFrame({"tmax": E.tmax + np.array([gs[x][0] for x in m]) + dx_max,
                      "tmin": E.tmin + np.array([gs[x][1] for x in m]) - dx_min}, index=E.index)
    return E, T


def models(folder):
    return {m: previous_runs_daily(load_json(D / folder / f"{m}.json")) for m in POOL}


def frame(ms, lead, var, dates):
    return pd.DataFrame({m: d[lead][var] for m, d in ms.items() if lead in d}).reindex(dates)


def weighted(F, W):
    Wm = W.where(F.notna())
    Wm = Wm.div(Wm.sum(axis=1), axis=0)
    has = Wm.notna().any(axis=1) & (Wm.sum(axis=1) > 0)
    c = (F * Wm).sum(axis=1).where(has)
    spread = np.sqrt((Wm * F.sub(c, axis=0).pow(2)).sum(axis=1)).where(has)
    return c, spread


def reliability(rows):
    A = pd.concat(rows)
    out, ok = [], True
    for var in ("tmax", "tmin"):
        a = A[A["var"] == var]
        t = a.groupby(pd.cut(a.p, [0, .5, .6, .7, .8, .9, 1.0]), observed=True).agg(
            days=("hit", "size"), said=("p", "mean"), came_true=("hit", "mean"))
        for b, x in t.iterrows():
            big = x.days >= MIN_BIN_DAYS
            good = abs(x.came_true - x.said) <= GAP
            ok &= bool(good or not big)
            out.append(f"  {var} {b}: {int(x.days)} days, said {x.said:.3f}, came true {x.came_true:.3f} "
                       f"({x.came_true - x.said:+.3f}){'' if not big else ' ok' if good else ' OUTSIDE'}")
    return ok, out


def main():
    gs, dx_max, dx_min, info = correction()
    print("Correction (section 8.2):", json.dumps(info))
    E, T = town_truth(gs, dx_max, dx_min)
    A = parse_daily(load_json(D / "daily_1068134.json"))
    Fa_all, Ft_all = models("prev"), models("prev_town")
    dates = pd.Index(sorted(set(A.index) | set(T.index)))
    res, rel_in, rel_A = [], {k: [] for k in "abc"}, {k: [] for k in "abc"}
    for var in ("tmax", "tmin"):
        for lead in range(1, 8):
            Fa, Ft = frame(Fa_all, lead, var, dates), frame(Ft_all, lead, var, dates)
            a_obs, t_obs = A[var].reindex(dates), T[var].reindex(dates)
            oa = cs.temperature_consensus(Fa, a_obs, lead)
            W = oa[[f"w_{m}" for m in Fa.columns]].set_axis(Fa.columns, axis=1)
            W = W.reindex(columns=Ft.columns)
            P = Ft.mean(axis=1)
            ca, sa = weighted(Ft, W)
            off = cs._trailing(t_obs - a_obs, lead, cs.BIAS_DAYS, 10)
            cb, sb = oa.consensus + off, oa.spread
            b_town = cs._trailing(Ft.sub(t_obs, axis=0), lead, cs.BIAS_DAYS, 10)
            cc, sc = weighted(Ft - b_town, W)
            ev = pd.DataFrame({"T": t_obs, "A": a_obs, "P": P, "a": ca, "b": cb, "c": cc})
            ev = ev[(ev.index >= EVAL_FROM) & (ev.index <= EVAL_TO)].dropna(subset=["T", "P", "a", "b", "c"])
            r = {"var": var, "lead": lead, "n": len(ev)}
            for k in ("P", "a", "b", "c"):
                d = ev[k] - ev["T"]
                r[f"{k}_mae"], r[f"{k}_in2"], r[f"{k}_bias"] = d.abs().mean(), (d.abs() < cert.TOLERANCE_C).mean(), d.mean()
                dA = (ev[k] - ev["A"]).dropna()
                r[f"{k}_mae_A"] = dA.abs().mean()
            evo = pd.DataFrame({"o": a_obs, "c": oa.consensus, "eqw": Fa.mean(axis=1)})
            evo = evo[(evo.index >= EVAL_FROM) & (evo.index <= EVAL_TO)].dropna()
            r["OA_mae_A"], r["OA_in2_A"] = (evo.c - evo.o).abs().mean(), ((evo.c - evo.o).abs() < cert.TOLERANCE_C).mean()
            res.append(r)
            for k, c, s in (("a", ca, sa), ("b", cb, sb), ("c", cc, sc)):
                for truth, bucket in ((t_obs, rel_in), (a_obs, rel_A)):
                    mae = cs.consensus_trailing_mae(c, truth, lead)
                    p = cert.certainty(mae, s, cs.spread_reference(s, lead))
                    x = pd.DataFrame({"o": truth, "c": c, "p": p})
                    x = x[(x.index >= EVAL_FROM) & (x.index <= EVAL_TO)].dropna()
                    bucket[k].append(pd.DataFrame({"var": var, "p": x.p,
                                                   "hit": ((x.c - x.o).abs() < cert.TOLERANCE_C).astype(float)}))
    R = pd.DataFrame(res)
    pd.set_option("display.width", 250)
    print("\nAverage miss against town truth T (deg C), within 2 deg C, and bias (candidate minus T); "
          "scored", EVAL_FROM, "to", EVAL_TO)
    for var in ("tmax", "tmin"):
        t = R[R["var"] == var]
        print("==", var)
        print(t[["lead", "n", "P_mae", "a_mae", "b_mae", "c_mae", "P_in2", "a_in2", "b_in2", "c_in2",
                 "P_bias", "a_bias", "b_bias", "c_bias"]].round(3).to_string(index=False))
        print("   sanity, MAE against Terrace A:", "  ".join(
            f"{k} " + " ".join(f"{v:.2f}" for v in t[f"{k}_mae_A"]) for k in ("P", "a", "b", "c")))
        print("   Option A reference (airport consensus vs Terrace A): MAE",
              " ".join(f"{v:.3f}" for v in t.OA_mae_A), " within 2:", " ".join(f"{v:.2f}" for v in t.OA_in2_A))
    print("\nSelection rule (section 8.4):")
    eligible = []
    for k in ("a", "b", "c"):
        worse = R[R[f"{k}_mae"] > R["P_mae"]]
        mean = R[f"{k}_mae"].mean()
        print(f"  ({k}) mean MAE {mean:.3f} vs P {R['P_mae'].mean():.3f}; cells worse than P: "
              + ("none" if worse.empty else ", ".join(f"{w.var} day {w.lead}" for w in worse.itertuples())))
        if worse.empty:
            eligible.append((mean, k))
    chosen = None
    if eligible:
        best = min(eligible)[0]
        near = [k for m, k in eligible if m - best <= TIE]
        chosen = min(near, key=SIMPLER.index)
    print("  chosen:", f"({chosen})" if chosen else "none: Terrace keeps the plain average")
    for k in ("a", "b", "c"):
        ok, lines = reliability(rel_in[k])
        okA, linesA = reliability(rel_A[k])
        tag = " <- chosen" if k == chosen else ""
        print(f"\nCertainty reliability ({k}){tag}, against town truth T, leads 1 to 7: {'PASS' if ok else 'FAIL'}")
        print("\n".join(lines))
        print(f"  sanity against Terrace A: {'PASS' if okA else 'FAIL'}")
        print("\n".join(linesA))


if __name__ == "__main__":
    main()
