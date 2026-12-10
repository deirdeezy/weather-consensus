"""Tests for forecast-wind wave lookup table backtest (buoy C46181)."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/scripts"))

import wave_backtest as wb  # noqa: E402
import wave_forecast_table as wft  # noqa: E402


def test_split_rows_by_buoy_time_boundary():
    rows = [
        {"time": "2024-01-18T23:59:00Z", "id": "before"},
        {"time": "2024-01-19T00:00:00Z", "id": "train_start"},
        {"time": "2024-12-31T23:39:00Z", "id": "train_end"},
        {"time": "2025-01-01T00:00:00Z", "id": "test_start"},
        {"time": "2025-01-01T00:05:00Z", "id": "test_after"},
    ]
    train, test = wft.split_rows(rows)
    assert [r["id"] for r in train] == ["train_start", "train_end"]
    assert [r["id"] for r in test] == ["test_start", "test_after"]


def test_fit_wind_line_and_zero_floor():
    a, b = wft.fit_wind_line([(2.0, 3.0), (4.0, 5.0), (6.0, 7.0)])
    assert a == pytest.approx(1.0, abs=1e-9)
    assert b == pytest.approx(1.0, abs=1e-9)

    assert wft.apply_wind_line(4.0, a, b) == pytest.approx(5.0, abs=1e-9)
    # Negative corrected wind must floor at 0.
    assert wft.apply_wind_line(1.0, -5.0, 2.0) == 0.0
    assert wft.apply_wind_line(0.0, -0.5, 1.2) == 0.0


def test_f_b1fix_keys_on_forecast_wind_and_direction_not_buoy_wind():
    # Three distinct 20-row groups where forecast wind and buoy wind disagree:
    # Group A: forecast (inflow, 10 m/s), buoy (outflow, 3 m/s) -> VWH 1.4
    # Group B: forecast (outflow, 3 m/s), buoy (inflow, 10 m/s) -> VWH 0.2
    # Group C: forecast (outflow, 10 m/s), buoy (inflow, 10 m/s) -> VWH 0.7
    train = (
        [
            {
                "vwh": 1.4,
                "obs_u10": 3.2,
                "obs_wdir": 10.0,
                "obs_sector": "outflow",
                "fcst_u10": 10.2,
                "fcst_wdir": 200.0,
                "fcst_sector": "inflow",
            }
            for _ in range(20)
        ]
        + [
            {
                "vwh": 0.2,
                "obs_u10": 10.2,
                "obs_wdir": 200.0,
                "obs_sector": "inflow",
                "fcst_u10": 3.2,
                "fcst_wdir": 10.0,
                "fcst_sector": "outflow",
            }
            for _ in range(20)
        ]
        + [
            {
                "vwh": 0.7,
                "obs_u10": 10.2,
                "obs_wdir": 200.0,
                "obs_sector": "inflow",
                "fcst_u10": 10.2,
                "fcst_wdir": 10.0,
                "fcst_sector": "outflow",
            }
            for _ in range(20)
        ]
    )

    predict_f_b1fix = wft.fit_forecast_lookup(train, stat="median")

    # Query where forecast speed/sector matches Group A and buoy speed/sector matches Group B.
    row_speed_and_dir = {
        "obs_u10": 3.5,
        "obs_wdir": 20.0,
        "obs_sector": "outflow",
        "fcst_u10": 10.5,
        "fcst_wdir": 210.0,
        "fcst_sector": "inflow",
    }
    assert predict_f_b1fix(row_speed_and_dir) == pytest.approx(1.4)

    # Query where forecast speed matches Group A & C, forecast direction matches Group C (outflow),
    # while buoy direction is inflow. Must return Group C (0.7), not Group A (1.4).
    row_dir_only = {
        "obs_u10": 10.5,
        "obs_wdir": 210.0,
        "obs_sector": "inflow",
        "fcst_u10": 10.5,
        "fcst_wdir": 20.0,
        "fcst_sector": "outflow",
    }
    assert predict_f_b1fix(row_dir_only) == pytest.approx(0.7)


def test_main_writes_expected_json_on_synthetic_csvs(tmp_path, capsys):
    buoy_lines = [
        "STN_ID,time,Q_FLAG,latitude,longitude,VCAR,VWH,VTPK,WDIR,WSPD,GSPD,WDIR2,WSPD2",
        ",UTC,,degrees_north,degrees_east,m,m,s,degrees_true,m s-1,m s-1,degrees_true,m s-1",
    ]
    # W1 train rows (2019): 20 rows so B1fix has a populated bin and B0 is defined.
    for i in range(20):
        wdir = 200 if i < 12 else (10 if i < 16 else 100)
        wspd = 9.0 if i < 12 else 5.0
        vwh = 0.7 if i < 12 else 0.3
        buoy_lines.append(
            f"C46181,2019-06-01T{i:02d}:00:00Z,1,53.83,-128.83,{vwh},{vwh},3.0,{wdir},{wspd},11.0,NaN,NaN"
        )
    # Row before 2024-01-19 must be excluded from 2024 TRAIN.
    buoy_lines.append(
        "C46181,2024-01-18T23:39:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,7.0,9.0,NaN,NaN"
    )
    # 2024 TRAIN rows (including 2024-12-31T23:39Z boundary).
    buoy_lines.extend(
        [
            "C46181,2024-02-01T11:39:00Z,1,53.83,-128.83,0.8,0.8,3.4,200,10.0,12.0,NaN,NaN",
            "C46181,2024-02-01T13:05:00Z,1,53.83,-128.83,0.3,0.3,2.3,15,4.0,5.5,NaN,NaN",
            "C46181,2024-12-31T23:39:00Z,1,53.83,-128.83,0.6,0.6,3.0,205,8.0,10.0,NaN,NaN",
        ]
    )
    # 2025 TEST rows (including 2025-01-01T00:05Z boundary, u10 >= 8 and VWH >= 0.5).
    buoy_lines.extend(
        [
            "C46181,2025-01-01T00:05:00Z,1,53.83,-128.83,0.9,0.9,3.5,200,10.0,12.0,NaN,NaN",
            "C46181,2025-01-01T01:05:00Z,1,53.83,-128.83,0.3,0.3,2.2,20,4.0,5.0,NaN,NaN",
        ]
    )

    hrdps_lines = [
        "time,wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,wind_speed_10m_previous_day2,wind_direction_10m_previous_day2",
        "2024-01-19T00:00,7.0,200,7.0,200",
        "2024-02-01T12:00,8.5,205,,",
        "2024-02-01T13:00,3.5,10,,",
        "2025-01-01T00:00,7.0,200,,",
        "2025-01-01T01:00,3.2,25,,",
    ]
    rdps_lines = [
        "time,wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,wind_speed_10m_previous_day2,wind_direction_10m_previous_day2",
        "2024-01-19T00:00,6.5,200,6.0,200",
        "2024-02-01T12:00,7.5,210,7.0,205",
        "2024-02-01T13:00,,,3.0,15",
        "2025-01-01T00:00,6.5,205,6.0,210",
        "2025-01-01T01:00,3.0,20,2.8,25",
    ]

    buoy_path = tmp_path / "c46181.csv"
    hrdps_path = tmp_path / "hrdps.csv"
    rdps_path = tmp_path / "rdps.csv"
    out_path = tmp_path / "wave_forecast_table.json"

    buoy_path.write_text("\n".join(buoy_lines) + "\n", encoding="utf-8")
    hrdps_path.write_text("\n".join(hrdps_lines) + "\n", encoding="utf-8")
    rdps_path.write_text("\n".join(rdps_lines) + "\n", encoding="utf-8")

    wft.main(
        [
            "--buoy",
            str(buoy_path),
            "--hrdps",
            str(hrdps_path),
            "--rdps",
            str(rdps_path),
            "--out",
            str(out_path),
        ]
    )
    assert out_path.exists()
    printed = capsys.readouterr().out
    for label in ("hrdps_day1", "rdps_day1", "rdps_day2", "blend_day1"):
        assert label in printed
    for method in ("F-B1fix", "F-B1mean", "WC-B1fix", "F-jonswap", "W2-B1fix", "measured", "B0"):
        assert method in printed
    assert "WC-B1fix wind line:" in printed
    assert "F-jonswap fetch (km):" in printed

    report = json.loads(out_path.read_text(encoding="utf-8"))
    assert report["w1_train_n"] == 20
    assert report["train_buoy_n"] == 3
    assert report["test_buoy_n"] == 2

    expected_inputs = {"hrdps_day1", "rdps_day1", "rdps_day2", "blend_day1"}
    expected_methods = {"F-B1fix", "F-B1mean", "WC-B1fix", "F-jonswap", "W2-B1fix", "measured", "B0"}
    assert set(report["results"].keys()) == expected_inputs

    for input_key in expected_inputs:
        entry = report["results"][input_key]
        assert entry["train_n"] >= 2
        assert entry["test_n"] == 2
        assert set(entry["wind_line"].keys()) == {"a", "b"}
        assert set(entry["f_jonswap_fetch_km"].keys()) == {"inflow", "outflow", "cross"}
        assert set(entry["slices"].keys()) == {"all", "u10_ge_8", "vwh_ge_05"}
        for slice_key in ("all", "u10_ge_8", "vwh_ge_05"):
            methods = entry["slices"][slice_key]
            assert set(methods.keys()) == expected_methods
            for m in methods.values():
                assert set(m.keys()) == {"n", "mae", "bias", "rmse", "within_02"}
                assert m["mae"] is not None

    # Exact matched train/test counts on synthetic data:
    # 2024-12-31T23:39Z matches 2025-01-01T00:00 forecast hour (21 min away) and stays in TRAIN.
    # hrdps_day1: 3 train (Feb 1 11:39->12:00, Feb 1 13:05->13:00, Dec 31 23:39->Jan 1 00:00), 2 test.
    assert report["results"]["hrdps_day1"]["train_n"] == 3
    assert report["results"]["hrdps_day1"]["test_n"] == 2
    # rdps_day1: missing 2024-02-01T13:00 day1 -> 2 train, 2 test.
    assert report["results"]["rdps_day1"]["train_n"] == 2
    assert report["results"]["rdps_day1"]["test_n"] == 2
    # rdps_day2: has all three 2024 matched hours -> 3 train, 2 test.
    assert report["results"]["rdps_day2"]["train_n"] == 3
    assert report["results"]["rdps_day2"]["test_n"] == 2
    # blend_day1: both exist on Feb 1 12:00 and Jan 1 00:00 -> 2 train, 2 test.
    assert report["results"]["blend_day1"]["train_n"] == 2
    assert report["results"]["blend_day1"]["test_n"] == 2

    # Check u10_ge_8 and vwh_ge_05 slices on test (10 m/s -> ~10.72 >= 8, vwh 0.9 >= 0.5; 4 m/s -> ~4.23 < 8, vwh 0.3 < 0.5).
    assert report["results"]["hrdps_day1"]["slices"]["u10_ge_8"]["F-B1fix"]["n"] == 1
    assert report["results"]["hrdps_day1"]["slices"]["vwh_ge_05"]["F-B1fix"]["n"] == 1

    # Hand-check WC-B1fix line on rdps_day1 train (2 points: fcst=7.5 -> obs=to_10m(10,5), fcst=6.5 -> obs=to_10m(8,5)).
    y1 = wb.to_10m(10.0, 5.0)
    y2 = wb.to_10m(8.0, 5.0)
    expected_b = (y1 - y2) / (7.5 - 6.5)
    expected_a = y2 - expected_b * 6.5
    assert report["results"]["rdps_day1"]["wind_line"]["b"] == pytest.approx(expected_b, abs=1e-9)
    assert report["results"]["rdps_day1"]["wind_line"]["a"] == pytest.approx(expected_a, abs=1e-9)
