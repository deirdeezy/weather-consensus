"""Hourly wind, humidity and chance of rain by track record (backend/wxc/airscore.py)."""
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from wxc import airscore as a  # noqa: E402

ISSUE = dt.date(2026, 12, 23)
PLACE = {"id": "x", "lat": 54.0, "lon": -128.0, "elevation_m": 10, "truth": {"network": "ECCC", "climate_id": "1"}}
CFG = {"deterministic_pool": ["good", "poor", "wild"]}


def series(begin=ISSUE - dt.timedelta(days=70), days=71):
    t = pd.date_range(begin, periods=24 * days, freq="h")
    wind = 12 + 8 * np.sin(np.arange(len(t)) / 9.0)
    return t, wind


def payload(t, wind, rain):
    h = {"time": [x.strftime("%Y-%m-%dT%H:%M") for x in t]}
    for L in range(1, 8):
        h[f"wind_speed_10m_previous_day{L}"] = list(wind)
        h[f"relative_humidity_2m_previous_day{L}"] = [80.0] * len(t)
        h[f"precipitation_previous_day{L}"] = list(rain)
    return {"hourly": h}


def record():
    t, o = series()
    rng = np.random.default_rng(1)
    rain = (np.arange(len(t)) % 5 == 0) * 1.0
    truth = pd.DataFrame({"temp": 1.0, "wind": o, "rh": 90.0, "rain": rain}, index=t)
    truth.loc[pd.Timestamp(ISSUE):] = 500.0  # not known yet: must change nothing
    air = {"good": payload(t, o / 4, rain), "poor": payload(t, o / 2 + rng.normal(0, 3, len(t)), rain * 0),
           "wild": payload(t, rng.uniform(0, 40, len(t)), rain * 0)}
    return a.build(air, air, truth, ISSUE)


def test_each_source_is_moved_to_the_stations_wind():
    air = record()
    mean_f, mean_o, stretch, error = air["wind"]["good"]["1"]
    assert stretch == pytest.approx(4, abs=0.05) and mean_o == pytest.approx(12, abs=0.6) and error < 1.5
    wind, w = a.value({"good": 5.0, "poor": 10.0, "wild": 3.0}, air, "wind", 1)
    assert 15 < wind < 20.5  # 5 at the best source is 20 at the station
    assert w["good"] == pytest.approx(0.35) and w["wild"] < w["good"]
    air["wind"]["poor"]["1"][3] = 1.0
    assert "wild" not in a.value({"good": 5.0, "poor": 10.0, "wild": 3.0}, air, "wind", 1)[1]  # far worse than the rest


def test_votes_count_by_hourly_record():
    air = record()
    assert air["wet"]["good"]["1"] == 0 and air["wet"]["poor"]["1"] == pytest.approx(0.2, abs=0.01)
    third = a.chance({"good": 1.0, "poor": 0.0, "wild": 0.0}, air, 2)
    assert third == pytest.approx(0.35)  # the best record carries the 35% cap, not a third
    assert a.chance({"good": 0.0, "poor": 1.0}, {}, 2) is None
    assert a.value({"good": 5.0}, {}, "wind", 1)[0] is None


def test_humidity_stays_within_100_and_wind_above_0():
    air = {"rh": {"m": {"1": [50.0, 95.0, 2.0, 5.0]}}, "wind": {"m": {"7": [20.0, 5.0, 2.0, 5.0]}}}
    assert a.value({"m": 99.0}, air, "rh", 0)[0] == 100 and a.value({"m": 1.0}, air, "wind", 9)[0] == 0


def test_a_normal_night_asks_for_the_last_days_only(tmp_path):
    asked = []

    def get(url, **_):
        begin = url.split("start_date=")[1][:10]
        asked.append(begin)
        t = pd.date_range(begin, "2026-12-23T23:00", freq="h")
        return payload(t, np.ones(len(t)), np.zeros(len(t)))

    first = a.forecasts(PLACE, CFG, tmp_path, ISSUE, get)
    assert set(asked) == {"2026-10-22"} and set(first) == set(CFG["deterministic_pool"])
    asked.clear()
    again = a.forecasts(PLACE, CFG, tmp_path, ISSUE, get)
    assert set(asked) == {"2026-12-19"} and again == first

    def refused(url, **_):
        raise OSError("refused")

    assert a.forecasts(PLACE, CFG, tmp_path, ISSUE, refused, log=lambda *_: None) == first


def test_a_place_without_a_station_has_no_record(tmp_path):
    def never(*_, **__):
        raise AssertionError("nothing to download")
    for p in ({**PLACE, "truth": {}}, {**PLACE, "truth": {"network": "NOAA", "climate_id": "1"}}):
        assert a.nightly(p, CFG, tmp_path, ISSUE, never, never) == (None, None)


def test_a_town_learns_from_its_own_station_not_the_airport(tmp_path):
    t, o = series()
    text = "DATE_PST,TEMP_MEAN,WSPD_SCLR,HUMIDITY\n" + "\n".join(
        f"{(x - pd.Timedelta(hours=8)):%Y-%m-%d %H:%M},3.0,{v / 3.6:.3f},90" for x, v in zip(t, o))
    place = {**PLACE, "town_blend": {"town_station": {"id": "E1"}}}

    def airport(*_):
        raise AssertionError("the airport's wind is not the town's")

    air, hours = a.nightly(place, CFG, tmp_path, ISSUE, lambda url, **_: payload(t, o / 2, o * 0), airport, get_text=lambda url: text)
    assert air["wind"]["good"]["1"][1] == pytest.approx(12, abs=0.6) and "wet" not in air and hours.temp.eq(3).all()
    end = a.parse_town("DATE_PST,TEMP_MEAN,WSPD_SCLR,HUMIDITY\n2026-12-22 24:00,3,1,90\n")
    assert end.index[0] == pd.Timestamp("2026-12-23 07:00") and end.wind.iloc[0] == pytest.approx(3.6)


def test_hourly_values_use_the_record():
    from wxc import hourly as hr
    t = dt.datetime(2026, 12, 23, 18)
    key = hr.hour_key(t)
    src = lambda w, r, p: {"temp": {key: 1.0}, "precip": {key: p}, "cloud": {key: 50}, "snowfall": {key: 0.0},
                           "rh": {key: r}, "wind": {key: w}, "wind_dir": {key: 90}}
    sources = {"good": src(5.0, 80, 1.0), "poor": src(10.0, 80, 0.0), "wild": src(3.0, 80, 0.0)}
    plain = hr.hour_values(sources, t, ISSUE, {}, {})
    learned = hr.hour_values(sources, t, ISSUE, {}, {"air": record()})
    assert (plain["wind"], plain["rh"], plain["chance"]) == (5.0, 80, pytest.approx(1 / 3))
    assert 15 < learned["wind"] < 20.5 and learned["rh"] == pytest.approx(90) and learned["chance"] == pytest.approx(0.35)


def test_today_without_a_live_station_spans_the_whole_day():
    from wxc import hourly as hr
    issue = dt.date(2026, 12, 23)
    hours = [dt.datetime(2026, 12, 23, 6) + dt.timedelta(hours=k) for k in range(24)]
    temp = {hr.hour_key(t): (9.0 if k == 1 else 2.0) for k, t in enumerate(hours)}
    zero = {k: 0.0 for k in temp}
    sources = {m: {"temp": temp, "precip": {k: p for k in temp}, "cloud": zero, "snowfall": zero, "rh": zero, "wind": zero,
                   "wind_dir": zero} for m, p in (("a", 1.0), ("b", 0.0), ("c", 0.0), ("d", 0.0))}
    st = {m: {"habit_fix": 0.0, "mse": 1.0, "mae": 1.0, "brier": b} for m, b in zip("abcd", (0.01, 0.2, 0.2, 0.2))}
    scores = {"leads": {"1": {v: {"sources": st} for v in ("tmax", "tmin", "pcp_airport")}}}
    now = int(dt.datetime(2026, 12, 23, 18, tzinfo=dt.timezone.utc).timestamp())
    today = hr.today_block(sources, scores, {}, now, issue, None, None, None)
    assert today["high"] == 9.0  # an hour already past still counts
    assert today["precip_chance_rest"] == 35  # the source with the best record, not one in four


def test_downloads_stop_when_the_nights_time_is_used_up(tmp_path, monkeypatch):
    monkeypatch.setattr(a, "_spent", [a.BUDGET_S + 1.0])

    def never(*_, **__):
        raise AssertionError("no time left")

    assert a.forecasts(PLACE, CFG, tmp_path, ISSUE, never, log=lambda *_: None) == {}
