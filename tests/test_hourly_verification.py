"""Past-only hourly verification, and both sides of the experimental wind switch."""
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "docs/research/hourly_tests"), str(ROOT / "backend"), str(ROOT / "tests")]
import hourly_backtest as study
from test_hourly import ISSUE, NOW, T0, scores, source
from wxc import hourly as hr


def test_only_apparent_temperature_changes_when_correction_enabled():
    sources = {m: source(temp=-3.0, wind=8.0) for m in "abc"}
    original = hr.build(sources, scores(), {}, NOW, ISSUE, None, [])
    fixed = hr.build(sources, scores(), {}, NOW, ISSUE, None, [], wind_bias_kmh=20)
    for section in ("hourly", "blocks"):
        for before, after in zip(original[section], fixed[section]):
            assert before["feels_like"] < -3
            assert after["feels_like"] == -3
            assert before | {"feels_like": -3.0} == after
    assert original["today"] == fixed["today"]
    assert hr.corrected_wind(None, 3) is None


def test_fit_requires_matching_station_sufficient_observations_and_timeliness():
    time = T0.replace(tzinfo=dt.timezone.utc)
    fit = {"place": "kitimat", "station": "1064324", "method": "sheltered_wind_v1",
           "hours": 12, "median_error_kmh": 3.0, "available_at": time.isoformat()}
    place = {"id": "kitimat", "obs_station": {"climate_id": "1064324"}}
    assert hr.wind_bias(fit, place, NOW) == 3
    for edit in [{"method": "old"}, {"station": "elsewhere"}, {"place": "other"}, {"hours": 11},
                 {"available_at": "invalid"}, {"available_at": "2026-11-20"},
                 {"median_error_kmh": float("nan")}]:
        assert hr.wind_bias(fit | edit, place, NOW) is None
    assert hr.wind_bias(fit, place, NOW - 1) is None
    assert hr.wind_bias(fit, place, NOW + 31*86400) is None
    assert hr.wind_bias([], place, NOW) is None


def test_wind_fit_deduplicates_and_excludes_late_and_future_truth():
    cutoff = pd.Timestamp("2026-02-01T15:00Z")
    times = pd.date_range(end=cutoff, periods=15, freq="h")
    data = pd.DataFrame({"lead": 1, "valid": times, "processed": times, "wind": 5., "obs_wind": 3.})
    data.loc[0, "processed"] = cutoff + pd.Timedelta(hours=1)
    data.loc[1, "lead"] = 2
    data.loc[14, "obs_wind"] = 9999
    data = pd.concat([data, data.iloc[[4]]], ignore_index=True)
    fit = study.fit_wind(data, cutoff)
    assert fit["hours"] == 12
    assert fit["median_error_kmh"] == 2
    assert study.fit_wind(data, cutoff - pd.Timedelta(hours=1)) is None


def test_rain_training_excludes_late_valid_events_even_if_issued_before_split():
    dates = pd.date_range("2026-01-01", periods=6, tz="UTC")
    data = pd.DataFrame({"issued": dates, "valid": dates+pd.Timedelta(hours=2),
                         "lead": 2, "p": [0., .5, 1., .1, .4, .9], "wet": [0., 1., 1., 0., 0., 1.]})
    data.loc[2, "valid"] = dates[3]
    base, bins = study.rain_scores(data, True)
    data.loc[2, "wet"] = 0
    assert study.rain_scores(data, True)[0] == base
    assert base[0]["train"] == 2 and base[0]["n"] == 3
    for forecast in ["raw", "calibrated"]:
        assert sum(b["n"] for b in bins if b["forecast"] == forecast) == 3


def test_reliability_uses_separate_calibrated_probability_bins():
    cases = pd.DataFrame({"p": [.80, 1.0], "fitted": [.38, .51], "wet": [0., 1.]})
    raw = study.reliability_bins(cases, 1, 6, "p")
    calibrated = study.reliability_bins(cases, 1, 6, "fitted")
    assert [(r["bin_lower"], r["n"], r["observed"]) for r in raw] == [(.8, 2, .5)]
    assert [(r["bin_lower"], r["n"], r["observed"]) for r in calibrated] == [(.2, 1, 0.), (.4, 1, 1.)]


def test_fixed_block_requires_every_gauge_hour_and_keeps_open_ended_bins(tmp_path):
    p = tmp_path / "kitimat/single/m/2026-01-01.json"
    p.parent.mkdir(parents=True)
    idx = pd.date_range("2026-01-03T12:00Z", periods=3, freq="h")
    h = {"time": list(idx.strftime("%Y-%m-%dT%H:%M")), "temperature_2m": [0, 1, 2],
         "precipitation": [.1, .1, 0.]}
    p.write_text(json.dumps({"hourly": h}))
    truth = pd.DataFrame({"obs": [0., 0., 0.], "pcp": [0., 0., float("nan")]}, index=idx)
    row = study.fixed_runs(tmp_path, truth, ["m"]).iloc[0]
    assert row.lead == 48 and row.p == 1 and pd.isna(row.wet)


def test_climate_truth_keeps_only_unflagged_records_and_only_the_approved_station(tmp_path):
    path = tmp_path / "climate.json"
    props = {"CLIMATE_IDENTIFIER": study.STATION, "UTC_DATE": "2026-11-21T12:00:00Z",
             "TEMP": 1.5, "TEMP_FLAG": "", "PRECIP_AMOUNT": 999., "PRECIP_AMOUNT_FLAG": "M"}
    path.write_text(json.dumps({"features": [{"properties":props}]}))
    df = study.climate_truth(path)
    assert df.iloc[0].obs == 1.5 and pd.isna(df.iloc[0].pcp)
    props["CLIMATE_IDENTIFIER"] = "other"
    path.write_text(json.dumps({"features": [{"properties":props}]}))
    with pytest.raises(ValueError):
        study.climate_truth(path)


def test_hour_specific_fixed_run_ablation_learns_prior_days_on_common_models():
    rows = []
    for issue in pd.date_range("2025-11-01T12:00Z", periods=30, freq="D"):
        for lead, error in [(1, 4.), (2, -4.)]:
            rows.append({"issued": issue, "valid": issue + pd.Timedelta(hours=lead),
                         "lead": lead, "obs": 10., "a": 10.+error})
    summary = study.fixed_habit(pd.DataFrame(rows), ["a"])
    methods = {r["method"]: r for r in summary["overall"]}
    assert methods["raw"]["mae_c"] == methods["pooled_fix"]["mae_c"] == 4
    assert methods["hour_fix"]["mae_c"] == 0
    # Ten days in the cell with the newest target no later than issue minus two days.
    assert summary["issues"] == 19
    assert methods["hour_fix"]["n"] == 38


def test_fixed_run_training_matches_daily_engine_and_hourly_cutoff():
    import hourly_fixed_replay as replay
    from wxc import consensus

    issues = pd.date_range("2026-04-01", periods=62, tz="UTC")
    pieces = []
    station = {}
    for i, issue_day in enumerate(issues):
        for day_lead in (1, 2):
            valid = pd.date_range(issue_day + pd.Timedelta(days=day_lead, hours=6), periods=24, freq="h")
            for t in valid:
                station[t] = 10.0
            values = [10 + (k % 2) + (i % 7) + day_lead for k in range(24)]
            pieces.append(pd.DataFrame({"run": issue_day, "valid": valid, "m": values}))
    raw = pd.concat(pieces).set_index(["run", "valid"])
    truth = pd.DataFrame({"obs": station})
    daily = pd.DataFrame({"tmax": 10., "tmin": 10.}, index=pd.date_range(issues[0], periods=65))
    scores, hour_scores = replay.training_stats(raw, truth, daily)
    issue = issues[58]
    l1 = raw.loc[(raw.index.get_level_values("valid") - pd.Timedelta(hours=6)).normalize()
                 - raw.index.get_level_values("run") == pd.Timedelta(days=1)].droplevel("run")
    daily_max = l1.groupby((l1.index - pd.Timedelta(hours=6)).date).max()
    daily_obs = daily.tmax.copy()
    daily_obs.index = daily_obs.index.date
    expected = consensus.temperature_stats(daily_max, daily_obs, 1, issue.date())
    got = scores[issue]["leads"]["1"]["tmax"]["sources"]["m"]
    assert got == {key: round(expected[key]["m"], 4) for key in ("habit_fix", "mse")}
    hour = 9
    payload = {"m": {"hourly": {"time": l1.index.strftime("%Y-%m-%dT%H:00").tolist(),
                                "temperature_2m_previous_day1": l1.m.tolist()}}}
    hourly_obs = truth.obs.copy()
    hourly_obs.index = hourly_obs.index.strftime("%Y-%m-%dT%H:00")
    original = hr.hourly_habit(payload, hourly_obs, issue.date(), ["m"])
    assert hour_scores[issue]["sources"]["m"]["1"]["bias"][hour] == original["m"]["1"]["bias"][hour]
    altered = truth.copy()
    # The issue date starts at 06 UTC, when the climate day before it is complete.
    altered.loc[altered.index >= issue + pd.Timedelta(hours=6), "obs"] += 100
    _, altered_scores = replay.training_stats(raw, altered, daily)
    assert altered_scores[issue] == hour_scores[issue]
