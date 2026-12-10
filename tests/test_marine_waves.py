"""Tests for Douglas Channel fetch-limited wave estimates and buoy backtest."""
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/scripts"))

from wxc.marine import waves as w  # noqa: E402
import wave_backtest as wb  # noqa: E402

ALLOWED_FETCH_KM = {1, 2, 3, 5, 7, 10, 15, 20, 30, 40, 60}


def test_cerc_deep_reference_case():
    hm0, tp = w.cerc_deep(12, 8000)
    assert hm0 == pytest.approx(0.7248, abs=0.001)
    assert tp == pytest.approx(3.281, abs=0.01)


def test_fully_developed_sea_cap():
    hm0, _ = w.cerc_deep(10, 1e9)
    assert hm0 == 2.46
    assert w.jonswap(10, 1e9) == 2.46


def test_jonswap_reference_case():
    assert w.jonswap(12, 8000) == pytest.approx(0.5483, abs=0.001)


def test_to_10m_wind_height_adjustment():
    assert w.to_10m(10, 5) == pytest.approx(10.719, abs=0.01)
    assert w.to_10m(3, 5) == pytest.approx(3.165, abs=0.01)
    assert w.to_10m(7, 10) == pytest.approx(7.0, abs=1e-6)


@pytest.mark.parametrize(
    ("deg", "expected"),
    [
        (150, "inflow"),
        (284.9, "inflow"),
        (285, "cross"),
        (330, "outflow"),
        (0, "outflow"),
        (359.9, "outflow"),
        (75, "cross"),
        (100, "cross"),
        (360, "outflow"),
    ],
)
def test_sector_boundaries(deg, expected):
    assert w.sector(deg) == expected


def test_zero_and_negative_inputs_return_zero():
    assert w.to_10m(0, 5) == 0.0
    assert w.to_10m(-4, 5) == 0.0
    assert w.cerc_deep(0, 8000) == (0.0, 0.0)
    assert w.cerc_deep(-5, 8000) == (0.0, 0.0)
    assert w.cerc_deep(10, 0) == (0.0, 0.0)
    assert w.cerc_deep(10, -100) == (0.0, 0.0)
    assert w.jonswap(0, 8000) == 0.0
    assert w.jonswap(-5, 8000) == 0.0
    assert w.jonswap(10, 0) == 0.0
    assert w.jonswap(10, -100) == 0.0
    fetch_km = {"inflow": 10, "outflow": 10, "cross": 2}
    assert w.estimate(0, 200, fetch_km) == 0.0
    assert w.estimate(-3, 200, fetch_km, formula="jonswap") == 0.0
    assert w.estimate(10, 200, {"inflow": 0, "outflow": 10, "cross": 2}) == 0.0


SYNTHETIC_CSV = "\n".join(
    [
        "STN_ID,time,Q_FLAG,latitude,longitude,VCAR,VWH,VTPK,WDIR,WSPD,GSPD,WDIR2,WSPD2",
        ",UTC,,degrees_north,degrees_east,m,m,s,degrees_true,m s-1,m s-1,degrees_true,m s-1",
        # Train rows (2019): inflow, outflow, cross, plus flag 4
        "C46181,2019-06-01T00:00:00Z,1,53.83,-128.83,0.7,0.7,3.3,200,11.0,13.0,NaN,NaN",
        "C46181,2019-06-01T01:00:00Z,4,53.83,-128.83,0.4,0.4,2.8,210,7.5,9.0,NaN,NaN",
        "C46181,2019-06-01T02:00:00Z,1,53.83,-128.83,0.6,0.6,3.1,10,9.5,11.0,NaN,NaN",
        "C46181,2019-06-01T03:00:00Z,1,53.83,-128.83,0.3,0.3,2.5,350,5.5,7.0,NaN,NaN",
        "C46181,2019-06-01T04:00:00Z,1,53.83,-128.83,0.2,0.2,2.1,100,6.0,7.5,NaN,NaN",
        "C46181,2019-06-01T05:00:00Z,4,53.83,-128.83,0.3,0.3,2.3,290,8.5,10.0,NaN,NaN",
        # Bad rows that must be dropped by load()
        "C46181,2019-06-01T06:00:00Z,1,53.83,-128.83,NaN,NaN,2.5,200,8.0,9.5,NaN,NaN",
        "C46181,2022-06-01T00:00:00Z,1,53.83,-128.83,1.5,1.5,4.0,200,30.0,35.0,NaN,NaN",
        # Test rows (2022): inflow, outflow, cross, covering u10 >= 8 and VWH >= 0.5
        "C46181,2022-06-01T01:00:00Z,1,53.83,-128.83,0.8,0.8,3.4,205,11.5,14.0,NaN,NaN",
        "C46181,2022-06-01T02:00:00Z,4,53.83,-128.83,0.5,0.5,3.0,220,8.0,9.5,NaN,NaN",
        "C46181,2022-06-01T03:00:00Z,1,53.83,-128.83,0.6,0.6,3.2,20,9.0,11.0,NaN,NaN",
        "C46181,2022-06-01T04:00:00Z,1,53.83,-128.83,0.2,0.2,2.2,110,5.0,6.5,NaN,NaN",
    ]
)


def test_wave_backtest_load_fit_evaluate_and_main(tmp_path, capsys):
    csv_path = tmp_path / "c46181.csv"
    out_path = tmp_path / "wave_backtest.json"
    csv_path.write_text(SYNTHETIC_CSV + "\n")

    rows = wb.load(csv_path)
    assert len(rows) == 10
    assert all(r["wspd"] <= 25.0 for r in rows)

    train = [r for r in rows if 2015 <= r["year"] <= 2020]
    assert len(train) == 6
    for formula in ("cerc", "jonswap"):
        fitted = wb.fit(train, formula)
        assert set(fitted.keys()) == {"inflow", "outflow", "cross"}
        assert all(v in ALLOWED_FETCH_KM for v in fitted.values())

    # Hand-checked arithmetic on 4 rows:
    # obs:  [0.2, 0.5, 1.0, 0.6]
    # pred: [0.3, 0.3, 0.6, 0.8]
    # errs: [+0.1, -0.2, -0.4, +0.2]
    # mae = 0.9 / 4 = 0.225, bias = -0.3 / 4 = -0.075,
    # rmse = sqrt(0.25 / 4) = 0.25, within_02 = 3 / 4 = 0.75
    sample_rows = [
        {"vwh": 0.2, "pred": 0.3},
        {"vwh": 0.5, "pred": 0.3},
        {"vwh": 1.0, "pred": 0.6},
        {"vwh": 0.6, "pred": 0.8},
    ]
    metrics = wb.evaluate(sample_rows, lambda r: r["pred"])
    assert metrics["n"] == 4
    assert metrics["mae"] == pytest.approx(0.225, abs=1e-12)
    assert metrics["bias"] == pytest.approx(-0.075, abs=1e-12)
    assert metrics["rmse"] == pytest.approx(0.25, abs=1e-12)
    assert metrics["within_02"] == pytest.approx(0.75, abs=1e-12)

    wb.main(["--csv", str(csv_path), "--out", str(out_path)])
    assert out_path.exists()
    printed = capsys.readouterr().out
    assert "ASSUMED" in printed

    report = json.loads(out_path.read_text())
    assert report["anemometer_height_m"] == 5.0
    assert report["anemometer_height_assumed"] is True
    for variant_key in ("all_flags_5m", "flag1_only_5m", "all_flags_no_height_correction"):
        variant = report["variants"][variant_key]
        assert set(variant["fitted_fetch_km"]["cerc"].keys()) == {"inflow", "outflow", "cross"}
        assert set(variant["fitted_fetch_km"]["jonswap"].keys()) == {"inflow", "outflow", "cross"}
        for slice_key in ("all", "u10_ge_8", "vwh_ge_05"):
            for method in ("cerc", "jonswap", "B0", "B1"):
                m = variant["test"][slice_key][method]
                assert set(m.keys()) == {"n", "mae", "bias", "rmse", "within_02"}


def test_b1_fallback_thresholds():
    # Bin 10: 20 inflow rows (vwh=1.0) and 5 outflow rows (vwh=0.5) -> all-sector bin 10 has 25 rows (median=1.0)
    # Bin 6: 12 inflow rows (vwh=0.4) and 10 outflow rows (vwh=0.6) -> all-sector bin 6 has 22 rows (median=0.4)
    # Bin 2: 3 cross rows (vwh=0.1) -> under 20 overall, falls back to B0
    train = (
        [{"sector": "inflow", "u10": 10.2, "vwh": 1.0} for _ in range(20)]
        + [{"sector": "outflow", "u10": 10.4, "vwh": 0.5} for _ in range(5)]
        + [{"sector": "inflow", "u10": 6.1, "vwh": 0.4} for _ in range(12)]
        + [{"sector": "outflow", "u10": 6.8, "vwh": 0.6} for _ in range(10)]
        + [{"sector": "cross", "u10": 2.3, "vwh": 0.1} for _ in range(3)]
    )
    b0, predict_b0, predict_b1 = wb.fit_baselines(train)
    assert predict_b0({"sector": "cross", "u10": 2.0}) == b0
    # Sector + bin has 20 rows -> uses sector + bin median
    assert predict_b1({"sector": "inflow", "u10": 10.9}) == 1.0
    # Sector + bin has 10 rows (< 20), all-sector bin 6 has 22 rows (12x 0.4, 10x 0.6 -> median 0.4)
    assert predict_b1({"sector": "outflow", "u10": 6.2}) == 0.4
    # All-sector bin 2 has 3 rows (< 20) -> falls back to B0
    assert predict_b1({"sector": "cross", "u10": 2.5}) == b0


def test_load_drops_failed_wind_sensor_rows(tmp_path):
    assert wb.SENSOR_AGREE_MS == 2.0
    csv_lines = [
        "STN_ID,time,Q_FLAG,latitude,longitude,VCAR,VWH,VTPK,WDIR,WSPD,GSPD,WDIR2,WSPD2",
        ",UTC,,degrees_north,degrees_east,m,m,s,degrees_true,m s-1,m s-1,degrees_true,m s-1",
        # 1. WSPD 0.0, WSPD2 4.5: dropped
        "C46181,2024-05-01T00:00:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,0.0,0.5,200,4.5",
        # 2. WSPD 5.0, WSPD2 6.9: kept, sensor_check "agree"
        "C46181,2024-05-01T01:00:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,5.0,6.0,200,6.9",
        # 3. WSPD 5.0, WSPD2 7.1: dropped
        "C46181,2024-05-01T02:00:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,5.0,6.0,200,7.1",
        # 4a. WSPD 5.0, WSPD2 empty: kept, sensor_check "single"
        "C46181,2024-05-01T03:00:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,5.0,6.0,NaN,",
        # 4b. WSPD 5.0, WSPD2 NaN: kept, sensor_check "single"
        "C46181,2024-05-01T04:00:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,5.0,6.0,NaN,NaN",
    ]
    csv_path = tmp_path / "sensor_check.csv"
    csv_path.write_text("\n".join(csv_lines) + "\n", encoding="utf-8")

    rows = wb.load(csv_path)
    assert [r["time"] for r in rows] == [
        "2024-05-01T01:00:00Z",
        "2024-05-01T03:00:00Z",
        "2024-05-01T04:00:00Z",
    ]
    assert rows[0]["wspd2"] == pytest.approx(6.9)
    assert rows[0]["sensor_check"] == "agree"
    assert rows[1]["wspd2"] is None
    assert rows[1]["sensor_check"] == "single"
    assert rows[2]["wspd2"] is None
    assert rows[2]["sensor_check"] == "single"


def test_load_missing_wspd2_column_keeps_rows_as_single(tmp_path):
    csv_lines = [
        "STN_ID,time,Q_FLAG,latitude,longitude,VCAR,VWH,VTPK,WDIR,WSPD,GSPD",
        ",UTC,,degrees_north,degrees_east,m,m,s,degrees_true,m s-1,m s-1",
        "C46181,2024-05-01T00:00:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,5.0,6.0",
    ]
    csv_path = tmp_path / "no_wspd2.csv"
    csv_path.write_text("\n".join(csv_lines) + "\n", encoding="utf-8")

    rows = wb.load(csv_path)
    assert len(rows) == 1
    assert rows[0]["wspd2"] is None
    assert rows[0]["sensor_check"] == "single"


def test_main_prints_sensor_dropped_count(tmp_path, capsys):
    csv_lines = [
        "STN_ID,time,Q_FLAG,latitude,longitude,VCAR,VWH,VTPK,WDIR,WSPD,GSPD,WDIR2,WSPD2",
        ",UTC,,degrees_north,degrees_east,m,m,s,degrees_true,m s-1,m s-1,degrees_true,m s-1",
        "C46181,2019-06-01T00:00:00Z,1,53.83,-128.83,0.6,0.6,3.0,200,8.0,10.0,200,8.5",
        "C46181,2024-05-01T00:00:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,0.0,0.5,200,4.5",
        "C46181,2024-05-01T01:00:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,5.0,6.0,200,7.1",
        "C46181,2024-05-01T02:00:00Z,1,53.83,-128.83,0.4,0.4,2.8,200,5.0,6.0,NaN,NaN",
    ]
    csv_path = tmp_path / "c46181.csv"
    out_path = tmp_path / "wave_backtest.json"
    csv_path.write_text("\n".join(csv_lines) + "\n", encoding="utf-8")

    wb.main(["--csv", str(csv_path), "--out", str(out_path)])
    printed = capsys.readouterr().out
    assert "Rows loaded after cleaning: 2" in printed
    assert "2" in printed.split("Rows loaded after cleaning: 2", 1)[1].splitlines()[0]
    assert "sensor" in printed.lower()
