"""Offline checks for R, registered 14 Dec 2026."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend/scripts"))
import now_rain_switch as r  # noqa: E402

WET = (.2, 0, 61)
DRY = (.19, None, None)


def switches(**changes):
    args = dict(falling=True, baseline="snow", air=.1, issued=8400, observed=7200,
                gauges={3600: (.2, .2), 7200: (.2, .2)}, models=[WET] * 3 + [DRY] * 2)
    return r.rain_switch(**(args | changes))


@pytest.mark.parametrize("change", [
    dict(air=0.), dict(air=-.1), dict(air=None), dict(air=float("nan")),
    dict(falling=False), dict(falling=None), dict(baseline="mixed"), dict(baseline="rain"),
    dict(observed=7199), dict(observed=8401), dict(observed=None),
])
def test_station_gates(change):
    assert switches()  # positive air, exactly 20 minutes, both hours at the threshold
    assert not switches(**change)


@pytest.mark.parametrize("hour", [3600, 7200])
@pytest.mark.parametrize("pair", [(.19, .2), (.2, .19), (None, .2), (.2, None), None])
def test_both_gauges_in_both_completed_hours(hour, pair):
    gauges = {t: (.2, .2) for t in (0, 3600, 7200, 10800)}
    if pair is None:
        del gauges[hour]  # no borrowing an earlier or a future hour
    else:
        gauges[hour] = pair
    assert not switches(gauges=gauges)


def test_valid_precipitation_and_strict_majority():
    assert not switches(models=[WET] * 4 + [(v, 0, 61) for v in (None, -1, float("nan"))])
    assert not switches(models=[WET, WET, WET, DRY, DRY, DRY])
    assert switches(models=[WET] * 3 + [DRY] * 2 + [(None, None, None)] * 4)


@pytest.mark.parametrize("code", [51, 53, 55, 61, 63, 65, 80, 81, 82])
def test_liquid_codes(code):
    assert switches(models=[WET] * 4 + [(.2, 0, code)])


@pytest.mark.parametrize("code", [None, 0, 56, 57, 66, 67, *range(71, 78), 85, 86, 95])
def test_one_wet_model_veto(code):
    assert not switches(models=[WET] * 8 + [(.2, 0, code)])


@pytest.mark.parametrize("snow", [.01, None, float("nan")])
def test_every_wet_model_needs_zero_snow_even_at_terrace(snow):
    models = [WET] * 8 + [(.2, snow, 61)]
    assert not switches(models=models)
    assert not switches(terrace=True, models=models)


def test_terrace_omits_gauges_age_and_codes_only():
    args = dict(terrace=True, gauges=None, observed=None, models=[(.2, 0, None)] * 5)
    assert switches(**args)
    assert not switches(**args, air=0)
    assert not switches(**(args | dict(models=args["models"][:4])))


@pytest.fixture(scope="module")
def replay():
    if subprocess.run(["git", "cat-file", "-e", r.DATA], cwd=r.ROOT, capture_output=True).returncode:
        pytest.skip("Local data history required for the issue-time replay")
    return r.kitimat()


@pytest.mark.parametrize("stamp,expected", [
    ("12T22:55", "snow"), ("12T23:16", "snow"), ("12T23:22", "snow"), ("12T23:55", "snow"),
    ("14T04:13", "snow"), ("14T04:54", "snow"), ("14T06:18", "snow"), ("14T06:19", "snow"),
    ("14T06:54", "snow"), ("14T07:53", "snow"), ("14T15:09", "rain"), ("14T15:58", "rain"),
    ("14T15:55", "snow"),  # issue time of the stale 15:09 repeat
])
def test_1a(replay, stamp, expected):
    row = replay["checks"][stamp]
    assert row["baseline"] == "snow"
    assert row["result"] == expected
    if stamp == "14T15:55":
        assert row["observed"][8:16] == "14T15:09"


def test_depth_either_hour():
    assert r.depth_rise(7, 8)
    assert not r.depth_rise(7.1, 8)
    assert not r.depth_rise(None, 0)
    with pytest.raises(ValueError):
        r.depth_rise(None, 1)


@pytest.mark.parametrize("term,rain,snow", [
    ("Rain,Fog", True, False), ("Drizzle", True, False), ("Rain,Snow", False, False),
    ("Ice Pellets", False, True), ("Flurries", False, True), ("Freezing Fog", False, False),
])
def test_airport_classes(term, rain, snow):
    assert r.truth_classes(term) == (rain, snow)


def test_strict_win_and_inclusive_loss_limit():
    assert r.winter_gates(0, 0, 688) == (False, True)
    assert r.winter_gates(4, 3, 100) == (True, True)
    assert r.winter_gates(4, 3, 99) == (True, False)


def test_minute_provenance():
    block = {"temp": .1, "values_from": {"temp": "minute", "minute_at": "15:09"}}
    assert r.minute_air(block, "15:09") == .1
    assert r.minute_air(block, "15:08") is None
    block["values_from"]["temp"] = "hourly"
    assert r.minute_air(block, "15:09") is None


def test_missing_spans_formats_none_all_and_ranges():
    import pandas as pd

    idx = pd.date_range("2024-11-01", periods=5, freq="h", tz="UTC")
    assert r.missing_spans(idx, pd.Series([False] * 5, index=idx)) == "none"
    assert r.missing_spans(idx, pd.Series([True] * 5, index=idx)) == (
        "all (2024-11-01 00:00 to 2024-11-01 04:00)"
    )
    assert r.missing_spans(idx, pd.Series([True, True, False, True, False], index=idx)) == (
        "2024-11-01 00:00 to 2024-11-01 01:00; 2024-11-01 03:00"
    )


def test_unseen_report_pools_stations_and_enforces_both_winters():
    import pandas as pd

    def make_rows(records):
        idx = pd.date_range("2024-11-01", periods=len(records), freq="h", tz="UTC")
        df = pd.DataFrame(records, index=idx)
        return df, {m: (0, 0, 0, "none") for m in r.POOL}

    snow_row = dict(absent=False, truth="snow", WEATHER_ENG_DESC="Snow", TEMP=-1.0, tw=-1.1,
                    baseline=True, rain=False, snow=True, falling=True, switch=False,
                    valid=9, wet_missing=False)
    rain_switch_row = dict(absent=False, truth="precip", WEATHER_ENG_DESC="Rain", TEMP=0.2, tw=0.1,
                           baseline=True, rain=True, snow=False, falling=True, switch=True,
                           valid=9, wet_missing=False)
    # 2024-25: Prince Rupert switches 1 rain, Smithers switches 0 -> pooled 1 vs 0 PASS.
    # 2025-26: both stations switch 0 -> pooled 0 vs 0 FAIL (tie fails).
    data = {
        "2024-25": {
            "1066482": make_rows([snow_row, rain_switch_row]),
            "1077498": make_rows([snow_row]),
        },
        "2025-26": {
            "1066482": make_rows([snow_row]),
            "1077498": make_rows([snow_row]),
        },
    }
    md = r.unseen_report(data, fetch_log={"total_calls": 36, "total_weighted_cost": 77.66})
    assert md.startswith("FAIL\n")
    assert "| 2a | 2024-25 (pooled) | 1 rain correction vs 0 snow losses | PASS |" in md
    assert "| 2a | 2025-26 (pooled) | 0 rain corrections vs 0 snow losses | FAIL |" in md
    assert "77.66 weighted calls" in md
    assert "\u2014" not in md and "--" not in md.replace("--test unseen", "").replace("--fetch", "")

    # If 2025-26 also has a rain correction and no snow loss, pooled passes both winters.
    data["2025-26"]["1077498"] = make_rows([snow_row, rain_switch_row])
    md_pass = r.unseen_report(data)
    assert md_pass.startswith("PASS\n")


def test_airport_winter_matches_rain_switch_rule(tmp_path, monkeypatch):
    import json
    import now_snow as ns

    monkeypatch.setattr(ns, "CACHE", tmp_path)
    winter = "2024-25"
    cid = "1066482"
    # Two hours: hour 0 snow at -1 C; hour 1 rain at +0.2 C, 100% RH (baseline Snow), all 9 models wet with 0 snow.
    (tmp_path / f"{cid}_{winter}.json").write_text(json.dumps([
        {"UTC_DATE": "2024-11-01T00:00:00", "TEMP": -1.0, "RELATIVE_HUMIDITY": 100, "WEATHER_ENG_DESC": "Snow"},
        {"UTC_DATE": "2024-11-01T01:00:00", "TEMP": 0.2, "RELATIVE_HUMIDITY": 100, "WEATHER_ENG_DESC": "Rain"},
    ]))
    om_dir = tmp_path / "om" / cid
    om_dir.mkdir(parents=True)
    for m in r.POOL:
        (om_dir / f"{winter}_{m}.json").write_text(json.dumps({
            "hourly": {
                "time": ["2024-11-01T00:00", "2024-11-01T01:00"],
                "precipitation_previous_day1": [1.0, 1.0],
                "snowfall_previous_day1": [0.7, 0.0],
            }
        }))
    rows, missing = r.airport_winter(cid, winter, om_path_fn=lambda c, w, m: om_dir / f"{w}_{m}.json")
    assert int(rows.switch.sum()) == 1
    assert bool(rows.loc["2024-11-01 01:00:00+00:00", "switch"]) is True
    assert bool(rows.loc["2024-11-01 00:00:00+00:00", "switch"]) is False
    assert all(missing[m][2] == 0 for m in r.POOL)
