"""To-do #71: the shipped town blend (backend/wxc/townblend.py) against the
research candidate (c) of town_blend.py, on the same inputs and days.

Two differences from the research script, both on purpose:
- The town series comes from townblend.parse_hours and town_series (the
  rounded constants SPOT_GAP and MEAN_SMOOTHING) rather than recomputed gaps.
- Guardrails (2% floor, 35% cap) are applied after masking to the sources
  present at the town point, as publish's consensus.blend does. The research
  script applied them at the airport, before masking.

    uv run python docs/research/terrace_station/town_blend_shipped.py

Reads data/cache/terrace/ only. Prints aggregates only (no station values).
"""
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import town_blend as tbr  # noqa: E402  (the research script; also puts backend/ on the path)

from wxc import certainty as cert  # noqa: E402
from wxc import consensus as cs  # noqa: E402
from wxc import townblend as tb  # noqa: E402
from wxc.eccc import parse_daily  # noqa: E402


def main():
    gs, dx_max, dx_min, _ = tbr.correction()
    _, T_research = tbr.town_truth(gs, dx_max, dx_min)
    hours = tb.parse_hours((tbr.D / "E300350.csv").read_text(encoding="utf-8-sig"), "E300350")
    T = tb.town_series(hours)
    both = T[["tmax", "tmin"]].join(T_research, rsuffix="_r", how="inner").dropna()
    print(f"Town series: {len(T)} days shipped, {len(T_research.dropna())} research; "
          f"largest difference high {abs(both.tmax - both.tmax_r).max():.3f}, "
          f"low {abs(both.tmin - both.tmin_r).max():.3f} deg C (rounded constants)")
    A = parse_daily(tbr.load_json(tbr.D / "daily_1068134.json"))
    Fa_all, Ft_all = tbr.models("prev"), tbr.models("prev_town")
    dates = pd.Index(sorted(set(A.index) | set(T.index)))
    rows, rel = [], {"c": [], "shipped": []}
    for var in ("tmax", "tmin"):
        for lead in range(1, 8):
            Fa, Ft = tbr.frame(Fa_all, lead, var, dates), tbr.frame(Ft_all, lead, var, dates)
            Fa = Fa.reindex(columns=Ft.columns)
            a_obs, t_obs = A[var].reindex(dates), T[var].reindex(dates)
            # research (c): airport guardrailed row weights, masked at town
            oa = cs.temperature_consensus(Fa, a_obs, lead)
            W = oa[[f"w_{m}" for m in Fa.columns]].set_axis(Fa.columns, axis=1)
            b_town = cs._trailing(Ft.sub(t_obs, axis=0), lead, cs.BIAS_DAYS, 10)
            cc, sc = tbr.weighted(Ft - b_town, W)
            # shipped: lead_stats' arithmetic
            Ea = Fa.sub(a_obs, axis=0)
            mse = cs._trailing((Ea - cs._trailing(Ea, lead, cs.BIAS_DAYS, 10)).pow(2), lead, cs.WEIGHT_DAYS, 20)
            cs_, ss, _ = tb.town_consensus(Ft, t_obs, mse, lead)
            ev = pd.DataFrame({"T": t_obs, "P": Ft.mean(axis=1), "c": cc, "shipped": cs_})
            ev = ev[(ev.index >= tbr.EVAL_FROM) & (ev.index <= tbr.EVAL_TO)].dropna()
            r = {"var": var, "lead": lead, "n": len(ev)}
            for k in ("P", "c", "shipped"):
                d = ev[k] - ev["T"]
                r[f"{k}_mae"], r[f"{k}_in2"] = d.abs().mean(), (d.abs() < cert.TOLERANCE_C).mean()
            r["largest_change"] = (ev.shipped - ev.c).abs().max()
            rows.append(r)
            for k, c, s in (("c", cc, sc), ("shipped", cs_, ss)):
                mae = cs.consensus_trailing_mae(c, t_obs, lead)
                p = cert.certainty(mae, s, cs.spread_reference(s, lead))
                x = pd.DataFrame({"o": t_obs, "c": c, "p": p})
                x = x[(x.index >= tbr.EVAL_FROM) & (x.index <= tbr.EVAL_TO)].dropna()
                rel[k].append(pd.DataFrame({"var": var, "p": x.p,
                                            "hit": ((x.c - x.o).abs() < cert.TOLERANCE_C).astype(float)}))
    R = pd.DataFrame(rows)
    pd.set_option("display.width", 200)
    print("\nAverage miss against the town series (deg C) and share within 2 deg C; scored",
          tbr.EVAL_FROM, "to", tbr.EVAL_TO)
    for var in ("tmax", "tmin"):
        print("==", var)
        print(R[R["var"] == var][["lead", "n", "P_mae", "c_mae", "shipped_mae", "P_in2", "c_in2",
                                  "shipped_in2", "largest_change"]].round(3).to_string(index=False))
    worse = R[R.shipped_mae > R.P_mae]
    print(f"\nShipped mean MAE {R.shipped_mae.mean():.3f} vs research (c) {R.c_mae.mean():.3f} "
          f"vs plain average {R.P_mae.mean():.3f}; cells worse than the plain average: "
          + ("none" if worse.empty else ", ".join(f"{w.var} day {w.lead}" for w in worse.itertuples())))
    for k in ("c", "shipped"):
        ok, lines = tbr.reliability(rel[k])
        print(f"\nCertainty reliability ({k}), against the town series, leads 1 to 7: {'PASS' if ok else 'FAIL'}")
        print("\n".join(lines))


if __name__ == "__main__":
    main()
