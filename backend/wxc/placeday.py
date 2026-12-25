"""The day a searched place's high, low and rain belong to.

- British Columbia: ECCC's climate day, 06 UTC to 06 UTC (wxc.daily), the day its station readings
  and the published places there use (https://climate.weather.gc.ca/glossary_e.html).
- United States: midnight to midnight local standard time, all year. "This does not change during
  daylight saving time, so the daily observation period during daylight saving time spans from
  1 AM to 1 AM" (https://www.weather.gov/lot/weather_observations_faq, checked 25 Dec 2026).
- Everywhere else: the place's own calendar day, so 23 or 25 hours long when its clocks change.

A day holds the whole UTC hours that fall in it. Published places keep the ECCC climate day: their
scores are built on it. Same rule in web/js/point/core.js and ClimateDay.swift;
tests/fixtures/region/days.json keeps the three equal. Times are naive UTC, as in wxc.hourly.
"""
from __future__ import annotations

import datetime as dt
import functools
from zoneinfo import ZoneInfo

from .daily import CLIMATE_DAY_OFFSET_H
from .region import is_bc, is_us

HOUR = dt.timedelta(hours=1)


def zone_of(place: dict) -> str | None:
    """The time zone whose day a place uses, or None for the ECCC climate day."""
    pid, zone = str(place.get("id") or ""), place.get("timezone")
    searched = pid == "point" or pid.startswith("point-")
    return zone if searched and zone and not is_bc(zone) else None


def _offset(zone: str, t: dt.datetime) -> dt.timedelta:
    return t.replace(tzinfo=dt.timezone.utc).astimezone(ZoneInfo(zone)).utcoffset()


@functools.lru_cache(maxsize=256)
def _standard_offset(zone: str, year: int) -> dt.timedelta:
    return min(_offset(zone, dt.datetime(year, 1, 1)), _offset(zone, dt.datetime(year, 7, 1)))


def date_at(t: dt.datetime, zone: str | None) -> dt.date:
    if zone is None or is_bc(zone):
        shift = dt.timedelta(hours=CLIMATE_DAY_OFFSET_H)
    else:
        shift = _standard_offset(zone, t.year) if is_us(zone) else _offset(zone, t)
    return (t + shift).date()


@functools.lru_cache(maxsize=4096)
def start_of(date: dt.date, zone: str | None) -> dt.datetime:
    """The first whole UTC hour of that day. Zones run from UTC-12 to UTC+14."""
    t = dt.datetime.combine(date, dt.time(0)) - 15 * HOUR
    while date_at(t, zone) < date:
        t += HOUR
    return t


def hours_of(date: dt.date, zone: str | None) -> list[dt.datetime]:
    start, end = start_of(date, zone), start_of(date + dt.timedelta(days=1), zone)
    return [start + k * HOUR for k in range((end - start) // HOUR)]


def described(zone: str | None) -> str:
    """verification.day_condition_hours in the published document."""
    if zone is None or is_bc(zone):
        return "the climate day, 06 UTC to 06 UTC, the same 24 hours as the day's high, low and precipitation"
    clock = "local standard time" if is_us(zone) else "local time"
    return f"the place's own day, midnight to midnight {clock}, the same hours as the day's high, low and precipitation"
