"""Offline checks for rule H, registered 14 December 2026."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend/scripts"))
import now_rain_hedge as h  # noqa: E402

RAIN = (.2, 0, 61)
SNOW = (.2, .01, 71)
DRY = (.19, 0, None)


def hedge(**changes):
    args = dict(falling=True, baseline="snow", air=0., issued=8400, observed=7200,
                depth_delta=.99, models=[RAIN, RAIN, SNOW, DRY, DRY])
    return h.rain_or_snow(**(args | changes))


@pytest.mark.parametrize("changes", [
    dict(falling=False), dict(falling=None), dict(baseline="rain"), dict(baseline="mixed"),
    dict(air=-.1), dict(air=None), dict(air=float("nan")),
    dict(observed=7199), dict(observed=8401), dict(observed=None), dict(issued=None),
    dict(depth_delta=1.), dict(depth_delta=2.),
])
def test_station_and_live_gates(changes):
    assert hedge()  # exactly freezing, exactly 20 minutes
    assert not hedge(**changes)


@pytest.mark.parametrize("missing", [None, float("nan"), float("inf"), -1])
def test_omit_incomplete_model(missing):
    for model in [(.2, missing, 61), (missing, 0, 61)]:
        assert not hedge(models=[RAIN] * 4 + [model])
        assert hedge(models=[RAIN, RAIN, SNOW, DRY, DRY, model])
        assert hedge(models=[RAIN, RAIN, SNOW, DRY, DRY, model], airport=True)


def test_both_majorities_strict():
    assert not hedge(models=[RAIN] * 3 + [DRY] * 3)
    assert not hedge(models=[RAIN, RAIN, SNOW, SNOW, DRY])
    assert hedge(models=[RAIN] * 3 + [SNOW] * 2 + [DRY] * 4)


@pytest.mark.parametrize("code", [56, 57, 66, 67])
def test_only_live_wet_freezing_code_vetoes(code):
    models = [RAIN] * 5
    assert not hedge(models=models + [(.2, 0, code)])
    assert not hedge(models=models + [(.2, None, code)])
    assert hedge(models=models + [(.19, 0, code)])
    assert hedge(models=models + [(.2, 0, code)], airport=True, depth_delta=1, observed=None)


def test_airport_air_gate_and_missing_live_depth():
    assert hedge(airport=True, issued=None, observed=None)
    assert not hedge(airport=True, air=-.1)
    assert hedge(depth_delta=None)


def test_pooled_limits_inclusive():
    assert h.winter_gates(20, 40, 20, 200) == (True, True, True)
    assert h.winter_gates(19, 39, 20, 199) == (False, False, False)
    assert h.winter_gates(0, 0, 0, 0) == (False, False, False)


def test_mixed_descriptions_count_toward_rain_only(tmp_path, monkeypatch):
    import json

    cid, winter = "1100031", "2024-25"
    monkeypatch.setattr(h, "CACHE", tmp_path)
    monkeypatch.setattr(h.r.ns, "CACHE", tmp_path)
    monkeypatch.setitem(h.WINTERS, winter, (h.WINTERS[winter][0],) * 2)
    (tmp_path / "stations.json").write_text(json.dumps({cid: {"CLIMATE_IDENTIFIER": cid}}))
    times = [f"2024-11-01T{i:02}:00" for i in range(24)]
    terms = ["Rain,Snow", "Freezing Drizzle,Snow", "Snow", "Ice Pellets", "Clear", "NA"]
    (tmp_path / f"{cid}_{winter}.json").write_text(json.dumps([
        dict(UTC_DATE=t, TEMP=0., RELATIVE_HUMIDITY=100, WEATHER_ENG_DESC=desc)
        for t, desc in zip(times, terms)]))
    folder = tmp_path / "om" / cid
    folder.mkdir(parents=True)
    for m in h.POOL:
        hourly = dict(time=times, precipitation_previous_day1=[.2] * 24, snowfall_previous_day1=[0] * 24)
        (folder / f"{winter}_{m}.json").write_text(json.dumps({"hourly": hourly}))
    rows, gaps = h.airport_winter(cid, winter)
    assert not gaps
    assert h.score(rows) == (2, 4, 2, 2)


def test_hd_and_overnight_replay():
    import subprocess

    if subprocess.run(["git", "cat-file", "-e", h.r.DATA], cwd=h.r.ROOT, capture_output=True).returncode:
        pytest.skip("Local data history required for Kitimat")
    results = {row[0]: row[-1] for row in h.kitimat()}
    assert all(results[t] == h.HEDGE for t in h.DEC14)
    assert all(results[t] in ("Snow", h.HEDGE) for t in h.DEC12)
    assert all(results[t] == "Snow" for t in h.OVERNIGHT)
