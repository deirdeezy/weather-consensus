"""Backtest wave lookup tables and wave estimates trained directly on forecast wind at buoy C46181.

Purpose:
W2 showed that forecast wind at buoy C46181 reads low relative to the buoy's
5 m to 10 m adjusted wind, causing measured-wind wave lookups to underpredict
in rough water. This script trains wave lookup tables, a linear wind-speed
correction, and JONSWAP fetches directly on matched forecast wind so the
models absorb forecast wind bias, then evaluates them on held-out buoy data.

Sources and downloads:
- Buoy CSV: data/cache/marine/c46181.csv
  DFO MEDS wave buoy archive via CIOOS Pacific ERDDAP, dataset DFO_MEDS_BUOYS,
  station C46181 (Nanakwa Shoal):
  https://data.cioospacific.ca/erddap/tabledap/DFO_MEDS_BUOYS.csv?STN_ID,time,Q_FLAG,latitude,longitude,VCAR,VWH,VTPK,WDIR,WSPD,GSPD,WDIR2,WSPD2&STN_ID=%22C46181%22&time%3E=2015-01-01
  Loaded and cleaned with wave_backtest.load (5 m to 10 m wind height
  correction, ASSUMED 5 m anemometer height).
- Forecast wind CSVs:
  - data/cache/marine/forecast_wind_gem_hrdps_continental.csv (ECCC HRDPS 2.5 km)
  - data/cache/marine/forecast_wind_gem_regional.csv (ECCC RDPS 10 km)
  Source: Open-Meteo Previous Runs API
  (https://open-meteo.com/en/docs/previous-runs-api), grid cells nearest the
  buoy (cell_selection=nearest), downloaded by the lead on 6 Dec 2026.
  Columns: time (UTC, "YYYY-MM-DDTHH:MM", hourly),
  wind_speed_10m_previous_day1, wind_direction_10m_previous_day1,
  wind_speed_10m_previous_day2, wind_direction_10m_previous_day2 (m/s, degrees
  FROM; empty cells mean missing). "previous_day1" is the value forecast about
  24 hours before the valid time, "previous_day2" about 48 hours before.
  Data start 19 Jan 2024. Model wind is already at 10 m: no height correction.

Fixed evaluation plan:
- Match buoy rows to the nearest forecast hour within 30 minutes when values
  are present (same rule as W2) for four wind inputs: hrdps day1, rdps day1,
  rdps day2, and blend day1 (same blend rule as W2).
- Split matched rows by buoy UTC time:
  TRAIN = 2024-01-19 to 2024-12-31; TEST = 2025-01-01 onward.
  Fit all forecast-wind methods on TRAIN only.
- Reference W1 measured-wind B1fix table and B0 median are trained on buoy
  rows 2015 to 2020 (5 m corrected wind, as in W1 and W2).
- Methods per wind input:
  1. F-B1fix: fit_lookup (median, min 20 rows, same fallbacks) keyed on
     forecast direction sector and forecast u10 bin.
  2. F-B1mean: same with mean.
  3. WC-B1fix: least-squares line buoy_u10 = a + b * forecast_u10 on TRAIN
     (all sectors together), floored at 0, fed into W1 measured-wind B1fix.
  4. F-jonswap: wave_backtest.fit fetch search for "jonswap" on TRAIN using
     forecast u10 and forecast sector.
  5. References on the same TEST rows: W2-B1fix (W1 measured-wind B1fix fed
     raw forecast wind), measured (buoy u10 into W1 B1fix), B0 (2015 to 2020
     median VWH).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/scripts"))

import wave_backtest as wb  # noqa: E402
import wave_forecast_backtest as wfb  # noqa: E402
from wxc.marine.waves import SECTORS, estimate, sector  # noqa: E402

DEFAULT_BUOY = wfb.DEFAULT_BUOY
DEFAULT_HRDPS = wfb.DEFAULT_HRDPS
DEFAULT_RDPS = wfb.DEFAULT_RDPS
DEFAULT_OUT = ROOT / "data" / "cache" / "marine" / "wave_forecast_table.json"

TRAIN_START_UTC = datetime(2024, 1, 19, 0, 0, tzinfo=timezone.utc)
TEST_START_UTC = datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc)

WIND_INPUTS = (
    ("hrdps_day1", "hrdps", "day1"),
    ("rdps_day1", "rdps", "day1"),
    ("rdps_day2", "rdps", "day2"),
    ("blend_day1", "blend", "day1"),
)
METHODS = (
    "F-B1fix",
    "F-B1mean",
    "WC-B1fix",
    "F-jonswap",
    "W2-B1fix",
    "measured",
    "B0",
)


def _row_fcst_sector(row: dict) -> str:
    if "fcst_sector" in row:
        return row["fcst_sector"]
    return sector(row["fcst_wdir"])


def _as_forecast_rows(matched: list[dict]) -> list[dict]:
    return [
        {
            "vwh": m["vwh"],
            "u10": m["fcst_u10"],
            "sector": _row_fcst_sector(m),
        }
        for m in matched
    ]


def split_rows(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Split rows by buoy UTC time into TRAIN (2024-01-19 to 2024-12-31) and TEST (2025-01-01 onward)."""
    train: list[dict] = []
    test: list[dict] = []
    for r in rows:
        dt = wfb._parse_utc(r["dt"] if "dt" in r else r["time"])
        if dt is None or dt < TRAIN_START_UTC:
            continue
        if dt < TEST_START_UTC:
            train.append(r)
        else:
            test.append(r)
    return train, test


def fit_wind_line(pairs: list[tuple[float, float]]) -> tuple[float, float]:
    """Fit least-squares line buoy_u10 = a + b * forecast_u10 from (forecast_u10, buoy_u10) pairs."""
    if not pairs:
        raise ValueError("Cannot fit wind line on empty data")
    n = len(pairs)
    mean_x = sum(x for x, _ in pairs) / n
    mean_y = sum(y for _, y in pairs) / n
    s_xx = sum((x - mean_x) ** 2 for x, _ in pairs)
    if s_xx == 0.0:
        return (mean_y, 0.0)
    s_xy = sum((x - mean_x) * (y - mean_y) for x, y in pairs)
    b = s_xy / s_xx
    a = mean_y - b * mean_x
    return (a, b)


def apply_wind_line(fcst_u10: float, a: float, b: float) -> float:
    """Apply linear wind speed correction a + b * fcst_u10, floored at 0."""
    return max(0.0, a + b * fcst_u10)


def fit_forecast_lookup(train_rows: list[dict], stat: str = "median"):
    """Fit wave_backtest.fit_lookup keyed on forecast u10 and forecast direction sector."""
    lookup = wb.fit_lookup(_as_forecast_rows(train_rows), stat=stat)

    def predict(row: dict) -> float:
        return lookup({"u10": row["fcst_u10"], "sector": _row_fcst_sector(row)})

    return predict


def _evaluate_input(
    model: str,
    lead: str,
    train_matched: list[dict],
    test_matched: list[dict],
    predict_w1_b1fix,
    predict_b0,
) -> dict:
    wind_line = None
    f_jonswap_fetches = None
    predictors: dict[str, object | None] = {method: None for method in METHODS}

    if train_matched:
        predictors["F-B1fix"] = fit_forecast_lookup(train_matched, stat="median")
        predictors["F-B1mean"] = fit_forecast_lookup(train_matched, stat="mean")

        a, b = fit_wind_line([(m["fcst_u10"], m["obs_u10"]) for m in train_matched])
        wind_line = {"a": a, "b": b}
        if predict_w1_b1fix is not None:
            predictors["WC-B1fix"] = lambda m, a=a, b=b: predict_w1_b1fix(
                {"u10": apply_wind_line(m["fcst_u10"], a, b), "sector": _row_fcst_sector(m)}
            )

        f_jonswap_fetches = wb.fit(_as_forecast_rows(train_matched), "jonswap")
        predictors["F-jonswap"] = lambda m, fetches=f_jonswap_fetches: estimate(
            m["fcst_u10"], m["fcst_wdir"], fetches, formula="jonswap"
        )

    if predict_w1_b1fix is not None:
        predictors["W2-B1fix"] = lambda m: predict_w1_b1fix(
            {"u10": m["fcst_u10"], "sector": _row_fcst_sector(m)}
        )
        predictors["measured"] = lambda m: predict_w1_b1fix(
            {"u10": m["obs_u10"], "sector": m["obs_sector"]}
        )
    if predict_b0 is not None:
        predictors["B0"] = predict_b0

    slices = {
        "all": test_matched,
        "u10_ge_8": [m for m in test_matched if m["obs_u10"] >= 8.0],
        "vwh_ge_05": [m for m in test_matched if m["vwh"] >= 0.5],
    }
    slice_results = {
        slice_key: {
            method: (
                wb.evaluate(slice_rows, predictors[method])
                if predictors[method] is not None
                else wb.evaluate([], lambda _r: 0.0)
            )
            for method in METHODS
        }
        for slice_key, slice_rows in slices.items()
    }
    return {
        "model": model,
        "lead": lead,
        "train_n": len(train_matched),
        "test_n": len(test_matched),
        "wind_line": wind_line,
        "f_jonswap_fetch_km": f_jonswap_fetches,
        "slices": slice_results,
    }


def _fmt(value: float | None, signed: bool = False) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.3f}" if signed else f"{value:.3f}"


def _print_report(report: dict) -> None:
    print("Buoy C46181 forecast-wind wave lookup table backtest")
    print("Buoy: DFO MEDS C46181 (5 m to 10 m anemometer correction, ASSUMED)")
    print("Forecast wind: Open-Meteo Previous Runs (HRDPS 2.5 km, RDPS 10 km, 10 m)")
    w1_years = report["w1_train_years"]
    print(f"W1 measured-wind table train: {w1_years[0]} to {w1_years[1]} (n={report['w1_train_n']})")
    if report["b0_median_vwh"] is not None:
        print(f"  B0 train median VWH (m): {report['b0_median_vwh']:.3f}")
    train_period = report["train_period"]
    print(
        f"Forecast split by buoy time: TRAIN {train_period[0]} to {train_period[1]} "
        f"(buoy n={report['train_buoy_n']}); TEST {report['test_start_date']} onward "
        f"(buoy n={report['test_buoy_n']})"
    )

    for input_key, _, _ in WIND_INPUTS:
        entry = report["results"][input_key]
        print()
        print(f"[{input_key}] train n={entry['train_n']}, test n={entry['test_n']}")
        wl = entry["wind_line"]
        if wl is not None:
            print(f"  WC-B1fix wind line: buoy_u10 = {wl['a']:+.4f} + {wl['b']:.4f} * fcst_u10")
        else:
            print("  WC-B1fix wind line: n/a")
        fmap = entry["f_jonswap_fetch_km"]
        if fmap is not None:
            parts = "  ".join(f"{sec}={fmap[sec]}" for sec in SECTORS)
            print(f"  F-jonswap fetch (km): {parts}")
        else:
            print("  F-jonswap fetch (km): n/a")
        print(f"  {'slice':<10} {'method':<10} {'n':>6} {'MAE':>7} {'bias':>7} {'RMSE':>7} {'<=0.2m':>7}")
        for slice_key, slice_label in wb.SLICE_LABELS:
            for method in METHODS:
                m = entry["slices"][slice_key][method]
                print(
                    f"  {slice_label:<10} {method:<10} {m['n']:>6d} "
                    f"{_fmt(m['mae']):>7} {_fmt(m['bias'], signed=True):>7} "
                    f"{_fmt(m['rmse']):>7} {_fmt(m['within_02']):>7}"
                )


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser(
        description="Backtest wave lookup tables keyed on forecast wind at buoy C46181."
    )
    parser.add_argument("--buoy", type=Path, default=DEFAULT_BUOY, help="Path to buoy C46181 CSV.")
    parser.add_argument("--hrdps", type=Path, default=DEFAULT_HRDPS, help="Path to HRDPS forecast wind CSV.")
    parser.add_argument("--rdps", type=Path, default=DEFAULT_RDPS, help="Path to RDPS forecast wind CSV.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Path to output JSON report.")
    args = parser.parse_args(argv)

    buoy_rows = wb.load(args.buoy)
    w1_train_rows = [r for r in buoy_rows if wb.TRAIN_START_YEAR <= r["year"] <= wb.TRAIN_END_YEAR]

    buoy_with_dt: list[dict] = []
    for r in buoy_rows:
        dt = wfb._parse_utc(r["time"])
        if dt is not None:
            buoy_with_dt.append({**r, "dt": dt})
    train_buoy_rows, test_buoy_rows = split_rows(buoy_with_dt)

    hrdps = wfb.load_forecast(args.hrdps)
    rdps = wfb.load_forecast(args.rdps)
    blend = wfb.build_blend_forecast(hrdps, rdps)
    forecasts = {"hrdps": hrdps, "rdps": rdps, "blend": blend}

    if w1_train_rows:
        b0, predict_b0, _ = wb.fit_baselines(w1_train_rows)
        predict_w1_b1fix = wb.fit_lookup(w1_train_rows, stat="median")
    else:
        b0 = None
        predict_b0 = None
        predict_w1_b1fix = None

    results: dict[str, dict] = {}
    for input_key, model, lead in WIND_INPUTS:
        fcst = forecasts[model]
        train_matched = wfb._match_rows(train_buoy_rows, fcst, lead)
        test_matched = wfb._match_rows(test_buoy_rows, fcst, lead)
        results[input_key] = _evaluate_input(
            model=model,
            lead=lead,
            train_matched=train_matched,
            test_matched=test_matched,
            predict_w1_b1fix=predict_w1_b1fix,
            predict_b0=predict_b0,
        )

    report = {
        "station": "C46181",
        "dataset": "DFO_MEDS_BUOYS",
        "forecast_source": "Open-Meteo Previous Runs API",
        "anemometer_height_m": wb.ANEMOMETER_HEIGHT_M,
        "anemometer_height_assumed": True,
        "max_match_minutes": wfb.MAX_MATCH_MINUTES,
        "w1_train_years": [wb.TRAIN_START_YEAR, wb.TRAIN_END_YEAR],
        "w1_train_n": len(w1_train_rows),
        "b0_median_vwh": b0,
        "train_period": ["2024-01-19", "2024-12-31"],
        "test_start_date": TEST_START_UTC.strftime("%Y-%m-%d"),
        "train_buoy_n": len(train_buoy_rows),
        "test_buoy_n": len(test_buoy_rows),
        "results": results,
    }

    _print_report(report)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    main()
