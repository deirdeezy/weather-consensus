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


ADAPTIVE_RAIN_LEADS = range(1, 6)    # amount: better on days 1 to 5, not on 6 and 7 (Kitimat, 2026)
ADAPTIVE_CHANCE_LEADS = range(1, 8)  # chance: better on days 1 to 7; from day 8 the normal takes half
CUT = 2.0            # a source is left out while its squared miss is over this many times the median source's
VOTE_PRIOR = 0.02    # added to each source's Brier score, so a perfect short record cannot take over


def rain_weights(mse: pd.Series, present: pd.Series) -> pd.Series:
    """Amount weights: as the temperatures, leaving out a source far worse than the rest
    (rule B2, docs/ALGORITHM.md, 23 Dec 2026)."""
    known = mse.where(present & (mse > 0))
    return weights_from_error(known.where(known <= CUT * known.median()))


def vote_weights(brier: pd.Series, present: pd.Series) -> pd.Series:
    """Chance weights from each source's own record of wet or dry (rule C1)."""
    return weights_from_error((brier + VOTE_PRIOR).where(present))


def rain_consensus(F: pd.DataFrame, obs: pd.Series, lead: int) -> pd.DataFrame:
    """precip_consensus with the adaptive weights."""
    mse, brier = _rain_errors(F, obs, lead)
    known = mse.where(F.notna() & (mse > 0))
    w = apply_guardrails(1 / known.where(known.le(CUT * known.median(axis=1), axis=0)))
    v = apply_guardrails((1 / (brier + VOTE_PRIOR)).where(F.notna()))
    vote = (F >= WET_MM).astype(float).where(F.notna())
    plain = precip_consensus(F, obs, lead)
    return pd.DataFrame({"consensus": (F * w).sum(axis=1).where(w.notna().any(axis=1)),
                         "pop": (vote * v).sum(axis=1).where(v.notna().any(axis=1)).fillna(plain["pop"]),
                         "n_sources": F.notna().sum(axis=1)})


def _rain_errors(F: pd.DataFrame, obs: pd.Series, lead: int):
    wet = (obs >= WET_MM).astype(float).where(obs.notna())
    vote = (F >= WET_MM).astype(float).where(F.notna())
    return (_trailing(F.sub(obs, axis=0).pow(2), lead, WEIGHT_DAYS, 20),
            _trailing(vote.sub(wet, axis=0).pow(2), lead, WEIGHT_DAYS, 20))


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
RAIN_MIN_PAIRS = 15
RAIN_PRIOR_MM = 100
RAIN_MILD_C = 1  # a mild day: the median source's middle of high and low is above this
RAIN_MIX_C = 2  # all cold factor at 0 C, all mild factor from here


def rain_temperature(high, low):
    """Median raw source midpoint, for one target or a frame of history."""
    return ((high + low) / 2).median(axis=1 if isinstance(high, pd.DataFrame) else 0)


def rain_trim_stats(amount, temperature, gauge, issue):
    """What the gauge caught over what we said, on mild days (only lowers) and cold days (only
    raises). Inputs from precip_stats are on a continuous calendar with future gauges hidden."""
    past = (amount.index < issue) & (np.arange(len(amount)) >= amount.index.searchsorted(issue) - RAIN_WINDOW)
    out = {}
    for name, kind, low, high in (("mild", temperature > RAIN_MILD_C, 0.5, 1.0), ("cold", ~(temperature > RAIN_MILD_C), 1.0, 1.5)):
        said = amount.where(kind & temperature.notna() & gauge.notna() & past).dropna()
        ratio = (gauge.loc[said.index].sum() + RAIN_PRIOR_MM) / (said.sum() + RAIN_PRIOR_MM)
        out[name] = float(np.clip(ratio, low, high)) if len(said) >= RAIN_MIN_PAIRS else 1.0
        out[f"{name}_days"] = len(said)
    return out


def rain_multiplier(amount, temperature, trim):
    """Rule W (docs/ALGORITHM.md, 23 Dec 2026). `f` is the factor saved before it, until the next nightly run."""
    if not amount > 0 or pd.isna(temperature):
        return 1.0
    share = min(1.0, max(0.0, temperature / RAIN_MIX_C))
    return trim.get("mild", trim.get("f", 1.0)) * share + trim.get("cold", 1.0) * (1 - share)


def precip_stats(F: pd.DataFrame, obs: pd.Series, lead: int, issue, temperature=None) -> dict:
    """Mean absolute and squared error of the amount, and Brier score of wet or dry, per source
    as known on the issue date."""
    F, obs, target = _as_of_frame(F, obs, issue, lead)
    E = F.sub(obs, axis=0)
    mae = _trailing(E.abs(), lead, WEIGHT_DAYS, 20)
    method = rain_consensus if lead in ADAPTIVE_RAIN_LEADS else precip_consensus
    amount = method(F, obs, lead).consensus
    ce = amount - obs
    mse, brier = _rain_errors(F, obs, lead)
    stats = {"mae": mae.loc[target], "mse": mse.loc[target], "brier": brier.loc[target], "days": _trailing_count(E, lead, WEIGHT_DAYS).loc[target],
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
