"""ECCC alerts from MSC GeoMet `weather-alerts`, in shadow beside the city page route (to-do #54).

Why: citypage.py finds the newest city page file by reading Datamart folder
listings, which MSC's usage policy rules out (docs/research/ECCC_CITYPAGE_DISCOVERY.md).
MSC GeoMet OGC API `weather-alerts` is a targeted feature query with one
polygon per alert area (docs/research/FAST_ALERTS.md). Nothing here is
published: the alerts block users see still comes from citypage.py. This
module runs after the city pages in obs.py and records where the two routes
differ (record, data/store/<place>/alerts_shadow.jsonl). The switch rule is in
docs/research/ECCC_CITYPAGE_DISCOVERY.md, "Switch plan, 19 Dec 2026".

Requests: one a run for every place with `eccc_city_forecast`
(query_url: a bbox around them, padded PAD_DEG), with the obs.py User-Agent,
retries inside a total budget of BUDGET_S seconds, failed tries in
data/store/refusals.jsonl. 0 Open-Meteo calls.

Safety (a missed warning is the worst result; a false all-clear is the same):
- An answer without `numberMatched`, or with more matched than returned, is a
  failed check (never a partial all-clear); so is any request failure.
- An alert with an unreadable field is kept and flagged (malformed_event). An
  alert whose geometry cannot be read cannot be placed: it is kept in
  `unplaced` and makes the check unverified for every place in its province
  (or every place, when the province cannot be read).
- An ended or cancelled status goes to `ended`; any other status, including
  an unknown or missing one, counts as in effect.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import citypage
from .obs import USER_AGENT
from .refresh import _write_json, iso, refusal_logger

URL = "https://api.weather.gc.ca/collections/weather-alerts/items"
SOURCE_ID = "geomet_alerts"
PAD_DEG = 0.5
LIMIT = 500
BUDGET_S = 40          # total time for the request, retries and waits included
TRY_TIMEOUT_S = 20     # one try never waits longer than this (or what is left of the budget)
RUN_PLACE = "all"      # refusal log "place" for the one request shared by every place
PRODUCT = "GeoMet weather-alerts (shadow)"
SHADOW = "alerts_shadow.jsonl"
LATEST = "geomet_alerts.json"
SAME_RUN_S = 900       # max gap between citypage check and GeoMet run to enrich published events
ENRICH_FIELDS = ("text", "impact", "confidence", "area")
SHADOW_MAX_LINES = 2000
ENDED_STATUS = {"ended", "cancelled", "canceled"}
TEXT_FIELDS = ("alert_code", "alert_type", "alert_name_en", "alert_short_name_en", "alert_text_en",
               "risk_colour_en", "confidence_en", "impact_en", "feature_name_en", "province",
               "status_en")
TIME_FIELDS = ("publication_datetime", "expiration_datetime", "validity_datetime", "event_end_datetime")
PROVINCES = {"AB": "alberta", "BC": "british columbia", "MB": "manitoba", "NB": "new brunswick",
             "NL": "newfoundland and labrador", "NS": "nova scotia", "NT": "northwest territories",
             "NU": "nunavut", "ON": "ontario", "PE": "prince edward island", "QC": "quebec",
             "SK": "saskatchewan", "YT": "yukon"}


# --- the request ---------------------------------------------------------------

def bbox_for(places: list[dict]) -> tuple[float, float, float, float] | None:
    """(min lon, min lat, max lon, max lat) around every place with a city
    page, padded PAD_DEG; None when there is none."""
    pts = [(float(p["lon"]), float(p["lat"])) for p in places if p.get("eccc_city_forecast")]
    if not pts:
        return None
    lons, lats = [x for x, _ in pts], [y for _, y in pts]
    return (max(-180.0, min(lons) - PAD_DEG), max(-90.0, min(lats) - PAD_DEG),
            min(180.0, max(lons) + PAD_DEG), min(90.0, max(lats) + PAD_DEG))


def query_url(bbox) -> str:
    return f"{URL}?f=json&limit={LIMIT}&bbox=" + ",".join(f"{v:.4f}" for v in bbox)


def _within(fn, timeout: float):
    """fn() in a helper thread, given up after `timeout` seconds, so a slow
    answer can never hold the run past the budget."""
    box: dict = {}

    def run():
        try:
            box["value"] = fn()
        except BaseException as e:  # passed back to the caller
            box["error"] = e

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        raise TimeoutError(f"no answer in {timeout:.0f} s")
    if "error" in box:
        raise box["error"]
    return box["value"]


def get_json(url: str, deadline: float, log=print, sleep=time.sleep, clock=time.monotonic,
             opener=urllib.request.urlopen) -> dict:
    """GET like obs.get_json (same User-Agent, no cache-busting headers,
    retries with a growing wait, log(kind, detail) for each failed try), but
    every try and wait fits inside `deadline` (a clock() value)."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    last, k = None, 0
    while True:
        left = deadline - clock()
        if left <= 0:
            break
        k += 1
        try:
            def once():
                with opener(req, timeout=min(TRY_TIMEOUT_S, left)) as r:
                    return json.load(r)
            return _within(once, min(TRY_TIMEOUT_S, left))
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            log("limit" if e.code in (429, 503) else "network", f"try {k}: {last}")
        except Exception as e:  # reset, timeout, unreadable answer
            last = e
            log("network", f"try {k}: {e}")
        wait = 5 * k
        if clock() + wait >= deadline:
            break
        sleep(wait)
    raise RuntimeError(f"no answer within the {BUDGET_S} s budget after {k} tries: {last}")


def answer_problem(payload) -> str | None:
    """Why an answer cannot be a complete check, or None: it must be an object
    with a features list and a `numberMatched` count no larger than the
    features returned (more matched than returned: a partial answer)."""
    if not isinstance(payload, dict) or not isinstance(payload.get("features"), list):
        return "bad_answer"
    matched = payload.get("numberMatched")
    if isinstance(matched, bool) or not isinstance(matched, int):
        return "partial_answer"
    if matched > len(payload["features"]):
        return "partial_answer"
    return None


def check(places: list[dict], store: Path, get=None, echo=print, clock=time.time) -> dict:
    """The one request for every place. Returns {"ok", "checked_at", "now",
    "features", "problem", "url"}; `checked_at` is set only after a complete
    answer (our successful request time), `problem` says why not."""
    bbox = bbox_for(places)
    if bbox is None:
        return {"ok": False, "checked_at": None, "now": int(clock()), "features": [],
                "problem": "no_places", "url": None}
    url = query_url(bbox)
    log = refusal_logger(store, RUN_PLACE, echo)
    if get is None:
        deadline = time.monotonic() + BUDGET_S

        def get(u):
            return get_json(u, deadline, log=lambda kind, detail: log(SOURCE_ID, kind, detail))
    try:
        payload = get(url)
    except Exception as e:
        log(SOURCE_ID, "network", e)
        return {"ok": False, "checked_at": None, "now": int(clock()), "features": [],
                "problem": "request_failed", "url": url}
    now = int(clock())
    problem = answer_problem(payload)
    if problem:
        n = len(payload["features"]) if isinstance(payload, dict) and isinstance(payload.get("features"), list) else None
        log(SOURCE_ID, "format", f"{problem}: numberMatched "
            f"{payload.get('numberMatched') if isinstance(payload, dict) else None}, returned {n}")
        return {"ok": False, "checked_at": None, "now": now, "features": [], "problem": problem, "url": url}
    return {"ok": True, "checked_at": iso(now), "now": now, "features": payload["features"],
            "problem": None, "url": url}


# --- geometry ------------------------------------------------------------------

def _ring(r) -> list[tuple[float, float]]:
    if not isinstance(r, list) or len(r) < 3:
        raise ValueError("ring with fewer than 3 points")
    out = []
    for p in r:
        if not isinstance(p, (list, tuple)) or len(p) < 2:
            raise ValueError("unreadable position")
        x, y = p[0], p[1]
        for v in (x, y):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ValueError("unreadable coordinate")
        out.append((float(x), float(y)))
    return out


def polygons(geom) -> list[list[list[tuple[float, float]]]]:
    """Polygon or MultiPolygon as a list of polygons, each [outer, holes...]
    of (lon, lat). ValueError for anything else or anything unreadable."""
    if not isinstance(geom, dict):
        raise ValueError("no geometry")
    kind, coords = geom.get("type"), geom.get("coordinates")
    if kind == "Polygon":
        polys = [coords]
    elif kind == "MultiPolygon" and isinstance(coords, list):
        polys = coords
    else:
        raise ValueError(f"geometry type {kind!r}")
    out = []
    for poly in polys:
        if not isinstance(poly, list) or not poly:
            raise ValueError("empty polygon")
        out.append([_ring(r) for r in poly])
    if not out:
        raise ValueError("no polygons")
    return out


EDGE = "edge"


def _on_segment(x, y, x1, y1, x2, y2, tol=1e-9) -> bool:
    dx, dy = x2 - x1, y2 - y1
    cross = dx * (y - y1) - dy * (x - x1)
    if cross * cross > tol * tol * (dx * dx + dy * dy) and (dx or dy):
        return False
    if not (dx or dy):  # a repeated point
        return abs(x - x1) <= tol and abs(y - y1) <= tol
    return min(x1, x2) - tol <= x <= max(x1, x2) + tol and min(y1, y2) - tol <= y <= max(y1, y2) + tol


def _in_ring(ring, x, y):
    """True inside, False outside, EDGE on the boundary (even-odd rule; the
    ring is closed whether or not the last point repeats the first)."""
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if _on_segment(x, y, xj, yj, xi, yi):
            return EDGE
        if (yi > y) != (yj > y) and x < xj + (y - yj) * (xi - xj) / (yi - yj):
            inside = not inside
        j = i
    return inside


def contains(poly, lon: float, lat: float) -> bool:
    """A point in one polygon: inside the outer ring and not inside a hole; a
    point on any edge (outer or hole) counts as inside."""
    outer = _in_ring(poly[0], lon, lat)
    if outer == EDGE:
        return True
    if not outer:
        return False
    for hole in poly[1:]:
        h = _in_ring(hole, lon, lat)
        if h == EDGE:
            return True
        if h:
            return False
    return True


# --- events and the per-place block --------------------------------------------

def _time(value) -> int | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        t = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return int(t.timestamp()) if t.tzinfo is not None else None


def event(props: dict) -> dict:
    """One alert as an event in citypage.alerts_block's shape, plus its text
    and GeoMet's own fields. Assumes no field is present. A field present but
    unreadable, or a missing type or name, is listed in `unreadable`."""
    bad = []
    vals = {}
    for k in TEXT_FIELDS:
        v = props.get(k)
        if v is not None and not isinstance(v, str):
            bad.append(k)
            v = None
        vals[k] = v
    times = {}
    for k in TIME_FIELDS:
        v = props.get(k)
        t = _time(v)
        if v not in (None, "") and t is None:
            bad.append(k)
        times[k] = iso(t) if t is not None else None
    for k in ("alert_type", "alert_name_en"):
        if not (vals[k] or "").strip() and k not in bad:
            bad.append(k)
    out = {"type": vals["alert_type"], "priority": props.get("priority") if isinstance(props.get("priority"), str) else None,
           "colour": vals["risk_colour_en"], "description": vals["alert_name_en"],
           "issued_at": times["publication_datetime"], "expires_at": times["expiration_datetime"],
           "url": props.get("url") if isinstance(props.get("url"), str) else None,
           "text": vals["alert_text_en"], "code": vals["alert_code"], "short_name": vals["alert_short_name_en"],
           "status": vals["status_en"], "valid_at": times["validity_datetime"],
           "event_end_at": times["event_end_datetime"], "confidence": vals["confidence_en"],
           "impact": vals["impact_en"], "area": vals["feature_name_en"], "province": vals["province"],
           "feature_id": props.get("feature_id") if isinstance(props.get("feature_id"), (str, int)) else None}
    if bad:
        out["unreadable"] = bad
    return out


def is_ended(item: dict) -> bool:
    return (item.get("status") or "").strip().lower() in ENDED_STATUS


def same_province(props: dict, place: dict) -> bool:
    """Could this alert be in the place's province? Yes unless its province
    is readable and names a different one (by code or English name)."""
    p = props.get("province") if isinstance(props, dict) else None
    if not isinstance(p, str) or not p.strip():
        return True
    code = ((place.get("eccc_city_forecast") or {}).get("province") or "").upper()
    if not code:
        return True
    return p.strip().lower() in (code.lower(), PROVINCES.get(code, code.lower()))


def _dedupe_key(item: dict) -> tuple:
    return tuple((item.get(k) or "").strip().lower() if isinstance(item.get(k), str) else item.get(k)
                 for k in ("code", "type", "description", "colour", "status", "issued_at", "expires_at"))


def block(place: dict, result: dict, now: int | None = None) -> dict:
    """The shadow alerts block for one place, in citypage.alerts_block's shape
    with the same stale and verified rules. Never published."""
    now = int(result.get("now") if now is None else now)
    lon, lat = float(place["lon"]), float(place["lat"])
    events, ended, unplaced, seen = [], [], [], set()
    malformed, bad_geometry = 0, False
    for f in result.get("features") or []:
        feat = f if isinstance(f, dict) else {}
        props = feat.get("properties") if isinstance(feat.get("properties"), dict) else {}
        try:
            polys = polygons(feat.get("geometry"))
        except ValueError as e:
            if same_province(props, place):
                bad_geometry = True
                unplaced.append({**event(props), "geometry_problem": str(e)})
            continue
        if not any(contains(p, lon, lat) for p in polys):
            continue
        item = event(props)
        if item.get("unreadable"):
            malformed += 1
        exp = citypage._unix(item["expires_at"])
        if exp is not None and exp <= now:
            continue
        key = _dedupe_key(item)
        if key in seen:  # the same alert for a neighbouring area
            continue
        seen.add(key)
        (ended if is_ended(item) else events).append(item)
    if not result.get("ok"):
        problem = result.get("problem") or "request_failed"
    elif bad_geometry:
        problem = "unreadable_geometry"
    elif malformed:
        problem = "malformed_event"
    else:
        problem = None
    checked_at = result.get("checked_at") if result.get("ok") else None
    t = citypage._unix(checked_at)
    stale = (t is None or now - t > citypage.ALERTS_STALE_AFTER_MIN * 60
             or t - now > citypage.FUTURE_SKEW_S or problem is not None)
    return {"source": citypage.SOURCE, "credit": citypage.CREDIT_TEXT, "licence_url": citypage.LICENCE_URL,
            "product": PRODUCT, "page_url": citypage.PAGE_URL.format(lat=lat, lon=lon),
            "checked_at": checked_at, "stale_after_minutes": citypage.ALERTS_STALE_AFTER_MIN,
            "stale": stale, "check_verified": problem is None, "check_problem": problem,
            "events": events, "ended": ended, "unplaced": unplaced}


# --- the shadow comparison -----------------------------------------------------

_LETTER = re.compile(r"^[a-z] - ")   # "A - ", "B - ": the city page lists two alerts of the same name
_DESC = re.compile(r"^\s*(?:red|orange|yellow)?\s*(warning|watch|advisory|statement)\s*-\s*(.+?)\s*$", re.I)


def name_key(description) -> str:
    """One English alert name for both routes: the city page's "YELLOW
    WARNING - SNOWFALL" and GeoMet's "snowfall warning" both give
    "snowfall warning". Anything else: the text lowercased, spaces folded."""
    text = _LETTER.sub("", " ".join(str(description or "").split()).lower())
    m = _DESC.match(text)
    return f"{m.group(2)} {m.group(1)}" if m else text


def triples(events) -> list[list[str]]:
    """The sorted set of (type, English alert name, colour) for a list of events."""
    out = set()
    for e in events or []:
        if isinstance(e, dict):
            out.add(((e.get("type") or "").strip().lower() if isinstance(e.get("type"), str) else "",
                     name_key(e.get("description")),
                     (e.get("colour") or "").strip().lower() if isinstance(e.get("colour"), str) else ""))
    return [list(x) for x in sorted(out)]


def read_lines(path: Path) -> list[dict]:
    out = []
    try:
        text = path.read_text() if path.exists() else ""
    except Exception:
        return out
    for x in text.splitlines():
        try:
            rec = json.loads(x)
        except ValueError:
            continue
        if isinstance(rec, dict):
            out.append(rec)
    return out


def write_lines(path: Path, lines: list[dict]) -> None:
    """Atomic like refresh._write_json; keeps the newest SHADOW_MAX_LINES."""
    lines = lines[-SHADOW_MAX_LINES:]
    text = "".join(json.dumps(x, separators=(",", ":"), allow_nan=False, ensure_ascii=False) + "\n"
                   for x in lines)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def record(store: Path, place: dict, old: dict | None, new: dict, now: int) -> dict | None:
    """Append one line to the place's shadow file when the two routes' sets
    differ, when the new set changed since the last line, or for the first
    line of the UTC day (heartbeat). Returns the line written, or None."""
    path = store / place["id"] / SHADOW
    lines = read_lines(path)
    last = lines[-1] if lines else None
    old_set, new_set = triples((old or {}).get("events")), triples(new.get("events"))
    reasons = []
    if old_set != new_set:
        reasons.append("differ")
    if last is not None and last.get("new") != new_set:
        reasons.append("changed")
    if last is None or str(last.get("time", ""))[:10] != iso(now)[:10]:
        reasons.append("heartbeat")
    if not reasons:
        return None
    line = {"time": iso(now), "reasons": reasons, "old": old_set, "new": new_set,
            "old_checked_at": (old or {}).get("checked_at"), "old_verified": bool((old or {}).get("check_verified")),
            "old_problem": (old or {}).get("check_problem") if old else "no_block",
            "new_checked_at": new.get("checked_at"), "new_verified": bool(new.get("check_verified")),
            "new_problem": new.get("check_problem")}
    write_lines(path, lines + [line])
    return line


def merge_shadow(a: str, b: str) -> str:
    """Both sides of a data branch conflict on one shadow file: every line
    from either side once, in time order, capped (save_data.sh)."""
    seen, recs = set(), []
    for text in (a or "", b or ""):
        for x in text.splitlines():
            if not x.strip() or x in seen:
                continue
            seen.add(x)
            try:
                rec = json.loads(x)
            except ValueError:
                continue
            if isinstance(rec, dict):
                recs.append((str(rec.get("time", "")), len(recs), x))
    recs.sort()
    return "".join(x + "\n" for _, _, x in recs[-SHADOW_MAX_LINES:])


def load_latest(store: Path, place: dict) -> dict | None:
    """Read the place's latest saved GeoMet alerts block, or None."""
    path = store / place["id"] / LATEST
    try:
        rec = json.loads(path.read_text()) if path.exists() else None
        return rec if isinstance(rec, dict) else None
    except Exception:
        return None


def prefer_latest(a: dict | None, b: dict | None) -> dict | None:
    """Pick the newer saved geomet_alerts.json record (conflict resolution on data branch)."""
    if not isinstance(a, dict) and not isinstance(b, dict):
        return None
    if not isinstance(a, dict):
        return b
    if not isinstance(b, dict):
        return a

    def rank(rec: dict) -> tuple:
        t = citypage._unix(rec.get("checked_at")) or -1.0
        return (t, 1 if rec.get("check_verified") else 0)

    return b if rank(b) > rank(a) else a


def _event_span(item: dict) -> tuple[float | None, float | None]:
    start = citypage._unix(item.get("issued_at"))
    if start is None:
        start = citypage._unix(item.get("valid_at"))
    end = citypage._unix(item.get("expires_at"))
    if end is None:
        end = citypage._unix(item.get("event_end_at"))
    return start, end


def _times_overlap(a: dict, b: dict) -> bool:
    a0, a1 = _event_span(a)
    b0, b1 = _event_span(b)
    if a0 is not None and a1 is not None and a1 < a0:
        return False
    if b0 is not None and b1 is not None and b1 < b0:
        return False
    return (a1 is None or b0 is None or a1 > b0) and (b1 is None or a0 is None or b1 > a0)


def _same_event(pub_ev: dict, geo_ev: dict) -> bool:
    t1 = (pub_ev.get("type") or "").strip().lower() if isinstance(pub_ev.get("type"), str) else ""
    t2 = (geo_ev.get("type") or "").strip().lower() if isinstance(geo_ev.get("type"), str) else ""
    if not t1 or t1 != t2:
        return False
    k1 = name_key(pub_ev.get("description"))
    k2 = name_key(geo_ev.get("description"))
    if not k1 or k1 != k2:
        return False
    return _times_overlap(pub_ev, geo_ev)


def _same_issue(pub_ev: dict, geo_ev: dict) -> bool:
    """Same colour and issue time (where both give them). The routes update
    minutes apart, so the matching GeoMet event can still be the bulletin
    before an upgrade or a reissue."""
    c1, c2 = ((e.get("colour") or "").strip().lower() if isinstance(e.get("colour"), str) else ""
              for e in (pub_ev, geo_ev))
    t1, t2 = (citypage._unix(e.get("issued_at")) for e in (pub_ev, geo_ev))
    return not (c1 and c2 and c1 != c2) and not (t1 is not None and t2 is not None and t1 != t2)


def ahead_of_city_page(alerts: dict | None, geomet: dict | None) -> bool:
    """GeoMet lists an alert issued after the saved city file was sent: that
    file cannot hold it yet."""
    sent = citypage._unix((alerts or {}).get("file_sent_at"))
    issued = [citypage._unix(e.get("issued_at")) for e in (geomet or {}).get("events") or [] if isinstance(e, dict)]
    return sent is not None and any(t is not None and t > sent for t in issued)


def enrich_alerts(alerts: dict | None, geomet: dict | None, now: int) -> dict | None:
    """Add optional full text fields ("text", "impact", "confidence", "area")
    from a matching GeoMet event in the same run to each published city-page
    event. Only adds fields when exactly one GeoMet event matches (same type,
    same name_key(description), overlapping times) and it is the same issue
    (_same_issue: never an older bulletin's text). Never adds, removes or
    reorders events and never changes safety or credit fields."""
    if not isinstance(alerts, dict) or not isinstance(geomet, dict):
        return alerts
    gt = citypage._unix(geomet.get("checked_at"))
    if gt is None:
        return alerts
    if now - gt > citypage.ALERTS_STALE_AFTER_MIN * 60 or gt - now > citypage.FUTURE_SKEW_S:
        return alerts
    ct = citypage._unix(alerts.get("checked_at"))
    if ct is not None and abs(gt - ct) > SAME_RUN_S:
        return alerts
    geo_events = [g for g in (geomet.get("events") or []) if isinstance(g, dict)]
    pub_events = alerts.get("events")
    if not geo_events or not isinstance(pub_events, list) or not pub_events:
        return alerts
    out_events = []
    for ev in pub_events:
        if not isinstance(ev, dict):
            out_events.append(ev)
            continue
        matches = [g for g in geo_events if _same_event(ev, g)]
        if len(matches) == 1 and _same_issue(ev, matches[0]):
            g = matches[0]
            extra = {}
            for field in ENRICH_FIELDS:
                val = g.get(field)
                if isinstance(val, str):
                    cleaned = val.rstrip()
                    if cleaned:
                        extra[field] = cleaned
            out_events.append({**ev, **extra})
        else:
            out_events.append(dict(ev))
    return {**alerts, "events": out_events}


def enrich(alerts: dict | None, store: Path, place: dict, now: int) -> dict | None:
    """Enrich a citypage alerts block from the place's latest saved GeoMet run."""
    return enrich_alerts(alerts, load_latest(store, place), now)


def shadow_run(places: list[dict], store: Path, get=None, echo=print, clock=time.time) -> dict:
    """The run's shadow step (obs.py): one request, a block per place, one
    shadow line per place when needed. One place failing never stops the
    others. Returns {"ok", "problem", "places", "lines", "failed"}."""
    ours = [p for p in places if p.get("eccc_city_forecast")]
    result = check(ours, store, get=get, echo=echo, clock=clock)
    written, failed = 0, []
    for place in ours:
        try:
            new = block(place, result)
            _write_json(store / place["id"] / LATEST, new)
            try:
                old = citypage.load_alerts(store, place, result["now"])
            except Exception:
                old = None
            if record(store, place, old, new, result["now"]) is not None:
                written += 1
        except Exception as e:
            failed.append(f"{place.get('id')}: {e}")
    return {"ok": result["ok"], "problem": result["problem"], "places": len(ours),
            "lines": written, "failed": failed}
