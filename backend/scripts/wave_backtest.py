"""Backtest fetch-limited wave height estimates against buoy C46181 (Nanakwa Shoal).

Download URL (DFO MEDS wave buoy archive via CIOOS Pacific ERDDAP):
https://data.cioospacific.ca/erddap/tabledap/DFO_MEDS_BUOYS.csv?STN_ID,time,Q_FLAG,latitude,longitude,VCAR,VWH,VTPK,WDIR,WSPD,GSPD,WDIR2,WSPD2&STN_ID=%22C46181%22&time%3E=2015-01-01

Fixed evaluation plan:
- Input CSV: data/cache/marine/c46181.csv (header row, units row, data rows).
- Clean: keep rows with numeric, finite VWH, WSPD, WDIR and WSPD <= 25 m/s.
- Wind height: 5 m anemometer height (ASSUMED, not confirmed), adjusted to 10 m
  via WMO log profile with Charnock roughness. Also reports no height correction
  and Q_FLAG == 1 only.
- Split: train on 2015 to 2020, evaluate on 2021 onward (held out).
- Fit one fetch per sector from {1, 2, 3, 5, 7, 10, 15, 20, 30, 40, 60} km by
  minimum MAE of VWH on Train, separately for CERC and JONSWAP.
- Compare against Train baselines B0 (overall median VWH) and B1 (median VWH by
  sector and 1 m/s u10 bin, falling back to all-sector bin median when < 20
  Train rows, then to B0).

Sensor check:
Buoy C46181 carries two anemometers (WSPD and WSPD2, m/s). WSPD read 0 from
April to September 2024 while WSPD2 read 4 to 5.5 m/s, and WSPD also read low
through 2023. When WSPD2 is present and finite, load() keeps the row only if
abs(WSPD - WSPD2) <= 2.0 m/s (sensor_check "agree") and drops it otherwise;
when WSPD2 is missing, the row is kept (sensor_check "single").
"""
from __future__ import annotations

import argparse
from bisect import bisect_left
import csv
from datetime import datetime
import json
import math
from pathlib import Path
from statistics import fmean, median
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc.marine.waves import SECTORS, cerc_deep, estimate, jonswap, sector, to_10m  # noqa: E402

DEFAULT_CSV = ROOT / "data" / "cache" / "marine" / "c46181.csv"
DEFAULT_OUT = ROOT / "data" / "cache" / "marine" / "wave_backtest.json"

ANEMOMETER_HEIGHT_M = 5.0
MAX_WSPD_MS = 25.0
SENSOR_AGREE_MS = 2.0
TRAIN_START_YEAR = 2015
TRAIN_END_YEAR = 2020
TEST_START_YEAR = 2021
FETCH_GRID_KM = (1, 2, 3, 5, 7, 10, 15, 20, 30, 40, 60)
MIN_BIN_ROWS = 20
METHODS = ("cerc", "jonswap", "B0", "B1", "B1fix", "B1mean")
SLICE_LABELS = (
    ("all", "all"),
    ("u10_ge_8", "u10>=8"),
    ("vwh_ge_05", "VWH>=0.5"),
)


def _parse_float(raw: str | None) -> float | None:
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        val = float(text)
    except ValueError:
        return None
    return val if math.isfinite(val) else None


def _parse_q_flag(raw: str | None) -> int | None:
    val = _parse_float(raw)
    return int(val) if val is not None else None


def _parse_year(raw: str | None) -> int | None:
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).year
    except ValueError:
        return None


def load(path: str | Path, stats: dict[str, int] | None = None) -> list[dict]:
    """Load and clean ERDDAP buoy CSV rows (skipping the units row)."""
    rows: list[dict] = []
    sensor_dropped = 0
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        next(reader, None)  # skip ERDDAP units row
        for raw in reader:
            vwh = _parse_float(raw.get("VWH"))
            wspd = _parse_float(raw.get("WSPD"))
            wdir = _parse_float(raw.get("WDIR"))
            year = _parse_year(raw.get("time"))
            if vwh is None or wspd is None or wdir is None or year is None:
                continue
            if wspd > MAX_WSPD_MS:
                continue
            wspd2 = _parse_float(raw.get("WSPD2"))
            if wspd2 is not None:
                if abs(wspd - wspd2) > SENSOR_AGREE_MS:
                    sensor_dropped += 1
                    continue
                sensor_check = "agree"
            else:
                sensor_check = "single"
            rows.append(
                {
                    "time": raw["time"].strip(),
                    "year": year,
                    "q_flag": _parse_q_flag(raw.get("Q_FLAG")),
                    "vwh": vwh,
                    "wspd": wspd,
                    "wspd2": wspd2,
                    "sensor_check": sensor_check,
                    "wdir": wdir,
                    "u10": to_10m(wspd, ANEMOMETER_HEIGHT_M),
                    "sector": sector(wdir),
                }
            )
    if stats is not None:
        stats["sensor_dropped"] = sensor_dropped
    return rows


def _formula_hm0(u10: float, fetch_km: float, formula: str) -> float:
    fetch_m = fetch_km * 1000.0
    if formula == "cerc":
        return cerc_deep(u10, fetch_m)[0]
    if formula == "jonswap":
        return jonswap(u10, fetch_m)
    raise ValueError(f"Unknown wave formula: {formula}")


def fit(rows: list[dict], formula: str) -> dict[str, int]:
    """Fit one fetch (km) per sector from FETCH_GRID_KM by minimum MAE on rows."""
    if formula not in ("cerc", "jonswap"):
        raise ValueError(f"Unknown wave formula: {formula}")
    by_sector: dict[str, list[dict]] = {name: [] for name in SECTORS}
    for r in rows:
        by_sector[r["sector"]].append(r)

    fitted: dict[str, int] = {}
    for name in SECTORS:
        subset = by_sector[name] or rows
        if not subset:
            fitted[name] = FETCH_GRID_KM[0]
            continue
        best_fetch = FETCH_GRID_KM[0]
        best_mae = float("inf")
        for f_km in FETCH_GRID_KM:
            mae = sum(abs(_formula_hm0(r["u10"], f_km, formula) - r["vwh"]) for r in subset) / len(subset)
            if mae < best_mae:
                best_mae = mae
                best_fetch = f_km
        fitted[name] = best_fetch
    return fitted


def fit_baselines(train_rows: list[dict]):
    """Fit B0 (Train median VWH) and B1 (sector + 1 m/s u10 bin median with fallback)."""
    b0 = float(median(r["vwh"] for r in train_rows))
    by_sec_bin: dict[tuple[str, int], list[float]] = {}
    by_bin: dict[int, list[float]] = {}
    for r in train_rows:
        b = int(math.floor(r["u10"]))
        by_sec_bin.setdefault((r["sector"], b), []).append(r["vwh"])
        by_bin.setdefault(b, []).append(r["vwh"])

    sec_bin_med = {k: float(median(v)) for k, v in by_sec_bin.items() if len(v) >= MIN_BIN_ROWS}
    bin_med = {k: float(median(v)) for k, v in by_bin.items() if len(v) >= MIN_BIN_ROWS}

    def predict_b0(_row: dict) -> float:
        return b0

    def predict_b1(row: dict) -> float:
        b = int(math.floor(row["u10"]))
        key = (row["sector"], b)
        if key in sec_bin_med:
            return sec_bin_med[key]
        if b in bin_med:
            return bin_med[b]
        return b0

    return b0, predict_b0, predict_b1


def fit_lookup(train_rows: list[dict], stat: str = "median"):
    """Fit sector + 1 m/s u10 bin lookup (median or mean) with nearest-lower-bin fallback."""
    if stat == "median":
        agg = median
    elif stat == "mean":
        agg = fmean
    else:
        raise ValueError(f"Unknown lookup stat: {stat}")

    b0 = float(median(r["vwh"] for r in train_rows))
    by_sec_bin: dict[tuple[str, int], list[float]] = {}
    by_bin: dict[int, list[float]] = {}
    for r in train_rows:
        b = int(math.floor(r["u10"]))
        by_sec_bin.setdefault((r["sector"], b), []).append(r["vwh"])
        by_bin.setdefault(b, []).append(r["vwh"])

    sec_bin_val = {k: float(agg(v)) for k, v in by_sec_bin.items() if len(v) >= MIN_BIN_ROWS}
    bin_val = {k: float(agg(v)) for k, v in by_bin.items() if len(v) >= MIN_BIN_ROWS}
    populated_bins = sorted(bin_val)

    def predict(row: dict) -> float:
        b = int(math.floor(row["u10"]))
        key = (row["sector"], b)
        if key in sec_bin_val:
            return sec_bin_val[key]
        if b in bin_val:
            return bin_val[b]
        idx = bisect_left(populated_bins, b)
        if idx > 0:
            return bin_val[populated_bins[idx - 1]]
        return b0

    return predict


def evaluate(rows: list[dict], predict) -> dict:
    """Compute n, MAE, bias (estimate minus observed), RMSE, and share within 0.2 m."""
    n = len(rows)
    if n == 0:
        return {"n": 0, "mae": None, "bias": None, "rmse": None, "within_02": None}
    errs = [predict(r) - r["vwh"] for r in rows]
    mae = sum(abs(e) for e in errs) / n
    bias = sum(errs) / n
    rmse = math.sqrt(sum(e * e for e in errs) / n)
    within_02 = sum(1 for e in errs if abs(e) <= 0.2 + 1e-12) / n
    return {"n": n, "mae": mae, "bias": bias, "rmse": rmse, "within_02": within_02}


def _run_variant(rows: list[dict], label: str, height_corrected: bool) -> dict:
    if height_corrected:
        adjusted = rows
    else:
        adjusted = [{**r, "u10": r["wspd"]} for r in rows]

    train = [r for r in adjusted if TRAIN_START_YEAR <= r["year"] <= TRAIN_END_YEAR]
    test = [r for r in adjusted if r["year"] >= TEST_START_YEAR]

    if not train:
        empty = {m: evaluate([], lambda _r: 0.0) for m in METHODS}
        return {
            "label": label,
            "height_corrected": height_corrected,
            "train_n": 0,
            "test_n": len(test),
            "fitted_fetch_km": {"cerc": None, "jonswap": None},
            "b0_median_vwh": None,
            "test": {key: dict(empty) for key, _ in SLICE_LABELS},
        }

    fetches = {
        "cerc": fit(train, "cerc"),
        "jonswap": fit(train, "jonswap"),
    }
    b0, predict_b0, predict_b1 = fit_baselines(train)
    predict_b1fix = fit_lookup(train, stat="median")
    predict_b1mean = fit_lookup(train, stat="mean")
    predictors = {
        "cerc": lambda r: estimate(r["u10"], r["wdir"], fetches["cerc"], formula="cerc"),
        "jonswap": lambda r: estimate(r["u10"], r["wdir"], fetches["jonswap"], formula="jonswap"),
        "B0": predict_b0,
        "B1": predict_b1,
        "B1fix": predict_b1fix,
        "B1mean": predict_b1mean,
    }
    slices = {
        "all": test,
        "u10_ge_8": [r for r in test if r["u10"] >= 8.0],
        "vwh_ge_05": [r for r in test if r["vwh"] >= 0.5],
    }
    test_results = {
        slice_key: {method: evaluate(slice_rows, predictors[method]) for method in METHODS}
        for slice_key, slice_rows in slices.items()
    }
    return {
        "label": label,
        "height_corrected": height_corrected,
        "train_n": len(train),
        "test_n": len(test),
        "fitted_fetch_km": fetches,
        "b0_median_vwh": b0,
        "test": test_results,
    }


def _fmt(value: float | None, signed: bool = False) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.3f}" if signed else f"{value:.3f}"


def _print_report(report: dict) -> None:
    print("Buoy C46181 wave backtest (DFO MEDS via CIOOS Pacific ERDDAP)")
    print("Anemometer height: 5 m (ASSUMED, not confirmed)")
    print(f"Split: train {TRAIN_START_YEAR} to {TRAIN_END_YEAR}, test {TEST_START_YEAR} onward")
    print(
        f"Rows loaded after cleaning: {report['rows_loaded']} "
        f"(dropped by sensor check: {report['rows_sensor_dropped']})"
    )
    for variant in report["variants"].values():
        print()
        print(f"[{variant['label']}] train n={variant['train_n']}, test n={variant['test_n']}")
        fetches = variant["fitted_fetch_km"]
        if fetches["cerc"] is not None:
            for formula in ("cerc", "jonswap"):
                fmap = fetches[formula]
                parts = "  ".join(f"{sec}={fmap[sec]}" for sec in SECTORS)
                print(f"  fitted fetch (km) {formula:<7}  {parts}")
        if variant["b0_median_vwh"] is not None:
            print(f"  B0 train median VWH (m): {variant['b0_median_vwh']:.3f}")
        print(f"  {'slice':<10} {'method':<8} {'n':>6} {'MAE':>7} {'bias':>7} {'RMSE':>7} {'<=0.2m':>7}")
        for slice_key, slice_label in SLICE_LABELS:
            for method in METHODS:
                m = variant["test"][slice_key][method]
                print(
                    f"  {slice_label:<10} {method:<8} {m['n']:>6d} "
                    f"{_fmt(m['mae']):>7} {_fmt(m['bias'], signed=True):>7} "
                    f"{_fmt(m['rmse']):>7} {_fmt(m['within_02']):>7}"
                )


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser(description="Backtest Douglas Channel wave height estimates on buoy C46181.")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="Path to ERDDAP C46181 CSV file.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Path to output JSON report.")
    args = parser.parse_args(argv)

    load_stats: dict[str, int] = {}
    rows = load(args.csv, stats=load_stats)
    flag1_rows = [r for r in rows if r["q_flag"] == 1]

    report = {
        "station": "C46181",
        "dataset": "DFO_MEDS_BUOYS",
        "anemometer_height_m": ANEMOMETER_HEIGHT_M,
        "anemometer_height_assumed": True,
        "max_wspd_ms": MAX_WSPD_MS,
        "sensor_agree_ms": SENSOR_AGREE_MS,
        "train_years": [TRAIN_START_YEAR, TRAIN_END_YEAR],
        "test_start_year": TEST_START_YEAR,
        "fetch_grid_km": list(FETCH_GRID_KM),
        "rows_loaded": len(rows),
        "rows_sensor_dropped": load_stats["sensor_dropped"],
        "rows_flag1": len(flag1_rows),
        "variants": {
            "all_flags_5m": _run_variant(rows, "All Q_FLAG, 5 m to 10 m (ASSUMED)", height_corrected=True),
            "flag1_only_5m": _run_variant(flag1_rows, "Q_FLAG 1 only, 5 m to 10 m (ASSUMED)", height_corrected=True),
            "all_flags_no_height_correction": _run_variant(
                rows, "All Q_FLAG, no height correction", height_corrected=False
            ),
        },
    }

    _print_report(report)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    main()
