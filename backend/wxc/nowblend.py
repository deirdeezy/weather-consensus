""""Now" from several stations: quality checks and the blend (owner decision, 28 Nov 2026).

Research, tests and sources: docs/research/NOW_STATIONS.md (sections 2 and 3f).
Inputs each run: the place's own station block (Kitimat Forest Ave, ECCC,
backend/wxc/obs.py), the newest saved rows of the approved BC air stations
(backend/wxc/bcair.py), and our own forecast for the place (the newest saved
run of each source, with weights and habit fixes, backend/wxc/hourly.py).
No Open-Meteo call is made here.

Checks on every reading (MADIS surface QC, https://madis.ncep.noaa.gov/madis_sfc_qc_notes.shtml):
- range: temperature -45 to 42 deg C, dew point -50 to 32 deg C;
- internal: dew point more than 0.5 deg C above temperature fails both;
- step: more than 8 deg C from the station's reading about an hour earlier;
- stuck: the same temperature for 6 hours while the first guess moved more
  than 1.5 deg C;
- buddy: the station's departure from the first guess against what the other
  stations say (optimal interpolation, leave one out): fails beyond 3 times
  its own 30-day typical gap and at least 3 deg C;
- weekly rule: a station that failed 75% of its hours in the last 7 days is
  set aside until that falls below 25% (MADIS's numbers);
- age: readings over 3 hours old are not used (not a failure).

Temperature: optimal interpolation (NOAA RTMA idea). First guess = our blended
forecast for the place at each reading's time (un-nudged, hourly.blend_temp),
shifted to the station's height at -6.5 deg C per km. Departure = reading
minus that. Correlation between points exp(-(d/25 km)^2 - (dz/500 m)^2); each
station's error share = 0.05 x track record (its 30-day mean squared buddy
gap over the median station's, 0.5 to 4; 1 until 100 hours are known) x
(1 + hours of age). No per-station offset. Answer = first guess at the place
now + weighted departures. Settings tuned on 2023, tested Jan 2024 to Nov 2026:
0.65 deg C typical miss vs 0.90 for Forest Ave alone (NOW_STATIONS.md 3f).

Dew point: plain average of the stations that pass (Forest Ave's own; the BC
stations' from temperature and humidity, Magnus formula). Its checks: range,
internal, age, and a buddy check against the mean of the others (3 deg C). Humidity from the
blended temperature and dew point. Wind, gusts, pressure, precipitation and
the so-far values stay Forest Ave's.

Fallback (owner rule): when the Province's file is missing or late (its
newest approved row over LATE_H old), or there is no first guess, "now" is
Forest Ave alone and `blend.status` says so with the reason.

State between runs (data/store/<place>/bc_air/checks.json, small): each
station's readings of the last 8 hours (step and stuck), its pass or fail per
hour for 7 days (weekly rule), and per day the count, sum and sum of squares
of its buddy gaps for 30 days (typical gap and track record).
"""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path

import numpy as np

from . import bcair
from . import hourly as hr
from .obs import distance_km
from .refresh import _write_json, iso

METHOD = "oi_v1"
L_KM = 25.0
H_M = 500.0
EPS2 = 0.05
KAPPA = 1.0              # error share grows by this much per hour of age
LAPSE_T = -0.0065        # deg C per m
MAX_AGE_H = 3.0
LATE_H = 2.5             # the Province's file counts as late beyond this
T_RANGE = (-45.0, 42.0)
TD_RANGE = (-50.0, 32.0)
STEP_C = 8.0
STUCK_H = 6
STUCK_FG_C = 1.5
BUDDY_X = 3.0
BUDDY_MIN_C = 3.0
DEW_BUDDY_C = 3.0      # dew point: gap to the mean of the others
SIGMA_DEFAULT = 1.5
SIGMA_MIN_N = 200
TRACK_MIN_N = 100
TRACK_DAYS = 30
WEEK_H = 168
WEEK_TRIP, WEEK_RESET = 0.75, 0.25
WEEK_MIN_N = 24
KEEP_READINGS_H = 8
CHECKS = "checks.json"
FOREST = "station"      # role of the place's own station in the lists


# --- small helpers ---------------------------------------------------------------

def _t(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    try:
        return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def _iso(t: dt.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def dew_point(t, rh):
    """Magnus formula (Alduchov and Eskridge 1996 constants), deg C."""
    if t is None or rh is None or rh <= 0:
        return None
    rh = min(rh, 100.0)
    a, b = 17.625, 243.04
    g = math.log(rh / 100.0) + a * t / (b + t)
    return b * g / (a - g)


def humidity(t, td):
    if t is None or td is None:
        return None
    a, b = 17.625, 243.04
    return min(100.0, 100.0 * math.exp(a * td / (b + td) - a * t / (b + t)))


def _xy(lat, lon, lat0):
    return (lon * 111.32 * math.cos(math.radians(lat0)), lat * 110.57)


def correlation(a: dict, b: dict, lat0: float) -> float:
    ax, ay = _xy(a["lat"], a["lon"], lat0)
    bx, by = _xy(b["lat"], b["lon"], lat0)
    d = math.hypot(ax - bx, ay - by)
    dz = (a["elevation_m"] or 0) - (b["elevation_m"] or 0)
    return math.exp(-(d / L_KM) ** 2 - (dz / H_M) ** 2)


def oi_weights(points: list[dict], target: dict, e2: list[float]) -> np.ndarray:
    lat0 = target["lat"]
    n = len(points)
    R = np.array([[correlation(points[i], points[j], lat0) for j in range(n)] for i in range(n)])
    k = np.array([correlation(target, p, lat0) for p in points])
    return np.linalg.solve(R + np.diag(e2), k)


# --- first guess ---------------------------------------------------------------

def first_guess(sources: dict, scores: dict, hscores: dict, t: dt.datetime, issue: dt.date):
    """Our blended forecast for the place at time t (un-nudged, linear between
    whole hours, as hourly.nudge_offset). None if no source covers it."""
    t = t.astimezone(dt.timezone.utc).replace(tzinfo=None)
    h0 = t.replace(minute=0, second=0, microsecond=0)
    h1 = h0 + dt.timedelta(hours=1)
    a = hr.blend_temp(sources, hr.hour_key(h0), h0, hr._lead(h0, issue), scores, hscores)
    b = hr.blend_temp(sources, hr.hour_key(h1), h1, hr._lead(h1, issue), scores, hscores)
    if a is None and b is None:
        return None
    if a is None or b is None:
        return a if b is None else b
    return a + (b - a) * ((t - h0).total_seconds() / 3600.0)


# --- state between runs -----------------------------------------------------------

def load_state(store: Path, place_id: str) -> dict:
    p = bcair.folder(store, place_id) / CHECKS
    try:
        return json.loads(p.read_text()) if p.exists() else {"stations": {}}
    except Exception:
        return {"stations": {}}


def save_state(store: Path, place_id: str, state: dict) -> None:
    _write_json(bcair.folder(store, place_id) / CHECKS, state)


def _st(state: dict, sid: str) -> dict:
    s = state.setdefault("stations", {}).setdefault(sid, {})
    for k in ("readings", "hours", "gaps", "counted"):
        s.setdefault(k, {})
    s.setdefault("set_aside", False)
    return s


def sigma(state: dict, sid: str) -> float:
    g = _st(state, sid)["gaps"]
    n = sum(v[0] for v in g.values())
    if n < SIGMA_MIN_N:
        return SIGMA_DEFAULT
    s1 = sum(v[1] for v in g.values())
    s2 = sum(v[2] for v in g.values())
    return max(0.5, math.sqrt(max(0.0, s2 / n - (s1 / n) ** 2)))


def mean_sq(state: dict, sid: str):
    g = _st(state, sid)["gaps"]
    n = sum(v[0] for v in g.values())
    return None if n < TRACK_MIN_N else sum(v[2] for v in g.values()) / n


def track_scales(state: dict, ids: list[str]) -> dict:
    ms = {i: mean_sq(state, i) for i in ids}
    known = [v for v in ms.values() if v is not None]
    if len(known) < 2:
        return {i: 1.0 for i in ids}
    med = float(np.median(known))
    return {i: 1.0 if v is None or med <= 0 else min(4.0, max(0.5, v / med)) for i, v in ms.items()}


def week_fraction(state: dict, sid: str, now: dt.datetime):
    since = _iso(now - dt.timedelta(hours=WEEK_H))
    hs = [v for k, v in _st(state, sid)["hours"].items() if k >= since]
    return None if len(hs) < WEEK_MIN_N else sum(hs) / len(hs)


def update_state(state: dict, results: list[dict], now: dt.datetime) -> None:
    """Record this run's readings, pass or fail per hour, and buddy gaps
    (once per station and reading time); trim old entries; apply the weekly rule."""
    for r in results:
        if r.get("temp") is None or r["age_h"] > MAX_AGE_H:
            continue
        s = _st(state, r["id"])
        s["readings"][r["t"]] = r["temp"]
        hour = r["t"][:13] + ":00:00Z"
        s["hours"][hour] = 1 if r["fails"] else 0
        if r.get("gap") is not None and r["t"] not in s["counted"]:
            day = r["t"][:10]
            n, s1, s2 = s["gaps"].get(day, [0, 0.0, 0.0])
            s["gaps"][day] = [n + 1, round(s1 + r["gap"], 3), round(s2 + r["gap"] ** 2, 3)]
            s["counted"][r["t"]] = 1
    keep_r = _iso(now - dt.timedelta(hours=KEEP_READINGS_H))
    keep_w = _iso(now - dt.timedelta(hours=WEEK_H))
    keep_d = (now - dt.timedelta(days=TRACK_DAYS)).strftime("%Y-%m-%d")
    for sid in list(state.get("stations", {})):
        s = _st(state, sid)
        s["readings"] = {k: v for k, v in s["readings"].items() if k >= keep_r}
        s["counted"] = {k: v for k, v in s["counted"].items() if k >= keep_r}
        s["hours"] = {k: v for k, v in s["hours"].items() if k >= keep_w}
        s["gaps"] = {k: v for k, v in s["gaps"].items() if k >= keep_d}
        f = week_fraction(state, sid, now)
        if f is not None:
            if not s["set_aside"] and f >= WEEK_TRIP:
                s["set_aside"] = True
            elif s["set_aside"] and f < WEEK_RESET:
                s["set_aside"] = False
    state["updated_at"] = _iso(now)


# --- readings -------------------------------------------------------------------

def _value_time(block: dict, key: str):
    vf = block.get("values_from") or {}
    if vf.get(key) == "minute" and vf.get("minute_at"):
        return vf["minute_at"]
    return vf.get("hourly_at") or block.get("observed_at")


def readings(place: dict, station_block: dict | None, bc_lines: list[dict]) -> list[dict]:
    """One reading per station: the place's own station first, then the
    approved BC air stations' newest saved rows."""
    out = []
    own = place.get("obs_station") or {}
    if station_block and own.get("lat") is not None:
        out.append({"id": own["climate_id"], "name": own["name"], "network": own["network"],
                    "role": FOREST, "lat": own["lat"], "lon": own["lon"], "elevation_m": own.get("elevation_m"),
                    "t": _value_time(station_block, "temp"), "temp": station_block.get("temp"),
                    "dew_point": station_block.get("dew_point"),
                    "t_dew": _value_time(station_block, "dew_point")})
    near = place.get("nearby_stations") or {}
    newest = {}
    for ln in bc_lines:
        if ln.get("EMS_ID") and (ln["EMS_ID"] not in newest or ln["t"] > newest[ln["EMS_ID"]]["t"]):
            newest[ln["EMS_ID"]] = ln
    for st in near.get("stations", []):
        ln = newest.get(st["id"])
        if not ln:
            continue
        v = bcair.reading(ln)
        out.append({"id": st["id"], "name": st["name"], "network": near.get("network", "BC-ENV-AQ"),
                    "role": "nearby", "lat": st["lat"], "lon": st["lon"], "elevation_m": st.get("elevation_m"),
                    "t": ln["t"], "temp": v["temp"], "dew_point": dew_point(v["temp"], v["humidity"]),
                    "t_dew": ln["t"], "humidity": v["humidity"]})
    return out


def _history(state: dict, sid: str, before: str) -> list[tuple[dt.datetime, float]]:
    rs = _st(state, sid)["readings"]
    return sorted((_t(k), v) for k, v in rs.items() if k < before and _t(k) is not None)


def single_checks(r: dict, state: dict, fg_at) -> list[str]:
    """Range, internal, step and stuck checks on one reading. fg_at(t) -> first guess or None."""
    fails = []
    T, Td = r.get("temp"), r.get("dew_point")
    if T is not None and not (T_RANGE[0] <= T <= T_RANGE[1]):
        fails.append("range")
    if Td is not None and not (TD_RANGE[0] <= Td <= TD_RANGE[1]):
        fails.append("dew_range")
    if T is not None and Td is not None and Td > T + 0.5:
        fails.append("internal")
    t = _t(r["t"])
    hist = _history(state, r["id"], r["t"]) if t else []
    if T is not None and t is not None:
        prev = [v for u, v in hist if 0.5 * 3600 <= (t - u).total_seconds() <= 1.5 * 3600]
        if prev and abs(T - prev[-1]) > STEP_C:
            fails.append("step")
        window = [(u, v) for u, v in hist if (t - u).total_seconds() <= STUCK_H * 3600]
        if window and (t - window[0][0]).total_seconds() >= (STUCK_H - 1) * 3600 \
                and all(abs(v - T) < 0.01 for _, v in window):
            fgs = [x for x in (fg_at(u) for u, _ in window + [(t, T)]) if x is not None]
            if len(fgs) >= 2 and max(fgs) - min(fgs) > STUCK_FG_C:
                fails.append("stuck")
    return fails


# --- the blend --------------------------------------------------------------------

def blend(place: dict, station_block: dict | None, bc_lines: list[dict], sources: dict, scores: dict,
          hscores: dict, now: int, issue: dt.date, state: dict) -> dict:
    """{"values": {temp, dew_point, humidity} or None, "blend": the published
    block, "results": per-reading details (for the log and the state)}."""
    t_now = dt.datetime.fromtimestamp(now, dt.timezone.utc)
    target = {"lat": place["lat"], "lon": place["lon"], "elevation_m": place.get("elevation_m") or 0}
    cache: dict = {}

    def fg_at(t: dt.datetime):
        key = _iso(t)
        if key not in cache:
            cache[key] = first_guess(sources, scores, hscores, t, issue) if sources else None
        return cache[key]

    rs = readings(place, station_block, bc_lines)
    for r in rs:
        t = _t(r["t"])
        r["age_h"] = (t_now - t).total_seconds() / 3600.0 if t else float("inf")
        r["fails"] = single_checks(r, state, fg_at)
        r["set_aside"] = bool(_st(state, r["id"])["set_aside"])
        f = fg_at(t) if t else None
        r["fg"] = None if f is None else f + LAPSE_T * ((r["elevation_m"] or 0) - target["elevation_m"])
        r["dep"] = None if r["temp"] is None or r["fg"] is None else r["temp"] - r["fg"]
        r["gap"] = None

    nearby = [r for r in rs if r["role"] != FOREST]
    newest = max((_t(r["t"]) for r in nearby if _t(r["t"])), default=None)
    fg_now = fg_at(t_now)
    reason = None
    if not (place.get("nearby_stations") or {}).get("stations"):
        reason = "no nearby stations for this place"
    elif newest is None:
        reason = "the Province's air station file was not received"
    elif (t_now - newest).total_seconds() > LATE_H * 3600:
        reason = f"the Province's air station file is late (newest reading {(t_now - newest).total_seconds() / 3600:.1f} h old)"
    elif fg_now is None:
        reason = "no first guess (no forecast for the current hour)"

    def usable_t(r):
        return (r["temp"] is not None and r["dep"] is not None and not r["fails"] and not r["set_aside"]
                and r["age_h"] <= MAX_AGE_H)

    scales = track_scales(state, [r["id"] for r in rs])

    def e2(r):
        return EPS2 * scales.get(r["id"], 1.0) * (1.0 + KAPPA * max(0.0, r["age_h"]))

    for r in rs:
        r["e2"] = e2(r) if math.isfinite(r["age_h"]) else None

    # buddy check: leave one out, among the readings that pass the single-station checks
    cand = [r for r in rs if usable_t(r)]
    for r in cand:
        others = [o for o in cand if o is not r]
        if not others:
            continue
        w = oi_weights(others, r, [e2(o) for o in others])
        est = float(sum(wi * o["dep"] for wi, o in zip(w, others)))
        r["gap"] = r["dep"] - est
        if abs(r["gap"]) > max(BUDDY_X * sigma(state, r["id"]), BUDDY_MIN_C):
            r["fails"].append("buddy")
    used_t = [r for r in cand if "buddy" not in r["fails"]]

    # dew point: plain average of the readings that pass
    def usable_d(r):
        t = _t(r.get("t_dew") or r["t"])
        age = (t_now - t).total_seconds() / 3600.0 if t else float("inf")
        return (r.get("dew_point") is not None and age <= MAX_AGE_H and not r["set_aside"]
                and not ({"dew_range", "internal", "range"} & set(r["fails"])))
    dcand = [r for r in rs if usable_d(r)]
    used_d = []
    for r in dcand:
        others = [o["dew_point"] for o in dcand if o is not r]
        if others and abs(r["dew_point"] - sum(others) / len(others)) > DEW_BUDDY_C:
            r["fails"].append("dew_buddy")
            continue
        used_d.append(r)

    values = None
    if reason is None and not used_t:
        reason = "no nearby reading passed the checks"
    temp = None
    if reason is None:
        w = oi_weights(used_t, target, [e2(r) for r in used_t])
        temp = fg_now + float(sum(wi * r["dep"] for wi, r in zip(w, used_t)))
        for wi, r in zip(w, used_t):
            r["weight"] = float(wi)
        td = sum(r["dew_point"] for r in used_d) / len(used_d) if used_d else None
        if td is not None and td > temp:
            td = temp
        values = {"temp": round(temp, 1), "dew_point": None if td is None else round(td, 1),
                  "humidity": None if td is None else int(round(humidity(temp, td)))}

    for r in rs:
        r["used_temp"] = r in used_t and values is not None
        r["used_dew"] = r in used_d and values is not None

    stations = []
    for r in rs:
        status = ("used" if r["used_temp"] else "too old" if r["age_h"] > MAX_AGE_H
                  else "set aside" if r["set_aside"] else "failed" if r["fails"]
                  else "missing" if r["temp"] is None else "not used")
        stations.append({
            "id": r["id"], "name": r["name"], "network": r["network"], "role": r["role"],
            "distance_km": round(distance_km(place["lat"], place["lon"], r["lat"], r["lon"]), 1),
            "observed_at": r["t"], "age_min": None if not math.isfinite(r["age_h"]) else int(round(r["age_h"] * 60)),
            "temp": None if r["temp"] is None else round(r["temp"], 1),
            "dew_point": None if r.get("dew_point") is None else round(r["dew_point"], 1),
            "status": status, "checks_failed": list(r["fails"]),
            "weight": round(r["weight"], 3) if r.get("weight") is not None else None,
            "used_for_dew_point": r["used_dew"],
        })
    used = [s for s in stations if s["status"] == "used"]
    block = {
        "status": "blended" if values else "station_only",
        "reason": reason,
        "method": METHOD,
        "at": _iso(t_now),
        "first_guess": None if fg_now is None else round(fg_now, 1),
        "station_count": len(used),
        "oldest_at": min((s["observed_at"] for s in used), default=None),
        "newest_at": max((s["observed_at"] for s in used), default=None),
        "stations": stations,
        "credit": bcair.CREDIT["text"],
    }
    return {"values": values, "blend": block, "results": rs}


def apply(station_block: dict, out: dict) -> dict:
    """A copy of the station's now block with the blended values in place and
    `blend` added; `basis` and `values_from` mark the blended values. When the
    blend fell back, only `blend` is added (it says why)."""
    b = dict(station_block)
    b["blend"] = out["blend"]
    v = out["values"]
    if not v:
        return b
    b["station_values"] = {k: station_block.get(k) for k in ("temp", "dew_point", "humidity")}
    vf = dict(station_block.get("values_from") or {})
    basis = dict(station_block.get("basis") or {})
    for k, vk in (("temp", "temp"), ("dew_point", "dew_point"), ("humidity", "humidity")):
        b[k] = v[k]
        vf[vk] = "blend"
        if v[k] is None:
            basis.pop(k, None)
        else:
            basis[k] = "blended"
    if station_block.get("values_from") is not None:
        b["values_from"] = vf
    if station_block.get("basis") is not None:
        b["basis"] = basis
    return b


def run(place: dict, store: Path, station_block: dict | None, sources: dict, scores: dict, hscores: dict,
        now: int, issue: dt.date, save: bool = True) -> dict | None:
    """Blend for the place and save the check state (save=False reads it only:
    the fast alerts job runs beside the jobs that own it). None for a place
    without nearby stations or without a station block."""
    if not station_block or not (place.get("nearby_stations") or {}).get("stations"):
        return None
    state = load_state(store, place["id"])
    lines = bcair.recent(store, place["id"], now, hours=KEEP_READINGS_H)
    out = blend(place, station_block, lines, sources, scores, hscores, now, issue, state)
    if save:
        update_state(state, out["results"], dt.datetime.fromtimestamp(now, dt.timezone.utc))
        save_state(store, place["id"], state)
    return out


# --- the now log and the nightly hide-a-station score ------------------------------

def log_detail(out: dict | None) -> dict | None:
    """What the now log keeps of a blend, beyond the published block: per
    reading [id, observation time, temperature, first guess at its height and
    time, age in hours, error share, status], so the nightly can hide each
    station in turn and estimate it from the others exactly as the run did."""
    if not out:
        return None
    b = out["blend"]
    status = {s["id"]: s["status"] for s in b["stations"]}
    rows = []
    for r in out["results"]:
        rows.append([r["id"], r["t"], None if r["temp"] is None else round(r["temp"], 2),
                     None if r["fg"] is None else round(r["fg"], 2),
                     None if not math.isfinite(r["age_h"]) else round(r["age_h"], 3),
                     None if r.get("e2") is None else round(r["e2"], 4),
                     status.get(r["id"])])
    return {"fields": ["id", "observed_at", "temp", "first_guess", "age_h", "error_share", "status"],
            "readings": rows}


def hide_a_station(lines: list[dict], place: dict, since: str) -> dict | None:
    """Nightly: for every logged run since `since`, hide each station that was
    used and estimate it from the others (same first guess, ages and error
    shares as the run). Each station reading counts once (its newest run).
    Compares with "Forest Ave only" (the place's own station's reading as the
    estimate) on the same readings."""
    pts = {}
    own = place.get("obs_station") or {}
    if own.get("lat") is not None:
        pts[own["climate_id"]] = {"lat": own["lat"], "lon": own["lon"], "elevation_m": own.get("elevation_m") or 0}
    for st in (place.get("nearby_stations") or {}).get("stations", []):
        pts[st["id"]] = {"lat": st["lat"], "lon": st["lon"], "elevation_m": st.get("elevation_m") or 0}
    own_id = own.get("climate_id")
    rows = {}
    for ln in lines:
        if ln.get("issued_at", "") < since:
            continue
        d = ((ln.get("now") or {}).get("blend_detail") or {}).get("readings") or []
        used = [r for r in d if r[6] == "used" and r[0] in pts and None not in (r[2], r[3], r[5])]
        if len(used) < 2:
            continue
        own_r = next((r for r in used if r[0] == own_id), None)
        for r in used:
            others = [o for o in used if o is not r]
            w = oi_weights([pts[o[0]] for o in others], pts[r[0]], [o[5] for o in others])
            est = r[3] + float(sum(wi * (o[2] - o[3]) for wi, o in zip(w, others)))
            only = own_r[2] if own_r is not None and r is not own_r else None
            rows[(r[0], r[1])] = (r[0], est - r[2], None if only is None else only - r[2])
    if not rows:
        return None
    by: dict = {}
    for sid, e, o in rows.values():
        by.setdefault(sid, []).append((e, o))

    def stats(xs):
        e = [abs(a) for a, _ in xs]
        o = [abs(b) for _, b in xs if b is not None]
        eo = [abs(a) for a, b in xs if b is not None]
        return {"n": len(e), "miss": round(sum(e) / len(e), 2), "within_2c": round(sum(x <= 2 for x in e) / len(e), 3),
                "n_vs_station_only": len(o),
                "miss_same_readings": round(sum(eo) / len(eo), 2) if eo else None,
                "station_only_miss": round(sum(o) / len(o), 2) if o else None}
    allx = [x for v in by.values() for x in v]
    return {"since": since, "method": METHOD, "all": stats(allx),
            "stations": {sid: stats(v) for sid, v in sorted(by.items())},
            "note": "Each station hidden in turn and estimated from the others as the run did; "
                    "station_only = the place's own station's reading used as the estimate. "
                    "Not shown in the app."}
