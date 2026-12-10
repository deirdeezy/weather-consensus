"""Quantify model wind bias against buoy C46181 (Nanakwa Shoal).

Sources:
- Buoy CSV: data/cache/marine/c46181.csv (DFO MEDS via CIOOS Pacific ERDDAP,
  dataset DFO_MEDS_BUOYS, station C46181), loaded with wave_backtest.load
  including the two-anemometer sensor agreement check.
- Forecast wind CSVs (Open-Meteo Previous Runs API, 10 m wind):
  - data/cache/marine/forecast_wind_gem_hrdps_continental.csv (ECCC HRDPS 2.5 km)
  - data/cache/marine/forecast_wind_gem_regional.csv (ECCC RDPS 10 km)

Fixed evaluation plan:
- Wind inputs: hrdps day1, rdps day1, rdps day2, blend day1 (same matching and
  blend rules as wave_forecast_backtest).
- Periods reported separately by buoy UTC time:
  - "2025+": 2025-01-01 onward (main result)
  - "2024": 2024-01-19 to 2024-12-31
- Buoy wind adjusted to 10 m with to_10m(WSPD, 5) (5 m ASSUMED); main table is
  also reported with no height correction (raw WSPD).
- Per input and period: n, mean forecast, mean buoy, bias (forecast minus buoy),
  and MAE in m/s and knots (1 m/s = 1.943844 kt).
- By buoy 10 m speed bin [0,4), [4,8), [8,12), [12,inf) m/s: n, mean forecast,
  mean buoy, and bias.
- By forecast direction sector (wxc.marine.waves.sector) for hours with buoy
  10 m wind >= 8 m/s: n and bias.
- Strong-wind detection at the ECCC 20 kt threshold (buoy 10 m >= 20 kt):
  hits, misses, false alarms, probability of detection (POD), and false alarm
  ratio (FAR).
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
from wxc.marine.waves import SECTORS, sector  # noqa: E402

DEFAULT_BUOY = wfb.DEFAULT_BUOY
DEFAULT_HRDPS = wfb.DEFAULT_HRDPS
DEFAULT_RDPS = wfb.DEFAULT_RDPS
DEFAULT_OUT = ROOT / "data" / "cache" / "marine" / "marine_wind_bias.json"

MS_TO_KT = 1.943844
STRONG_WIND_KT = 20.0
SECTOR_MIN_BUOY_MS = 8.0

PERIOD_2024_START_UTC = datetime(2024, 1, 19, 0, 0, tzinfo=timezone.utc)
PERIOD_2025_START_UTC = datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc)
PERIOD_ORDER = ("2025+", "2024")

WIND_INPUTS = (
    ("hrdps_day1", "hrdps", "day1"),
    ("rdps_day1", "rdps", "day1"),
    ("rdps_day2", "rdps", "day2"),
    ("blend_day1", "blend", "day1"),
)

SPEED_BINS = ("[0,4)", "[4,8)", "[8,12)", "[12,inf)")


def ms_to_kt(speed_ms: float) -> float:
    """Convert wind speed from m/s to knots."""
    return speed_ms * MS_TO_KT


def speed_bin(u10_ms: float) -> str:
    """Assign a 10 m buoy speed (m/s) to its evaluation bin."""
    if u10_ms < 4.0:
        return "[0,4)"
    if u10_ms < 8.0:
        return "[4,8)"
    if u10_ms < 12.0:
        return "[8,12)"
    return "[12,inf)"


def split_periods(buoy_rows: list[dict]) -> dict[str, list[dict]]:
    """Split buoy rows by UTC time into '2025+' (2025-01-01+) and '2024' (2024-01-19 to 2024-12-31)."""
    periods: dict[str, list[dict]] = {"2025+": [], "2024": []}
    for row in buoy_rows:
        dt = wfb._parse_utc(row["dt"] if "dt" in row else row["time"])
        if dt is None or dt < PERIOD_2024_START_UTC:
            continue
        tagged = {**row, "dt": dt}
        if dt < PERIOD_2025_START_UTC:
            periods["2024"].append(tagged)
        else:
            periods["2025+"].append(tagged)
    return periods


def _match_wind_rows(
    buoy_rows: list[dict],
    forecast: dict[datetime, dict[str, tuple[float, float] | None]],
    lead: str,
) -> list[dict]:
    """Match buoy rows to nearest forecast hour within 30 minutes using W2 matching."""
    sorted_times = sorted(forecast)
    matched: list[dict] = []
    for row in buoy_rows:
        hit = wfb.match_forecast_hour(row["dt"], forecast, lead, sorted_times=sorted_times)
        if hit is None:
            continue
        fcst_dt, (fcst_u10, fcst_wdir) = hit
        matched.append(
            {
                "time": row["time"],
                "forecast_time": fcst_dt.strftime("%Y-%m-%dT%H:%M"),
                "obs_u10": row["u10"],
                "obs_wspd": row["wspd"],
                "fcst_u10": fcst_u10,
                "fcst_wdir": fcst_wdir,
                "fcst_sector": sector(fcst_wdir),
            }
        )
    return matched


def summarize_pairs(pairs_ms: list[tuple[float, float]]) -> dict:
    """Compute n, mean forecast, mean buoy, bias (forecast minus buoy), and MAE in m/s and kt."""
    n = len(pairs_ms)
    if n == 0:
        return {
            "n": 0,
            "mean_forecast_ms": None,
            "mean_buoy_ms": None,
            "bias_ms": None,
            "mae_ms": None,
            "mean_forecast_kt": None,
            "mean_buoy_kt": None,
            "bias_kt": None,
            "mae_kt": None,
        }
    mean_fcst = sum(f for f, _ in pairs_ms) / n
    mean_buoy = sum(b for _, b in pairs_ms) / n
    errs = [f - b for f, b in pairs_ms]
    bias = sum(errs) / n
    mae = sum(abs(e) for e in errs) / n
    return {
        "n": n,
        "mean_forecast_ms": mean_fcst,
        "mean_buoy_ms": mean_buoy,
        "bias_ms": bias,
        "mae_ms": mae,
        "mean_forecast_kt": ms_to_kt(mean_fcst),
        "mean_buoy_kt": ms_to_kt(mean_buoy),
        "bias_kt": ms_to_kt(bias),
        "mae_kt": ms_to_kt(mae),
    }


def evaluate_speed_bins(matched: list[dict]) -> dict[str, dict]:
    """Compute n, mean forecast, mean buoy, and bias per 10 m buoy speed bin."""
    grouped: dict[str, list[tuple[float, float]]] = {label: [] for label in SPEED_BINS}
    for row in matched:
        grouped[speed_bin(row["obs_u10"])].append((row["fcst_u10"], row["obs_u10"]))

    out: dict[str, dict] = {}
    for label in SPEED_BINS:
        pairs = grouped[label]
        n = len(pairs)
        if n == 0:
            out[label] = {
                "n": 0,
                "mean_forecast_ms": None,
                "mean_buoy_ms": None,
                "bias_ms": None,
                "mean_forecast_kt": None,
                "mean_buoy_kt": None,
                "bias_kt": None,
            }
            continue
        mean_fcst = sum(f for f, _ in pairs) / n
        mean_buoy = sum(b for _, b in pairs) / n
        bias = mean_fcst - mean_buoy
        out[label] = {
            "n": n,
            "mean_forecast_ms": mean_fcst,
            "mean_buoy_ms": mean_buoy,
            "bias_ms": bias,
            "mean_forecast_kt": ms_to_kt(mean_fcst),
            "mean_buoy_kt": ms_to_kt(mean_buoy),
            "bias_kt": ms_to_kt(bias),
        }
    return out


def evaluate_sectors(matched: list[dict], min_buoy_ms: float = SECTOR_MIN_BUOY_MS) -> dict[str, dict]:
    """Compute n and bias by forecast direction sector for hours with buoy 10 m wind >= min_buoy_ms."""
    grouped: dict[str, list[float]] = {name: [] for name in SECTORS}
    for row in matched:
        if row["obs_u10"] >= min_buoy_ms:
            grouped[row["fcst_sector"]].append(row["fcst_u10"] - row["obs_u10"])

    out: dict[str, dict] = {}
    for name in SECTORS:
        errs = grouped[name]
        n = len(errs)
        if n == 0:
            out[name] = {"n": 0, "bias_ms": None, "bias_kt": None}
            continue
        bias = sum(errs) / n
        out[name] = {"n": n, "bias_ms": bias, "bias_kt": ms_to_kt(bias)}
    return out


def evaluate_strong_wind(
    pairs_kt: list[tuple[float, float]],
    threshold_kt: float = STRONG_WIND_KT,
) -> dict:
    """Evaluate strong-wind detection on (forecast_kt, buoy_kt) pairs at threshold_kt."""
    hits = 0
    misses = 0
    false_alarms = 0
    for fcst_kt, buoy_kt in pairs_kt:
        fcst_event = fcst_kt >= threshold_kt
        buoy_event = buoy_kt >= threshold_kt
        if fcst_event and buoy_event:
            hits += 1
        elif buoy_event and not fcst_event:
            misses += 1
        elif fcst_event and not buoy_event:
            false_alarms += 1

    observed_events = hits + misses
    forecast_events = hits + false_alarms
    pod = hits / observed_events if observed_events > 0 else None
    far = false_alarms / forecast_events if forecast_events > 0 else None
    return {
        "threshold_kt": threshold_kt,
        "hits": hits,
        "misses": misses,
        "false_alarms": false_alarms,
        "pod": pod,
        "far": far,
    }


def _evaluate_matched(model: str, lead: str, matched: list[dict]) -> dict:
    pairs_10m = [(m["fcst_u10"], m["obs_u10"]) for m in matched]
    pairs_raw = [(m["fcst_u10"], m["obs_wspd"]) for m in matched]
    pairs_kt = [(ms_to_kt(m["fcst_u10"]), ms_to_kt(m["obs_u10"])) for m in matched]
    return {
        "model": model,
        "lead": lead,
        "overall": summarize_pairs(pairs_10m),
        "overall_no_height_correction": summarize_pairs(pairs_raw),
        "by_speed_bin": evaluate_speed_bins(matched),
        "by_forecast_sector_ge_8ms": evaluate_sectors(matched),
        "strong_wind_20kt": evaluate_strong_wind(pairs_kt),
    }


def _fmt(value: float | None, digits: int = 2, signed: bool = False) -> str:
    if value is None:
        return "n/a"
    fmt = f"{{:{'+' if signed else ''}.{digits}f}}"
    return fmt.format(value)


def _print_main_table(title: str, period_data: dict[str, dict], key: str) -> None:
    print(f"  {title}")
    print(
        f"  {'input':<11} {'n':>6} {'fcst m/s':>8} {'buoy m/s':>8} {'bias m/s':>8} {'MAE m/s':>8} "
        f"{'fcst kt':>8} {'buoy kt':>8} {'bias kt':>8} {'MAE kt':>7}"
    )
    for input_key, _, _ in WIND_INPUTS:
        m = period_data[input_key][key]
        print(
            f"  {input_key:<11} {m['n']:>6d} "
            f"{_fmt(m['mean_forecast_ms']):>8} {_fmt(m['mean_buoy_ms']):>8} "
            f"{_fmt(m['bias_ms'], signed=True):>8} {_fmt(m['mae_ms']):>8} "
            f"{_fmt(m['mean_forecast_kt']):>8} {_fmt(m['mean_buoy_kt']):>8} "
            f"{_fmt(m['bias_kt'], signed=True):>8} {_fmt(m['mae_kt']):>7}"
        )


def _print_report(report: dict) -> None:
    print("Buoy C46181 (Nanakwa Shoal) model wind bias report")
    print("Buoy: DFO MEDS C46181, anemometer height 5 m (ASSUMED) adjusted to 10 m via to_10m")
    print("Forecast wind: Open-Meteo Previous Runs (HRDPS 2.5 km, RDPS 10 km, 10 m)")
    print(
        f"Rows loaded after cleaning: {report['rows_loaded']} "
        f"(dropped by sensor check: {report['rows_sensor_dropped']})"
    )

    for period in PERIOD_ORDER:
        period_data = report["periods"][period]
        bounds = report["period_bounds"][period]
        span = f"{bounds['start']} onward" if bounds["end"] is None else f"{bounds['start']} to {bounds['end']}"
        print()
        print(f"=== Period {period} ({span}, buoy rows n={report['period_buoy_n'][period]}) ===")
        _print_main_table("Main table (buoy 5 m to 10 m, ASSUMED):", period_data, "overall")
        print()
        _print_main_table("Main table (no height correction, raw buoy WSPD):", period_data, "overall_no_height_correction")

        print()
        print("  By buoy 10 m speed bin (m/s):")
        print(f"  {'input':<11} {'bin':<9} {'n':>6} {'fcst m/s':>8} {'buoy m/s':>8} {'bias m/s':>8}")
        for input_key, _, _ in WIND_INPUTS:
            bins = period_data[input_key]["by_speed_bin"]
            for bin_label in SPEED_BINS:
                b = bins[bin_label]
                print(
                    f"  {input_key:<11} {bin_label:<9} {b['n']:>6d} "
                    f"{_fmt(b['mean_forecast_ms']):>8} {_fmt(b['mean_buoy_ms']):>8} "
                    f"{_fmt(b['bias_ms'], signed=True):>8}"
                )

        print()
        print("  By forecast sector for buoy 10 m >= 8 m/s:")
        print(f"  {'input':<11} {'sector':<8} {'n':>6} {'bias m/s':>8} {'bias kt':>8}")
        for input_key, _, _ in WIND_INPUTS:
            sectors = period_data[input_key]["by_forecast_sector_ge_8ms"]
            for sec_name in SECTORS:
                s = sectors[sec_name]
                print(
                    f"  {input_key:<11} {sec_name:<8} {s['n']:>6d} "
                    f"{_fmt(s['bias_ms'], signed=True):>8} {_fmt(s['bias_kt'], signed=True):>8}"
                )

        print()
        print("  Strong wind (>= 20 kt, buoy 10 m event):")
        print(f"  {'input':<11} {'hits':>6} {'misses':>7} {'false_al':>8} {'POD':>7} {'FAR':>7}")
        for input_key, _, _ in WIND_INPUTS:
            sw = period_data[input_key]["strong_wind_20kt"]
            print(
                f"  {input_key:<11} {sw['hits']:>6d} {sw['misses']:>7d} {sw['false_alarms']:>8d} "
                f"{_fmt(sw['pod'], digits=4):>7} {_fmt(sw['far'], digits=4):>7}"
            )


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser(
        description="Measure ECCC HRDPS/RDPS model wind bias against buoy C46181 (Nanakwa Shoal)."
    )
    parser.add_argument("--buoy", type=Path, default=DEFAULT_BUOY, help="Path to buoy C46181 CSV.")
    parser.add_argument("--hrdps", type=Path, default=DEFAULT_HRDPS, help="Path to HRDPS forecast wind CSV.")
    parser.add_argument("--rdps", type=Path, default=DEFAULT_RDPS, help="Path to RDPS forecast wind CSV.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Path to output JSON report.")
    args = parser.parse_args(argv)

    load_stats: dict[str, int] = {}
    buoy_rows = wb.load(args.buoy, stats=load_stats)
    period_rows = split_periods(buoy_rows)

    hrdps = wfb.load_forecast(args.hrdps)
    rdps = wfb.load_forecast(args.rdps)
    blend = wfb.build_blend_forecast(hrdps, rdps)
    forecasts = {"hrdps": hrdps, "rdps": rdps, "blend": blend}

    periods_report: dict[str, dict[str, dict]] = {}
    for period in PERIOD_ORDER:
        periods_report[period] = {}
        for input_key, model, lead in WIND_INPUTS:
            matched = _match_wind_rows(period_rows[period], forecasts[model], lead)
            periods_report[period][input_key] = _evaluate_matched(model, lead, matched)

    report = {
        "station": "C46181",
        "dataset": "DFO_MEDS_BUOYS",
        "forecast_source": "Open-Meteo Previous Runs API",
        "anemometer_height_m": wb.ANEMOMETER_HEIGHT_M,
        "anemometer_height_assumed": True,
        "max_match_minutes": wfb.MAX_MATCH_MINUTES,
        "ms_to_kt": MS_TO_KT,
        "strong_wind_kt": STRONG_WIND_KT,
        "rows_loaded": len(buoy_rows),
        "rows_sensor_dropped": load_stats["sensor_dropped"],
        "period_bounds": {
            "2025+": {"start": "2025-01-01", "end": None},
            "2024": {"start": "2024-01-19", "end": "2024-12-31"},
        },
        "period_buoy_n": {period: len(period_rows[period]) for period in PERIOD_ORDER},
        "periods": periods_report,
    }

    _print_report(report)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    main()
