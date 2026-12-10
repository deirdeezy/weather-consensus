"""Tests for wave lookup fixes and forecast-wind wave backtest (buoy C46181)."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/scripts"))

import wave_backtest as wb  # noqa: E402
import wave_forecast_backtest as wfb  # noqa: E402


def test_fit_lookup_fallback_and_mean_vs_median():
    # Bin 10: 20 inflow rows (skewed: 19 at 1.0, 1 at 5.0 -> median 1.0, mean 1.2)
    #         + 5 outflow rows (at 0.5) -> all-sector bin 10 has 25 rows
    #           (5x 0.5, 19x 1.0, 1x 5.0 -> median 1.0, mean 26.5/25 = 1.06)
    # Bin 6:  12 inflow rows (0.4) + 10 outflow rows (0.6) -> all-sector bin 6 has 22 rows
    #           (median 0.4, mean (4.8 + 6.0) / 22 = 10.8 / 22)
    # Bin 2:  3 cross rows (0.1) -> under 20 overall
    train = (
        [{"sector": "inflow", "u10": 10.2, "vwh": 1.0} for _ in range(19)]
        + [{"sector": "inflow", "u10": 10.3, "vwh": 5.0}]
        + [{"sector": "outflow", "u10": 10.4, "vwh": 0.5} for _ in range(5)]
        + [{"sector": "inflow", "u10": 6.1, "vwh": 0.4} for _ in range(12)]
        + [{"sector": "outflow", "u10": 6.8, "vwh": 0.6} for _ in range(10)]
        + [{"sector": "cross", "u10": 2.3, "vwh": 0.1} for _ in range(3)]
    )
    b0, _, _ = wb.fit_baselines(train)
    pred_med = wb.fit_lookup(train, stat="median")
    pred_mean = wb.fit_lookup(train, stat="mean")

    # Populated (sector, bin): skewed set gives distinct median vs mean.
    assert pred_med({"sector": "inflow", "u10": 10.8}) == pytest.approx(1.0)
    assert pred_mean({"sector": "inflow", "u10": 10.8}) == pytest.approx(1.2)
    assert pred_mean({"sector": "inflow", "u10": 10.8}) != pred_med({"sector": "inflow", "u10": 10.8})

    # (sector, bin) with under 20 rows uses the all-sector bin.
    assert pred_med({"sector": "outflow", "u10": 6.2}) == pytest.approx(0.4)
    assert pred_mean({"sector": "outflow", "u10": 6.2}) == pytest.approx(10.8 / 22.0)

    # Bin above all training bins uses nearest lower populated all-sector bin (bin 10), not B0.
    assert pred_med({"sector": "inflow", "u10": 18.5}) == pytest.approx(1.0)
    assert pred_mean({"sector": "inflow", "u10": 18.5}) == pytest.approx(26.5 / 25.0)
    assert pred_med({"sector": "inflow", "u10": 18.5}) != b0

    # Unpopulated bin between populated bins (bin 8) uses nearest lower populated bin (bin 6).
    assert pred_med({"sector": "cross", "u10": 8.4}) == pytest.approx(0.4)
    assert pred_mean({"sector": "cross", "u10": 8.4}) == pytest.approx(10.8 / 22.0)

    # Bin below all populated bins falls back to B0.
    assert pred_med({"sector": "cross", "u10": 2.5}) == pytest.approx(b0)
    assert pred_mean({"sector": "cross", "u10": 2.5}) == pytest.approx(b0)


def test_wave_backtest_report_includes_b1fix_and_b1mean(tmp_path):
    csv_lines = [
        "STN_ID,time,Q_FLAG,latitude,longitude,VCAR,VWH,VTPK,WDIR,WSPD,GSPD,WDIR2,WSPD2",
        ",UTC,,degrees_north,degrees_east,m,m,s,degrees_true,m s-1,m s-1,degrees_true,m s-1",
    ]
    for i in range(20):
        csv_lines.append(
            f"C46181,2019-06-01T{i:02d}:00:00Z,1,53.83,-128.83,0.6,0.6,3.0,200,8.0,10.0,NaN,NaN"
        )
    # Test row with wind higher than training bins to verify B1fix/B1mean exist alongside B1.
    csv_lines.append(
        "C46181,2022-06-01T00:00:00Z,1,53.83,-128.83,1.2,1.2,4.0,200,15.0,18.0,NaN,NaN"
    )
    csv_path = tmp_path / "c46181.csv"
    out_path = tmp_path / "wave_backtest.json"
    csv_path.write_text("\n".join(csv_lines) + "\n", encoding="utf-8")

    report = wb.main(["--csv", str(csv_path), "--out", str(out_path)])
    for method in ("cerc", "jonswap", "B0", "B1", "B1fix", "B1mean"):
        assert method in report["variants"]["all_flags_5m"]["test"]["all"]


def test_time_matching_nearest_hour_and_30_minute_limit():
    t10 = datetime(2024, 2, 1, 10, 0, tzinfo=timezone.utc)
    t11 = datetime(2024, 2, 1, 11, 0, tzinfo=timezone.utc)
    forecast = {
        t10: {"day1": (5.0, 200.0), "day2": None},
        t11: {"day1": (8.0, 210.0), "day2": None},
    }

    # 10:39Z is 21 minutes before 11:00 -> matches 11:00.
    matched_39 = wfb.match_forecast_hour("2024-02-01T10:39:00Z", forecast, "day1")
    assert matched_39 == (t11, (8.0, 210.0))

    # 10:05Z is 5 minutes after 10:00 -> matches 10:00.
    matched_05 = wfb.match_forecast_hour("2024-02-01T10:05:00Z", forecast, "day1")
    assert matched_05 == (t10, (5.0, 200.0))

    # Over 30 minutes away from every forecast hour -> skipped (None).
    assert wfb.match_forecast_hour("2024-02-01T11:31:00Z", forecast, "day1") is None
    assert wfb.match_forecast_hour("2024-02-01T09:29:00Z", forecast, "day1") is None

    # Nearest forecast hour has missing value -> skipped (None).
    assert wfb.match_forecast_hour("2024-02-01T10:39:00Z", forecast, "day2") is None


def test_blend_wind_speed_vector_mean_and_missing():
    blended = wfb.blend_wind((4.0, 350.0), (6.0, 10.0))
    assert blended is not None
    speed, direction = blended
    assert speed == pytest.approx(5.0, abs=1e-9)
    # 0 or 360 within 1e-6.
    angular_err = min(direction % 360.0, (360.0 - direction % 360.0) % 360.0)
    assert angular_err < 1e-6

    assert wfb.blend_wind((4.0, 350.0), None) is None
    assert wfb.blend_wind(None, (6.0, 10.0)) is None
    assert wfb.blend_wind(None, None) is None


def test_load_forecast_csv_treats_empty_cells_as_missing(tmp_path):
    csv_text = "\n".join(
        [
            "time,wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,wind_speed_10m_previous_day2,wind_direction_10m_previous_day2",
            "2024-01-19T11:00,,,,",
            "2024-01-19T12:00,10.8,37,,",
            "2024-01-19T13:00,9.5,,8.0,210",
            "2024-01-19T14:00,7.2,180,6.4,195",
        ]
    )
    path = tmp_path / "forecast.csv"
    path.write_text(csv_text + "\n", encoding="utf-8")

    data = wfb.load_forecast(path)
    t11 = datetime(2024, 1, 19, 11, 0, tzinfo=timezone.utc)
    t12 = datetime(2024, 1, 19, 12, 0, tzinfo=timezone.utc)
    t13 = datetime(2024, 1, 19, 13, 0, tzinfo=timezone.utc)
    t14 = datetime(2024, 1, 19, 14, 0, tzinfo=timezone.utc)

    assert data[t11]["day1"] is None
    assert data[t11]["day2"] is None
    assert data[t12]["day1"] == (10.8, 37.0)
    assert data[t12]["day2"] is None
    # Partial speed/direction pair treated as missing.
    assert data[t13]["day1"] is None
    assert data[t13]["day2"] == (8.0, 210.0)
    assert data[t14]["day1"] == (7.2, 180.0)
    assert data[t14]["day2"] == (6.4, 195.0)


def test_main_writes_expected_json_on_synthetic_csvs(tmp_path, capsys):
    buoy_lines = [
        "STN_ID,time,Q_FLAG,latitude,longitude,VCAR,VWH,VTPK,WDIR,WSPD,GSPD,WDIR2,WSPD2",
        ",UTC,,degrees_north,degrees_east,m,m,s,degrees_true,m s-1,m s-1,degrees_true,m s-1",
    ]
    # 20 train rows in 2019 (inflow, outflow, cross)
    for i in range(20):
        wdir = 200 if i < 12 else (10 if i < 16 else 100)
        wspd = 9.0 if i < 12 else 5.0
        vwh = 0.7 if i < 12 else 0.3
        buoy_lines.append(
            f"C46181,2019-06-01T{i:02d}:00:00Z,1,53.83,-128.83,{vwh},{vwh},3.0,{wdir},{wspd},11.0,NaN,NaN"
        )
    # Row before 2024-01-19 must be excluded from test set.
    buoy_lines.append(
        "C46181,2024-01-18T23:39:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,7.0,9.0,NaN,NaN"
    )
    # Test rows from 2024-01-19 onward (including :39 and :05 minutes, u10 >= 8 and VWH >= 0.5).
    buoy_lines.extend(
        [
            "C46181,2024-01-19T11:39:00Z,1,53.83,-128.83,0.8,0.8,3.4,200,10.0,12.0,NaN,NaN",
            "C46181,2024-01-19T13:05:00Z,1,53.83,-128.83,0.3,0.3,2.3,15,4.0,5.5,NaN,NaN",
            # Far from any forecast hour (16:00 missing) -> skipped.
            "C46181,2024-01-19T16:05:00Z,1,53.83,-128.83,0.6,0.6,3.0,210,8.5,10.0,NaN,NaN",
        ]
    )

    hrdps_lines = [
        "time,wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,wind_speed_10m_previous_day2,wind_direction_10m_previous_day2",
        "2024-01-19T00:00,7.0,200,7.0,200",
        "2024-01-19T12:00,10.0,205,9.0,195",
        "2024-01-19T13:00,4.5,10,5.0,20",
    ]
    rdps_lines = [
        "time,wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,wind_speed_10m_previous_day2,wind_direction_10m_previous_day2",
        "2024-01-19T00:00,7.5,200,7.5,200",
        "2024-01-19T12:00,12.0,215,11.0,205",
        "2024-01-19T13:00,,,5.5,30",
    ]

    buoy_path = tmp_path / "c46181.csv"
    hrdps_path = tmp_path / "hrdps.csv"
    rdps_path = tmp_path / "rdps.csv"
    out_path = tmp_path / "wave_forecast_backtest.json"

    buoy_path.write_text("\n".join(buoy_lines) + "\n", encoding="utf-8")
    hrdps_path.write_text("\n".join(hrdps_lines) + "\n", encoding="utf-8")
    rdps_path.write_text("\n".join(rdps_lines) + "\n", encoding="utf-8")

    wfb.main(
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
    assert "day1" in printed
    assert "day2" in printed

    report = json.loads(out_path.read_text(encoding="utf-8"))
    assert report["train_n"] == 20
    assert report["test_buoy_n"] == 3
    assert set(report["fitted_fetch_km"].keys()) == {"cerc", "jonswap"}
    assert set(report["results"].keys()) == {"day1", "day2"}

    for lead in ("day1", "day2"):
        assert set(report["results"][lead].keys()) == {"hrdps", "rdps", "blend"}
        for wind_input in ("hrdps", "rdps", "blend"):
            entry = report["results"][lead][wind_input]
            assert set(entry["wind_error"].keys()) >= {"n", "mae", "bias"}
            assert set(entry["slices"].keys()) == {"all", "u10_ge_8", "vwh_ge_05"}
            for slice_key in ("all", "u10_ge_8", "vwh_ge_05"):
                methods = entry["slices"][slice_key]
                assert set(methods.keys()) == {
                    "B1fix",
                    "B1mean",
                    "cerc",
                    "jonswap",
                    "measured_wind",
                    "B0",
                }
                for m in methods.values():
                    assert set(m.keys()) == {"n", "mae", "bias", "rmse", "within_02"}

    # Check exact matched counts on synthetic data:
    # day1: hrdps matches 11:39 (->12:00) and 13:05 (->13:00) => 2;
    #       rdps only has 12:00 => 1; blend => 1.
    assert report["results"]["day1"]["hrdps"]["matched_n"] == 2
    assert report["results"]["day1"]["rdps"]["matched_n"] == 1
    assert report["results"]["day1"]["blend"]["matched_n"] == 1
    # day2: both models have 12:00 and 13:00 => 2 each.
    assert report["results"]["day2"]["hrdps"]["matched_n"] == 2
    assert report["results"]["day2"]["rdps"]["matched_n"] == 2
    assert report["results"]["day2"]["blend"]["matched_n"] == 2
    # u10_ge_8 slice uses buoy measured wind (10.0 m/s -> ~10.72 >= 8; 4.0 m/s -> ~4.23 < 8).
    assert report["results"]["day1"]["hrdps"]["slices"]["u10_ge_8"]["B1fix"]["n"] == 1
    assert report["results"]["day1"]["hrdps"]["slices"]["vwh_ge_05"]["B1fix"]["n"] == 1

    # Hand-check wind error on day1 rdps (single matched row: fcst=12.0, obs=to_10m(10.0, 5.0)).
    obs_u10_row0 = wb.to_10m(10.0, 5.0)
    expected_err = 12.0 - obs_u10_row0
    rdps_we = report["results"]["day1"]["rdps"]["wind_error"]
    assert rdps_we["n"] == 1
    assert rdps_we["bias"] == pytest.approx(expected_err, abs=1e-9)
    assert rdps_we["mae"] == pytest.approx(abs(expected_err), abs=1e-9)
