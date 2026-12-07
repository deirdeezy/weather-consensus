"""Pure bias-correction functions for Douglas Channel model wind and gusts.

No file or network access. All correction methods operate on 10 m speeds (m/s)
and meteorological wind direction FROM (degrees true, mapped via
wxc.marine.waves.sector). Every apply function returns a finite, non-negative
float.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Mapping, Sequence
import math
from statistics import median
from typing import Any

from wxc.marine.waves import SECTORS, sector

DEFAULT_LOOKUP_MIN_ROWS = 20
DEFAULT_QMAP_MIN_SECTOR_ROWS = 200
PERCENTILES = tuple(range(1, 100))


def _safe_nonneg(value: float) -> float:
    try:
        val = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(val) or val < 0.0:
        return 0.0
    return val


def _extract_row(row: Any) -> tuple[float, float, float] | None:
    """Extract (forecast_speed, direction_deg, buoy_speed) from a tuple or mapping."""
    if isinstance(row, Mapping):
        fcst = row.get("forecast", row.get("speed", row.get("fcst")))
        direction = row.get("direction", row.get("wdir"))
        buoy = row.get("buoy", row.get("obs"))
    elif isinstance(row, Sequence) and not isinstance(row, (str, bytes)) and len(row) >= 3:
        fcst, direction, buoy = row[0], row[1], row[2]
    else:
        return None
    if fcst is None or direction is None or buoy is None:
        return None
    try:
        f_val = float(fcst)
        d_val = float(direction)
        b_val = float(buoy)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(f_val) and math.isfinite(d_val) and math.isfinite(b_val)):
        return None
    return (max(0.0, f_val), d_val, max(0.0, b_val))


def fit_linear(xs: Iterable[float], ys: Iterable[float]) -> tuple[float, float]:
    """Fit buoy = a + b * forecast by ordinary least squares.

    Returns (a, b). Falls back to (0.0, 1.0) on empty input and (mean(ys), 0.0)
    when all forecast values are identical.
    """
    x_list = list(xs)
    y_list = list(ys)
    if len(x_list) != len(y_list):
        raise ValueError("xs and ys must have the same length")

    pairs: list[tuple[float, float]] = []
    for x, y in zip(x_list, y_list):
        try:
            fx = float(x)
            fy = float(y)
        except (TypeError, ValueError):
            continue
        if math.isfinite(fx) and math.isfinite(fy):
            pairs.append((fx, fy))

    n = len(pairs)
    if n == 0:
        return (0.0, 1.0)

    mx = sum(x for x, _ in pairs) / n
    my = sum(y for _, y in pairs) / n
    sxx = sum((x - mx) ** 2 for x, _ in pairs)
    if sxx <= 1e-15:
        return (float(my), 0.0)
    sxy = sum((x - mx) * (y - my) for x, y in pairs)
    b = sxy / sxx
    a = my - b * mx
    return (float(a), float(b))


def apply_linear(params: Sequence[float] | Mapping[str, float], x: float) -> float:
    """Apply linear correction a + b * x, floored at 0 and guaranteed finite."""
    if isinstance(params, Mapping):
        a = params.get("a")
        b = params.get("b")
    else:
        a, b = params[0], params[1]
    try:
        fa = float(a)
        fb = float(b)
        fx = float(x)
    except (TypeError, ValueError):
        return 0.0
    if not (math.isfinite(fa) and math.isfinite(fb) and math.isfinite(fx)):
        return 0.0
    return _safe_nonneg(fa + fb * fx)


def fit_lookup(rows: Iterable[Any], min_rows: int = DEFAULT_LOOKUP_MIN_ROWS) -> dict[str, Any]:
    """Fit median buoy speed by forecast sector and 1 m/s forecast bin.

    Returns a plain JSON-safe dict with bin medians rounded to 2 decimal places.
    """
    by_sec_bin: dict[str, dict[int, list[float]]] = {name: {} for name in SECTORS}
    by_all_bin: dict[int, list[float]] = {}

    for raw in rows:
        parsed = _extract_row(raw)
        if parsed is None:
            continue
        fcst, direction, buoy = parsed
        sec = sector(direction)
        b = int(math.floor(fcst))
        by_sec_bin[sec].setdefault(b, []).append(buoy)
        by_all_bin.setdefault(b, []).append(buoy)

    sectors_out: dict[str, dict[str, float]] = {}
    for sec in SECTORS:
        sectors_out[sec] = {
            str(b): round(_safe_nonneg(float(median(vals))), 2)
            for b, vals in sorted(by_sec_bin[sec].items())
            if len(vals) >= min_rows
        }

    all_out: dict[str, float] = {
        str(b): round(_safe_nonneg(float(median(vals))), 2)
        for b, vals in sorted(by_all_bin.items())
        if len(vals) >= min_rows
    }

    return {
        "min_rows": int(min_rows),
        "bin_width_ms": 1.0,
        "sectors": sectors_out,
        "all": all_out,
    }


def apply_lookup(table: Mapping[str, Any], speed: float, direction: float) -> float:
    """Apply sector + 1 m/s bin median lookup with fallback and high-wind excess.

    Fallback order:
    1. Populated sector bin for floor(speed).
    2. Populated all-sector bin for floor(speed).
    3. Nearest lower populated all-sector bin; if above the highest populated
       bin, add (speed - (top_bin + 1)) so strong forecasts keep rising.
    4. Raw forecast speed.
    """
    try:
        spd = float(speed)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(spd) or spd < 0.0:
        return 0.0

    b = int(math.floor(spd))
    b_key = str(b)

    sectors_map = table.get("sectors") or {}
    if direction is not None:
        try:
            d_val = float(direction)
        except (TypeError, ValueError):
            d_val = float("nan")
        if math.isfinite(d_val):
            sec = sector(d_val)
            sec_bins = sectors_map.get(sec) or {}
            if b_key in sec_bins:
                return _safe_nonneg(sec_bins[b_key])

    all_bins = table.get("all") or {}
    if b_key in all_bins:
        return _safe_nonneg(all_bins[b_key])

    populated = sorted(int(k) for k in all_bins)
    if not populated:
        return spd

    idx = bisect_left(populated, b)
    if idx == 0:
        return spd

    lower_b = populated[idx - 1]
    base = _safe_nonneg(all_bins[str(lower_b)])
    if b > populated[-1]:
        excess = spd - float(lower_b + 1)
        return _safe_nonneg(base + max(0.0, excess))
    return base


def _percentiles_1_to_99(values: Sequence[float]) -> list[float]:
    """Compute linear-interpolated percentiles 1..99 (exact median at p=50)."""
    ordered = sorted(_safe_nonneg(v) for v in values)
    n = len(ordered)
    out: list[float] = []
    for p in PERCENTILES:
        pos = (p / 100.0) * (n - 1)
        lo = int(math.floor(pos))
        hi = int(math.ceil(pos))
        frac = pos - lo
        val = ordered[lo] + frac * (ordered[hi] - ordered[lo])
        out.append(_safe_nonneg(val))
    return out


def fit_qmap(
    rows: Iterable[Any],
    min_sector_rows: int = DEFAULT_QMAP_MIN_SECTOR_ROWS,
) -> dict[str, Any]:
    """Fit per-sector quantile mapping tables (percentiles 1 to 99).

    Sectors with fewer than min_sector_rows fall back to the all-sector
    distribution. Returns a plain JSON-safe dict.
    """
    all_fcst: list[float] = []
    all_buoy: list[float] = []
    by_sec: dict[str, tuple[list[float], list[float]]] = {name: ([], []) for name in SECTORS}

    for raw in rows:
        parsed = _extract_row(raw)
        if parsed is None:
            continue
        fcst, direction, buoy = parsed
        sec = sector(direction)
        all_fcst.append(fcst)
        all_buoy.append(buoy)
        by_sec[sec][0].append(fcst)
        by_sec[sec][1].append(buoy)

    all_dist = (
        {
            "forecast": _percentiles_1_to_99(all_fcst),
            "buoy": _percentiles_1_to_99(all_buoy),
        }
        if all_fcst
        else None
    )

    sectors_out: dict[str, dict[str, list[float]]] = {}
    sector_counts: dict[str, int] = {}
    for sec in SECTORS:
        fcsts, buoys = by_sec[sec]
        sector_counts[sec] = len(fcsts)
        if len(fcsts) >= min_sector_rows:
            sectors_out[sec] = {
                "forecast": _percentiles_1_to_99(fcsts),
                "buoy": _percentiles_1_to_99(buoys),
            }

    return {
        "min_sector_rows": int(min_sector_rows),
        "percentiles": list(PERCENTILES),
        "all_n": len(all_fcst),
        "sector_counts": sector_counts,
        "all": all_dist,
        "sectors": sectors_out,
    }


def apply_qmap(table: Mapping[str, Any], speed: float, direction: float) -> float:
    """Apply quantile mapping for the forecast's sector (or all-sector fallback).

    Linearly interpolates between percentiles 1 and 99; above the 99th
    percentile, adds (speed - p99_forecast) to p99_buoy.
    """
    try:
        spd = float(speed)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(spd) or spd < 0.0:
        return 0.0

    dist = None
    sectors_map = table.get("sectors") or {}
    if direction is not None:
        try:
            d_val = float(direction)
        except (TypeError, ValueError):
            d_val = float("nan")
        if math.isfinite(d_val):
            dist = sectors_map.get(sector(d_val))
    if dist is None:
        dist = table.get("all")
    if not dist:
        return spd

    fq = dist.get("forecast")
    bq = dist.get("buoy")
    if not fq or not bq or len(fq) != len(bq):
        return spd

    if spd > fq[-1]:
        return _safe_nonneg(bq[-1] + (spd - fq[-1]))
    if spd < fq[0]:
        return _safe_nonneg(bq[0])

    lo = bisect_left(fq, spd)
    hi = bisect_right(fq, spd) - 1
    if lo <= hi:
        mid = 0.5 * (lo + hi)
        m_lo = int(math.floor(mid))
        m_hi = int(math.ceil(mid))
        val = bq[m_lo] + (mid - m_lo) * (bq[m_hi] - bq[m_lo])
        return _safe_nonneg(val)

    span = fq[lo] - fq[lo - 1]
    if span <= 0.0:
        return _safe_nonneg(bq[lo])
    frac = (spd - fq[lo - 1]) / span
    return _safe_nonneg(bq[lo - 1] + frac * (bq[lo] - bq[lo - 1]))
