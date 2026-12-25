"""backend/scripts/wet_day.py: no look-ahead, the live rules rebuilt exactly, and rule M and rule Z."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend" / "scripts"), str(ROOT / "backend")]
import wet_day as wd  # noqa: E402
from wxc import consensus as cs  # noqa: E402

MODELS = ["a", "b", "c", "d", "e"]
KEYS = ["station", "date", "lead"]


def sample(days=260, stations=("S1", "S2"), leads=(1, 3), seed=0, drizzle=0.6):
    """Made-up weather: wet on a third of days; every model also rains 1 to 2.5 mm on many dry days."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2025-01-01", periods=days, freq="D")
    f, t = [], []
    for s in stations:
        gauge = np.where(rng.random(days) < 0.33, np.round(rng.gamma(1.2, 6.0, days) + 1.0, 1), 0.0)
        t.append(pd.DataFrame({"station": s, "date": dates, "tmax": 10.0, "tmin": 3.0, "pcp": gauge}))
        shared = rng.random(days) < drizzle                      # the models drizzle together
        for lead in leads:
            for i, m in enumerate(MODELS):
                light = np.where(shared & (rng.random(days) < 0.9), rng.uniform(1.0, 2.5, days), 0.0)
                pcp = np.where(gauge > 0, gauge * rng.uniform(0.6, 1.4, days) + 1.0, light)
                f.append(pd.DataFrame({"station": s, "date": dates, "model": m, "lead": lead, "pcp": np.round(pcp, 2),
                                       "tmax": 10.0 + i + rng.normal(0, 1, days), "tmin": 3.0 + rng.normal(0, 1, days)}))
    return pd.concat(f, ignore_index=True), pd.concat(t, ignore_index=True)


@pytest.fixture(scope="module")
def data():
    return sample()


@pytest.fixture(scope="module")
def full(data):
    return wd.wet_day(*data)


def test_one_row_per_station_date_and_lead(data, full):
    f, _ = data
    assert list(full.columns) == ["station", "date", "lead", "chance", "wet", "amount"]
    assert len(full) == len(f.drop_duplicates(KEYS)) and not full.duplicated(KEYS).any()
    assert full.chance.between(0, 1).all() and (full.amount >= 0).all() and full.wet.dtype == bool
    assert (full.amount[~full.wet] == 0).all()                   # rule Z
    assert ((full.chance >= 0.5) == full.wet).all()              # the word is wet exactly at 50% or more


def test_no_look_ahead_in_the_gauge(data, full):
    """A forecast for day D at lead L may use the gauge up to D - L - 1 only: change every later reading."""
    f, t = data
    split = pd.Timestamp("2025-06-01")
    later = t.copy()
    late = later.date >= split
    later.loc[late, "pcp"] = np.where(later.loc[late, "pcp"] >= 1.0, 0.0, 9.0)       # every later day flips
    changed = wd.wet_day(f, later)
    for lead in (1, 3):
        safe = (full.lead == lead) & (full.date <= split + pd.Timedelta(days=lead))   # D - L - 1 < split
        pd.testing.assert_frame_equal(full[safe], changed[safe])
        after = (full.lead == lead) & (full.date > split + pd.Timedelta(days=lead))
        assert not full[after].equals(changed[after])            # the test can fail: later days do move


@pytest.mark.parametrize("lead", [1, 2, 3, 5])
def test_cutoff_window_ends_exactly_at_issue_minus_one(lead):
    """Flip one gauge day: cut-offs up to that day + lead must not move, and the next day's must."""
    days = pd.date_range("2025-01-01", periods=220, freq="D")
    rng = np.random.default_rng(7)
    gauge = pd.Series(np.where(rng.random(220) < 0.4, rng.uniform(1.0, 20.0, 220), 0.0), index=days)
    F = pd.DataFrame({m: gauge * rng.uniform(0.5, 1.5, 220) + rng.uniform(0.3, 2.5, 220) for m in MODELS}, index=days)
    cut = wd.matched_cutoffs(F, gauge, lead)
    for i in (60, 97, 140, 201):
        flipped = gauge.copy()
        flipped.iloc[i] = 0.0 if gauge.iloc[i] >= 1.0 else 9.0
        moved = wd.matched_cutoffs(F, flipped, lead)
        first = i + lead + 1                                     # the first forecast made after day i was known
        pd.testing.assert_frame_equal(cut.iloc[:first], moved.iloc[:first])
        assert (cut.iloc[first] != moved.iloc[first]).any()
        wetter = F.copy()
        wetter.iloc[i] += 50.0                                   # one forecast far too wet
        moved = wd.matched_cutoffs(wetter, gauge, lead)
        pd.testing.assert_frame_equal(cut.iloc[:first], moved.iloc[:first])


def test_no_look_ahead_in_the_forecasts(data, full):
    """Forecasts for later days, and a gauge that is not in yet, change nothing."""
    f, t = data
    split = pd.Timestamp("2025-06-01")
    later = f.copy()
    late = later.date > split
    later.loc[late, "pcp"] = later.loc[late, "pcp"].to_numpy()[::-1] * 2 + 1
    changed = wd.wet_day(later, t)
    pd.testing.assert_frame_equal(full[full.date <= split], changed[changed.date <= split])
    assert not full[full.date > split].equals(changed[changed.date > split])


@pytest.mark.parametrize("day, lead", [("2025-04-20", 1), ("2025-07-04", 3), ("2025-09-15", 1), ("2025-09-15", 3)])
def test_row_equals_a_run_that_stops_at_issue_time(data, full, day, lead):
    """Cut the tables to what existed when the forecast was made: the row must be identical."""
    f, t = data
    day = pd.Timestamp(day)
    known = wd.wet_day(f[f.date <= day], t[t.date <= day - pd.Timedelta(days=lead + 1)])
    pick = lambda d: d[(d.date == day) & (d.lead == lead)].reset_index(drop=True)
    pd.testing.assert_frame_equal(pick(full), pick(known))
    assert len(pick(full)) == 2                                  # both stations


def test_live_rules_match_the_live_code(data):
    """Chance C1 and amount B2 with rule W, against wxc.consensus for single issue dates."""
    f, t = data
    live = wd.live_rules(f, t)
    for lead in (1, 3):
        g = f[(f.station == "S1") & (f.lead == lead)]
        days = pd.Index(pd.date_range(g.date.min(), g.date.max()).date)
        wide = lambda v: g.pivot(index="date", columns="model", values=v).set_axis(days)
        F, gauge = wide("pcp"), t[t.station == "S1"].set_index("date").pcp.set_axis(days)
        temp = cs.rain_temperature(wide("tmax"), wide("tmin"))
        ours = live[(live.station == "S1") & (live.lead == lead)].set_index("date")
        assert np.allclose(ours.chance, cs.rain_consensus(F, gauge, lead)["pop"], atol=1e-12)
        trimmed = 0
        for target in days[[100, 150, 201, 259]]:
            issue = target - pd.Timedelta(days=lead).to_pytimedelta()
            stats = cs.precip_stats(F, gauge, lead, issue, temp)
            before = cs.rain_consensus(F, gauge.where(days < issue), lead).consensus.loc[target]
            factor = cs.rain_multiplier(before, temp.loc[target], stats["trim"])
            trimmed += factor != 1
            assert ours.amount.loc[pd.Timestamp(target)] == pytest.approx(before * factor, abs=1e-9)
        assert trimmed >= 2                                      # rule W was really at work


def test_cutoff_is_the_amount_reached_as_often_as_the_gauge_is_wet():
    days = pd.date_range("2025-01-01", periods=200, freq="D")
    rng = np.random.default_rng(3)
    gauge = pd.Series(np.where(rng.random(200) < 0.4, rng.uniform(1.0, 20.0, 200), 0.0), index=days)
    F = pd.DataFrame({"triple": 3 * gauge, "drizzle": gauge + 2.2, "low": gauge * 0.1}, index=days)
    cut = wd.matched_cutoffs(F, gauge, 1)
    assert (cut.iloc[: wd.MATCH_LEAST + 1] == wd.WET_MM).all().all()       # no record yet: the live cut-off
    late = cut.iloc[150:]
    assert late.triple.between(3.0, wd.CUT_HIGH).all()                    # three times the gauge: at least 3 mm
    assert late.drizzle.between(3.2, wd.CUT_HIGH).all()                   # 2.2 mm on every dry day never votes
    assert late.low.between(wd.CUT_LOW, 0.5).all()                        # a model that runs dry votes sooner
    for m in F:                                                           # matched: as many wet votes as wet days
        day = 180
        window = slice(day - 1 - wd.MATCH_DAYS, day - 1)                  # rows up to D - lead - 1
        raw = np.sort(F[m].iloc[window].to_numpy())[::-1][int((gauge.iloc[window] >= 1).sum()) - 1]
        assert cut[m].iloc[day] == pytest.approx(np.clip(raw, wd.CUT_LOW, wd.CUT_HIGH))


def test_shared_drizzle_no_longer_makes_a_wet_day(data):
    f, t = data
    d = wd.paired(f, t, "2025-04-01")
    m = wd.marks(d)
    assert m["false_wet_live"] > 150 and m["false_wet_new"] < 0.2 * m["false_wet_live"]
    assert m["right_new"] > m["right_live"] + 10 and m["right_low"] > 0
    assert m["heavy_change_per_100"] <= 1.0 and m["miss_change"] < 0


def one_day(amounts, history=120):
    """A dry-climate record where every model drizzles 1.2 mm daily, then one day with the given amounts."""
    days = pd.date_range("2025-01-01", periods=history + 1, freq="D")
    rng = np.random.default_rng(5)
    gauge = np.where(rng.random(history + 1) < 0.2, 8.0, 0.0)
    f = pd.concat(pd.DataFrame({"station": "S", "date": days, "model": m, "lead": 1, "tmax": 9.0, "tmin": 4.0,
                                "pcp": np.r_[np.where(gauge[:-1] > 0, 9.0 + i, 1.2), amounts[i]]}) for i, m in enumerate(MODELS))
    t = pd.DataFrame({"station": "S", "date": days, "pcp": gauge})
    return f, t, days[-1]


@pytest.mark.parametrize("amounts, wet", [
    ([1.2, 1.2, 1.2, 1.2, 1.2], False),      # the usual drizzle: live says wet, matched vote says dry
    ([1.2, 1.2, 1.2, 3.0, 3.5], True),       # two models at 3 mm or more: the guard keeps the live wet call
    ([1.2, 1.2, 1.2, 1.2, 6.0], False),      # one model is not enough
    ([0.0, 0.0, 0.0, 4.0, 5.0], False),      # the guard never turns a live dry call wet
    ([9.0, 9.5, 10.0, 0.0, 0.0], True)])     # a matched majority
def test_word_and_guard(amounts, wet):
    f, t, day = one_day(amounts)
    live = wd.live_rules(f, t).set_index("date").loc[day]
    new = wd.wet_day(f, t).set_index("date").loc[day]
    assert bool(live.wet) == (sum(a >= 1.0 for a in amounts) >= 3)
    assert bool(new.wet) is wet
    assert new.amount == (pytest.approx(live.amount) if wet else 0.0)
    assert (new.chance >= 0.5) == wet
    if amounts == [1.2, 1.2, 1.2, 3.0, 3.5]:
        assert new.chance == 0.5                                  # kept wet by the guard: shown as 50%


def test_station_without_a_gauge_keeps_the_live_call(data):
    f, t = data
    f = f[f.station == "S1"]
    new, live = wd.wet_day(f, t[t.station == "S2"]), wd.live_rules(f, t[t.station == "S2"])
    assert np.allclose(new.chance, live.chance) and (new.wet == live.wet).all()
    assert np.allclose(new.amount, live.amount.where(live.wet, 0.0))


def test_messy_tables(data, full):
    """Text dates and ids, shuffled rows, a repeated row, a negative amount and a missing gauge day."""
    f, t = data
    f2 = pd.concat([f, f.iloc[:3]]).sample(frac=1, random_state=0).assign(date=lambda x: x.date.dt.strftime("%Y-%m-%d"))
    t2 = t.sample(frac=1, random_state=0).assign(date=lambda x: x.date.dt.strftime("%Y-%m-%d"))
    out = wd.wet_day(f2, t2)
    assert out.date.map(type).eq(str).all()
    pd.testing.assert_frame_equal(out.assign(date=pd.to_datetime(out.date)), full)
    f3, t3 = f.copy(), t.copy()
    f3.loc[f3.index[5], "pcp"], t3.loc[t3.index[40], "pcp"] = -0.4, np.nan
    out = wd.wet_day(f3, t3)
    assert len(out) == len(full) and out.chance.notna().all() and (out.amount >= 0).all()
    assert wd.wet_day(f.iloc[:0], t).empty
    few = f[(f.station == "S1") & (f.date < "2025-01-05")].assign(lead=5)       # four days, shorter than the lead
    assert len(wd.wet_day(few, t)) == 4


def test_week_interval_moves_whole_weeks():
    dates = pd.date_range("2025-01-06", periods=140, freq="D")
    diff = np.repeat(np.arange(20) % 2, 7).astype(float)         # every other week is all ones
    mean, low, high = wd.week_interval(diff, dates)
    assert mean == pytest.approx(0.5) and low < 0.5 < high
    assert high - low > 0.3                                      # far wider than 140 independent days would give
