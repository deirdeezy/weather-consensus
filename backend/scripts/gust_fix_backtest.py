"""Backtest gust bias-correction options at buoy C46181 (Nanakwa Shoal).

Test only (nothing shipped). Buoy GSPD is missing from 2025 onward, so this
script first reports monthly GSPD availability from 2015 onward, then tests
three gust options derived from each input's fixed W5 wind correction fitted
on TRAIN (2024-01-19 to 2024-06-30) and evaluated on TEST (2024-07-01 through
the last month with GSPD).

Options per input (hrdps_day1 qmap, rdps_day1 qmap, rdps_day2 lookup):
- raw: model gust as is.
- excess: corrected wind + max(0, model gust - model wind), floored at raw.
- ratio: corrected wind * (model gust / model wind) when model wind >= 2 m/s,
  else excess; floored at raw.

Pre-registered pick per input:
- Highest CSI at >= 34 kt if buoy gust >= 34 kt has 20+ hours in TEST, else
  highest CSI at >= 20 kt.
- Tie within 0.02 CSI goes to lower MAE.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/scripts"))

import build_wind_fix as bwf  # noqa: E402
import wave_backtest as wb  # noqa: E402
import wave_forecast_backtest as wfb  # noqa: E402
import wind_fix_backtest as wfbx  # noqa: E402

DEFAULT_BUOY = wfbx.DEFAULT_BUOY
DEFAULT_HRDPS = wfbx.DEFAULT_HRDPS
DEFAULT_RDPS = wfbx.DEFAULT_RDPS
DEFAULT_HRDPS_GUST = wfbx.DEFAULT_HRDPS_GUST
DEFAULT_RDPS_GUST = wfbx.DEFAULT_RDPS_GUST
DEFAULT_OUT = ROOT / "data" / "cache" / "marine" / "gust_fix_backtest.json"

AVAILABILITY_START_YEAR = 2015
TRAIN_START_UTC = datetime(2024, 1, 19, 0, 0, tzinfo=timezone.utc)
TEST_START_UTC = datetime(2024, 7, 1, 0, 0, tzinfo=timezone.utc)

RATIO_MIN_WIND_MS = 2.0
MIN_TEST_HOURS_WARNING = 500
MIN_GALE_HOURS_FOR_PICK = 20
GUST_OPTIONS = ("raw", "excess", "ratio")
MONTH_LABELS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _safe_nonneg(value: float) -> float:
    try:
        val = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(val) or val < 0.0:
        return 0.0
    return val


def gust_raw(model_gust: float) -> float:
    """Return raw model gust, non-negative and finite."""
    return _safe_nonneg(model_gust)


def gust_excess(corrected_wind: float, model_wind: float, model_gust: float) -> float:
    """Corrected wind plus non-negative gust excess, floored at raw model gust."""
    raw = _safe_nonneg(model_gust)
    cw = _safe_nonneg(corrected_wind)
    mw = _safe_nonneg(model_wind)
    candidate = cw + max(0.0, raw - mw)
    return max(raw, candidate)


def gust_ratio(
    corrected_wind: float,
    model_wind: float,
    model_gust: float,
    min_wind_ms: float = RATIO_MIN_WIND_MS,
) -> float:
    """Scale corrected wind by gust/wind ratio when model wind >= 2 m/s, else excess; floored at raw."""
    raw = _safe_nonneg(model_gust)
    cw = _safe_nonneg(corrected_wind)
    mw = _safe_nonneg(model_wind)
    if mw < min_wind_ms:
        return gust_excess(cw, mw, raw)
    candidate = cw * (raw / mw)
    return max(raw, candidate)


def compute_gspd_availability(
    buoy_rows: list[dict],
    start_year: int = AVAILABILITY_START_YEAR,
) -> dict[str, int]:
    """Count clean buoy rows with finite GSPD per YYYY-MM from start_year onward."""
    counts: dict[tuple[int, int], int] = {}
    ym_seen: list[tuple[int, int]] = []
    for row in buoy_rows:
        dt = row.get("dt") or wfb._parse_utc(row["time"])
        if dt is None or dt.year < start_year:
            continue
        ym = (dt.year, dt.month)
        ym_seen.append(ym)
        if row.get("gspd") is not None:
            counts[ym] = counts.get(ym, 0) + 1

    if not ym_seen:
        return {}

    first_y, first_m = min(ym_seen)
    last_y, last_m = max(ym_seen)
    out: dict[str, int] = {}
    year, month = first_y, first_m
    while (year, month) <= (last_y, last_m):
        out[f"{year:04d}-{month:02d}"] = counts.get((year, month), 0)
        month += 1
        if month > 12:
            month = 1
            year += 1
    return out


def split_gust_periods(
    buoy_rows: list[dict],
) -> tuple[list[dict], list[dict], str | None]:
    """Split clean buoy rows into TRAIN (2024-01-19..2024-06-30) and TEST (2024-07-01..last GSPD month)."""
    tagged: list[dict] = []
    for row in buoy_rows:
        dt = row.get("dt") or wfb._parse_utc(row["time"])
        if dt is None:
            continue
        tagged.append({**row, "dt": dt})

    train = [r for r in tagged if TRAIN_START_UTC <= r["dt"] < TEST_START_UTC]

    test_gspd_yms = [
        (r["dt"].year, r["dt"].month)
        for r in tagged
        if r["dt"] >= TEST_START_UTC and r.get("gspd") is not None
    ]
    if not test_gspd_yms:
        return train, [], None

    last_ym = max(test_gspd_yms)
    last_month_str = f"{last_ym[0]:04d}-{last_ym[1]:02d}"
    test = [
        r for r in tagged
        if r["dt"] >= TEST_START_UTC and (r["dt"].year, r["dt"].month) <= last_ym
    ]
    return train, test, last_month_str


def _match_test_gust_rows(
    test_buoy: list[dict],
    wind_forecast: dict[datetime, dict[str, tuple[float, float] | None]],
    gust_raw_forecast: dict[datetime, dict[str, float | None]],
    lead: str,
) -> list[dict[str, Any]]:
    """Match TEST buoy gust_u10 rows to hours that have both model gust and model wind+dir."""
    gust_combined = wfbx.combine_gust_with_wind_dir(gust_raw_forecast, wind_forecast)
    matched_base = wfbx._match_series(test_buoy, gust_combined, lead, obs_key="gust_u10")
    out: list[dict[str, Any]] = []
    for row in matched_base:
        fcst_dt = wfb._parse_utc(row["forecast_time"])
        if fcst_dt is None:
            continue
        wind_entry = (wind_forecast.get(fcst_dt) or {}).get(lead)
        if wind_entry is None:
            continue
        model_wind = float(wind_entry[0])
        if not math.isfinite(model_wind) or model_wind < 0.0:
            continue
        out.append({**row, "model_wind": model_wind})
    return out


def pick_gust_option(
    option_results: dict[str, dict[str, Any]],
    min_gale_hours: int = MIN_GALE_HOURS_FOR_PICK,
    csi_tol: float = wfbx.CSI_TIE_TOL,
) -> dict[str, Any]:
    """Pre-registered gust pick: highest CSI at >=34 kt if 20+ gale hours in TEST, else >=20 kt; 0.02 tie -> MAE."""
    available = [
        opt for opt in GUST_OPTIONS
        if opt in option_results and option_results[opt]["overall"]["mae_ms"] is not None
    ]
    if not available:
        return {
            "option": None,
            "event_key": None,
            "gale_buoy_hours": 0,
            "csi": None,
            "mae_ms": None,
            "finalists": [],
        }

    ref_events = option_results[available[0]]["events"]
    gale_hours = int(ref_events["ge_34kt"]["hits"] + ref_events["ge_34kt"]["misses"])
    event_key = "ge_34kt" if gale_hours >= min_gale_hours else "ge_20kt"

    obs_events = int(ref_events[event_key]["hits"] + ref_events[event_key]["misses"])
    if obs_events > 0:
        csi_map = {opt: float(option_results[opt]["events"][event_key]["csi"]) for opt in available}
        best_csi = max(csi_map.values())
        finalists = [opt for opt in available if best_csi - csi_map[opt] <= csi_tol + 1e-12]
        winner = min(
            finalists,
            key=lambda o: (
                float(option_results[o]["overall"]["mae_ms"]),
                -csi_map[o],
                GUST_OPTIONS.index(o),
            ),
        )
        return {
            "option": winner,
            "event_key": event_key,
            "gale_buoy_hours": gale_hours,
            "csi": csi_map[winner],
            "mae_ms": float(option_results[winner]["overall"]["mae_ms"]),
            "finalists": finalists,
        }

    winner = min(
        available,
        key=lambda o: (float(option_results[o]["overall"]["mae_ms"]), GUST_OPTIONS.index(o)),
    )
    return {
        "option": winner,
        "event_key": event_key,
        "gale_buoy_hours": gale_hours,
        "csi": option_results[winner]["events"][event_key]["csi"],
        "mae_ms": float(option_results[winner]["overall"]["mae_ms"]),
        "finalists": list(available),
    }


def _evaluate_input_gusts(
    input_key: str,
    model: str,
    lead: str,
    train_wind: list[dict],
    test_gust: list[dict],
) -> dict[str, Any]:
    """Fit the input's fixed W5 wind method on TRAIN and score raw/excess/ratio gusts on TEST."""
    wind_method = bwf.FIXED_METHODS[input_key]
    train_rows = [(r["fcst"], r["wdir"], r["obs"]) for r in train_wind]
    wind_table = bwf.fit_fixed_method(train_rows, wind_method)

    corrected_winds = [
        bwf.apply_fixed_method(wind_table, wind_method, r["model_wind"], r["wdir"])
        for r in test_gust
    ]

    option_pairs: dict[str, list[tuple[float, float]]] = {
        "raw": [(gust_raw(r["fcst"]), r["obs"]) for r in test_gust],
        "excess": [
            (gust_excess(cw, r["model_wind"], r["fcst"]), r["obs"])
            for r, cw in zip(test_gust, corrected_winds)
        ],
        "ratio": [
            (gust_ratio(cw, r["model_wind"], r["fcst"]), r["obs"])
            for r, cw in zip(test_gust, corrected_winds)
        ],
    }

    option_results: dict[str, dict[str, Any]] = {}
    for opt in GUST_OPTIONS:
        pairs_ms = option_pairs[opt]
        pairs_kt = [(wfbx.ms_to_kt(p), wfbx.ms_to_kt(o)) for p, o in pairs_ms]
        option_results[opt] = {
            "overall": wfbx.evaluate_overall(pairs_ms),
            "events": {
                "ge_20kt": wfbx.evaluate_event(pairs_kt, threshold_kt=wfbx.STRONG_WIND_KT),
                "ge_34kt": wfbx.evaluate_event(pairs_kt, threshold_kt=wfbx.GALE_WIND_KT),
            },
        }

    test_n = len(test_gust)
    return {
        "model": model,
        "lead": lead,
        "wind_method": wind_method,
        "train_wind_n": len(train_wind),
        "test_gust_n": test_n,
        "under_500_test_hours": test_n < MIN_TEST_HOURS_WARNING,
        "options": option_results,
        "pick": pick_gust_option(option_results),
    }


def _print_availability(availability: dict[str, int]) -> None:
    print("GSPD availability (rows per month passing sensor check, 2015 onward):")
    if not availability:
        print("  (no clean buoy rows from 2015 onward)")
        return

    by_year: dict[int, dict[int, int]] = {}
    for ym_str, count in availability.items():
        y_str, m_str = ym_str.split("-")
        by_year.setdefault(int(y_str), {})[int(m_str)] = count

    month_hdr = " ".join(f"{lbl:>4}" for lbl in MONTH_LABELS)
    print(f"  {'year':<5} {month_hdr} {'total':>6}")
    for year in sorted(by_year):
        months = by_year[year]
        cells = []
        year_total = 0
        for m in range(1, 13):
            if m in months:
                cells.append(f"{months[m]:>4d}")
                year_total += months[m]
            else:
                cells.append(f"{'.':>4}")
        print(f"  {year:<5d} {' '.join(cells)} {year_total:>6d}")


def _print_report(report: dict[str, Any]) -> None:
    print("Buoy C46181 (Nanakwa Shoal) gust bias-correction options backtest (TEST ONLY)")
    print("Buoy: DFO MEDS C46181, anemometer height 5 m (ASSUMED) adjusted to 10 m via to_10m")
    print(
        f"Sensor check: on (wave_backtest.load); rows loaded={report['rows_loaded']} "
        f"(dropped by sensor check={report['rows_sensor_dropped']})"
    )
    print()
    _print_availability(report["gspd_availability_by_month"])
    print()
    tb = report["train_bounds"]
    teb = report["test_bounds"]
    print(
        f"Split: TRAIN {tb['start']} to {tb['end']} (buoy n={report['train_buoy_n']}); "
        f"TEST {teb['start']} to {teb['end_month'] or 'none'} (buoy n={report['test_buoy_n']})"
    )

    for input_key, _, _ in wfbx.WIND_INPUTS:
        entry = report["inputs"][input_key]
        print()
        print(
            f"=== {input_key} (wind method={entry['wind_method']}, "
            f"train wind n={entry['train_wind_n']}, test gust n={entry['test_gust_n']}) ==="
        )
        if entry["under_500_test_hours"]:
            print(
                f"  NOTE: TEST has {entry['test_gust_n']} matched hours "
                f"(under {MIN_TEST_HOURS_WARNING}); sample is small."
            )
        print(
            f"  {'option':<8} {'n':>6} {'MAE m/s':>8} {'bias m/s':>9} "
            f"{'MAE kt':>7} {'bias kt':>8}"
        )
        for opt in GUST_OPTIONS:
            ov = entry["options"][opt]["overall"]
            print(
                f"  {opt:<8} {ov['n']:>6d} "
                f"{wfbx._fmt(ov['mae_ms']):>8} {wfbx._fmt(ov['bias_ms'], signed=True):>9} "
                f"{wfbx._fmt(ov['mae_kt']):>7} {wfbx._fmt(ov['bias_kt'], signed=True):>8}"
            )

        for ev_key, thr_label in (("ge_20kt", "20 kt"), ("ge_34kt", "34 kt")):
            print(f"  Event buoy gust >= {thr_label} ({ev_key}):")
            print(f"  {'option':<8} {'hits':>6} {'misses':>7} {'false_al':>8} {'POD':>7} {'FAR':>7} {'CSI':>7}")
            for opt in GUST_OPTIONS:
                ev = entry["options"][opt]["events"][ev_key]
                print(
                    f"  {opt:<8} {ev['hits']:>6d} {ev['misses']:>7d} {ev['false_alarms']:>8d} "
                    f"{wfbx._fmt(ev['pod'], digits=3):>7} {wfbx._fmt(ev['far'], digits=3):>7} "
                    f"{wfbx._fmt(ev['csi'], digits=3):>7}"
                )

        pk = entry["pick"]
        print(
            f"  Pre-registered pick: {pk['option']} "
            f"(criterion={pk['event_key']}, gale buoy hours={pk['gale_buoy_hours']}, "
            f"CSI={wfbx._fmt(pk['csi'], digits=3)}, MAE={wfbx._fmt(pk['mae_ms'], digits=3)} m/s, "
            f"finalists={pk['finalists']})"
        )


def main(argv: list[str] | None = None) -> dict[str, Any]:
    parser = argparse.ArgumentParser(
        description="Backtest Douglas Channel gust correction options on buoy C46181 (test only)."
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
    buoy_rows = wfbx.attach_buoy_gusts(buoy_base, args.buoy)

    availability = compute_gspd_availability(buoy_rows, start_year=AVAILABILITY_START_YEAR)
    train_buoy, test_buoy, last_gspd_month = split_gust_periods(buoy_rows)

    wind_forecasts = {
        "hrdps": wfb.load_forecast(args.hrdps),
        "rdps": wfb.load_forecast(args.rdps),
    }
    gust_raw_forecasts = {
        "hrdps": wfbx.load_gust_forecast(args.hrdps_gust),
        "rdps": wfbx.load_gust_forecast(args.rdps_gust),
    }

    inputs_report: dict[str, Any] = {}
    for input_key, model, lead in wfbx.WIND_INPUTS:
        train_wind = wfbx._match_series(train_buoy, wind_forecasts[model], lead, obs_key="u10")
        test_gust = _match_test_gust_rows(
            test_buoy,
            wind_forecasts[model],
            gust_raw_forecasts[model],
            lead,
        )
        inputs_report[input_key] = _evaluate_input_gusts(
            input_key=input_key,
            model=model,
            lead=lead,
            train_wind=train_wind,
            test_gust=test_gust,
        )

    report: dict[str, Any] = {
        "station": "C46181",
        "dataset": "DFO_MEDS_BUOYS",
        "forecast_source": "Open-Meteo Previous Runs API",
        "anemometer_height_m": wb.ANEMOMETER_HEIGHT_M,
        "anemometer_height_assumed": True,
        "sensor_check": True,
        "max_match_minutes": wfb.MAX_MATCH_MINUTES,
        "ms_to_kt": wfbx.MS_TO_KT,
        "ratio_min_wind_ms": RATIO_MIN_WIND_MS,
        "csi_tie_tolerance": wfbx.CSI_TIE_TOL,
        "min_gale_hours_for_34kt_pick": MIN_GALE_HOURS_FOR_PICK,
        "min_test_hours_warning": MIN_TEST_HOURS_WARNING,
        "rows_loaded": len(buoy_rows),
        "rows_sensor_dropped": load_stats["sensor_dropped"],
        "gspd_availability_by_month": availability,
        "train_bounds": {"start": "2024-01-19", "end": "2024-06-30"},
        "test_bounds": {"start": "2024-07-01", "end_month": last_gspd_month},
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
