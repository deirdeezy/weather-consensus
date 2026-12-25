"""One run of the frozen rule C1 on days and stations its builder never had. Needs the git-ignored daily tables.

Main: all 12 BC stations retrained monthly on past days only, as the app would do it. Scored on the three
stations held back from the builder (all days from 1 Jul 2025) and the nine others from 1 May 2026.
Strict: the three held-back stations with snapshots that never see any of their days.
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend/scripts"))
import trained_correction as tc  # noqa: E402
import weather_correction as wc  # noqa: E402

HELD = ["1018621", "1098941", "1152105"]
f, t = (pd.read_pickle(ROOT / "data/cache" / n) for n in ("daily_models.pkl", "daily_truth.pkl"))
f, t = f.assign(station=f["station"].astype(str)), t.assign(station=t["station"].astype(str))


def say(name, r, new, old):
    for v in ("high", "low"):
        x = r.dropna(subset=[v + new, v + old, v + "_obs"])
        c = wc.compare(x[v + new].to_numpy(float), x[v + old].to_numpy(float), x[v + "_obs"].to_numpy(float), wc.week_of(x["date"]))
        gap = ((x[v + new] - x[v + "_obs"]).abs() - (x[v + old] - x[v + "_obs"]).abs())
        by = gap.groupby(x["station"]).mean()
        cold = gap[x["low_obs"] < 0].mean()
        print(f"{name} | {v} | {c['n']:,} | {c['before']:.3f} to {c['after']:.3f} | {c['pct']:+.2f}% ({c['pct_low95']:+.2f} to "
              f"{c['pct_high95']:+.2f}) | better at {(by < 0).sum()} of {len(by)}, worst {by.max():+.3f} | below 0: {cold:+.3f}")


def main():
    out = tc.predict(tc.fit(f, t, "2026-04-30"), f, t)
    r = wc.run(f, t).rename(columns={"high": "high_t1", "low": "low_t1"}).merge(
        out.assign(date=pd.to_datetime(out["date"])).rename(columns={"high": "high_c1", "low": "low_c1"}), on=["station", "date", "lead"])
    held = r["station"].isin(HELD)
    unseen = r[(held & (r["date"] >= "2025-07-01")) | (~held & (r["date"] >= "2026-05-01"))]
    for old in ("_t1", "_live"):
        say("main, against " + old[1:], unseen, "_c1", old)
        say("  held-back stations, against " + old[1:], unseen[unseen["station"].isin(HELD)], "_c1", old)
        say("  the nine from 1 May 2026, against " + old[1:], unseen[~unseen["station"].isin(HELD)], "_c1", old)
    x = unseen.dropna(subset=["high_c1", "sd_high", "high_obs"])
    x = x[x["lead"] == 1]
    print("day 1 high, chance within 2 C said and seen:", round(tc.chance_within(x["sd_high"]).mean(), 3), round(((x["high_c1"] - x["high_obs"]).abs() <= 2).mean(), 3))
    tab = tc.table(f, t)
    pool, mine = tc._keep(tab[~tab["station"].isin(HELD)]), tab[tab["station"].isin(HELD)].copy()
    ends = tc._month_ends(pool["date"].min(), tab["known"].max())
    with ThreadPoolExecutor(3) as ex:
        snaps = [s for s in ex.map(lambda c: tc._snapshot(pool, c), ends) if s]
    known = mine["known"].to_numpy()
    for v in ("high", "low"):
        off = np.zeros(len(mine))
        for j, s in enumerate(snaps):
            later = snaps[j + 1]["cutoff"] if j + 1 < len(snaps) else pd.Timestamp.max
            pick = (known >= s["cutoff"].to_datetime64()) & (known < np.datetime64(later))
            if pick.any():
                off[pick] = tc._apply(s, mine[pick], v)[0]
        mine[v + "_c1"], mine[v + "_t1"], mine[v + "_obs"] = mine[v[0] + "_t1"] + off, mine[v[0] + "_t1"], mine[v[0] + "_obs"]
    say("strict, against t1", mine[mine["date"] >= "2025-07-01"], "_c1", "_t1")


if __name__ == "__main__":
    main()
