"""Effect of the two climate-day switches (score.py --freshest-day, --hour-ending-rain)
on the Kitimat pilot backtest. Offline: reads data/cache like backend/scripts/backtest.py,
writes nothing to data/backtest.

Run from the repo root:
    uv run python docs/research/climate_day/climate_day_backtest.py

Variants
- today: production as it runs now. The nightly Previous Runs request ends the day
  before the issue date, so yesterday's climate day (06 to 06 UTC) has 18 of 24 hours
  and drops out of every training window. Emulated by removing the newest day from
  each trailing window (exact for the habit fix and weights; checked below against
  production's own per-issue code path).
- freshest_day: the request runs through the issue date. This is what
  backend/scripts/backtest.py has always scored (the committed Tested card).
- hour_ending_rain: precipitation stamped 06 UTC counts in the day that closes then.
- both: both switches on.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import functools
import io
import json
import random
import runpy
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import consensus as cs  # noqa: E402
from wxc import daily  # noqa: E402

from wxc import certainty as cert  # noqa: E402

EVAL_FROM = dt.date(2026, 1, 1)


def without_newest(x, lead, days, min_periods):
    """The trailing window that ends the day before issue, minus that newest day
    (its forecast has 18 of 24 hours today, so it is not a value)."""
    return x.shift(lead + 2).rolling(days - 1, min_periods=min_periods).mean()


def today_temperature(F, o, lead):
    """What production computes now for each target: only the outermost window
    loses the newest day; the habit-fix residuals and the past consensus inside
    it are unaffected (their own windows end earlier)."""
    E = F.sub(o, axis=0)
    bias_inner = cs._trailing(E, lead, cs.BIAS_DAYS, 10)
    bias = without_newest(E, lead, cs.BIAS_DAYS, 10)
    mse = without_newest((E - bias_inner).pow(2), lead, cs.WEIGHT_DAYS, 20)
    Fbc = F - bias
    w = cs.apply_guardrails((1.0 / mse).where(Fbc.notna()))
    has = w.notna().any(axis=1)
    cons = (Fbc * w).sum(axis=1).where(has)
    spread = np.sqrt((w * Fbc.sub(cons, axis=0).pow(2)).sum(axis=1)).where(has)
    full = cs.temperature_consensus(F, o, lead)
    return {"consensus": cons, "spread": spread, "bias": bias, "mse": mse,
            "consensus_mae": without_newest((full.consensus - o).abs(), lead, cs.WEIGHT_DAYS, 20),
            "spread_ref": without_newest(full.spread, lead, cs.WEIGHT_DAYS, 20)}


def load(hour_ending_rain: bool):
    bt = runpy.run_path(str(ROOT / "backend/scripts/backtest.py"), run_name="climate_day")
    if hour_ending_rain:
        bt["load"].__globals__["previous_runs_daily"] = functools.partial(
            daily.previous_runs_daily, hour_ending_rain=True)
    obs, models = bt["load"]()
    return bt, obs, models


def run(variant: str) -> pd.DataFrame:
    freshest = variant in ("freshest_day", "both")
    bt, obs, models = load(variant in ("hour_ending_rain", "both"))
    dates = pd.Index(sorted(obs.index))
    rows = []
    for var in ("tmax", "tmin", "pcp"):
        for lead in range(1, 8):
            F = bt["frame"](models, lead, var, dates)
            o = obs[var].reindex(dates)
            r = {"variant": variant, "var": var, "lead": lead}
            if var == "pcp":
                pc = cs.precip_consensus(F, o, lead)
                if not freshest:  # one window only: drop its newest day
                    E = F.sub(o, axis=0)
                    w = (1.0 / without_newest(E.abs(), lead, cs.WEIGHT_DAYS, 20)).where(F.notna())
                    pc["consensus"] = ((F * w).sum(axis=1) / w.sum(axis=1)).where(w.notna().any(axis=1))
                ev = pd.DataFrame({"o": o, "c": pc.consensus, "e": F["ecmwf_ifs"], "pop": pc["pop"]})
                ev = ev[ev.index >= EVAL_FROM].dropna()
                wet = (ev.o >= cs.WET_MM).astype(float)
                r.update(n=len(ev), consensus=(ev.c - ev.o).abs().mean(),
                         brier_pop=((ev["pop"] - wet) ** 2).mean())
            else:
                if freshest:
                    tc = cs.temperature_consensus(F, o, lead)
                    cons, spread = tc.consensus, tc.spread
                    mae = cs.consensus_trailing_mae(cons, o, lead)
                    ref = cs.spread_reference(spread, lead)
                else:
                    x = today_temperature(F, o, lead)
                    cons, spread, mae, ref = x["consensus"], x["spread"], x["consensus_mae"], x["spread_ref"]
                p = cert.certainty(mae, spread, ref)
                ev = pd.DataFrame({"o": o, "c": cons, "p": p, "e": F["ecmwf_ifs"]})
                ev = ev[ev.index >= EVAL_FROM].dropna()
                hit = ((ev.c - ev.o).abs() < cert.TOLERANCE_C).astype(float)
                r.update(n=len(ev), consensus=(ev.c - ev.o).abs().mean(),
                         certainty_said=ev.p.mean(), came_true=hit.mean())
            rows.append(r)
    return pd.DataFrame(rows)


def check_emulation(samples: int = 60) -> float:
    """Largest gap between the vectorised 'today' numbers and production's own
    per-issue temperature_stats on a frame whose newest training day is missing."""
    bt, obs, models = load(False)
    dates = pd.Index(sorted(obs.index))
    rng = random.Random(29)
    worst = 0.0
    for _ in range(samples):
        var, lead = rng.choice(["tmax", "tmin"]), rng.randint(1, 7)
        F = bt["frame"](models, lead, var, dates)
        o = obs[var].reindex(dates)
        issue = rng.choice(list(dates[120:-10]))
        target = issue + dt.timedelta(days=lead)
        cut = F.copy()
        cut.loc[cut.index == issue - dt.timedelta(days=1)] = np.nan
        live = cs.temperature_stats(cut, o, lead, issue)
        x = today_temperature(F, o, lead)
        for key, ours in (("habit_fix", x["bias"]), ("mse", x["mse"]),
                          ("consensus_mae", x["consensus_mae"]), ("spread_ref", x["spread_ref"])):
            a, b = pd.Series(live[key]), pd.Series(ours.loc[target])
            d = (a - b).abs().max()
            if pd.isna(d) and not (a.isna().equals(b.isna())):
                return float("inf")
            worst = max(worst, 0.0 if pd.isna(d) else float(d))
    return worst


def check_against_backtest(R: pd.DataFrame) -> float:
    """freshest_day must equal backend/scripts/backtest.py (the committed card's scorer)."""
    bt = runpy.run_path(str(ROOT / "backend/scripts/backtest.py"), run_name="climate_day")
    g = bt["scores"].__globals__
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "data").mkdir()
        g.update(ROOT=Path(tmp), RESULTS=Path(tmp) / "card.json")
        with contextlib.redirect_stdout(io.StringIO()):
            bt["scores"]()
        B = pd.read_csv(Path(tmp) / "data/backtest_scores.csv")
    m = R[R.variant == "freshest_day"].merge(B, on=["var", "lead"], suffixes=("", "_bt"))
    cols = ["consensus", "certainty_said", "came_true", "brier_pop", "n"]
    return max(float((m[c] - m[c + "_bt"]).abs().max()) for c in cols if c + "_bt" in m)


def main():
    worst = check_emulation()
    print(f"check 1: 'today' habit fix, weights, consensus miss and spread reference vs production's "
          f"per-issue code on 60 random issues: largest gap {worst:.1e}")
    R = pd.concat([run(v) for v in ("today", "freshest_day", "hour_ending_rain", "both")])
    print(f"check 2: 'freshest_day' vs backend/scripts/backtest.py: largest gap "
          f"{check_against_backtest(R):.1e}")
    pd.set_option("display.width", 200)
    temp = R[R["var"].isin(["tmax", "tmin"])].pivot_table(index=["var", "lead"], columns="variant",
                                                          values="consensus")
    temp["freshest_minus_today"] = temp["freshest_day"] - temp["today"]
    print("\nTemperature: consensus average miss (deg C), scored 2026-01-01 on")
    print(temp[["today", "freshest_day", "hour_ending_rain", "both", "freshest_minus_today"]]
          .round(4).to_string())
    cert = R[R["var"].isin(["tmax", "tmin"])].pivot_table(index=["var", "lead"], columns="variant",
                                                          values=["certainty_said", "came_true"])
    print("\nCertainty said vs came true (today vs freshest_day)")
    print(cert.loc[:, [(m, v) for m in ("certainty_said", "came_true") for v in ("today", "freshest_day")]]
          .round(3).to_string())
    pcp = R[R["var"] == "pcp"].pivot_table(index="lead", columns="variant",
                                           values=["consensus", "brier_pop", "n"])
    print("\nPrecipitation: amount average miss (mm), chance-of-rain Brier, days scored")
    print(pcp.round(4).to_string())
    summary = {v: {"tmax_lead1": float(R[(R.variant == v) & (R["var"] == "tmax") & (R.lead == 1)].consensus.iloc[0]),
                   "tmin_lead1": float(R[(R.variant == v) & (R["var"] == "tmin") & (R.lead == 1)].consensus.iloc[0]),
                   "tmax_mean_1_7": float(R[(R.variant == v) & (R["var"] == "tmax")].consensus.mean()),
                   "tmin_mean_1_7": float(R[(R.variant == v) & (R["var"] == "tmin")].consensus.mean()),
                   "pcp_mae_mean_1_7": float(R[(R.variant == v) & (R["var"] == "pcp")].consensus.mean()),
                   "brier_mean_1_7": float(R[(R.variant == v) & (R["var"] == "pcp")].brier_pop.mean())}
               for v in ("today", "freshest_day", "hour_ending_rain", "both")}
    print("\nSummary\n" + json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
