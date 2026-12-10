"""Tests for backend/scripts/gust_fix_backtest.py (WF1 Part 2)."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/scripts"))

import gust_fix_backtest as gfb  # noqa: E402
import wave_backtest as wb  # noqa: E402
import wind_fix_backtest as wfbx  # noqa: E402


def test_gust_excess_and_ratio_floor_at_raw_and_low_wind_fallback():
    # Normal upward wind correction: corrected_wind > model_wind.
    assert gfb.gust_excess(10.0, 6.0, 9.0) == pytest.approx(13.0, abs=1e-12)
    assert gfb.gust_ratio(10.0, 6.0, 9.0) == pytest.approx(15.0, abs=1e-12)

    # Downward wind correction: neither excess nor ratio may return below raw model gust.
    assert gfb.gust_excess(4.0, 6.0, 9.0) == pytest.approx(9.0, abs=1e-12)
    assert gfb.gust_ratio(4.0, 6.0, 9.0) == pytest.approx(9.0, abs=1e-12)

    # Model gust below model wind: excess adds 0, still floored at raw.
    assert gfb.gust_excess(10.0, 8.0, 7.0) == pytest.approx(10.0, abs=1e-12)
    assert gfb.gust_excess(5.0, 8.0, 7.0) == pytest.approx(7.0, abs=1e-12)
    assert gfb.gust_ratio(5.0, 8.0, 7.0) == pytest.approx(7.0, abs=1e-12)

    # Under 2 m/s model wind (including 0 m/s): ratio falls back to excess.
    for low_wind in (0.0, 0.5, 1.99):
        expected = gfb.gust_excess(5.0, low_wind, 4.0)
        assert gfb.gust_ratio(5.0, low_wind, 4.0) == pytest.approx(expected, abs=1e-12)
        assert gfb.gust_ratio(5.0, low_wind, 4.0) >= 4.0
        assert gfb.gust_ratio(0.2, low_wind, 4.0) == pytest.approx(
            gfb.gust_excess(0.2, low_wind, 4.0), abs=1e-12
        )
        assert gfb.gust_ratio(0.2, low_wind, 4.0) >= 4.0
    # Floor at raw also holds in low-wind fallback when corrected_wind < model_wind.
    for low_wind in (0.5, 1.99):
        assert gfb.gust_ratio(0.2, low_wind, 4.0) == pytest.approx(4.0, abs=1e-12)

    # At exactly 2.0 m/s model wind: ratio uses corrected_wind * (gust / wind), distinct from excess.
    # excess = 6 + (4 - 2) = 8; ratio = 6 * (4 / 2) = 12.
    assert gfb.gust_excess(6.0, 2.0, 4.0) == pytest.approx(8.0, abs=1e-12)
    assert gfb.gust_ratio(6.0, 2.0, 4.0) == pytest.approx(12.0, abs=1e-12)


def test_event_counting_and_pre_registered_gust_pick():
    # Hand-made (pred_kt, obs_kt) pairs checked against >= 20 kt and >= 34 kt.
    pairs_kt = [
        (36.0, 38.0),  # >= 34 hit, >= 20 hit
        (34.0, 34.0),  # >= 34 hit (boundary), >= 20 hit
        (30.0, 35.0),  # >= 34 miss, >= 20 hit
        (35.0, 28.0),  # >= 34 false alarm, >= 20 hit
        (19.0, 21.0),  # >= 34 CN, >= 20 miss
        (22.0, 15.0),  # >= 34 CN, >= 20 false alarm
        (10.0, 12.0),  # >= 34 CN, >= 20 CN
    ]
    ev20 = wfbx.evaluate_event(pairs_kt, threshold_kt=20.0)
    assert ev20["hits"] == 4
    assert ev20["misses"] == 1
    assert ev20["false_alarms"] == 1
    assert ev20["pod"] == pytest.approx(4.0 / 5.0, abs=1e-12)
    assert ev20["far"] == pytest.approx(1.0 / 5.0, abs=1e-12)
    assert ev20["csi"] == pytest.approx(4.0 / 6.0, abs=1e-12)

    ev34 = wfbx.evaluate_event(pairs_kt, threshold_kt=34.0)
    assert ev34["hits"] == 2
    assert ev34["misses"] == 1
    assert ev34["false_alarms"] == 1
    assert ev34["pod"] == pytest.approx(2.0 / 3.0, abs=1e-12)
    assert ev34["far"] == pytest.approx(1.0 / 3.0, abs=1e-12)
    assert ev34["csi"] == pytest.approx(2.0 / 4.0, abs=1e-12)

    # 20+ gale buoy hours in TEST -> use >= 34 kt CSI, tie within 0.02 goes to lower MAE.
    results_with_20_gales = {
        "raw": {
            "overall": {"mae_ms": 2.0},
            "events": {
                "ge_20kt": {"hits": 30, "misses": 0, "false_alarms": 0, "csi": 1.00},
                "ge_34kt": {"hits": 5, "misses": 15, "false_alarms": 0, "csi": 0.25},
            },
        },
        "excess": {
            "overall": {"mae_ms": 1.3},
            "events": {
                "ge_20kt": {"hits": 20, "misses": 10, "false_alarms": 5, "csi": 0.57},
                "ge_34kt": {"hits": 14, "misses": 6, "false_alarms": 3, "csi": 0.608},
            },
        },
        "ratio": {
            "overall": {"mae_ms": 1.7},
            "events": {
                "ge_20kt": {"hits": 20, "misses": 10, "false_alarms": 5, "csi": 0.57},
                "ge_34kt": {"hits": 15, "misses": 5, "false_alarms": 4, "csi": 0.625},
            },
        },
    }
    pick_gale = gfb.pick_gust_option(results_with_20_gales)
    assert pick_gale["event_key"] == "ge_34kt"
    assert pick_gale["gale_buoy_hours"] == 20
    # 0.625 - 0.608 = 0.017 <= 0.02 -> tie-break to lower MAE (excess: 1.3 < 1.7).
    assert pick_gale["option"] == "excess"

    # Under 20 gale buoy hours (19) -> fall back to >= 20 kt CSI.
    results_under_20_gales = {
        "raw": {
            "overall": {"mae_ms": 2.1},
            "events": {
                "ge_20kt": {"hits": 10, "misses": 10, "false_alarms": 2, "csi": 0.45},
                "ge_34kt": {"hits": 19, "misses": 0, "false_alarms": 0, "csi": 1.00},
            },
        },
        "excess": {
            "overall": {"mae_ms": 1.5},
            "events": {
                "ge_20kt": {"hits": 16, "misses": 4, "false_alarms": 2, "csi": 0.727},
                "ge_34kt": {"hits": 5, "misses": 14, "false_alarms": 2, "csi": 0.238},
            },
        },
        "ratio": {
            "overall": {"mae_ms": 1.2},
            "events": {
                "ge_20kt": {"hits": 13, "misses": 7, "false_alarms": 2, "csi": 0.591},
                "ge_34kt": {"hits": 5, "misses": 14, "false_alarms": 2, "csi": 0.238},
            },
        },
    }
    pick_strong = gfb.pick_gust_option(results_under_20_gales)
    assert pick_strong["event_key"] == "ge_20kt"
    assert pick_strong["gale_buoy_hours"] == 19
    assert pick_strong["option"] == "excess"


def test_gust_backtest_main_on_synthetic_csvs(tmp_path, capsys):
    buoy_lines = [
        "STN_ID,time,Q_FLAG,latitude,longitude,VCAR,VWH,VTPK,WDIR,WSPD,GSPD,WDIR2,WSPD2",
        ",UTC,,degrees_north,degrees_east,m,m,s,degrees_true,m s-1,m s-1,degrees_true,m s-1",
        # 2015 row for GSPD availability check (before TRAIN).
        "C46181,2015-05-01T12:00:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,5.0,7.0,NaN,NaN",
        # TRAIN (2024-01-19 to 2024-06-30): 3 valid rows + 1 sensor disagreement row dropped.
        "C46181,2024-02-01T12:05:00Z,1,53.83,-128.83,0.3,0.3,2.5,200,4.0,6.0,200,4.1",
        "C46181,2024-03-01T12:05:00Z,1,53.83,-128.83,0.2,0.2,2.1,15,0.0,1.0,15,5.0",
        "C46181,2024-04-01T12:05:00Z,1,53.83,-128.83,0.6,0.6,3.0,205,8.0,11.0,205,7.9",
        "C46181,2024-06-15T12:05:00Z,1,53.83,-128.83,1.0,1.0,3.6,200,11.0,15.0,200,11.1",
        # TEST (2024-07-01 to last month with GSPD = 2024-11): 3 valid rows.
        "C46181,2024-07-10T12:05:00Z,1,53.83,-128.83,0.2,0.2,2.1,20,3.0,4.5,20,3.0",
        "C46181,2024-09-10T12:05:00Z,1,53.83,-128.83,0.9,0.9,3.5,200,10.5,14.5,200,10.4",
        "C46181,2024-11-10T12:05:00Z,1,53.83,-128.83,1.4,1.4,4.2,205,13.5,18.5,205,13.6",
        # 2025 row with GSPD missing (must not extend last_gspd_month).
        "C46181,2025-01-10T12:05:00Z,1,53.83,-128.83,0.8,0.8,3.2,200,9.0,NaN,200,9.0",
    ]
    hrdps_wind = [
        "time,wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,"
        "wind_speed_10m_previous_day2,wind_direction_10m_previous_day2",
        "2024-02-01T12:00,2.5,200,,",
        "2024-03-01T12:00,3.5,15,,",
        "2024-04-01T12:00,5.5,205,,",
        "2024-06-15T12:00,8.0,200,,",
        "2024-07-10T12:00,1.5,20,,",
        "2024-09-10T12:00,7.5,200,,",
        "2024-11-10T12:00,10.0,205,,",
        "2025-01-10T12:00,6.5,200,,",
    ]
    rdps_wind = [
        "time,wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,"
        "wind_speed_10m_previous_day2,wind_direction_10m_previous_day2",
        "2024-02-01T12:00,2.2,200,2.0,200",
        "2024-03-01T12:00,3.0,15,2.8,15",
        "2024-04-01T12:00,5.0,205,4.8,205",
        "2024-06-15T12:00,7.2,200,6.8,200",
        "2024-07-10T12:00,1.4,20,1.2,20",
        "2024-09-10T12:00,7.0,200,6.6,200",
        "2024-11-10T12:00,9.2,205,8.8,205",
        "2025-01-10T12:00,6.0,200,5.8,200",
    ]
    hrdps_gust = [
        "time,wind_gusts_10m_previous_day1,wind_gusts_10m_previous_day2",
        "2024-02-01T12:00,4.0,",
        "2024-03-01T12:00,5.0,",
        "2024-04-01T12:00,8.5,",
        "2024-06-15T12:00,12.0,",
        "2024-07-10T12:00,2.8,",
        "2024-09-10T12:00,11.0,",
        "2024-11-10T12:00,14.5,",
        "2025-01-10T12:00,9.5,",
    ]
    rdps_gust = [
        "time,wind_gusts_10m_previous_day1,wind_gusts_10m_previous_day2",
        "2024-02-01T12:00,3.5,3.2",
        "2024-03-01T12:00,4.5,4.2",
        "2024-04-01T12:00,7.8,7.4",
        "2024-06-15T12:00,10.8,10.2",
        "2024-07-10T12:00,2.5,2.2",
        "2024-09-10T12:00,10.2,9.8",
        "2024-11-10T12:00,13.5,12.8",
        "2025-01-10T12:00,8.8,8.4",
    ]

    buoy_path = tmp_path / "c46181.csv"
    hrdps_path = tmp_path / "hrdps.csv"
    rdps_path = tmp_path / "rdps.csv"
    hrdps_gust_path = tmp_path / "hrdps_gust.csv"
    rdps_gust_path = tmp_path / "rdps_gust.csv"
    out_path = tmp_path / "gust_fix_backtest.json"

    buoy_path.write_text("\n".join(buoy_lines) + "\n", encoding="utf-8")
    hrdps_path.write_text("\n".join(hrdps_wind) + "\n", encoding="utf-8")
    rdps_path.write_text("\n".join(rdps_wind) + "\n", encoding="utf-8")
    hrdps_gust_path.write_text("\n".join(hrdps_gust) + "\n", encoding="utf-8")
    rdps_gust_path.write_text("\n".join(rdps_gust) + "\n", encoding="utf-8")

    gfb.main(
        [
            "--buoy",
            str(buoy_path),
            "--hrdps",
            str(hrdps_path),
            "--rdps",
            str(rdps_path),
            "--hrdps-gust",
            str(hrdps_gust_path),
            "--rdps-gust",
            str(rdps_gust_path),
            "--out",
            str(out_path),
        ]
    )

    assert out_path.exists()
    raw_text = out_path.read_text(encoding="utf-8")
    assert "NaN" not in raw_text
    report = json.loads(raw_text)

    assert report["rows_sensor_dropped"] == 1
    assert report["gspd_availability_by_month"]["2015-05"] == 1
    assert report["gspd_availability_by_month"]["2024-02"] == 1
    assert report["gspd_availability_by_month"]["2024-03"] == 0
    assert report["gspd_availability_by_month"]["2024-11"] == 1
    assert report["gspd_availability_by_month"]["2025-01"] == 0
    assert report["test_bounds"]["start"] == "2024-07-01"
    assert report["test_bounds"]["end_month"] == "2024-11"

    expected_inputs = {"hrdps_day1", "rdps_day1", "rdps_day2"}
    assert set(report["inputs"].keys()) == expected_inputs
    for input_key in expected_inputs:
        entry = report["inputs"][input_key]
        assert entry["train_wind_n"] == 3
        assert entry["test_gust_n"] == 3
        assert entry["under_500_test_hours"] is True
        assert set(entry["options"].keys()) == {"raw", "excess", "ratio"}
        assert entry["pick"]["option"] in {"raw", "excess", "ratio"}
        for opt in ("raw", "excess", "ratio"):
            block = entry["options"][opt]
            assert block["overall"]["n"] == 3
            assert "ge_20kt" in block["events"]
            assert "ge_34kt" in block["events"]

    # Check raw gust bias directly against buoy to_10m(GSPD, 5).
    g10 = [wb.to_10m(4.5, 5.0), wb.to_10m(14.5, 5.0), wb.to_10m(18.5, 5.0)]
    raw_fcst = [2.8, 11.0, 14.5]
    expected_bias = sum(f - b for f, b in zip(raw_fcst, g10)) / 3.0
    assert report["inputs"]["hrdps_day1"]["options"]["raw"]["overall"]["bias_ms"] == pytest.approx(
        expected_bias, abs=1e-9
    )

    printed = capsys.readouterr().out
    assert "GSPD availability" in printed
    assert "under 500" in printed.lower()
    assert "pick" in printed.lower()
