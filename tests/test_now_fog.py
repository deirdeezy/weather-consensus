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


def test_wind_limit_parameter_and_fog1_defaults():
    # Fog1 defaults stay unchanged
    assert nf.WIND_MAX_KMH == 5.0
    assert list(nf.YEARS) == ["2024-25", "2025-26"]
    assert nf.YEARS["2024-25"] == (nf.dt.date(2024, 12, 1), nf.dt.date(2025, 11, 30))
    assert nf.YEARS["2025-26"] == (nf.dt.date(2025, 12, 1), nf.dt.date(2026, 11, 30))
    assert nf.TESTS["fog1"]["wind_max_kmh"] == 5.0
    assert nf.TESTS["fog1"]["years"] == nf.YEARS

    # Wind limit parameter: 10.0 fires, 10.1 does not
    obs = pd.DataFrame({
        "RELATIVE_HUMIDITY": [97.0, 97.0, 97.0, 97.0],
        "TEMP":              [2.0,  2.0,  2.0,  2.0],
        "DEW_POINT_TEMP":    [1.0,  1.0,  1.0,  1.0],
        "WIND_SPEED":        [5.0,  5.1, 10.0, 10.1],
        "WEATHER_ENG_DESC":  ["Fog"] * 4,
    })
    obs["truth"] = obs["WEATHER_ENG_DESC"].map(nf.classify_description)

    # Default detector uses wind=5.0
    d1 = nf.detector(obs)
    assert d1["fires"].tolist() == [True, False, False, False]

    # Detector with wind=10.0 fires at 10.0, not at 10.1
    d2 = nf.detector(obs, wind=10.0)
    assert d2["fires"].tolist() == [True, True, True, False]
    assert nf.fires(obs, wind=10.0).tolist() == [True, True, True, False]


def test_fog2_year_windows_and_config():
    cfg = nf.TESTS["fog2"]
    assert cfg["wind_max_kmh"] == 10.0
    assert list(cfg["years"]) == ["2022-23", "2023-24"]
    assert cfg["years"]["2022-23"] == (nf.dt.date(2022, 12, 1), nf.dt.date(2023, 11, 30))
    assert cfg["years"]["2023-24"] == (nf.dt.date(2023, 12, 1), nf.dt.date(2024, 11, 30))
    assert cfg["already_seen_years"] == nf.YEARS
    assert nf.OUT.name == "now_fog"
    assert nf.OUT_FOG2.name == "now_fog2"


def test_fog2_offline_run_and_fetch(tmp_path, monkeypatch):
    cache_dir = tmp_path / "cache"
    out_dir = tmp_path / "now_fog2"
    cache_dir.mkdir()
    monkeypatch.setattr(nf, "CACHE", cache_dir)
    monkeypatch.setattr(nf, "OUT_FOG2", out_dir)

    # Test fetch --test fog2 only requests 2022-23 and 2023-24
    calls = []

    def fake_pages(collection, **params):
        assert collection == "climate-hourly"
        assert params["CLIMATE_IDENTIFIER"] == nf.CLIMATE_ID
        calls.append(params["datetime"])
        start = params["datetime"].split("T")[0]
        day = nf.dt.date.fromisoformat(start) + nf.sp.DAY
        yield {
            "UTC_DATE": f"{day}T00:00:00",
            "LOCAL_DATE": f"{day} 16:00:00",
            "LOCAL_HOUR": 16,
            "TEMP": 1.0,
            "DEW_POINT_TEMP": 0.5,
            "RELATIVE_HUMIDITY": 98,
            "WIND_SPEED": 10.0,
            "VISIBILITY": 0.5,
            "WEATHER_ENG_DESC": "Fog",
        }

    monkeypatch.setattr(nf.ns, "pages", fake_pages)
    nf.fetch(test="fog2")
    assert len(calls) == 2
    assert (cache_dir / f"{nf.CLIMATE_ID}_2022-23.json").exists()
    assert (cache_dir / f"{nf.CLIMATE_ID}_2023-24.json").exists()
    assert not (cache_dir / f"{nf.CLIMATE_ID}_2024-25.json").exists()

    # Overwrite with richer synthetic data for both unseen (2022-24) and already-seen (2024-26) years
    for year, (start, _) in {**nf.FOG2_YEARS, **nf.YEARS}.items():
        rows = [
            {"UTC_DATE": f"{start}T00:00:00", "LOCAL_DATE": f"{start} 16:00:00", "LOCAL_HOUR": 16,
             "TEMP": 1.0, "DEW_POINT_TEMP": 0.5, "RELATIVE_HUMIDITY": 98, "WIND_SPEED": 10.0,
             "VISIBILITY": 0.4, "WEATHER_ENG_DESC": "Fog"},
            {"UTC_DATE": f"{start}T01:00:00", "LOCAL_DATE": f"{start} 17:00:00", "LOCAL_HOUR": 17,
             "TEMP": 1.0, "DEW_POINT_TEMP": 0.5, "RELATIVE_HUMIDITY": 98, "WIND_SPEED": 10.1,
             "VISIBILITY": 2.0, "WEATHER_ENG_DESC": "Fog"},
            {"UTC_DATE": f"{start}T02:00:00", "LOCAL_DATE": f"{start} 18:00:00", "LOCAL_HOUR": 18,
             "TEMP": 5.0, "DEW_POINT_TEMP": 1.0, "RELATIVE_HUMIDITY": 70, "WIND_SPEED": 12.0,
             "VISIBILITY": 32.2, "WEATHER_ENG_DESC": "Mostly Cloudy"},
        ]
        (cache_dir / f"{nf.CLIMATE_ID}_{year}.json").write_text(json.dumps(rows))

    res = nf.run(test="fog2")
    assert res["pass"] is True
    assert res["pooled"]["tp"] == 2
    assert res["pooled"]["fn"] == 2
    assert res["pooled"]["hit"] == pytest.approx(0.5)

    report = (out_dir / "results.md").read_text()
    assert "\u2014" not in report
    assert "--" not in report.replace("|---", "").replace("---:|", "")
    assert "Dec 2022 to Nov 2023" in report
    assert "Dec 2023 to Nov 2024" in report
    assert "<= 10 km/h (6 mph) (primary)" in report
    assert "cannot be used to pick a rule" in report
    assert "Already-seen years: Dec 2024 to Nov 2026" in report
    assert "cannot decide anything" in report
    assert "Dec 2024 to Nov 2025" in report
    assert "Dec 2025 to Nov 2026" in report

    csv_df = pd.read_csv(out_dir / "per_hour.csv")
    # 2022-23 has 365 days (8760 h) + 2023-24 has 366 days including Feb 29, 2024 (8784 h) = 17544 h
    assert len(csv_df) == 17544


@pytest.mark.parametrize("term,expected", [
    ("Rain,Fog", "wet_fog"),
    ("Rain", "wet_clear"),
    ("Snow,Fog", "wet_fog"),
    ("Snow,Freezing Fog", "wet_fog"),
    ("Drizzle,Fog", "wet_fog"),
    ("Freezing Drizzle,Fog", "wet_fog"),
    ("Rain Showers,Fog", "wet_fog"),
    ("Moderate Rain", "wet_clear"),
    ("Drizzle", "wet_clear"),
    ("Snow", "wet_clear"),
    ("Flurries", "wet_clear"),
    ("Freezing Rain", "wet_clear"),
    ("Fog", None),
    ("Freezing Fog", None),
    ("Fog Patches", None),
    ("Mostly Cloudy", None),
    ("Clear", None),
    ("NA", None),
    ("", None),
    (None, None),
    (np.nan, None),
])
def test_classify_wet(term, expected):
    assert nf.classify_wet(term) == expected


def test_fogwet_year_windows_and_config():
    cfg = nf.TESTS["fogwet"]
    assert cfg["wind_max_kmh"] == 10.0
    assert cfg["detector_name"] == "D2"
    assert list(cfg["years"]) == ["2022-23", "2023-24", "2024-25", "2025-26"]
    assert cfg["years"]["2022-23"] == (nf.dt.date(2022, 12, 1), nf.dt.date(2023, 11, 30))
    assert cfg["years"]["2023-24"] == (nf.dt.date(2023, 12, 1), nf.dt.date(2024, 11, 30))
    assert cfg["years"]["2024-25"] == (nf.dt.date(2024, 12, 1), nf.dt.date(2025, 11, 30))
    assert cfg["years"]["2025-26"] == (nf.dt.date(2025, 12, 1), nf.dt.date(2026, 11, 30))
    assert nf.OUT_FOGWET.name == "now_fog_wet"


def _wet_year_frame(year, tp, fn, fp, tn):
    return pd.DataFrame({
        "wet_truth": ["wet_fog"] * (tp + fn) + ["wet_clear"] * (fp + tn),
        "fires": [True] * tp + [False] * fn + [True] * fp + [False] * tn,
        "has_inputs": [True] * (tp + fn + fp + tn),
        "year": [year] * (tp + fn + fp + tn),
    })


def test_fogwet_pass_rule_edges_and_base_rate_guard():
    years = list(nf.FOGWET_YEARS)
    # Passing case: per year wet_fog=50, wet_clear=50 -> base_rate=50%,
    # tp=20, fn=30 (hit 40% >= 30%), fp=5, tn=45 (fa 10% <= 25%),
    # right_when_shown=20/25=80% (>= 70% pooled, >= 60% each year), lift=+30pp (>= 10pp)
    rows = pd.concat([_wet_year_frame(y, tp=20, fn=30, fp=5, tn=45) for y in years], ignore_index=True)
    v = nf.wet_verdict(rows)
    assert v["pass"] is True
    assert v["parts"] == {"a": True, "b": True, "c": True, "d": True}
    assert v["pooled"]["base_rate"] == pytest.approx(0.50)
    assert v["pooled"]["lift"] == pytest.approx(0.30)

    # Exact boundary for (a) pooled 70%, (b) fa 25%, (c) hit 30%, (d) lift 10pp:
    # base_rate=60% (60 wet_fog, 40 wet_clear), tp=21, fn=39 (hit=35%), fp=9, tn=31 (fa=22.5%),
    # right_when_shown=21/30=70.0%, lift=70% - 60% = 10.0pp
    rows_edge = pd.concat([_wet_year_frame(y, tp=21, fn=39, fp=9, tn=31) for y in years], ignore_index=True)
    v_edge = nf.wet_verdict(rows_edge)
    assert v_edge["pass"] is True
    assert v_edge["parts"] == {"a": True, "b": True, "c": True, "d": True}

    # Fails (d) base-rate guard even when (a), (b), (c) pass:
    # base_rate=65% (65 wet_fog, 35 wet_clear), tp=21, fn=44 (hit=32.3%), fp=8, tn=27 (fa=22.9%),
    # right_when_shown=21/29=72.4% (>=70%), lift=7.4pp (<10pp) -> fails (d)
    rows_d = pd.concat([_wet_year_frame(y, tp=21, fn=44, fp=8, tn=27) for y in years], ignore_index=True)
    v_d = nf.wet_verdict(rows_d)
    assert v_d["pass"] is False
    assert v_d["parts"] == {"a": True, "b": True, "c": True, "d": False}

    # Fails (d) in one year only
    rows_d_one = pd.concat([
        _wet_year_frame(years[0], tp=21, fn=44, fp=8, tn=27),
        _wet_year_frame(years[1], tp=20, fn=30, fp=5, tn=45),
        _wet_year_frame(years[2], tp=20, fn=30, fp=5, tn=45),
        _wet_year_frame(years[3], tp=20, fn=30, fp=5, tn=45),
    ], ignore_index=True)
    v_d_one = nf.wet_verdict(rows_d_one)
    assert v_d_one["pass"] is False
    assert v_d_one["parts"] == {"a": True, "b": True, "c": True, "d": False}

    # Fails (a) in one year (< 60% right when shown) while pooled >= 70%
    rows_a_one = pd.concat([
        _wet_year_frame(years[0], tp=11, fn=39, fp=9, tn=41),  # right 55%, base 50%
        _wet_year_frame(years[1], tp=25, fn=25, fp=2, tn=48),  # right 92.6%
        _wet_year_frame(years[2], tp=25, fn=25, fp=2, tn=48),
        _wet_year_frame(years[3], tp=25, fn=25, fp=2, tn=48),
    ], ignore_index=True)
    v_a_one = nf.wet_verdict(rows_a_one)
    assert v_a_one["pass"] is False
    assert v_a_one["parts"]["a"] is False

    # Fails (b) false alarm > 25%
    rows_b = pd.concat([_wet_year_frame(y, tp=40, fn=10, fp=13, tn=37) for y in years], ignore_index=True)
    v_b = nf.wet_verdict(rows_b)
    assert v_b["pass"] is False
    assert v_b["parts"] == {"a": True, "b": False, "c": True, "d": True}

    # Fails (c) hit < 30%
    rows_c = pd.concat([_wet_year_frame(y, tp=14, fn=36, fp=2, tn=48) for y in years], ignore_index=True)
    v_c = nf.wet_verdict(rows_c)
    assert v_c["pass"] is False
    assert v_c["parts"] == {"a": True, "b": True, "c": False, "d": True}


def test_fogwet_offline_run_and_outputs(tmp_path, monkeypatch):
    cache_dir = tmp_path / "cache"
    out_dir = tmp_path / "now_fog_wet"
    cache_dir.mkdir()
    monkeypatch.setattr(nf, "CACHE", cache_dir)
    monkeypatch.setattr(nf, "OUT_FOGWET", out_dir)

    for year, (start, _) in nf.FOGWET_YEARS.items():
        rows = [
            # Wet fog, D2 fires, vis < 1 km, RH 99
            {"UTC_DATE": f"{start}T00:00:00", "LOCAL_DATE": f"{start} 16:00:00", "LOCAL_HOUR": 16,
             "TEMP": 1.0, "DEW_POINT_TEMP": 0.5, "RELATIVE_HUMIDITY": 99, "WIND_SPEED": 8.0,
             "VISIBILITY": 0.4, "WEATHER_ENG_DESC": "Rain,Fog"},
            # Wet fog, D2 fires, vis >= 1 km, RH 97
            {"UTC_DATE": f"{start}T01:00:00", "LOCAL_DATE": f"{start} 17:00:00", "LOCAL_HOUR": 17,
             "TEMP": 0.0, "DEW_POINT_TEMP": -0.5, "RELATIVE_HUMIDITY": 97, "WIND_SPEED": 10.0,
             "VISIBILITY": 2.4, "WEATHER_ENG_DESC": "Snow,Fog"},
            # Wet fog, D2 does not fire (wind 12)
            {"UTC_DATE": f"{start}T02:00:00", "LOCAL_DATE": f"{start} 18:00:00", "LOCAL_HOUR": 18,
             "TEMP": 2.0, "DEW_POINT_TEMP": 1.5, "RELATIVE_HUMIDITY": 98, "WIND_SPEED": 12.0,
             "VISIBILITY": 1.6, "WEATHER_ENG_DESC": "Drizzle,Fog"},
            # Wet clear, D2 does not fire
            {"UTC_DATE": f"{start}T03:00:00", "LOCAL_DATE": f"{start} 19:00:00", "LOCAL_HOUR": 19,
             "TEMP": 4.0, "DEW_POINT_TEMP": 1.0, "RELATIVE_HUMIDITY": 80, "WIND_SPEED": 15.0,
             "VISIBILITY": 16.0, "WEATHER_ENG_DESC": "Rain"},
            # Wet clear, D2 does not fire
            {"UTC_DATE": f"{start}T04:00:00", "LOCAL_DATE": f"{start} 20:00:00", "LOCAL_HOUR": 20,
             "TEMP": -1.0, "DEW_POINT_TEMP": -3.0, "RELATIVE_HUMIDITY": 85, "WIND_SPEED": 14.0,
             "VISIBILITY": 16.0, "WEATHER_ENG_DESC": "Snow"},
            # Wet clear, D2 does not fire
            {"UTC_DATE": f"{start}T05:00:00", "LOCAL_DATE": f"{start} 21:00:00", "LOCAL_HOUR": 21,
             "TEMP": 3.0, "DEW_POINT_TEMP": 1.0, "RELATIVE_HUMIDITY": 86, "WIND_SPEED": 6.0,
             "VISIBILITY": 12.0, "WEATHER_ENG_DESC": "Drizzle"},
            # Non-precip Fog alone: NOT scored here
            {"UTC_DATE": f"{start}T06:00:00", "LOCAL_DATE": f"{start} 22:00:00", "LOCAL_HOUR": 22,
             "TEMP": 1.0, "DEW_POINT_TEMP": 0.8, "RELATIVE_HUMIDITY": 99, "WIND_SPEED": 2.0,
             "VISIBILITY": 0.2, "WEATHER_ENG_DESC": "Fog"},
            # Precip with missing D2 input: left out and counted
            {"UTC_DATE": f"{start}T07:00:00", "LOCAL_DATE": f"{start} 23:00:00", "LOCAL_HOUR": 23,
             "TEMP": 1.0, "DEW_POINT_TEMP": None, "RELATIVE_HUMIDITY": 99, "WIND_SPEED": 2.0,
             "VISIBILITY": 0.8, "WEATHER_ENG_DESC": "Rain,Fog"},
        ]
        (cache_dir / f"{nf.CLIMATE_ID}_{year}.json").write_text(json.dumps(rows))

    res = nf.run(test="fogwet")
    assert res["pass"] is True
    assert res["pooled"]["fog_n"] == 12
    assert res["pooled"]["clear_n"] == 12
    assert res["pooled"]["tp"] == 8
    assert res["pooled"]["fp"] == 0
    assert res["pooled"]["base_rate"] == pytest.approx(0.5)

    report = (out_dir / "results.md").read_text()
    assert "\u2014" not in report
    assert "--" not in report.replace("|---", "").replace("---:|", "")
    assert "report only, cannot pick a rule" in report
    assert "Dec 2022 to Nov 2023" in report
    assert "Dec 2025 to Nov 2026" in report
    assert "RH 99%" in report
    assert "Under 1 km (0.6 mi)" in report

    csv_df = pd.read_csv(out_dir / "per_hour.csv")
    # 365 + 366 + 365 + 365 = 1461 days = 35064 hours
    assert len(csv_df) == 35064
