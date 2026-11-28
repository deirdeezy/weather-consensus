"""Tune on 2023, test on Jan 2024 to Nov 2026. Writes CSVs used by the report."""
import sys, itertools, json
sys.path.insert(0, sys.argv[3]); sys.argv = sys.argv[:3]
import numpy as np, pandas as pd
import cv

W = cv.W
fg = pd.read_pickle(f"{W}/fg.pkl")
LAPSE = {"T": -0.0065, "Td": -0.0020}
base = fg["forest"]; z0 = cv.STN["forest"][2]
cheap = {}
for s_ in cv.NAMES:
    f = base.copy(); dz = cv.STN[s_][2] - z0
    f["T"] = base["T"] + LAPSE["T"] * dz; f["Td"] = base["Td"] + LAPSE["Td"] * dz
    cheap[s_] = f
fg = cheap
P = "c_"
TUNE = ("2023-01-01", "2023-12-31"); TEST = ("2024-01-01", "2026-11-27 23:00")
pd.set_option("display.width", 250)


def wmean(sc, col):
    return (sc[col] * sc.n).sum() / sc.n.sum()


best = {}
for var in ("T", "Td"):
    preps = {om: cv.prepare(var, "real", fg, offmode=om) for om in ("net", "none")}
    out = []
    for om, L, H, e2, kap in itertools.product(("net", "none"), [3, 6, 12, 25, 50, 100], [50, 150, 500],
                                               [0.02, 0.05, 0.15, 0.4, 1.0], [0, 1]):
        sc = cv.score(cv.run(preps[om], L, H, e2, kap), methods=("fg", "blend"), period=TUNE)
        out.append(dict(var=var, off=om, L=L, H=H, eps2=e2, kappa=kap, mae=wmean(sc, "blend")))
    t = pd.DataFrame(out).sort_values("mae")
    t.to_csv(f"{W}/{P}tune_{var}.csv", index=False)
    print(var, "best 8 on 2023:\n", t.head(8).round(3).to_string())
    for om in ("net", "none"):
        print(var, om, "best", t[t.off == om].head(1).round(3).to_dict("records"))
    best[var] = t.iloc[0].to_dict()
json.dump(best, open(f"{W}/{P}best.json", "w"), indent=1, default=float)

results = {}
for var in ("T", "Td"):
    b = best[var]
    for lagname in ("real", "fresh"):
        prep = cv.prepare(var, lagname, fg, offmode=b["off"])
        res = cv.run(prep, b["L"], b["H"], b["eps2"], b["kappa"])
        results[(var, lagname)] = res
        pd.to_pickle(res, f"{W}/{P}res_{var}_{lagname}.pkl")
        if lagname == "real":
            st = pd.DataFrame(prep["_full"]["stats"]).T
            st.to_csv(f"{W}/{P}qc_{var}.csv")
            print(var, "QC stats (all stations together, 2023-2026):\n", st.to_string())
        for nm, by in (("all", None), ("season", cv.season), ("tod", cv.tod)):
            sc = cv.score(res, period=TEST, by=by)
            sc.to_csv(f"{W}/{P}score_{var}_{lagname}_{nm}.csv", index=False)
            # also without 'current' so Forest Ave counts as a target
            sc2 = cv.score(res, methods=("nearest", "average", "fg", "blend", "blend_off"), period=TEST, by=by)
            sc2.to_csv(f"{W}/{P}score_{var}_{lagname}_{nm}_nocurrent.csv", index=False)
            if nm == "all":
                print(f"\n{var} {lagname} TEST per station (common hours incl. current):\n", sc.round(2).to_string())
                print(f"\n{var} {lagname} TEST per station (without current):\n", sc2.round(2).to_string())

# Humidity from blended T and Td vs observed, where both exist (real latency)
def rh(T, Td):
    a, bb = 17.625, 243.04
    return 100 * np.exp(a * Td / (bb + Td) - a * T / (bb + T))

rows = []
for t in results[("Td", "real")]:
    if t not in results[("T", "real")]:
        continue
    dT = results[("T", "real")][t].loc[TEST[0]:TEST[1]]; dD = results[("Td", "real")][t].loc[TEST[0]:TEST[1]]
    obs = rh(dT.truth, dD.truth.clip(upper=dT.truth))
    row = dict(station=t)
    for m in ("nearest", "average", "fg", "blend", "current"):
        if dT[m].notna().any() and dD[m].notna().any():
            est = rh(dT[m], np.minimum(dD[m], dT[m]))
            e = (est - obs).abs().dropna()
            row[m] = e.mean(); row[m + "_n"] = len(e)
    rows.append(row)
print("\nRH miss (% points), real latency, test period:\n", pd.DataFrame(rows).round(2).to_string())
pd.DataFrame(rows).to_csv(f"{W}/{P}rh_real.csv", index=False)
