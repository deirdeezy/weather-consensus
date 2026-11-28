"""Rain-or-snow now (wet hour) hide-a-station test, wind exposure, level-1 QC rates for all stations."""
import sys
sys.path.insert(0, sys.argv[3])
import numpy as np, pandas as pd
import cv

W = sys.argv[2]
A = cv.A
fg = pd.read_pickle(f"{W}/fg.pkl")
WET = 0.2  # mm in the hour


def clean_p(s):
    return s.where((s >= 0) & (s <= 60))


P = {s: clean_p(A[(s, "P")]) for s in ("forest", "kitpark", "onion")}
for s, v in P.items():
    print(s, "P hours", int(v.notna().sum()), "wet share", round((v >= WET).mean(), 3),
          "values", sorted(v.dropna().unique())[:8])


def cont(pred, obs):
    m = pred.notna() & obs.notna()
    p, o = pred[m].astype(bool), obs[m].astype(bool)
    h = int((p & o).sum()); fa = int((p & ~o).sum()); mi = int((~p & o).sum()); cn = int((~p & ~o).sum())
    return dict(n=int(m.sum()), wet=h + mi, hit=h, false_alarm=fa, miss=mi,
                POD=h / (h + mi) if h + mi else np.nan,
                FAR=fa / (h + fa) if h + fa else np.nan,
                POFD=fa / (fa + cn) if fa + cn else np.nan)


rows = []
for target, nb in (("forest", "kitpark"), ("kitpark", "forest")):
    obs = (P[target] >= WET).where(P[target].notna())
    g_real = (P[nb].shift(cv.LAG_REAL[nb]) >= WET).where(P[nb].shift(cv.LAG_REAL[nb]).notna())
    g_fresh = (P[nb] >= WET).where(P[nb].notna())
    f = fg[target]
    fgwet = (f["Pwet"] >= 0.5).where(f["Pwet"].notna())
    meths = {
        "first guess (half the models wet)": fgwet,
        f"{nb} gauge, real latency": g_real,
        f"{nb} gauge, current hour": g_fresh,
        "sensor first, model if none": g_real.where(g_real.notna(), fgwet),
        "sensor or model": (g_real.fillna(False).astype(bool) | fgwet.fillna(False).astype(bool)).where(fgwet.notna()),
        "sensor and model": (g_real.fillna(False).astype(bool) & fgwet.fillna(False).astype(bool)).where(fgwet.notna() & g_real.notna()),
    }
    common = obs.notna()
    for m in meths.values():
        common &= m.notna()
    for name, pr in meths.items():
        for grp, fn in (("all", None), ("season", cv.season), ("time of day", cv.tod)):
            if fn is None:
                rows.append(dict(target=target, method=name, group="all", **cont(pr[common], obs[common])))
            else:
                lab = pd.Series(fn(obs.index), index=obs.index)
                for k in lab.unique():
                    mm = common & (lab == k)
                    rows.append(dict(target=target, method=name, group=k, **cont(pr[mm], obs[mm])))
R = pd.DataFrame(rows)
R.to_csv(f"{W}/precip_results.csv", index=False)
pd.set_option("display.width", 250)
print(R[R.group == "all"].round(3).to_string())
print(R[(R.method.str.contains("sensor first")) & (R.group != "all")].round(3).to_string())

# Wind exposure
print("\nWIND (km/h), 2023-01 to 2026-11")
wr = []
for s in ["forest", "whitesail", "riverlodge", "industrial", "haulrd", "yachtclub", "haisla", "kitpark", "terrace_sms", "terrace_bcws", "onion"]:
    v = A[(s, "WS")]
    v = v.where((v >= 0) & (v < 200))
    wr.append(dict(station=s, hours=int(v.notna().sum()), mean=v.mean(), p90=v.quantile(0.9),
                   calm_lt2=(v < 2).mean(), ge20=(v >= 20).mean()))
print(pd.DataFrame(wr).round(3).to_string())
pd.DataFrame(wr).to_csv(f"{W}/wind_exposure.csv", index=False)

# Level-1 checks for the stations outside the Kitimat test (Terrace, Lakelse area)
print("\nLEVEL 1 checks, temperature, all hours")
q = []
for s in ["terrace_sms", "terrace_bcws", "onion"]:
    O = A[(s, "T")]
    f = cv.level1(O, O.rolling(6, min_periods=1).mean() * 0 + 5, "T")  # no first guess here: stuck test uses a flat stand-in
    rep = int(O.notna().sum())
    q.append(dict(station=s, reported=rep, possible=len(O), **{k: int(v.sum()) for k, v in f.items() if k != "stuck"}))
print(pd.DataFrame(q).to_string())
