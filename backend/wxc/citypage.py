"""Fog and mist from Environment Canada's own public forecast (to-do 35).

No Kitimat station measures fog or visibility, and model visibility and model
weather codes are not used for this (owner rule, 29 Nov 2026). Instead the
place file repeats what Environment and Climate Change Canada's public city
forecast says: each forecast period whose text names fog or mist, and any fog
advisory in the city page's alerts. Nothing is scored; no accuracy claim.

Source (checked 29 Nov 2026):
- Product: "Weather forecast data by city in XML format", MSC Datamart,
  https://eccc-msc.github.io/open-data/msc-data/citypage-weather/readme_citypageweather-datamart_en/
  Files: https://dd.weather.gc.ca/today/citypage_weather/{PROV}/{HH}/
  named {YYYYMMDD}T{HHmmss.sss}Z_MSC_CitypageWeather_{SiteCode}_{L}.xml, HH the
  UTC hour the file was sent. Updated hourly at a minimum, sooner for warnings
  and amendments. Site list:
  https://collaboration.cmc.ec.gc.ca/cmc/cmos/public_doc/msc-data/citypage-weather/site_list_en.geojson
  (Kitimat s0000756, BC, 54.05 N 128.65 W).
- Elements used: forecastGroup/dateTime[@name="forecastIssue"] (UTC and local
  with UTCOffset), forecastGroup/forecast/period (@textForecastName "Today",
  "Tonight", "Monday"...; text "Sunday", "Sunday night"...), its textSummary,
  and warnings/event (@type, @description, @expiryTime, @url, eventIssue).
  The city page's warnings are ECCC's public alerts for that city (a fog
  advisory reads "YELLOW ADVISORY - FOG", seen 29 Nov 2026 in Ontario).
- Licence: Environment and Climate Change Canada Data Servers End-use Licence,
  version 2.1.1, August 2026 (the file's <license> element points to
  https://dd.weather.gc.ca/doc/LICENCE_GENERAL.txt, which points to
  https://eccc-msc.github.io/open-data/licence/readme_en/). Use, including
  commercial use, with attribution ("Data Source: Environment and Climate
  Change Canada"). Weather alerts must be reproduced without altering their
  content or intent: alert descriptions are published exactly as sent, with
  ECCC's own link. Forecast sentences are published exactly as sent too.

Requests: one directory listing per run (the current UTC hour, then up to
LOOK_BACK_H hours back while none is found), and the XML (about 34 KB) only
when its name differs from the saved one. 0 Open-Meteo calls.

Saved: data/store/<place>/eccc_forecast.json (the newest file's name, when it
was fetched, issue time, periods and warnings as sent). publish.py builds the
"fog" block from it (fog_block). A saved forecast issued more than MAX_AGE_H
hours ago publishes nothing; no saved forecast publishes nothing.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from .obs import USER_AGENT
from .refresh import _write_json, iso, refusal_logger

BASE = "https://dd.weather.gc.ca/today/citypage_weather"
SOURCE_ID = "eccc_citypage"
SAVED = "eccc_forecast.json"
LOOK_BACK_H = 3   # the file is sent at least hourly; look back a little for a late one
MAX_AGE_H = 24    # forecasts are issued several times a day; older than this: show nothing
TRIES = 3
SOURCE = "Environment and Climate Change Canada"
CREDIT_TEXT = "Data Source: Environment and Climate Change Canada"
LICENCE_URL = "https://eccc-msc.github.io/open-data/licence/readme_en/"
NOTE = ("Repeated from Environment Canada's public forecast for the place, as issued. "
        "Not checked by Weather Consensus; no accuracy claim.")


# --- fetching ---------------------------------------------------------------

def get_bytes(url: str, tries: int = TRIES, log=print, sleep=time.sleep) -> bytes | None:
    """GET with retries. None for a 404 (an hour folder not made yet). log(kind,
    detail) for each failed try."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last = None
    for k in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            last = f"HTTP {e.code}"
            log("limit" if e.code in (429, 503) else "network", f"try {k + 1}/{tries}: {last}")
        except Exception as e:
            last = e
            log("network", f"try {k + 1}/{tries}: {e}")
        if k < tries - 1:
            sleep(5 * (k + 1))
    raise RuntimeError(f"no answer after {tries} tries: {last}")


def file_names(listing: str, site: str) -> list[str]:
    """English files for one site in a directory listing, oldest first."""
    pat = rf'href="(\d{{8}}T\d{{6}}(?:\.\d+)?Z_MSC_CitypageWeather_{re.escape(site)}_en\.xml)"'
    return sorted(set(re.findall(pat, listing)))


def newest_file(prov: str, site: str, now: int, get) -> str | None:
    """URL of the site's newest English file, looking back LOOK_BACK_H hours."""
    t = dt.datetime.fromtimestamp(now, dt.timezone.utc)
    for h in range(LOOK_BACK_H + 1):
        hh = (t - dt.timedelta(hours=h)).strftime("%H")
        folder = f"{BASE}/{prov}/{hh}/"
        page = get(folder)
        names = file_names(page.decode("utf-8", "replace"), site) if page else []
        # the folders are by hour of day only: keep files sent in the last day
        names = [n for n in names if _name_time(n) is not None
                 and 0 <= now - _name_time(n) <= (LOOK_BACK_H + 1) * 3600]
        if names:
            return folder + names[-1]
    return None


def _name_time(name: str) -> int | None:
    try:
        return int(dt.datetime.strptime(name[:15], "%Y%m%dT%H%M%S")
                   .replace(tzinfo=dt.timezone.utc).timestamp())
    except ValueError:
        return None


def fetch(place: dict, store: Path, now: int | None = None, get=None, echo=print) -> dict | None:
    """Save the place's newest city forecast if it changed. Returns
    {"file", "new", "issued_at"} or None when nothing could be read (logged;
    the saved forecast stays and ages out after MAX_AGE_H)."""
    cfg = place.get("eccc_city_forecast")
    if not cfg:
        return None
    now = int(time.time() if now is None else now)
    log = refusal_logger(store, place["id"], echo)
    if get is None:
        def get(url):
            return get_bytes(url, log=lambda kind, detail: log(SOURCE_ID, kind, detail))
    path = store / place["id"] / SAVED
    try:
        url = newest_file(cfg["province"], cfg["site"], now, get)
        if url is None:
            log(SOURCE_ID, "missing", f"no {cfg['site']} file in the last {LOOK_BACK_H + 1} hour folders")
            return None
        name = url.rsplit("/", 1)[1]
        saved = json.loads(path.read_text()) if path.exists() else {}
        if saved.get("file") == name:
            return {"file": name, "new": False, "issued_at": saved.get("issued_at")}
        body = get(url)
        if not body:
            log(SOURCE_ID, "missing", f"{name} listed but not served")
            return None
        rec = parse(body)
    except Exception as e:
        log(SOURCE_ID, "network", e)
        return None
    if rec.get("site") != cfg["site"]:
        log(SOURCE_ID, "format", f"file is for {rec.get('site')}, expected {cfg['site']}")
        return None
    _write_json(path, {"file": name, "fetched_at": iso(now), **rec})
    return {"file": name, "new": True, "issued_at": rec.get("issued_at")}


# --- parsing ----------------------------------------------------------------

def _stamp(ts: str | None) -> str | None:
    """'20261129120000' (UTC) -> '2026-11-29T12:00:00Z'."""
    try:
        t = dt.datetime.strptime((ts or "").strip()[:14], "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None
    return iso(int(t.timestamp()))


def _issue(parent, zone_utc: bool):
    for d in parent.findall("dateTime"):
        if d.get("name") in ("forecastIssue", "eventIssue") and (d.get("zone") == "UTC") == zone_utc:
            return d
    return None


def parse(xml: bytes) -> dict:
    """The parts of one city page file this module uses, as sent."""
    root = ET.fromstring(xml)
    name = root.find("location/name")
    fg = root.find("forecastGroup")
    if fg is None:
        raise ValueError("no forecastGroup")
    utc = _issue(fg, True)
    local = _issue(fg, False)
    issued = _stamp(utc.findtext("timeStamp")) if utc is not None else None
    if issued is None:
        raise ValueError("no forecast issue time")
    offset = float(local.get("UTCOffset")) if local is not None and local.get("UTCOffset") else None
    periods = []
    for f in fg.findall("forecast"):
        p = f.find("period")
        if p is None:
            continue
        periods.append({"name": p.get("textForecastName") or "", "label": (p.text or "").strip(),
                        "text": (f.findtext("textSummary") or "").strip()})
    warnings = []
    for e in root.findall("warnings/event"):
        i = _issue(e, True)
        warnings.append({"type": e.get("type"), "colour": e.get("alertColourLevel"),
                         "description": e.get("description"),
                         "issued_at": _stamp(i.findtext("timeStamp")) if i is not None else None,
                         "expires_at": _stamp(e.get("expiryTime")), "url": e.get("url")})
    return {"site": name.get("code") if name is not None else None,
            "name": (name.text or "").strip() if name is not None else None,
            "issued_at": issued, "utc_offset_h": offset, "periods": periods, "warnings": warnings}


# --- fog and mist in the forecast text ---------------------------------------

KINDS = (("freezing fog", r"freezing fog"), ("ice fog", r"ice fog"), ("fog patches", r"fog patch(?:es)?"),
         ("fog", r"fog(?:gy)?"), ("mist", r"mist"))
FOG_WORD = re.compile(r"\b(?:fog|foggy|mist)\b", re.I)
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

# Local hour (from the period's date at 00:00; night periods run 18 to 30) a
# time phrase points at. Longest phrases first.
ANCHORS = (
    (r"early (?:in the|this) morning", 7), (r"late (?:in the|this) morning", 11),
    (r"(?:in the|this) morning", 9), (r"near (?:noon|midday)", 12),
    (r"early (?:in the|this) afternoon", 13), (r"late (?:in the|this) afternoon", 17),
    (r"(?:in the|this) afternoon", 15),
    (r"early (?:in the|this) evening", 19), (r"late (?:in the|this) evening", 23),
    (r"(?:in the|this) evening", 21), (r"near midnight", 24), (r"after midnight", 25),
    (r"overnight", 27),
)
# The app's parts of the day (NextDayCard): local hours from the date's midnight.
PARTS = (("night", 0, 6), ("morning", 6, 12), ("afternoon", 12, 18), ("evening", 18, 24), ("night", 24, 30))


def kind_of(sentence: str) -> str | None:
    s = sentence.lower()
    for kind, pat in KINDS:
        if re.search(rf"\b{pat}\b", s):
            return kind
    return None


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=\.)\s+", text or "") if s.strip()]


def period_dates(periods: list[dict], issue_local: dt.date) -> list[tuple[dt.date, bool] | None]:
    """(date, is_night) for each period from its weekday label ("Monday",
    "Monday night"), in order and never going back. A night period may start
    the day before the issue date (a forecast issued just after midnight)."""
    out, floor = [], issue_local - dt.timedelta(days=1)
    for p in periods:
        words = (p.get("label") or "").lower().split()
        night = "night" in words or (p.get("name") or "").lower() in ("tonight", "this evening")
        wd = next((WEEKDAYS.index(w) for w in words if w in WEEKDAYS), None)
        if wd is None:
            out.append(None)
            continue
        d = floor if night else max(floor, issue_local)
        while d.weekday() != wd:
            d += dt.timedelta(days=1)
        if (d - issue_local).days > 7:
            out.append(None)
            continue
        out.append((d, night))
        floor = d
    return out


def span(sentence: str, night: bool, name: str = "") -> tuple[int, int]:
    """Local hours [start, end) from the period's date at 00:00 that a fog
    sentence covers: "dissipating X" from the period's start to X,
    "developing X" from X to its end, a time alone the part holding it, no
    time the whole period."""
    start, end = (18, 30) if night else (6, 18)
    if not night and name.lower() == "this afternoon":
        start = 12
    s = sentence.lower()
    ranges = []
    for clause in re.split(r"\bthen\b|,|;", s):
        hour = next((h for pat, h in ANCHORS if re.search(rf"\b{pat}\b", clause)), None)
        if hour is None:
            continue
        hour = min(max(hour, start), end)
        if "dissipat" in clause or "lifting" in clause or "clearing" in clause:
            ranges.append((start, hour))
        elif "develop" in clause or "forming" in clause:
            ranges.append((hour, end))
        else:
            ranges.append(next(((a, b) for _, a, b in PARTS if a <= hour < b), (start, end)))
    if not ranges:
        return start, end
    lo, hi = min(r[0] for r in ranges), max(r[1] for r in ranges)
    return (lo, hi) if hi > lo else (start, end)


def parts_of(day: dt.date, lo: int, hi: int, tz: dt.tzinfo, now: int) -> list[tuple[dict, dt.datetime, dt.datetime]]:
    """The app's day parts that [lo, hi) touches and that have not ended by
    now: ({"date", "part"}, local start, local end)."""
    midnight = dt.datetime.combine(day, dt.time(), tz)
    out = []
    for part, a, b in PARTS:
        t0, t1 = midnight + dt.timedelta(hours=a), midnight + dt.timedelta(hours=b)
        if a < hi and lo < b and t1.timestamp() > now:
            out.append(({"date": (day + dt.timedelta(days=a // 24)).isoformat(), "part": part}, t0, t1))
    return out


def fog_block(saved: dict | None, now: int) -> dict | None:
    """The published "fog" block, or None when there is no saved forecast or
    it was issued more than MAX_AGE_H hours ago. Parts of the day that have
    ended are left out, and mentions with none left; an empty list means the
    forecast names no fog or mist from now on."""
    if not saved or not saved.get("issued_at") or saved.get("utc_offset_h") is None:
        return None
    issued = dt.datetime.fromisoformat(saved["issued_at"].replace("Z", "+00:00"))
    if now - issued.timestamp() > MAX_AGE_H * 3600 or issued.timestamp() - now > 3600:
        return None
    tz = dt.timezone(dt.timedelta(hours=saved["utc_offset_h"]))
    periods = saved.get("periods") or []
    mentions = []
    for p, when in zip(periods, period_dates(periods, issued.astimezone(tz).date())):
        if when is None:
            continue
        day, night = when
        for s in sentences(p.get("text", "")):
            if not FOG_WORD.search(s):
                continue
            lo, hi = span(s, night, p.get("name", ""))
            parts = parts_of(day, lo, hi, tz, now)
            if not parts:  # its time has passed
                continue
            mentions.append({"date": day.isoformat(), "period": "night" if night else "day",
                             "period_name": p.get("name") or p.get("label"), "kind": kind_of(s),
                             "text": s, "parts": [x for x, _, _ in parts],
                             "from": iso(int(parts[0][1].timestamp())),
                             "to": iso(int(parts[-1][2].timestamp()))})
    alerts = []
    for w in saved.get("warnings") or []:
        desc = w.get("description") or ""
        if not re.search(r"\bFOG\b", desc, re.I) or (w.get("type") or "").lower() == "ended":
            continue
        exp = w.get("expires_at")
        if exp and dt.datetime.fromisoformat(exp.replace("Z", "+00:00")).timestamp() <= now:
            continue
        alerts.append({"type": w.get("type"), "colour": w.get("colour"), "description": desc,
                       "issued_at": w.get("issued_at"), "expires_at": exp, "url": w.get("url")})
    return {"source": SOURCE, "credit": CREDIT_TEXT, "licence_url": LICENCE_URL,
            "product": "public city forecast", "site": saved.get("site"), "site_name": saved.get("name"),
            "issued_at": saved["issued_at"], "fetched_at": saved.get("fetched_at"),
            "verified": False, "note": NOTE, "mentions": mentions, "alerts": alerts}


def load_fog(store: Path, place: dict, now: int) -> dict | None:
    """fog_block from the saved file, None if the place has no city forecast,
    the file is missing or unreadable."""
    if not place.get("eccc_city_forecast"):
        return None
    path = store / place["id"] / SAVED
    try:
        return fog_block(json.loads(path.read_text()), now) if path.exists() else None
    except Exception:
        return None
