"""Hourly forecast, 3-hour blocks, today and each day's condition (beta, 28 Nov 2026).

Owner decision (27 Nov 2026 evening): the hour-by-hour forecast and each day's
general weather go into the app first as a beta, verification after. Every
value here is marked unverified in the file (`verification`), the app makes no
accuracy claim for them, and none goes into an App Store release before its
backtest passes (docs/BUILD_PLAN.md). Methods and their evidence:
docs/ALGORITHM.md, "Hourly and conditions (beta)".

What is built, from the newest saved run of each source (state.json; the main
16-day pull carries temperature, precipitation, cloud, snowfall, humidity and
wind from 28 Nov 2026):
- hourly: 48 entries from the current UTC hour; blocks: 3-hour blocks from
  48 h to 96 h. Each: condition, temperature, feels like, chance and amount of
  precipitation, cloud, wind speed and direction (best effort; no gusts).
- today: the current climate day (06 to 06 UTC, as scoring): high and low
  from the station so far and the forecast for the rest of the day.
- days[].condition: the day's general weather.

Methods:
- Temperature: the daily weights (inverse 60-day squared error of the high and
  the low, averaged, with the 2% floor and 35% cap) for the lead day of the
  hour, and a habit fix by UTC hour of day from hourly_scores.json (30 days
  of Previous Runs against the station's saved hourly records,
  hourly_habit()). A source without an hourly fix uses its daily one (the mean
  of the high's and the low's); without either it is left out.
- The first hours are nudged toward the latest observation: offset
  (observed minus forecast at the observation hour) fading as exp(-hours/6)
  (research test: first-hour miss 0.66 to 0.32 deg C; in-sample, to confirm).
- Precipitation amount: the daily inverse-MAE weights (no habit fix), as the
  daily amount. Chance: the sources' wet share (0.2 mm or more in the hour or
  block), as the daily chance (1 mm or more in the day).
- Cloud, humidity and wind speed: the median of the sources (no weights can be
  checked yet; the median beat the mean for cloud against GOES, small sample).
  Wind direction: the sources' vector average. Snow share: P1 wet-bulb from
  daily-corrected temperatures and median humidity (wxc.phase). Without P1,
  snowfall in cm / 0.7 = water mm, over precipitation, median of wet sources.
- Condition: rain, snow or mixed when the chance is 50% or more (snow share
  0.8 or more snow, 0.2 or less rain, between mixed; no snowfall data:
  temperature 0 deg C or below snow, 2.0 or above rain, between mixed);
  otherwise from cloud: under 30% clear, 30 to 70% partly, over 70% cloudy.
- Feels like (25 Dec 2026): each country's own official formulas.
  Canada, and places outside the US: wind chill at 10 deg C (50 deg F) or below
  (owner decision, 30 Nov 2026: the NWS range with ECCC's two equations, 5 km/h
  or more and under 5 km/h; ECCC itself shows it only at 0 deg C or below) and
  humidex at 20 deg C (68 deg F) or above
  (https://climate.weather.gc.ca/glossary_e.html,
  https://www.canada.ca/en/services/environment/weather/severeweather/humidex.html,
  https://www.canada.ca/en/services/environment/weather/severeweather/wind-chill-index.html).
  US: wind chill at 50 deg F (10 deg C) or below with wind over 3 mph (4.8 km/h)
  (https://www.weather.gov/safety/cold-wind-chill-chart) and the heat index at
  80 deg F (26.7 deg C) or above
  (https://www.wpc.ncep.noaa.gov/html/heatindex_equation.shtml). Pages checked
  25 Dec 2026. Neither service says what to show just past the edge, and stopping
  there made the number jump, so our own rule fades the edge's difference from the
  air temperature to nothing over the next 5 deg C (9 deg F). Inside a range the
  value is the official one, except that wind never makes it warmer and humidity
  never makes it cooler than the air. Wind chill uses the models' 10 m wind,
  which runs high at a sheltered station (unverified).
- Day condition: over the climate day (the same 24 hours as the high, low and
  precipitation): rain, snow or mixed when the day's chance of 1 mm or more is
  50% or more (P1 weighted hour shares, else median share of wet sources;
  no snowfall data, as in pulls saved before 28 Nov 2026: the mean of the
  high and low, 0 deg C or below snow, 2.0 or above rain, between mixed);
  otherwise the median of the sources' mean cloud that day.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

from . import airscore
from . import consensus as cs
from . import phase
from .daily import CLIMATE_DAY_OFFSET_H
from .nowcast import hour_key, sky_class
from .placeday import hours_of, start_of
from .refresh import _write_json, iso
from .townblend import AIRPORT_RAIN

HOURS = 48            # hourly entries from the current hour
BLOCK_H = 3
BLOCKS_TO_H = 96      # 3-hour blocks from HOURS to this lead
WET_HOUR_MM = 0.2     # a wet hour or block (as the research)
WET_DAY_MM = cs.WET_MM
NUDGE_FADE_H = 6.0
HABIT_DAYS = 30
HABIT_MIN = 10        # fewest hours in a habit-fix cell
HABIT_LEADS = range(1, 8)
SCORES = "hourly_scores.json"
METHOD = "beta_v1"
# To-do #75: places without station scores (catalogue places, and Terrace's town
# blend, scored on days only) get the same blocks as a plain average of the
# sources: equal weights, no habit fix. Pass PLAIN as the scores.
PLAIN_METHOD = "plain_average_beta_v1"
PLAIN = {"plain": True}


def is_plain(scores: dict) -> bool:
    return bool(scores.get("plain"))
CLASSES = ("clear", "partly", "cloudy", "rain", "snow", "mixed")


# --- small helpers ---------------------------------------------------------------

def _r(x, nd=1):
    if x is None:
        return None
    v = float(x)
    return None if not math.isfinite(v) else round(v, nd)


def _median(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def climate_date(t: dt.datetime) -> dt.date:
    return (t + dt.timedelta(hours=CLIMATE_DAY_OFFSET_H)).date()


def phase_from_share(share, temp=None) -> str | None:
    if share is not None:
        return "snow" if share >= 0.8 else "rain" if share <= 0.2 else "mixed"
    if temp is None:
        return None
    return "snow" if temp <= 0 else "rain" if temp >= 2.0 else "mixed"


FADE_C = 5.0             # past the edge of an official range its effect fades out over this
KMH_PER_MPH = 1.609344
CA_CHILL_MAX_C, CA_CHILL_MIN_KMH = 10.0, 5.0  # wind chill to 10 deg C: owner decision, 30 Nov 2026
CA_HUMIDEX_MIN_C = 20.0
US_CHILL_MAX_F, US_CHILL_MIN_MPH = 50.0, 3.0
US_HEAT_MIN_F = 80.0


def wind_chill(t, v):
    """ECCC, for 5 km/h or more."""
    return 13.12 + 0.6215 * t - 11.37 * v ** 0.16 + 0.3965 * t * v ** 0.16


def us_wind_chill(f, mph):
    """NWS, deg F, for more than 3 mph."""
    return 35.74 + 0.6215 * f - 35.75 * mph ** 0.16 + 0.4275 * f * mph ** 0.16


def dew_point(t, rh):
    """Magnus formula (a = 17.625, b = 243.04 deg C)."""
    if rh is None or rh <= 0:
        return None
    g = math.log(rh / 100.0) + 17.625 * t / (243.04 + t)
    return 243.04 * g / (17.625 - g)


def humidex(t, td):
    e = 6.11 * math.exp(5417.7530 * (1 / 273.15 - 1 / (273.15 + td)))
    return t + 0.5555 * (e - 10.0)


def heat_index(f, rh):
    """NWS, deg F: Steadman's simple form averaged with the temperature, or from 80 the Rothfusz regression."""
    simple = (0.5 * (f + 61.0 + (f - 68.0) * 1.2 + rh * 0.094) + f) / 2
    if simple < 80:
        return simple
    hi = (-42.379 + 2.04901523 * f + 10.14333127 * rh - 0.22475541 * f * rh - 0.00683783 * f * f
          - 0.05481717 * rh * rh + 0.00122874 * f * f * rh + 0.00085282 * f * rh * rh
          - 0.00000199 * f * f * rh * rh)
    if rh < 13 and 80 <= f <= 112:
        hi -= (13 - rh) / 4 * math.sqrt((17 - abs(f - 95)) / 17)
    elif rh > 85 and 80 <= f <= 87:
        hi += (rh - 85) / 10 * (87 - f) / 5
    return hi


def _fade(past_edge):
    return min(1.0, max(0.0, 1 - past_edge / FADE_C))


def _chill_effect(t, wind, us):
    """Degrees C the wind takes off, 0 or less."""
    if wind is None or wind <= 0:
        return 0.0
    if us:
        f, mph = t * 1.8 + 32, wind / KMH_PER_MPH
        at, v = min(f, US_CHILL_MAX_F), max(mph, US_CHILL_MIN_MPH)
        effect = (us_wind_chill(at, v) - at) / 1.8 * min(1.0, mph / US_CHILL_MIN_MPH)
        past = (f - US_CHILL_MAX_F) / 1.8
    else:
        at = min(t, CA_CHILL_MAX_C)
        effect = (wind_chill(at, wind) - at if wind >= CA_CHILL_MIN_KMH
                  else (-1.59 + 0.1345 * at) / 5 * wind)
        past = t - CA_CHILL_MAX_C
    return min(0.0, effect) * _fade(past)


def _heat_effect(t, rh, us):
    """Degrees C the humidity adds, 0 or more."""
    if us:
        if rh is None or rh <= 0:
            return 0.0
        f = t * 1.8 + 32
        at = max(f, US_HEAT_MIN_F)
        return max(0.0, (heat_index(at, min(rh, 100.0)) - at) / 1.8) * _fade((US_HEAT_MIN_F - f) / 1.8)
    td = dew_point(t, rh)
    return 0.0 if td is None else max(0.0, humidex(t, td) - t) * _fade(CA_HUMIDEX_MIN_C - t)


def feels_like(t, wind_kmh, rh, us=False):
    """The air temperature with the wind's or the humidity's effect (module docstring)."""
    if t is None:
        return None
    return t + (_chill_effect(t, wind_kmh, us) or _heat_effect(t, rh, us))


WIND_MIN_HOURS = 12
WIND_WINDOW = dt.timedelta(days=30)


def wind_bias(fit: dict | None, place: dict, now: int) -> float | None:
    """Accept an experimental fit only for its own station and validity window."""
    if not isinstance(fit, dict) or fit.get("method") != "sheltered_wind_v1":
        return None
    station_id = (place.get("obs_station") or {}).get("climate_id")
    if not station_id or fit.get("place") != place["id"] or fit.get("station") != station_id:
        return None
    n, bias = fit.get("hours"), fit.get("median_error_kmh")
    if type(n) is not int or n < WIND_MIN_HOURS or type(bias) not in (float, int) or not math.isfinite(bias):
        return None
    try:
        end = dt.datetime.fromisoformat(fit["available_at"])
        age = dt.datetime.fromtimestamp(now, dt.timezone.utc) - end
    except (TypeError, ValueError, KeyError):
        return None
    return bias if dt.timedelta(0) <= age <= WIND_WINDOW else None


def corrected_wind(wind, bias):
    return wind if wind is None or bias is None else max(0.0, wind - bias)


def vector_dir(dirs, speeds):
    u = v = 0.0
    n = 0
    for d, s in zip(dirs, speeds):
        if d is None or s is None:
            continue
        u += -s * math.sin(math.radians(d))
        v += -s * math.cos(math.radians(d))
        n += 1
    if n == 0 or (abs(u) < 1e-9 and abs(v) < 1e-9):
        return None
    return int(round((math.degrees(math.atan2(-u, -v)) + 360) % 360)) % 360


# --- hourly habit fix (nightly) ------------------------------------------------------

def hourly_habit(prev: dict, truth: pd.Series, issue: dt.date, pool: list[str]) -> dict:
    """Mean error (forecast minus station) per source, lead day and UTC hour,
    over the HABIT_DAYS climate days before the issue date, all verified by then
    (docs/ALGORITHM.md, 25 Dec 2026: up to 24 Dec the window ended lead + 1 days back).
    prev: Previous Runs payloads per source; truth: station temperature by
    UTC hour string 'YYYY-MM-DDTHH:00'."""
    out: dict = {}
    for m in pool:
        h = (prev.get(m) or {}).get("hourly") or {}
        times = h.get("time") or []
        if not times:
            continue
        src = {}
        for L in HABIT_LEADS:
            vals = h.get(f"temperature_2m_previous_day{L}")
            if not vals:
                continue
            end = issue - dt.timedelta(days=1)         # newest target known at issue time
            start = end - dt.timedelta(days=HABIT_DAYS - 1)
            sums, counts = [0.0] * 24, [0] * 24
            for t, f in zip(times, vals):
                if f is None:
                    continue
                o = truth.get(t[:13] + ":00")
                if o is None or (isinstance(o, float) and math.isnan(o)):
                    continue
                tt = dt.datetime.strptime(t[:13], "%Y-%m-%dT%H")
                cd = climate_date(tt)
                if not (start <= cd <= end):
                    continue
                sums[tt.hour] += f - o
                counts[tt.hour] += 1
            src[str(L)] = {"bias": [round(s / c, 2) if c >= HABIT_MIN else None for s, c in zip(sums, counts)],
                           "n": counts}
        if src:
            out[m] = src
    return out


def station_hourly_temps(store: Path, place_id: str) -> pd.Series:
    from .nowcast import truth as station_truth
    T = station_truth(store, place_id)
    return pd.Series({t[:13] + ":00": v for t, v in T["temp"].items() if v is not None}, dtype=float)


def score(store: Path, place: dict, cfg: dict, issue: dt.date, now: int, write: bool = True,
          truth: pd.Series | None = None) -> dict | None:
    """Nightly: hourly_scores.json from the saved Previous Runs copies
    (history/prev_<source>.json, the nightly's own downloads; nothing new is
    fetched) and the station's saved hourly records. None without inputs.
    write=False: only return it (backend/wxc/score.py writes it together with
    the other score files, to-do #57)."""
    hist = store / place["id"] / "history"
    prev = {}
    for m in cfg["deterministic_pool"]:
        p = hist / f"prev_{m}.json"
        if p.exists():
            try:
                prev[m] = json.loads(p.read_text())
            except Exception:
                continue
    truth = station_hourly_temps(store, place["id"]) if truth is None else truth
    if not prev or truth.empty:
        return None
    out = {"issue_date": issue.isoformat(), "computed_at": iso(now), "method": METHOD,
           "window_days": HABIT_DAYS, "min_hours": HABIT_MIN,
           "truth": "station hourly records (swob/), air_temp passed checks",
           "station_from": truth.index.min(), "station_to": truth.index.max(),
           "sources": hourly_habit(prev, truth, issue, cfg["deterministic_pool"])}
    if write:
        _write_json(store / place["id"] / SCORES, out)
    return out


def score_from(store: Path, place: dict, cfg: dict, issue: dt.date, now: int, hours: pd.Series) -> dict | None:
    """score() with the station's hours given (UTC index) instead of the saved SWOB records. Not written."""
    truth = hours.set_axis(hours.index.strftime("%Y-%m-%dT%H:00"))
    out = score(store, place, cfg, issue, now, write=False, truth=truth)
    return out and {**out, "truth": "hourly records of the place's station"}


def load_scores(store: Path, place_id: str) -> dict:
    p = store / place_id / SCORES
    try:
        return json.loads(p.read_text()) if p.exists() else {}
    except Exception:
        return {}


# --- the blend for one valid hour ------------------------------------------------------

def _lead(t: dt.datetime, issue: dt.date) -> int:
    return (climate_date(t) - issue).days


def _day_stats(scores: dict, L: int, var: str) -> dict:
    return (scores.get("leads", {}).get(str(max(L, 1))) or {}).get(var, {}).get("sources", {})


_WEIGHTS: dict = {}  # (id(scores), lead, sources) -> weights; cleared by build()


def temp_weights(scores: dict, L: int, present: list[str]) -> pd.Series:
    key = (id(scores), max(L, 1), tuple(sorted(present)))
    if key not in _WEIGHTS:
        _WEIGHTS[key] = _temp_weights(scores, L, present)
    return _WEIGHTS[key]


def _temp_weights(scores: dict, L: int, present: list[str]) -> pd.Series:
    if is_plain(scores):
        return _equal(present)
    mse = {m: e for m in present if (e := daily_error(scores, L, m)) is not None}
    if not mse:
        return pd.Series(dtype=float)
    mse = pd.Series(mse, dtype=float)
    pairs = [cs.saved_joint(scores, max(L, 1), var) for var in ("tmax", "tmin")]  # rule R1 (25 Dec 2026)
    joint = None if any(p is None for p in pairs) else sum(pairs) / 2
    return cs.temperature_weights(mse, mse.notna(), joint)


def daily_error(scores: dict, L: int, m: str):
    """Mean of the source's 60-day squared errors for the high and the low."""
    xs = [x for var in ("tmax", "tmin") if isinstance(x := _day_stats(scores, L, var).get(m, {}).get("mse"), (int, float))
          and math.isfinite(x) and x > 0]
    return sum(xs) / len(xs) if xs else None


def daily_fix(scores: dict, L: int, m: str):
    hi, lo = _day_stats(scores, L, "tmax"), _day_stats(scores, L, "tmin")
    xs = [x for x in (hi.get(m, {}).get("habit_fix"), lo.get(m, {}).get("habit_fix"))
          if isinstance(x, (int, float)) and not math.isnan(x)]
    return sum(xs) / len(xs) if xs else None


def phase_fixes(sources, scores, lead):
    """{source: (habit fix, squared error)} for phase.forecast_hour. Today uses lead 1, as in
    daily_fix. A zero fix counts."""
    if is_plain(scores):
        return {}
    return {m: (b, daily_error(scores, lead, m)) for m in sources if (b := daily_fix(scores, lead, m)) is not None}


def _period_share(hours, fallback):
    share = phase.weighted_share(hours)
    return _median(fallback) if share is None else share


def hour_fix(hscores: dict, m: str, L: int, hour: int):
    cell = ((hscores.get("sources") or {}).get(m) or {}).get(str(min(max(L, 1), 7))) or {}
    b = (cell.get("bias") or [None] * 24)[hour]
    return b


def blend_temp(sources: dict, key: str, t: dt.datetime, L: int, scores: dict, hscores: dict):
    return blend_parts(sources, key, t, L, scores, hscores)[0]


def blend_parts(sources: dict, key: str, t: dt.datetime, L: int, scores: dict, hscores: dict):
    """(blended temperature, {source: its corrected temperature}) for the sources that
    went into the blend: the models Agreement is counted over (to-do #93)."""
    fc = {}
    for m, s in sources.items():
        f = s["temp"].get(key)
        if f is None:
            continue
        b = hour_fix(hscores, m, L, t.hour)
        if b is None:
            b = daily_fix(scores, L, m)
        if b is None and is_plain(scores):
            b = 0.0
        if b is None:
            continue
        fc[m] = f - b
    if not fc:
        return None, {}
    w = temp_weights(scores, L, list(fc))
    w = w.dropna()
    if w.empty:
        return None, {}
    return float(sum(fc[m] * w[m] for m in w.index) / w.sum()), {m: fc[m] for m in w.index}


def _equal(present: list[str]) -> pd.Series:
    return pd.Series({m: 1.0 / len(present) for m in present}, dtype=float) if present else pd.Series(dtype=float)


def precip_weights(scores: dict, L: int, present: list[str]) -> pd.Series:
    if is_plain(scores):
        return _equal(present)
    st = _day_stats(scores, L, "pcp") or _day_stats(scores, L, AIRPORT_RAIN)
    if not st:  # no rain record at this place at all
        return _equal(present)
    mse = pd.Series({m: st.get(m, {}).get("mse") for m in present}, dtype=float)
    if L in cs.ADAPTIVE_RAIN_LEADS and mse.notna().any():
        return cs.rain_weights(mse, mse.notna()).dropna()
    mae = pd.Series({m: st.get(m, {}).get("mae") for m in present}, dtype=float)
    w = (1.0 / mae).replace([np.inf, -np.inf], np.nan).dropna()
    return w / w.sum() if len(w) else w


def _amount(vals: dict, scores: dict, L: int):
    if not vals:
        return None
    w = precip_weights(scores, L, list(vals))
    if w.empty:
        return _median(list(vals.values()))
    return float(sum(vals[m] * w[m] for m in w.index))


def hour_values(sources: dict, t: dt.datetime, issue: dt.date, scores: dict, hscores: dict,
                phase_scores=None) -> dict:
    key = hour_key(t)
    L = _lead(t, issue)
    precs = {m: s["precip"][key] for m, s in sources.items() if key in s["precip"]}
    wet_src = [m for m, p in precs.items() if p >= WET_HOUR_MM]
    shares = []
    for m in wet_src:
        sn = sources[m]["snowfall"].get(key)
        if sn is not None and precs[m] > 0:
            shares.append(min(1.0, sn / 0.7 / precs[m]))
    winds = [s["wind"].get(key) for s in sources.values()]
    air = hscores.get("air") or {}  # each source's record at this station (backend/wxc/airscore.py)
    wind, _ = airscore.value({m: s["wind"].get(key) for m, s in sources.items()}, air, "wind", L)
    rh, _ = airscore.value({m: s["rh"].get(key) for m, s in sources.items()}, air, "rh", L)
    chance = airscore.chance(precs, air, L)
    dirs = [s["wind_dir"].get(key) for s in sources.values()]
    temp, temp_by_source = blend_parts(sources, key, t, L, scores, hscores)
    fixes = phase_fixes(sources, scores if phase_scores is None else phase_scores, L)
    p1 = phase.forecast_hour(sources, key, fixes)
    return {
        "temp": temp,
        "temp_by_source": temp_by_source,
        "precip_mm": _amount(precs, scores, L),
        "chance": chance if chance is not None else (len(wet_src) / len(precs)) if precs else None,
        "snow_share": p1[0] if p1[0] is not None else _median(shares),
        "p1": p1,
        "cloud": _median([s["cloud"].get(key) for s in sources.values()]),
        "rh": rh if rh is not None else _median([s["rh"].get(key) for s in sources.values()]),
        "wind": wind if wind is not None else _median(winds),
        "wind_matched": wind is not None,
        "wind_dir": vector_dir(dirs, winds),
        "precip_by_source": precs,
        "snow_by_source": {m: sources[m]["snowfall"].get(key) for m in precs},
    }


def condition_of(chance, snow_share, temp, cloud) -> str | None:
    if chance is not None and chance >= 0.5:
        return phase_from_share(snow_share, temp)
    if chance is None and cloud is None:
        return None
    return sky_class(cloud)


# --- the nudge toward the latest observation ---------------------------------------------

def nudge_offset(now_block: dict | None, sources, issue, scores, hscores):
    """(offset deg C, observation time) or (0, None)."""
    if not now_block or now_block.get("temp") is None or not now_block.get("observed_at"):
        return 0.0, None
    ot = dt.datetime.strptime(now_block["observed_at"], "%Y-%m-%dT%H:%M:%SZ")
    h0 = ot.replace(minute=0, second=0)
    a = blend_temp(sources, hour_key(h0), h0, _lead(h0, issue), scores, hscores)
    h1 = h0 + dt.timedelta(hours=1)
    b = blend_temp(sources, hour_key(h1), h1, _lead(h1, issue), scores, hscores)
    if a is None and b is None:
        return 0.0, None
    f = ot.minute / 60.0
    fc = a if b is None else b if a is None else a + (b - a) * f
    return float(now_block["temp"]) - fc, ot


def nudged(temp, t: dt.datetime, offset, obs_t):
    if temp is None or obs_t is None:
        return temp
    h = max(0.0, (t - obs_t).total_seconds() / 3600)
    return temp + offset * math.exp(-h / NUDGE_FADE_H)


# --- Agreement (to-do #93, #94) ----------------------------------------------------------------

AGREE_WITHIN_C = 2.0   # a model counts as agreeing within 2 deg C of the published temperature
AGREE_MIN_MODELS = 3   # fewer models than this: no Agreement is published
AGREE_MAX_PCT = 99     # owner decision 6 Dec 2026, to-do #100: never claim 100%


def agreement(published, temps: dict) -> int | None:
    """Share (whole percent) of the models whose temperature is within 2 deg C (AGREE_WITHIN_C)
    of the published temperature; None with fewer than AGREE_MIN_MODELS models or no published
    temperature. Capped at AGREE_MAX_PCT (99). Both sides are the published 1-decimal values,
    so the app can recount it. It measures how closely the models match each other, never how
    right they are."""
    vals = [x for x in temps.values() if x is not None]
    if published is None or len(vals) < AGREE_MIN_MODELS:
        return None
    near = sum(1 for x in vals if round(abs(x - published), 6) <= AGREE_WITHIN_C)
    return min(int(100 * near / len(vals) + 0.5), AGREE_MAX_PCT)


def by_source(entries: list[dict]) -> dict:
    """{source: {"temp": [...], "precip_mm": [...]}}, arrays aligned with the entries' time,
    null where a source has no value; sources with no value at all are left out."""
    ids = sorted({m for e in entries for m in e.get("by_source", {})})
    out = {}
    for m in ids:
        cols = {"temp": [(e.get("by_source", {}).get(m) or {}).get("temp") for e in entries],
                "precip_mm": [(e.get("by_source", {}).get(m) or {}).get("precip_mm") for e in entries]}
        if any(x is not None for c in cols.values() for x in c):
            out[m] = cols
    return out


# --- the published blocks ------------------------------------------------------------------

def _snow(vs: list[dict]) -> dict:
    """snow_share (of the water) and snow_cm (after melting) over these hours; null when any hour is unknown
    or without the wet-bulb (searched places, which keep the simpler rule)."""
    if any(v["p1"][2] is None or v["precip_mm"] is None or (v["precip_mm"] > 0 and v["snow_share"] is None) for v in vs):
        return {"snow_share": None, "snow_cm": None}
    wet = [(v["snow_share"], v["precip_mm"], v["p1"][2]) for v in vs if v["precip_mm"] > 0]
    total = sum(mm for _, mm, _ in wet)
    return {"snow_share": round(sum(s * mm for s, mm, _ in wet) / total, 2) if total else None,
            "snow_cm": _r(sum(phase.snow_water(*h) for h in wet))}


def _hour_entry(v: dict, t, offset, obs_t, wind_bias_kmh=None, us=False):
    temp = nudged(v["temp"], t, offset, obs_t)
    # Each model gets the same nudge as the blend, so the nudge never changes Agreement.
    src_temps = {m: _r(nudged(x, t, offset, obs_t)) for m, x in v["temp_by_source"].items()}
    src_precip = {m: _r(max(p, 0.0)) for m, p in v["precip_by_source"].items()}
    return {
        "time": t.strftime("%Y-%m-%dT%H:00:00Z"),
        "condition": condition_of(v["chance"], v["snow_share"], temp, v["cloud"]),
        "temp": _r(temp),
        "feels_like": _r(feels_like(temp, corrected_wind(v["wind"], None if v.get("wind_matched") else wind_bias_kmh), v["rh"], us)),
        "precip_chance": None if v["chance"] is None else int(round(100 * v["chance"])),
        "precip_mm": None if v["precip_mm"] is None else _r(max(v["precip_mm"], 0.0)),
        "cloud_pct": None if v["cloud"] is None else int(round(v["cloud"])),
        "wind_kmh": _r(v["wind"], 0) if v["wind"] is not None else None,
        "wind_dir_deg": v["wind_dir"],
        **_snow([v]),
        "agreement": agreement(_r(temp), src_temps),
        "by_source": {m: {"temp": src_temps.get(m), "precip_mm": src_precip.get(m)}
                      for m in sorted(set(src_temps) | set(src_precip))},
    }


FIELDS = ("time", "condition", "temp", "feels_like", "precip_chance", "precip_mm",
          "cloud_pct", "wind_kmh", "wind_dir_deg", "snow_share", "snow_cm", "agreement")


def _columns(entries: list[dict]) -> dict:
    fields = [f for f in FIELDS if not f.startswith("snow_") or any(e["snow_cm"] is not None for e in entries)]
    return {**{f: [e[f] for e in entries] for f in fields}, "by_source": by_source(entries)}


def build(sources: dict, scores: dict, hscores: dict, now: int, issue: dt.date,
          now_block: dict | None, days: list[dict], wind_bias_kmh=None, phase_scores=None,
          rain_factors=None, us=False, zone=None) -> dict:
    """{"hourly", "blocks", "today", "day_conditions"} for publish.build.
    days: the published days (for the chance and high/low of each day). us: feels like by the US rules.
    zone: a searched place's own day (wxc.placeday); None is the climate day."""
    _WEIGHTS.clear()
    base = dt.datetime.fromtimestamp(now - now % 3600, dt.timezone.utc).replace(tzinfo=None)
    offset, obs_t = nudge_offset(now_block, sources, issue, scores, hscores)
    vals = {}
    for k in range(BLOCKS_TO_H):
        t = base + dt.timedelta(hours=k)
        vals[t] = hour_values(sources, t, issue, scores, hscores, phase_scores)
        # Scale before summing blocks, which can straddle two climate days.
        if rain_factors and vals[t]["precip_mm"] is not None:
            vals[t]["precip_mm"] *= rain_factors.get(_lead(t, issue), 1.)

    hourly = [_hour_entry(vals[base + dt.timedelta(hours=k)], base + dt.timedelta(hours=k), offset, obs_t, wind_bias_kmh, us)
              for k in range(HOURS)]

    blocks = []
    for k in range(HOURS, BLOCKS_TO_H, BLOCK_H):
        ts = [base + dt.timedelta(hours=k + j) for j in range(BLOCK_H)]
        vs = [vals[t] for t in ts]
        temps = [nudged(v["temp"], t, offset, obs_t) for v, t in zip(vs, ts)]
        temps = [x for x in temps if x is not None]
        # wet share over the block: each source's block total
        totals, snows = {}, {}
        for v in vs:
            for m, p in v["precip_by_source"].items():
                totals[m] = totals.get(m, 0.0) + p
                sn = v["snow_by_source"].get(m)
                if sn is not None:
                    snows[m] = snows.get(m, 0.0) + sn
        wet = [m for m, p in totals.items() if p >= WET_HOUR_MM]
        shares = [min(1.0, snows[m] / 0.7 / totals[m]) for m in wet if m in snows and totals[m] > 0]
        chance = len(wet) / len(totals) if totals else None
        amounts = [v["precip_mm"] for v in vs if v["precip_mm"] is not None]
        mid = vs[1]
        temp = sum(temps) / len(temps) if temps else None
        cloud = _median([v["cloud"] for v in vs])
        # Per model: its mean temperature and total rain over the block, only if it has all 3 hours.
        src_temps, src_precip = {}, {}
        for m in sorted({m for v in vs for m in v["temp_by_source"]}):
            xs = [nudged(v["temp_by_source"][m], t, offset, obs_t) for v, t in zip(vs, ts) if m in v["temp_by_source"]]
            if len(xs) == BLOCK_H:
                src_temps[m] = _r(sum(xs) / BLOCK_H)
        for m, total in totals.items():
            if all(m in v["precip_by_source"] for v in vs):
                src_precip[m] = _r(max(total, 0.0))
        blocks.append({
            "time": ts[0].strftime("%Y-%m-%dT%H:00:00Z"),
            "condition": condition_of(chance, _period_share([v["p1"] for v in vs], shares), temp, cloud),
            "temp": _r(temp),
            "feels_like": _r(feels_like(temp, corrected_wind(mid["wind"], None if mid.get("wind_matched") else wind_bias_kmh), mid["rh"], us)),
            "precip_chance": None if chance is None else int(round(100 * chance)),
            "precip_mm": _r(max(sum(amounts), 0.0)) if len(amounts) == BLOCK_H else None,
            "cloud_pct": None if cloud is None else int(round(cloud)),
            "wind_kmh": _r(mid["wind"], 0) if mid["wind"] is not None else None,
            "wind_dir_deg": mid["wind_dir"],
            **_snow(vs),
            "agreement": agreement(_r(temp), src_temps),
            "by_source": {m: {"temp": src_temps.get(m), "precip_mm": src_precip.get(m)}
                          for m in sorted(set(src_temps) | set(src_precip))},
        })

    return {"hourly": hourly, "blocks": blocks,
            "today": today_block(sources, scores, hscores, now, issue, now_block, offset, obs_t, phase_scores, zone),
            "nudge": {"offset": _r(offset, 2), "observed_at": None if obs_t is None else obs_t.strftime("%Y-%m-%dT%H:%M:%SZ")}}


def day_chance(totals: dict, scores: dict, L: int) -> float | None:
    """Share of the sources with 1 mm or more, each vote by its own daily record (as publish._chance)."""
    if not totals:
        return None
    st = {} if is_plain(scores) else _day_stats(scores, L, "pcp") or _day_stats(scores, L, AIRPORT_RAIN)
    brier = pd.Series({m: (st.get(m) or {}).get("brier") for m in totals}, dtype=float)
    if brier.notna().any():
        w = cs.vote_weights(brier, brier.notna())
        return float(sum(w[m] for m, p in totals.items() if p >= WET_DAY_MM and pd.notna(w[m])))
    return sum(p >= WET_DAY_MM for p in totals.values()) / len(totals)


def observed_through(now_block: dict | None, start: dt.datetime) -> dt.datetime | None:
    """The last whole hour the station's so-far values reach, None when they are not for
    the climate day that began at `start`. A US report minutes before the hour is that hour's."""
    nb = now_block or {}
    at = (nb.get("values_from") or {}).get("hourly_at") or nb.get("observed_at")
    if not at or nb.get("so_far_since") != start.strftime("%Y-%m-%dT%H:%M:%SZ"):
        return None
    return (dt.datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ") + dt.timedelta(minutes=10)).replace(minute=0, second=0)


def today_from(now_block: dict | None, now: int, issue: dt.date, zone=None) -> dt.datetime:
    """The first hour today's high and low need from the forecast: the current hour while the
    station is up to date, the hour after its last record when it stopped, else the day's start."""
    start = start_of(issue, zone)
    hour0 = dt.datetime.fromtimestamp(now - now % 3600, dt.timezone.utc).replace(tzinfo=None)
    seen = observed_through(now_block, start)
    if seen is None or now_block.get("high_so_far") is None or now_block.get("low_so_far") is None:
        return start
    return min(hour0, seen + dt.timedelta(hours=1))


def today_block(sources, scores, hscores, now, issue, now_block, offset, obs_t, phase_scores=None, zone=None) -> dict:
    start, end = start_of(issue, zone), start_of(issue + dt.timedelta(days=1), zone)
    hour0 = dt.datetime.fromtimestamp(now - now % 3600, dt.timezone.utc).replace(tzinfo=None)
    # No station, so no "so far": the high and low span the whole climate day from the forecast
    # (to-do #75; publish fills the day's earlier hours from the day before's saved pulls).
    t = start if is_plain(scores) else today_from(now_block, now, issue, zone)
    rest, totals, snows, phases = [], {}, {}, []
    while t < end:
        v = hour_values(sources, t, issue, scores, hscores, phase_scores)
        rest.append((t, nudged(v["temp"], t, offset, obs_t), v))
        if t >= dt.datetime.fromtimestamp(now, dt.timezone.utc).replace(tzinfo=None):
            phases.append(v["p1"])
            for m, p in v["precip_by_source"].items():
                totals[m] = totals.get(m, 0.0) + p
                sn = v["snow_by_source"].get(m)
                if sn is not None:
                    snows[m] = snows.get(m, 0.0) + sn
        t += dt.timedelta(hours=1)
    temps = [x for _, x, _ in rest if x is not None]
    rest = [r for r in rest if r[0] >= hour0]  # amounts, chance and cloud: the rest of the day only
    nb = now_block or {}
    same_day = nb.get("so_far_since") == start.strftime("%Y-%m-%dT%H:%M:%SZ")
    hs, ls = (nb.get("high_so_far"), nb.get("low_so_far")) if same_day else (None, None)
    hi_f, lo_f = (max(temps) if temps else None), (min(temps) if temps else None)
    high = max(x for x in (hs, hi_f) if x is not None) if (hs is not None or hi_f is not None) else None
    low = min(x for x in (ls, lo_f) if x is not None) if (ls is not None or lo_f is not None) else None
    so_far = nb.get("precip_so_far_mm") if same_day else None
    amounts = [v["precip_mm"] for _, _, v in rest if v["precip_mm"] is not None]
    seen = observed_through(nb, start)
    if so_far is not None and seen:
        # Both are hour-ending: only the hours after the station's last one, up to 06 UTC,
        # so no hour's rain is counted twice or missed.
        t = seen + dt.timedelta(hours=1)
        amounts = []
        while t <= end:
            mm = hour_values(sources, t, issue, scores, hscores, phase_scores)["precip_mm"]
            amounts += [] if mm is None else [mm]
            t += dt.timedelta(hours=1)
    rest_mm = max(sum(amounts), 0.0) if amounts else None
    wet = [m for m, p in totals.items() if p >= WET_DAY_MM]
    chance = day_chance(totals, scores, _lead(start, issue))
    shares = [min(1.0, snows[m] / 0.7 / totals[m]) for m in wet if m in snows and totals[m] > 0]
    cloud = _median([_median([s["cloud"].get(hour_key(t)) for t, _, _ in rest]) for s in sources.values()])
    cond = (phase_from_share(_period_share(phases, shares), hi_f) if chance is not None and chance >= 0.5
            else sky_class(cloud))
    return {
        "date": issue.isoformat(),
        "hours": {"from": start.strftime("%Y-%m-%dT%H:00:00Z"), "to": end.strftime("%Y-%m-%dT%H:00:00Z")},
        "high": _r(high), "low": _r(low),
        "high_from": None if high is None else
        ("observed" if hs is not None and (hi_f is None or hs >= hi_f) else "forecast"),
        "low_from": None if low is None else
        ("observed" if ls is not None and (lo_f is None or ls <= lo_f) else "forecast"),
        "precip_so_far_mm": so_far,
        "precip_rest_mm": _r(rest_mm),
        "precip_mm": _r((so_far or 0.0) + (rest_mm or 0.0)) if (so_far is not None or rest_mm is not None) else None,
        "precip_chance_rest": None if chance is None else int(round(100 * chance)),
        "condition": cond,
        "verified": False,
    }


def day_condition(sources: dict, date: dt.date, chance_pct, high, low, fixes=None, precip_mm=None, zone=None) -> dict:
    """The day's general weather over its climate day (module docstring), or a searched place's own day."""
    keys = [hour_key(t) for t in hours_of(date, zone)]
    clouds, shares = [], []
    for s in sources.values():
        cs_ = [s["cloud"][k] for k in keys if k in s["cloud"]]
        if len(cs_) >= 20:
            clouds.append(sum(cs_) / len(cs_))
        pr = [s["precip"][k] for k in keys if k in s["precip"]]
        sn = [s["snowfall"][k] for k in keys if k in s["snowfall"]]
        if len(pr) >= 20 and len(sn) >= 20 and sum(pr) >= WET_DAY_MM:
            shares.append(min(1.0, sum(sn) / 0.7 / sum(pr)))
    cloud = _median(clouds)
    share = snow = None
    if chance_pct is not None and chance_pct >= 50:
        hours = [phase.forecast_hour(sources, k, fixes) for k in keys] if fixes else []
        share = _period_share(hours, shares)
        if share is not None:
            cls = phase_from_share(share)
            snow = phase.day_snow_water(hours, precip_mm)
            if fixes and snow is None and precip_mm is not None:
                snow = share * precip_mm
        elif high is not None and low is not None:  # no snowfall data: the day's mean temperature
            cls = phase_from_share(None, (high + low) / 2)
        else:
            cls = None
    else:
        cls = sky_class(cloud)
    # Classify before rounding the wet day's share for publication.
    return {"class": cls, "cloud_pct": None if cloud is None else int(round(cloud)),
            "sources": len(clouds), "snow_share": None if share is None else round(share, 2),
            "snow_cm": _r(snow)}
