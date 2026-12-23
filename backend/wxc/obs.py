"""Latest station observation per place ("now" block), from ECCC real-time SWOB.

Source: MSC GeoMet OGC API, collection swob-realtime (checked live 25 Nov 2026):
https://api.weather.gc.ca/collections/swob-realtime
Surface weather observations from ECCC and partner networks, last 30 days.
One record per minute and one per hour per station; `_is-minutely_obs-value`
tells them apart.

Station rule (owner decision, 25 Nov 2026): a place shows observations only
from a station it approves in config/places.json (`obs_station`), that is run
by ECCC itself (SWOB `data_pvdr-value` "MSC", so no NAV CANADA or partner
station), and that lies within MAX_KM of the place. Places without one get no
"now" block.

Two requests per place per hour:
1. Every hourly record since the start of the current climate day (06 UTC, as
   scoring uses) or the last 13 hours, whichever is longer. The records after
   06 UTC give the observed high, low and precipitation so far. Chosen over
   keeping a running high and low in the store: nothing to get out of step
   after a missed hour or a late record, and a missed hour is recovered by the
   next run. With `properties` the answer is about 6 KB (109 KB without).
2. The newest minute record (limit 1, about 4.5 KB). Hourly records post 0 to
   6 minutes after the hour (Datamart file times, 25 Nov 2026), so without it
   "now" is up to about 70 minutes old when the job runs.

Current values (owner rule, 26 Nov 2026): temp, dew point, humidity, wind and
gust come from whichever record is newer, the minute or the hourly one. A
minute value is used only if its SWOB quality flag is there and passed (100).
Minute records carry no flag on dew point, wind or gust (checked on 200
records, 25 and 26 Nov 2026), so those fall back to the newest hourly record
rather than going blank. Pressure, tendency and the last hour's precipitation
always come from the hourly record. `values_from` in the block says which
record each value came from and when that record was observed. If the minute
request fails, the block is built from hourly records alone, as before.

Usage policy (https://eccc-msc.github.io/open-data/usage-policy/readme_en,
checked 25 Nov 2026): add a meaningful User-Agent; ask only for data we use;
no no-cache headers; contact MSC above 86,400 requests a day (we make 48).
Licence: ECCC Data Server End-use Licence (same credit as the daily data,
backend/wxc/eccc.py); it must not be used in a way that suggests official
status or endorsement (section 5).

Precipitating now (owner decision, 28 Nov 2026: "now" comes from
measurements first): `precip_now` from the minute records of the last 15
minutes. SWOB-ML User Guide v8.17 (15 Jul 2026, section 5.2.3,
https://dd.weather.gc.ca/today/observations/doc/SWOB-ML_Product_User_Guide_v8.17_e.pdf):
"precipitation" elements come from the all-weather weighing gauge (liquid and
frozen), "rainfall" from the tipping bucket (liquid only). The station has no
precipitation-type sensor. So:
- falling: the gauge's 10-minute amount (`pcpn_amt_pst10mts`, used only with
  data flag 1, "derived"; 4 means "incomplete") is 0.1 mm or more, or the
  tipping bucket (`rnfl_amt_pst1mt`, 0.2 mm a tip) tipped in the last 10
  minutes. Checked on 5,970 minute records, 24 to 28 Nov 2026 (rain only,
  small sample): 94% of minutes at 0.1 mm or more fell in hours with 0.2 mm or
  more, and 0.1% of minutes in dry hours showed 0.1 mm.
- phase, when falling: wet-bulb 2.0 deg C or above rain, 0.5 or below snow
  (mixed if the tipping bucket also tipped), between mixed (rain if it
  tipped); without a wet-bulb: air above 4.5 deg C rain (the guide's own
  liquid criterion), 0 or below snow, otherwise unknown. Thresholds are the
  research doc's estimate (docs/research/HOURLY_AND_CONDITIONS.md), to be
  tuned on saved snow-depth records.
- No minute record in the last MINUTE_FRESH_MIN minutes: `precip_now` is null.

Output: data/store/<place>/now.json, the block publish.py puts in the file.
It is replaced only by a good answer, so after a refusal the last block stays
and its `observed_at` shows its age (the app dims it after 3 h and hides the
values after 12 h). Also kept (to-do #57): after an answer that is not a
GeoJSON object with a feature list (logged "malformed"), and when the answer's
newest reading is older than the saved block's (a lagging server; logged
"older_reading"), so `observed_at` never moves back and an old reading is
never saved with a new `fetched_at`.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .daily import CLIMATE_DAY_OFFSET_H
from .refresh import _write_json, iso, refusal_logger

URL = "https://api.weather.gc.ca/collections/swob-realtime/items"
USER_AGENT = "weather-consensus/0.1 (+https://github.com/deirdeezy/weather-consensus)"
SOURCE = "ECCC SWOB real-time (MSC GeoMet swob-realtime)"
MAX_KM = 10.0           # owner rule: a station within about 10 km of the place
ECCC_PROVIDER = "MSC"   # SWOB data provider for ECCC's own stations
LOOKBACK_H = 13         # always look this far back for the newest record
TRIES = 4
QA_GOOD = 100           # SWOB quality flag for a value that passed checks

# Record fields we read (each also asks for its "-qa" flag where SWOB has one).
WIND, WIND_DIR = "avg_wnd_spd_10m_pst2mts", "avg_wnd_dir_10m_pst2mts"
WIND10, WIND_DIR10 = "avg_wnd_spd_10m_pst10mts", "avg_wnd_dir_10m_pst10mts"
GUST = "max_wnd_spd_10m_pst10mts"
VALUES = ["air_temp", "dwpt_temp", "rel_hum", WIND, WIND_DIR, WIND10, WIND_DIR10, GUST,
          "mslp", "pres_tend_char_pst3hrs", "pres_tend_amt_pst3hrs", "pcpn_amt_pst1hr",
          "max_air_temp_pst1hr", "min_air_temp_pst1hr"]
# Precipitation-now fields, asked for by their exact names (they carry data
# flags or quality flags as named here, not both).
PRECIP_FIELDS = ["pcpn_amt_pst10mts", "pcpn_amt_pst10mts-data_flag-value", "rnfl_amt_pst1mt",
                 "rnfl_amt_pst1mt-qa", "wetblb_temp", "wetblb_temp-data_flag-value"]
FIELDS = ["date_tm-value", "clim_id-value", "data_pvdr-value", "_is-minutely_obs-value"] \
    + VALUES + [f"{v}-qa" for v in VALUES] + PRECIP_FIELDS
MINUTES = 15            # minute records asked for (the newest sets the current values)
MINUTE_FRESH_MIN = 20   # precip_now only from a minute record this recent
FALLING_GAUGE_MM = 0.1  # weighing gauge, 10 minutes
FALLING_TIP_MM = 0.2    # tipping bucket, one tip, 10 minutes
BUCKET_COLD_C = 0.0     # at or below this wet bulb (else air), a lone tip needs the weighing gauge
DERIVED = 1             # SWOB data flag "value has been reformulated or mathematically derived"


def day_start(now: int) -> dt.datetime:
    """Start of the climate day (UTC) that `now` falls in: 06 UTC."""
    t = dt.datetime.fromtimestamp(now, dt.timezone.utc)
    d = (t + dt.timedelta(hours=CLIMATE_DAY_OFFSET_H)).date()
    return dt.datetime.combine(d, dt.time(0), dt.timezone.utc) - dt.timedelta(hours=CLIMATE_DAY_OFFSET_H)


def query_url(climate_id: str, since: dt.datetime) -> str:
    """Every hourly record since `since`, oldest first."""
    q = {"f": "json", "clim_id-value": climate_id, "_is-minutely_obs-value": "false",
         "datetime": f"{since:%Y-%m-%dT%H:%M:%SZ}/..", "sortby": "date_tm-value",
         "limit": 100, "properties": ",".join(FIELDS)}
    return URL + "?" + urllib.parse.urlencode(q)


def minute_query_url(climate_id: str, since: dt.datetime) -> str:
    """The newest MINUTES minute records since `since`, newest first."""
    q = {"f": "json", "clim_id-value": climate_id, "_is-minutely_obs-value": "true",
         "datetime": f"{since:%Y-%m-%dT%H:%M:%SZ}/..", "sortby": "-date_tm-value",
         "limit": MINUTES, "properties": ",".join(FIELDS)}
    return URL + "?" + urllib.parse.urlencode(q)


def get_json(url: str, tries: int = TRIES, log=print, sleep=time.sleep) -> dict:
    """GET with a meaningful User-Agent and retries. log(kind, detail) for each
    failed try: "limit" (HTTP 429 or 503, the server refused) or "network"."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    last = None
    for k in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            log("limit" if e.code in (429, 503) else "network", f"try {k + 1}/{tries}: {last}")
        except Exception as e:  # reset, timeout, unreadable answer
            last = e
            log("network", f"try {k + 1}/{tries}: {e}")
        if k < tries - 1:
            sleep(5 * (k + 1))
    raise RuntimeError(f"no answer after {tries} tries: {last}")


def distance_km(lat1, lon1, lat2, lon2) -> float:
    """Great-circle distance (haversine, mean Earth radius 6371 km)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def _num(props: dict, key: str):
    """A value we trust: a finite number whose quality flag, if any, is good."""
    v = props.get(key)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None
    qa = props.get(f"{key}-qa")
    if qa is not None and qa != QA_GOOD:
        return None
    return float(v)


def _num_flagged(props: dict, key: str):
    """A minute-record value we trust: as `_num`, and its quality flag must be
    there and passed. A missing flag means use the hourly value instead."""
    if props.get(f"{key}-qa") != QA_GOOD:
        return None
    return _num(props, key)


def _r(x, nd):
    return None if x is None else round(x, nd)


def _time(props: dict) -> dt.datetime | None:
    s = props.get("date_tm-value")
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(dt.timezone.utc)
    except Exception:
        return None


def tendency(code, change_hpa) -> str | None:
    """Pressure tendency over 3 h from the WMO characteristic code (table 0200):
    0 to 3 higher than (or as high as) 3 h ago, 4 steady, 5 to 8 lower (or as
    low). A net change of 0 is steady."""
    if code is None:
        return None
    c = int(code)
    if c == 4 or change_hpa == 0:
        return "steady"
    if 0 <= c <= 3:
        return "rising"
    if 5 <= c <= 8:
        return "falling"
    return None


def _wind(props: dict, num) -> tuple:
    """2-minute mean wind and direction, or the 10-minute mean if it is missing."""
    wind, wind_dir = num(props, WIND), _num(props, WIND_DIR)
    if wind is None:
        wind, wind_dir = num(props, WIND10), _num(props, WIND_DIR10)
    return wind, wind_dir


def _flagged(props: dict, key: str, flag: int = DERIVED):
    """A value whose data flag is `flag` (SWOB data_flags table), else None."""
    if props.get(f"{key}-data_flag-value") != flag:
        return None
    v = props.get(key)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None
    return float(v)


def phase_of(wet_bulb, air_temp, tipped) -> str | None:
    """Rain, snow or mixed for precipitation falling now (rules in the module docstring)."""
    if wet_bulb is not None:
        if wet_bulb >= 2.0:
            return "rain"
        if wet_bulb <= 0.5:
            return "mixed" if tipped else "snow"
        return "rain" if tipped else "mixed"
    if air_temp is None:
        return None
    if air_temp > 4.5:
        return "rain"
    if air_temp <= 0:
        return "snow"
    return None


def precip_now(minutes: list[dict], hourly: dict | None, now: int) -> dict | None:
    """Is it raining or snowing now, measured: from the minute records of the
    last minutes (newest first or in any order) and the newest hourly record.
    None when no minute record is MINUTE_FRESH_MIN minutes old or newer."""
    recs = sorted(((t, p) for p in minutes if (t := _time(p)) is not None), key=lambda r: r[0])
    if not recs:
        return None
    t, m = recs[-1]
    if now - t.timestamp() > MINUTE_FRESH_MIN * 60:
        return None
    gauge = _flagged(m, "pcpn_amt_pst10mts")
    window = [q for u, q in recs if t - dt.timedelta(minutes=10) < u <= t]
    tips = [_num_flagged(q, "rnfl_amt_pst1mt") for q in window]
    tips = [x for x in tips if x is not None]
    bucket = round(sum(tips), 1) if len(tips) >= 8 else None  # 8 of the 10 minutes
    tipped = bucket is not None and bucket >= FALLING_TIP_MM
    wb, wb_from = _flagged(m, "wetblb_temp"), "minute"
    if wb is None:  # the gauge station's own newest air and humidity, not an hour-old record
        ta, rh = _num_flagged(m, "air_temp"), _num_flagged(m, "rel_hum")
        if ta is not None and rh is not None:
            from .phase import wet_bulb
            wb, wb_from = float(wet_bulb(ta, rh)), "minute"
    if wb is None and hourly:
        wb, wb_from = _flagged(hourly, "wetblb_temp"), "hourly"
    if wb is None:
        wb_from = None
    air = _num_flagged(m, "air_temp")
    if air is None and hourly:
        air = _num(hourly, "air_temp")
    # A tipping bucket cannot catch snow and false-tips in the cold (frost, melt, a
    # settling bucket). Below freezing, a lone tip with the weighing gauge readable
    # and dry is not precipitation: the weighing gauge catches snow and freezing rain.
    # (Owner report, 21 Dec 2026: "snow" shown under a clear sky at -3 C.)
    cold = (wb if wb is not None else air)
    if tipped and gauge is not None and gauge < FALLING_GAUGE_MM \
            and cold is not None and cold <= BUCKET_COLD_C:
        tipped = False
    if gauge is None and bucket is None:
        falling = None  # neither gauge readable: unknown, not dry
    else:
        falling = (gauge is not None and gauge >= FALLING_GAUGE_MM) or tipped
    return {
        "observed_at": iso(int(t.timestamp())),
        "falling": falling,
        "phase": phase_of(wb, air, tipped) if falling else None,
        "gauge_10min_mm": _r(gauge, 1),
        "rain_gauge_10min_mm": bucket,
        "wet_bulb": _r(wb, 1),
        "wet_bulb_from": wb_from,
        "air_temp": _r(air, 1),
    }


def build_now(records: list[dict], geometry: dict | None, place: dict, station: dict,
              now: int, minute: dict | None = None, minutes: list[dict] | None = None) -> dict | None:
    """The "now" block from hourly records (oldest first) and, if given, the
    newest minute record. None if there is no hourly record."""
    recs = [(t, p) for p in records if (t := _time(p)) is not None]
    recs.sort(key=lambda r: r[0])
    if not recs:
        return None
    t, p = recs[-1]
    start = day_start(now)
    window = [(u, q) for (u, q) in recs if start < u <= dt.datetime.fromtimestamp(now, dt.timezone.utc)]

    # Current values: the minute record when it is newer and the value has a
    # passed quality flag; otherwise the newest hourly record.
    tm = _time(minute) if minute else None
    if tm is None or tm <= t:
        minute, tm = None, None
    picked, used = {}, {}
    for name, key in (("temp", "air_temp"), ("dew_point", "dwpt_temp"), ("humidity", "rel_hum"),
                      ("gust", GUST)):
        v = _num_flagged(minute, key) if minute else None
        picked[name], used[name] = (v, "minute") if v is not None else (_num(p, key), "hourly")
    wind = _wind(minute, _num_flagged) if minute else (None, None)
    picked["wind"], used["wind"] = (wind, "minute") if wind[0] is not None else (_wind(p, _num), "hourly")
    wind, wind_dir = picked["wind"]
    in_use = "minute" in used.values()
    observed = tm if in_use else t
    mslp = _num(p, "mslp")
    change = _num(p, "pres_tend_amt_pst3hrs")

    highs = [x for _, q in window if (x := _num(q, "max_air_temp_pst1hr")) is not None]
    lows = [x for _, q in window if (x := _num(q, "min_air_temp_pst1hr")) is not None]
    rain = [_num(q, "pcpn_amt_pst1hr") for _, q in window]
    # A station gap leaves an hour with no record at all: the total would
    # undercount, so count the hours that should be there up to the newest one.
    hours_due = int((window[-1][0] - start).total_seconds() // 3600) if window else 0
    complete = len({u for u, _ in window}) >= hours_due
    lon, lat = (geometry or {}).get("coordinates", [None, None])[:2]
    so_far = round(sum(rain), 1) if rain and complete and all(x is not None for x in rain) else None
    block = {
        "observed_at": iso(int(observed.timestamp())),
        "fetched_at": iso(now),
        "source": SOURCE,
        "station": {
            "network": station["network"], "id": station["climate_id"], "name": station["name"],
            "distance_km": None if lat is None else round(distance_km(place["lat"], place["lon"], lat, lon), 1),
        },
        "values_from": {
            "minute_at": iso(int(tm.timestamp())) if in_use else None,
            "hourly_at": iso(int(t.timestamp())),
            **{k: used[k] for k in ("temp", "dew_point", "humidity", "wind", "gust")},
        },
        "temp": _r(picked["temp"], 1),
        "dew_point": _r(picked["dew_point"], 1),
        "humidity": None if (h := picked["humidity"]) is None else int(round(h)),
        "wind_kmh": _r(wind, 1),
        "wind_dir_deg": None if wind_dir is None else int(round(wind_dir)) % 360,
        "gust_kmh": _r(picked["gust"], 1),
        "pressure_kpa": None if mslp is None else round(mslp / 10, 2),
        "pressure_tendency": tendency(_num(p, "pres_tend_char_pst3hrs"), change),
        "pressure_change_3h_kpa": None if change is None else round(change / 10, 2),
        "precip_1h_mm": _r(_num(p, "pcpn_amt_pst1hr"), 1),
        "high_so_far": _r(max(highs), 1) if highs else None,
        "low_so_far": _r(min(lows), 1) if lows else None,
        # A missing hour would undercount the total: no total then.
        "precip_so_far_mm": so_far,
        "so_far_since": iso(int(start.timestamp())),
        "so_far_hours": len(window),
        "precip_now": precip_now(minutes if minutes is not None else ([minute] if minute else []), p, now),
    }
    # Only when snow alone fell: its depth, so the app can say cm instead of mm.
    from .phase import fell_as_snow
    hour = lambda q: tuple(_num(q, k) for k in ("pcpn_amt_pst1hr", "air_temp", "rel_hum"))
    today = fell_as_snow([hour(q) for _, q in window]) if so_far else None
    if today is not None:
        block["snow_so_far_cm"] = round(today, 1)
    last = fell_as_snow([hour(p)])
    if last is None and today is not None and block["precip_1h_mm"] == 0:
        last = 0.0
    if last is not None:
        block["snow_1h_cm"] = round(last, 1)
    return block


def fetch_now(place: dict, store: Path, now: int | None = None, get=get_json,
              echo=print) -> dict | None:
    """Fetch and save the "now" block for one place. Returns it, or None when
    the place has no approved station or nothing usable came back (the last
    saved block, if any, is left in place)."""
    now = int(time.time() if now is None else now)
    station = place.get("obs_station")
    if not station:
        return None
    log = refusal_logger(store, place["id"], echo)
    since = min(day_start(now), dt.datetime.fromtimestamp(now - LOOKBACK_H * 3600, dt.timezone.utc))
    url = query_url(station["climate_id"], since)
    try:
        payload = get(url, log=lambda k, d: log("eccc_swob", k, d))
    except Exception as e:
        log("eccc_swob", "gave_up", e)
        return None
    problem = swob_problem(payload)
    if problem:
        log("eccc_swob", "malformed", problem)
        return None

    feats = [f for f in payload.get("features", []) or []
             if isinstance(f, dict) and isinstance(f.get("properties"), dict)]
    feats = [f for f in feats
             if str(f["properties"].get("clim_id-value")) == station["climate_id"]
             and f["properties"].get("_is-minutely_obs-value") is not True]
    if not feats:
        log("eccc_swob", "obs", f"no hourly record for {station['climate_id']} since {since:%Y-%m-%dT%H:%MZ}")
        return None
    newest = max(feats, key=lambda f: str(f["properties"].get("date_tm-value")))
    provider = newest["properties"].get("data_pvdr-value")
    if provider != ECCC_PROVIDER:
        log("eccc_swob", "obs", f"station {station['climate_id']} provider {provider!r}, not ECCC: not shown")
        return None
    geometry = newest.get("geometry")
    minutes = fetch_minutes(station, since, get, log)
    minute = max(minutes, key=_time) if minutes else None
    block = build_now([f["properties"] for f in feats], geometry, place, station, now, minute, minutes)
    km = block["station"]["distance_km"] if block else None
    if km is None or km > MAX_KM:
        log("eccc_swob", "obs", f"station {station['climate_id']} at {km} km, over {MAX_KM:g} km: not shown")
        return None
    saved = load_now(store, place)
    if saved and str(saved.get("observed_at") or "") > block["observed_at"]:
        log("eccc_swob", "older_reading",
            f"newest reading {block['observed_at']} is older than the saved {saved['observed_at']}; saved block kept")
        return None
    _write_json(store / place["id"] / "now.json", block)
    return block


def swob_problem(payload) -> str | None:
    """Why a SWOB answer cannot be read at all, or None."""
    if not isinstance(payload, dict):
        return "answer is not a JSON object"
    if not isinstance(payload.get("features", []), list):
        return "answer without a feature list"
    return None


def fetch_minute(station: dict, since: dt.datetime, get, log) -> dict | None:
    """Properties of the newest minute record from the station, or None."""
    recs = fetch_minutes(station, since, get, log)
    return max(recs, key=_time) if recs else None


def fetch_minutes(station: dict, since: dt.datetime, get, log) -> list[dict]:
    """Properties of the station's newest minute records (up to MINUTES), or
    []. A refusal is logged and the block is then built from hourly records
    alone (and has no precip_now)."""
    try:
        payload = get(minute_query_url(station["climate_id"], since),
                      log=lambda k, d: log("eccc_swob", k, f"minute record: {d}"))
    except Exception as e:
        log("eccc_swob", "gave_up", f"minute record: {e}")
        return []
    problem = swob_problem(payload)
    if problem:
        log("eccc_swob", "malformed", f"minute record: {problem}")
        return []
    recs = [f["properties"] for f in payload.get("features", []) or []
            if isinstance(f, dict) and isinstance(f.get("properties"), dict)]
    recs = [p for p in recs
            if str(p.get("clim_id-value")) == station["climate_id"]
            and p.get("_is-minutely_obs-value") is True
            and p.get("data_pvdr-value") == ECCC_PROVIDER and _time(p) is not None]
    return recs


def load_now(store: Path, place: dict) -> dict | None:
    """The saved block, only for a place that still approves its station."""
    # A US place approves a `noaa_station` instead (backend/wxc/noaa_obs.py).
    approved = (place.get("obs_station") or {}).get("climate_id") or (place.get("noaa_station") or {}).get("id")
    if not approved:
        return None
    path = store / place["id"] / "now.json"
    if not path.exists():
        return None
    try:
        block = json.loads(path.read_text())
    except Exception:
        return None
    if (block.get("station") or {}).get("id") != approved:
        return None
    return block
