"""Backtest buoy C46181 wave height estimates driven by forecast wind.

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
- Train B1fix, B1mean, CERC fetches, JONSWAP fetches, and B0 on buoy rows
  2015 to 2020 (measured wind with 5 m to 10 m correction, as in W1).
- Test on buoy rows from 2024-01-19 onward, matched to the nearest forecast
  hour (skip if more than 30 minutes apart or the forecast value is missing).
- Compare wind inputs hrdps, rdps, and blend (mean speed, vector mean of unit
  direction vectors, only when both exist) for lead day1 and day2.
- Evaluate B1fix, B1mean, cerc, jonswap, plus references measured_wind (buoy
  u10 into B1fix) and B0 on the same matched hours, and report forecast wind
  u10 error vs buoy u10 (5 m corrected).
"""
from __future__ import annotations

import argparse
from bisect import bisect_left
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend/scripts"))

import wave_backtest as wb  # noqa: E402
from wxc.marine.waves import SECTORS, estimate, sector  # noqa: E402

DEFAULT_BUOY = ROOT / "data" / "cache" / "marine" / "c46181.csv"
DEFAULT_HRDPS = ROOT / "data" / "cache" / "marine" / "forecast_wind_gem_hrdps_continental.csv"
DEFAULT_RDPS = ROOT / "data" / "cache" / "marine" / "forecast_wind_gem_regional.csv"
DEFAULT_OUT = ROOT / "data" / "cache" / "marine" / "wave_forecast_backtest.json"

TEST_START_UTC = datetime(2024, 1, 19, 0, 0, tzinfo=timezone.utc)
MAX_MATCH_MINUTES = 30
MAX_MATCH_SECONDS = MAX_MATCH_MINUTES * 60

LEADS = ("day1", "day2")
WIND_INPUTS = ("hrdps", "rdps", "blend")
METHODS = ("B1fix", "B1mean", "cerc", "jonswap", "measured_wind", "B0")
METHOD_LABELS = {
    "B1fix": "B1fix",
    "B1mean": "B1mean",
    "cerc": "cerc",
    "jonswap": "jonswap",
    "measured_wind": "measured",
    "B0": "B0",
}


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


def _parse_utc(raw: str | datetime) -> datetime | None:
    if isinstance(raw, datetime):
        if raw.tzinfo is None:
            return raw.replace(tzinfo=timezone.utc)
        return raw.astimezone(timezone.utc)
    text = raw.strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def load_forecast(path: str | Path) -> dict[datetime, dict[str, tuple[float, float] | None]]:
    """Load Open-Meteo Previous Runs wind CSV; empty cells become None."""
    rows: dict[datetime, dict[str, tuple[float, float] | None]] = {}
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            dt = _parse_utc(raw.get("time") or "")
            if dt is None:
                continue
            entry: dict[str, tuple[float, float] | None] = {}
            for lead in LEADS:
                spd = _parse_float(raw.get(f"wind_speed_10m_previous_{lead}"))
                wdir = _parse_float(raw.get(f"wind_direction_10m_previous_{lead}"))
                entry[lead] = (spd, wdir) if (spd is not None and wdir is not None) else None
            rows[dt] = entry
    return rows


def blend_wind(
    first: tuple[float, float] | None,
    second: tuple[float, float] | None,
) -> tuple[float, float] | None:
    """Blend two (speed, direction_deg) winds: mean speed and unit-vector mean direction."""
    if first is None or second is None:
        return None
    u1, d1 = first
    u2, d2 = second
    speed = 0.5 * (u1 + u2)

    r1 = math.radians(d1)
    r2 = math.radians(d2)
    x = math.sin(r1) + math.sin(r2)
    y = math.cos(r1) + math.cos(r2)
    if math.hypot(x, y) < 1e-12:
        direction = d1 % 360.0
    else:
        direction = math.degrees(math.atan2(x, y)) % 360.0
        if direction >= 360.0 - 1e-12:
            direction = 0.0
    return (speed, direction)


def build_blend_forecast(
    hrdps: dict[datetime, dict[str, tuple[float, float] | None]],
    rdps: dict[datetime, dict[str, tuple[float, float] | None]],
) -> dict[datetime, dict[str, tuple[float, float] | None]]:
    """Build hourly blended forecast dictionary on hours present in both models."""
    blended: dict[datetime, dict[str, tuple[float, float] | None]] = {}
    for dt in sorted(set(hrdps) & set(rdps)):
        blended[dt] = {
            lead: blend_wind(hrdps[dt].get(lead), rdps[dt].get(lead))
            for lead in LEADS
        }
    return blended


def match_forecast_hour(
    buoy_time: str | datetime,
    forecast: dict[datetime, dict[str, tuple[float, float] | None]],
    lead: str,
    sorted_times: list[datetime] | None = None,
) -> tuple[datetime, tuple[float, float]] | None:
    """Match buoy timestamp to nearest forecast hour within 30 minutes; None if missing or too far."""
    dt = _parse_utc(buoy_time)
    if dt is None or not forecast:
        return None
    times = sorted_times if sorted_times is not None else sorted(forecast)
    if not times:
        return None

    idx = bisect_left(times, dt)
    candidates: list[datetime] = []
    if idx > 0:
        candidates.append(times[idx - 1])
    if idx < len(times):
        candidates.append(times[idx])

    best_t = min(candidates, key=lambda t: abs((t - dt).total_seconds()))
    if abs((best_t - dt).total_seconds()) > MAX_MATCH_SECONDS:
        return None

    val = forecast[best_t].get(lead)
    if val is None:
        return None
    return (best_t, val)


def evaluate_wind(matched: list[dict]) -> dict:
    """Compute wind speed n, MAE, bias (forecast minus buoy u10), and RMSE."""
    n = len(matched)
    if n == 0:
        return {"n": 0, "mae": None, "bias": None, "rmse": None}
    errs = [m["fcst_u10"] - m["obs_u10"] for m in matched]
    mae = sum(abs(e) for e in errs) / n
    bias = sum(errs) / n
    rmse = math.sqrt(sum(e * e for e in errs) / n)
    return {"n": n, "mae": mae, "bias": bias, "rmse": rmse}


def _match_rows(
    test_rows: list[dict],
    forecast: dict[datetime, dict[str, tuple[float, float] | None]],
    lead: str,
) -> list[dict]:
    sorted_times = sorted(forecast)
    matched: list[dict] = []
    for r in test_rows:
        hit = match_forecast_hour(r["dt"], forecast, lead, sorted_times=sorted_times)
        if hit is None:
            continue
        fcst_dt, (fcst_u10, fcst_wdir) = hit
        matched.append(
            {
                "time": r["time"],
                "forecast_time": fcst_dt.strftime("%Y-%m-%dT%H:%M"),
                "vwh": r["vwh"],
                "obs_u10": r["u10"],
                "obs_wdir": r["wdir"],
                "obs_sector": r["sector"],
                "fcst_u10": fcst_u10,
                "fcst_wdir": fcst_wdir,
                "fcst_sector": sector(fcst_wdir),
            }
        )
    return matched


def _evaluate_matched(matched: list[dict], predictors: dict) -> dict:
    slices = {
        "all": matched,
        "u10_ge_8": [m for m in matched if m["obs_u10"] >= 8.0],
        "vwh_ge_05": [m for m in matched if m["vwh"] >= 0.5],
    }
    slice_results = {
        slice_key: {
            method: wb.evaluate(slice_rows, predictors[method])
            for method in METHODS
        }
        for slice_key, slice_rows in slices.items()
    }
    return {
        "matched_n": len(matched),
        "wind_error": evaluate_wind(matched),
        "slices": slice_results,
    }


def _fmt(value: float | None, signed: bool = False) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.3f}" if signed else f"{value:.3f}"


def _print_report(report: dict) -> None:
    print("Buoy C46181 forecast-wind wave backtest")
    print("Buoy: DFO MEDS C46181 (5 m to 10 m anemometer correction, ASSUMED)")
    print("Forecast wind: Open-Meteo Previous Runs (HRDPS 2.5 km, RDPS 10 km, 10 m)")
    print(
        f"Train: {wb.TRAIN_START_YEAR} to {wb.TRAIN_END_YEAR} (n={report['train_n']}); "
        f"Test buoy rows from {report['test_start_date']} onward (n={report['test_buoy_n']})"
    )
    fetches = report["fitted_fetch_km"]
    if fetches["cerc"] is not None:
        for formula in ("cerc", "jonswap"):
            fmap = fetches[formula]
            parts = "  ".join(f"{sec}={fmap[sec]}" for sec in SECTORS)
            print(f"  fitted fetch (km) {formula:<7}  {parts}")
    if report["b0_median_vwh"] is not None:
        print(f"  B0 train median VWH (m): {report['b0_median_vwh']:.3f}")

    print()
    print("Forecast wind u10 error vs buoy u10 (5 m corrected, m/s):")
    print(f"  {'lead':<6} {'input':<8} {'n':>6} {'MAE':>7} {'bias':>7} {'RMSE':>7}")
    for lead in LEADS:
        for wind_input in WIND_INPUTS:
            we = report["results"][lead][wind_input]["wind_error"]
            print(
                f"  {lead:<6} {wind_input:<8} {we['n']:>6d} "
                f"{_fmt(we['mae']):>7} {_fmt(we['bias'], signed=True):>7} {_fmt(we['rmse']):>7}"
            )

    for lead in LEADS:
        for wind_input in WIND_INPUTS:
            entry = report["results"][lead][wind_input]
            print()
            print(f"[{lead} / {wind_input}] matched n={entry['matched_n']}")
            print(f"  {'slice':<10} {'method':<9} {'n':>6} {'MAE':>7} {'bias':>7} {'RMSE':>7} {'<=0.2m':>7}")
            for slice_key, slice_label in wb.SLICE_LABELS:
                for method in METHODS:
                    m = entry["slices"][slice_key][method]
                    print(
                        f"  {slice_label:<10} {METHOD_LABELS[method]:<9} {m['n']:>6d} "
                        f"{_fmt(m['mae']):>7} {_fmt(m['bias'], signed=True):>7} "
                        f"{_fmt(m['rmse']):>7} {_fmt(m['within_02']):>7}"
                    )


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser(
        description="Backtest Douglas Channel wave height estimates driven by forecast wind."
    )
    parser.add_argument("--buoy", type=Path, default=DEFAULT_BUOY, help="Path to buoy C46181 CSV.")
    parser.add_argument("--hrdps", type=Path, default=DEFAULT_HRDPS, help="Path to HRDPS forecast wind CSV.")
    parser.add_argument("--rdps", type=Path, default=DEFAULT_RDPS, help="Path to RDPS forecast wind CSV.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Path to output JSON report.")
    args = parser.parse_args(argv)

    buoy_rows = wb.load(args.buoy)
    train_rows = [r for r in buoy_rows if wb.TRAIN_START_YEAR <= r["year"] <= wb.TRAIN_END_YEAR]

    test_rows: list[dict] = []
    for r in buoy_rows:
        dt = _parse_utc(r["time"])
        if dt is not None and dt >= TEST_START_UTC:
            test_rows.append({**r, "dt": dt})

    hrdps = load_forecast(args.hrdps)
    rdps = load_forecast(args.rdps)
    blend = build_blend_forecast(hrdps, rdps)
    forecasts = {"hrdps": hrdps, "rdps": rdps, "blend": blend}

    if not train_rows:
        fetches = {"cerc": None, "jonswap": None}
        b0 = None
        empty_slices = {
            slice_key: {method: wb.evaluate([], lambda _r: 0.0) for method in METHODS}
            for slice_key, _ in wb.SLICE_LABELS
        }
        results = {}
        for lead in LEADS:
            results[lead] = {}
            for wind_input in WIND_INPUTS:
                matched = _match_rows(test_rows, forecasts[wind_input], lead)
                results[lead][wind_input] = {
                    "matched_n": len(matched),
                    "wind_error": evaluate_wind(matched),
                    "slices": empty_slices,
                }
    else:
        fetches = {
            "cerc": wb.fit(train_rows, "cerc"),
            "jonswap": wb.fit(train_rows, "jonswap"),
        }
        b0, predict_b0, _ = wb.fit_baselines(train_rows)
        predict_b1fix = wb.fit_lookup(train_rows, stat="median")
        predict_b1mean = wb.fit_lookup(train_rows, stat="mean")
        predictors = {
            "B1fix": lambda m: predict_b1fix({"u10": m["fcst_u10"], "sector": m["fcst_sector"]}),
            "B1mean": lambda m: predict_b1mean({"u10": m["fcst_u10"], "sector": m["fcst_sector"]}),
            "cerc": lambda m: estimate(m["fcst_u10"], m["fcst_wdir"], fetches["cerc"], formula="cerc"),
            "jonswap": lambda m: estimate(m["fcst_u10"], m["fcst_wdir"], fetches["jonswap"], formula="jonswap"),
            "measured_wind": lambda m: predict_b1fix({"u10": m["obs_u10"], "sector": m["obs_sector"]}),
            "B0": predict_b0,
        }
        results = {}
        for lead in LEADS:
            results[lead] = {}
            for wind_input in WIND_INPUTS:
                matched = _match_rows(test_rows, forecasts[wind_input], lead)
                results[lead][wind_input] = _evaluate_matched(matched, predictors)

    report = {
        "station": "C46181",
        "dataset": "DFO_MEDS_BUOYS",
        "forecast_source": "Open-Meteo Previous Runs API",
        "anemometer_height_m": wb.ANEMOMETER_HEIGHT_M,
        "anemometer_height_assumed": True,
        "max_match_minutes": MAX_MATCH_MINUTES,
        "train_years": [wb.TRAIN_START_YEAR, wb.TRAIN_END_YEAR],
        "test_start_date": TEST_START_UTC.strftime("%Y-%m-%d"),
        "train_n": len(train_rows),
        "test_buoy_n": len(test_rows),
        "fitted_fetch_km": fetches,
        "b0_median_vwh": b0,
        "results": results,
    }

    _print_report(report)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    main()
