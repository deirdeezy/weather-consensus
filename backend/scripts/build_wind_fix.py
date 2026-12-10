"""Build the fitted Douglas Channel wind-correction JSON from buoy C46181 history.

Uses the fixed methods picked by W5's pre-registered backtest (train 2024,
test 2025 onward):
- hrdps_day1: qmap
- rdps_day1: qmap
- rdps_day2: qmap (pre-registered winner was lookup by 0.021 CSI; lead rejected it 10 Dec 2026 because its table drops as forecast wind rises in 1,683 of 28,800 checked points; qmap: POD 0.63 vs 0.59, bias at buoy 12+ m/s -1.43 vs -2.38)

Data loading, sensor agreement check, 5 m (ASSUMED) to 10 m buoy wind
adjustment, and 30-minute forecast matching are reused directly from
wind_fix_backtest.py, wave_backtest.py, and wave_forecast_backtest.py.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import math
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/scripts"))

import wave_backtest as wb  # noqa: E402
import wave_forecast_backtest as wfb  # noqa: E402
import wind_fix_backtest as wfbx  # noqa: E402
from wxc.marine import wind_fix  # noqa: E402

DEFAULT_BUOY = wfbx.DEFAULT_BUOY
DEFAULT_HRDPS = wfbx.DEFAULT_HRDPS
DEFAULT_RDPS = wfbx.DEFAULT_RDPS
DEFAULT_OUT = ROOT / "config" / "marine" / "douglas-channel-wind-fix.json"
DEFAULT_START = "2024-01-19"

TEST_NOTE = "methods from the W5 backtest (train 2024, test 2025 on): qmap for all three; rdps_day2 pre-registered winner lookup rejected because it was not monotonic"

FIXED_METHODS: dict[str, str] = {
    "hrdps_day1": "qmap",
    "rdps_day1": "qmap",
    "rdps_day2": "qmap",
}


def fit_fixed_method(rows: list[tuple[float, float, float]], method: str) -> dict[str, Any]:
    """Fit a fixed wind-correction method ('qmap' or 'lookup') on (fcst, wdir, buoy) rows."""
    if method == "qmap":
        return wind_fix.fit_qmap(rows)
    if method == "lookup":
        return wind_fix.fit_lookup(rows)
    raise ValueError(f"Unsupported fixed method: {method}")


def apply_fixed_method(table: dict[str, Any], method: str, speed: float, direction: float) -> float:
    """Apply a fitted fixed wind-correction table ('qmap' or 'lookup')."""
    if method == "qmap":
        return wind_fix.apply_qmap(table, speed, direction)
    if method == "lookup":
        return wind_fix.apply_lookup(table, speed, direction)
    raise ValueError(f"Unsupported fixed method: {method}")


def _parse_bound(raw: str, *, is_end: bool) -> datetime:
    text = raw.strip()
    if len(text) == 10 and text[4] == "-" and text[7] == "-":
        dt = wfb._parse_utc(f"{text}T00:00:00Z")
        if dt is None:
            raise ValueError(f"Invalid UTC date: {raw}")
        if is_end:
            return dt.replace(hour=23, minute=59, second=59, microsecond=999999)
        return dt
    dt = wfb._parse_utc(text)
    if dt is None:
        raise ValueError(f"Invalid UTC timestamp: {raw}")
    return dt


def _round_json_floats(value: Any, digits: int = 2) -> Any:
    """Recursively round all finite floats to digits decimals; reject NaN/Inf."""
    if isinstance(value, bool) or value is None or isinstance(value, (int, str)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"Non-finite float in wind-fix output: {value}")
        rounded = round(value, digits)
        return 0.0 if rounded == 0.0 else rounded
    if isinstance(value, list):
        return [_round_json_floats(item, digits) for item in value]
    if isinstance(value, dict):
        return {k: _round_json_floats(v, digits) for k, v in value.items()}
    raise TypeError(f"Unsupported type in wind-fix output: {type(value)}")


def _filter_buoy_rows(
    buoy_rows: list[dict],
    start_dt: datetime,
    end_dt: datetime | None,
) -> list[dict]:
    """Attach parsed UTC dt and keep clean buoy rows within [start_dt, end_dt]."""
    kept: list[dict] = []
    for row in buoy_rows:
        dt = wfb._parse_utc(row["time"])
        if dt is None or dt < start_dt:
            continue
        if end_dt is not None and dt > end_dt:
            continue
        kept.append({**row, "dt": dt})
    return kept


def _in_sample_metrics(
    matched: list[dict],
    table: dict[str, Any],
    method: str,
) -> dict[str, dict[str, Any]]:
    """Compute raw vs corrected IN-SAMPLE overall and >= 20 kt event metrics."""
    raw_ms = [(max(0.0, float(r["fcst"])), r["obs"]) for r in matched]
    cor_ms = [
        (apply_fixed_method(table, method, r["fcst"], r["wdir"]), r["obs"])
        for r in matched
    ]
    out: dict[str, dict[str, Any]] = {}
    for label, pairs_ms in (("raw", raw_ms), ("corrected", cor_ms)):
        pairs_kt = [(wfbx.ms_to_kt(p), wfbx.ms_to_kt(o)) for p, o in pairs_ms]
        out[label] = {
            "overall": wfbx.evaluate_overall(pairs_ms),
            "ge_20kt": wfbx.evaluate_event(pairs_kt, threshold_kt=wfbx.STRONG_WIND_KT),
        }
    return out


def _print_summary(
    payload: dict[str, Any],
    in_sample: dict[str, dict[str, dict[str, Any]]],
    rows_loaded: int,
    rows_sensor_dropped: int,
    out_path: Path,
) -> None:
    print("Buoy C46181 (Nanakwa Shoal) Douglas Channel wind-correction table builder")
    print("Buoy: DFO MEDS C46181, anemometer height 5 m (ASSUMED) adjusted to 10 m via to_10m")
    print(
        f"Sensor check: on (wave_backtest.load); rows loaded={rows_loaded} "
        f"(dropped by sensor check={rows_sensor_dropped})"
    )
    print(f"Fit range: {payload['fit_start']} to {payload['fit_end']}")
    print(f"Output JSON: {out_path}")
    print()
    print("=== IN-SAMPLE check on fitted range (not held-out evaluation) ===")
    print(
        f"  {'input':<11} {'variant':<14} {'n':>6} {'MAE m/s':>8} {'bias m/s':>9} "
        f"{'MAE kt':>7} {'bias kt':>8} {'POD20':>7} {'FAR20':>7} {'CSI20':>7}"
    )
    for input_key, _, _ in wfbx.WIND_INPUTS:
        method = FIXED_METHODS[input_key]
        metrics = in_sample[input_key]
        for key, label in (("raw", "raw"), ("corrected", f"fixed({method})")):
            ov = metrics[key]["overall"]
            ev = metrics[key]["ge_20kt"]
            print(
                f"  {input_key:<11} {label:<14} {ov['n']:>6d} "
                f"{wfbx._fmt(ov['mae_ms']):>8} {wfbx._fmt(ov['bias_ms'], signed=True):>9} "
                f"{wfbx._fmt(ov['mae_kt']):>7} {wfbx._fmt(ov['bias_kt'], signed=True):>8} "
                f"{wfbx._fmt(ev['pod'], digits=3):>7} {wfbx._fmt(ev['far'], digits=3):>7} "
                f"{wfbx._fmt(ev['csi'], digits=3):>7}"
            )


def main(argv: list[str] | None = None) -> dict[str, Any]:
    parser = argparse.ArgumentParser(
        description="Build fitted Douglas Channel wind-correction JSON for buoy C46181."
    )
    parser.add_argument("--buoy", type=Path, default=DEFAULT_BUOY, help="Path to buoy C46181 CSV.")
    parser.add_argument("--hrdps", type=Path, default=DEFAULT_HRDPS, help="Path to HRDPS forecast wind CSV.")
    parser.add_argument("--rdps", type=Path, default=DEFAULT_RDPS, help="Path to RDPS forecast wind CSV.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Path to output wind-fix JSON.")
    parser.add_argument("--start", type=str, default=DEFAULT_START, help="Start UTC date or timestamp (inclusive).")
    parser.add_argument(
        "--end",
        type=str,
        default=None,
        help="End UTC date or timestamp (inclusive; default: last buoy hour).",
    )
    args = parser.parse_args(argv)

    start_dt = _parse_bound(args.start, is_end=False)
    end_dt = _parse_bound(args.end, is_end=True) if args.end is not None else None

    load_stats: dict[str, int] = {}
    buoy_base = wb.load(args.buoy, stats=load_stats)
    buoy_rows = _filter_buoy_rows(buoy_base, start_dt, end_dt)

    if buoy_rows:
        fit_start = min(r["dt"] for r in buoy_rows).strftime("%Y-%m-%dT%H:%M:%SZ")
        fit_end = max(r["dt"] for r in buoy_rows).strftime("%Y-%m-%dT%H:%M:%SZ")
    else:
        fit_start = args.start
        fit_end = args.end

    wind_forecasts = {
        "hrdps": wfb.load_forecast(args.hrdps),
        "rdps": wfb.load_forecast(args.rdps),
    }

    inputs_out: dict[str, dict[str, Any]] = {}
    in_sample: dict[str, dict[str, dict[str, Any]]] = {}

    for input_key, model, lead in wfbx.WIND_INPUTS:
        method = FIXED_METHODS[input_key]
        matched = wfbx._match_series(buoy_rows, wind_forecasts[model], lead, obs_key="u10")
        train_rows = [(r["fcst"], r["wdir"], r["obs"]) for r in matched]
        raw_table = fit_fixed_method(train_rows, method)
        rounded_table = _round_json_floats(raw_table, digits=2)

        inputs_out[input_key] = {
            "method": method,
            "n": len(matched),
            "table": rounded_table,
        }
        in_sample[input_key] = _in_sample_metrics(matched, rounded_table, method)

    payload: dict[str, Any] = _round_json_floats(
        {
            "version": 1,
            "place": "douglas-channel",
            "buoy": "C46181",
            "anemometer_height_m_assumed": int(wb.ANEMOMETER_HEIGHT_M),
            "fit_start": fit_start,
            "fit_end": fit_end,
            "units": "m/s",
            "test_note": TEST_NOTE,
            "inputs": inputs_out,
        },
        digits=2,
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    _print_summary(
        payload=payload,
        in_sample=in_sample,
        rows_loaded=len(buoy_base),
        rows_sensor_dropped=load_stats["sensor_dropped"],
        out_path=args.out,
    )
    return payload


if __name__ == "__main__":
    main()
