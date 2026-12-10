"""Tests for model wind bias analysis at buoy C46181 (Nanakwa Shoal)."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/scripts"))

import marine_wind_bias as mwb  # noqa: E402
import wave_backtest as wb  # noqa: E402


def test_knots_conversion():
    assert mwb.ms_to_kt(10.0) == pytest.approx(19.43844, abs=1e-9)
    assert mwb.ms_to_kt(0.0) == 0.0


def test_speed_bins_boundaries():
    assert mwb.speed_bin(0.0) == "[0,4)"
    assert mwb.speed_bin(3.99) == "[0,4)"
    assert mwb.speed_bin(4.0) == "[4,8)"
    assert mwb.speed_bin(7.99) == "[4,8)"
    assert mwb.speed_bin(8.0) == "[8,12)"
    assert mwb.speed_bin(11.99) == "[8,12)"
    assert mwb.speed_bin(12.0) == "[12,inf)"
    assert mwb.speed_bin(22.5) == "[12,inf)"


def test_strong_wind_table_hand_made_and_empty():
    # Pairs of (forecast_kt, buoy_kt):
    # 2 hits (>=20, >=20), 1 miss (<20, >=20), 1 false alarm (>=20, <20), 1 correct negative (<20, <20).
    pairs_kt = [
        (22.0, 24.0),  # hit
        (20.0, 20.0),  # hit (exact boundary)
        (18.0, 21.0),  # miss
        (21.0, 15.0),  # false alarm
        (10.0, 12.0),  # neither
    ]
    res = mwb.evaluate_strong_wind(pairs_kt)
    assert res["hits"] == 2
    assert res["misses"] == 1
    assert res["false_alarms"] == 1
    assert res["pod"] == pytest.approx(0.6667, abs=1e-4)
    assert res["far"] == pytest.approx(0.3333, abs=1e-4)

    # No events at all: POD and FAR must be None, not ZeroDivisionError.
    no_events = mwb.evaluate_strong_wind([(10.0, 12.0), (5.0, 8.0)])
    assert no_events["hits"] == 0
    assert no_events["misses"] == 0
    assert no_events["false_alarms"] == 0
    assert no_events["pod"] is None
    assert no_events["far"] is None

    empty = mwb.evaluate_strong_wind([])
    assert empty["hits"] == 0
    assert empty["misses"] == 0
    assert empty["false_alarms"] == 0
    assert empty["pod"] is None
    assert empty["far"] is None


def test_main_writes_expected_json_on_synthetic_csvs(tmp_path, capsys):
    buoy_lines = [
        "STN_ID,time,Q_FLAG,latitude,longitude,VCAR,VWH,VTPK,WDIR,WSPD,GSPD,WDIR2,WSPD2",
        ",UTC,,degrees_north,degrees_east,m,m,s,degrees_true,m s-1,m s-1,degrees_true,m s-1",
        # Before 2024-01-19: excluded from both 2024 and 2025+ periods.
        "C46181,2024-01-18T23:39:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,7.0,9.0,7.0,7.0",
        # 2024 period rows (including sensor-disagreement row that load() must drop).
        "C46181,2024-02-01T11:39:00Z,1,53.83,-128.83,0.8,0.8,3.4,200,10.0,12.0,200,10.2",
        "C46181,2024-02-01T13:05:00Z,1,53.83,-128.83,0.3,0.3,2.3,15,0.0,1.0,15,5.0",
        "C46181,2024-12-31T23:39:00Z,1,53.83,-128.83,0.6,0.6,3.0,205,8.0,10.0,NaN,NaN",
        # 2025+ period rows: one strong wind (>=20 kt at 10 m) and one light wind.
        "C46181,2025-01-01T00:05:00Z,1,53.83,-128.83,1.0,1.0,3.8,200,11.0,14.0,200,11.0",
        "C46181,2025-01-01T01:05:00Z,1,53.83,-128.83,0.2,0.2,2.1,20,3.0,4.0,NaN,NaN",
    ]
    hrdps_lines = [
        "time,wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,wind_speed_10m_previous_day2,wind_direction_10m_previous_day2",
        "2024-01-19T00:00,7.0,200,7.0,200",
        "2024-02-01T12:00,8.5,205,,",
        "2024-02-01T13:00,3.5,10,,",
        "2025-01-01T00:00,9.0,200,,",
        "2025-01-01T01:00,3.2,25,,",
    ]
    rdps_lines = [
        "time,wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,wind_speed_10m_previous_day2,wind_direction_10m_previous_day2",
        "2024-01-19T00:00,6.5,200,6.0,200",
        "2024-02-01T12:00,7.5,210,7.0,205",
        "2024-02-01T13:00,,,3.0,15",
        "2025-01-01T00:00,11.0,205,10.5,210",
        "2025-01-01T01:00,3.0,20,2.8,25",
    ]

    buoy_path = tmp_path / "c46181.csv"
    hrdps_path = tmp_path / "hrdps.csv"
    rdps_path = tmp_path / "rdps.csv"
    out_path = tmp_path / "marine_wind_bias.json"

    buoy_path.write_text("\n".join(buoy_lines) + "\n", encoding="utf-8")
    hrdps_path.write_text("\n".join(hrdps_lines) + "\n", encoding="utf-8")
    rdps_path.write_text("\n".join(rdps_lines) + "\n", encoding="utf-8")

    mwb.main(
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
    assert "ASSUMED" in printed
    assert "2025+" in printed
    assert "2024" in printed
    assert "no height correction" in printed.lower()

    report = json.loads(out_path.read_text(encoding="utf-8"))
    assert report["rows_sensor_dropped"] == 1
    assert report["anemometer_height_m"] == 5.0
    assert report["anemometer_height_assumed"] is True
    assert set(report["periods"].keys()) == {"2025+", "2024"}

    expected_inputs = {"hrdps_day1", "rdps_day1", "rdps_day2", "blend_day1"}
    expected_bins = {"[0,4)", "[4,8)", "[8,12)", "[12,inf)"}
    expected_sectors = {"inflow", "outflow", "cross"}

    for period in ("2025+", "2024"):
        assert set(report["periods"][period].keys()) == expected_inputs
        for input_key in expected_inputs:
            entry = report["periods"][period][input_key]
            assert entry["overall"]["n"] == 2
            assert entry["overall_no_height_correction"]["n"] == 2
            assert set(entry["by_speed_bin"].keys()) == expected_bins
            assert set(entry["by_forecast_sector_ge_8ms"].keys()) == expected_sectors
            assert set(entry["strong_wind_20kt"].keys()) >= {
                "hits",
                "misses",
                "false_alarms",
                "pod",
                "far",
            }

    # Verify exact bias math on 2025+ hrdps_day1 (10 m corrected vs raw WSPD).
    u10_1 = wb.to_10m(11.0, 5.0)
    u10_2 = wb.to_10m(3.0, 5.0)
    expected_bias_10m = ((9.0 - u10_1) + (3.2 - u10_2)) / 2.0
    expected_bias_raw = ((9.0 - 11.0) + (3.2 - 3.0)) / 2.0
    hrdps_2025 = report["periods"]["2025+"]["hrdps_day1"]
    assert hrdps_2025["overall"]["bias_ms"] == pytest.approx(expected_bias_10m, abs=1e-9)
    assert hrdps_2025["overall"]["bias_kt"] == pytest.approx(
        mwb.ms_to_kt(expected_bias_10m), abs=1e-9
    )
    assert hrdps_2025["overall_no_height_correction"]["bias_ms"] == pytest.approx(
        expected_bias_raw, abs=1e-9
    )
    # 11 m/s at 5 m -> ~11.8 m/s at 10 m (~22.9 kt >= 20 kt); HRDPS forecast 9.0 m/s (~17.5 kt < 20 kt) -> 1 miss.
    assert hrdps_2025["strong_wind_20kt"]["hits"] == 0
    assert hrdps_2025["strong_wind_20kt"]["misses"] == 1
    assert hrdps_2025["strong_wind_20kt"]["false_alarms"] == 0
    assert hrdps_2025["strong_wind_20kt"]["pod"] == 0.0
    assert hrdps_2025["strong_wind_20kt"]["far"] is None

    # RDPS day1 forecast 11.0 m/s (~21.4 kt >= 20 kt) on that same hour -> 1 hit.
    rdps_2025 = report["periods"]["2025+"]["rdps_day1"]
    assert rdps_2025["strong_wind_20kt"]["hits"] == 1
    assert rdps_2025["strong_wind_20kt"]["misses"] == 0
    assert rdps_2025["strong_wind_20kt"]["pod"] == 1.0
    assert rdps_2025["strong_wind_20kt"]["far"] == 0.0
