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
LOOK_BACK_H hours back while a site's file is not found), shared by every
place and site in the run (RunCache: all BC sites are in the same folder), and
each site's XML (about 34 KB) only when its name differs from the saved one.
Refused requests are retried with backoff (BACKOFF_S), longer when ECCC sends
Retry-After (capped at RETRY_AFTER_MAX_S); ECCC answered HTTP 429 once during
local CI on 30 Nov 2026. 0 Open-Meteo calls.
MSC asks clients to use its AMQP notices rather than directory listings to
find new files (https://eccc-msc.github.io/open-data/msc-datamart/readme_en/,
checked 30 Nov 2026); a listing a run is the lightest polling a short GitHub
Actions job can do. Usage threshold: 86,400 requests a day (same page).

Saved, per place:
- data/store/<place>/eccc_forecast.json (the newest file's name, when it was
  fetched, issue time, each period's name and text, and warnings as sent; the
  structured values are kept in the forecast log only). publish.py builds
  the "fog" block (fog_block) and the "alerts" block (alerts_block) from it.
  A saved forecast issued more than MAX_AGE_H hours ago publishes no fog
  block; no saved forecast publishes nothing about fog.
- data/store/<place>/eccc_checked.json: the check receipt: when the city page
  was last checked successfully (the newest file found and read, or found
  unchanged), with the site, the file and a SHA-256 of the saved warnings
  (binding), for the alerts block's freshness. Written after the saved file;
  a receipt that does not match it vouches for nothing (to-do #56).
Safety (to-do #56, 1 Dec 2026): city files are accepted only forward in time
per site (site_newest), parsed and validated before the saved copy is
replaced (problems), and alert events that cannot be fully read are kept as
sent but counted (warnings_malformed), so the check is not called complete.
Per city page site (owner decision 30 Nov 2026; shadow only, never published):
- data/store/eccc_forecast_log/<site>/<YYYY-MM>.jsonl: every new forecast
  issue, append-only (log_forecast). Scored nightly against the station by
  backend/wxc/eccc_shadow.py with zero weight.
"""
from __future__ import annotations

import datetime as dt
import hashlib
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
DATED = "https://dd.weather.gc.ca/{date}/WXO-DD/citypage_weather"  # one UTC day's folder, as in eccc_backfill.py
SOURCE_ID = "eccc_citypage"
SAVED = "eccc_forecast.json"
LOOK_BACK_H = 3   # the file is sent at least hourly; look back a little for a late one
MAX_AGE_H = 24    # forecasts are issued several times a day; older than this: show nothing
TRIES = 3
BACKOFF_S = (10, 30)     # wait before try 2 and try 3
RETRY_AFTER_MAX_S = 60   # never wait longer than this for one Retry-After
CHECKED = "eccc_checked.json"
SAVED_FORMAT = 2   # 2: validated before saving, malformed alert events counted, receipt bound (to-do #56)
LOG_DIR = "eccc_forecast_log"
LOG_FORMAT = 1
ALERTS_STALE_AFTER_MIN = 90  # see docs/JSON_SCHEMA.md, "alerts": one missed check plus margin
ALERTS_FILE_MAX_AGE_MIN = 120  # ECCC sends a city page at least hourly; older counts as stale
FUTURE_SKEW_S = 300  # small clock-skew and retry slack for file names and check times
PAGE_URL = "https://weather.gc.ca/en/location/index.html?coords={lat:.3f},{lon:.3f}"
SOURCE = "Environment and Climate Change Canada"
CREDIT_TEXT = "Data Source: Environment and Climate Change Canada"
LICENCE_URL = "https://eccc-msc.github.io/open-data/licence/readme_en/"
NOTE = ("Repeated from Environment Canada's public forecast for the place, as issued. "
        "Not checked by Cedar Sky; no accuracy claim.")


# --- fetching ---------------------------------------------------------------

def _retry_after(value) -> float | None:
    """Seconds from a Retry-After header (seconds or an HTTP date), None if absent or unreadable."""
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        from email.utils import parsedate_to_datetime
        return max(0.0, parsedate_to_datetime(value).timestamp() - time.time())
    except Exception:
        return None


def get_bytes(url: str, tries: int = TRIES, log=print, sleep=time.sleep,
              opener=urllib.request.urlopen) -> bytes | None:
    """GET with retries and backoff (BACKOFF_S; for HTTP 429 or 503 at least
    ECCC's Retry-After, capped at RETRY_AFTER_MAX_S). None for a 404 (an hour
    folder not made yet). log(kind, detail) for each failed try."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last = None
    for k in range(tries):
        wait = BACKOFF_S[min(k, len(BACKOFF_S) - 1)]
        try:
            with opener(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            last = f"HTTP {e.code}"
            if e.code in (429, 503):
                ra = _retry_after(e.headers.get("Retry-After") if e.headers else None)
                if ra is not None:
                    wait = min(max(wait, ra), RETRY_AFTER_MAX_S)
            log("limit" if e.code in (429, 503) else "network", f"try {k + 1}/{tries}: {last}")
        except Exception as e:
            last = e
            log("network", f"try {k + 1}/{tries}: {e}")
        if k < tries - 1:
            sleep(wait)
    raise RuntimeError(f"no answer after {tries} tries: {last}")


class RunCache:
    """Answers shared by every place in one run: a folder listing or a file is
    asked for once (Kitimat and MK Bay Marina share a city page; every BC site
    is in the same hour folder). Failures are remembered too, so a refused
    listing is not asked for again by the next place."""

    def __init__(self):
        self.answers: dict[str, bytes | None | Exception] = {}
        self.requests = 0

    def wrap(self, get):
        def cached(url):
            if url not in self.answers:
                self.requests += 1
                try:
                    self.answers[url] = get(url)
                except Exception as e:
                    self.answers[url] = e
            a = self.answers[url]
            if isinstance(a, Exception):
                raise a
            return a
        return cached


def file_names(listing: str, site: str) -> list[str]:
    """English files for one site in a directory listing, oldest first."""
    pat = rf'href="(\d{{8}}T\d{{6}}(?:\.\d+)?Z_MSC_CitypageWeather_{re.escape(site)}_en\.xml)"'
    return sorted(set(re.findall(pat, listing)))


def newest_file(prov: str, site: str, now: int, get) -> str | None:
    """URL of the site's newest English file, looking back LOOK_BACK_H hours.
    /today/ is the current UTC day only: an hour before midnight UTC is read
    from that day's dated folder."""
    t = dt.datetime.fromtimestamp(now, dt.timezone.utc)
    for h in range(LOOK_BACK_H + 1):
        hour = t - dt.timedelta(hours=h)
        base = BASE if hour.date() == t.date() else DATED.format(date=hour.strftime("%Y%m%d"))
        folder = f"{base}/{prov}/{hour:%H}/"
        page = get(folder)
        names = file_names(page.decode("utf-8", "replace"), site) if page else []
        # the folders are by hour of day only: keep files sent recently (allowing small future skew)
        names = [n for n in names if _name_time(n) is not None
                 and -FUTURE_SKEW_S <= now - _name_time(n) <= (LOOK_BACK_H + 1) * 3600]
        if names:
            return folder + names[-1]
    return None


def _name_time(name: str) -> int | None:
    try:
        return int(dt.datetime.strptime(name[:15], "%Y%m%dT%H%M%S")
                   .replace(tzinfo=dt.timezone.utc).timestamp())
    except (ValueError, TypeError):
        return None


def _file_key(name: str | None) -> tuple:
    """Sort key for one site's file names: send time, then the full name
    (the milliseconds). None sorts first."""
    if not name:
        return (-1, "")
    t = _name_time(name)
    return (t if t is not None else -1, name)


def _read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text()) if path.exists() else None
    except Exception:
        return None


def _record_rank(rec: dict | None) -> tuple:
    """Monotonic comparison key for an eccc_forecast.json or eccc_checked.json
    record: newer file send time first, then verified receipt binding over None,
    then newer checked_at / fetched_at timestamp."""
    if not isinstance(rec, dict):
        return (-1, "", -1, -1.0)
    t, name = _file_key(rec.get("file"))
    has_binding = 1 if rec.get("binding") else 0
    stamp = _unix(rec.get("checked_at")) or _unix(rec.get("fetched_at")) or -1.0
    return (t, name, has_binding, stamp)


def prefer_record(a: dict | None, b: dict | None) -> dict | None:
    """Return whichever of two ECCC forecast/receipt records is strictly newer
    (never moving backwards in file send time). Returns None if neither is a dict."""
    if not isinstance(a, dict) and not isinstance(b, dict):
        return None
    if not isinstance(a, dict):
        return b
    if not isinstance(b, dict):
        return a
    return b if _record_rank(b) > _record_rank(a) else a


def site_newest(store: Path, site: str) -> str | None:
    """The newest file name any place has accepted or seen rejected for this
    city page site (Kitimat and MK Bay Marina share s0000756). City files are
    accepted only forward in time per site, so a listing that is behind can
    never replace a newer file or refresh an older check (to-do #56, #99)."""
    best = None
    for filename in (SAVED, CHECKED):
        for path in store.glob(f"*/{filename}"):
            rec = _read_json(path) or {}
            if rec.get("site") == site and _file_key(rec.get("file")) > _file_key(best):
                best = rec.get("file")
    return best


def problems(rec: dict, site: str, saved: dict | None, name: str | None = None) -> str | None:
    """Why a parsed city file must not replace the saved one, or None. Checked
    before anything is written: the right site, an issue time, and never an
    older send time than the saved file's."""
    if rec.get("site") != site:
        return f"file is for {rec.get('site')}, expected {site}"
    if not rec.get("issued_at"):
        return "no forecast issue time"
    if name is not None and saved and saved.get("site") == site and saved.get("file") \
            and _file_key(name) < _file_key(saved["file"]):
        return f"file {name}, older than the saved {saved['file']}"
    return None


def fetch(place: dict, store: Path, now: int | None = None, get=None, echo=print,
          cache: RunCache | None = None) -> dict | None:
    """Save the place's newest city forecast if it changed, write the check
    receipt (eccc_checked.json, bound to the saved file: receipt()) and log a
    new forecast issue for the site (log_forecast). Returns {"file", "new",
    "issued_at", "logged"} or None when no check could be completed (logged;
    the saved forecast and its receipt stay, the fog block ages out after
    MAX_AGE_H, and the alerts block goes stale after ALERTS_STALE_AFTER_MIN).

    Safety (to-do #56): a file is accepted only forward in time for its site
    (site_newest), is parsed and validated (problems) before the saved file is
    replaced, and the receipt names the site, the file and a hash of the saved
    warnings, so a receipt never vouches for other data."""
    cfg = place.get("eccc_city_forecast")
    if not cfg:
        return None
    now = int(time.time() if now is None else now)
    log = refusal_logger(store, place["id"], echo)
    if get is None:
        def get(url):
            return get_bytes(url, log=lambda kind, detail: log(SOURCE_ID, kind, detail))
    if cache is not None:
        get = cache.wrap(get)
    path = store / place["id"] / SAVED
    site = cfg["site"]
    try:
        url = newest_file(cfg["province"], site, now, get)
    except Exception as e:
        log(SOURCE_ID, "network", e)
        return None
    if url is None:
        log(SOURCE_ID, "missing", f"no {site} file in the last {LOOK_BACK_H + 1} hour folders")
        return None
    name = url.rsplit("/", 1)[1]
    newest = site_newest(store, site)
    if _file_key(name) < _file_key(newest):
        log(SOURCE_ID, "format", f"listing is behind: newest listed {name}, already have {newest}")
        return None
    saved = _read_json(path)
    if saved and saved.get("file") == name and saved.get("site") == site \
            and saved.get("format") == SAVED_FORMAT:
        _checked(store, place, saved, now)
        return {"file": name, "new": False, "issued_at": saved.get("issued_at"), "logged": False}
    try:
        body = get(url)
    except Exception as e:
        log(SOURCE_ID, "network", e)
        _unverified(store, place, site, name)
        return None
    if not body:
        log(SOURCE_ID, "missing", f"{name} listed but not served")
        _unverified(store, place, site, name)
        return None
    try:
        rec = parse(body)
    except Exception as e:
        log(SOURCE_ID, "format", f"{name}: {e}")
        _unverified(store, place, site, name)
        return None
    why = problems(rec, site, saved, name)
    if why:
        log(SOURCE_ID, "format", f"{name}: {why}")
        _unverified(store, place, site, name)
        return None
    new = {"format": SAVED_FORMAT, "file": name, "fetched_at": iso(now), **lean(rec)}
    _write_json(path, new)
    _checked(store, place, new, now)
    if rec.get("warnings_malformed"):
        log(SOURCE_ID, "format", f"{name}: {rec['warnings_malformed']} alert event(s) not fully readable")
    logged = log_forecast(store, rec, name, iso(now)) > 0
    return {"file": name, "new": True, "issued_at": rec.get("issued_at"), "logged": logged}


def lean(rec: dict) -> dict:
    """The saved copy: periods with name, label and text only (the fog lines'
    inputs); the structured values go to the forecast log, so the file that is
    rewritten hourly stays small (about 1.5 KB)."""
    return {**{k: v for k, v in rec.items() if k != "regional_normals"},
            "periods": [{k: p.get(k) for k in ("name", "label", "text")} for p in rec.get("periods") or []]}


def binding(saved: dict) -> str:
    """What a check receipt vouches for: the site, the file and the warnings
    exactly as saved, with the count of events that could not be fully read."""
    text = json.dumps({"site": saved.get("site"), "file": saved.get("file"),
                       "warnings": saved.get("warnings"),
                       "warnings_malformed": saved.get("warnings_malformed")},
                      sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def receipt(saved: dict, now: int) -> dict:
    """The check receipt for a saved city file (written after the file)."""
    return {"checked_at": iso(now), "site": saved.get("site"), "file": saved.get("file"),
            "file_sent_at": _name_iso(saved.get("file")), "binding": binding(saved)}


def _checked(store: Path, place: dict, saved: dict, now: int) -> None:
    _write_json(store / place["id"] / CHECKED, receipt(saved, now))


def _unverified(store: Path, place: dict, site: str, name: str) -> None:
    """Mark the check unverified after a newer file for this site was rejected.
    Preserves the previous checked_at (never refreshing it) and drops the binding
    while recording the rejected file name so the next run cannot stamp a fresh
    checked_at onto the older saved file."""
    path = store / place["id"] / CHECKED
    prev = _read_json(path) or {}
    _write_json(path, {"checked_at": prev.get("checked_at"), "site": site, "file": name,
                       "file_sent_at": _name_iso(name), "binding": None})


def _name_iso(name: str) -> str | None:
    t = _name_time(name or "")
    return iso(t) if t is not None else None


# --- the forecast log (shadow only) -------------------------------------------

def forecast_hash(periods: list[dict]) -> str:
    """What makes an issue's forecast itself: the periods, text and values."""
    text = json.dumps(periods, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def log_path(store: Path, site: str, issued_at: str) -> Path:
    return store / LOG_DIR / site / f"{issued_at[:7]}.jsonl"


def read_log(store: Path, site: str) -> list[dict]:
    """Every logged issue for a site, oldest month first, in file order."""
    out = []
    for p in sorted((store / LOG_DIR / site).glob("*.jsonl")):
        for x in p.read_text().splitlines():
            if x.strip():
                try:
                    out.append(json.loads(x))
                except ValueError:
                    continue
    return out


def log_forecast(store: Path, rec: dict, file: str | None, fetched_at: str | None,
                 recovered: str | None = None) -> int:
    """Append one forecast issue to the site's log unless that issue time and
    content is already there (append-only: lines are never changed). A second
    content for the same issue time is an amendment: "amendment" counts them
    (0 for the first). Returns the bytes added, 0 when already logged."""
    site, issued = rec.get("site"), rec.get("issued_at")
    if not site or not issued:
        return 0
    h = forecast_hash(rec.get("periods") or [])
    same = [x for x in read_log(store, site) if x.get("issued_at") == issued]
    if any(x.get("forecast_hash") == h for x in same):
        return 0
    line = {"format": LOG_FORMAT, "site": site, "name": rec.get("name"), "issued_at": issued,
            "amendment": len(same), "utc_offset_h": rec.get("utc_offset_h"),
            "file": file, "file_sent_at": _name_iso(file) if file else None,
            "fetched_at": fetched_at, "forecast_hash": h,
            "regional_normals": rec.get("regional_normals"), "periods": rec.get("periods") or []}
    if recovered:
        line["recovered"] = recovered
    text = json.dumps(line, separators=(",", ":"), ensure_ascii=False) + "\n"
    path = log_path(store, site, issued)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(text)
    return len(text.encode())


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
    try:
        offset = float(local.get("UTCOffset")) if local is not None and local.get("UTCOffset") else None
    except ValueError:  # only the fog lines need it: never lose the file's warnings over it
        offset = None
    periods = []
    for f in fg.findall("forecast"):
        p = f.find("period")
        if p is None:
            continue
        periods.append({"name": p.get("textForecastName") or "", "label": (p.text or "").strip(),
                        "text": (f.findtext("textSummary") or "").strip(), **values(f)})
    warnings, malformed = [], 0
    for e in root.findall("warnings/event"):
        i = _issue(e, True)
        issued_raw = i.findtext("timeStamp") if i is not None else None
        w = {"type": e.get("type"), "priority": e.get("priority"),
             "colour": e.get("alertColourLevel"),
             "description": e.get("description"),
             "issued_at": _stamp(issued_raw) if issued_raw else None,
             "expires_at": _stamp(e.get("expiryTime")) if e.get("expiryTime") else None, "url": e.get("url")}
        # Kept as sent either way (a warning is never dropped); counted so the
        # check is not called complete (to-do #56).
        if not (w["type"] or "").strip() or not (w["description"] or "").strip() \
                or (issued_raw and w["issued_at"] is None) or (e.get("expiryTime") and w["expires_at"] is None):
            malformed += 1
        warnings.append(w)
    rn = fg.find("regionalNormals")
    normals = ([{"class": t.get("class"), "value": _num(t.text)} for t in rn.findall("temperature")]
               if rn is not None else None)
    return {"site": name.get("code") if name is not None else None,
            "name": (name.text or "").strip() if name is not None else None,
            "issued_at": issued, "utc_offset_h": offset, "regional_normals": normals,
            "periods": periods, "warnings": warnings, "warnings_malformed": malformed}


def _num(text):
    """A number as sent ("-4" -> -4, "2.5" -> 2.5); None when empty."""
    try:
        v = float((text or "").strip())
    except ValueError:
        return None
    return int(v) if v.is_integer() else v


def _blank(text):
    text = (text or "").strip()
    return text or None


def values(f) -> dict:
    """One forecast period's structured values, from the XML's own elements
    (no text parsing): temperatures with their class, chance of precipitation
    (pop, empty when ECCC states none), precipitation type with its start and
    end hours as sent, accumulations, winds, wind chill, humidex, icon code,
    abbreviated summary and relative humidity."""
    pt = f.find("precipitation/precipType")
    acc = []
    for a in f.findall("precipitation/accumulation"):
        amount = a.find("amount")
        acc.append({"name": _blank(a.findtext("name")),
                    "amount": _num(amount.text) if amount is not None else None,
                    "units": amount.get("units") if amount is not None else None})
    winds = [{"index": w.get("index"), "rank": w.get("rank"), "speed": _num(w.findtext("speed")),
              "gust": _num(w.findtext("gust")), "direction": _blank(w.findtext("direction")),
              "bearing": _num(w.findtext("bearing"))} for w in f.findall("winds/wind")]
    pop = f.find("abbreviatedForecast/pop")
    return {
        "temperatures": [{"class": t.get("class"), "value": _num(t.text)}
                         for t in f.findall("temperatures/temperature")],
        "pop": _num(pop.text) if pop is not None else None,
        "precip": {"type": _blank(pt.text) if pt is not None else None,
                   "start": _blank(pt.get("start")) if pt is not None else None,
                   "end": _blank(pt.get("end")) if pt is not None else None,
                   "accumulation": acc},
        "winds": winds,
        "wind_chill": [{"class": c.get("class"), "value": _num(c.text)}
                       for c in f.findall("windChill/calculated")],
        "frostbite": _blank(f.findtext("windChill/frostbite")),
        "humidex": [{"class": c.get("class"), "value": _num(c.text)} for c in f.findall("humidex/calculated")],
        "icon": _blank(f.findtext("abbreviatedForecast/iconCode")),
        "summary": _blank(f.findtext("abbreviatedForecast/textSummary")),
        "humidity": _num(f.findtext("relativeHumidity")),
    }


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


# --- other weather named in the forecast text (owner, 25 Dec 2026) ------------

# Strongest first: the app shows the first of a day. safety: worth a tag whatever our own word for the day is.
NAMED = (
    ("freezing rain", r"freezing rain", True), ("freezing drizzle", r"freezing drizzle", True),
    ("ice pellets", r"ice pellets?", True), ("thunderstorm", r"(?:thunderstorms?|thundershowers?)", True),
    ("hail", r"hail", True), ("squalls", r"(?:snow )?squalls?", True), ("blowing snow", r"blowing snow", True),
    ("smoke", r"smok[ey]", True), ("haze", r"(?:haze|hazy)", True),
    ("drizzle", r"(?<!freezing )drizzle", False), ("showers", r"(?<!snow )showers?", False),
    ("flurries", r"(?:flurr(?:y|ies)|snow showers?)", False),
)
NAMED_NOTE = ("Weather named in Environment Canada's public forecast for the place, as issued. "
              "Not checked by Cedar Sky; no accuracy claim.")
_STEP = re.compile(r"\b(?:then|changing to)\b", re.I)


_TIMES = (*ANCHORS, (r"before morning", 29))


def _hours(clause: str, start: int, end: int) -> list[int]:
    """Every local hour a clause points at, in the order written."""
    found, left = [], clause.lower()
    for pat, h in _TIMES:  # longest phrases first; a phrase once read is blanked out
        for m in re.finditer(rf"\b{pat}\b", left):
            found.append((m.start(), min(max(h, start), end)))
        left = re.sub(rf"\b{pat}\b", lambda m: "#" * len(m.group()), left)
    # "late this evening and overnight" reads both; "... and this afternoon" too
    return [h for _, h in sorted(found)]


def named_spans(sentence: str, night: bool, name: str = "") -> list[tuple[str, bool, bool, int, int]]:
    """(kind, safety, risk, from, to) for each kind a forecast sentence names, local hours from the period's date at 00:00.
    "X ending T": up to T. "X beginning T": from T. "X changing to Y T": X up to T, Y from T. A time alone: the part of the day
    that holds it; two times: from the first's part to the last's. No time: the whole period. When in doubt the longer span.
    risk: the forecast gives it as a risk or a chance."""
    start, end = (18, 30) if night else (6, 18)
    if not night and name.lower() == "this afternoon":
        start = 12
    marks = list(_STEP.finditer(sentence))
    cuts = [0, *(m.start() for m in marks), len(sentence)]
    clauses, now_from = [sentence[a:b] for a, b in zip(cuts, cuts[1:])], start
    found: dict[tuple[str, bool, bool], list[int]] = {}
    for i, c in enumerate(clauses):
        hours, low = _hours(c, start, end), c.lower()
        changes = i < len(marks) and marks[i].group().lower() == "changing to"
        ending = re.search(r"\bending\b", low)
        if changes and not hours:
            after = _hours(clauses[i + 1], start, end)
            lo, hi = now_from, after[0] if after else end
        elif not hours or "becoming mixed" in low:
            lo, hi = now_from, end
        elif low.startswith("changing to") or re.search(r"\b(?:beginning|developing)\b", low):
            lo, hi = hours[0], hours[-1] if ending and len(hours) > 1 else end
        elif ending:
            lo, hi = now_from, hours[-1]
        else:
            held = [(a, b) for _, a, b in PARTS for h in hours if a <= h < b] or [(now_from, end)]
            lo, hi = max(min(a for a, _ in held), start), min(max(b for _, b in held), end)
        if hi <= lo:
            lo, hi = start, end
        risk = bool(re.search(r"\b(?:risk|chance|possible)\b", low))
        for kind, pat, safety in NAMED:
            if re.search(rf"\b{pat}\b", low):
                was = found.setdefault((kind, safety, risk), [lo, hi])
                was[:] = [min(was[0], lo), max(was[1], hi)]
        if hours:
            now_from = min(hours[-1], end - 1)
    return [(*k, *v) for k, v in found.items()]


def words_block(saved: dict | None, now: int) -> dict | None:
    """The published "named_weather" block: every kind in NAMED the forecast names from now on, in forecast order, with the
    sentence as issued. None when there is no saved forecast or it is more than MAX_AGE_H hours old."""
    if not saved or not saved.get("issued_at") or saved.get("utc_offset_h") is None:
        return None
    issued = dt.datetime.fromisoformat(saved["issued_at"].replace("Z", "+00:00"))
    if now - issued.timestamp() > MAX_AGE_H * 3600 or issued.timestamp() - now > 3600:
        return None
    tz = dt.timezone(dt.timedelta(hours=saved["utc_offset_h"]))
    periods, mentions = saved.get("periods") or [], []
    for p, when in zip(periods, period_dates(periods, issued.astimezone(tz).date())):
        if when is None:
            continue
        day, night = when
        for s in sentences(p.get("text", "")):
            for kind, safety, risk, lo, hi in named_spans(s, night, p.get("name", "")):
                if parts := parts_of(day, lo, hi, tz, now):
                    mentions.append({"date": day.isoformat(), "period": "night" if night else "day",
                                     "period_name": p.get("name") or p.get("label"), "kind": kind, "safety": safety, "risk": risk,
                                     "text": s, "parts": [x for x, _, _ in parts],
                                     "from": iso(int(parts[0][1].timestamp())), "to": iso(int(parts[-1][2].timestamp()))})
    return {"source": SOURCE, "credit": CREDIT_TEXT, "licence_url": LICENCE_URL, "product": "public city forecast",
            "site": saved.get("site"), "site_name": saved.get("name"), "issued_at": saved["issued_at"],
            "fetched_at": saved.get("fetched_at"), "verified": False, "note": NAMED_NOTE, "mentions": mentions}


def load_words(store: Path, place: dict, now: int) -> dict | None:
    """words_block from the saved file, None as in load_fog."""
    if not place.get("eccc_city_forecast"):
        return None
    path = store / place["id"] / SAVED
    try:
        return words_block(json.loads(path.read_text()), now) if path.exists() else None
    except Exception:
        return None


# --- alerts (every event on the city page; owner decision 30 Nov 2026) --------

ALERTS_NOTE = ("Alerts repeated from Environment Canada's public city page for the place, exactly as sent. "
               "Cedar Sky is not Environment Canada and does not issue alerts.")


def _unix(stamp: str | None) -> float | None:
    if not isinstance(stamp, str) or not stamp:
        return None
    try:
        t = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t.timestamp() if t.tzinfo is not None else None


def check_problem(place: dict, saved: dict | None, checked: dict | None) -> str | None:
    """Why the last check cannot vouch for the saved alerts, or None when it
    can (to-do #56): the receipt must exist and name this place's site and the
    saved file, and its binding must match the saved warnings exactly; every
    event must have been fully readable."""
    site = (place.get("eccc_city_forecast") or {}).get("site")
    if not checked or not checked.get("checked_at"):
        return "never_checked"
    if not saved:
        return "no_saved_file"
    if saved.get("site") != site:
        return "site_mismatch"
    if checked.get("site") != site or checked.get("file") != saved.get("file") \
            or checked.get("binding") != binding(saved):
        return "receipt_mismatch"
    if saved.get("warnings_malformed") is None:
        return "not_validated"
    if saved.get("warnings_malformed"):
        return "malformed_event"
    return None


def alerts_block(place: dict, saved: dict | None, checked: dict | None, now: int) -> dict:
    """The published "alerts" block for a place with a city page. Always
    published for such a place, even when no check has worked yet, so a reader
    can tell "no alerts as of <checked_at>" from "not checked": `events` are the
    city page's events in effect (not ended, not expired), `ended` the ended
    ones still listed, each exactly as sent; `checked_at` is the last successful
    check. `check_verified` is true only when the receipt is bound to the saved
    file (check_problem); `stale` is true when `checked_at` is missing, more
    than ALERTS_STALE_AFTER_MIN old, or more than FUTURE_SKEW_S ahead of `now`,
    when `file_sent_at` is missing, more than ALERTS_FILE_MAX_AGE_MIN old, or
    more than FUTURE_SKEW_S ahead of `now`, or when not verified, so no reader
    (older app builds included) can turn an unverified check into an all-clear.
    Saved events for this site are published even when unverified: a warning is
    never hidden."""
    cfg = place.get("eccc_city_forecast") or {}
    usable = saved if saved and saved.get("site") == cfg.get("site") else None
    events, ended = [], []
    for w in (usable or {}).get("warnings") or []:
        exp = _unix(w.get("expires_at"))
        if exp is not None and exp <= now:
            continue
        item = {"type": w.get("type"), "priority": w.get("priority"), "colour": w.get("colour"),
                "description": w.get("description"), "issued_at": w.get("issued_at"),
                "expires_at": w.get("expires_at"), "url": w.get("url")}
        (ended if (w.get("type") or "").lower() == "ended" else events).append(item)
    problem = check_problem(place, saved, checked)
    checked_at = (checked or {}).get("checked_at")
    file_sent_at = _name_iso((usable or {}).get("file"))
    t = _unix(checked_at)
    ft = _unix(file_sent_at)
    stale = (t is None or now - t > ALERTS_STALE_AFTER_MIN * 60 or t - now > FUTURE_SKEW_S
             or ft is None or now - ft > ALERTS_FILE_MAX_AGE_MIN * 60 or ft - now > FUTURE_SKEW_S
             or problem is not None)
    return {"source": SOURCE, "credit": CREDIT_TEXT, "licence_url": LICENCE_URL,
            "product": "public city page alerts", "site": cfg.get("site"),
            "site_name": (usable or {}).get("name") or cfg.get("name"),
            "page_url": PAGE_URL.format(lat=place["lat"], lon=place["lon"]),
            "checked_at": checked_at, "file_sent_at": file_sent_at,
            "stale_after_minutes": ALERTS_STALE_AFTER_MIN, "stale": stale,
            "check_verified": problem is None, "check_problem": problem,
            "note": ALERTS_NOTE, "events": events, "ended": ended}


def load_alerts(store: Path, place: dict, now: int) -> dict | None:
    """alerts_block from the saved files; None only for a place without a city
    page. Unreadable or missing files publish a block that is not verified
    and stale."""
    if not place.get("eccc_city_forecast"):
        return None
    folder = store / place["id"]
    return alerts_block(place, _read_json(folder / SAVED), _read_json(folder / CHECKED), now)
