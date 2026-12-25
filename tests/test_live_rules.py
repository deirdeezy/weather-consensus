"""The live one-day forecast (score.py's saved numbers, then publish) equals the tested frame method:
rule R1 for temperatures, rules M and Z for rain (docs/ALGORITHM.md, 24 Dec 2026)."""
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "scripts")]
from wxc import consensus as cs, publish as pub, score as sc, townblend as tb  # noqa: E402
import wet_day as wd  # noqa: E402

DAYS = pd.Index(pd.date_range("2026-01-01", periods=200).date)
ISSUE = DAYS[-8]
MODELS = list("abcdef")


def temps(seed=1):
    rng = np.random.default_rng(seed)
    o = pd.Series(10 + 5 * np.sin(np.arange(200) / 20) + rng.normal(0, 2, 200), DAYS)
    shared = rng.normal(0, 1.5, 200)                             # a, b and c miss together
    F = pd.DataFrame({m: o + i / 3 + rng.normal(0, .6 + i / 8, 200) + (shared if m in "abc" else 0)
                      for i, m in enumerate(MODELS)})
    return F.mask(rng.random(F.shape) < .04), o


def rains(seed=2):
    rng = np.random.default_rng(seed)
    o = pd.Series(np.where(rng.random(200) < .35, rng.gamma(1, 7, 200) + 1, 0.), DAYS)
    drizzle = np.where(rng.random(200) < .5, rng.uniform(1, 2.5, 200), 0)
    return pd.DataFrame({m: np.where(o > 0, o * rng.uniform(.5, 1.5, 200), drizzle * rng.uniform(.6, 1.2, 200))
                         for m in MODELS}, DAYS), o


def saved(x):
    return json.loads(json.dumps(x))


@pytest.mark.parametrize("lead", [1, 3, 5, 6])
@pytest.mark.parametrize("seed", range(4))
def test_one_live_day_equals_the_tested_temperature_method(lead, seed):
    F, o = temps(seed)
    st = cs.temperature_stats(F, o, lead, ISSUE)
    target = ISSUE + dt.timedelta(days=lead)
    G, past, _ = cs._as_of_frame(F, o, ISSUE, lead)
    want = cs.temperature_consensus(G, past, lead, joint=lead in cs.JOINT_LEADS).loc[target]
    scores = saved({"leads": {str(lead): {"tmax": {**sc._joint(st["joint"]), "sources": {
        m: {"habit_fix": sc._num(st["habit_fix"][m]), "mse": sc._num(st["mse"][m])} for m in MODELS}}}}})
    hi, spread, w = pub._temperature(F.loc[target], pub._stats(scores, lead, "tmax"), cs.saved_joint(scores, lead, "tmax"))
    assert hi == pytest.approx(want.consensus, abs=.002) and spread == pytest.approx(want.spread, abs=.003)
    assert (st["joint"] is not None) == (lead in cs.JOINT_LEADS)
    assert w.sum() == pytest.approx(1) and w.max() <= cs.CAP + .02


def test_sources_that_miss_together_share_their_say():
    F, o = temps()
    st = cs.temperature_stats(F, o, 1, ISSUE)
    old = cs.temperature_weights(st["mse"], st["mse"].notna())
    new = cs.temperature_weights(st["mse"], st["mse"].notna(), st["joint"])
    assert new[list("abc")].sum() < old[list("abc")].sum()


def test_an_unknown_pair_or_no_matrix_keeps_the_old_weights():
    F, o = temps()
    st = cs.temperature_stats(F, o, 1, ISSUE)
    here = st["mse"].notna()
    old = cs.temperature_weights(st["mse"], here)
    broken = st["joint"].copy()
    broken.iloc[0, 1] = broken.iloc[1, 0] = np.nan
    pd.testing.assert_series_equal(cs.temperature_weights(st["mse"], here, broken), old)
    pd.testing.assert_series_equal(cs.temperature_weights(st["mse"], here, st["joint"].drop(columns="a", index="a")), old)
    assert cs.saved_joint({}, 1, "tmax") is None


@pytest.mark.parametrize("lead", [1, 3, 5, 6])
@pytest.mark.parametrize("seed", range(4))
def test_one_live_day_equals_the_tested_rain_method(lead, seed):
    F, o = rains(seed)
    st = cs.precip_stats(F, o, lead, ISSUE)
    target = ISSUE + dt.timedelta(days=lead)
    scores = saved({m: sc._rain_source(st, m) for m in MODELS})
    long = F.loc[:target].rename_axis("date").reset_index().melt("date", var_name="model", value_name="pcp")
    truth = o[o.index < ISSUE].rename("pcp").rename_axis("date").reset_index().assign(station="S")
    method = wd.wet_day if lead in cs.MATCH_LEADS else wd.live_rules
    want = method(long.assign(station="S", lead=lead), truth).pipe(lambda d: d[pd.to_datetime(d.date) == pd.Timestamp(target)]).iloc[0]
    assert pub._chance(F.loc[target], scores) == pytest.approx(want.chance, abs=.002)
    assert ("cut" in scores["a"]) == (lead in cs.MATCH_LEADS)


def test_drizzle_every_source_always_shows_is_dry_and_heavy_rain_stays_wet():
    cut, own = pd.Series(3., MODELS), pd.Series(.1, MODELS)
    assert cs.matched_chance(pd.Series(1.5, MODELS), cut, own, 1.0) == 0
    assert cs.matched_chance(pd.Series([3., 3., 1, 1, 1, 1], MODELS), cut + .5, own, 1.0) == .5     # the guard
    assert cs.matched_chance(pd.Series([3., 3., 1, 1, 1, 1], MODELS), cut + .5, own, .4) == 0        # not a wet call before


def test_town_weights_use_the_airport_pairs():
    F, o = temps()
    st = tb.lead_stats(F, F + 1, o, o, 2, ISSUE)
    assert st["joint"] is not None and st["joint"].shape == (6, 6)
    assert tb.lead_stats(F, F + 1, o, o, 6, ISSUE)["joint"] is None


def test_hours_use_the_same_pairs_and_the_newest_days():
    from wxc import hourly as hr
    F, o = temps()
    st = cs.temperature_stats(F, o, 1, ISSUE)
    var = {**sc._joint(st["joint"]), "sources": {m: {"mse": float(st["mse"][m])} for m in MODELS}}
    w = hr._temp_weights({"leads": {"1": {"tmax": var, "tmin": var}}}, 0, MODELS)
    pd.testing.assert_series_equal(w, cs.temperature_weights(st["mse"], st["mse"].notna(), st["joint"]), check_names=False, atol=1e-3)
    hours = pd.date_range("2026-05-01", "2026-06-30T23:00", freq="h")
    issue = dt.date(2026, 6, 20)
    known = [2.0 if hr.climate_date(t.to_pydatetime()) == issue - dt.timedelta(days=1) else 0.0 for t in hours]
    prev = {"a": {"hourly": {"time": [t.strftime("%Y-%m-%dT%H:%M") for t in hours], "temperature_2m_previous_day5": known}}}
    truth = pd.Series(0.0, [t.strftime("%Y-%m-%dT%H:00") for t in hours])
    cell = hr.hourly_habit(prev, truth, issue, ["a"])["a"]["5"]
    assert set(cell["n"]) == {30} and set(cell["bias"]) == {round(2 / 30, 2)}      # yesterday counts, at lead 5 too
