"""Sky scoring: which models are right about cloud and sun at each place (research, 10 Dec 2026).

Pure functions behind backend/scripts/sky_backtest.py. Nothing here changes
what the app shows; the method and results are in docs/ALGORITHM.md, "Sky
scoring (research)".

Two truths, one per kind of place:
- Terrace airport (CYXT, ECCC climate id 1068134): the observer's sky term in
  ECCC climate-hourly, every 3 hours (synoptic hours 00, 03, ... 21 UTC).
  ECCC's glossary (https://climate.weather.gc.ca/glossary_e.html, checked
  10 Dec 2026): "Clear (0 tenths) Mainly clear (1 to 4 tenths) Mostly cloudy
  (5 to 9 tenths) Cloudy (10 tenths)"; the term is given "when no weather or
  obstructions to visibility occur", otherwise the weather (Rain, Fog ...).
  The station is a NAV CANADA staffed station (MSC SWOB station list), so the
  rows stay in the git-ignored cache and only scores are committed (owner
  decision 27 Nov 2026, docs/research/HOURLY_AND_CONDITIONS.md).
- GOES-18 ABI Clear Sky Mask (ABI-L2-ACMF, 2 km at nadir): the share of
  probably cloudy and cloudy pixels within a radius of the place. NOAA open
  data (https://registry.opendata.aws/noaa-goes/).

The daytime sample is the two synoptic hours that are daylit all year at
54.5 N: 18 and 21 UTC (10:00 and 13:00 PST, 11:00 and 14:00 PDT). A model's
daytime cloud is the mean of its hourly cloud at those two hours, so model and
truth are sampled at the same times.
"""
from __future__ import annotations

import datetime as dt
import math
import statistics

from .nowcast import sky_class

DAY_HOURS_UTC = (18, 21)
CLASSES3 = ("clear", "partly", "cloudy")

# --- truth 1: the observer's sky term (ECCC climate-hourly WEATHER_ENG_DESC) ---

# Cloud % for each sky term: the middle of its tenths range (0, 1 to 4, 5 to 9, 10).
SKY_TERM_PCT = {"Clear": 0.0, "Mainly Clear": 25.0, "Mostly Cloudy": 70.0, "Cloudy": 100.0}
# Terms with blue sky showing (9 tenths or less): the sun can be seen.
SUN_TERMS = ("Clear", "Mainly Clear", "Mostly Cloudy")
SHOWERS_PCT = 75.0  # showers only: convective cloud, breaks likely but not recorded
_STEADY = ("Rain", "Snow", "Drizzle", "Freezing Rain", "Freezing Drizzle", "Ice Pellets",
           "Fog", "Freezing Fog", "Moderate Rain", "Heavy Rain", "Moderate Snow", "Heavy Snow",
           "Moderate Freezing Rain")
_SHOWERY = ("Rain Showers", "Snow Showers", "Moderate Rain Showers", "Thunderstorms",
            "Snow Pellets")
_IGNORED = ("Blowing Snow", "Drifting Snow", "Smoke", "Haze", "Dust")


def term_cloud(term: str | None) -> float | None:
    """Approximate cloud % for one ECCC weather/sky entry; None when it says nothing about the sky.

    A sky term gives the middle of its tenths range. Steady precipitation or
    fog means the sky is covered or hidden: 100. Showers only: 75. Blowing
    snow, smoke or haze alone, "NA" or empty: None.
    """
    if not term or term == "NA":
        return None
    if term in SKY_TERM_PCT:
        return SKY_TERM_PCT[term]
    parts = [p.strip() for p in term.split(",") if p.strip()]
    if any(p in _STEADY for p in parts):
        return 100.0
    if any(p in _SHOWERY for p in parts):
        return SHOWERS_PCT
    return None


def term_sun(term: str | None) -> bool | None:
    """True when the term shows blue sky (9 tenths or less), False for 10 tenths,
    steady precipitation, fog or showers, None when it says nothing about the sky."""
    c = term_cloud(term)
    if c is None:
        return None
    return term in SUN_TERMS


# --- truth 2: GOES-18 clear sky mask --------------------------------------------

def fixed_grid(lat: float, lon: float, lon0: float, h: float, r_eq: float, r_pol: float):
    """GOES-R fixed grid scan angles (x, y) in radians for a latitude and longitude
    in degrees. GOES-R Product User Guide, Vol 5, section 4.2.8."""
    lat_r, lon_r, lon0_r = math.radians(lat), math.radians(lon), math.radians(lon0)
    H = h + r_eq
    e2 = 1 - (r_pol ** 2) / (r_eq ** 2)
    phi_c = math.atan((r_pol ** 2) / (r_eq ** 2) * math.tan(lat_r))
    r_c = r_pol / math.sqrt(1 - e2 * math.cos(phi_c) ** 2)
    sx = H - r_c * math.cos(phi_c) * math.cos(lon_r - lon0_r)
    sy = -r_c * math.cos(phi_c) * math.sin(lon_r - lon0_r)
    sz = r_c * math.sin(phi_c)
    y = math.atan(sz / sx)
    x = math.asin(-sy / math.sqrt(sx * sx + sy * sy + sz * sz))
    return x, y


def grid_latlon(x: float, y: float, lon0: float, h: float, r_eq: float, r_pol: float):
    """Inverse of fixed_grid: latitude and longitude in degrees, or None off the disk."""
    H = h + r_eq
    a = math.sin(x) ** 2 + math.cos(x) ** 2 * (math.cos(y) ** 2 + (r_eq ** 2 / r_pol ** 2) * math.sin(y) ** 2)
    b = -2 * H * math.cos(x) * math.cos(y)
    c = H * H - r_eq * r_eq
    disc = b * b - 4 * a * c
    if disc < 0:
        return None
    rs = (-b - math.sqrt(disc)) / (2 * a)
    sx = rs * math.cos(x) * math.cos(y)
    sy = -rs * math.sin(x)
    sz = rs * math.cos(x) * math.sin(y)
    lat = math.degrees(math.atan((r_eq ** 2 / r_pol ** 2) * (sz / math.sqrt((H - sx) ** 2 + sy ** 2))))
    lon = lon0 - math.degrees(math.atan(sy / (H - sx)))
    return lat, lon


def km_between(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def mask_fraction(acm_values) -> tuple[float | None, int]:
    """Cloudy share (%) of four-level mask values: 0 clear, 1 probably clear,
    2 probably cloudy, 3 cloudy; anything else (fill 255) is left out.
    Returns (percent, valid pixel count)."""
    valid = [int(v) for v in acm_values if int(v) in (0, 1, 2, 3)]
    if not valid:
        return None, 0
    return 100.0 * sum(1 for v in valid if v >= 2) / len(valid), len(valid)


# --- forecasts -----------------------------------------------------------------

def daytime_mean(values_by_hour: dict, day: dt.date, hours=DAY_HOURS_UTC) -> float | None:
    """Mean of one series at the daytime hours of a UTC date; None unless all are present.
    values_by_hour maps 'YYYY-MM-DDTHH:00' to a number or None."""
    vals = [values_by_hour.get(f"{day.isoformat()}T{h:02d}:00") for h in hours]
    if any(v is None for v in vals):
        return None
    return sum(vals) / len(vals)


def median_of(values) -> float | None:
    vals = [v for v in values if v is not None]
    return statistics.median(vals) if vals else None


def shows_breaks(cloud: float | None) -> bool | None:
    """A forecast shows sun (breaks or better) when its daytime cloud is in the
    app's partly or clear class (70% or less)."""
    if cloud is None:
        return None
    return sky_class(cloud) != "cloudy"


# --- scoring -------------------------------------------------------------------

def score_pairs(pairs) -> dict:
    """pairs: (forecast cloud %, truth cloud %, truth sun seen or None).
    Returns n, 3-class hit rate, mean absolute error, and the sun hit rate
    (forecast shows breaks vs sun seen) where the truth says."""
    pairs = [p for p in pairs if p[0] is not None and p[1] is not None]
    n = len(pairs)
    if not n:
        return {"n": 0}
    hits = sum(1 for f, t, _ in pairs if sky_class(f) == sky_class(t))
    mae = sum(abs(f - t) for f, t, _ in pairs) / n
    bias = sum(f - t for f, t, _ in pairs) / n
    sun = [(shows_breaks(f), s) for f, _, s in pairs if s is not None]
    out = {"n": n, "hit3": hits / n, "mae": mae, "bias": bias}
    if sun:
        out["sun_n"] = len(sun)
        out["sun_hit"] = sum(1 for a, b in sun if a == b) / len(sun)
    return out


def minority_breaks(day_rows, min_models: int = 5) -> dict:
    """How often a minority of models showing sun turned out right.

    day_rows: one dict per day {"models": {id: cloud%}, "sun": bool}. A
    "minority breaks" day has the median of the models in the cloudy class and
    at least one but fewer than half of the models at 70% or less. Compared
    with days whose median is cloudy and no model shows breaks.
    """
    out = {"minority_days": 0, "minority_sun": 0, "none_days": 0, "none_sun": 0,
           "majority_days": 0, "majority_sun": 0, "by_model": {}, "by_count": {}}
    for row in day_rows:
        vals = {m: v for m, v in row["models"].items() if v is not None}
        if len(vals) < min_models or row.get("sun") is None:
            continue
        med = statistics.median(vals.values())
        brk = [m for m, v in vals.items() if shows_breaks(v)]
        sun = bool(row["sun"])
        c = out["by_count"].setdefault(str(len(brk)), {"days": 0, "sun": 0})
        c["days"] += 1
        c["sun"] += sun
        if sky_class(med) != "cloudy":
            out["majority_days"] += 1
            out["majority_sun"] += sun
            continue
        if not brk:
            out["none_days"] += 1
            out["none_sun"] += sun
            continue
        out["minority_days"] += 1
        out["minority_sun"] += sun
        for m in brk:
            d = out["by_model"].setdefault(m, {"days": 0, "sun": 0})
            d["days"] += 1
            d["sun"] += sun
    return out
