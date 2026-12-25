"""Tests for backend/scripts/sky_word2.py (rule S2). numpy and pandas only.

    python -m pytest tests/test_sky_word2.py -q          # or: python tests/test_sky_word2.py
    SKY_WORD2_DATA=<folder with cloud_hourly.csv.gz, sky_truth.csv.gz, airport_cloud.csv.gz, stations.csv>
        adds the tests on the real hand-out (the live rule against the repo's own figures, no look-ahead).
"""
from __future__ import annotations

import datetime as dt
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "scripts"))
import sky_word2 as sw  # noqa: E402

DATA = os.environ.get("SKY_WORD2_DATA")
COORDS = {"alpha": (54.05, -128.63), "beta": (54.52, -128.61), "delta": (53.98, -128.65), "gamma": (54.40, -128.52)}
MODELS = sw.POOL[:7]


# ----------------------------------------------------------------------------- helpers
def synthetic(n_days=450, places=("alpha", "beta", "delta"), seed=1, start=dt.date(2025, 1, 1)):
    """A small made-up world: a slow cloud signal, models that see it with their own lean and noise,
    a satellite truth with its own noise. Returns (cloud_hourly, sky_truth)."""
    rng = np.random.default_rng(seed)
    hours = pd.date_range(pd.Timestamp(start), periods=(n_days + 1) * 24, freq="h")
    base = np.zeros(len(hours))
    x = 0.0
    for i in range(len(hours)):
        x = 0.97 * x + rng.normal(0, 0.45)
        base[i] = x
    sig = 100 / (1 + np.exp(-(base * 1.6 + 0.6)))
    rows, truth = [], []
    for p in places:
        loc = np.clip(sig + rng.normal(0, 6, len(hours)), 0, 100)
        for j, m in enumerate(MODELS):
            for lead in (1, 2, 3):
                c = np.clip(loc + (j - 3) * 4 + rng.normal(0, 10 + 5 * lead, len(hours)), 0, 100).round()
                rows.append(pd.DataFrame({"place": p, "model": m, "lead": lead, "hour_utc": hours.strftime("%Y-%m-%dT%H:%M"), "cloud": c.astype(int)}))
        for d in range(n_days):
            day = start + dt.timedelta(days=d)
            h0 = d * 24 + 8 + 9                          # 09 to 15 PST: daylit all year at 54 N
            v = np.clip(loc[h0:h0 + 7] + rng.normal(0, 5, 7), 0, 100)
            cloud = float(v.mean())
            sun = bool((v <= 90).any())
            cls = "clear" if cloud < 30 else "partly" if cloud <= 70 else "cloudy"
            word = "sunny" if cls == "clear" else "partly" if cls == "partly" else ("breaks" if sun else "cloudy")
            truth.append({"place": p, "date": day.isoformat(), "cloud": cloud, "cls": cls, "sun": sun, "word": word, "hours": 7})
    return pd.concat(rows, ignore_index=True), pd.DataFrame(truth)


_SYN = {}


def syn():
    if "d" not in _SYN:
        _SYN["d"] = synthetic()
    return _SYN["d"]


def scalar_elevation(lat, lon, when):
    """wxc/sky.py solar_elevation, copied (the reference the vectorised version must match)."""
    doy = when.timetuple().tm_yday
    hour = when.hour + when.minute / 60 + when.second / 3600
    g = 2 * math.pi / 365 * (doy - 1 + (hour - 12) / 24)
    eqtime = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                       - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    tst = hour * 60 + eqtime + 4 * lon
    ha = math.radians(tst / 4 - 180)
    la = math.radians(lat)
    cz = math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(ha)
    return 90 - math.degrees(math.acos(max(-1.0, min(1.0, cz))))


def keyed(df):
    return df.set_index(["place", "date", "lead"])["word"]


# ----------------------------------------------------------------------------- unit tests
def test_solar_elevation_matches_the_live_formula():
    epoch = dt.date(2023, 12, 30)
    hours = np.arange(0, 24 * 800, 37)
    got = sw.solar_elevation(54.05, -128.63, hours, epoch)
    for h, g in zip(hours[::20], got[::20]):
        when = dt.datetime.combine(epoch, dt.time(0)) + dt.timedelta(hours=int(h), minutes=5)
        assert abs(g - scalar_elevation(54.05, -128.63, when)) < 1e-9


def test_term_category():
    assert [sw.term_category(x) for x in ("Clear", "Mainly Clear", "Mostly Cloudy", "Cloudy")] == [0, 1, 2, 3]
    assert sw.term_category("Rain,Fog") == 4 and sw.term_category("Moderate Rain") == 4
    assert sw.term_category("Rain Showers") == 5 and sw.term_category("Thunderstorms") == 5
    assert sw.term_category("Fog") == 6 and sw.term_category("Freezing Fog") == 6
    assert sw.term_category("Smoke") == -1 and sw.term_category("NA") == -1 and sw.term_category(float("nan")) == -1


def test_fit_chances_learns_and_sums_to_one():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 4, 3000)
    X = np.stack([y * 25 + rng.normal(0, 12, 3000), rng.normal(0, 1, 3000)], 1)
    model = sw.fit_chances(X, y, 1e-3)
    Pm = sw.chances(model, X)
    assert np.allclose(Pm.sum(1), 1.0)
    assert (Pm.argmax(1) == y).mean() > 0.6
    assert np.isnan(sw.chances(model, np.array([[np.nan, 0.0]]))).all()


def test_choose_keeps_the_side_of_the_live_word_and_counts_bad_misses():
    P = np.array([[0.60, 0.35, 0.05, 0.00],      # live partly: sunny likelier, small bad-miss chance -> sunny
                  [0.45, 0.25, 0.15, 0.15],      # live partly: sunny likelier, but 30% two steps away
                  [0.05, 0.50, 0.30, 0.15],      # live breaks: partly likeliest but across the line -> stays breaks
                  [0.00, 0.05, 0.35, 0.60],      # live breaks: cloudy likelier, small bad-miss chance -> cloudy
                  [0.00, 0.30, 0.30, 0.40]])     # live breaks: cloudy likelier, but partly 30% -> stays breaks
    live = np.array([1, 1, 2, 2, 2])
    assert sw.choose(P, live, 2.0, 0.0).tolist() == [0, 1, 2, 3, 2]
    assert sw.choose(P, live, 0.0, 0.0).tolist() == [0, 0, 2, 3, 3]
    assert sw.choose(P, live, 0.0, 0.0, same_side=False).tolist() == [0, 0, 1, 3, 3]
    assert sw.choose(P, np.array([-1, 1, 2, 2, 2]), 2.0, 0.0)[0] == -1          # no live word: none
    assert sw.choose(np.full((1, 4), np.nan), np.array([2]), 2.0, 0.0)[0] == 2  # no chances: the live word


def test_output_shape_and_tokens():
    c, t = syn()
    out = sw.predict(c, t, None, COORDS)
    assert list(out.columns) == ["place", "date", "lead", "word"]
    assert set(out["word"]) <= set(sw.WORDS) and set(out["lead"]) == {1, 2, 3}
    assert not out.duplicated(["place", "date", "lead"]).any()
    assert set(out["place"]) == {"alpha", "beta", "delta"}


def test_days_2_and_3_are_the_live_word_and_day_1_differs_somewhere():
    c, t = syn()
    new, live = keyed(sw.predict(c, t, None, COORDS)), keyed(sw.predict_live(c, t, None, COORDS))
    assert new.index.equals(live.index)
    lead = new.index.get_level_values("lead")
    assert (new[lead >= 2] == live[lead >= 2]).all()
    diff = new[lead == 1] != live[lead == 1]
    assert 0 < diff.mean() < 0.5
    both = pd.DataFrame({"n": new[lead == 1], "l": live[lead == 1]})[diff.to_numpy()]
    side = lambda s: s.isin(["breaks", "cloudy"])
    assert (side(both["n"]) == side(both["l"])).all()          # never across the 70% line


def test_no_look_ahead_future_inputs_cannot_change_a_forecast():
    """A forecast for day D at lead L may use truth up to D - L - 1 and forecasts for days up to D.
    Everything later is scrambled; the words up to D must not move."""
    c, t = syn()
    base = keyed(sw.predict(c, t, None, COORDS))
    D = dt.date(2026, 1, 20)
    rng = np.random.default_rng(5)
    for L in (1, 2, 3):
        c2, t2 = c.copy(), t.copy()
        fut_c = pd.to_datetime(c2["hour_utc"]) >= pd.Timestamp(D + dt.timedelta(days=1)) + pd.Timedelta(hours=8)
        c2.loc[fut_c, "cloud"] = rng.integers(0, 101, int(fut_c.sum()))
        fut_t = pd.to_datetime(t2["date"]) >= pd.Timestamp(D - dt.timedelta(days=L))
        t2.loc[fut_t, "cloud"] = rng.uniform(0, 100, int(fut_t.sum()))
        t2.loc[fut_t, "word"] = rng.choice(list(sw.WORDS), int(fut_t.sum()))
        got = keyed(sw.predict(c2, t2, None, COORDS))
        idx = [k for k in base.index if k[2] == L and k[1] <= D.isoformat()]
        assert len(idx) > 900
        assert (got.loc[idx] == base.loc[idx]).all(), f"lead {L}: a forecast moved when only later data changed"
        later = [k for k in base.index if k[2] == L and k[1] > (D + dt.timedelta(days=20)).isoformat()]
        if L == 1:
            assert (got.loc[later] != base.loc[later]).any()        # the scramble does reach later forecasts


def test_cutting_the_inputs_short_gives_the_same_earlier_forecasts():
    c, t = syn()
    base = keyed(sw.predict(c, t, None, COORDS))
    D = dt.date(2026, 2, 1)
    c2 = c[pd.to_datetime(c["hour_utc"]) < pd.Timestamp(D + dt.timedelta(days=1)) + pd.Timedelta(hours=8)]
    t2 = t[pd.to_datetime(t["date"]) <= pd.Timestamp(D - dt.timedelta(days=2))]
    got = keyed(sw.predict(c2, t2, None, COORDS))
    idx = [k for k in got.index if k[1] <= D.isoformat() and k[2] == 1]
    assert len(idx) > 900 and (got.loc[idx] == base.loc[idx]).all()
    live = keyed(sw.predict_live(c, t, None, COORDS))
    assert (base.loc[idx] != live.loc[idx]).any()             # the rule was active in the compared stretch


def test_fit_rows_stop_before_the_issue_day():
    c, t = syn()
    prep = sw.prepare(c, t, None, COORDS)
    res = sw.run(prep, {"leads": (1, 2, 3)})
    assert res["fits"], "the rule never fitted"
    for lead, start, cutoff, rows in res["fits"]:
        assert cutoff == start - lead - 1 and rows >= sw.CFG["min_rows"]


def test_place_without_its_own_satellite_record_still_gets_words():
    c, t = syn()
    c3 = pd.concat([c, c[c["place"] == "alpha"].assign(place="gamma")], ignore_index=True)
    out = sw.predict(c3, t, None, COORDS)
    g = out[out["place"] == "gamma"]
    assert len(g) > 900 and set(g["lead"]) == {1, 2, 3}


def test_too_few_models_gives_no_word_rather_than_a_guess():
    c, t = syn()
    c4 = c[c["model"].isin(MODELS[:3])]
    assert len(sw.predict(c4, t, None, COORDS)) == 0


def test_airport_file_is_not_used_by_the_frozen_rule():
    c, t = syn()
    air = pd.DataFrame({"hour_utc": ["2025-03-01 18:00:00"], "lead": [1], "report": ["Clear"], "station": [1098941], "gfs_seamless": [3.0]})
    a, b = sw.predict(c, t, None, COORDS), sw.predict(c, t, air, COORDS)
    assert a.equals(b)


def test_kept_back_station_is_dropped_when_airports_are_read():
    c, t = syn()
    air = pd.DataFrame({"hour_utc": ["2025-03-01 18:00:00"] * 2, "lead": [1, 1], "report": ["Clear", "Cloudy"],
                        "station": [1098941, 1068134], "gfs_seamless": [3.0, 90.0]})
    prep = sw.prepare(c, t, air, COORDS)
    assert prep["air"]["stations"] == ["1068134"]


# ----------------------------------------------------------------------------- the real hand-out
def _real():
    if "r" not in _SYN:
        d = Path(DATA)
        _SYN["r"] = (pd.read_csv(d / "cloud_hourly.csv.gz"), pd.read_csv(d / "sky_truth.csv.gz"), pd.read_csv(d / "stations.csv"))
    return _SYN["r"]


def test_live_rule_reproduces_the_repo_figures_for_2025():
    """docs/research/thin_history/live_rule_check.md, 2025 rows: shipped and live, four words right."""
    if not DATA:
        pytest.skip("set SKY_WORD2_DATA to the hand-out folder to run this test")
    c, t, co = _real()
    prep = sw.prepare(c, t, None, co)
    live = sw.live_rule(prep)
    lo, hi = (dt.date(2025, 1, 1) - prep["epoch"]).days, (dt.date(2025, 12, 31) - prep["epoch"]).days
    want = {"kitimat": (60.1, 61.5), "terrace": (56.1, 58.5), "lakelse-lake": (56.9, 62.0), "mk-bay-marina": (59.5, 61.2)}
    for p, name in enumerate(prep["places"]):
        hs = hl = n = 0
        for L in range(3):
            ok = np.zeros(prep["n_days"], bool); ok[lo:hi + 1] = True
            ok &= (prep["W"][p] >= 0) & (live["shipped"][p, L] >= 0)
            hs += (live["shipped"][p, L][ok] == prep["W"][p][ok]).sum(); hl += (live["words"][p, L][ok] == prep["W"][p][ok]).sum(); n += ok.sum()
        assert n == 1074
        assert abs(round(100 * hs / n, 1) - want[name][0]) < 0.11 and abs(round(100 * hl / n, 1) - want[name][1]) < 0.11


def test_no_look_ahead_on_the_real_hand_out():
    if not DATA:
        pytest.skip("set SKY_WORD2_DATA to the hand-out folder to run this test")
    c, t, co = _real()
    base = keyed(sw.predict(c, t, None, co))
    D = dt.date(2025, 10, 10)
    rng = np.random.default_rng(7)
    c2, t2 = c.copy(), t.copy()
    fut_c = pd.to_datetime(c2["hour_utc"]) >= pd.Timestamp(D + dt.timedelta(days=1)) + pd.Timedelta(hours=8)
    c2.loc[fut_c, "cloud"] = rng.integers(0, 101, int(fut_c.sum()))
    fut_t = pd.to_datetime(t2["date"]) >= pd.Timestamp(D - dt.timedelta(days=1))
    t2.loc[fut_t, "cloud"] = rng.uniform(0, 100, int(fut_t.sum()))
    t2.loc[fut_t, "word"] = rng.choice(list(sw.WORDS), int(fut_t.sum()))
    got = keyed(sw.predict(c2, t2, None, co))
    idx = [k for k in base.index if k[2] == 1 and k[1] <= D.isoformat()]
    assert len(idx) > 2000 and (got.loc[idx] == base.loc[idx]).all()


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1; print("FAIL", name, repr(e))
    sys.exit(1 if fails else 0)
