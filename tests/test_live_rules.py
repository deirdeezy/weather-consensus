"""The live one-day forecast (score.py's saved numbers, then publish) equals the tested frame method:
rule R1 for temperatures, rules M and Z for rain (docs/ALGORITHM.md, 24 Dec 2026), and rule T1 for the
high and the low (25 Dec 2026) against its script on the sample data."""
import datetime as dt
import functools
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "scripts"), str(ROOT / "tests")]
from wxc import consensus as cs, daily, publish as pub, score as sc, townblend as tb  # noqa: E402
import backtest as bt  # noqa: E402
import test_publish as tp  # noqa: E402
import test_score as ts  # noqa: E402
import weather_correction as wc  # noqa: E402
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


# --- Rule T1: the faded habit and the weather-day correction -------------------------------------

SAMPLE = [ROOT / "data/cache/t1_sample" / x for x in ("forecasts.csv.gz", "truth.csv.gz")]   # sample data in the script's format, nine stations
HIGH_LOW = {"tmax": "high", "tmin": "low"}


@functools.cache
def sample():
    """The sample data; made-up weather in the same layout where the files are not there."""
    if all(p.exists() for p in SAMPLE):
        f, t = (pd.read_csv(p) for p in SAMPLE)
    else:
        from test_weather_correction import made_up
        f, t = made_up(days=500)
    return f.assign(date=pd.to_datetime(f["date"])), t.assign(date=pd.to_datetime(t["date"]))


def window(back: int):
    """An issue date `back` days before the data end, and the days the nightly would hold for it."""
    f, t = sample()
    issue = (f["date"].max() - pd.Timedelta(days=back)).date()
    start, end = pd.Timestamp(issue) - pd.Timedelta(days=sc.HISTORY_DAYS), pd.Timestamp(issue) + pd.Timedelta(days=5)
    return issue, f[(f["date"] >= start) & (f["date"] <= end)], t[(t["date"] >= start) & (t["date"] <= end)]


def nightly(f, t, issue, store):
    """One night as score.py does it, from daily tables: every station's saved T1 numbers (through JSON)
    and weather rows, then the pooled slopes file."""
    blocks = {}
    for st, fs in f.assign(day=f["date"].dt.date).groupby("station"):
        obs = t[t["station"] == st].set_index(t.loc[t["station"] == st, "date"].dt.date)
        rows = {}
        for lead, fl in fs.groupby("lead"):
            med = fl.groupby("day")[["cloud", "wind", "rh", "pcp"]].median()
            sky = med[["cloud", "wind", "rh"]].assign(rain=np.log1p(med["pcp"].clip(lower=0)))
            for var in HIGH_LOW:
                F = fl.pivot_table(index="day", columns="model", values=var, aggfunc="first")
                st_ = cs.temperature_stats(F, obs[var], int(lead), issue, sky)
                blocks[st, int(lead), var] = saved(sc._weather(st_, list(F.columns)))["t1"]
                rows.setdefault(str(lead), {})[var] = sc._weather_rows(st_["t1"])
        sc._write_json(store / str(st) / sc.WEATHER_ROWS, {"issue_date": issue.isoformat(), "leads": rows})
    sc.pool_weather(store, sorted(str(st) for st in f["station"].unique()), issue, now=0)
    return blocks, json.loads((store / sc.WEATHER_SLOPES).read_text())


def one_day(night, f, issue, key):
    """Publish's side for one station, lead and variable: (after the faded habit, deg C taken off or None)."""
    blocks, slopes = night
    st, lead, var = key
    T = issue + dt.timedelta(days=lead)
    day = f[(f["station"] == st) & (f["lead"] == lead) & (f["date"] == pd.Timestamp(T))].set_index("model")
    used = {m: {"sky": pd.DataFrame({k: [r[k]] for k in daily.SKY}, index=[T])} for m, r in day.iterrows()}
    own = pub._slopes(slopes, {"issue_date": issue.isoformat()}, str(st), lead, var)
    a, _, _, _, off = pub._weathered(day[var], blocks[key], pub._sky(used, T, day["pcp"]), own)
    return a, off


@functools.cache
def scored(back: int):
    """(issue, forecasts, truth, the night, the script's table) for one issue date, worked out once."""
    import tempfile
    issue, f, t = window(back)
    with tempfile.TemporaryDirectory() as tmp:
        night = nightly(f, t, issue, Path(tmp))
    return issue, f, t, night, wc.run(f, t)


def script_row(want, issue, key):
    st, lead, _ = key
    return want[(want["station"] == st) & (want["lead"] == lead)
                & (want["date"] == pd.Timestamp(issue + dt.timedelta(days=lead)))].iloc[0]


def test_t1_settings_are_the_scripts():
    assert (cs.HALF_LIFE, cs.FADED_LEAST, cs.T1_CLIP, cs.POOL_PENALTY, cs.STATION_PENALTY, cs.LEAST_ROWS, cs.LARGEST) == \
        (wc.HALF_LIFE, wc.FADED_LEAST, wc.CLIP, wc.POOL_PENALTY, wc.STATION_PENALTY, wc.LEAST_ROWS, wc.LARGEST)
    assert cs.T1_SCALES == wc.SCALES and list(cs.T1_SCALES) == list(wc.SCALES) and list(cs.T1_LEADS) == [1, 2, 3, 4, 5]
    rng = np.random.default_rng(3)
    X = rng.normal(0, 1, (300, 4, 6))
    X[rng.random(X.shape) < .02] = np.nan
    y = 0.8 * X[:, :, 0] + rng.normal(0, 0.5, (300, 4))
    np.testing.assert_allclose(cs.weather_walk(y, X, 2), wc.walk_forward_ridge(y, X, 2), atol=1e-12)
    np.testing.assert_array_equal(cs.faded_mean(y, 3), wc.faded_mean(y, 3))


@pytest.mark.parametrize("back", [8, 130, 250])
def test_one_live_day_equals_rule_t1s_script(back):
    """Every station, lead and variable of an issue date: the saved numbers and slopes, then publish's
    side, against weather_correction.run on the same days."""
    if back > 8 and not all(p.exists() for p in SAMPLE):
        pytest.skip("the made-up weather is too short for a second issue date")
    issue, f, t, night, want = scored(back)
    corrected = 0
    for key in night[0]:
        r, name = script_row(want, issue, key), HIGH_LOW[key[2]]
        a, off = one_day(night, f, issue, key)
        assert a == pytest.approx(r[name + "_a"], abs=1e-6), key
        assert a - (off or 0) == pytest.approx(r[name], abs=1e-6), key
        assert off is None or abs(off) <= cs.LARGEST
        corrected += off is not None
        # Certainty's recent miss is the script's own over the same 60 known days.
        own = night[1]["leads"][str(key[1])][key[2]]["places"][str(key[0])]
        mine = want[(want["station"] == key[0]) & (want["lead"] == key[1])].set_index("date")
        miss = (mine[name] - mine[name + "_obs"]).abs().reindex(
            pd.date_range(end=pd.Timestamp(issue) - pd.Timedelta(days=1), periods=cs.WEIGHT_DAYS)).dropna()
        assert own["consensus_days"] == len(miss) and own["consensus_mae"] == pytest.approx(miss.mean(), abs=2e-4), key
    assert len(night[0]) == 2 * f["station"].nunique() * f["lead"].nunique() and corrected >= 0.85 * len(night[0])   # one station had no reading the day before


def test_t1_uses_nothing_from_the_issue_date_on():
    """Observations from the issue date on, and every later forecast but the one being made, turned to
    nonsense: the live day does not move. The newest known day does move it."""
    issue, f, t, night, _ = scored(8)
    rng = np.random.default_rng(1)
    f2, t2 = f.copy(), t.copy()
    late = t2["date"] >= pd.Timestamp(issue)
    t2.loc[late, ["tmax", "tmin", "pcp"]] = rng.normal(50, 30, (int(late.sum()), 3))
    late = (f2["date"] >= pd.Timestamp(issue)) & (f2["date"] != pd.Timestamp(issue) + pd.to_timedelta(f2["lead"], unit="D"))
    for col in ("tmax", "tmin", "pcp", "cloud", "rh", "wind"):
        f2.loc[late, col] = rng.normal(40, 30, int(late.sum()))
    t3 = t.copy()
    t3.loc[t3["date"] == pd.Timestamp(issue) - pd.Timedelta(days=1), ["tmax", "tmin"]] += 6.0
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        again, moved = nightly(f2, t2, issue, Path(tmp) / "a"), nightly(f, t3, issue, Path(tmp) / "b")
    for key in night[0]:
        a, off = one_day(night, f, issue, key)
        b, off_b = one_day(again, f, issue, key)
        # 1e-7 is rounding only: the guardrail loop stops when the whole table moves under 1e-9.
        assert b == pytest.approx(a, abs=1e-7) and (off_b or 0) == pytest.approx(off or 0, abs=1e-7), key
        if night[0][key]["last"] is not None:                       # one station had no reading that day
            c, off_c = one_day(moved, f, issue, key)
            assert abs(c - (off_c or 0) - a + (off or 0)) > 1e-3, key


@pytest.mark.parametrize("gone", ["cloud", "wind", "rh"])
def test_t1_without_cloud_wind_or_humidity_keeps_the_faded_habit_alone(gone):
    issue, f, t, night, want = scored(8)
    f2 = f.copy()
    f2.loc[f2["date"] >= pd.Timestamp(issue), gone] = np.nan       # the newest runs came without it
    for key in list(night[0])[::7]:
        a, off = one_day(night, f2, issue, key)
        assert off is None and a == pytest.approx(script_row(want, issue, key)[HIGH_LOW[key[2]] + "_a"], abs=1e-6)
    # The nightly history without it at all: nothing of T1 is saved, the place keeps the method before it.
    F, o = temps()
    assert "t1" not in cs.temperature_stats(F, o, 1, ISSUE) and sc._weather(cs.temperature_stats(F, o, 1, ISSUE), MODELS) == {}
    assert "t1" not in cs.temperature_stats(F, o, 6, ISSUE, pd.DataFrame(columns=cs.USUAL[:4], dtype=float))   # not its lead


def test_t1_with_a_source_missing_equals_the_script_without_it():
    issue, f, t, night, _ = scored(8)
    target = pd.Timestamp(issue) + pd.to_timedelta(f["lead"], unit="D")
    f2 = f[~((f["model"] == "gfs_seamless") & (f["date"] == target))] if "gfs_seamless" in set(f["model"]) \
        else f[~((f["model"] == "m1") & (f["date"] == target))]
    assert len(f2) < len(f)
    want = wc.run(f2, t)
    for key in night[0]:
        a, off = one_day(night, f2, issue, key)
        assert a - (off or 0) == pytest.approx(script_row(want, issue, key)[HIGH_LOW[key[2]]], abs=1e-6), key


def test_a_correction_never_exceeds_the_limit_and_another_nights_slopes_are_not_used():
    usual = {k: 0.0 for k in cs.T1_SCALES}
    wild = {"cloud": 100.0, "wind": 50.0, "rh": 100.0, "rain": 5.0, "change": 30.0, "spread": 9.0}
    assert cs.weather_correction(wild, usual, [9.0] * 6) == cs.LARGEST
    assert cs.weather_correction(wild, usual, [-9.0] * 6) == -cs.LARGEST
    assert cs.weather_correction(wild, usual, None) is None
    assert cs.weather_correction({**wild, "wind": None}, usual, [9.0] * 6) is None
    assert cs.weather_correction(wild, {**usual, "change": None}, [9.0] * 6) is None
    issue, f, t, night, _ = scored(8)
    key = next(iter(night[0]))
    assert one_day(night, f, issue, key)[1] is not None
    assert pub._slopes({**night[1], "issue_date": "2000-01-01"}, {"issue_date": issue.isoformat()}, "any", 1, "tmax") is None   # another night's


def test_the_pool_is_the_places_scored_tonight_and_a_new_place_starts_on_the_pooled_slopes(tmp_path):
    issue = dt.date(2026, 6, 1)
    rng = np.random.default_rng(0)

    def rows(n, slope):
        X = rng.normal(0, 1, (n, 6))
        y = slope * X[:, 0] + rng.normal(0, .3, n)
        r = np.c_[y + 5, np.full(n, 5.0), X][-(cs.WEIGHT_DAYS + 2):]
        return {"n": n, "G": (X.T @ X).tolist(), "h": (X.T @ y).tolist(), "rows": r.tolist()}

    for pid, n, slope, date in (("a", 150, .5, issue), ("b", 150, .5, issue), ("new", 0, 0, issue),
                                ("late", 150, -3., issue - dt.timedelta(days=1))):
        sc._write_json(tmp_path / pid / sc.WEATHER_ROWS, {"issue_date": date.isoformat(), "leads": {"1": {"tmax": rows(n, slope)}}})
    out = sc.pool_weather(tmp_path, ["a", "b", "new", "late", "absent"], issue, now=0)
    cell = out["leads"]["1"]["tmax"]
    assert out["pooled_from"] == ["a", "b", "new"] and cell["rows"] == 300 and set(cell["places"]) == {"a", "b", "new"}
    assert cell["places"]["new"]["slopes"] == cell["pooled"] and 0.1 < cell["pooled"][0] < 0.5   # found, and shrunk
    assert cell["places"]["a"]["slopes"] != cell["pooled"] and cell["places"]["a"]["consensus_days"] == cs.WEIGHT_DAYS
    (tmp_path / "b" / sc.WEATHER_ROWS).unlink()                                # 150 days: under the 200 the script asks for
    quiet = sc.pool_weather(tmp_path, ["a", "new"], issue, now=0)["leads"]["1"]["tmax"]
    assert quiet["pooled"] is None and quiet["places"]["a"]["slopes"] is None
    kept = np.array(json.loads((tmp_path / "a" / sc.WEATHER_ROWS).read_text())["leads"]["1"]["tmax"]["rows"])
    assert quiet["places"]["a"]["consensus_mae"] == pytest.approx(np.abs(kept[-cs.WEIGHT_DAYS:, 0] - 5).mean(), abs=1e-4)   # step A's own miss
    assert sc.pool_weather(tmp_path, ["absent"], issue, now=0) is None


def sky_get(url, tries=8, log=print):
    """test_score's fake downloads, plus the cloud, wind and humidity history rule T1 asks for."""
    if "cloud_cover" not in url:
        return ts.fake_get(url)
    rng = np.random.default_rng(len(url))
    times = [(dt.datetime.combine(d, dt.time(6)) + dt.timedelta(hours=k)).strftime("%Y-%m-%dT%H:%M")
             for d in ts.DAYS for k in range(24)]
    return {"hourly": {"time": times, **{f"{v}_previous_day{L}": list(rng.uniform(20, 90, len(ts.DAYS)).repeat(24))
                                         for v in daily.SKY.values() for L in cs.T1_LEADS}}}


def test_a_night_and_an_hour_end_to_end(tmp_path, monkeypatch):
    """score.py with the switch on saves T1's numbers beside the old ones and the weather rows, the pool
    writes the slopes, and publish uses them: the ledger holds the correction, Certainty reads the
    rule's own miss, and without the switch nothing changes."""
    monkeypatch.setattr(sc.hz, "PACE_S", 0)
    cfg = {**ts.CFG, "weather_correction": True}
    asked = []

    def get(url, tries=8, log=print):
        asked.append(url)
        return sky_get(url)

    stores = {"on": tmp_path / "on", "off": tmp_path / "off"}
    for pid in ("kitimat", "second"):
        place = {**ts.PLACE, "id": pid}
        on = sc.score(place, cfg, stores["on"], issue=ts.ISSUE, get=get, fetch_obs=ts.obs_payload,
                      fetch_normal=lambda cid: [], echo=lambda *a: None, now=1)["scores"]
        off = sc.score(place, ts.CFG, stores["off"], issue=ts.ISSUE, get=ts.fake_get, fetch_obs=ts.obs_payload,
                       fetch_normal=lambda cid: [], echo=lambda *a: None, now=1)["scores"]
        assert not (stores["off"] / pid / sc.WEATHER_ROWS).exists()
        assert not list((stores["off"] / pid / "history").glob("prev_sky_*"))
        for L, lead in on["leads"].items():
            for var, v in lead.items():
                assert ("t1" in v) == (int(L) in cs.T1_LEADS and var != "pcp")
                assert {k: x for k, x in v.items() if k != "t1"} == off["leads"][L][var]     # the old fields as they were
    sky_calls = [u for u in asked if "cloud_cover" in u]
    assert len(sky_calls) == 2 * 3 and all(u.count("_previous_day") == 15 and "temperature" not in u for u in sky_calls)
    assert len(list((stores["on"] / "kitimat" / "history").glob("prev_sky_*.json"))) == 3
    slopes = sc.pool_weather(stores["on"], ["kitimat", "second", "elsewhere"], ts.ISSUE, now=1)
    assert slopes["pooled_from"] == ["kitimat", "second"] and slopes["leads"]["1"]["tmax"]["places"]["kitimat"]["slopes"]

    now = int(dt.datetime.combine(ts.ISSUE, dt.time(12), dt.timezone.utc).timestamp())
    place = {**tp.PLACE, "id": "kitimat"}
    pool = ts.CFG["deterministic_pool"]
    state = {}
    for i, m in enumerate(pool):
        times = [(dt.datetime.combine(ts.ISSUE, dt.time(0)) + dt.timedelta(hours=k)).strftime("%Y-%m-%dT%H:%M") for k in range(24 * 8)]
        hourly = {"time": times, "temperature_2m": [5 + i + 3 * np.sin(k / 24 * 2 * np.pi) for k in range(len(times))],
                  "precipitation": [0.02] * len(times), "cloud_cover": [10.0 * i] * len(times),
                  "wind_speed_10m": [3.0 + i] * len(times), "relative_humidity_2m": [60.0] * len(times)}
        for store in stores.values():
            rel = f"kitimat/{ts.ISSUE}/{m}.json"
            sc._write_json(store / rel, {"source": m, "kind": "deterministic", "place": "kitimat", "fetched_at": pub.iso(now - 600),
                                         "runs": {m: pub.iso(now - 6 * 3600)}, "response": {"hourly": hourly}})
            state[m] = {"runs": {m: now - 6 * 3600}, "fetched_unix": now - 600, "fetched_at": pub.iso(now - 600), "file": rel}
    docs = {}
    for name, store in stores.items():
        sc._write_json(store / "kitimat" / "state.json", state)
        docs[name] = pub.publish(place, {"deterministic_pool": pool}, store, tmp_path / ("public_" + name), now=now, echo=lambda *a: None)
    line = json.loads((stores["on"] / "kitimat" / sc.LEDGER).read_text().splitlines()[-1])
    assert "high_weather_correction_c" not in json.loads((stores["off"] / "kitimat" / sc.LEDGER).read_text().splitlines()[-1])
    scores = json.loads((stores["on"] / "kitimat" / "scores.json").read_text())
    pulls = pub.load_pulls(stores["on"], "kitimat", pool)
    for L in cs.T1_LEADS:
        T = ts.ISSUE + dt.timedelta(days=L)
        day = docs["on"]["days"][L - 1]
        for var, name in HIGH_LOW.items():
            F = pd.Series({m: p["daily"][var][T] for m, p in pulls.items()})
            own = slopes["leads"][str(L)][var]["places"]["kitimat"]
            a, spread, w, _, off = pub._weathered(F, scores["leads"][str(L)][var]["t1"], pub._sky(pulls, T, F * 0 + .48), own)
            assert off is not None and abs(off) <= cs.LARGEST
            assert day[name] == pytest.approx(a - off, abs=.05 + 1e-9)
            assert line[name + "_weather_correction_c"][L - 1] == pytest.approx(-off, abs=.005 + 1e-9)   # as applied, deg C
            if var == "tmax":       # Certainty from the rule's own miss and its own disagreement
                p = pub.cert.certainty(pd.Series([own["consensus_mae"]]), pd.Series([spread]),
                                       pd.Series([scores["leads"][str(L)][var]["t1"]["spread_ref"]])).iloc[0]
                assert day["certainty"] == pub._certainty_pct(p)
                assert sum(x["weight"] * x["high"] for x in day["high_by_source"]) == pytest.approx(a - off, abs=.06)
    assert line["high_weather_correction_c"][5:] == [None] * 9 and docs["on"]["days"][5:] == docs["off"]["days"][5:]
    assert docs["on"]["days"][0]["high"] != docs["off"]["days"][0]["high"] or line["high_weather_correction_c"][0] == 0
    for block in ("hourly", "blocks", "today"):                          # the hours keep the fixes and shares they had
        assert block in docs["on"] and docs["on"][block] == docs["off"][block]


def test_old_scores_without_the_new_fields_publish_the_same_bytes(tmp_path):
    """scores.json from before rule T1: the place file, the ledger and the consensus log, byte for byte.
    The three hashes were taken from the code before T1 went in (25 Dec 2026), on test_publish's store."""
    store = tp.make_store(tmp_path)
    sc._write_json(store / sc.WEATHER_SLOPES, {"issue_date": "2026-11-25", "leads": {str(L): {v: {"places": {
        tp.PLACE["id"]: {"slopes": [1.0] * 6, "consensus_mae": 9.0}}} for v in HIGH_LOW} for L in cs.T1_LEADS}})
    pub.publish(tp.PLACE, tp.CFG, store, tmp_path / "public", now=tp.NOW, echo=lambda *a: None)
    files = (tmp_path / "public" / "testplace.json", store / "testplace" / sc.LEDGER, store / "testplace" / "consensus_log.jsonl")
    assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in files] == [
        "c3d6b4d6421285ad22bbb29c3cb17fcbc6f203b429c091324d873ed2a21ea5d1",
        "862ed45f9ac288142e7cccd0960b86c95a3efdbb01c303378057f892b976da6d",
        "222aff6b5f800afe8e2da8fcf5b3fe21c52c21c0fd88fa18d73f8d3113e27e65"]


def t1_block(F, o, lead, weather):
    st = cs.temperature_stats(F, o, lead, ISSUE, weather)
    return {"consensus_mae": 1.0, "spread_ref": .5, **saved(sc._weather(st, MODELS)),
            "sources": {m: {"habit_fix": sc._num(st["habit_fix"][m]), "mse": sc._num(st["mse"][m])} for m in MODELS}}


def test_a_valley_low_is_eased_on_its_habit_fix_and_corrected_after():
    """The order: faded habit, then the valley easing on that habit fix, then the weather-day correction.
    Terrace's town forecast gets nothing of T1."""
    F, o = temps()
    F, o = F - 14, o - 16                                              # freezing lows that the habit fix cools
    rng = np.random.default_rng(5)
    weather = pd.DataFrame({k: rng.uniform(0, 5, len(DAYS)) for k in cs.USUAL[:4]}, DAYS)
    now = int(dt.datetime.combine(ISSUE, dt.time(12), dt.timezone.utc).timestamp())
    T = ISSUE + dt.timedelta(days=1)
    scores = {"issue_date": ISSUE.isoformat(), "leads": {"1": {"tmax": t1_block(F + 6, o + 6, 1, weather), "tmin": t1_block(F, o, 1, weather),
                                                               "pcp": {"sources": {m: {"mae": 1.0} for m in MODELS}}}}}
    pulls = {m: {"daily": pd.DataFrame({"tmax": F.loc[T, m] + 6, "tmin": F.loc[T, m], "pcp": 0.0}, index=[T]),
                 "sky": pd.DataFrame({k: 4.0 for k in daily.SKY}, index=[T]), "run_unix": now, "fetched_unix": now} for m in MODELS}
    slopes = {"issue_date": ISSUE.isoformat(), "leads": {"1": {v: {"places": {"valley": {"slopes": [.4] * 6, "consensus_mae": 1.2}}}
                                                               for v in HIGH_LOW}}}
    place = {**tp.PLACE, "id": "valley", "valley_lows": True}
    cfg = {"deterministic_pool": MODELS, "valley_lows": True}
    used = {}
    doc = pub.build(place, cfg, scores, pulls, None, now, used_out=used, slopes=slopes)
    a, _, w, _, off = pub._weathered(pulls_row(pulls, T, "tmin"), scores["leads"]["1"]["tmin"]["t1"],
                                     pub._sky(pulls, T, pd.Series(0.0, MODELS)), slopes["leads"]["1"]["tmin"]["places"]["valley"])
    raw = float((pulls_row(pulls, T, "tmin") * w).sum())
    assert raw < 0 and raw > a and off                                     # the easing and the correction both act
    assert doc["days"][0]["low"] == pytest.approx(cs.ease_low(raw, a) - off, abs=.05 + 1e-9)
    assert used[1]["low_before_easing_c"] == round(a, 1) and used[1]["low_weather_correction_c"] == round(-off, 2)
    plain = pub.build({**place, "valley_lows": False}, cfg, scores, pulls, None, now, slopes=slopes)
    assert plain["days"][0]["low"] == pytest.approx(a - off, abs=.05 + 1e-9) and plain["days"][0]["high"] == doc["days"][0]["high"]
    # Between the new issue date and that night's scoring, or without slopes: the method before T1, to the byte.
    before = {**scores, "leads": {"1": {v: {k: x for k, x in st.items() if k != "t1"} for v, st in scores["leads"]["1"].items()}}}
    for old, sl in (({"issue_date": "2026-01-01"}, {**slopes, "issue_date": "2026-01-01"}), ({}, None)):
        used, was = {}, {}
        assert pub.build(place, cfg, {**scores, **old}, pulls, None, now, used_out=used, slopes=sl) == \
            pub.build(place, cfg, {**before, **old}, pulls, None, now, used_out=was)
        assert "low_weather_correction_c" not in used[1] and "high_weather_correction_c" not in used[1]
    assert "t1" not in tb.lead_stats(F, F + 1, o, o, 2, ISSUE)


def pulls_row(pulls, T, var):
    return pd.Series({m: p["daily"][var][T] for m, p in pulls.items()}, dtype=float)


def test_daily_means_need_22_hours_and_follow_the_climate_day():
    times = pd.date_range("2026-03-01T06:00", periods=72, freq="h").strftime("%Y-%m-%dT%H:%M").tolist()
    cloud = [10.0] * 24 + [50.0] * 21 + [None] * 3 + [90.0] * 24
    out = daily.hourly_means(times, {"cloud": cloud})
    assert out["cloud"].tolist()[0] == 10 and np.isnan(out["cloud"].tolist()[1]) and out["cloud"].tolist()[2] == 90
    assert daily.hourly_means(times, {}).empty
    got = daily.previous_runs_means({"hourly": {"time": times, "cloud_cover_previous_day2": cloud,
                                                "wind_speed_10m_previous_day2": [None] * 72}}, cs.T1_LEADS)
    assert list(got) == [2] and got[2]["cloud"].tolist()[0] == 10 and got[2]["wind"].isna().all()


def test_backtest_prints_t1_before_and_after_and_writes_nothing(tmp_path, monkeypatch, capsys):
    F, o = temps()
    models = {m: {L: pd.DataFrame({"tmax": F[m], "tmin": F[m] - 5, "pcp": 0.0}) for L in range(1, 8)} for m in MODELS}
    monkeypatch.setattr(bt, "load", lambda: (pd.DataFrame({"tmax": o, "tmin": o - 5, "pcp": 0.0}), models))
    monkeypatch.setattr(bt, "POOL", MODELS)
    monkeypatch.setattr(bt, "PREV", tmp_path / "prev")
    monkeypatch.setattr(bt, "RESULTS", tmp_path / "card.json")
    monkeypatch.setattr(bt, "EVAL_FROM", DAYS[100])
    R = bt.t1_scores()
    live = cs.temperature_consensus(F, o, 1, joint=True).consensus
    assert R.iloc[0]["before"] == pytest.approx((live - o)[DAYS[100]:].abs().mean()) and list(R["lead"]) == [1, 2, 3, 4, 5] * 2
    assert (R["days_corrected"] == 0).all() and (R["after"] == R["faded_habit"]).all()     # no cloud history here
    assert "printed only" in capsys.readouterr().out and not list(tmp_path.iterdir())
