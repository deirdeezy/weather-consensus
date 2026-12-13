"""Offline unit tests for the pre-registered "now" Fog test at Terrace A."""
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "scripts"))
import now_fog as nf  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("network"))


@pytest.mark.parametrize("term,expected", [
    ("Rain,Fog", "precip"),
    ("Freezing Drizzle,Fog", "precip"),
    ("Rain Showers", "precip"),
    ("Rain Showers,Fog", "precip"),
    ("Moderate Rain,Fog", "precip"),
    ("Snow", "precip"),
    ("Snow,Fog", "precip"),
    ("Snow Showers", "precip"),
    ("Flurries", "precip"),
    ("Snow Grains", "precip"),
    ("Ice Pellets", "precip"),
    ("Hail", "precip"),
    ("Thunderstorms", "precip"),
    ("Thunderstorm,Rain", "precip"),
    ("Freezing Rain", "precip"),
    ("Freezing Rain,Freezing Fog", "precip"),
    ("Snow,Freezing Fog", "precip"),
    ("Drizzle", "precip"),
    ("Fog", "fog"),
    ("fog", "fog"),
    ("Freezing Fog", "fog"),
    ("Ice Fog", "fog"),
    ("Fog Patches", "fog"),
    ("Mostly Cloudy", "clear"),
    ("Clear", "clear"),
    ("Mainly Clear", "clear"),
    ("Cloudy", "clear"),
    ("Haze", "clear"),
    ("Smoke", "clear"),
    ("NA", None),
    ("na", None),
    ("", None),
    ("   ", None),
    (None, None),
    (np.nan, None),
])
def test_classify_description(term, expected):
    assert nf.classify_description(term) == expected


@pytest.mark.parametrize("term,expected", [
    ("Fog", True),
    ("Freezing Fog", True),
    ("Ice Fog", True),
    ("Fog Patches", True),
    ("Rain,Fog", True),
    ("Freezing Drizzle,Fog", True),
    ("Mostly Cloudy", False),
    ("Rain Showers", False),
    ("NA", False),
    (None, False),
])
def test_names_fog(term, expected):
    assert nf.names_fog(term) is expected


def test_detector_edges_and_missing():
    obs = pd.DataFrame({
        "RELATIVE_HUMIDITY": [97.0, 96.9, 98.0, 98.0, 98.0, 98.0, 98.0, np.nan, 98.0, 98.0, 98.0],
        "TEMP":              [2.0,  2.0,  10.1, 2.1,  2.0,  2.0,  2.0,  2.0,    np.nan, 2.0, 2.0],
        "DEW_POINT_TEMP":    [1.0,  1.0,  9.1,  1.0,  1.5,  1.5,  1.5,  1.5,    1.5,   np.nan, 1.5],
        "WIND_SPEED":        [5.0,  5.0,  5.0,  5.0,  5.0,  6.0,  0.0,  2.0,    2.0,   2.0, np.nan],
        "WEATHER_ENG_DESC":  ["Fog"] * 11,
    })
    obs["truth"] = obs["WEATHER_ENG_DESC"].map(nf.classify_description)
    rows = nf.detector(obs)
    # Index 0: RH 97, spread 1.0, wind 5 -> fires
    # Index 1: RH 96.9 -> does not fire
    # Index 2: spread 10.1 - 9.1 = 1.0 (float edge) -> fires
    # Index 3: spread 1.1 -> does not fire
    # Index 4: wind 5 -> fires
    # Index 5: wind 6 -> does not fire
    # Index 6: calm wind 0 -> fires
    # Indices 7..10: missing RH, TEMP, DEW_POINT_TEMP, WIND_SPEED -> left out
    assert rows["fires"].tolist() == [True, False, True, False, True, False, True, False, False, False, False]
    assert rows["has_inputs"].tolist() == [True, True, True, True, True, True, True, False, False, False, False]
    m = nf.metrics(rows)
    assert m["fog_n"] == 7
    assert m["tp"] == 4
    assert m["hit"] == pytest.approx(4 / 7)


def _year_frame(year, tp, fn, fp, tn):
    return pd.DataFrame({
        "truth": ["fog"] * (tp + fn) + ["clear"] * (fp + tn),
        "fires": [True] * tp + [False] * fn + [True] * fp + [False] * tn,
        "has_inputs": [True] * (tp + fn + fp + tn),
        "year": [year] * (tp + fn + fp + tn),
    })


def test_pass_rule_exact_edges_and_per_year():
    y1, y2 = nf.YEARS
    # Exactly at all boundaries: hit 50%, false alarm 10%, right when shown 50% in both years
    rows = pd.concat([
        _year_frame(y1, tp=5, fn=5, fp=5, tn=45),
        _year_frame(y2, tp=5, fn=5, fp=5, tn=45),
    ], ignore_index=True)
    v = nf.verdict(rows)
    assert v["pass"] is True
    assert v["parts"] == {"a": True, "b": True, "c": True, "d": True}

    # Part (d) fails in year 2 (hit 4/10 = 40%), even though pooled hit is 12/20 = 60%
    rows_d_hit = pd.concat([
        _year_frame(y1, tp=8, fn=2, fp=2, tn=48),
        _year_frame(y2, tp=4, fn=6, fp=2, tn=48),
    ], ignore_index=True)
    v = nf.verdict(rows_d_hit)
    assert v["pass"] is False
    assert v["parts"] == {"a": True, "b": True, "c": True, "d": False}

    # Part (d) fails in year 1 on right-when-shown (5/(5+6) = 45.5%), though pooled is 13/21 = 61.9%
    rows_d_rws = pd.concat([
        _year_frame(y1, tp=5, fn=5, fp=6, tn=94),
        _year_frame(y2, tp=8, fn=2, fp=2, tn=98),
    ], ignore_index=True)
    v = nf.verdict(rows_d_rws)
    assert v["pass"] is False
    assert v["parts"] == {"a": True, "b": True, "c": True, "d": False}

    # Part (b) fails when pooled false alarm is over 10% (11/100 = 11%)
    rows_b = pd.concat([
        _year_frame(y1, tp=6, fn=4, fp=6, tn=44),
        _year_frame(y2, tp=6, fn=4, fp=5, tn=45),
    ], ignore_index=True)
    v = nf.verdict(rows_b)
    assert v["pass"] is False
    assert v["parts"] == {"a": True, "b": False, "c": True, "d": True}

    # Part (c) fails when pooled right-when-shown is under 50% (both years fail too)
    rows_c = pd.concat([
        _year_frame(y1, tp=5, fn=5, fp=6, tn=94),
        _year_frame(y2, tp=5, fn=5, fp=6, tn=94),
    ], ignore_index=True)
    v = nf.verdict(rows_c)
    assert v["pass"] is False
    assert v["parts"] == {"a": True, "b": True, "c": False, "d": False}

    # Missing year (0 fog hours) cannot pass part (d)
    rows_empty_y2 = _year_frame(y1, tp=5, fn=5, fp=5, tn=45)
    v = nf.verdict(rows_empty_y2)
    assert v["pass"] is False
    assert v["parts"]["d"] is False


def test_offline_run_and_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(nf, "CACHE", tmp_path)
    monkeypatch.setattr(nf, "OUT", tmp_path)
    for year, (start, _) in nf.YEARS.items():
        rows = [
            {"UTC_DATE": f"{start}T00:00:00", "LOCAL_DATE": f"{start} 16:00:00", "LOCAL_HOUR": 16,
             "TEMP": 1.0, "DEW_POINT_TEMP": 0.5, "RELATIVE_HUMIDITY": 98, "WIND_SPEED": 3,
             "VISIBILITY": 0.4, "WEATHER_ENG_DESC": "Fog"},
            {"UTC_DATE": f"{start}T01:00:00", "LOCAL_DATE": f"{start} 17:00:00", "LOCAL_HOUR": 17,
             "TEMP": 1.0, "DEW_POINT_TEMP": 0.5, "RELATIVE_HUMIDITY": 98, "WIND_SPEED": 3,
             "VISIBILITY": 2.0, "WEATHER_ENG_DESC": "Freezing Fog"},
            {"UTC_DATE": f"{start}T02:00:00", "LOCAL_DATE": f"{start} 18:00:00", "LOCAL_HOUR": 18,
             "TEMP": 5.0, "DEW_POINT_TEMP": 1.0, "RELATIVE_HUMIDITY": 70, "WIND_SPEED": 10,
             "VISIBILITY": 32.2, "WEATHER_ENG_DESC": "Mostly Cloudy"},
            {"UTC_DATE": f"{start}T03:00:00", "LOCAL_DATE": f"{start} 19:00:00", "LOCAL_HOUR": 19,
             "TEMP": 2.0, "DEW_POINT_TEMP": 1.8, "RELATIVE_HUMIDITY": 99, "WIND_SPEED": 2,
             "VISIBILITY": 1.6, "WEATHER_ENG_DESC": "Rain,Fog"},
            {"UTC_DATE": f"{start}T04:00:00", "LOCAL_DATE": f"{start} 20:00:00", "LOCAL_HOUR": 20,
             "TEMP": 2.0, "DEW_POINT_TEMP": None, "RELATIVE_HUMIDITY": 99, "WIND_SPEED": 2,
             "VISIBILITY": 0.8, "WEATHER_ENG_DESC": "Fog"},
            {"UTC_DATE": f"{start}T05:00:00", "LOCAL_DATE": f"{start} 21:00:00", "LOCAL_HOUR": 21,
             "TEMP": 2.0, "DEW_POINT_TEMP": 1.5, "RELATIVE_HUMIDITY": 95, "WIND_SPEED": 4,
             "VISIBILITY": 32.2, "WEATHER_ENG_DESC": "NA"},
        ]
        (tmp_path / f"{nf.CLIMATE_ID}_{year}.json").write_text(json.dumps(rows))

    nf.run()
    report = (tmp_path / "results.md").read_text()
    assert "\u2014" not in report
    assert "--" not in report.replace("|---", "").replace("---:|", "")
    assert "PASS" in report
    assert "cannot be used to pick a rule" in report
    assert "local hour 7 to 18" in report
    assert "2/8 (25.00%)" in report  # 2 Rain,Fog out of 8 fog-naming hours (including missing-dew-point Fog)
    assert "1/4 (25.00%)" in report
    csv_df = pd.read_csv(tmp_path / "per_hour.csv")
    assert len(csv_df) == 17520


def test_fetch_caches_without_openmeteo(tmp_path, monkeypatch):
    monkeypatch.setattr(nf, "CACHE", tmp_path)
    calls = []

    def fake_pages(collection, **params):
        assert collection == "climate-hourly"
        assert params["CLIMATE_IDENTIFIER"] == nf.CLIMATE_ID
        assert params["properties"] == ",".join(nf.PROPERTIES)
        calls.append(params["datetime"])
        start = params["datetime"].split("T")[0]
        day = nf.dt.date.fromisoformat(start) + nf.sp.DAY
        yield {
            "UTC_DATE": f"{day}T00:00:00",
            "LOCAL_DATE": f"{day} 00:00:00",
            "LOCAL_HOUR": 0,
            "TEMP": 1.0,
            "DEW_POINT_TEMP": 0.5,
            "RELATIVE_HUMIDITY": 98,
            "WIND_SPEED": 2,
            "VISIBILITY": 0.8,
            "WEATHER_ENG_DESC": "Fog",
        }

    monkeypatch.setattr(nf.ns, "pages", fake_pages)
    nf.fetch()
    assert len(calls) == 2
    calls.clear()
    nf.fetch()
    assert not calls
