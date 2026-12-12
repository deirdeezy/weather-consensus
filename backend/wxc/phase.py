"""P1 snow shares for published forecasts and the registered snow phase replay."""
from __future__ import annotations

import math
import statistics

import numpy as np

BOUNDS = (.5, 1.5)  # wet-bulb degrees C
MIN_MM = .1


def wet_bulb(t, rh):
    """Tw (deg C), Stull (2011), Wet-Bulb Temperature from Relative Humidity
    and Air Temperature, Journal of Applied Meteorology and Climatology 50(11),
    eq. (1), doi:10.1175/JAMC-D-11-0143.1. Approximate range -20 to 50 deg C,
    RH 5 to 99%, except very cold, dry air. Use the supplied RH without clipping.
    """
    return (t * np.arctan(.151977 * np.sqrt(rh + 8.313659)) + np.arctan(t + rh)
            - np.arctan(rh - 1.676331) + .00391838 * rh**1.5 * np.arctan(.023101 * rh)
            - 4.686035)


def hour_share(tw, low=BOUNDS[0], high=BOUNDS[1]):
    if tw is None or not math.isfinite(tw):
        return None
    return 1. if tw <= low else 0. if tw >= high else .5


def weighted_share(hours):
    """(hour share, median mm) pairs. Choose wet hours before omitting missing Tw."""
    wet = [(s, mm) for s, mm in hours if mm is not None and mm >= MIN_MM]
    weights = wet or [(s, 1.) for s, _ in hours]
    total = math.fsum(w for s, w in weights if s is not None)
    return math.fsum(s * w for s, w in weights if s is not None) / total if total else None


def forecast_hour(sources, key, fixes):
    """P1 share and weight. Only temperature needs a daily fix."""
    if not fixes:
        return None, None
    temps = [t - fix for m, fix in fixes.items()
             if (t := sources[m]["temp"].get(key)) is not None]

    def median(field):
        values = [v for s in sources.values() if (v := s.get(field, {}).get(key)) is not None]
        return statistics.median(values) if values else None

    rh = median("rh")
    tw = wet_bulb(statistics.fmean(temps), rh) if temps and rh is not None else None
    return hour_share(tw), median("precip")
