"""Snow amounts (rule P4) with today's water and with rule W's water (docs/ALGORITHM.md, 23 Dec 2026).

    uv run python backend/scripts/rain_regime_snow.py
"""
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import adaptive_rain as ar
import rain_regime as rr
import snow_depth as sd
import snow_melt as sm
import snow_phase as sp
from wxc import consensus as cs


def shipped(F, temp, gauge, lead):
    return ar.mix(F, cs._trailing(F.sub(gauge, axis=0) ** 2, lead, cs.WEIGHT_DAYS, 20), ar.CUT)


def by_day(F, temp, gauge, lead):
    return rr.rule_w(shipped(F, temp, gauge, lead), temp, gauge, lead)


def station(cid):
    sp.PLACES.update(sm.stations())
    obs, models, out = sd.station_daily(cid), sd.load_models(cid), []
    for w in sd.WINTERS:
        frames, used = sp.load_winter(cid, w, [r for r in sm.requests(cid) if r.winter == w], models)
        for lead in sm.LEADS:
            a, b = (sm.replay(cid, w, obs, frames, used, lead, rule) for rule in (shipped, by_day))
            out.append(a.assign(W_cm=b.P4_cm, W_water=b.amount))
    return pd.concat(out)


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        x = sm.trials(pd.concat(pool.map(station, sm.stations()), ignore_index=True)).dropna(subset=["W_cm"])
    miss = lambda g, p: (g[f"{p}_cm"] - g.snow).abs().mean()
    lean = lambda g, p: (g[f"{p}_cm"] - g.snow).mean()
    groups = {"All days": x, "1 cm or more fell": x[x.snow >= 1], "5 cm or more fell": x[x.snow >= 5], "10 cm or more fell": x[x.snow >= 10],
              "5 cm or more said": x[x.W_cm >= 5]}
    big = groups["10 cm or more fell"]
    ok = miss(x, "W") <= miss(x, "P4") and miss(big, "W") < miss(big, "P4")
    lines = ["# Snow amounts with rule W's water", "", f"**{'PASS' if ok else 'FAIL'}.** Eleven stations, two winters, leads 1 to 3, {len(x):,} station-days. In cm.", "",
             "| | Days | Miss, live | Miss, W | Lean, live | Lean, W |", "|---|---:|---:|---:|---:|---:|",
             *[f"| {n} | {len(g)} | {miss(g, 'P4'):.3f} | {miss(g, 'W'):.3f} | {lean(g, 'P4'):+.2f} | {lean(g, 'W'):+.2f} |" for n, g in groups.items()], ""]
    (rr.OUT / "snow.md").write_text("\n".join(lines))
    x.to_pickle("/private/tmp/claude-501/s/447784714517/scratchpad/snowlab.pkl") if __import__("os").environ.get("WXC_LAB") else None
    print("\n".join(lines))
