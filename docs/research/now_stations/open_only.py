"""Production configuration: open stations only (Forest Ave + 6 BC air), first guess =
the place's (Forest Ave point) 5-model mean shifted for height. Temperature: blend with
the 2023-tuned settings. Dew point: plain average of the others. Test Jan 2024 to Nov 2026."""
import sys
sys.path.insert(0, sys.argv[3]); sys.argv = sys.argv[:3]
import numpy as np, pandas as pd
import cv
OPEN = ["forest", "whitesail", "riverlodge", "industrial", "haulrd", "yachtclub", "haisla"]
fg = pd.read_pickle(f"{cv.W}/fg.pkl")
base = fg["forest"]; z0 = cv.STN["forest"][2]
ch = {}
for s in cv.NAMES:
    f = base.copy(); dz = cv.STN[s][2] - z0
    f["T"] = base["T"] - 0.0065 * dz; f["Td"] = base["Td"] - 0.002 * dz; ch[s] = f
TEST = ("2024-01-01", "2026-11-27 23:00"); TUNE = ("2023-01-01", "2023-12-31")
def wm(sc, c): return round((sc[c] * sc.n).sum() / sc.n.sum(), 3)
for lag in ("real", "fresh"):
    prep = cv.prepare("T", lag, ch, stations=OPEN, offmode="none")
    if lag == "real":
        for L, e in ((25, 0.05), (25, 0.15), (50, 0.05), (12, 0.05)):
            sc = cv.score(cv.run(prep, L, 500, e, 1), methods=("fg", "blend"), period=TUNE)
            print("tune2023 L", L, "eps2", e, wm(sc, "blend"))
    res = cv.run(prep, 25, 500, 0.05, 1)
    sc = cv.score(res, period=TEST); sc2 = cv.score(res, methods=("nearest","average","fg","blend","blend_off"), period=TEST)
    print("\nT", lag, "per station:\n", sc.round(2).to_string(index=False))
    print("T", lag, "all 7 (no current):", {c: wm(sc2, c) for c in ("nearest","average","fg","blend","blend_off","blend_w2")})
    nf = sc[sc.station != "forest"]
    print("T", lag, "6 non-forest:", {c: wm(nf, c) for c in ("current","nearest","average","fg","blend","current_w2","blend_w2")})
    for nm, by in (("season", cv.season), ("tod", cv.tod)):
        s3 = cv.score(res, methods=("nearest","average","fg","blend"), period=TEST, by=by)
        print(lag, nm, s3.groupby("group").apply(lambda d: pd.Series({c: wm(d, c) for c in ("blend","average","nearest","fg")} | {"n": int(d.n.sum())})).to_string())
    pd.to_pickle(res, f"{cv.W}/open_T_{lag}.pkl")
# dew point: plain average of the others vs Forest only
prepD = cv.prepare("Td", "real", ch, stations=["forest", "whitesail", "industrial"], offmode="none")
resD = cv.run(prepD, 50, 500, 0.15, 1)
print("\nTd real:\n", cv.score(resD, period=TEST).round(2).to_string(index=False))
print("QC T open:\n", pd.DataFrame(cv.prepare("T","real",ch,stations=OPEN)["_full"]["stats"]).T.to_string())
