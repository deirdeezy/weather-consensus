"""Pure helpers to apply fitted buoy-calibrated wind corrections to marine model grids.

File reading lives only in load(path). All other functions are pure and never mutate inputs.
"""
from __future__ import annotations

from collections.abc import Mapping
import json
import math
from pathlib import Path
from typing import Any

from wxc.marine import wind_fix

REQUIRED_INPUTS = ("hrdps_day1", "rdps_day1", "rdps_day2")
VALID_METHODS = frozenset({"qmap", "lookup"})


def _valid_entry(entry: Any) -> bool:
    return (
        isinstance(entry, Mapping)
        and entry.get("method") in VALID_METHODS
        and isinstance(entry.get("table"), Mapping)
        and bool(entry["table"])
    )


def load(path: str | Path | None) -> dict[str, Any] | None:
    """Read and validate a marine wind-fix JSON file. Returns None on any problem."""
    if path is None:
        return None
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(doc, dict):
        return None
    if type(doc.get("version")) is not int or doc["version"] != 1:
        return None
    inputs = doc.get("inputs")
    if not isinstance(inputs, dict):
        return None
    for key in REQUIRED_INPUTS:
        if not _valid_entry(inputs.get(key)):
            return None
    return doc


def table_key(model_id: Any, lead_h: Any) -> str | None:
    """Map a model ID and forecast lead (hours) to its wind-fix table key, or None."""
    if lead_h is None or isinstance(lead_h, bool):
        return None
    try:
        lead = float(lead_h)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(lead):
        return None
    lead = max(0.0, lead)
    if model_id == "gem_hrdps_continental":
        return "hrdps_day1" if lead < 48.0 else None
    if model_id == "gem_regional":
        return "rdps_day1" if lead < 48.0 else "rdps_day2"
    return None


def _apply_table(entry: Mapping[str, Any], speed_ms: float, direction: float) -> float:
    method = entry["method"]
    table = entry["table"]
    if method == "qmap":
        return wind_fix.apply_qmap(table, speed_ms, direction)
    return wind_fix.apply_lookup(table, speed_ms, direction)


def adjust_grid(grid: Mapping[str, Any], fix: Mapping[str, Any] | None) -> dict[str, Any]:
    """Return a new grid dict with buoy-calibrated winds and gusts; input is untouched."""
    run = grid["run"]
    model_id = grid.get("id")
    inputs = fix.get("inputs") if isinstance(fix, Mapping) else None
    new_hours: list[dict[str, Any]] = []
    changed = False

    for row in grid.get("hours", []):
        raw_wind = row.get("wind")
        raw_gust = row.get("gust")
        direction = row.get("direction")
        lead_h = (row["time"] - run) / 3600.0
        key = table_key(model_id, lead_h)
        entry = inputs.get(key) if isinstance(inputs, Mapping) and key is not None else None

        if _valid_entry(entry) and raw_wind is not None and direction is not None:
            corr_ms = _apply_table(entry, raw_wind / 3.6, direction)
            corr_kmh = round(corr_ms * 3.6, 2)
            final_wind = max(raw_wind, corr_kmh)
            final_gust = max(raw_gust, final_wind) if raw_gust is not None else final_wind
            if final_wind != raw_wind or final_gust != raw_gust:
                changed = True
            new_row = {
                **row,
                "wind": final_wind,
                "wind_model": raw_wind,
                "gust": final_gust,
                "gust_model": raw_gust,
            }
        else:
            new_row = {
                **row,
                "wind_model": raw_wind,
                "gust_model": raw_gust,
            }
        new_hours.append(new_row)

    return {
        **grid,
        "hours": new_hours,
        "wind_adjusted": fix is not None and changed,
    }
