import sys
sys.path.insert(0, sys.argv[3]); sys.argv = sys.argv[:3]
import pandas as pd, cv
fg = pd.read_pickle(f"{cv.W}/fg.pkl")
prep = cv.prepare("T", "real", fg, offmode="none")
for H in (500, 1000, 3000, 1e6):
    for L in (25, 50):
        sc = cv.score(cv.run(prep, L, H, 0.15, 1), methods=("fg","blend"), period=("2023-01-01","2023-12-31"))
        sc2 = cv.score(cv.run(prep, L, H, 0.15, 1), methods=("fg","blend"), period=("2024-01-01","2026-11-27 23:00"))
        print("H",H,"L",L,"tune2023",round((sc.blend*sc.n).sum()/sc.n.sum(),3),"test",round((sc2.blend*sc2.n).sum()/sc2.n.sum(),3))
