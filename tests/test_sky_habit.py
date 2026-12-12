"""Tests for the live sky word's pure functions (backend/wxc/sky_habit.py)."""
import datetime as dt
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "scripts"):
    sys.path.insert(0, str(p))

import thin_history as th  # noqa: E402
from wxc import sky  # noqa: E402
from wxc import sky_habit as sh  # noqa: E402
from wxc.nowcast import hour_key  # noqa: E402

KITIMAT = (54.0536, -128.6336)
SUMMER = dt.date(2026, 6, 21)
D0 = dt.date(2026, 1, 1)


def test_settings_are_the_preregistered_ones():
    assert (sh.BIAS_DAYS, sh.BIAS_MIN_OTH, sh.MIN_MODELS, sh.BREAKS_MAX) == (
        th.BIAS_DAYS, th.BIAS_MIN_OTH, th.MIN_MODELS, th.BREAKS_MAX)
    frozen = __import__("json").loads((ROOT / "docs/research/thin_history/frozen.json").read_text())
    assert float(frozen["B"]["m"]) == sh.M == 10.0
    assert sh.MIN_ELEV == sky.BREAKS_MIN_ELEV == 5.0
    assert sh.METHOD == "equal-habit-v1"
    assert set(sh.FOUR) == set(th.PLACE_IDS)


# --- daylit cloud ------------------------------------------------------------------

def _keys(day=SUMMER):
    return [hour_key(t) for t in sky.local_day_times(*KITIMAT, day, 5.0)]


def test_daylit_cloud_is_the_mean_over_daylit_hours_only():
    keys = _keys()
    cloud = {k: 40.0 for k in keys}
    cloud["2026-06-21T09:00"] = 100.0   # 01:00 PST: night, left out
    assert sh.daylit_cloud(cloud, *KITIMAT, SUMMER) == pytest.approx(40.0)
    cloud[keys[0]] = 100.0
    assert sh.daylit_cloud(cloud, *KITIMAT, SUMMER) == pytest.approx((40.0 * (len(keys) - 1) + 100) / len(keys))


def test_daylit_cloud_needs_half_the_daylit_hours():
    keys = _keys()
    half = (len(keys) + 1) // 2
    assert sh.daylit_cloud({k: 10.0 for k in keys[:half]}, *KITIMAT, SUMMER) == pytest.approx(10.0)
    assert sh.daylit_cloud({k: 10.0 for k in keys[:half - 1]}, *KITIMAT, SUMMER) is None
    assert sh.daylit_cloud({k: None for k in keys}, *KITIMAT, SUMMER) is None
    assert sh.daylit_cloud({}, *KITIMAT, SUMMER) is None


# --- habit fix ---------------------------------------------------------------------

def _series(start, values):
    return {start + dt.timedelta(days=i): v for i, v in enumerate(values) if v is not None}


def test_habit_fix_local_only_and_others_only():
    issue = D0 + dt.timedelta(days=40)
    local = {"a": _series(issue - dt.timedelta(days=5), [10.0] * 5)}
    got = sh.habit_fix(local, [], issue)["a"]
    assert got == {"b": 10.0, "n_local": 5, "n_others": 0}
    # others need 10 days together
    oth9 = [{"a": _series(issue - dt.timedelta(days=9), [4.0] * 9)}]
    assert sh.habit_fix({}, oth9, issue)["a"]["b"] is None
    oth10 = [{"a": _series(issue - dt.timedelta(days=5), [4.0] * 5)},
             {"a": _series(issue - dt.timedelta(days=5), [6.0] * 5)}]
    assert sh.habit_fix({}, oth10, issue)["a"] == {"b": 5.0, "n_local": 0, "n_others": 10}


def test_habit_fix_pools_with_m_10():
    issue = D0 + dt.timedelta(days=40)
    local = {"a": _series(issue - dt.timedelta(days=20), [10.0] * 20)}
    others = [{"a": _series(issue - dt.timedelta(days=30), [-5.0] * 30)}]
    b = sh.habit_fix(local, others, issue)["a"]["b"]
    assert b == pytest.approx((20 * 10.0 + 10 * -5.0) / 30)


def test_habit_fix_window_is_the_30_days_before_the_issue_date():
    issue = D0 + dt.timedelta(days=60)
    s = {issue: 99.0, issue - dt.timedelta(days=31): 99.0, issue - dt.timedelta(days=30): 1.0,
         issue - dt.timedelta(days=1): 3.0}
    got = sh.habit_fix({"a": s}, [], issue)["a"]
    assert got["n_local"] == 2 and got["b"] == pytest.approx(2.0)


@pytest.mark.parametrize("seed", range(6))
def test_habit_fix_equals_the_reference_on_random_data_with_nans(seed):
    rng = np.random.default_rng(seed)
    J, D = 9, 120
    def arr(p_nan):
        E = rng.normal(5, 15, (J, D))
        E[rng.random((J, D)) < p_nan] = np.nan
        return E
    E_loc = arr(rng.uniform(0.2, 0.95))
    E_oths = [arr(rng.uniform(0.3, 0.97)) for _ in range(3)]
    E_loc[2, :] = np.nan            # a model with no local record
    for e in E_oths:
        e[4, :] = np.nan            # a model with no record elsewhere
    models = [f"m{j}" for j in range(J)]

    def as_dicts(E):
        return {models[j]: {D0 + dt.timedelta(days=d): float(E[j, d]) for d in range(D) if not np.isnan(E[j, d])}
                for j in range(J)}
    loc, oths = as_dicts(E_loc), [as_dicts(e) for e in E_oths]
    for i in (0, 1, 5, 29, 30, 31, 64, 119):
        b_ref, _ = th.habit_and_error_ref(E_loc, E_oths, i, None, 10.0)
        got = sh.habit_fix(loc, oths, D0 + dt.timedelta(days=i))
        for j, mdl in enumerate(models):
            g = got.get(mdl, {}).get("b")
            if np.isnan(b_ref[j]):
                assert g is None, (i, mdl)
            else:
                assert g == pytest.approx(b_ref[j], abs=1e-9), (i, mdl)


def test_searched_place_uses_all_four_places():
    issue = D0 + dt.timedelta(days=40)
    four = [{"a": _series(issue - dt.timedelta(days=3), [float(v)] * 3)} for v in (1, 2, 3, 4)]
    got = sh.habit_fix({}, four, issue)["a"]
    assert got["b"] == pytest.approx(2.5) and got["n_others"] == 12


def test_errors_are_model_minus_goes_cloud():
    models = [{"date": "2026-01-02", "lead": {"1": {"a": 80.0, "b": None}, "2": {"a": 60.0}}},
              {"date": "2026-01-03", "lead": {"1": {"a": 50.0}}}]
    truth = [{"date": "2026-01-02", "source": "goes", "cloud": 70.0},
             {"date": "2026-01-03", "source": "observer", "cloud": 0.0}]
    assert sh.errors(models, truth, 1) == {"a": {dt.date(2026, 1, 2): 10.0}}
    assert sh.errors(models, truth, 2) == {"a": {dt.date(2026, 1, 2): -10.0}}


# --- the day word --------------------------------------------------------------------

def test_day_word_needs_five_models_with_a_habit_fix():
    C = {f"m{j}": 50.0 for j in range(6)}
    b = {f"m{j}": 0.0 for j in range(4)}
    assert sh.day_word(C, b, 2) is None
    b["m4"] = 0.0
    w = sh.day_word(C, b, 2)
    assert w["models"] == 5 and w["class"] == "partly" and w["sky_breaks"] is False


def test_day_word_mean_of_fixed_cloud_clipped():
    C = {f"m{j}": 98.0 for j in range(5)}
    b = {f"m{j}": -10.0 for j in range(5)}
    w = sh.day_word(C, b, 2)
    assert w["cloud"] == 100.0 and w["class"] == "cloudy"
    w = sh.day_word({f"m{j}": 5.0 for j in range(5)}, {f"m{j}": 20.0 for j in range(5)}, 2)
    assert w["cloud"] == 0.0 and w["class"] == "clear"


def test_day_word_breaks_count_raw_cloud_of_models_with_a_fix():
    # fixed mean is cloudy (C - b = 90); two models show raw C <= 70, a third has no fix
    C = {"a": 65.0, "b": 70.0, "c": 95.0, "d": 95.0, "e": 95.0, "f": 10.0}
    b = {"a": -25.0, "b": -20.0, "c": 5.0, "d": 5.0, "e": 5.0}
    w = sh.day_word(C, b, 2)
    assert w["class"] == "cloudy" and w["breaks_count"] == 2 and w["sky_breaks"] is True
    assert sh.day_word(C, b, 3)["sky_breaks"] is False


@pytest.mark.parametrize("seed", range(4))
def test_day_word_equals_weighted_words_equal(seed):
    rng = np.random.default_rng(seed)
    R, J = 300, 9
    C = rng.uniform(0, 100, (R, J))
    B = rng.normal(0, 20, (R, J))
    C[rng.random((R, J)) < 0.25] = np.nan
    B[rng.random((R, J)) < 0.25] = np.nan
    M = np.ones((R, J))
    k = 2
    ref, _, _ = th.weighted_words(C, B, M, k, equal=True)
    for r in range(R):
        Cd = {f"m{j}": (None if np.isnan(C[r, j]) else float(C[r, j])) for j in range(J)}
        bd = {f"m{j}": (None if np.isnan(B[r, j]) else float(B[r, j])) for j in range(J)}
        w = sh.day_word(Cd, bd, k)
        assert (None if w is None else sh.word4(w["class"], w["sky_breaks"])) == ref[r]


def test_word4():
    assert sh.word4("clear", False) == "sunny"
    assert sh.word4("partly", True) == "partly"
    assert sh.word4("cloudy", True) == "breaks"
    assert sh.word4("cloudy", False) == "cloudy"
    assert sh.word4("rain", False) is None


def test_week_bootstrap_equals_the_reference():
    rng = np.random.default_rng(3)
    dates = [D0 + dt.timedelta(days=int(i)) for i in sorted(rng.integers(0, 90, 400))]
    diff = rng.choice([-1.0, 0.0, 1.0], 400)
    assert sh.week_bootstrap(diff, dates) == th.week_bootstrap(diff, dates)


def test_history_check_targets_are_posthoc_md():
    import re
    import sky_habit_history as hh
    text = (ROOT / "docs/research/thin_history/posthoc.md").read_text().split("## B.")[1]
    got = {}
    for m in re.finditer(r"\| (2025|2026) \| ([a-z-]+) \| \d+ \| ([\d.]+)% \| ([\d.]+)% \|", text):
        got[(m.group(1), m.group(2))] = (float(m.group(3)), float(m.group(4)))
    assert got == hh.POSTHOC
    check = (ROOT / "docs/research/thin_history/live_rule_check.md").read_text()
    assert check.count("Match within 0.1 point: yes, every row.") == 2
