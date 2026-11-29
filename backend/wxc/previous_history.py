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


def read_legacy(path: Path):
    """An unsigned copy from the default path, for a refusal fallback only (never warm reuse)."""
    try:
        payload = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) and isinstance(payload.get("hourly"), dict) else None


def update(cached, request_key, start: str, end: str, get_range):
    first, last = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    split = last - (OVERLAP_DAYS - 1) * DAY
    combined = None
    if cached is not None and first < split:
        hours = cached["hourly"]["time"]
        # Saved copies have passed _complete before their digest was written.
        # We need the entire prefix and must never use a future issue's copy.
        if hours[0] <= f"{first}T00:00" and f"{split - DAY}T23:00" <= hours[-1] <= f"{last}T23:00":
            fresh = get_range(split.isoformat(), end)
            if _complete(fresh, split, last) and all(fresh[k] == cached[k] for k in GRID):
                offset = hours.index(f"{first}T00:00")
                stop = offset + (split - first).days * 24
                combined = dict(fresh)
                combined["hourly"] = {name: cached["hourly"][name][offset:stop] + values
                                      for name, values in fresh["hourly"].items()}
    if combined is None:
        combined = get_range(start, end)
        if not _complete(combined, first, last):
            raise ValueError("incomplete Previous Runs backfill")
    return {**combined, "_history_request": request_key, "_history_sha256": _digest(combined)}
