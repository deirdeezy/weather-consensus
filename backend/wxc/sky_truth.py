"""Daily sky truth from GOES-18 cloud/radiation and ECCC observer sky terms.

Pure functions, no network. Shared between backend/scripts/sky_experiments.py
and backend/scripts/sky_nightly.py.
"""
from __future__ import annotations

import datetime as dt

from . import sky
from .nowcast import hour_key, sky_class

MIN_ELEV = 5.0
SUN_PCT = 90.0
SYNOPTIC = range(0, 24, 3)
MIN_GOES_HOURS = 3
MIN_OBSERVER_HOURS = 2
DSR_MIN_ELEV = 15.0
DSR_CLEAR_RATIO = 0.6


def summarize_samples(
    samples: list[tuple[float, bool]],
    lat: float,
    lon: float,
    day: dt.date,
    dsr: dict[str, float] | None = None,
) -> dict:
    """Summarize (cloud_pct, sun_seen) samples into daily sky truth."""
    cloud = sum(c for c, _ in samples) / len(samples)
    sun = any(s for _, s in samples)
    cls = sky_class(cloud)
    word = "sunny" if cls == "clear" else "partly" if cls == "partly" else ("breaks" if sun else "cloudy")
    ks = []
    if dsr:
        for t in sky.local_day_times(lat, lon, day, DSR_MIN_ELEV):
            w = dsr.get(hour_key(t))
            if w is not None:
                ks.append(w / sky.clear_sky_ghi(sky.solar_elevation(lat, lon, t + dt.timedelta(minutes=5))))
    return {
        "cloud": cloud,
        "cls": cls,
        "sun": sun,
        "word": word,
        "hours": len(samples),
        "sun_dsr": (max(ks) >= DSR_CLEAR_RATIO) if ks else None,
    }


def goes_day(
    hours: dict[str, float],
    lat: float,
    lon: float,
    day: dt.date,
    dsr: dict[str, float] | None = None,
) -> dict | None:
    """Daily sky truth from GOES-18 hourly cloud % (and optional DSR W/m2)."""
    times = sky.local_day_times(lat, lon, day, MIN_ELEV)
    samples = []
    for t in times:
        c = hours.get(hour_key(t))
        if c is not None:
            samples.append((c, c <= SUN_PCT))
    if len(samples) < MIN_GOES_HOURS:
        return None
    return summarize_samples(samples, lat, lon, day, dsr)


def observer_day(
    terms: dict[str, str],
    lat: float,
    lon: float,
    day: dt.date,
    dsr: dict[str, float] | None = None,
) -> dict | None:
    """Daily sky truth from ECCC observer sky terms at daylit synoptic hours."""
    times = sky.local_day_times(lat, lon, day, MIN_ELEV, SYNOPTIC)
    samples = []
    for t in times:
        term = terms.get(hour_key(t))
        c = sky.term_cloud(term)
        if c is not None:
            samples.append((c, bool(sky.term_sun(term))))
    if len(samples) < MIN_OBSERVER_HOURS:
        return None
    return summarize_samples(samples, lat, lon, day, dsr)
