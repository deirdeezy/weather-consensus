"""Latest station observation ("now" block) for a US place, from the National
Weather Service API. Same block, same file and same rules as backend/wxc/obs.py
(Canada), so publish.py and the readers need nothing new.

Source: https://api.weather.gov/stations/<ICAO>/observations (docs:
https://www.weather.gov/documentation/services-web-api, checked 22 Dec 2026):
free, public domain, no key, a meaningful User-Agent is required. One request
per place per run (about 60 KB); the answer covers the climate day so far.

- Station: only the one a place approves in config/places.json
  (`noaa_station`), within MAX_KM of the place.
- Values: only those whose quality flag is verified, screened, coarse pass or
  subjective good (V, S, C, G; https://madis.ncep.noaa.gov/madis_sfc_qc_notes.shtml).
  A missing value stays missing, never a guess.
- Precipitation: the API gives null both for "none" and for "not measured".
  An automated station with a precipitation sensor (remark AO2) sends a P group
  in its routine hourly report when any fell, and PNO when the gauge is out
  (Federal Meteorological Handbook No. 1, 2019, chapter 12: "The group shall be
  omitted if no precipitation occurred since the last METAR"), so a routine AO2
  report with neither is a measured 0.
- The high and low so far are the highest and lowest reported temperatures.
- A failed request keeps the last saved block, whose age the app shows.
"""
from __future__ import annotations

import datetime as dt
import re
import time
import urllib.parse
from pathlib import Path

from .obs import LOOKBACK_H, MAX_KM, _r, day_start, distance_km, get_json, load_now
from .refresh import _write_json, iso, refusal_logger

URL = "https://api.weather.gov/stations/{icao}/observations"
SOURCE = "NOAA National Weather Service API (api.weather.gov)"
GOOD = set("VSCG")
CREDIT = {"text": "Current readings: NOAA National Weather Service (public domain).",
          "licence": "Public Domain (US Government work)",
          "url": "https://www.weather.gov/documentation/services-web-api",
          "licence_url": "https://www.weather.gov/disclaimer"}


def query_url(icao: str, since: dt.datetime) -> str:
    return URL.format(icao=icao) + "?" + urllib.parse.urlencode(
        {"start": since.strftime("%Y-%m-%dT%H:%M:%SZ"), "limit": 500})


def _time(p: dict) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(p["timestamp"]).astimezone(dt.timezone.utc)
    except (KeyError, TypeError, ValueError):
        return None


def _num(p: dict, key: str) -> float | None:
    v = p.get(key)
    if not isinstance(v, dict) or v.get("qualityControl") not in GOOD:
        return None
    x = v.get("value")
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _routine(t: dt.datetime) -> bool:
    """The hourly report, sent in the last ten minutes of the hour."""
    return t.minute >= 50


def rain_1h(p: dict, t: dt.datetime) -> float | None:
    """The hour's precipitation, mm (module docstring); routine reports only."""
    if not _routine(t):
        return None
    x = _num(p, "precipitationLastHour")
    if x is not None:
        return x
    raw = str(p.get("rawMessage") or "")
    if " AO2" in raw and not re.search(r"\s(PNO|P\d{4})\b", raw):
        return 0.0
    return None


def _hour(t: dt.datetime) -> dt.datetime:
    return t.replace(minute=0, second=0, microsecond=0)


def _hour_rain(recs: list, hour: dt.datetime) -> float | None:
    """The most any of the hour's late reports measured: a special report minutes after
    the routine one counts only the rain since it, so it must not replace the hour's."""
    xs = [rain_1h(q, u) for u, q in recs if _hour(u) == hour and _routine(u)]
    most = max((x for x in xs if x is not None), default=None)
    return None if None in xs and not most else most  # an unreadable amount is unknown, not 0


def build_now(records: list[dict], geometry: dict | None, place: dict, station: dict, now: int) -> dict | None:
    """The "now" block from the station's reports, or None without a usable temperature."""
    end = dt.datetime.fromtimestamp(now, dt.timezone.utc)
    recs = sorted(((t, p) for p in records if (t := _time(p)) is not None and t <= end), key=lambda r: r[0])
    with_temp = [r for r in recs if _num(r[1], "temperature") is not None]
    if not with_temp:
        return None
    t, p = with_temp[-1]
    start = day_start(now)
    window = [(u, q) for u, q in recs if u > start]
    temps = [x for _, q in window if (x := _num(q, "temperature")) is not None]
    hours = {h: _hour_rain(window, h) for h in {_hour(u) for u, _ in window if _routine(u)}}
    due = int((t - start).total_seconds() // 3600) + (1 if _routine(t) else 0)
    rain = list(hours.values())
    routine = [(u, q) for u, q in recs if _routine(u) and u <= t]

    pressure = _num(p, "seaLevelPressure")
    before = next((x for u, q in reversed(recs) if abs((t - u).total_seconds() - 3 * 3600) <= 600
                   and (x := _num(q, "seaLevelPressure")) is not None), None)
    change = None if pressure is None or before is None else round((pressure - before) / 1000, 2)
    lon, lat = (geometry or {}).get("coordinates", [None, None])[:2]
    speed, gust, humidity, direction = (_num(p, k) for k in
                                        ("windSpeed", "windGust", "relativeHumidity", "windDirection"))
    at = iso(int(t.timestamp()))
    fresh_rain = routine and (t - routine[-1][0]).total_seconds() < 3600
    return {
        "observed_at": at,
        "fetched_at": iso(now),
        "source": SOURCE,
        "station": {"network": "NOAA", "id": station["id"], "name": station["name"],
                    "distance_km": None if lat is None else round(distance_km(place["lat"], place["lon"], lat, lon), 1)},
        "values_from": {"minute_at": None, "hourly_at": at,
                        **{k: "hourly" for k in ("temp", "dew_point", "humidity", "wind", "gust")}},
        "temp": _r(_num(p, "temperature"), 1),
        "dew_point": _r(_num(p, "dewpoint"), 1),
        "humidity": None if humidity is None else min(100, int(round(humidity))),
        "wind_kmh": _r(speed, 1),
        "wind_dir_deg": None if speed is None or direction is None else int(round(direction)) % 360,
        "gust_kmh": _r(gust, 1),
        "pressure_kpa": None if pressure is None else round(pressure / 1000, 2),
        "pressure_tendency": None if change is None else "steady" if change == 0 else "rising" if change > 0 else "falling",
        "pressure_change_3h_kpa": change,
        "precip_1h_mm": _r(_hour_rain(routine, _hour(routine[-1][0])), 1) if fresh_rain else None,
        "high_so_far": _r(max(temps), 1) if temps else None,
        "low_so_far": _r(min(temps), 1) if temps else None,
        # A missing hour would undercount the total: no total then.
        "precip_so_far_mm": round(sum(rain), 1) if rain and len(rain) >= due and None not in rain else None,
        "so_far_since": iso(int(start.timestamp())),
        "so_far_hours": len(hours),
        "precip_now": None,
    }


def fetch_now(place: dict, store: Path, now: int | None = None, get=get_json, echo=print) -> dict | None:
    """Fetch and save the block for one place; None when nothing usable came back (the saved block stays)."""
    now = int(time.time() if now is None else now)
    station = place["noaa_station"]
    log = refusal_logger(store, place["id"], echo)
    since = min(day_start(now), dt.datetime.fromtimestamp(now - LOOKBACK_H * 3600, dt.timezone.utc))
    try:
        payload = get(query_url(station["icao"], since), log=lambda k, d: log("noaa_obs", k, d))
    except Exception as e:
        log("noaa_obs", "gave_up", e)
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get("features"), list):
        log("noaa_obs", "malformed", "answer without a feature list")
        return None
    feats = [f for f in payload["features"] if isinstance(f, dict) and isinstance(f.get("properties"), dict)
             and str(f["properties"].get("station", "")).endswith("/" + station["icao"])]
    block = build_now([f["properties"] for f in feats], feats[0].get("geometry") if feats else None,
                      place, station, now)
    if block is None:
        log("noaa_obs", "obs", f"no usable report from {station['icao']} since {since:%Y-%m-%dT%H:%MZ}")
        return None
    km = block["station"]["distance_km"]
    if km is None or km > MAX_KM:
        log("noaa_obs", "obs", f"station {station['icao']} at {km} km, over {MAX_KM:g} km: not shown")
        return None
    saved = load_now(store, place)
    if saved and str(saved.get("observed_at") or "") > block["observed_at"]:
        log("noaa_obs", "older_reading",
            f"newest reading {block['observed_at']} is older than the saved {saved['observed_at']}; saved block kept")
        return None
    _write_json(store / place["id"] / "now.json", block)
    return block
