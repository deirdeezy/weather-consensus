"""Tests for Douglas Channel model wind and gust bias correction (W5)."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/scripts"))

import wave_backtest as wb  # noqa: E402
import wind_fix_backtest as wfbx  # noqa: E402
from wxc.marine import wind_fix  # noqa: E402


def test_fit_linear_and_floor_at_zero():
    a, b = wind_fix.fit_linear([2.0, 4.0, 6.0], [3.0, 5.0, 7.0])
    assert a == pytest.approx(1.0, abs=1e-12)
    assert b == pytest.approx(1.0, abs=1e-12)
    assert wind_fix.apply_linear((a, b), 4.0) == pytest.approx(5.0, abs=1e-12)

    # Floors negative predictions at 0 and never returns non-finite values.
    assert wind_fix.apply_linear((-5.0, 1.0), 2.0) == 0.0
    assert wind_fix.apply_linear((1.0, -2.0), 5.0) == 0.0
    assert wind_fix.apply_linear((a, b), float("nan")) == 0.0
    assert wind_fix.apply_linear((a, b), float("inf")) == 0.0


def test_lookup_fallback_order_and_high_wind_extrapolation():
    rows: list[tuple[float, float, float]] = []
    # Bin 2 [2, 3): 20 inflow rows (median 4.126 -> 4.13), 5 outflow rows (not enough for outflow bin).
    # All-sector bin 2 has 25 rows; medians differ so we can distinguish sector vs all-sector.
    for _ in range(20):
        rows.append((2.4, 200.0, 4.126))  # inflow
    for _ in range(5):
        rows.append((2.4, 10.0, 6.0))  # outflow

    # Bin 5 [5, 6): 10 inflow + 10 outflow = 20 all-sector rows (median 8.5), neither sector >= 20.
    for _ in range(10):
        rows.append((5.3, 200.0, 8.0))
    for _ in range(10):
        rows.append((5.3, 10.0, 9.0))

    table = wind_fix.fit_lookup(rows)

    # Plain JSON-safe dict with values rounded to 2 decimals.
    encoded = json.dumps(table, allow_nan=False)
    decoded = json.loads(encoded)
    assert decoded == table
    assert table["sectors"]["inflow"]["2"] == 4.13
    assert "2" not in table["sectors"]["outflow"]
    assert table["all"]["5"] == 8.5

    # 1. Sector bin hit: inflow bin 2 uses inflow median (4.13).
    assert wind_fix.apply_lookup(table, 2.7, 200.0) == pytest.approx(4.13, abs=1e-12)

    # 2. All-sector bin fallback: outflow bin 2 falls back to all-sector bin 2 (median of 20x 4.126 + 5x 6.0 = 4.13).
    assert wind_fix.apply_lookup(table, 2.7, 10.0) == pytest.approx(table["all"]["2"], abs=1e-12)
    # Bin 5 has no sector bin >= 20, falls back to all-sector bin 5 (8.5).
    assert wind_fix.apply_lookup(table, 5.2, 200.0) == pytest.approx(8.5, abs=1e-12)

    # 3. Nearest lower populated all-sector bin: bin 4 is empty, bin 5 is populated above it -> bin 2 all-sector.
    assert wind_fix.apply_lookup(table, 4.5, 100.0) == pytest.approx(table["all"]["2"], abs=1e-12)

    # 4. Raw forecast fallback: bin 1 is below every populated bin -> raw forecast.
    assert wind_fix.apply_lookup(table, 1.4, 200.0) == pytest.approx(1.4, abs=1e-12)

    # 5. Above highest populated bin (bin 5, upper edge 6.0): excess added so strong forecasts keep rising.
    at_7_5 = wind_fix.apply_lookup(table, 7.5, 200.0)
    at_9_5 = wind_fix.apply_lookup(table, 9.5, 200.0)
    assert at_7_5 == pytest.approx(8.5 + (7.5 - 6.0), abs=1e-12)
    assert at_9_5 == pytest.approx(8.5 + (9.5 - 6.0), abs=1e-12)
    assert at_9_5 > at_7_5

    # Non-negative and finite safety.
    assert wind_fix.apply_lookup(table, -2.0, 200.0) == 0.0
    assert wind_fix.apply_lookup(table, float("nan"), 200.0) == 0.0


def test_qmap_median_exact_extrapolation_and_sector_threshold():
    # Hand-made dataset with 201 inflow rows (meets >= 200 threshold) and 50 outflow rows (uses all-sector).
    # Inflow: forecast = 1..201 (median 101.0), buoy = 2*forecast + 3 (median 205.0).
    # Outflow: forecast = 0.5..25.0, buoy = forecast + 1.0.
    rows: list[tuple[float, float, float]] = []
    inflow_fcst = [float(i) for i in range(1, 202)]
    inflow_buoy = [2.0 * x + 3.0 for x in inflow_fcst]
    for f, b in zip(inflow_fcst, inflow_buoy):
        rows.append((f, 200.0, b))
    for i in range(1, 51):
        rows.append((0.5 * i, 10.0, 0.5 * i + 1.0))

    table = wind_fix.fit_qmap(rows)

    # Plain JSON-safe dict.
    encoded = json.dumps(table, allow_nan=False)
    assert json.loads(encoded) == table

    # Inflow has 201 rows (>= 200) -> own sector distribution; outflow has 50 (< 200) -> uses all-sector.
    assert "inflow" in table["sectors"]
    assert "outflow" not in table["sectors"]
    assert table["sector_counts"]["inflow"] == 201
    assert table["sector_counts"]["outflow"] == 50

    # Mapping forecast equal to inflow TRAIN median returns buoy TRAIN median within 1e-9.
    assert wind_fix.apply_qmap(table, 101.0, 200.0) == pytest.approx(205.0, abs=1e-9)

    # Also check an even-length small hand-made set (uses all-sector since < 200).
    small_fcst = [1.0, 2.0, 4.0, 7.0, 10.0, 12.0]  # median = 5.5
    small_buoy = [2.5, 4.0, 6.25, 9.75, 13.0, 16.0]  # median = 8.0
    small_rows = [(f, 200.0, b) for f, b in zip(small_fcst, small_buoy)]
    small_table = wind_fix.fit_qmap(small_rows)
    assert wind_fix.apply_qmap(small_table, 5.5, 200.0) == pytest.approx(8.0, abs=1e-9)

    # Above 99th percentile: excess over p99 forecast is added to p99 buoy.
    p99_f = table["sectors"]["inflow"]["forecast"][-1]
    p99_b = table["sectors"]["inflow"]["buoy"][-1]
    above_1 = wind_fix.apply_qmap(table, p99_f + 3.5, 200.0)
    above_2 = wind_fix.apply_qmap(table, p99_f + 7.5, 200.0)
    assert above_1 == pytest.approx(p99_b + 3.5, abs=1e-9)
    assert above_2 == pytest.approx(p99_b + 7.5, abs=1e-9)
    assert above_2 > above_1

    # Outflow (< 200 rows) falls back to all-sector distribution (p50 of all rows).
    all_p50_f = table["all"]["forecast"][49]
    all_p50_b = table["all"]["buoy"][49]
    assert wind_fix.apply_qmap(table, all_p50_f, 10.0) == pytest.approx(all_p50_b, abs=1e-9)

    # Non-negative and finite safety.
    assert wind_fix.apply_qmap(table, -1.0, 200.0) >= 0.0
    assert math.isfinite(wind_fix.apply_qmap(table, float("nan"), 200.0))
    assert wind_fix.apply_qmap(table, float("nan"), 200.0) == 0.0


def test_event_metrics_csi_pod_far_and_no_events():
    # Pairs of (method_kt, buoy_kt): 2 hits, 1 miss, 1 false alarm, 1 correct negative.
    pairs_kt = [
        (22.0, 25.0),  # hit
        (20.0, 20.0),  # hit (boundary)
        (18.0, 21.0),  # miss
        (23.0, 15.0),  # false alarm
        (10.0, 12.0),  # correct negative
    ]
    res = wfbx.evaluate_event(pairs_kt, threshold_kt=20.0)
    assert res["hits"] == 2
    assert res["misses"] == 1
    assert res["false_alarms"] == 1
    assert res["pod"] == pytest.approx(2.0 / 3.0, abs=1e-12)
    assert res["far"] == pytest.approx(1.0 / 3.0, abs=1e-12)
    assert res["csi"] == pytest.approx(0.5, abs=1e-12)

    # No events at all -> POD, FAR, CSI are all None.
    none_res = wfbx.evaluate_event([(10.0, 12.0), (5.0, 8.0)], threshold_kt=20.0)
    assert none_res["hits"] == 0
    assert none_res["misses"] == 0
    assert none_res["false_alarms"] == 0
    assert none_res["pod"] is None
    assert none_res["far"] is None
    assert none_res["csi"] is None

    empty_res = wfbx.evaluate_event([], threshold_kt=20.0)
    assert empty_res["pod"] is None
    assert empty_res["far"] is None
    assert empty_res["csi"] is None


def test_eccc_level_classification():
    assert wfbx.classify_level(0.0) == "light_to_moderate"
    assert wfbx.classify_level(19.9) == "light_to_moderate"
    assert wfbx.classify_level(20.0) == "strong"
    assert wfbx.classify_level(33.9) == "strong"
    assert wfbx.classify_level(34.0) == "gale"
    assert wfbx.classify_level(47.9) == "gale"
    assert wfbx.classify_level(48.0) == "storm"
    assert wfbx.classify_level(60.0) == "storm"

    # 4x4 table (buoy vs method) and exact match share.
    pairs_kt = [
        (15.0, 18.0),  # light vs light (match)
        (22.0, 25.0),  # strong vs strong (match)
        (18.0, 25.0),  # method light, buoy strong (miss)
        (36.0, 50.0),  # method gale, buoy storm (miss)
    ]
    lvl = wfbx.evaluate_levels(pairs_kt)
    assert lvl["matrix"]["light_to_moderate"]["light_to_moderate"] == 1
    assert lvl["matrix"]["strong"]["strong"] == 1
    assert lvl["matrix"]["strong"]["light_to_moderate"] == 1
    assert lvl["matrix"]["storm"]["gale"] == 1
    assert lvl["exact_match_share"] == pytest.approx(0.5, abs=1e-12)
    assert wfbx.evaluate_levels([])["exact_match_share"] is None


def test_winner_selection_tiebreak_within_002_csi():
    # Within 0.02 CSI -> pick lower MAE.
    methods_close = {
        "raw": {"overall": {"mae_ms": 2.5}, "events": {"ge_20kt": {"hits": 2, "misses": 8, "false_alarms": 0, "csi": 0.20}}},
        "linear": {"overall": {"mae_ms": 1.2}, "events": {"ge_20kt": {"hits": 6, "misses": 3, "false_alarms": 1, "csi": 0.60}}},
        "lookup": {"overall": {"mae_ms": 1.5}, "events": {"ge_20kt": {"hits": 6, "misses": 2, "false_alarms": 2, "csi": 0.615}}},
        "qmap": {"overall": {"mae_ms": 1.4}, "events": {"ge_20kt": {"hits": 5, "misses": 4, "false_alarms": 1, "csi": 0.50}}},
    }
    win = wfbx.pick_winner(methods_close)
    assert win["method"] == "linear"

    # Outside 0.02 CSI -> higher CSI wins even with slightly worse MAE.
    methods_clear = {
        "raw": {"overall": {"mae_ms": 2.5}, "events": {"ge_20kt": {"hits": 2, "misses": 8, "false_alarms": 0, "csi": 0.20}}},
        "linear": {"overall": {"mae_ms": 1.1}, "events": {"ge_20kt": {"hits": 5, "misses": 4, "false_alarms": 1, "csi": 0.50}}},
        "lookup": {"overall": {"mae_ms": 1.5}, "events": {"ge_20kt": {"hits": 6, "misses": 2, "false_alarms": 2, "csi": 0.60}}},
        "qmap": {"overall": {"mae_ms": 1.4}, "events": {"ge_20kt": {"hits": 5, "misses": 4, "false_alarms": 1, "csi": 0.50}}},
    }
    win2 = wfbx.pick_winner(methods_clear)
    assert win2["method"] == "lookup"


def test_main_on_tiny_synthetic_csvs(tmp_path, capsys):
    buoy_lines = [
        "STN_ID,time,Q_FLAG,latitude,longitude,VCAR,VWH,VTPK,WDIR,WSPD,GSPD,WDIR2,WSPD2",
        ",UTC,,degrees_north,degrees_east,m,m,s,degrees_true,m s-1,m s-1,degrees_true,m s-1",
        # Before TRAIN start (2024-01-19): ignored.
        "C46181,2024-01-18T23:39:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,7.0,9.0,200,7.0",
        # TRAIN (2024): 4 valid rows + 1 sensor disagreement row dropped.
        "C46181,2024-02-01T11:39:00Z,1,53.83,-128.83,0.3,0.3,2.5,200,4.0,6.0,200,4.1",
        "C46181,2024-02-01T13:05:00Z,1,53.83,-128.83,0.2,0.2,2.1,15,0.0,1.0,15,5.0",
        "C46181,2024-03-01T12:00:00Z,1,53.83,-128.83,0.6,0.6,3.0,205,7.0,10.0,NaN,NaN",
        "C46181,2024-06-01T12:00:00Z,1,53.83,-128.83,0.9,0.9,3.5,210,10.0,14.0,210,10.2",
        "C46181,2024-11-01T12:00:00Z,1,53.83,-128.83,1.2,1.2,4.0,200,13.0,18.0,200,12.8",
        # TEST (2025+): 3 valid rows covering light, strong wind, and gale gust.
        "C46181,2025-01-01T00:05:00Z,1,53.83,-128.83,0.2,0.2,2.1,20,3.0,4.5,NaN,NaN",
        "C46181,2025-01-01T01:05:00Z,1,53.83,-128.83,1.0,1.0,3.8,200,11.0,15.0,200,11.1",
        "C46181,2025-01-01T02:05:00Z,1,53.83,-128.83,1.4,1.4,4.2,205,13.0,18.0,205,12.9",
    ]
    hrdps_wind = [
        "time,wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,wind_speed_10m_previous_day2,wind_direction_10m_previous_day2",
        "2024-02-01T12:00,2.5,200,,",
        "2024-02-01T13:00,3.5,15,,",
        "2024-03-01T12:00,5.0,205,,",
        "2024-06-01T12:00,7.5,210,,",
        "2024-11-01T12:00,10.0,200,,",
        "2025-01-01T00:00,2.0,20,,",
        "2025-01-01T01:00,8.5,200,,",
        "2025-01-01T02:00,10.0,205,,",
    ]
    rdps_wind = [
        "time,wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,wind_speed_10m_previous_day2,wind_direction_10m_previous_day2",
        "2024-02-01T12:00,2.0,200,1.8,200",
        "2024-02-01T13:00,3.0,15,2.8,15",
        "2024-03-01T12:00,4.5,205,4.2,205",
        "2024-06-01T12:00,6.5,210,6.2,210",
        "2024-11-01T12:00,9.0,200,8.5,200",
        "2025-01-01T00:00,1.8,20,1.6,20",
        "2025-01-01T01:00,7.5,200,7.0,200",
        "2025-01-01T02:00,9.0,205,8.6,205",
    ]
    hrdps_gust = [
        "time,wind_gusts_10m_previous_day1,wind_gusts_10m_previous_day2",
        "2024-02-01T12:00,4.0,",
        "2024-02-01T13:00,5.0,",
        "2024-03-01T12:00,7.5,",
        "2024-06-01T12:00,11.0,",
        "2024-11-01T12:00,14.5,",
        "2025-01-01T00:00,3.0,",
        "2025-01-01T01:00,12.0,",
        "2025-01-01T02:00,14.5,",
    ]
    rdps_gust = [
        "time,wind_gusts_10m_previous_day1,wind_gusts_10m_previous_day2",
        "2024-02-01T12:00,3.5,3.2",
        "2024-02-01T13:00,4.5,4.2",
        "2024-03-01T12:00,6.8,6.5",
        "2024-06-01T12:00,10.0,9.5",
        "2024-11-01T12:00,13.0,12.5",
        "2025-01-01T00:00,2.8,2.5",
        "2025-01-01T01:00,10.5,10.0",
        "2025-01-01T02:00,13.0,12.5",
    ]

    buoy_path = tmp_path / "c46181.csv"
    hrdps_path = tmp_path / "hrdps.csv"
    rdps_path = tmp_path / "rdps.csv"
    hrdps_gust_path = tmp_path / "hrdps_gust.csv"
    rdps_gust_path = tmp_path / "rdps_gust.csv"
    out_path = tmp_path / "wind_fix_backtest.json"

    buoy_path.write_text("\n".join(buoy_lines) + "\n", encoding="utf-8")
    hrdps_path.write_text("\n".join(hrdps_wind) + "\n", encoding="utf-8")
    rdps_path.write_text("\n".join(rdps_wind) + "\n", encoding="utf-8")
    hrdps_gust_path.write_text("\n".join(hrdps_gust) + "\n", encoding="utf-8")
    rdps_gust_path.write_text("\n".join(rdps_gust) + "\n", encoding="utf-8")

    wfbx.main(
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
    printed = capsys.readouterr().out
    assert "ASSUMED" in printed
    assert "winner" in printed.lower()

    report = json.loads(out_path.read_text(encoding="utf-8"))
    assert report["rows_sensor_dropped"] == 1
    assert report["anemometer_height_m"] == 5.0
    assert report["anemometer_height_assumed"] is True

    expected_inputs = {"hrdps_day1", "rdps_day1", "rdps_day2"}
    expected_methods = {"raw", "linear", "lookup", "qmap"}
    expected_bins = {"[0,4)", "[4,8)", "[8,12)", "[12,inf)"}
    expected_levels = {"light_to_moderate", "strong", "gale", "storm"}

    assert set(report["inputs"].keys()) == expected_inputs

    for input_key in expected_inputs:
        entry = report["inputs"][input_key]
        assert "wind" in entry
        assert "gust" in entry
        assert "winner" in entry
        assert entry["winner"]["method"] in expected_methods

        for var_name in ("wind", "gust"):
            block = entry[var_name]
            assert block["train_n"] == 4
            assert block["test_n"] == 3
            assert set(block["methods"].keys()) == expected_methods
            assert set(block["fitted"].keys()) == {"linear", "lookup", "qmap"}

            for method in expected_methods:
                m = block["methods"][method]
                assert m["overall"]["n"] == 3
                for k in ("mae_ms", "bias_ms", "rmse_ms", "mae_kt", "bias_kt", "rmse_kt"):
                    assert m["overall"][k] is not None
                assert set(m["by_buoy_bin"].keys()) == expected_bins
                assert set(m["levels"]["matrix"].keys()) == expected_levels
                for row_lvl in expected_levels:
                    assert set(m["levels"]["matrix"][row_lvl].keys()) == expected_levels
                assert 0.0 <= m["levels"]["exact_match_share"] <= 1.0
                assert "ge_20kt" in m["events"]
                assert set(m["events"]["ge_20kt"].keys()) >= {
                    "hits",
                    "misses",
                    "false_alarms",
                    "pod",
                    "far",
                    "csi",
                }
                if var_name == "gust":
                    assert "ge_34kt" in m["events"]

    # Verify buoy gust was height-corrected via to_10m(GSPD, 5).
    g10_expected = [wb.to_10m(4.5, 5.0), wb.to_10m(15.0, 5.0), wb.to_10m(18.0, 5.0)]
    raw_gust_fcst = [3.0, 12.0, 14.5]
    expected_raw_gust_bias = sum(f - b for f, b in zip(raw_gust_fcst, g10_expected)) / 3.0
    hrdps_raw_gust = report["inputs"]["hrdps_day1"]["gust"]["methods"]["raw"]
    assert hrdps_raw_gust["overall"]["bias_ms"] == pytest.approx(expected_raw_gust_bias, abs=1e-9)
