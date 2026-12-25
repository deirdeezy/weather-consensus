"""Rule T1 (backend/scripts/weather_correction.py): the live method is rebuilt exactly, nothing
from after issue time is used, and the pieces do what they say. Made-up weather only; no network."""
import ast
import inspect
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import weather_correction as wc  # noqa: E402

MODELS = ["m1", "m2", "m3", "m4", "m5"]
LEADS = (1, 3)


def made_up(days=230, stations=(11, 22, 33), seed=0, cloud_effect=0.0):
    """Forecasts and truth in the attachment's layout. cloud_effect: deg C the lows run colder
    than every source says per 30 points of cloud below the usual, which no habit fix can see."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2025-01-01", periods=days, freq="D")
    f_rows, t_rows = [], []
    for st in stations:
        season = 8 + 9 * np.sin(np.arange(days) / 58.0 + st)
        weather = np.cumsum(rng.normal(0, 1.2, days)) * 0.3
        cloud = np.clip(60 + 30 * np.sin(np.arange(days) / 5.0 + st) + rng.normal(0, 15, days), 0, 100)
        tmax = season + weather + 5 + rng.normal(0, 0.5, days)
        tmin = season + weather - 4 + cloud_effect * (cloud - 60) / 30 + rng.normal(0, 0.5, days)
        t = pd.DataFrame({"date": dates.strftime("%Y-%m-%d"), "tmax": tmax.round(1), "tmin": tmin.round(1),
                          "pcp": rng.gamma(0.4, 4, days).round(1), "station": st})
        t.loc[rng.random(days) < 0.03, ["tmax", "tmin"]] = np.nan            # days the station missed
        t_rows.append(t)
        for lead in LEADS:
            for k, m in enumerate(MODELS):
                noise = rng.normal(0, 0.6 + 0.2 * k + 0.15 * lead, (2, days))
                d = pd.DataFrame({"date": dates.strftime("%Y-%m-%d"),
                                  "pcp": rng.gamma(0.4, 4, days).round(2), "pcp_hours": 0, "pcp_max1h": 0.0,
                                  "tmax": season + weather + 5 + (k - 2) * 0.7 + noise[0],
                                  "tmin": season + weather - 4 + (2 - k) * 0.5 + noise[1],
                                  "snowfall_cm": 0.0, "station": st, "model": m, "lead": lead,
                                  "cloud": cloud + rng.normal(0, 5, days), "rh": 70 + rng.normal(0, 10, days),
                                  "gust": np.nan, "wind": np.abs(7 + rng.normal(0, 3, days))})
                if k == 4:
                    d = d[d["date"] >= "2025-03-01"]                          # a source that starts late
                if k == 3:
                    d.loc[d.sample(frac=0.1, random_state=st + lead).index, ["tmax", "tmin"]] = np.nan
                f_rows.append(d)
    return pd.concat(f_rows, ignore_index=True), pd.concat(t_rows, ignore_index=True)


@pytest.fixture(scope="module")
def data():
    return made_up()


@pytest.fixture(scope="module")
def full(data):
    return wc.run(*data)


def test_settings_are_the_frozen_ones():
    assert (wc.HALF_LIFE, wc.FADED_LEAST, wc.CLIP, wc.POOL_PENALTY, wc.STATION_PENALTY, wc.LEAST_ROWS, wc.LARGEST) == \
        (20.0, 10, 3.0, 300.0, 300.0, 200, 1.5)
    assert wc.SCALES == {"cloud": 30.0, "wind": 4.0, "rh": 13.0, "rain": 1.0, "change": 4.0, "spread": 1.0}
    assert (wc.BIAS_DAYS, wc.WEIGHT_DAYS, wc.FLOOR, wc.CAP, wc.JOINT_KEEP, wc.JOINT_LEAST) == (30, 60, 0.02, 0.35, 0.5, 20)


def test_only_numpy_and_pandas():
    tree = ast.parse((ROOT / "backend" / "scripts" / "weather_correction.py").read_text())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add((node.module or "").split(".")[0])
    assert names <= {"__future__", "argparse", "sys", "numpy", "pandas"}


def test_wording_rules():
    for path in (ROOT / "backend" / "scripts" / "weather_correction.py", Path(__file__)):
        text = path.read_text()
        assert "\u2014" not in text
        assert "ble" + "nd" not in text.lower()


def test_live_method_is_rebuilt_exactly(data, full):
    """Against the live code itself (wxc.consensus with rule R1), station by station."""
    from wxc import consensus as cs
    if "joint" not in inspect.signature(cs.temperature_consensus).parameters:
        pytest.skip("backend/wxc/consensus.py here is older than rule R1 (no joint=True)")
    f, t = data
    f = f.assign(date=pd.to_datetime(f["date"]))
    t = t.assign(date=pd.to_datetime(t["date"]))
    checked = 0
    for (st, lead), fs in f.groupby(["station", "lead"]):
        ts = t[t["station"] == st].set_index("date")
        idx = pd.date_range(min(fs["date"].min(), ts.index.min()), max(fs["date"].max(), ts.index.max()), freq="D")
        ours = full[(full["station"] == st) & (full["lead"] == lead)].set_index("date")
        for v, col in wc.VARIABLES.items():
            F = fs.pivot(index="date", columns="model", values=col).reindex(idx)
            theirs = cs.temperature_consensus(F, ts[col].reindex(idx), lead, joint=True).consensus.reindex(ours.index)
            assert (theirs.isna() == ours[v + "_live"].isna()).all()
            assert np.allclose(theirs, ours[v + "_live"], atol=1e-9, equal_nan=True)
            checked += int(theirs.notna().sum())
    assert checked > 2000


def test_output_is_one_row_per_station_date_lead(data, full):
    f, t = data
    out = wc.predict(f, t)
    assert list(out.columns) == ["station", "date", "lead", "high", "low"]
    assert len(out) == len(f.drop_duplicates(["station", "date", "lead"]))
    assert not out.duplicated(["station", "date", "lead"]).any()
    live = wc.live(f, t)
    assert (out["high"].isna() == live["high"].isna()).all() and (out["low"].isna() == live["low"].isna()).all()
    assert out["high"].notna().sum() > 0.7 * len(out)
    assert (out["high"] - live["high"]).abs().max() > 0.01           # it is not the live method again
    assert isinstance(out["date"].iloc[0], str) and out["date"].str.fullmatch(r"\d{4}-\d{2}-\d{2}").all()   # text in, text out
    merged = out.merge(t, on=["station", "date"])                    # so it joins the truth file as given
    assert len(merged) == len(out)
    stamped = wc.predict(f.assign(date=pd.to_datetime(f["date"])), t)
    assert pd.api.types.is_datetime64_any_dtype(stamped["date"])
    assert np.allclose(stamped["high"], out["high"], equal_nan=True)
    assert set(out["date"]) <= set(f["date"]) and out["station"].dtype == f["station"].dtype
    assert len(wc.predict(f.iloc[:0], t)) == 0


def _scrambled_after(f, t, issue, rng):
    """Everything not known on the issue day made nonsense: observations from the issue day on, and
    every forecast for the issue day or later except the one being made (target = issue + lead)."""
    f, t = f.copy(), t.copy()
    fd, td = pd.to_datetime(f["date"]), pd.to_datetime(t["date"])
    late = td >= issue
    t.loc[late, ["tmax", "tmin", "pcp"]] = rng.normal(50, 30, (int(late.sum()), 3))
    own = fd == issue + pd.to_timedelta(f["lead"], unit="D")
    late = (fd >= issue) & ~own
    for col in ("tmax", "tmin", "pcp", "cloud", "rh", "wind"):
        f.loc[late, col] = rng.normal(40, 30, int(late.sum()))
    return f, t


@pytest.mark.parametrize("issue", ["2025-04-17", "2025-06-01", "2025-07-23", "2025-08-15"])
def test_no_look_ahead(data, full, issue):
    """A forecast for day D at lead L is made on day D - L: it may not move when anything from
    day D - L on changes (observations), nor when any other forecast for that day or later does."""
    f, t = data
    issue = pd.Timestamp(issue)
    again = wc.run(*_scrambled_after(f, t, issue, np.random.default_rng(1)))
    for lead in LEADS:
        target = issue + pd.Timedelta(days=lead)
        a = full[(full["date"] == target) & (full["lead"] == lead)].reset_index(drop=True)
        b = again[(again["date"] == target) & (again["lead"] == lead)].reset_index(drop=True)
        assert len(a) == 3 and a[["high", "low"]].notna().all().all()
        for col in ("high", "low", "high_a", "low_a", "high_live", "low_live"):
            # The nonsense is tens of degrees, so a leak would show as such. Up to 1e-8 is rounding only: the live
            # guardrail loop stops when the whole table moves under 1e-9, so later rows can change how often it runs.
            assert np.abs(a[col].to_numpy() - b[col].to_numpy()).max() < 1e-8, (lead, col)


def test_cutting_the_future_off_changes_nothing(data, full):
    f, t = data
    end = pd.Timestamp("2025-06-20")
    short = wc.run(f[pd.to_datetime(f["date"]) <= end], t[pd.to_datetime(t["date"]) <= end])
    both = full[full["date"] <= end].reset_index(drop=True)
    assert len(short) == len(both)
    for col in ("high", "low", "high_a", "low_a"):
        assert np.allclose(short[col], both[col], atol=1e-9, equal_nan=True)


def test_the_newest_known_day_is_used(data, full):
    """The edge is tight: the observation of day D - L - 1 does move the forecast for day D."""
    f, t = data
    day = pd.Timestamp("2025-06-10")
    t2 = t.copy()
    hit = pd.to_datetime(t2["date"]) == day
    t2.loc[hit, ["tmax", "tmin"]] = t2.loc[hit, ["tmax", "tmin"]].fillna(10.0) + 6.0
    again = wc.run(f, t2)
    for lead in LEADS:
        k = (full["date"] == day + pd.Timedelta(days=lead + 1)) & (full["lead"] == lead)
        assert (full.loc[k, "high"].to_numpy() != again.loc[k, "high"].to_numpy()).all()
        early = (full["date"] <= day + pd.Timedelta(days=lead)) & (full["lead"] == lead)
        assert np.array_equal(full.loc[early, "high"].to_numpy(), again.loc[early, "high"].to_numpy(), equal_nan=True)


def test_faded_mean_weighs_by_age_and_skips_gaps():
    x = np.arange(40, dtype=float)[:, None]
    x[5] = np.nan
    out = wc.faded_mean(x, lead=2, half_life=20.0, least=10)
    assert np.isnan(out[:13]).all() and np.isfinite(out[13:]).all()     # ten values known from row 13 on
    t = 30
    known = np.arange(0, t - 2)                                          # rows up to t - lead - 1
    known = known[known != 5]
    w = 0.5 ** ((t - 3 - known) / 20.0)
    assert out[t, 0] == pytest.approx((w * known).sum() / w.sum())
    assert out[t, 0] > known.mean()                                      # newer days count for more


def test_walk_forward_ridge_finds_a_planted_slope_and_shrinks():
    rng = np.random.default_rng(3)
    T, S = 400, 4
    X = rng.normal(0, 1, (T, S, 2))
    y = 0.8 * X[:, :, 0] + rng.normal(0, 0.5, (T, S))
    y[:, 3] += 0.6 * X[:, 3, 1]                                          # one station has its own extra slope
    out = wc.walk_forward_ridge(y, X, lead=1)
    assert np.isnan(out[:50]).all()                                      # under 200 pooled rows: silent
    late = slice(300, T)
    slope = np.polyfit(X[late, 0, 0], out[late, 0], 1)[0]
    assert 0.5 < slope < 0.8                                             # found, and pulled toward zero
    own = np.polyfit(X[late, 3, 1], out[late, 3] - 0.8 * X[late, 3, 0], 1)[0]
    assert 0.2 < own < 0.6
    assert np.abs(y[late] - out[late]).mean() < np.abs(y[late]).mean()
    unseen = wc.walk_forward_ridge(y, X, lead=1, pool=np.array([True, True, True, False]))
    assert np.isfinite(unseen[late, 3]).all()                            # an unseen station still gets the pooled slopes


def test_weather_days_are_corrected_when_the_effect_is_real():
    f, t = made_up(days=300, cloud_effect=1.2, seed=5)
    m = wc.marks(wc.run(f, t), draws=500)
    assert m["low"]["pct"] < -5 and m["low"]["high95"] < 0               # the planted cloud effect on lows is taken
    assert abs(m["high"]["pct"]) < 5                                     # and highs, which have none, are left about alone


def test_correction_is_limited(full):
    assert (full["high"] - full["high_a"]).abs().max() <= wc.LARGEST + 1e-9
    assert (full["low"] - full["low_a"]).abs().max() <= wc.LARGEST + 1e-9


def test_compare_counts_whole_weeks():
    rng = np.random.default_rng(0)
    obs = rng.normal(0, 1, 700)
    old, weeks = obs + rng.normal(0, 1, 700), np.repeat(np.arange(100), 7)
    same = wc.compare(old, old, obs, weeks, draws=200)
    assert same["change"] == 0 and same["low95"] == 0 and same["high95"] == 0 and same["weeks"] == 100
    better = wc.compare(obs + 0.5 * (old - obs), old, obs, weeks, draws=500)
    assert better["pct"] == pytest.approx(-50) and better["high95"] < 0
    assert wc.week_of(pd.Series(pd.to_datetime(["2026-01-04", "2026-01-05"]))).tolist() == [104, 105]   # Sunday, then Monday
