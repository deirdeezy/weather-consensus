"""Cost test: first guess at every station = the place's first guess (Forest Ave point)
plus a standard lapse-rate shift for elevation (no extra Open-Meteo calls).
Compared with the per-station first guess, same tuned settings, test period."""
import sys, json
sys.path.insert(0, sys.argv[3]); sys.argv = sys.argv[:3]
import pandas as pd
import cv

W = cv.W
fg = pd.read_pickle(f"{W}/fg.pkl")
best = json.load(open(f"{W}/best.json"))
LAPSE = {"T": -0.0065, "Td": -0.0020}  # K per m: standard atmosphere; dew point about -2 K/km (estimate)
base = fg["forest"]; z0 = cv.STN["forest"][2]
cheap = {}
for s in cv.NAMES:
    dz = cv.STN[s][2] - z0
    f = base.copy()
    f["T"] = base["T"] + LAPSE["T"] * dz
    f["Td"] = base["Td"] + LAPSE["Td"] * dz
    cheap[s] = f
TEST = ("2024-01-01", "2026-11-27 23:00")
for var in ("T", "Td"):
    b = best[var]
    for name, F in (("per-station first guess", fg), ("place first guess + lapse", cheap)):
        prep = cv.prepare(var, "real", F, offmode=b["off"])
        sc = cv.score(cv.run(prep, b["L"], b["H"], b["eps2"], b["kappa"]),
                      methods=("nearest", "average", "fg", "blend", "blend_off"), period=TEST)
        tot = {m: (sc[m] * sc.n).sum() / sc.n.sum() for m in ("fg", "blend", "blend_off")}
        print(var, name, {k: round(v, 3) for k, v in tot.items()}, "n", int(sc.n.sum()))
        print(sc[["station", "n", "fg", "blend", "blend_off"]].round(2).to_string(index=False))
