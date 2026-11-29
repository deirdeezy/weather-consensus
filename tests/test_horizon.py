"""Days 8 to 14 helpers: Single Runs by lead and the daily normal (no network)."""
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs/research/rain_chance"))

from long_rain_test import archived_rain, load_station_rain  # noqa: E402
from wxc import horizon as hz  # noqa: E402


def test_single_run_days_are_numbered_from_the_run_date(tmp_path):
    run = dt.date(2026, 6, 1)
    times = [(dt.datetime(2026, 6, 1) + dt.timedelta(hours=k)).strftime("%Y-%m-%dT%H:%M")
             for k in range(16 * 24)]
    temp = [10.0 + (k // 24) for k in range(16 * 24)]  # warmer each UTC day
    path = hz.single_run_path(tmp_path, "kitimat", "m", run)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"hourly": {"time": times, "temperature_2m": temp,
                                           "precipitation": [0.0] * len(times)}}))
    d = hz.single_runs_daily(tmp_path, "kitimat", "m")
    assert set(d) == set(range(1, 15))
    assert d[1].index[0] == dt.date(2026, 6, 2) and d[14].index[0] == dt.date(2026, 6, 15)
    # climate day 2 Jun runs 06 UTC 2 Jun to 06 UTC 3 Jun: max is the 3 Jun UTC value
    assert d[1].tmax.iloc[0] == 12.0


def test_missing_runs_are_fetched_once(tmp_path):
    calls = []

    def get(url, log=None):
        calls.append(url)
        return {"hourly": {"time": [], "temperature_2m": []}}

    place = {"id": "kitimat", "lat": 54, "lon": -128, "elevation_m": 98}
    days = [dt.date(2026, 6, 1), dt.date(2026, 6, 2)]
    hz.fetch_single_runs(place, ["a", "b"], days, tmp_path, get=get, sleep=lambda s: None, echo=lambda *a: None)
    hz.fetch_single_runs(place, ["a", "b"], days, tmp_path, get=get, sleep=lambda s: None, echo=lambda *a: None)
    assert len(calls) == 4 and all("run=2026-06-0" in c and "T00%3A00" in c for c in calls)


def _records(years=(2000, 2001)):
    feats = []
    for y in years:
        for d in pd.date_range(f"{y}-01-01", f"{y}-12-31"):
            summer = 15 * (1 - abs(d.day_of_year - 196) / 182)
            feats.append({"properties": {"LOCAL_DATE": f"{d.date()} 00:00:00", "MAX_TEMPERATURE": 5 + summer,
                                         "MIN_TEMPERATURE": summer - 2, "TOTAL_PRECIPITATION": 2.0}})
    return [{"features": feats}]


def test_normal_follows_the_seasons_and_handles_leap_day():
    n = hz.daily_normal(_records(), years=(2000, 2001))
    assert n.loc[196, "tmax"] == pytest.approx(20, abs=0.5)
    assert n.loc[15, "tmax"] < 7 and n.loc[196, "wet_share"] == 1.0
    looked = hz.normal_for(n, [dt.date(2024, 2, 29), dt.date(2024, 2, 28), dt.date(2024, 3, 1)])
    assert looked.tmax.iloc[0] == looked.tmax.iloc[1]  # 29 Feb uses 28 Feb
    assert looked.tmax.iloc[2] == n.loc[60, "tmax"]   # 1 Mar is day 60 in every year


def test_runs_open_meteo_does_not_have_are_not_asked_for_again(tmp_path):
    calls = []

    def get(url, log=None):
        calls.append(url)
        raise RuntimeError("open-meteo error: The requested model run is not available.")

    place = {"id": "kitimat", "lat": 54, "lon": -128, "elevation_m": 98}
    old, recent = dt.date.today() - dt.timedelta(days=10), dt.date.today() - dt.timedelta(days=1)
    for _ in range(2):
        hz.fetch_single_runs(place, ["a"], [old, recent], tmp_path, get=get,
                             sleep=lambda s: None, echo=lambda *a: None)
    assert len(calls) == 3  # old run asked once; the recent one may still arrive


def test_learned_rain_share_masks_issue_day_and_uses_calendar_window():
    issue = dt.date(2026, 11, 1)
    dates = pd.date_range(issue - dt.timedelta(days=65), issue + dt.timedelta(days=10)).date
    vote = pd.Series(1., index=dates)
    normal = pd.Series(0., index=dates)
    obs = pd.Series(0., index=dates)
    obs.iloc[:4] = 2  # before the training window
    obs.iloc[4:19] = 1  # exactly 1 mm counts as wet
    obs.iloc[64:] = 2  # preceding climate day still open at initialization
    assert hz.fit_rain_vote_share(vote, normal, obs, issue) == pytest.approx(0.25)
    obs.iloc[4:44] = float("nan")
    assert hz.fit_rain_vote_share(vote, normal, obs, issue) == 0
    obs.iloc[44] = float("nan")
    assert hz.fit_rain_vote_share(vote, normal, obs, issue) is None


def test_rain_fit_bounds_and_missing_votes():
    issue = dt.date(2026, 11, 1)
    dates = pd.date_range(issue - dt.timedelta(days=60), periods=60).date
    vote = pd.Series(0.6, index=dates)
    normal = pd.Series(0.5, index=dates)
    obs = pd.Series(3., index=dates)
    assert hz.fit_rain_vote_share(vote, normal, obs, issue) == 1
    assert hz.fit_rain_vote_share(vote, normal, obs * 0, issue) == 0
    assert hz.fit_rain_vote_share(normal, normal, obs, issue) is None
    forecast = pd.DataFrame({"a": [1., 0, None], "b": [None, 3, None]})
    votes = hz.model_wet_vote(forecast)
    assert votes.iloc[:2].tolist() == [1, 0.5]
    assert pd.isna(votes.iloc[2])
    assert votes.dtype.kind == "f"


def test_rain_replay_reads_projected_geomet_fields_and_checks_station(tmp_path):
    feature = {"id": "1064324.2026.4.1",
               "properties": {"LOCAL_DATE": "2026-04-01 00:00:00", "TOTAL_PRECIPITATION": None}}
    path = tmp_path / "daily.json"
    path.write_text(json.dumps({"features": [feature]}))
    rain = load_station_rain(path, "1064324")
    assert rain.index.tolist() == [dt.date(2026, 4, 1)] and pd.isna(rain.iloc[0])
    with pytest.raises(ValueError, match="expected station"):
        load_station_rain(path, "0")
    path.write_text(json.dumps({"features": [feature], "links": [{"rel": "next"}]}))
    with pytest.raises(ValueError, match="paginated"):
        load_station_rain(path, "1064324")


def test_late_lead_rain_boundary_counts_the_stamp_at_the_end_of_the_day(tmp_path):
    run = dt.date(2026, 6, 1)
    dates = pd.date_range(run, periods=13 * 24, freq="h")
    target = run + dt.timedelta(days=10)
    opening = dt.datetime.combine(target, dt.time(6))
    closing = opening + dt.timedelta(days=1)
    rain = [0.0] * len(dates)
    rain[dates.get_loc(opening)] = 2.0
    rain[dates.get_loc(closing)] = 8.0
    payload = {"hourly": {"time": dates.astype(str).tolist(), "precipitation": rain,
                          "temperature_2m": [0.0] * len(dates)}}
    path = hz.single_run_path(tmp_path, "kitimat", "model", run)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(payload))
    leads = range(10, 11)
    current = hz.single_runs_daily(tmp_path, "kitimat", "model", leads)[10].at[target, "pcp"]
    assert archived_rain(path.parent, leads, False)[10].at[target] == current == 2.0
    assert archived_rain(path.parent, leads, True)[10].at[target] == 8.0
