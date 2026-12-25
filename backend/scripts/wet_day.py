"""Rain or snow on the right days: each model votes at its own wet-day cut-off.

Research candidate, not live. Nothing here changes the app until the owner decides.

The live day word is wet when the weighted share of models at 1.0 mm or more is 50% or more
(rule C1, wxc.consensus). Models rain lightly far more often than a gauge reads 1.0 mm, and they
do it together, so the vote cannot remove it. This script keeps the live vote and changes one thing.

Rule M, the wet call (every setting frozen below):
  1. Cut-off. For each station, lead and model: over the last 120 days known when the forecast
     was made, count the days the gauge read 1.0 mm or more. The model's cut-off is the amount it
     reached on that many of the same days (frequency matching). Held between 0.2 and 5.0 mm.
     Under 40 paired days: 1.0 mm, the live value.
  2. Vote. A model votes wet at its cut-off or above. Votes are weighted as live (rule C1): inverse
     60-day Brier score of the model's own votes plus 0.02, 2% floor, 35% cap. The chance is the
     weighted share of wet votes.
  3. Word. Wet when the chance is 50% or more. A live wet call (rule C1 at 50% or more) also
     stays wet when two or more models show 3.0 mm or more (the heavy-rain guard: a missed heavy
     day costs more than a false wet word). So a live wet call turns dry only when the matched
     vote is under 50% and fewer than two models show 3.0 mm. On a day the guard keeps wet the
     chance is shown as 50%, so the word is wet exactly when the chance is 50% or more.
Rule Z, the amount: the live amount (rule B2, then rule W) on a wet day, 0 on a dry day.

No look-ahead: a forecast for day D at lead L was made on day D - L, so every window ends at
D - L - 1 (the same shift as wxc.consensus._trailing). tests/test_wet_day.py checks it.

    uv run python backend/scripts/wet_day.py --data <folder with forecasts.csv.gz and truth.csv.gz>

prints the live pattern of false wet calls and the before and after tables.
Weather data by Open-Meteo.com (CC BY 4.0); station data from ECCC.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))
from wxc import consensus as cs  # noqa: E402

# Frozen settings. Cut-off settings chosen on five stations; the guard was tightened after one
# look at four held-back stations, so only days and stations outside the nine can confirm it.
WET_MM = cs.WET_MM      # a wet day at the gauge, and the live cut-off
HEAVY_MM = 5.0          # a heavy day, for the missed-day count
MATCH_DAYS = 120        # window for the cut-off, as rule W's
MATCH_LEAST = 40        # paired days needed before a model leaves the live 1.0 mm
CUT_LOW, CUT_HIGH = 0.2, 5.0
GUARD_MM = 3.0          # heavy-rain guard: this much or more ...
GUARD_MODELS = 2        # ... in at least this many models keeps a live wet call wet
DRAWS, SEED = 1000, 0   # bootstrap by whole weeks, as the other studies here


# --- inputs ------------------------------------------------------------------

def _wide(forecasts: pd.DataFrame, truth: pd.DataFrame):
    """Per station and lead: a continuous calendar with one column per model, and the gauge."""
    f = forecasts.copy()
    f["station"], f["date"] = f["station"].astype(str), pd.to_datetime(f["date"])
    t = truth.copy()
    t["station"], t["date"] = t["station"].astype(str), pd.to_datetime(t["date"])
    gauges = {s: g.groupby("date")["pcp"].mean() for s, g in t.groupby("station")}
    for (s, lead), g in f.groupby(["station", "lead"], sort=True):
        gauge = gauges.get(s, pd.Series(dtype=float))
        first = min([g["date"].min()] + ([gauge.index.min()] if len(gauge) else []))
        days = pd.date_range(first, g["date"].max(), freq="D")
        table = {v: g.pivot_table(index="date", columns="model", values=v, aggfunc="mean").reindex(days)
                 for v in ("pcp", "tmax", "tmin") if v in g}
        yield s, int(lead), table, gauge.reindex(days), pd.DatetimeIndex(sorted(g["date"].unique()))


# --- the live rules, rebuilt -------------------------------------------------

def _total(x, lead: int, days: int):
    return x.shift(lead + 1).rolling(days, min_periods=1).sum()


def rule_w(amount: pd.Series, temperature: pd.Series, gauge: pd.Series, lead: int) -> pd.Series:
    """The live rain correction for every day at once (consensus.rain_trim_stats and rain_multiplier)."""
    def factor(kind, low, high):
        ok = kind & gauge.notna() & amount.notna()
        ratio = ((_total(gauge.where(ok), lead, cs.RAIN_WINDOW) + cs.RAIN_PRIOR_MM)
                 / (_total(amount.where(ok), lead, cs.RAIN_WINDOW) + cs.RAIN_PRIOR_MM))
        return ratio.clip(low, high).where(_total(ok.astype(float), lead, cs.RAIN_WINDOW) >= cs.RAIN_MIN_PAIRS, 1.0)
    mild = factor(temperature > cs.RAIN_MILD_C, 0.5, 1.0)
    cold = factor(temperature <= cs.RAIN_MILD_C, 1.0, 1.5)
    share = (temperature / cs.RAIN_MIX_C).clip(0, 1)
    return amount * (mild * share + cold * (1 - share)).where(amount > 0).fillna(1.0)


def _live(table: dict, gauge: pd.Series, lead: int) -> pd.DataFrame:
    """Chance C1 and amount B2 with rule W. Before a record exists: one vote each, then inverse
    average miss, then a plain mean, as publish.py falls back."""
    F = table["pcp"]
    plain = cs.precip_consensus(F, gauge, lead)
    if lead in cs.ADAPTIVE_RAIN_LEADS:
        adaptive = cs.rain_consensus(F, gauge, lead)
        amount = adaptive["consensus"]
        if "tmax" in table and "tmin" in table and lead in cs.RAIN_LEADS:
            amount = rule_w(amount, cs.rain_temperature(table["tmax"], table["tmin"]), gauge, lead)
        amount = amount.fillna(plain["consensus"])
    else:
        adaptive, amount = (cs.rain_consensus(F, gauge, lead) if lead in cs.ADAPTIVE_CHANCE_LEADS else plain), plain["consensus"]
    return pd.DataFrame({"chance": adaptive["pop"], "amount": amount.fillna(F.mean(axis=1)).clip(lower=0)})


# --- rule M ------------------------------------------------------------------

def matched_cutoffs(F: pd.DataFrame, gauge: pd.Series, lead: int) -> pd.DataFrame:
    """Each model's own wet-day cut-off for every target day, from days up to D - lead - 1 only."""
    n, o = len(F), gauge.to_numpy(float)
    out = np.full((n, F.shape[1]), np.nan)
    pad = np.full(MATCH_DAYS - 1, np.nan)                                # before the record starts
    rows = np.arange(n)
    for j, m in enumerate(F.columns):
        f = F[m].to_numpy(float)
        both = ~np.isnan(f) & ~np.isnan(o)
        said = np.lib.stride_tricks.sliding_window_view(np.r_[pad, np.where(both, f, np.nan)], MATCH_DAYS)
        fell = np.lib.stride_tricks.sliding_window_view(np.r_[np.zeros(MATCH_DAYS - 1), both & (o >= WET_MM)], MATCH_DAYS)
        pairs, wet_days = (~np.isnan(said)).sum(axis=1), fell.sum(axis=1).astype(int)
        ranked = np.sort(said, axis=1)                                   # ascending, missing last
        kth = ranked[rows, np.clip(pairs - wet_days, 0, MATCH_DAYS - 1)]  # the wet_days-th largest
        cut = np.where(wet_days > 0, kth, np.inf)                         # no wet day: the top of the range
        cut = np.where(pairs >= MATCH_LEAST, np.clip(cut, CUT_LOW, CUT_HIGH), np.nan)
        out[lead + 1:, j] = cut[: max(0, n - lead - 1)]                   # window ending at D - lead - 1
    return pd.DataFrame(out, index=F.index, columns=F.columns).fillna(WET_MM)


def _rule_m(F: pd.DataFrame, gauge: pd.Series, lead: int, live_chance: pd.Series) -> pd.DataFrame:
    vote = (F >= matched_cutoffs(F, gauge, lead)).astype(float).where(F.notna())
    fell = (gauge >= WET_MM).astype(float).where(gauge.notna())
    brier = cs._trailing(vote.sub(fell, axis=0).pow(2), lead, cs.WEIGHT_DAYS, 20)
    weight = cs.apply_guardrails((1 / (brier + cs.VOTE_PRIOR)).where(F.notna()))
    chance = (vote * weight).sum(axis=1).where(weight.notna().any(axis=1)).fillna(vote.mean(axis=1))
    guard = (live_chance >= 0.5) & ((F >= GUARD_MM).sum(axis=1) >= GUARD_MODELS)
    wet = (chance >= 0.5) | guard
    return pd.DataFrame({"chance": chance.mask(wet & (chance < 0.5), 0.5), "wet": wet})   # word and chance agree


# --- public ------------------------------------------------------------------

def _run(forecasts: pd.DataFrame, truth: pd.DataFrame, new: bool) -> pd.DataFrame:
    out = []
    for station, lead, table, gauge, asked in _wide(forecasts, truth):
        live = _live(table, gauge, lead)
        if new:
            d = _rule_m(table["pcp"], gauge, lead, live["chance"])
            d["amount"] = live["amount"].where(d["wet"], 0.0)            # rule Z
        else:
            d = pd.DataFrame({"chance": live["chance"], "wet": live["chance"] >= 0.5, "amount": live["amount"]})
        d = d.loc[asked][table["pcp"].loc[asked].notna().any(axis=1)]
        out.append(d.rename_axis("date").reset_index().assign(station=station, lead=lead))
    cols = ["station", "date", "lead", "chance", "wet", "amount"]
    if not out:
        return pd.DataFrame(columns=cols)
    d = pd.concat(out, ignore_index=True)[cols]
    if not pd.api.types.is_datetime64_any_dtype(forecasts["date"]):
        d["date"] = d["date"].dt.strftime("%Y-%m-%d")
    d["wet"], d["chance"] = d["wet"].astype(bool), d["chance"].clip(0, 1)   # weights sum to 1 within rounding
    return d.sort_values(["station", "lead", "date"], ignore_index=True)


def wet_day(forecasts: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """Rule M and rule Z. forecasts: station, date, model, lead, pcp (tmax and tmin for rule W);
    truth: station, date, pcp. Returns one row per station, date and lead that has a forecast:
    chance (0 to 1), wet (True or False), amount (mm). A row for day D at lead L uses the gauge up
    to D - L - 1 only, and no forecast for a later day."""
    return _run(forecasts, truth, True)


def live_rules(forecasts: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """The baseline in the same shape: chance C1, wet at 50% or more, amount B2 with rule W."""
    return _run(forecasts, truth, False)


# --- scoring -----------------------------------------------------------------

def week_interval(diff, dates) -> tuple[float, float, float]:
    """Mean and 95% interval, whole weeks resampled with every station and lead in them."""
    weeks = pd.to_datetime(pd.Series(np.asarray(dates))).dt.to_period("W").astype(str).to_numpy()
    g = pd.DataFrame({"d": np.asarray(diff, float), "w": weeks}).groupby("w")["d"].agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(SEED).integers(0, len(g), (DRAWS, len(g)))
    low, high = np.percentile(g[pick, 0].sum(axis=1) / g[pick, 1].sum(axis=1), [2.5, 97.5])
    return float(np.mean(diff)), float(low), float(high)


def paired(forecasts: pd.DataFrame, truth: pd.DataFrame, start=None) -> pd.DataFrame:
    """Both rules beside the gauge, on days that have it."""
    keys = ["station", "date", "lead"]
    d = live_rules(forecasts, truth).merge(wet_day(forecasts, truth), on=keys, suffixes=("_live", "_new"))
    t = truth.assign(station=truth["station"].astype(str), date=pd.to_datetime(truth["date"]))
    d["date"] = pd.to_datetime(d["date"])
    d = d.merge(t[keys[:2] + ["pcp"]].rename(columns={"pcp": "gauge"}), on=keys[:2]).dropna(subset=["gauge"])
    return d[d["date"] >= pd.Timestamp(start)] if start else d


def marks(d: pd.DataFrame) -> dict:
    """The numbers the owner's test asks for, new against live."""
    fell, heavy = d["gauge"] >= WET_MM, d["gauge"] >= HEAVY_MM
    out = {"days": len(d), "wet_days": int(fell.sum()), "heavy_days": int(heavy.sum())}
    for k in ("live", "new"):
        said = d[f"wet_{k}"].astype(bool)
        out |= {f"right_{k}": 100 * (said == fell).mean(), f"false_wet_{k}": int((said & ~fell).sum()),
                f"missed_{k}": int((~said & fell).sum()), f"brier_{k}": float(((d[f"chance_{k}"] - fell) ** 2).mean()),
                f"missed_heavy_per_100_{k}": 100 * (~said & heavy).sum() / max(1, heavy.sum()),
                f"miss_mm_{k}": float((d[f"amount_{k}"] - d["gauge"]).abs().mean())}
    right = 100.0 * ((d["wet_new"].astype(bool) == fell).astype(float) - (d["wet_live"].astype(bool) == fell))
    miss = (d["amount_new"] - d["gauge"]).abs() - (d["amount_live"] - d["gauge"]).abs()
    out["right_change"], out["right_low"], out["right_high"] = week_interval(right, d["date"])
    out["miss_change"], out["miss_low"], out["miss_high"] = week_interval(miss, d["date"])
    out["worst_station_right_change"] = float(right.groupby(d["station"]).mean().min())
    out["heavy_change_per_100"] = out["missed_heavy_per_100_new"] - out["missed_heavy_per_100_live"]
    return out


def _row(name, m) -> str:
    return (f"| {name} | {m['days']:,} | {m['right_live']:.1f} | {m['right_new']:.1f} | {m['right_change']:+.1f} "
            f"({m['right_low']:+.1f} to {m['right_high']:+.1f}) | {m['false_wet_live']} | {m['false_wet_new']} | {m['missed_live']} | "
            f"{m['missed_new']} | {m['heavy_days']} | {m['missed_heavy_per_100_live']:.1f} | {m['missed_heavy_per_100_new']:.1f} | "
            f"{m['miss_mm_live']:.2f} | {m['miss_mm_new']:.2f} | {m['miss_change']:+.3f} ({m['miss_low']:+.3f} to {m['miss_high']:+.3f}) |")


def report(d: pd.DataFrame, names: dict | None = None) -> str:
    names = names or {}
    head = ["| | Days | Right %, live | new | Change, 95% interval | False wet, live | new | Missed wet, live | new | Days of 5 mm+ | "
            "Missed per 100 of them, live | new | Miss mm, live | new | Change, 95% interval |", "|---|" + "---:|" * 15]
    lines = ["## Live rule: wrong calls by station and season, lead 1", "",
             "| Station | Season | Days | Wet days | Said wet | False wet | Missed wet |", "|---|---|---:|---:|---:|---:|---:|"]
    one = d[d["lead"] == 1].assign(season=d["date"].dt.month.map(lambda m: ("DJF", "MAM", "JJA", "SON")[(m % 12) // 3]))
    for (s, season), g in one.groupby(["station", "season"]):
        fell, said = g["gauge"] >= WET_MM, g["wet_live"]
        lines.append(f"| {names.get(s, s)} | {season} | {len(g)} | {fell.sum()} | {said.sum()} | {(said & ~fell).sum()} | {(~said & fell).sum()} |")
    lines += ["", "## Before and after, all stations", "", *head, _row("All leads", marks(d))]
    lines += [_row(f"Lead {lead}", marks(g)) for lead, g in d.groupby("lead")]
    for lead, g in d.groupby("lead"):
        lines += ["", f"## Before and after by station, lead {lead}", "", *head]
        lines += [_row(names.get(s, s), marks(x)) for s, x in g.groupby("station")]
    m = marks(d)
    lines += ["", "## The owner's four marks, all leads", "",
              f"- Wet or dry right more often, interval above zero: {m['right_change']:+.2f} points ({m['right_low']:+.2f} to {m['right_high']:+.2f}): {'PASS' if m['right_low'] > 0 else 'FAIL'}",
              f"- No station more than 2 points worse: worst {m['worst_station_right_change']:+.2f}: {'PASS' if m['worst_station_right_change'] >= -2 else 'FAIL'}",
              f"- At most 1 more missed day per 100 days of 5 mm or more: {m['heavy_change_per_100']:+.2f}: {'PASS' if m['heavy_change_per_100'] <= 1 else 'FAIL'}",
              f"- Average rain miss does not rise: {m['miss_change']:+.3f} mm ({m['miss_low']:+.3f} to {m['miss_high']:+.3f}): {'PASS' if m['miss_change'] <= 0 else 'FAIL'}"]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", required=True, help="folder with forecasts.csv.gz and truth.csv.gz")
    ap.add_argument("--start", default="2024-11-01", help="first scored day (earlier days only warm up the windows)")
    ap.add_argument("--stations", default="", help="comma-separated station ids; default all")
    a = ap.parse_args()
    f = pd.read_csv(Path(a.data) / "forecasts.csv.gz", dtype={"station": str})
    t = pd.read_csv(Path(a.data) / "truth.csv.gz", dtype={"station": str})
    if a.stations:
        f, t = f[f["station"].isin(a.stations.split(","))], t[t["station"].isin(a.stations.split(","))]
    print(report(paired(f, t, a.start)))
