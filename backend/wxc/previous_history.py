"""Keep a verified copy of the UTC hours used by the nightly Previous Runs scorer."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from functools import lru_cache
from pathlib import Path

DAY = dt.timedelta(days=1)
OVERLAP_DAYS = 7
FIELDS = {"time"} | {f"{variable}_previous_day{lead}"
                     for variable in ("temperature_2m", "precipitation") for lead in range(1, 8)}
GRID = ("latitude", "longitude", "elevation", "utc_offset_seconds", "hourly_units")


@lru_cache(maxsize=12)
def _hours(first: dt.date, last: dt.date) -> list[str]:
    """The endpoint uses timezone=GMT and returns exactly 24 slots per UTC day."""
    return [f"{first + offset * DAY}T{hour:02}:00"
            for offset in range((last - first).days + 1) for hour in range(24)]


def _complete(payload, first, last):
    if not isinstance(payload, dict):
        return False
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict) or set(hourly) != FIELDS:
        return False
    hours = _hours(first, last)
    return (hourly["time"] == hours and all(isinstance(col, list) and len(col) == len(hours)
                                           for col in hourly.values())
            and all(payload.get(k) is not None for k in GRID)
            and payload["utc_offset_seconds"] == 0 and isinstance(payload["hourly_units"], dict)
            and set(payload["hourly_units"]) == FIELDS)


def _digest(payload):
    # Provider-supplied nulls are valid observations of archive availability.
    # A later edit or truncation of our copy must instead force a full request.
    scientific = [payload.get(k) for k in GRID] + [payload["hourly"]]
    return hashlib.sha256(json.dumps(scientific, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read_saved(path: Path, request_key: str):
    """Migrate legacy copies with one full fetch before trusting their provenance."""
    try:
        payload = json.loads(path.read_bytes())
        if payload["_history_request"] == request_key and payload["_history_sha256"] == _digest(payload):
            return payload
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return None


SIGNATURE = ("_history_request", "_history_sha256")
GRID_SNAP_DEG = 0.5  # Open-Meteo answers with its nearest grid cell; the coarsest pool grid is 0.5 deg


def signed(path: Path) -> bool:
    """True when the file on disk carries either half of a signature. A signed
    file that read_saved() did not return failed its integrity or request check."""
    try:
        payload = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return False
    return isinstance(payload, dict) and any(k in payload for k in SIGNATURE)


def _whole_days(payload):
    """A complete response for whatever whole UTC days its time axis covers."""
    try:
        hours = payload["hourly"]["time"]
        first, last = dt.date.fromisoformat(hours[0][:10]), dt.date.fromisoformat(hours[-1][:10])
    except (KeyError, IndexError, TypeError, ValueError):
        return False
    return first <= last and _complete(payload, first, last)


def read_legacy(path: Path, lat: float, lon: float, elevation: float):
    """An unsigned copy written by the default path, for a refusal fallback only
    (never warm reuse). Only a record that never carried a signature, passes the
    same shape checks as a fresh response and answers this place's request (the
    requested elevation, a grid cell beside the requested point) is accepted. A
    signed copy that failed its checks is never recovered here (review, 30 Nov 2026)."""
    try:
        payload = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict) or any(k in payload for k in SIGNATURE) or not _whole_days(payload):
        return None
    try:
        same_place = (float(payload["elevation"]) == float(elevation)
                      and abs(float(payload["latitude"]) - lat) <= GRID_SNAP_DEG
                      and abs(float(payload["longitude"]) - lon) <= GRID_SNAP_DEG)
    except (TypeError, ValueError):
        return None
    return payload if same_place else None


def _prefix(cached, first: dt.date, split: dt.date, last: dt.date):
    """The saved hours from the first training date up to the seven-day overlap,
    or None when the copy does not cover them."""
    hours = cached["hourly"]["time"]
    # Saved copies have passed _complete before their digest was written.
    # We need the entire prefix and must never use a future issue's copy.
    if hours[0] <= f"{first}T00:00" and f"{split - DAY}T23:00" <= hours[-1] <= f"{last}T23:00":
        offset = hours.index(f"{first}T00:00")
        stop = offset + (split - first).days * 24
        return {name: column[offset:stop] for name, column in cached["hourly"].items()}
    return None


def update(cached, request_key, start: str, end: str, get_range):
    first, last = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    split = last - (OVERLAP_DAYS - 1) * DAY
    combined = None
    if cached is not None and first < split:
        prefix = _prefix(cached, first, split, last)
        if prefix is not None:
            fresh = get_range(split.isoformat(), end)
            if _complete(fresh, split, last) and all(fresh[k] == cached[k] for k in GRID):
                combined = dict(fresh)
                combined["hourly"] = {name: prefix[name] + values
                                      for name, values in fresh["hourly"].items()}
    if combined is None:
        combined = get_range(start, end)
        if not _complete(combined, first, last):
            raise ValueError("incomplete Previous Runs backfill")
    return sign(combined, request_key)


def sign(payload, request_key):
    return {**payload, "_history_request": request_key, "_history_sha256": _digest(payload)}


def stitched(cached, full, start: str, end: str):
    """What the warm path would have built tonight: the saved prefix plus the
    full download's last seven days (the same hours a tail request returns).
    None when the saved copy cannot be stitched to this window."""
    first, last = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    split = last - (OVERLAP_DAYS - 1) * DAY
    if cached is None or first >= split or any(cached.get(k) != full.get(k) for k in GRID):
        return None
    prefix = _prefix(cached, first, split, last)
    if prefix is None:
        return None
    cut = (split - first).days * 24
    return {**full, "hourly": {name: prefix[name] + values[cut:] for name, values in full["hourly"].items()}}


def _ranges(dates: list[str], most: int = 20):
    out = []
    for d in dates:
        if out and dt.date.fromisoformat(out[-1][1]) + DAY == dt.date.fromisoformat(d):
            out[-1][1] = d
        else:
            out.append([d, d])
    return out[:most]


def drift(stitched_copy, full):
    """How the full download differs from the stitched history, value by value.
    Both cover the same hours; only the saved prefix can differ."""
    a, b = stitched_copy["hourly"], full["hourly"]
    changed = filled = cleared = 0
    dates, largest = set(), None
    for name in sorted(FIELDS - {"time"}):
        for i, (old, new) in enumerate(zip(a[name], b[name])):
            if old == new:
                continue
            hour = b["time"][i]
            dates.add(hour[:10])
            if old is None:
                filled += 1
            elif new is None:
                cleared += 1
            else:
                changed += 1
                if largest is None or abs(new - old) > abs(largest["full"] - largest["stitched"]):
                    largest = {"field": name, "time": hour, "stitched": old, "full": new}
    days = sorted(dates)
    return {"values_compared": (len(FIELDS) - 1) * len(b["time"]), "values_changed": changed,
            "values_filled": filled, "values_cleared": cleared, "days_affected": len(days),
            "dates": _ranges(days), "largest": largest}
