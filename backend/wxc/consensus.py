"""Consensus: habit fix, track-record weights, weighted blend, chance of precipitation.

Everything is per place, per lead day, per variable. Inputs are DataFrames
indexed by target date with one column per source (forecasts) and a Series
of station observations for the same dates.

Only information known at issue time is used: for lead L, the rolling
windows end L + 1 days before the target date.

Evidence: Kitimat pilot backtest (see docs/ALGORITHM.md). Day 1 high
average miss 1.00 deg C vs ECMWF 1.42 and equal weights 1.20.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

BIAS_DAYS = 30      # habit fix window (tested: 30)
WEIGHT_DAYS = 60    # weight window (tested 30/60/365/all: within 0.02 deg C)
FLOOR = 0.02        # weight guardrails, see docs/ALGORITHM.md for test status
CAP = 0.35
WET_MM = 1.0        # a "wet" day for chance of precipitation


def _trailing(x: pd.DataFrame | pd.Series, lead: int, days: int, min_periods: int):
    return x.shift(lead + 1).rolling(days, min_periods=min_periods).mean()


def _trailing_count(x: pd.DataFrame | pd.Series, lead: int, days: int):
    """How many days with a value the matching _trailing window holds."""
    return x.notna().astype(float).shift(lead + 1).rolling(days, min_periods=1).sum()


def apply_guardrails(w: pd.DataFrame, floor: float = FLOOR, cap: float = CAP,
                     iters: int = 50, cap_exempt=()) -> pd.DataFrame:
    """Clip each row's weights to [floor, cap] among available sources and renormalise.
    Columns in cap_exempt keep the floor but have no cap."""
    w = w.div(w.sum(axis=1), axis=0)
    caps = pd.Series([1.0 if c in cap_exempt else cap for c in w.columns], index=w.columns)
    for _ in range(iters):
        clipped = w.clip(lower=floor, upper=caps, axis=1)
        clipped = clipped.div(clipped.sum(axis=1), axis=0)
        if np.nanmax(np.abs((clipped - w).to_numpy(dtype=float)), initial=0.0) < 1e-9:
            return clipped
        w = clipped
    return w


def temperature_consensus(F: pd.DataFrame, obs: pd.Series, lead: int,
                          guardrails: bool = True, cap_exempt=()) -> pd.DataFrame:
    """Bias-corrected, inverse-MSE weighted consensus for tmax or tmin.

    Returns columns: consensus, spread (weighted std of corrected sources),
    n_sources, plus one weight column per source prefixed 'w_'.
    """
    E = F.sub(obs, axis=0)  # forecast minus observed
    bias = _trailing(E, lead, BIAS_DAYS, 10)
    mse = _trailing((E - bias).pow(2), lead, WEIGHT_DAYS, 20)
    Fbc = F - bias
    w = (1.0 / mse).where(Fbc.notna())
    w = w.div(w.sum(axis=1), axis=0)
    if guardrails:
        w = apply_guardrails(w, cap_exempt=cap_exempt)
    has = w.notna().any(axis=1)
    cons = (Fbc * w).sum(axis=1).where(has)
    spread = np.sqrt((w * Fbc.sub(cons, axis=0).pow(2)).sum(axis=1)).where(has)
    out = pd.DataFrame({"consensus": cons, "spread": spread, "n_sources": w.notna().sum(axis=1)})
    return out.join(w.add_prefix("w_"))


def precip_consensus(F: pd.DataFrame, obs: pd.Series, lead: int) -> pd.DataFrame:
    """Inverse-MAE weighted precipitation amount and chance of a wet day."""
    E = F.sub(obs, axis=0)
    mae = _trailing(E.abs(), lead, WEIGHT_DAYS, 20)
    w = (1.0 / mae).where(F.notna())
    has = w.notna().any(axis=1)
    amount = ((F * w).sum(axis=1) / w.sum(axis=1)).where(has)
    pop = ((F >= WET_MM).sum(axis=1) / F.notna().sum(axis=1)).where(F.notna().any(axis=1))
    return pd.DataFrame({"consensus": amount, "pop": pop, "n_sources": F.notna().sum(axis=1)})


def consensus_trailing_mae(cons: pd.Series, obs: pd.Series, lead: int) -> pd.Series:
    """Recent average miss of the consensus itself at this lead (input to Certainty)."""
    return _trailing((cons - obs).abs(), lead, WEIGHT_DAYS, 20)


def spread_reference(spread: pd.Series, lead: int) -> pd.Series:
    """Typical source disagreement over the last 60 days at this lead."""
    return _trailing(spread, lead, WEIGHT_DAYS, 20)


# --- Live use: the same numbers as above, for one issue date ----------------

def _as_of_frame(F: pd.DataFrame, obs: pd.Series, issue, lead: int):
    """Continuous daily index up to the target date; observations from the
    issue date on are hidden, so nothing unknown at issue time can leak in."""
    target = issue + pd.Timedelta(days=lead).to_pytimedelta()
    start = min(F.index.min(), obs.index.min())
    idx = pd.Index(pd.date_range(start, target, freq="D").date)
    F = F.reindex(idx)
    obs = obs.reindex(idx)
    obs = obs.where(pd.Series(idx < issue, index=idx))
    return F, obs, target


def temperature_stats(F: pd.DataFrame, obs: pd.Series, lead: int, issue) -> dict:
    """Habit fix and mean squared error per source, plus the consensus's own
    recent miss and usual disagreement, as known on the issue date for a
    forecast `lead` days ahead. Same windows as temperature_consensus."""
    F, obs, target = _as_of_frame(F, obs, issue, lead)
    E = F.sub(obs, axis=0)
    bias = _trailing(E, lead, BIAS_DAYS, 10)
    mse = _trailing((E - bias).pow(2), lead, WEIGHT_DAYS, 20)
    tc = temperature_consensus(F, obs, lead)
    ce = tc.consensus - obs
    # For the track record only (not used by the blend): the raw average miss
    # before the habit fix, and how many days each window holds.
    return {"habit_fix": bias.loc[target], "mse": mse.loc[target],
            "consensus_mae": consensus_trailing_mae(tc.consensus, obs, lead).loc[target],
            "spread_ref": spread_reference(tc.spread, lead).loc[target],
            "mae": _trailing(E.abs(), lead, WEIGHT_DAYS, 20).loc[target],
            "days": _trailing_count(E, lead, WEIGHT_DAYS).loc[target],
            "bias_days": _trailing_count(E, lead, BIAS_DAYS).loc[target],
            "consensus_days": _trailing_count(ce, lead, WEIGHT_DAYS).loc[target]}


LOW_LEADS = range(1, 6)
LOW_FULL_C = -5  # habit-fix cooling fades from all of it at 0 C to none here


def ease_low(raw: float, low: float) -> float:
    """Ease habit-fix cooling on a freezing low (docs/research/cold_lows/).
    raw: the same weights on the uncorrected forecasts; low: the weighted low
    after the habit fix. Warming and raw lows of 0 C or more are unchanged."""
    if not raw > low:  # also a missing value
        return low
    return raw - min(1.0, max(0.0, (raw - LOW_FULL_C) / -LOW_FULL_C)) * (raw - low)


def half_cooling(raw: float, low: float) -> float:
    """Keep half of the habit fix's cooling on a low (docs/research/bc_wide2/).
    raw: the same weights on the uncorrected forecasts; low: the weighted low
    after the habit fix. Warming and missing values are unchanged."""
    if not raw > low:  # also a missing value
        return low
    return raw - (raw - low) / 2


RAIN_LEADS = range(1, 6)
RAIN_WINDOW = 120
RAIN_MIN_PAIRS = 20
RAIN_PRIOR_MM = 30
RAIN_FULL_MM, RAIN_STOP_MM = 5, 15
RAIN_STOP_C, RAIN_FULL_C = 1, 3


def rain_temperature(high, low):
    """Median raw source midpoint, for one target or a frame of history."""
    return ((high + low) / 2).median(axis=1 if isinstance(high, pd.DataFrame) else 0)


def rain_trim_stats(amount, temperature, gauge, issue):
    """Inputs from precip_stats are on a continuous calendar with future gauges hidden."""
    ordinary = (amount < RAIN_STOP_MM) & (temperature > RAIN_STOP_C) & gauge.notna()
    paired = amount.where(ordinary).loc[amount.index < issue].tail(RAIN_WINDOW).dropna()
    days = len(paired)
    f = 1.0
    if days >= RAIN_MIN_PAIRS:
        ratio = (gauge.loc[paired.index].sum() + RAIN_PRIOR_MM) / (paired.sum() + RAIN_PRIOR_MM)
        f = float(np.clip(ratio, .5, 1))
    return {"f": f, "days": days}


def rain_multiplier(amount, temperature, f):
    """The registered 5/15 ordinary taper, applied before rounding."""
    if not amount > 0 or pd.isna(temperature):
        return 1.0
    r = min(1., max(0., (RAIN_STOP_MM - amount) / (RAIN_STOP_MM - RAIN_FULL_MM)))
    c = min(1., max(0., (temperature - RAIN_STOP_C) / (RAIN_FULL_C - RAIN_STOP_C)))
    return 1 - (1 - f) * r * c


def precip_stats(F: pd.DataFrame, obs: pd.Series, lead: int, issue, temperature=None) -> dict:
    """Mean absolute error per source as known on the issue date."""
    F, obs, target = _as_of_frame(F, obs, issue, lead)
    E = F.sub(obs, axis=0)
    mae = _trailing(E.abs(), lead, WEIGHT_DAYS, 20)
    amount = precip_consensus(F, obs, lead).consensus
    ce = amount - obs
    stats = {"mae": mae.loc[target], "days": _trailing_count(E, lead, WEIGHT_DAYS).loc[target],
             "consensus_mae": _trailing(ce.abs(), lead, WEIGHT_DAYS, 20).loc[target],
             "consensus_days": _trailing_count(ce, lead, WEIGHT_DAYS).loc[target]}
    if temperature is not None:
        stats["trim"] = rain_trim_stats(amount, temperature.reindex(F.index), obs, issue)
    return stats


def weights_from_error(err: pd.Series, present: pd.Series | None = None,
                       guardrails: bool = True) -> pd.Series:
    """Inverse-error weights among sources that have a forecast, with guardrails."""
    w = 1.0 / err
    if present is not None:
        w = w.where(present)
    w = w.where(np.isfinite(w))
    if w.notna().sum() == 0:
        return w
    w = w / w.sum()
    return apply_guardrails(w.to_frame().T).iloc[0] if guardrails else w


def blend(forecasts: pd.Series, habit_fix: pd.Series, mse: pd.Series,
          guardrails: bool = True) -> tuple[float, float, pd.Series]:
    """Consensus and spread for one day from today's forecasts and the stats.
    Matches temperature_consensus row by row."""
    fbc = forecasts - habit_fix.reindex(forecasts.index)
    w = weights_from_error(mse.reindex(forecasts.index), fbc.notna(), guardrails)
    if w.notna().sum() == 0:
        return float("nan"), float("nan"), w
    cons = float((fbc * w).sum())
    spread = float(np.sqrt((w * (fbc - cons).pow(2)).sum()))
    return cons, spread, w
