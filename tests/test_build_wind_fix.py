"""Tests for backend/scripts/build_wind_fix.py (WF1 Part 1)."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/scripts"))

import build_wind_fix as bwf  # noqa: E402
import wave_backtest as wb  # noqa: E402
import wave_forecast_backtest as wfb  # noqa: E402
import wind_fix_backtest as wfbx  # noqa: E402
from wxc.marine import wind_fix  # noqa: E402


def _assert_all_floats_two_decimals_and_finite(obj: Any, path: str = "$") -> None:
    if isinstance(obj, bool) or obj is None or isinstance(obj, (int, str)):
        return
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float at {path}: {obj}"
        assert round(obj, 2) == obj, f"Float has more than 2 decimals at {path}: {obj}"
        return
    if isinstance(obj, list):
        for idx, item in enumerate(obj):
            _assert_all_floats_two_decimals_and_finite(item, f"{path}[{idx}]")
        return
    if isinstance(obj, dict):
        for key, val in obj.items():
            _assert_all_floats_two_decimals_and_finite(val, f"{path}.{key}")
        return
    raise AssertionError(f"Unexpected JSON type at {path}: {type(obj)}")


def _write_synthetic_csvs(tmp_path: Path) -> tuple[Path, Path, Path]:
    # 24 clean rows from 2024-02-01 to 2025-02-01 (enough to populate lookup bin 5 with >= 20 rows),
    # plus 1 pre-start row (2024-01-18) and 1 sensor disagreement row (dropped).
    buoy_lines = [
        "STN_ID,time,Q_FLAG,latitude,longitude,VCAR,VWH,VTPK,WDIR,WSPD,GSPD,WDIR2,WSPD2",
        ",UTC,,degrees_north,degrees_east,m,m,s,degrees_true,m s-1,m s-1,degrees_true,m s-1",
        # Before default --start 2024-01-19: must be excluded.
        "C46181,2024-01-18T23:39:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,7.0,9.0,200,7.0",
        # Sensor disagreement (|0.0 - 5.0| > 2.0): must be dropped.
        "C46181,2024-02-01T00:39:00Z,1,53.83,-128.83,0.2,0.2,2.1,15,0.0,1.0,15,5.0",
    ]
    hrdps_lines = [
        "time,wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,"
        "wind_speed_10m_previous_day2,wind_direction_10m_previous_day2",
    ]
    rdps_lines = [
        "time,wind_speed_10m_previous_day1,wind_direction_10m_previous_day1,"
        "wind_speed_10m_previous_day2,wind_direction_10m_previous_day2",
    ]

    # 20 clean hours in Feb 2024 in forecast bin 5 (so rdps_day2 lookup populates bin 5).
    for hour in range(1, 21):
        day = 2 + (hour // 24)
        hh = hour % 24
        buoy_t = f"2024-02-{day:02d}T{hh:02d}:05:00Z"
        fcst_t = f"2024-02-{day:02d}T{hh:02d}:00"
        wspd = 6.5 + (hour % 3) * 0.5
        buoy_lines.append(
            f"C46181,{buoy_t},1,53.83,-128.83,0.6,0.6,3.0,200,{wspd:.1f},{wspd + 3.0:.1f},200,{wspd + 0.1:.1f}"
        )
        hrdps_lines.append(f"{fcst_t},5.4,200,,")
        rdps_lines.append(f"{fcst_t},5.2,200,5.3,200")

    # 4 stronger/varied clean hours spanning mid-2024 to early 2025 (including >= 20 kt strong wind).
    extra = [
        ("2024-06-01T12:05:00Z", "2024-06-01T12:00", 20, 3.0, 2.2, 2.0, 1.8),
        ("2024-11-15T12:05:00Z", "2024-11-15T12:00", 200, 11.0, 8.5, 7.8, 7.2),
        ("2025-01-10T12:05:00Z", "2025-01-10T12:00", 205, 13.0, 10.2, 9.5, 8.8),
        ("2025-02-01T12:05:00Z", "2025-02-01T12:00", 15, 4.0, 3.2, 3.0, 2.8),
    ]
    for buoy_t, fcst_t, wdir, wspd, h1, r1, r2 in extra:
        buoy_lines.append(
            f"C46181,{buoy_t},1,53.83,-128.83,1.0,1.0,3.8,{wdir},{wspd:.1f},NaN,{wdir},{wspd:.1f}"
        )
        hrdps_lines.append(f"{fcst_t},{h1:.1f},{wdir},,")
        rdps_lines.append(f"{fcst_t},{r1:.1f},{wdir},{r2:.1f},{wdir}")

    buoy_path = tmp_path / "c46181.csv"
    hrdps_path = tmp_path / "hrdps.csv"
    rdps_path = tmp_path / "rdps.csv"
    buoy_path.write_text("\n".join(buoy_lines) + "\n", encoding="utf-8")
    hrdps_path.write_text("\n".join(hrdps_lines) + "\n", encoding="utf-8")
    rdps_path.write_text("\n".join(rdps_lines) + "\n", encoding="utf-8")
    return buoy_path, hrdps_path, rdps_path


def test_builder_writes_valid_sorted_json_and_reproduces_fit(tmp_path, capsys):
    buoy_path, hrdps_path, rdps_path = _write_synthetic_csvs(tmp_path)
    out_path = tmp_path / "douglas-channel-wind-fix.json"

    built = bwf.main(
        [
            "--buoy",
            str(buoy_path),
            "--hrdps",
            str(hrdps_path),
            "--rdps",
            str(rdps_path),
            "--out",
            str(out_path),
            "--start",
            "2024-01-19",
        ]
    )

    assert out_path.exists()
    raw_text = out_path.read_text(encoding="utf-8")
    assert "NaN" not in raw_text
    assert "Infinity" not in raw_text

    saved = json.loads(raw_text)
    assert raw_text == json.dumps(saved, indent=2, sort_keys=True, allow_nan=False) + "\n"
    _assert_all_floats_two_decimals_and_finite(saved)

    assert saved["version"] == 1
    assert saved["place"] == "douglas-channel"
    assert saved["buoy"] == "C46181"
    assert saved["anemometer_height_m_assumed"] == 5
    assert saved["units"] == "m/s"
    assert saved["fit_start"] == "2024-02-02T01:05:00Z"
    assert saved["fit_end"] == "2025-02-01T12:05:00Z"
    assert saved["test_note"] == bwf.TEST_NOTE

    expected_methods = {
        "hrdps_day1": "qmap",
        "rdps_day1": "qmap",
        "rdps_day2": "qmap",
    }
    assert set(saved["inputs"].keys()) == set(expected_methods.keys())
    for input_key, method in expected_methods.items():
        entry = saved["inputs"][input_key]
        assert entry["method"] == method
        assert entry["n"] == 24
        assert isinstance(entry["table"], dict)

    # Recompute direct in-memory fits using wind_fix_backtest helpers and verify apply_* agrees.
    buoy_rows = [
        {**r, "dt": wfb._parse_utc(r["time"])}
        for r in wb.load(buoy_path)
        if wfb._parse_utc(r["time"]) >= wfb._parse_utc("2024-01-19T00:00:00Z")
    ]
    forecasts = {
        "hrdps": wfb.load_forecast(hrdps_path),
        "rdps": wfb.load_forecast(rdps_path),
    }
    probes = [(1.5, 20.0), (5.3, 200.0), (8.2, 200.0), (14.0, 205.0)]

    for input_key, model, lead in wfbx.WIND_INPUTS:
        matched = wfbx._match_series(buoy_rows, forecasts[model], lead, obs_key="u10")
        rows = [(m["fcst"], m["wdir"], m["obs"]) for m in matched]
        method = expected_methods[input_key]
        saved_table = saved["inputs"][input_key]["table"]
        built_table = built["inputs"][input_key]["table"]

        if method == "qmap":
            in_mem = wind_fix.fit_qmap(rows)
            for spd, wdir in probes:
                from_saved = wind_fix.apply_qmap(saved_table, spd, wdir)
                from_built = wind_fix.apply_qmap(built_table, spd, wdir)
                from_direct = wind_fix.apply_qmap(in_mem, spd, wdir)
                assert from_saved == pytest.approx(from_built, abs=1e-12)
                assert from_saved == pytest.approx(from_direct, abs=0.02)
        else:
            in_mem = wind_fix.fit_lookup(rows)
            for spd, wdir in probes:
                from_saved = wind_fix.apply_lookup(saved_table, spd, wdir)
                from_built = wind_fix.apply_lookup(built_table, spd, wdir)
                from_direct = wind_fix.apply_lookup(in_mem, spd, wdir)
                assert from_saved == pytest.approx(from_built, abs=1e-12)
                assert from_saved == pytest.approx(from_direct, abs=1e-12)

    printed = capsys.readouterr().out
    assert "IN-SAMPLE" in printed
    assert "ASSUMED" in printed
    for input_key in expected_methods:
        assert input_key in printed


def test_builder_honors_start_and_end_bounds(tmp_path):
    buoy_path, hrdps_path, rdps_path = _write_synthetic_csvs(tmp_path)
    out_path = tmp_path / "bounded.json"

    saved = bwf.main(
        [
            "--buoy",
            str(buoy_path),
            "--hrdps",
            str(hrdps_path),
            "--rdps",
            str(rdps_path),
            "--out",
            str(out_path),
            "--start",
            "2024-06-01",
            "--end",
            "2024-12-31",
        ]
    )

    assert saved["fit_start"] == "2024-06-01T12:05:00Z"
    assert saved["fit_end"] == "2024-11-15T12:05:00Z"
    for input_key in ("hrdps_day1", "rdps_day1", "rdps_day2"):
        assert saved["inputs"][input_key]["n"] == 2


def test_shipped_wind_fix_never_drops_as_forecast_rises():
    """Safety: a stronger forecast must never give a weaker corrected wind (lead, 10 Dec 2026)."""
    import json
    from pathlib import Path
    from wxc.marine import wind_fix as wf
    path = Path(__file__).resolve().parents[1] / "config" / "marine" / "douglas-channel-wind-fix.json"
    doc = json.loads(path.read_text())
    for key, entry in doc["inputs"].items():
        apply = wf.apply_qmap if entry["method"] == "qmap" else wf.apply_lookup
        for direction in range(0, 360, 5):
            prev = -1.0
            for i in range(0, 400):
                y = apply(entry["table"], i * 0.1, direction)
                assert y >= prev - 1e-9, (key, direction, i * 0.1, prev, y)
                assert y >= 0
                prev = y
