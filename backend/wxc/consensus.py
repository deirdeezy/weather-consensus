"""Consensus: habit fix, track-record weights, weighted blend, chance of precipitation.

Everything is per place, per lead day, per variable. Inputs are DataFrames
indexed by target date with one column per source (forecasts) and a Series
of station observations for the same dates.

Only information known at issue time is used: for lead L, the rolling
windows end L + 1 days before the target date.

Evidence: Kitimat backtest (see docs/ALGORITHM.md). Day 1 high
average miss 0.96 deg C vs ECMWF 1.42 and equal weights 1.20.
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


JOINT_LEADS = range(1, 6)  # rule R1 (docs/ALGORITHM.md, 24 Dec 2026): tested on days 1, 2, 3 and 5
JOINT_KEEP = 0.5           # how much of "these two miss together" is believed
JOINT_LEAST = 20           # days a pair must share


def joint_matrix(R: np.ndarray) -> np.ndarray:
    """Mean product of every pair of sources' misses over the window's rows (days x sources), NaN for a
    pair with under JOINT_LEAST shared days. The diagonal is each source's mean squared miss."""
    ok = np.isfinite(R)
    n = ok.T.astype(float) @ ok
    Z = np.where(ok, R, 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(n >= JOINT_LEAST, (Z.T @ Z) / n, np.nan)


def joint_shares(C: np.ndarray) -> np.ndarray | None:
    """Rule R1: shares with the smallest expected miss when sources that miss together count for less.
    Never negative. None when a pair is unknown or nothing is left: the caller keeps one over the miss."""
    if len(C) < 2 or not np.isfinite(C).all():
        return None
    C = np.where(np.eye(len(C), dtype=bool), C, JOINT_KEEP * C)
    try:
        x = np.clip(np.linalg.solve(C, np.ones(len(C))), 0, None)
    except np.linalg.LinAlgError:
        return None
    return x / x.sum() if np.isfinite(x).all() and x.sum() > 0 else None


def joint_rows(w: pd.DataFrame, R: pd.DataFrame, lead: int) -> pd.DataFrame:
    """Each day's shares by rule R1 from the misses R known at issue time; a day it cannot weigh keeps w."""
    W, E = w.to_numpy(float, copy=True), R.to_numpy(float)
    for i in range(lead + 1, len(W)):
        use = np.flatnonzero(np.isfinite(W[i]))
        stop = i - lead                                      # the last day known is i - lead - 1
        x = joint_shares(joint_matrix(E[max(0, stop - WEIGHT_DAYS):stop, use])) if len(use) > 1 else None
        if x is not None:
            W[i, use] = x
    return pd.DataFrame(W, w.index, w.columns)


def temperature_consensus(F: pd.DataFrame, obs: pd.Series, lead: int,
                          guardrails: bool = True, cap_exempt=(), joint: bool = False) -> pd.DataFrame:
    """Bias-corrected, inverse-MSE weighted consensus for tmax or tmin. joint: rule R1, the live
    method on JOINT_LEADS.

    Returns columns: consensus, spread (weighted std of corrected sources),
    n_sources, plus one weight column per source prefixed 'w_'.
    """
    E = F.sub(obs, axis=0)  # forecast minus observed
    bias = _trailing(E, lead, BIAS_DAYS, 10)
    mse = _trailing((E - bias).pow(2), lead, WEIGHT_DAYS, 20)
    Fbc = F - bias
    w = (1.0 / mse).where(Fbc.notna())
    w = w.div(w.sum(axis=1), axis=0)
    if joint:
        w = joint_rows(w, E - bias, lead)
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


MATCH_LEADS = range(1, 6)  # rules M and Z (docs/ALGORITHM.md, 24 Dec 2026): tested on days 1, 2, 3 and 5
MATCH_DAYS = 120           # window for each source's own wet-day cut-off
MATCH_LEAST = 40           # paired days before a source leaves the 1.0 mm cut-off
CUT_LOW, CUT_HIGH = 0.2, 5.0
GUARD_MM, GUARD_MODELS = 3.0, 2  # heavy-rain guard: a wet call stays wet when this many show this much


def matched_cutoffs(F: pd.DataFrame, gauge: pd.Series, lead: int) -> pd.DataFrame:
    """Rule M: the amount each source reached as often as the gauge reached WET_MM, over the last
    MATCH_DAYS days known at issue time (up to D - lead - 1)."""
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
        cut = np.where(wet_days > 0, kth, np.inf)                        # no wet day: the top of the range
        cut = np.where(pairs >= MATCH_LEAST, np.clip(cut, CUT_LOW, CUT_HIGH), np.nan)
        out[lead + 1:, j] = cut[: max(0, n - lead - 1)]                  # window ending at D - lead - 1
    return pd.DataFrame(out, index=F.index, columns=F.columns).fillna(WET_MM)


def matched_votes(F: pd.DataFrame, gauge: pd.Series, lead: int):
    """Each source's cut-off, its wet or dry vote at it, and its own record with that vote."""
    cut = matched_cutoffs(F, gauge, lead)
    vote = (F >= cut).astype(float).where(F.notna())
    fell = (gauge >= WET_MM).astype(float).where(gauge.notna())
    return cut, vote, _trailing(vote.sub(fell, axis=0).pow(2), lead, WEIGHT_DAYS, 20)


def matched_chance(F: pd.Series, cut: pd.Series, brier: pd.Series, live: float) -> float:
    """Rule M for one day. live: the chance by rule C1. A wet call by C1 stays wet, shown as 50%,
    when GUARD_MODELS sources show GUARD_MM or more."""
    F = F.dropna()
    vote = F >= cut.reindex(F.index).fillna(WET_MM)
    known = brier.reindex(F.index)
    chance = float(vote_weights(known, known.notna())[vote].sum()) if known.notna().any() else float(vote.mean())
    guard = live >= 0.5 and int((F >= GUARD_MM).sum()) >= GUARD_MODELS
    return max(chance, 0.5) if guard else chance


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


def joint_at(R: pd.DataFrame, lead: int) -> pd.DataFrame | None:
    """The pair matrix publish needs for the last row of R (the target day), None outside JOINT_LEADS."""
    if lead not in JOINT_LEADS:
        return None
    stop = len(R) - 1 - lead
    return pd.DataFrame(joint_matrix(R.to_numpy(float)[max(0, stop - WEIGHT_DAYS):max(0, stop)]), R.columns, R.columns)


def saved_joint(scores: dict, lead: int, var: str) -> pd.DataFrame | None:
    """Rule R1's pair matrix as score.py saved it; None before its first nightly or outside its days."""
    j = (scores.get("leads", {}).get(str(lead)) or {}).get(var, {}).get("joint")
    return pd.DataFrame(j["matrix"], j["sources"], j["sources"], dtype=float) if j else None


def temperature_stats(F: pd.DataFrame, obs: pd.Series, lead: int, issue, sky: pd.DataFrame | None = None) -> dict:
    """Habit fix and mean squared error per source, plus the consensus's own
    recent miss and usual disagreement, as known on the issue date for a
    forecast `lead` days ahead. Same windows as temperature_consensus.
    sky (the sources' median cloud, wind, rh and rain by day): adds rule T1's numbers on T1_LEADS."""
    F, obs, target = _as_of_frame(F, obs, issue, lead)
    E = F.sub(obs, axis=0)
    bias = _trailing(E, lead, BIAS_DAYS, 10)
    mse = _trailing((E - bias).pow(2), lead, WEIGHT_DAYS, 20)
    tc = temperature_consensus(F, obs, lead, joint=lead in JOINT_LEADS)
    ce = tc.consensus - obs
    # For the track record only (not used by the blend): the raw average miss
    # before the habit fix, and how many days each window holds.
    stats = {"habit_fix": bias.loc[target], "mse": mse.loc[target], "joint": joint_at(E - bias, lead),
             "consensus_mae": consensus_trailing_mae(tc.consensus, obs, lead).loc[target],
             "spread_ref": spread_reference(tc.spread, lead).loc[target],
             "mae": _trailing(E.abs(), lead, WEIGHT_DAYS, 20).loc[target],
             "days": _trailing_count(E, lead, WEIGHT_DAYS).loc[target],
             "bias_days": _trailing_count(E, lead, BIAS_DAYS).loc[target],
             "consensus_days": _trailing_count(ce, lead, WEIGHT_DAYS).loc[target]}
    if sky is not None and lead in T1_LEADS:
        stats["t1"] = weather_stats(F, obs, lead, tc, sky)
    return stats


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
    if lead in MATCH_LEADS:
        cut, _, own = matched_votes(F, obs, lead)
        stats |= {"cut": cut.loc[target], "cut_brier": own.loc[target]}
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


def temperature_weights(mse: pd.Series, present: pd.Series, joint: pd.DataFrame | None = None,
                        guardrails: bool = True) -> pd.Series:
    """One over the squared miss, or rule R1 when the pair matrix is given and complete."""
    w = weights_from_error(mse, present, guardrails)
    use = list(w.dropna().index)
    x = None if joint is None else joint_shares(joint.reindex(index=use, columns=use).to_numpy(float))
    if x is None:
        return w
    w = pd.Series(x, use).reindex(w.index)
    return apply_guardrails(w.to_frame().T).iloc[0] if guardrails else w


def blend(forecasts: pd.Series, habit_fix: pd.Series, mse: pd.Series,
          guardrails: bool = True, joint: pd.DataFrame | None = None) -> tuple[float, float, pd.Series]:
    """Consensus and spread for one day from today's forecasts and the stats.
    Matches temperature_consensus row by row."""
    fbc = forecasts - habit_fix.reindex(forecasts.index)
    w = temperature_weights(mse.reindex(forecasts.index), fbc.notna(), joint, guardrails)
    if w.notna().sum() == 0:
        return float("nan"), float("nan"), w
    cons = float((fbc * w).sum())
    spread = float(np.sqrt((w * (fbc - cons).pow(2)).sum()))
    return cons, spread, w


# --- Rule T1: a faded habit and a weather-day correction (docs/ALGORITHM.md, 25 Dec 2026) ---
# Settings frozen with backend/scripts/weather_correction.py; tests/test_live_rules.py checks that the
# live path (score.py's saved numbers, then publish) and that script agree to 1e-6.
T1_LEADS = range(1, 6)    # tested on days 1, 2, 3 and 5
HALF_LIFE = 20.0          # days; a day weighs 0.5 ** (age / HALF_LIFE) in the habit and in the usual weather
FADED_LEAST = 10          # days a faded average needs
T1_SCALES = {"cloud": 30.0, "wind": 4.0, "rh": 13.0, "rain": 1.0, "change": 4.0, "spread": 1.0}
T1_CLIP = 3.0             # scaled units
POOL_PENALTY = 300.0      # ridge penalty on the pooled slopes
STATION_PENALTY = 300.0   # ridge penalty on a place's offsets from them
LEAST_ROWS = 200          # pooled place-days before the correction says anything
LARGEST = 1.5             # deg C, limit on the correction
USUAL = ("cloud", "wind", "rh", "rain", "spread")  # the values with a faded average


def faded_mean(X: np.ndarray, lead: int) -> np.ndarray:
    """For each row t, the average of the rows up to t - lead - 1 (the days known at issue time), a row
    weighing 0.5 ** (age in days / HALF_LIFE). Missing values are skipped. Empty until FADED_LEAST
    values exist. X is days by columns."""
    X = np.asarray(X, float)
    keep = 0.5 ** (1.0 / HALF_LIFE)
    total, weight, count = (np.zeros(X.shape[1]) for _ in range(3))
    out = np.full(X.shape, np.nan)
    for t in range(lead + 1, len(X)):
        row = X[t - lead - 1]
        ok = np.isfinite(row)
        total = keep * total + np.where(ok, row, 0.0)
        weight = keep * weight + ok
        count = count + ok
        with np.errstate(invalid="ignore", divide="ignore"):
            out[t] = np.where(count >= FADED_LEAST, total / weight, np.nan)
    return out


def weather_frame(F: pd.DataFrame, obs: pd.Series, lead: int, tc: pd.DataFrame, sky: pd.DataFrame) -> dict:
    """Rule T1 day by day, as weather_correction.run. habit: each source's faded habit (the flat one until
    FADED_LEAST days are known; missing where the flat one is). a: the consensus with it and the live
    shares in tc (step A). spread: a's own. usual: the faded averages of USUAL (spread: the live one).
    X: step B's six values in T1_SCALES order. sky: cloud, wind, rh and rain (log(1 + mm)) by day."""
    Fv, o = F.to_numpy(float), obs.to_numpy(float)
    flat = _trailing(F.sub(obs, axis=0), lead, BIAS_DAYS, 10).to_numpy(float)
    faded = faded_mean(Fv - o[:, None], lead)
    habit = np.where(np.isfinite(flat) & np.isfinite(faded), faded, flat)
    W = tc[["w_" + str(m) for m in F.columns]].to_numpy(float)
    has = np.isfinite(W)
    a = np.where(has.any(axis=1), np.nansum(np.where(has, W * (Fv - habit), 0.0), axis=1), np.nan)
    with np.errstate(invalid="ignore"):
        spread = np.where(has.any(axis=1), np.sqrt(np.where(has, W * (Fv - habit - a[:, None]) ** 2, 0.0).sum(axis=1)), np.nan)
    V = np.column_stack([sky.reindex(index=F.index, columns=USUAL[:4]).to_numpy(float), tc["spread"].to_numpy(float)])
    usual = faded_mean(V, lead)
    last = np.full(len(o), np.nan)
    last[lead + 1:] = o[:max(0, len(o) - lead - 1)]                       # the observation of day t - lead - 1
    scale = list(T1_SCALES.values())
    X = np.column_stack([(V[:, :4] - usual[:, :4]) / scale[:4], (a - last) / scale[4], (V[:, 4] - usual[:, 4]) / scale[5]])
    return {"habit": habit, "a": a, "spread": spread, "usual": usual, "last": last, "X": np.clip(X, -T1_CLIP, T1_CLIP)}


def weather_stats(F: pd.DataFrame, obs: pd.Series, lead: int, tc: pd.DataFrame, sky: pd.DataFrame) -> dict:
    """Rule T1's numbers for the last row of F (the target day) as known at issue time (observations from
    the issue date on already hidden). For publish: habit, usual, last (the observation of the day before
    the issue date), and the habit-fixed consensus's own recent miss and usual disagreement. For the
    pooled slopes: this place's sums over its complete days (n, G = x x', h = x miss) and the newest
    WEIGHT_DAYS + lead + 1 known days as rows of [consensus, observed, the six values]."""
    t = weather_frame(F, obs, lead, tc, sky)
    a, o = pd.Series(t["a"], F.index), obs.to_numpy(float)
    ok = np.isfinite(t["a"] - o) & np.isfinite(t["X"]).all(axis=1)
    X = t["X"][ok]
    known = len(o) - lead - 1                                              # rows before the issue date
    return {"habit": pd.Series(t["habit"][-1], F.columns), "usual": dict(zip(USUAL, t["usual"][-1])),
            "last": t["last"][-1], "consensus_mae": consensus_trailing_mae(a, obs, lead).iloc[-1],
            "consensus_days": _trailing_count(a - obs, lead, WEIGHT_DAYS).iloc[-1],
            "spread_ref": spread_reference(pd.Series(t["spread"], F.index), lead).iloc[-1],
            "n": int(ok.sum()), "G": X.T @ X, "h": X.T @ (t["a"] - o)[ok],
            "rows": np.column_stack([t["a"], o, t["X"]])[max(0, known - WEIGHT_DAYS - lead - 1):max(0, known)]}


def pooled_slopes(G: np.ndarray, h: np.ndarray, n) -> tuple[np.ndarray, np.ndarray] | None:
    """Step B's slopes from each place's sums (G: places x 6 x 6, h: places x 6, n: its days): the pooled
    set, and each place's own (pooled plus its offset), both shrunk. None under LEAST_ROWS pooled days."""
    if np.sum(n) < LEAST_ROWS:
        return None
    P = G.shape[1]
    eye = np.eye(P)
    # A place's offset, given the pooled slopes b: (G + k I)^-1 (h - G b). Put back into the pooled equations.
    solved = [np.linalg.solve(g + STATION_PENALTY * eye, np.c_[g, x]) for g, x in zip(G, h)]
    A, b = POOL_PENALTY * eye, np.zeros(P)
    for g, x, own in zip(G, h, solved):
        A = A + g - g @ own[:, :P]
        b = b + x - g @ own[:, P]
    pooled = np.linalg.solve(A, b)
    return pooled, np.array([pooled + own[:, P] - own[:, :P] @ pooled for own in solved])


def weather_walk(y: np.ndarray, X: np.ndarray, lead: int, base=None) -> np.ndarray:
    """Step B's forecast of the miss y (days x places) from X (days x places x six values), each day from
    the days known at its issue time (up to t - lead - 1), as weather_correction.walk_forward_ridge.
    base: the places' sums (G, h, n) over the days before the first row. NaN where nothing can be said."""
    ok = np.isfinite(y) & np.isfinite(X).all(axis=2)
    Xz, yz = np.where(ok[:, :, None], X, 0.0), np.where(ok, y, 0.0)
    G0, h0, n0 = base if base is not None else (0.0, 0.0, 0.0)
    G = G0 + np.cumsum(np.einsum("tsp,tsq->tspq", Xz, Xz), axis=0)
    h = h0 + np.cumsum(Xz * yz[:, :, None], axis=0)
    n = n0 + np.cumsum(ok, axis=0)
    out = np.full(y.shape, np.nan)
    for t in range(lead + 1, len(y)):
        slopes = pooled_slopes(G[t - lead - 1], h[t - lead - 1], n[t - lead - 1])
        if slopes is not None:
            full = np.isfinite(X[t]).all(axis=1)
            out[t, full] = (X[t, full] * slopes[1][full]).sum(axis=1)
    return out


def faded_blend(forecasts: pd.Series, flat: pd.Series, habit: pd.Series, mse: pd.Series,
                joint: pd.DataFrame | None = None) -> tuple[float, float, pd.Series, float]:
    """Step A for one day: the live shares (blend, with the flat habit) on each source less its faded
    habit. Returns the consensus, its own spread, the shares and the live spread, which step B reads.
    Matches weather_frame row by row."""
    _, live_spread, w = blend(forecasts, flat, mse, joint=joint)
    if w.notna().sum() == 0:
        return float("nan"), float("nan"), w, live_spread
    fbc = forecasts - habit.reindex(forecasts.index)
    cons = float((fbc * w).sum())
    return cons, float(np.sqrt((w * (fbc - cons).pow(2)).sum())), w, live_spread


def weather_correction(day: dict, usual: dict, slopes) -> float | None:
    """Step B for one day: deg C to take off the habit-fixed consensus, at most LARGEST. day and usual hold
    the six values of T1_SCALES (change: the habit-fixed consensus against the last observed day; spread:
    the live disagreement against its faded average). None when the slopes or one of the six is missing."""
    x = np.array([(day.get(k), usual.get(k)) for k in T1_SCALES], float)   # None becomes missing
    x = np.clip((x[:, 0] - x[:, 1]) / list(T1_SCALES.values()), -T1_CLIP, T1_CLIP)
    if slopes is None or not np.isfinite(x).all():
        return None
    return float(np.clip(x @ np.asarray(slopes, float), -LARGEST, LARGEST))
