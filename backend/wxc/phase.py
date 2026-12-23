"""Snow shares and amounts for published forecasts and the registered snow phase replay."""
from __future__ import annotations

import math
import statistics

import numpy as np
import pandas as pd

from . import consensus as cs

BOUNDS = (.5, 1.5)  # wet-bulb degrees C
MIN_MM = .1
# Snow lost to melting (docs/ALGORITHM.md, 22 Dec 2026): none at a wet-bulb of MELT_FROM
# or colder, rising in a straight line to MELT_MM an hour at MELT_FULL or warmer.
MELT_FROM, MELT_FULL, MELT_MM = -.5, 1., .5
CUT = 2.  # a source is left out of the call while its squared error is over this many times the median's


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
    wet = [(s, mm) for s, mm, *_ in hours if mm is not None and mm >= MIN_MM]
    weights = wet or [(s, 1.) for s, *_ in hours]
    total = math.fsum(w for s, w in weights if s is not None)
    return math.fsum(s * w for s, w in weights if s is not None) / total if total else None


def snow_water(share, mm, tw):
    """One hour's water (mm) that piles up as snow, 1 mm to 1 cm: the snow less melting."""
    if share is None or mm is None:
        return None
    melt = 0. if tw is None else MELT_MM * min(max((tw - MELT_FROM) / (MELT_FULL - MELT_FROM), 0.), 1.)
    return max(share * mm - melt, 0.)


def day_snow_water(hours, day_mm):
    """The day's snow: its published water spread over the hours as the models' median amounts."""
    wet = [(s, mm, tw) for s, mm, tw in hours if mm is not None and mm >= MIN_MM]
    total = math.fsum(mm for _, mm, _ in wet)
    if day_mm is None or not total or any(s is None for s, *_ in wet):
        return None
    return math.fsum(snow_water(s, mm * day_mm / total, tw) for s, mm, tw in wet)


def fell_as_snow(hours):
    """New snow in cm when every wet hour measured was cold enough for snow alone, else None.
    hours: (gauge mm, air temperature, relative humidity) of each past hour. Same wet-bulb line,
    10 to 1 and melting as the forecast snow."""
    wet = [(mm, None if t is None or rh is None else float(wet_bulb(t, rh))) for mm, t, rh in hours
           if mm is not None and mm >= MIN_MM]
    if not wet or any(hour_share(tw) != 1. for _, tw in wet):
        return None
    return math.fsum(snow_water(1., mm, tw) for mm, tw in wet)


def weighted_temp(temps, errors):
    """Corrected temperatures weighted by track record, as the published temperature is, leaving
    out a source that has missed far more than the rest here.
    temps: {source: deg C}; errors: {source: 60-day squared error}. Equal weights without a record."""
    known = {m: e for m in temps if (e := errors.get(m)) is not None and e > 0}
    if known:
        limit = CUT * statistics.median(known.values())
        known = {m: e for m, e in known.items() if e <= limit}
        w = cs.weights_from_error(pd.Series(known, dtype=float)).dropna()
        if len(w):
            return float(sum(temps[m] * w[m] for m in w.index) / w.sum())
    return statistics.fmean(temps.values())


def forecast_hour(sources, key, fixes):
    """(snow share, median mm, wet-bulb) for one hour. fixes: {source: (habit fix, squared error)};
    only temperature needs a fix."""
    if not fixes:
        return None, None, None
    temps = {m: t - fix for m, (fix, _) in fixes.items()
             if (t := sources[m]["temp"].get(key)) is not None}

    def median(field):
        values = [v for s in sources.values() if (v := s.get(field, {}).get(key)) is not None]
        return statistics.median(values) if values else None

    rh = median("rh")
    errors = {m: error for m, (_, error) in fixes.items()}
    tw = wet_bulb(weighted_temp(temps, errors), rh) if temps and rh is not None else None
    return hour_share(tw), median("precip"), tw
