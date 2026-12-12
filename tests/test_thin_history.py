"""Thin-history adaptive estimates (docs/ALGORITHM.md, pre-registered 11 Dec 2026, second
attempt on 2026): the pooling, walk-forward and scoring functions in
backend/scripts/thin_history.py. Synthetic data only; no cache needed."""
import datetime as dt
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import thin_history as th  # noqa: E402
import word_certainty as wc  # noqa: E402

INF = math.inf
D0 = dt.date(2024, 1, 1)


# --- A: pooling ------------------------------------------------------------------------

def test_recency_weight():
    assert th.recency_weight(np.array([0.0, 30.0]), INF).tolist() == [1.0, 1.0]
    assert th.recency_weight(np.array([0.0, 30.0, 60.0]), 30).tolist() == pytest.approx([1.0, 0.5, 0.25])


def test_shrink():
    assert th.shrink(0.0, 0.0, 0.7, 20) == pytest.approx(0.7)       # no days: the prior
    assert th.shrink(5.0, 10.0, 0.7, INF) == pytest.approx(0.7)     # infinite strength: the prior
    assert th.shrink(10.0, 20.0, 1.0, 20) == pytest.approx(0.75)    # n / (n + m) on the own rate
    assert th.shrink(0.0, 20.0, 1.0, 20) == pytest.approx(0.5)


def row(place, date, hit, word="cloudy", agree="80plus", lead=1, sky=None):
    sky_hit = np.nan if word == "wet" else (hit if sky is None else sky)
    return {"place": place, "lead": lead, "date": date, "month": date.month, "season": wc.season(date),
            "word": word, "agree": agree, "w1": float(hit), "w1_sky": float(sky_hit)}


def target(place, date, word="cloudy", agree="80plus", lead=1):
    return {"place": place, "lead": lead, "date": date, "month": date.month, "season": wc.season(date),
            "word": word, "agree": agree}


def winter_days(n, start=dt.date(2024, 1, 1)):
    return [start + dt.timedelta(days=k) for k in range(n)]


def test_new_place_gets_the_wider_rate_and_learns_with_days():
    days = winter_days(40)
    hist = [row("terrace", d, 1) for d in days] + [row("lakelse-lake", d, 1) for d in days]
    t = target("kitimat", dt.date(2024, 2, 15))
    # no own days: the wider rate (other places all hit)
    assert th.estimate_one(pd.DataFrame(hist), t, m=20, h=INF) == pytest.approx(0.99)  # clipped
    # 20 own misses with m = 20: halfway between own (0) and wider (1)
    own = [row("kitimat", d, 0) for d in days[:20]]
    p = th.estimate_one(pd.DataFrame(hist + own), t, m=20, h=INF)
    assert p == pytest.approx(0.5)
    # more own days: more weight on the own record
    own40 = [row("kitimat", d, 0) for d in days]
    assert th.estimate_one(pd.DataFrame(hist + own40), t, m=20, h=INF) == pytest.approx(20 / 60)


def test_wider_rate_never_uses_the_place_itself():
    days = winter_days(40)
    others = [row("terrace", d, 1) for d in days]
    own = [row("kitimat", d, 0) for d in days]
    t = target("kitimat", dt.date(2024, 2, 15))
    df = pd.DataFrame(others + own)
    # wider only (m infinite): the place's own misses must not pull it down
    assert th.estimate_one(df, t, m=INF, h=INF) == pytest.approx(0.99)


def test_same_kind_place_counts_more_than_the_rest():
    days = winter_days(60)
    # MK Bay Marina (Kitimat's pair) always hits; Terrace and Lakelse Lake always miss
    hist = ([row("mk-bay-marina", d, 1) for d in days] + [row("terrace", d, 0) for d in days]
            + [row("lakelse-lake", d, 0) for d in days])
    t = target("kitimat", dt.date(2024, 2, 20))
    p = th.estimate_one(pd.DataFrame(hist), t, m=INF, h=INF)
    assert p > 0.5   # the other coastal place pulls Kitimat's prior above all places' 1 in 3


def test_no_station_target_uses_sky_only_hits_of_other_places():
    days = winter_days(40)
    # Kitimat's sky was right every day but the gauge was wet: w1 0, sky-only 1
    hist = [row("kitimat", d, 0, sky=1) for d in days]
    df = pd.DataFrame(hist)
    t_nostation = target("mk-bay-marina", dt.date(2024, 2, 15))
    t_station = target("terrace", dt.date(2024, 2, 15))
    assert th.estimate_one(df, t_nostation, m=INF, h=INF) == pytest.approx(0.99)
    assert th.estimate_one(df, t_station, m=INF, h=INF) == pytest.approx(0.01)


def test_recency_favours_recent_days():
    days = winter_days(60)
    hist = [row("terrace", d, 0 if k < 30 else 1) for k, d in enumerate(days)]
    t = target("kitimat", dt.date(2024, 3, 2))
    flat = th.estimate_one(pd.DataFrame(hist), t, m=INF, h=INF)
    recent = th.estimate_one(pd.DataFrame(hist), t, m=INF, h=10)
    assert recent > flat


def test_truncation_drops_older_own_days():
    days = winter_days(60)
    others = [row("terrace", d, 1) for d in days]
    own_old = [row("kitimat", d, 0) for d in days[:40]]     # before the 7-day window
    t = target("kitimat", dt.date(2024, 3, 1))              # issue 29 Feb; window 22 to 28 Feb
    with_old = pd.DataFrame(others + own_old)
    assert th.estimate_one(with_old, t, m=20, h=INF, T=7) == pytest.approx(
        th.estimate_one(pd.DataFrame(others), t, m=20, h=INF, T=7))
    assert th.estimate_one(with_old, t, m=20, h=INF, T=0) == pytest.approx(
        th.estimate_one(with_old, t, m=INF, h=INF))


# --- A: walk-forward and no look-ahead ---------------------------------------------------

def synthetic_rows(n_days=200, seed=1):
    rng = np.random.default_rng(seed)
    out = []
    for k in range(n_days):
        d = D0 + dt.timedelta(days=k)
        for pl in th.PLACE_IDS:
            for lead in (1, 2, 3):
                if rng.random() < 0.15:
                    continue
                words = th.WORDS5 if th.STATION[pl] else th.WORDS5[:4]
                w = words[rng.integers(len(words))]
                a = th.AGREE[rng.integers(3)]
                hit = float(rng.random() < 0.6)
                sky = np.nan if w == "wet" else (hit if not th.STATION[pl] else float(rng.random() < 0.7))
                out.append({"place": pl, "lead": lead, "date": d, "month": d.month, "season": wc.season(d),
                            "word": w, "agree": a, "w1": hit, "w1_sky": sky})
    return pd.DataFrame(out)


@pytest.mark.parametrize("m,h,T", [(20, INF, None), (5, 30, None), (80, 120, 14), (INF, 60, None),
                                   (10, INF, 0), (40, 30, 60)])
def test_fast_arrays_match_the_reference(m, h, T):
    rows = synthetic_rows()
    arr = th.WordArrays(rows)
    test = rows[rows.date >= dt.date(2024, 5, 1)].sample(60, random_state=0)
    fast = arr.predict(test, m, h, T)
    ref = [th.estimate_one(rows, r, m, h, T) for _, r in test.iterrows()]
    assert np.allclose(fast, ref, atol=1e-9)


def test_no_look_ahead():
    rows = synthetic_rows()
    t = rows[(rows.date == dt.date(2024, 5, 20)) & (rows.lead == 2)].iloc[[0]]
    issue = dt.date(2024, 5, 18)
    later = rows.date >= issue      # days not yet known when this forecast is issued
    altered = rows.copy()
    altered.loc[later, "w1"] = 1.0 - altered.loc[later, "w1"]
    altered.loc[later, "w1_sky"] = 1.0 - altered.loc[later, "w1_sky"]
    for m, h, T in ((20, INF, None), (5, 30, 30)):
        a = th.WordArrays(rows).predict(t, m, h, T)[0]
        b = th.WordArrays(altered).predict(t, m, h, T)[0]
        assert a == pytest.approx(b, abs=1e-12)
        r = t.iloc[0]
        assert th.estimate_one(rows, r, m, h, T) == pytest.approx(th.estimate_one(altered, r, m, h, T), abs=1e-12)
    # a day that was known (the day before the issue day) does change it
    known = rows.date == issue - dt.timedelta(days=1)
    changed = rows.copy()
    changed.loc[known, "w1"] = 1.0 - changed.loc[known, "w1"]
    changed.loc[known, "w1_sky"] = 1.0 - changed.loc[known, "w1_sky"]
    assert th.WordArrays(rows).predict(t, 5, 30)[0] != pytest.approx(th.WordArrays(changed).predict(t, 5, 30)[0])


def test_arrays_ignore_rows_after_the_end_date():
    rows = synthetic_rows()
    end = dt.date(2024, 4, 30)
    t = rows[(rows.date == dt.date(2024, 5, 20)) & (rows.place == "terrace")].iloc[[0]]
    altered = rows.copy()
    after = altered.date > end
    altered.loc[after, "w1"] = 0.0
    altered.loc[after & altered.w1_sky.notna(), "w1_sky"] = 0.0
    a = th.WordArrays(rows, end=end).predict(t, 20, 60)[0]
    b = th.WordArrays(altered, end=end).predict(t, 20, 60)[0]
    assert a == pytest.approx(b, abs=1e-12)
    # without the end date the May days count (sanity)
    assert th.WordArrays(rows).predict(t, 20, 60)[0] != pytest.approx(th.WordArrays(altered).predict(t, 20, 60)[0])


def test_climatology_walk_forward():
    days = winter_days(70)   # 1 Jan to 10 Mar 2024
    rows = pd.DataFrame([row("terrace", d, 1 if d.month == 1 else 0) for d in days])
    arr = th.WordArrays(rows)
    t_feb = pd.DataFrame([target("terrace", dt.date(2024, 2, 10))])     # 8 February days known: under 20
    t_mar = pd.DataFrame([target("terrace", dt.date(2024, 3, 9))])      # 7 March days known: under 20
    t_feb_late = pd.DataFrame([target("terrace", dt.date(2024, 2, 29))])  # 27 February days known
    assert arr.climatology(t_feb)[0] == pytest.approx(31 / 39)          # place and lead: 31 hits in 39 days
    assert arr.climatology(t_feb_late)[0] == pytest.approx(0.0)         # own month, 20 or more days
    assert arr.climatology(t_mar)[0] == pytest.approx(31 / 67)


# --- B: pooled habit fix and error ---------------------------------------------------------

def test_combine():
    n = np.array([0.0, 10.0, 10.0, 3.0, 0.0])
    loc = np.array([np.nan, 2.0, 2.0, 4.0, np.nan])
    oth = np.array([5.0, 8.0, np.nan, 1.0, np.nan])
    out = th.combine(n, loc, oth, 10.0)
    assert out[0] == pytest.approx(5.0)             # no local days: others
    assert out[1] == pytest.approx(5.0)             # (10 x 2 + 10 x 8) / 20
    assert out[2] == pytest.approx(2.0)             # others missing: local alone
    assert out[3] == pytest.approx((3 * 4 + 10 * 1) / 13)
    assert np.isnan(out[4])
    assert th.combine(n, loc, oth, INF)[1] == pytest.approx(8.0)
    # local only with a minimum: under it the local part is missing
    lo = th.combine(n, loc, np.full(5, np.nan), 0.0, local_min=10)
    assert np.isnan(lo[3]) and lo[1] == pytest.approx(2.0)


def random_errors(seed=2, J=4, D=150):
    rng = np.random.default_rng(seed)
    E = [rng.normal(rng.normal(0, 8, size=(J, 1)), 12, size=(J, D)) for _ in range(4)]
    for e in E:
        e[rng.random(e.shape) < 0.2] = np.nan
    E[0][1, :] = np.nan        # a model with no local record
    return E


@pytest.mark.parametrize("m,T,local_min,use_others", [(20, None, (1, 1), True), (5, 14, (1, 1), True),
                                                      (INF, None, (1, 1), True), (0.0, None, (10, 20), False),
                                                      (40, 0, (1, 1), True)])
def test_habit_and_error_fast_matches_reference(m, T, local_min, use_others):
    E = random_errors()
    issues = np.array([70, 90, 120, 149])
    B, M = th.habit_and_error(E[0], E[1:], issues, T, m, local_min, use_others)
    for r, i in enumerate(issues):
        b, mse = th.habit_and_error_ref(E[0], E[1:], int(i), T, m, local_min, use_others)
        assert np.allclose(B[r], b, equal_nan=True, atol=1e-9)
        assert np.allclose(M[r], mse, equal_nan=True, atol=1e-9)


def test_habit_and_error_no_look_ahead():
    E = random_errors()
    i = 100
    b, mse = th.habit_and_error_ref(E[0], E[1:], i, None, 20)
    E2 = [e.copy() for e in E]
    for e in E2:
        e[:, i:] = 99.0            # days from the issue day on are not known yet
    b2, mse2 = th.habit_and_error_ref(E2[0], E2[1:], i, None, 20)
    assert np.allclose(b, b2, equal_nan=True) and np.allclose(mse, mse2, equal_nan=True)
    B2, M2 = th.habit_and_error(E2[0], E2[1:], np.array([i]), None, 20)
    assert np.allclose(B2[0], b, equal_nan=True) and np.allclose(M2[0], mse, equal_nan=True)


def test_new_place_uses_other_places_habit_fix():
    J, D = 2, 100
    E_loc = np.full((J, D), np.nan)
    E_oth = [np.full((J, D), 10.0), np.full((J, D), 10.0)]
    b, mse = th.habit_and_error_ref(E_loc, E_oth, 80, None, 20)
    assert b.tolist() == [10.0, 10.0] and mse.tolist() == [0.0, 0.0]


# --- B: the weighted word ----------------------------------------------------------------

def test_equal_weights_give_the_shipped_count():
    C = np.array([[90, 90, 90, 60, 65, 95, 99, 88, 92.0]])     # 2 models at 70% or less
    Bz = np.zeros_like(C)
    M = np.ones_like(C)
    w2, _, n2 = th.weighted_words(C, Bz, M, k=2, equal=True)
    w3, _, _ = th.weighted_words(C, Bz, M, k=3, equal=True)
    assert n2[0] == 9 and w2[0] == "breaks" and w3[0] == "cloudy"


def test_weighted_words_classes_habit_fix_and_fallback():
    C = np.array([[50, 50, 50, 50, 50.0], [20, 20, 20, 20, 20.0], [90, 90, 90, np.nan, np.nan]])
    Bz = np.array([[0, 0, 0, 0, 0.0], [-20, -20, -20, -20, -20.0], [0, 0, 0, 0, 0.0]])
    M = np.ones_like(C)
    words, probs, n = th.weighted_words(C, Bz, M, k=2)
    assert words[0] == "partly"
    assert words[1] == "partly"            # 20% forecast, models read 20 points too clear: 40%
    assert words[2] is None and n[2] == 3  # fewer than 5 weighted models: the shipped word instead
    assert probs[0].tolist() == pytest.approx([0.0, 1.0, 0.0])


def test_weighted_words_lean_on_the_better_model():
    # model 0 (error 1) says clear, four poor models (error 100) say cloudy
    C = np.array([[10, 90, 90, 90, 90.0]])
    M = np.array([[1.0, 100, 100, 100, 100]])
    words, _, _ = th.weighted_words(C, np.zeros_like(C), M, k=9)
    eq, _, _ = th.weighted_words(C, np.zeros_like(C), M, k=9, equal=True)
    assert eq[0] == "cloudy"
    # with the 35% cap the good model gets 0.35: 0.35 x 10 + 0.65 x 90 = 62 (partly)
    assert words[0] == "partly"


def test_chance_pass_rate():
    # 1,000 days all said 50%: a calibrated bin of 1,000 days almost never misses by 5 points
    assert th.chance_pass_rate(np.full(1000, 0.5), draws=200) > 0.99
    # 100 days said 50%: the standard error is 5 points, so it misses often
    assert th.chance_pass_rate(np.full(100, 0.5), draws=400) < 0.85


def test_week_bootstrap():
    dates = [dt.date(2026, 1, 1) + dt.timedelta(days=k) for k in range(70)]
    lo, hi = th.week_bootstrap(np.full(70, 0.25), dates)
    assert lo == pytest.approx(0.25) and hi == pytest.approx(0.25)
    rng = np.random.default_rng(0)
    lo, hi = th.week_bootstrap(rng.choice([-1.0, 0.0, 1.0], 70), dates)
    assert lo < hi
