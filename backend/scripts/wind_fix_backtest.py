"""Backtest model wind and gust bias corrections at buoy C46181 (Nanakwa Shoal).

Sources:
- Buoy CSV: data/cache/marine/c46181.csv (DFO MEDS via CIOOS Pacific ERDDAP,
  dataset DFO_MEDS_BUOYS, station C46181). Cleaned with wave_backtest.load
  (two-anemometer sensor check on; WSPD and GSPD adjusted from 5 m ASSUMED to
  10 m via wxc.marine.waves.to_10m).
- Forecast wind CSVs (Open-Meteo Previous Runs API, 10 m):
  - data/cache/marine/forecast_wind_gem_hrdps_continental.csv (HRDPS 2.5 km)
  - data/cache/marine/forecast_wind_gem_regional.csv (RDPS 10 km)
- Forecast gust CSVs (Open-Meteo Previous Runs API, 10 m):
  - data/cache/marine/forecast_gust_gem_hrdps_continental.csv (HRDPS 2.5 km)
  - data/cache/marine/forecast_gust_gem_regional.csv (RDPS 10 km)

Fixed evaluation plan:
- Inputs: hrdps day1, rdps day1, rdps day2 (separately; no blend).
- Split by buoy UTC time: TRAIN 2024-01-19 to 2024-12-31, TEST 2025-01-01
  onward. Fit on TRAIN only.
- Methods (wind speed and gusts separately): raw, linear, lookup, qmap.
- Pre-registered choice per input: method with the highest strong-wind (>= 20 kt)
  CSI on TEST; if two or more are within 0.02 CSI of the best, lowest MAE.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import json
import math
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/scripts"))

import marine_wind_bias as mwb  # noqa: E402
import wave_backtest as wb  # noqa: E402
import wave_forecast_backtest as wfb  # noqa: E402
from wxc.marine import wind_fix  # noqa: E402
from wxc.marine.waves import SECTORS, to_10m  # noqa: E402

DEFAULT_BUOY = wfb.DEFAULT_BUOY
DEFAULT_HRDPS = wfb.DEFAULT_HRDPS
DEFAULT_RDPS = wfb.DEFAULT_RDPS
DEFAULT_HRDPS_GUST = ROOT / "data" / "cache" / "marine" / "forecast_gust_gem_hrdps_continental.csv"
DEFAULT_RDPS_GUST = ROOT / "data" / "cache" / "marine" / "forecast_gust_gem_regional.csv"
DEFAULT_OUT = ROOT / "data" / "cache" / "marine" / "wind_fix_backtest.json"

MS_TO_KT = mwb.MS_TO_KT
STRONG_WIND_KT = 20.0
GALE_WIND_KT = 34.0
STORM_WIND_KT = 48.0
CSI_TIE_TOL = 0.02

WIND_INPUTS = (
    ("hrdps_day1", "hrdps", "day1"),
    ("rdps_day1", "rdps", "day1"),
    ("rdps_day2", "rdps", "day2"),
)
METHODS = ("raw", "linear", "lookup", "qmap")
SPEED_BINS = mwb.SPEED_BINS
LEVELS = ("light_to_moderate", "strong", "gale", "storm")
LEVEL_SHORT = {
    "light_to_moderate": "lt20",
    "strong": "20-33",
    "gale": "34-47",
    "storm": "48+",
}


def ms_to_kt(speed_ms: float) -> float:
    """Convert wind speed from m/s to knots."""
    return speed_ms * MS_TO_KT


def classify_level(speed_kt: float) -> str:
    """Classify ECCC wind warning level from speed in knots."""
    if speed_kt < STRONG_WIND_KT:
        return "light_to_moderate"
    if speed_kt < GALE_WIND_KT:
        return "strong"
    if speed_kt < STORM_WIND_KT:
        return "gale"
    return "storm"


def load_buoy_gusts(path: str | Path) -> dict[str, float]:
    """Read finite non-negative GSPD (m/s) keyed by buoy UTC time string."""
    gusts: dict[str, float] = {}
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        next(reader, None)  # skip ERDDAP units row
        for raw in reader:
            time_str = (raw.get("time") or "").strip()
            if not time_str:
                continue
            gspd = wb._parse_float(raw.get("GSPD"))
            if gspd is None or gspd < 0.0:
                continue
            gusts[time_str] = gspd
    return gusts


def attach_buoy_gusts(buoy_rows: list[dict], path: str | Path) -> list[dict]:
    """Attach 5 m GSPD and 10 m adjusted gust_u10 to cleaned buoy rows."""
    gusts = load_buoy_gusts(path)
    out: list[dict] = []
    for row in buoy_rows:
        gspd = gusts.get(row["time"])
        gust_u10 = to_10m(gspd, wb.ANEMOMETER_HEIGHT_M) if gspd is not None else None
        out.append({**row, "gspd": gspd, "gust_u10": gust_u10})
    return out


def load_gust_forecast(path: str | Path) -> dict[datetime, dict[str, float | None]]:
    """Load Open-Meteo Previous Runs gust CSV; empty cells become None."""
    rows: dict[datetime, dict[str, float | None]] = {}
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            dt = wfb._parse_utc(raw.get("time") or "")
            if dt is None:
                continue
            entry: dict[str, float | None] = {}
            for lead in wfb.LEADS:
                val = wfb._parse_float(raw.get(f"wind_gusts_10m_previous_{lead}"))
                entry[lead] = val if (val is not None and val >= 0.0) else None
            rows[dt] = entry
    return rows


def combine_gust_with_wind_dir(
    gust_fcst: dict[datetime, dict[str, float | None]],
    wind_fcst: dict[datetime, dict[str, tuple[float, float] | None]],
) -> dict[datetime, dict[str, tuple[float, float] | None]]:
    """Pair each hour's forecast gust with the same hour's forecast wind direction."""
    combined: dict[datetime, dict[str, tuple[float, float] | None]] = {}
    for dt in sorted(set(gust_fcst) | set(wind_fcst)):
        g_entry = gust_fcst.get(dt) or {}
        w_entry = wind_fcst.get(dt) or {}
        entry: dict[str, tuple[float, float] | None] = {}
        for lead in wfb.LEADS:
            g_val = g_entry.get(lead)
            w_val = w_entry.get(lead)
            if g_val is not None and w_val is not None:
                entry[lead] = (g_val, w_val[1])
            else:
                entry[lead] = None
        combined[dt] = entry
    return combined


def _match_series(
    buoy_rows: list[dict],
    forecast: dict[datetime, dict[str, tuple[float, float] | None]],
    lead: str,
    obs_key: str,
) -> list[dict]:
    """Match buoy rows (having finite obs_key) to nearest forecast hour within 30 minutes."""
    sorted_times = sorted(forecast)
    matched: list[dict] = []
    for row in buoy_rows:
        obs_val = row.get(obs_key)
        if obs_val is None or not math.isfinite(obs_val):
            continue
        hit = wfb.match_forecast_hour(row["dt"], forecast, lead, sorted_times=sorted_times)
        if hit is None:
            continue
        fcst_dt, (fcst_spd, fcst_dir) = hit
        if fcst_spd < 0.0:
            continue
        matched.append(
            {
                "time": row["time"],
                "forecast_time": fcst_dt.strftime("%Y-%m-%dT%H:%M"),
                "obs": float(obs_val),
                "fcst": float(fcst_spd),
                "wdir": float(fcst_dir),
            }
        )
    return matched


def evaluate_overall(pairs_ms: list[tuple[float, float]]) -> dict[str, Any]:
    """Compute n, MAE, bias (method minus buoy), and RMSE in m/s and kt."""
    n = len(pairs_ms)
    if n == 0:
        return {
            "n": 0,
            "mae_ms": None,
            "bias_ms": None,
            "rmse_ms": None,
            "mae_kt": None,
            "bias_kt": None,
            "rmse_kt": None,
        }
    errs = [pred - obs for pred, obs in pairs_ms]
    mae = sum(abs(e) for e in errs) / n
    bias = sum(errs) / n
    rmse = math.sqrt(sum(e * e for e in errs) / n)
    return {
        "n": n,
        "mae_ms": mae,
        "bias_ms": bias,
        "rmse_ms": rmse,
        "mae_kt": ms_to_kt(mae),
        "bias_kt": ms_to_kt(bias),
        "rmse_kt": ms_to_kt(rmse),
    }


def evaluate_buoy_bins(pairs_ms: list[tuple[float, float]]) -> dict[str, dict[str, Any]]:
    """Compute n and bias (method minus buoy) by buoy speed bin in m/s and kt."""
    grouped: dict[str, list[float]] = {label: [] for label in SPEED_BINS}
    for pred, obs in pairs_ms:
        grouped[mwb.speed_bin(obs)].append(pred - obs)

    out: dict[str, dict[str, Any]] = {}
    for label in SPEED_BINS:
        errs = grouped[label]
        n = len(errs)
        if n == 0:
            out[label] = {"n": 0, "bias_ms": None, "bias_kt": None}
            continue
        bias = sum(errs) / n
        out[label] = {"n": n, "bias_ms": bias, "bias_kt": ms_to_kt(bias)}
    return out


def evaluate_levels(pairs_kt: list[tuple[float, float]]) -> dict[str, Any]:
    """Compute 4x4 ECCC level table (buoy level vs method level) and exact match share."""
    matrix: dict[str, dict[str, int]] = {
        buoy_lvl: {method_lvl: 0 for method_lvl in LEVELS}
        for buoy_lvl in LEVELS
    }
    matches = 0
    for pred_kt, obs_kt in pairs_kt:
        buoy_lvl = classify_level(obs_kt)
        method_lvl = classify_level(pred_kt)
        matrix[buoy_lvl][method_lvl] += 1
        if buoy_lvl == method_lvl:
            matches += 1
    n = len(pairs_kt)
    return {
        "matrix": matrix,
        "exact_match_share": (matches / n) if n > 0 else None,
    }


def evaluate_event(
    pairs_kt: list[tuple[float, float]],
    threshold_kt: float = STRONG_WIND_KT,
) -> dict[str, Any]:
    """Compute hits, misses, false alarms, POD, FAR, and CSI for >= threshold_kt."""
    hits = 0
    misses = 0
    false_alarms = 0
    for pred_kt, obs_kt in pairs_kt:
        pred_ev = pred_kt >= threshold_kt
        obs_ev = obs_kt >= threshold_kt
        if pred_ev and obs_ev:
            hits += 1
        elif obs_ev and not pred_ev:
            misses += 1
        elif pred_ev and not obs_ev:
            false_alarms += 1

    obs_events = hits + misses
    pred_events = hits + false_alarms
    denom_csi = hits + misses + false_alarms
    pod = (hits / obs_events) if obs_events > 0 else None
    far = (false_alarms / pred_events) if pred_events > 0 else None
    csi = (hits / denom_csi) if denom_csi > 0 else None
    return {
        "threshold_kt": float(threshold_kt),
        "hits": hits,
        "misses": misses,
        "false_alarms": false_alarms,
        "pod": pod,
        "far": far,
        "csi": csi,
    }


def pick_winner(
    method_results: dict[str, dict[str, Any]],
    event_key: str = "ge_20kt",
    csi_tol: float = CSI_TIE_TOL,
) -> dict[str, Any]:
    """Pre-registered choice: highest CSI on TEST; within 0.02 CSI, lowest MAE."""
    available = [
        m for m in METHODS
        if m in method_results and method_results[m]["overall"]["mae_ms"] is not None
    ]
    if not available:
        return {
            "method": None,
            "event_key": event_key,
            "csi": None,
            "mae_ms": None,
            "finalists": [],
        }

    # Check if any observed events exist on TEST for this threshold.
    has_obs_events = any(
        (method_results[m]["events"][event_key]["hits"] + method_results[m]["events"][event_key]["misses"]) > 0
        for m in available
    )

    if has_obs_events:
        csi_map = {m: float(method_results[m]["events"][event_key]["csi"]) for m in available}
        best_csi = max(csi_map.values())
        finalists = [m for m in available if best_csi - csi_map[m] <= csi_tol + 1e-12]
        winner = min(
            finalists,
            key=lambda m: (
                float(method_results[m]["overall"]["mae_ms"]),
                -csi_map[m],
                METHODS.index(m),
            ),
        )
        return {
            "method": winner,
            "event_key": event_key,
            "csi": csi_map[winner],
            "mae_ms": float(method_results[winner]["overall"]["mae_ms"]),
            "finalists": finalists,
        }

    # No observed events: pick lowest MAE across all available methods.
    winner = min(
        available,
        key=lambda m: (float(method_results[m]["overall"]["mae_ms"]), METHODS.index(m)),
    )
    return {
        "method": winner,
        "event_key": event_key,
        "csi": method_results[winner]["events"][event_key]["csi"],
        "mae_ms": float(method_results[winner]["overall"]["mae_ms"]),
        "finalists": list(available),
    }


def _evaluate_variable(
    train_matched: list[dict],
    test_matched: list[dict],
    event_thresholds: tuple[tuple[str, float], ...],
) -> dict[str, Any]:
    """Fit all four methods on TRAIN and evaluate them on TEST."""
    train_xs = [r["fcst"] for r in train_matched]
    train_ys = [r["obs"] for r in train_matched]
    train_rows = [(r["fcst"], r["wdir"], r["obs"]) for r in train_matched]

    lin_a, lin_b = wind_fix.fit_linear(train_xs, train_ys)
    lookup_table = wind_fix.fit_lookup(train_rows)
    qmap_table = wind_fix.fit_qmap(train_rows)

    predictors = {
        "raw": lambda r: max(0.0, float(r["fcst"])),
        "linear": lambda r: wind_fix.apply_linear((lin_a, lin_b), r["fcst"]),
        "lookup": lambda r: wind_fix.apply_lookup(lookup_table, r["fcst"], r["wdir"]),
        "qmap": lambda r: wind_fix.apply_qmap(qmap_table, r["fcst"], r["wdir"]),
    }

    method_results: dict[str, dict[str, Any]] = {}
    for method in METHODS:
        pred_fn = predictors[method]
        pairs_ms = [(pred_fn(r), r["obs"]) for r in test_matched]
        pairs_kt = [(ms_to_kt(p), ms_to_kt(o)) for p, o in pairs_ms]
        events = {
            ev_key: evaluate_event(pairs_kt, threshold_kt=thr_kt)
            for ev_key, thr_kt in event_thresholds
        }
        method_results[method] = {
            "overall": evaluate_overall(pairs_ms),
            "by_buoy_bin": evaluate_buoy_bins(pairs_ms),
            "levels": evaluate_levels(pairs_kt),
            "events": events,
        }

    result: dict[str, Any] = {
        "train_n": len(train_matched),
        "test_n": len(test_matched),
        "fitted": {
            "linear": {"a": lin_a, "b": lin_b},
            "lookup": lookup_table,
            "qmap": qmap_table,
        },
        "methods": method_results,
        "winner": pick_winner(method_results, event_key="ge_20kt"),
    }
    if any(k == "ge_34kt" for k, _ in event_thresholds):
        result["winner_34kt"] = pick_winner(method_results, event_key="ge_34kt")
    return result


def _fmt(value: float | None, digits: int = 2, signed: bool = False) -> str:
    if value is None:
        return "n/a"
    fmt = f"{{:{'+' if signed else ''}.{digits}f}}"
    return fmt.format(value)


def _print_var_section(input_key: str, var_label: str, block: dict[str, Any], event_keys: tuple[str, ...]) -> None:
    print()
    print(f"=== {input_key} | {var_label} (train n={block['train_n']}, test n={block['test_n']}) ===")
    print(
        f"  {'method':<8} {'n':>6} {'MAE m/s':>8} {'bias m/s':>9} {'RMSE m/s':>9} "
        f"{'MAE kt':>7} {'bias kt':>8} {'RMSE kt':>8} {'lvl eq':>7}"
    )
    for method in METHODS:
        m = block["methods"][method]
        ov = m["overall"]
        eq = m["levels"]["exact_match_share"]
        print(
            f"  {method:<8} {ov['n']:>6d} "
            f"{_fmt(ov['mae_ms']):>8} {_fmt(ov['bias_ms'], signed=True):>9} {_fmt(ov['rmse_ms']):>9} "
            f"{_fmt(ov['mae_kt']):>7} {_fmt(ov['bias_kt'], signed=True):>8} {_fmt(ov['rmse_kt']):>8} "
            f"{_fmt(eq, digits=3):>7}"
        )

    print("  Bias by buoy speed bin (m/s):")
    header_bins = " ".join(f"{b:>9}" for b in SPEED_BINS)
    print(f"  {'method':<8} {header_bins}")
    for method in METHODS:
        bins = block["methods"][method]["by_buoy_bin"]
        vals = " ".join(f"{_fmt(bins[b]['bias_ms'], signed=True):>9}" for b in SPEED_BINS)
        print(f"  {method:<8} {vals}")

    for ev_key in event_keys:
        thr = block["methods"]["raw"]["events"][ev_key]["threshold_kt"]
        print(f"  Event buoy >= {thr:.0f} kt ({ev_key}):")
        print(f"  {'method':<8} {'hits':>6} {'misses':>7} {'false_al':>8} {'POD':>7} {'FAR':>7} {'CSI':>7}")
        for method in METHODS:
            ev = block["methods"][method]["events"][ev_key]
            print(
                f"  {method:<8} {ev['hits']:>6d} {ev['misses']:>7d} {ev['false_alarms']:>8d} "
                f"{_fmt(ev['pod'], digits=3):>7} {_fmt(ev['far'], digits=3):>7} {_fmt(ev['csi'], digits=3):>7}"
            )

    print("  ECCC levels 4x4 (rows = buoy, cols = method):")
    col_hdr = " ".join(f"{LEVEL_SHORT[lvl]:>6}" for lvl in LEVELS)
    for method in METHODS:
        lvl_info = block["methods"][method]["levels"]
        print(f"  [{method}] exact={_fmt(lvl_info['exact_match_share'], digits=3)}   buoy \\ pred  {col_hdr}")
        for buoy_lvl in LEVELS:
            counts = " ".join(f"{lvl_info['matrix'][buoy_lvl][m_lvl]:>6d}" for m_lvl in LEVELS)
            print(f"    {LEVEL_SHORT[buoy_lvl]:<16} {counts}")


def _print_fitted_params(label: str, fitted: dict[str, Any]) -> None:
    lin = fitted["linear"]
    lkp = fitted["lookup"]
    qmp = fitted["qmap"]
    print(f"  [{label}] linear: a={lin['a']:.4f}, b={lin['b']:.4f}")
    sec_bins = ", ".join(f"{s}={len(lkp['sectors'][s])}" for s in SECTORS)
    print(f"  [{label}] lookup bins: all={len(lkp['all'])} ({sec_bins})")
    print(f"    all bins: {lkp['all']}")
    for s in SECTORS:
        if lkp["sectors"][s]:
            print(f"    {s} bins: {lkp['sectors'][s]}")
    sec_q = ", ".join(
        f"{s}={qmp['sector_counts'][s]} ({'sector' if s in qmp['sectors'] else 'all'})"
        for s in SECTORS
    )
    print(f"  [{label}] qmap sizes: all={qmp['all_n']} ({sec_q})")


def _print_report(report: dict[str, Any]) -> None:
    print("Buoy C46181 (Nanakwa Shoal) model wind and gust bias correction backtest")
    print("Buoy: DFO MEDS C46181, anemometer height 5 m (ASSUMED) adjusted to 10 m via to_10m")
    print("Sensor check: on (wave_backtest.load); TRAIN 2024-01-19 to 2024-12-31, TEST 2025-01-01 onward")
    print(
        f"Rows loaded after cleaning: {report['rows_loaded']} "
        f"(dropped by sensor check: {report['rows_sensor_dropped']})"
    )

    for input_key, _, _ in WIND_INPUTS:
        entry = report["inputs"][input_key]
        _print_var_section(input_key, "wind", entry["wind"], ("ge_20kt",))
        _print_var_section(input_key, "gust", entry["gust"], ("ge_20kt", "ge_34kt"))

    print()
    print("=== Pre-registered winners and fitted parameters ===")
    for input_key, _, _ in WIND_INPUTS:
        entry = report["inputs"][input_key]
        w_win = entry["winner"]
        g_win = entry["gust"]["winner"]
        g34_win = entry["gust"]["winner_34kt"]
        print()
        print(
            f"{input_key}: wind winner = {w_win['method']} "
            f"(CSI={_fmt(w_win['csi'], digits=3)}, MAE={_fmt(w_win['mae_ms'], digits=3)} m/s, "
            f"finalists={w_win['finalists']})"
        )
        print(
            f"{input_key}: gust winner (>=20 kt) = {g_win['method']} "
            f"(CSI={_fmt(g_win['csi'], digits=3)}, MAE={_fmt(g_win['mae_ms'], digits=3)} m/s); "
            f"(>=34 kt) = {g34_win['method']} (CSI={_fmt(g34_win['csi'], digits=3)})"
        )
        _print_fitted_params("wind", entry["wind"]["fitted"])
        _print_fitted_params("gust", entry["gust"]["fitted"])


def main(argv: list[str] | None = None) -> dict[str, Any]:
    parser = argparse.ArgumentParser(
        description="Backtest Douglas Channel model wind and gust bias corrections on buoy C46181."
    )
    parser.add_argument("--buoy", type=Path, default=DEFAULT_BUOY, help="Path to buoy C46181 CSV.")
    parser.add_argument("--hrdps", type=Path, default=DEFAULT_HRDPS, help="Path to HRDPS forecast wind CSV.")
    parser.add_argument("--rdps", type=Path, default=DEFAULT_RDPS, help="Path to RDPS forecast wind CSV.")
    parser.add_argument("--hrdps-gust", type=Path, default=DEFAULT_HRDPS_GUST, help="Path to HRDPS forecast gust CSV.")
    parser.add_argument("--rdps-gust", type=Path, default=DEFAULT_RDPS_GUST, help="Path to RDPS forecast gust CSV.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Path to output JSON report.")
    args = parser.parse_args(argv)

    load_stats: dict[str, int] = {}
    buoy_base = wb.load(args.buoy, stats=load_stats)
    buoy_rows = attach_buoy_gusts(buoy_base, args.buoy)
    periods = mwb.split_periods(buoy_rows)
    train_buoy = periods["2024"]
    test_buoy = periods["2025+"]

    wind_forecasts = {
        "hrdps": wfb.load_forecast(args.hrdps),
        "rdps": wfb.load_forecast(args.rdps),
    }
    gust_raw = {
        "hrdps": load_gust_forecast(args.hrdps_gust),
        "rdps": load_gust_forecast(args.rdps_gust),
    }
    gust_forecasts = {
        model: combine_gust_with_wind_dir(gust_raw[model], wind_forecasts[model])
        for model in ("hrdps", "rdps")
    }

    inputs_report: dict[str, Any] = {}
    for input_key, model, lead in WIND_INPUTS:
        train_wind = _match_series(train_buoy, wind_forecasts[model], lead, obs_key="u10")
        test_wind = _match_series(test_buoy, wind_forecasts[model], lead, obs_key="u10")
        wind_eval = _evaluate_variable(train_wind, test_wind, (("ge_20kt", STRONG_WIND_KT),))

        train_gust = _match_series(train_buoy, gust_forecasts[model], lead, obs_key="gust_u10")
        test_gust = _match_series(test_buoy, gust_forecasts[model], lead, obs_key="gust_u10")
        gust_eval = _evaluate_variable(
            train_gust,
            test_gust,
            (("ge_20kt", STRONG_WIND_KT), ("ge_34kt", GALE_WIND_KT)),
        )

        inputs_report[input_key] = {
            "model": model,
            "lead": lead,
            "wind": wind_eval,
            "gust": gust_eval,
            "winner": wind_eval["winner"],
        }

    report: dict[str, Any] = {
        "station": "C46181",
        "dataset": "DFO_MEDS_BUOYS",
        "forecast_source": "Open-Meteo Previous Runs API",
        "anemometer_height_m": wb.ANEMOMETER_HEIGHT_M,
        "anemometer_height_assumed": True,
        "sensor_check": True,
        "max_match_minutes": wfb.MAX_MATCH_MINUTES,
        "ms_to_kt": MS_TO_KT,
        "train_bounds": {"start": "2024-01-19", "end": "2024-12-31"},
        "test_bounds": {"start": "2025-01-01", "end": None},
        "csi_tie_tolerance": CSI_TIE_TOL,
        "rows_loaded": len(buoy_rows),
        "rows_sensor_dropped": load_stats["sensor_dropped"],
        "train_buoy_n": len(train_buoy),
        "test_buoy_n": len(test_buoy),
        "inputs": inputs_report,
    }

    _print_report(report)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    main()
