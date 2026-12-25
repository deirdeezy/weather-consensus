"""Tests for backend/scripts/trained_correction.py (rule C1). No network.

  uv run pytest tests/test_trained_correction.py

They run on made-up data, so they need no file. With forecasts.csv.gz and truth.csv.gz beside the repo root
(or WXC_DATA pointing at their folder) the look-ahead test also runs on the real stations.
"""
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "scripts"))
import trained_correction as tc  # noqa: E402
import weather_correction as wc  # noqa: E402

KEYS = ["station", "date", "lead"]
# "Does not move" means by less than this (deg C). Not zero: the live method's weight limits (wc._guardrails) repeat
# until the whole table has settled to 1e-9, so later rows can shift T1 and the live method at earlier rows by about that
# much. trained_correction rounds its inputs (ROUND) so that the learners do not turn this dust into different splits.
# A real leak moves forecasts by hundredths of a degree or more (see test_the_test_can_fail).
SAME = 1e-5


def make(stations=("A", "B", "C"), days=330, seed=0, models=tc.MODELS[:6], leads=(1, 2, 3, 5), start="2025-01-01"):
    """Made-up stations: a seasonal wave plus weather, sources with their own lean, noise growing with lead,
    and a miss that depends on cloud and wind (so there is something to learn)."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start, periods=days, freq="D")
    f, t = [], []
    for k, st in enumerate(stations):
        base = 8 + 3 * k + 9 * np.sin(2 * np.pi * (np.arange(days) - 100) / 365.25) + np.cumsum(rng.normal(0, 1.2, days)) * 0.3
        cloud = np.clip(50 + 35 * np.sin(np.arange(days) / 5.0 + k) + rng.normal(0, 15, days), 0, 100)
        wind = np.abs(rng.normal(8, 4, days))
        high = base + 5 - 0.03 * (cloud - 50) + rng.normal(0, 0.8, days)
        low = base - 4 + 0.04 * (cloud - 50) + 0.15 * (wind - 8) + rng.normal(0, 0.8, days)
        t.append(pd.DataFrame({"date": dates.strftime("%Y-%m-%d"), "tmax": high.round(1), "tmin": low.round(1),
                               "pcp": np.where(cloud > 75, rng.gamma(1.5, 3, days), 0).round(1), "station": st}))
        for j, m in enumerate(models):
            for lead in leads:
                noise = 0.6 + 0.25 * lead
                f.append(pd.DataFrame({
                    "date": dates.strftime("%Y-%m-%d"), "pcp": np.where(cloud > 70, rng.gamma(1.5, 3, days), 0).round(2),
                    "pcp_hours": np.where(cloud > 70, rng.integers(1, 12, days), 0), "pcp_max1h": 0.0,
                    "tmax": (base + 5 + (j - 2) * 0.4 + rng.normal(0, noise, days)).round(1),
                    "tmin": (base - 4 + (2 - j) * 0.3 + rng.normal(0, noise, days)).round(1),
                    "snowfall_cm": 0.0, "station": st, "model": m, "lead": lead,
                    "cloud": np.clip(cloud + rng.normal(0, 10, days), 0, 100).round(0), "rh": np.clip(60 + 0.3 * cloud + rng.normal(0, 5, days), 5, 100).round(0),
                    "gust": (wind * 1.8 + rng.normal(0, 2, days)).round(1), "wind": np.abs(wind + rng.normal(0, 2, days)).round(1)}))
    return pd.concat(f, ignore_index=True), pd.concat(t, ignore_index=True)


@pytest.fixture(scope="module")
def small(monkeypatch_module):
    monkeypatch_module.setattr(tc, "MIN_ROWS", 1500)
    monkeypatch_module.setattr(tc, "MIN_DAYS", 100)
    monkeypatch_module.setattr(tc, "TREES", dict(tc.TREES, max_iter=40))
    monkeypatch_module.setattr(tc, "NET", dict(tc.NET, members=2, epochs=4))
    f, t = make()
    model = tc.fit(f, t, "2025-09-30")
    return f, t, model, tc.predict(model, f, t)


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


def _same(a, b, cols=("high", "low", "sd_high", "sd_low")):
    m = a.merge(b, on=KEYS, suffixes=("", "_2"))
    assert len(m) == len(a)
    return max(float(np.nanmax(np.abs(m[c].to_numpy(float) - m[c + "_2"].to_numpy(float)), initial=0.0)) for c in cols), m


def _alter(f, t, day, seed=1):
    """Every observation from `day` on and every forecast issued after `day` is changed."""
    rng = np.random.default_rng(seed)
    f2, t2 = f.copy(), t.copy()
    late = pd.to_datetime(t2["date"]) >= day
    t2.loc[late, "tmax"] += rng.normal(0, 5, late.sum())
    t2.loc[late, "tmin"] += rng.normal(0, 5, late.sum())
    t2.loc[late, "pcp"] += 3.0
    issued = pd.to_datetime(f2["date"]) - pd.to_timedelta(f2["lead"], unit="D")
    for c in ("tmax", "tmin", "cloud", "wind", "rh", "gust", "pcp"):
        f2.loc[issued > day, c] += rng.normal(2, 3, int((issued > day).sum()))
    return f2, t2


def test_columns_rows_and_types(small):
    f, t, model, out = small
    assert list(out.columns) == tc.COLUMNS
    assert len(out) == len(f[KEYS].drop_duplicates())
    assert not out.duplicated(KEYS).any()
    assert out["date"].map(type).eq(str).all()                 # dates come back as they were given
    ok = out["high"].notna()
    assert ok.mean() > 0.7 and out.loc[ok, "sd_high"].notna().mean() > 0.9
    assert (out["sd_high"].dropna() > 0).all() and (out["sd_low"].dropna() > 0).all()


def test_no_look_ahead_made_up_data(small):
    """A forecast for day D at lead L is made on day D - L and may use observations up to D - L - 1 only.
    Change every observation from day K on and every forecast issued after K: nothing issued on or before K may move,
    though the snapshots, T1 and the spread are all rebuilt from the changed data."""
    f, t, model, out = small
    K = pd.Timestamp("2025-10-12")
    f2, t2 = _alter(f, t, K)
    out2 = tc.predict(tc.fit(f2, t2, "2025-11-26"), f2, t2)
    worst, m = _same(out, out2)
    issued = pd.to_datetime(m["date"]) - pd.to_timedelta(m["lead"], unit="D")
    early = issued <= K
    assert early.sum() > 2000 and m.loc[early, "high"].notna().sum() > 1500
    for c in ("high", "low", "sd_high", "sd_low"):
        d = np.abs(m.loc[early, c].to_numpy(float) - m.loc[early, c + "_2"].to_numpy(float))
        assert np.nanmax(d) < SAME, c
        assert (m.loc[early, c].isna() == m.loc[early, c + "_2"].isna()).all()
    learned = (m.loc[early, "high"] - wc.predict(f, t).merge(m.loc[early, KEYS], on=KEYS)["high"].to_numpy()).abs() > 1e-6
    assert learned.sum() > 300                                   # the unchanged rows do carry a learned correction
    assert worst > 0.1                                           # and the change was big enough to move later rows


def test_the_test_can_fail(small):
    """The same check does catch a leak: change the observation of the issue day's eve (D - L - 1 is allowed, so use one
    day earlier than K) and rows issued on K do move."""
    f, t, model, out = small
    K = pd.Timestamp("2025-10-12")
    f2, t2 = _alter(f, t, K - pd.Timedelta(days=3))
    m = _same(out, tc.predict(model, f2, t2))[1]
    issued = pd.to_datetime(m["date"]) - pd.to_timedelta(m["lead"], unit="D")
    assert np.nanmax(np.abs(m.loc[issued <= K, "high"] - m.loc[issued <= K, "high_2"])) > 1e-3


def test_fit_reads_nothing_after_until(small):
    f, t, model, _ = small
    f2, t2 = _alter(f, t, pd.Timestamp("2025-10-01"))
    f2.loc[pd.to_datetime(f2["date"]) > "2025-09-30", "tmax"] += 7
    other = tc.fit(f2, t2, "2025-09-30")
    assert other["rows"]["date"].max() <= pd.Timestamp("2025-09-30")
    pd.testing.assert_frame_equal(model["rows"], other["rows"])
    a = tc._apply(model["snapshot"], model["rows"].assign(h_n_src=5.0, l_n_src=5.0).tail(500), "high")[0]
    b = tc._apply(other["snapshot"], other["rows"].assign(h_n_src=5.0, l_n_src=5.0).tail(500), "high")[0]
    assert np.allclose(a, b)


def test_snapshot_is_never_newer_than_the_issue_eve(small, monkeypatch):
    """Record which snapshot serves which rows: its date must be on or before D - L - 1 for every row."""
    f, t, model, _ = small
    seen = []
    real = tc._apply

    def spy(snap, rows, v):
        seen.append((snap["cutoff"], rows["known"].min()))
        return real(snap, rows, v)

    monkeypatch.setattr(tc, "_apply", spy)
    tc.predict(model, f, t)
    assert len(seen) >= 4
    assert all(cut <= first_known for cut, first_known in seen)


def test_no_model_gives_t1_exactly(small):
    f, t, model, out = small
    t1 = wc.predict(f, t)
    for bad in (None, {}, {"version": "other"}, "nonsense"):
        o = tc.predict(bad, f, t)
        m = o.merge(t1, on=KEYS, suffixes=("", "_t1"))
        assert np.allclose(m["high"], m["high_t1"], equal_nan=True) and np.allclose(m["low"], m["low_t1"], equal_nan=True)
    assert o["sd_high"].notna().sum() > 0.6 * o["high"].notna().sum()        # the rule's spread stands in


def test_no_snapshot_before_enough_rows(small):
    """Before the first snapshot (too few rows) the answer is T1."""
    f, t, model, out = small
    m = out.merge(wc.predict(f, t), on=KEYS, suffixes=("", "_t1"))
    early = pd.to_datetime(m["date"]) < "2025-04-01"
    assert np.allclose(m.loc[early, "high"], m.loc[early, "high_t1"], equal_nan=True)
    assert (m.loc[~early, "high"] - m.loc[~early, "high_t1"]).abs().max() > 0.05


def test_correction_is_capped(small):
    f, t, model, out = small
    m = out.merge(wc.predict(f, t), on=KEYS, suffixes=("", "_t1"))
    for v in ("high", "low"):
        assert (m[v] - m[v + "_t1"]).abs().max() <= tc.CAP + 1e-9


def test_input_out_of_range_falls_back_to_t1(small):
    """A wild input (wind of 400 km/h on the last ten days) sends those rows back to T1; the rest keep their correction."""
    f, t, model, out = small
    f2 = f.copy()
    wild = pd.to_datetime(f2["date"]) >= pd.to_datetime(f2["date"]).max() - pd.Timedelta(days=9)
    f2.loc[wild, "wind"] = 400.0
    o = tc.predict(model, f2, t)
    m = o.merge(wc.predict(f2, t), on=KEYS, suffixes=("", "_t1"))
    w = pd.to_datetime(m["date"]) >= pd.to_datetime(f2["date"]).max() - pd.Timedelta(days=9)
    assert w.sum() > 50
    assert np.allclose(m.loc[w, "high"], m.loc[w, "high_t1"], equal_nan=True) and np.allclose(m.loc[w, "low"], m.loc[w, "low_t1"], equal_nan=True)
    assert m.loc[w & m["high"].notna(), "sd_high"].notna().all()               # with the rule's spread
    assert (m.loc[~w, "high"] - m.loc[~w, "high_t1"]).abs().max() > 0.05


def test_too_few_sources_falls_back_to_t1(small):
    f, t, model, out = small
    last = pd.to_datetime(f["date"]) >= pd.to_datetime(f["date"]).max() - pd.Timedelta(days=4)
    f2 = f[~(last & ~f["model"].isin(tc.MODELS[:2]))]
    m = tc.predict(model, f2, t).merge(wc.predict(f2, t), on=KEYS, suffixes=("", "_t1"))
    w = pd.to_datetime(m["date"]) >= pd.to_datetime(f["date"]).max() - pd.Timedelta(days=4)
    assert np.allclose(m.loc[w, "high"], m.loc[w, "high_t1"], equal_nan=True)


def test_station_never_seen_and_its_name_does_not_matter(small):
    """A station the model was not fitted on gets a learned correction, and renaming it changes nothing."""
    f, t, model, _ = small
    fn, tn = make(stations=("NEW",), seed=5)
    o1 = tc.predict(model, fn, tn)
    o2 = tc.predict(model, fn.assign(station="ZZZ9"), tn.assign(station="ZZZ9"))
    assert np.allclose(o1["high"], o2["high"], equal_nan=True) and np.allclose(o1["sd_low"], o2["sd_low"], equal_nan=True)
    m = o1.merge(wc.predict(fn, tn), on=KEYS, suffixes=("", "_t1"))
    assert ((m["high"] - m["high_t1"]).abs() > 1e-6).sum() > 300


def test_same_answer_twice(small):
    f, t, model, out = small
    again = tc.predict(tc.fit(f, t, "2025-09-30"), f, t)
    assert _same(out, again)[0] < 1e-12


def test_fast_path_matches_and_is_fast(small):
    """refit=False applies the stored snapshot: the same numbers as the walk-forward run for days served by that snapshot,
    T1 for days issued before it existed, and a single day for one station in well under a second."""
    f, t, model, out = small
    fast = tc.predict(model, f, t, refit=False)
    m = out.merge(fast, on=KEYS, suffixes=("", "_2")).merge(wc.predict(f, t), on=KEYS, suffixes=("", "_t1"))
    known = pd.to_datetime(m["date"]) - pd.to_timedelta(m["lead"] + 1, unit="D")
    served = (known >= "2025-09-30") & (known < "2025-10-31")
    assert served.sum() > 300 and np.allclose(m.loc[served, "high"], m.loc[served, "high_2"], equal_nan=True)
    before = known < "2025-09-30"
    assert np.allclose(m.loc[before, "high_2"], m.loc[before, "high_t1"], equal_nan=True)
    tab = tc.table(f[f["station"] == "A"], t[t["station"] == "A"])
    day = tab[tab["date"] == tab["date"].max()]
    t0 = time.perf_counter()
    for v in ("high", "low"):
        tc._apply(model["snapshot"], day, v)
    assert time.perf_counter() - t0 < 1.0


def test_spread_is_the_chance_within_2(small):
    assert abs(tc.chance_within(2.0) - 0.6827) < 1e-3
    assert abs(tc.crps_normal(0.0, 0.0, 1.0) - 0.2337) < 1e-3
    f, t, model, out = small
    m = out.merge(t.rename(columns={"tmax": "obs"}), on=["station", "date"])
    m = m[m["high"].notna() & m["sd_high"].notna() & (pd.to_datetime(m["date"]) >= "2025-07-01")]
    said, came = tc.chance_within(m["sd_high"]).mean(), ((m["high"] - m["obs"]).abs() <= 2).mean()
    assert abs(said - came) < 0.10


def test_empty_input():
    f, t = make(stations=("A",), days=40)
    assert list(tc.predict(None, f.iloc[:0], t).columns) == tc.COLUMNS
    m = tc.fit(f.iloc[:0], t, "2025-02-01")
    assert m["snapshot"] is None
    o = tc.predict(m, f, t)
    assert len(o) == len(f[KEYS].drop_duplicates())


def _real():
    for d in (os.environ.get("WXC_DATA"), ROOT, ROOT / "data"):
        if d and (Path(d) / "forecasts.csv.gz").exists() and (Path(d) / "truth.csv.gz").exists():
            return Path(d)
    return None


@pytest.mark.skipif(_real() is None, reason="forecasts.csv.gz and truth.csv.gz not found")
def test_no_look_ahead_real_stations():
    """The same proof on three real stations with the frozen settings (about two minutes)."""
    d = _real()
    f = pd.read_csv(d / "forecasts.csv.gz", dtype={"station": str})
    t = pd.read_csv(d / "truth.csv.gz", dtype={"station": str})
    keep = sorted(f["station"].unique())[:3]
    f, t = f[f["station"].isin(keep) & (f["date"] <= "2025-11-30")], t[t["station"].isin(keep) & (t["date"] <= "2025-11-30")]
    K = pd.Timestamp("2025-09-14")
    f2, t2 = _alter(f, t, K)
    a = tc.predict(tc.fit(f, t, "2025-08-31"), f, t)
    b = tc.predict(tc.fit(f2, t2, "2025-08-31"), f2, t2)
    worst, m = _same(a, b)
    issued = pd.to_datetime(m["date"]) - pd.to_timedelta(m["lead"], unit="D")
    early = issued <= K
    t1 = wc.predict(f, t).merge(m[KEYS], on=KEYS)
    assert ((m["high"] - t1["high"].to_numpy()).abs()[early] > 1e-6).sum() > 500
    for c in ("high", "low", "sd_high", "sd_low"):
        assert np.nanmax(np.abs(m.loc[early, c] - m.loc[early, c + "_2"])) < SAME, c
    assert worst > 0.1
