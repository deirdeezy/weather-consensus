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

from .nowcast import hour_key, sky_class
from .placeday import hours_of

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


# --- sun position and clear-sky radiation (phase 2) ---------------------------------

def solar_elevation(lat: float, lon: float, when: dt.datetime) -> float:
    """Sun elevation in degrees at a UTC time (NOAA general solar position
    equations, https://gml.noaa.gov/grad/solcalc/solareqns.PDF; about 0.5 deg)."""
    doy = when.timetuple().tm_yday
    hour = when.hour + when.minute / 60 + when.second / 3600
    g = 2 * math.pi / 365 * (doy - 1 + (hour - 12) / 24)
    eqtime = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                       - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    tst = hour * 60 + eqtime + 4 * lon
    ha = math.radians(tst / 4 - 180)
    la = math.radians(lat)
    cz = math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(ha)
    return 90 - math.degrees(math.acos(max(-1.0, min(1.0, cz))))


def daylit_hours(lat: float, lon: float, day: dt.date, min_elev: float = 5.0) -> list[int]:
    """UTC hours of a UTC date whose sun elevation at HH:05 is min_elev degrees or more
    (the full-disk scans start at about HH:00 and take 10 minutes)."""
    return [h for h in range(24)
            if solar_elevation(lat, lon, dt.datetime.combine(day, dt.time(h, 5))) >= min_elev]


def clear_sky_ghi(elev_deg: float) -> float:
    """Haurwitz clear-sky global horizontal irradiance, W/m2 (0 below the horizon)."""
    if elev_deg <= 0:
        return 0.0
    cz = math.sin(math.radians(elev_deg))
    return 1098.0 * cz * math.exp(-0.057 / cz)


PST_OFFSET_H = 8  # Pacific standard time; a local day runs 08 UTC to 08 UTC


def local_day_times(lat: float, lon: float, day: dt.date, min_elev: float = 5.0,
                    hours=range(24), zone: str | None = None) -> list[dt.datetime]:
    """Daylit UTC hours (sun min_elev or higher at HH:05) of one local (PST) day,
    optionally only those whose UTC hour is in `hours` (for example the
    observer's synoptic hours). zone: a searched place's own day (wxc.placeday)."""
    if zone is None:
        start = dt.datetime.combine(day, dt.time(0)) + dt.timedelta(hours=PST_OFFSET_H)
        times = [start + dt.timedelta(hours=k) for k in range(24)]
    else:
        times = hours_of(day, zone)
    out = []
    for t in times:
        if t.hour in hours and solar_elevation(lat, lon, t + dt.timedelta(minutes=5)) >= min_elev:
            out.append(t)
    return out


# --- "Cloudy with sunny breaks" (shipped 11 Dec 2026) ------------------------------

BREAKS_MIN_ELEV = 5.0
BREAKS_MIN_MODELS = 5
BREAKS_MAX_CLOUD = 70.0


def breaks_count(sources: dict, day: dt.date, lat: float, lon: float, models,
                 zone: str | None = None) -> tuple[int, int]:
    """Count how many deterministic models show a sunny spell in daylight.

    Returns (n, used) for one PST day: n is the number of models in `models`
    whose mean daylit cloud (sun >= 5 deg at HH:05) is 70% or less, and used is
    how many models had at least half of the daylit hours present.
    """
    hours = local_day_times(lat, lon, day, BREAKS_MIN_ELEV, zone=zone)
    if not hours:
        return 0, 0
    keys = [hour_key(t) for t in hours]
    n = 0
    used = 0
    for m in models:
        src = sources.get(m)
        if not src:
            continue
        cloud = src.get("cloud") or {}
        vals = [cloud[k] for k in keys if k in cloud and cloud[k] is not None]
        if len(vals) * 2 < len(keys):
            continue
        used += 1
        if sum(vals) / len(vals) <= BREAKS_MAX_CLOUD:
            n += 1
    return n, used


def sunny_breaks(condition: str | None, n: int, used: int, k: int | None,
                 min_models: int = BREAKS_MIN_MODELS) -> bool:
    """True when a cloudy day has at least k of >= min_models models showing sun."""
    return condition == "cloudy" and k is not None and used >= min_models and n >= k
