"""Offline checks for the pre-registered snow phase replay."""
import datetime as dt
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "scripts"))
import snow_phase as sp  # noqa: E402
from snow_phase import sd  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("network"))


@pytest.mark.parametrize("t,rh,tw", [(20, 50, 13.6993), (30, 70, 25.5957),
                                     (10, 80, 7.9286), (0, 90, -0.9305)])
def test_stull(t, rh, tw):
    # Reference values from Stull (2011), equation (1), RH in percent.
    assert sp.wet_bulb(t, rh) == pytest.approx(tw, abs=0.0001)


def test_p0_median_wet_models_and_shipped_fallback():
    shares = pd.DataFrame([[.8, .9, .1], [.2, .2, .8], [0, 1, np.nan],
                           [np.nan] * 3, [np.nan] * 3, [np.nan] * 3])
    temp = pd.Series([5, -5, 0, 0, 1, 2])
    assert list(sp.p0(shares, temp)) == ["snow", "rain", "mixed", "snow", "mixed", "rain"]


@pytest.mark.parametrize("tw,mm,want", [
    ([.5, 1.5], [.4, .1], "snow"), ([.5, 1.5], [.1, .4], "rain"),
    ([.5, 1.5], [.1, .1], "mixed"), ([.6, 1.4], [10, 1], "mixed"),
    ([0, 2], [.09, .1], "rain"), ([0, 2], [.09, 0], "mixed"),
    ([0, 0], [0, 0], "snow"),
])
def test_p1_hour_weights_and_inclusive_cutoffs(tw, mm, want):
    assert sp.p1(pd.Series(tw), pd.Series(mm), [0, 0]).iloc[0] == want


def test_habit_fix_calendar_window_stops_before_issue():
    dates = pd.date_range("2025-01-01", periods=40).date
    obs = pd.DataFrame({"tmax": 5., "tmin": 0.}, index=dates)
    hi = pd.DataFrame({"a": 9., "b": np.nan}, index=dates)
    lo = pd.DataFrame({"a": 2., "b": 1.}, index=dates)
    # Lead 3 for index 39 uses indices 6 through 35 inclusive.
    hi.iloc[[5, 36, 39], 0] = 999
    hi.iloc[35, 0] += 30
    fix = sp.habit_fix(hi, lo, obs, 3)
    assert fix.iloc[-1].to_dict() == {"a": 3.5, "b": 1.}
    assert fix.iloc[12].isna().all()  # only nine verified days


def test_kitimat_next_morning_and_station_mean():
    dates = pd.date_range("2025-03-26", periods=7).date
    obs = pd.DataFrame({"sog": [1, 2, 1, 1, np.nan, 0, 1], "pcp": [1, 2, 2, 3, 0, 1, 0],
                        "mean": [5, 2, 1.9, 5, 0, -2, 0]}, index=dates)
    assert list(sp.truth(sd.KITIMAT, obs)) == [
        "snow", "rain", "other wet", "other wet", "dry", "snow", "dry"]
    # Never bridge a missing morning.
    assert sp.truth(sd.KITIMAT, obs.drop(dates[1])).iloc[0] == "other wet"


def test_terrace_requires_measured_zero():
    obs = pd.DataFrame({"snow": [1, 0, 1, 0, np.nan, 2, 0], "rain": [0, 2, 2, 1.9, 3, np.nan, 0],
                        "pcp": [1, 2, 3, 1.9, 3, 2, 0]})
    assert list(sp.truth(sd.TERRACE_A, obs)) == [
        "snow", "rain", "other wet", "other wet", "other wet", "other wet", "dry"]


def sample_rows():
    rows = []
    for cid in sp.PLACES:
        for winter in sd.WINTERS:
            for truth in ("rain", "snow"):
                n = 13 if truth == "snow" and cid == sd.KITIMAT else 10 if truth == "snow" else 11
                for i in range(20):
                    rows.append((cid, winter, 1, truth, "snow" if i < 10 else "rain",
                                 "snow" if i < n else "mixed"))
    return pd.DataFrame(rows, columns=["station", "winter", "lead", "truth", "P0", "P1"])


def test_pass_exact_limits_and_only_primary_snow():
    r = sample_rows()
    late = r.assign(lead=4, P1="rain")
    assert sp.verdict(pd.concat([r, late])) == dict(a=True, b=True, c=True, d=True)
    assert sp.rates(r, "P1", mixed=True) == (1, 1)


@pytest.mark.parametrize("index,value,failed", [(32, "mixed", "a"), (11, "snow", "b"),
                                               (109, "rain", "d"), (91, "snow", "d")])
def test_individual_failures(index, value, failed):
    r = sample_rows()
    r.loc[index, "P1"] = value
    assert [k for k, ok in sp.verdict(r).items() if not ok] == [failed]


def test_one_winter_tie_fails_even_if_pooled_gain_enough():
    r = sample_rows()
    r.loc[30:32, "P1"] = "mixed"
    r.loc[73:75, "P1"] = "snow"
    assert sp.verdict(r) == dict(a=True, b=True, c=False, d=True)


def test_two_winter_cache_replay_with_missing_pilot_and_rain(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sd, "CACHE", tmp_path / "snow_depth")
    monkeypatch.setattr(sd, "POOL", ["gem_seamless"])
    monkeypatch.setattr(sp, "CACHE", tmp_path / "snow_phase")
    monkeypatch.setattr(sp, "OUT", tmp_path / "output")
    monkeypatch.setattr(sd, "bc_stations", lambda: {sd.TERRACE_A: {
        "LATITUDE": 542807000, "LONGITUDE": -1283500000, "ELEVATION": 217}})
    calls = []

    def save(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))

    def weather(a, b, variables):
        times = pd.date_range(str(a), str(b) + " 23:00", freq="h")
        values = {"precipitation": .1, "snowfall": .07, "temperature_2m": 4., "relative_humidity_2m": 99}
        return {"hourly": {"time": list(times.strftime("%Y-%m-%dT%H:%M")),
                           **{k: [values[k.split("_previous")[0]]] * len(times) for k in variables}}}

    def fake_get(url):
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        calls.append(q)
        return weather(q["start_date"][0], q["end_date"][0], q["hourly"][0].split(","))

    dates = pd.date_range(*sd.FETCH_SPAN)
    station = {"features": [{"properties": {
        "LOCAL_DATE": str(d.date()), "MAX_TEMPERATURE": 1., "MIN_TEMPERATURE": -1.,
        "TOTAL_PRECIPITATION": 2., "TOTAL_SNOW": d.day % 2, "SNOW_ON_GROUND": d.day % 2,
        "MEAN_TEMPERATURE": 2.}} for d in dates]}
    save(tmp_path / "daily_1064324.json", station)
    save(sd.CACHE / "eccc/daily_1068134.json", station)
    for f in station["features"]:
        f["properties"]["TOTAL_RAIN"] = 0 if f["properties"]["TOTAL_SNOW"] else 2
    monkeypatch.setattr(sd, "eccc_get", lambda url: station)
    monkeypatch.setattr(sp.om, "get_json", fake_get)
    for w, (a, b) in sd.fetch_spans().items():
        keys = [f"{v}_previous_day{i}" for v in sd.VARIABLES for i in sd.LEADS]
        save(sd.prev_path(sd.TERRACE_A, w, sd.POOL[0]), weather(a, b, keys))
        save(sd.kitimat_snow_path(w, sd.POOL[0]), weather(a, b, [k for k in keys if k.startswith("snow")]))
    # Pilot starts on 1 November 2025. Only the second winter's warm-up needs temperature.
    save(tmp_path / "prev/gem_seamless.json", weather("2025-11-01", "2026-04-01",
                                                     [k for k in keys if not k.startswith("snow")]))
    with pytest.raises(SystemExit, match="fetch"):
        sp.main([])
    assert not calls
    sp.main(["--fetch"])
    assert "weighted" in capsys.readouterr().out
    rh = [q for q in calls if q["hourly"][0].startswith("relative_humidity")]
    assert len(rh) == 4 and len(calls) == 6
    assert {q["latitude"][0] for q in rh} == {"54.0536", "54.4686"}
    assert all(q["hourly"] == [",".join(f"relative_humidity_2m_previous_day{i}" for i in sd.LEADS)]
               for q in rh)
    warmup = next(q for q in calls if q["start_date"] == ["2025-08-28"])
    assert warmup["end_date"] == ["2025-10-31"] and "precipitation" not in warmup["hourly"][0]
    count = len(calls)
    sp.main(["--fetch"])
    sp.main([])
    assert len(calls) == count
    days = pd.read_csv(sp.OUT / "per_day.csv")
    assert len(days) == 2 * 302 * 5
    assert set(days.P0) == set(days.P1) == {"snow"}  # hourly 4 C corrected to 0 C
    report = (sp.OUT / "results.md").read_text()
    assert "Readings" in report and "sweep" in report and "(c) FAIL" in report


def test_replay_independent_hourly_medians_and_climate_boundary(monkeypatch):
    day = dt.date(2025, 11, 1)
    monkeypatch.setattr(sd, "WINTERS", {"short": (day, day)})
    dates = pd.date_range(sd.fetch_spans()["short"][0], day + dt.timedelta(days=1)).date
    obs = pd.DataFrame({"tmax": 0., "tmin": 0., "rain": 0., "snow": 1., "pcp": 2.}, index=dates)
    hours = pd.date_range("2025-11-01 06:00", periods=24, freq="h")
    models, frames = {}, {}
    # Corrected temperatures -3, -3, +6 average 0, median RH is 99%.
    # The last hour is warm. A single model's earlier downpour must not outweigh it.
    for m, raw, rh, p in [("a", -2., 10., 10.), ("b", -2., 99., 0.), ("c", 7., 99., 0.)]:
        d = pd.DataFrame({"tmax": 2., "tmin": 0., "share": np.nan}, index=dates)
        if m == "a":
            d["share"] = .8  # just one wet model, no chance gate
        models[m] = {1: d}
        frames[m] = pd.DataFrame({"temperature_2m_previous_day1": [raw] * 23 + [raw + 3],
                                  "relative_humidity_2m_previous_day1": rh,
                                  "precipitation_previous_day1": [p] * 23 + [.1]}, index=hours)
    row = sp.replay(sd.TERRACE_A, "short", obs, frames, models, 1).iloc[0]
    assert (row.P0, row.P1, row.wet_hours, row.tw_hours) == ("snow", "rain", 1, 24)
    for frame in frames.values():
        frame["precipitation_previous_day1"] = 0.
        frame["temperature_2m_previous_day1"] += .5
    row = sp.replay(sd.TERRACE_A, "short", obs, frames, models, 1).iloc[0]
    assert (row.P1_cold, row.P1, row.P1_warm) == ("mixed", "snow", "snow")
    for frame in frames.values():
        frame["relative_humidity_2m_previous_day1"] = np.nan
    with pytest.raises(ValueError, match="cannot classify"):
        sp.replay(sd.TERRACE_A, "short", obs, frames, models, 1)
