"""Nearby BC air network stations: the Province's current-hour file, saved each run.

Owner decision (28 Nov 2026, docs/research/NOW_STATIONS.md section 5): the
"now" block blends Kitimat Forest Ave with the BC Ministry of Environment air
monitoring stations near the place (config/places.json `nearby_stations`),
used under the Open Government Licence - British Columbia with its standard
attribution. No other partner network (BC Wildfire, BC highways, NAV CANADA)
is fetched, stored or published.

Source: BC Data Catalogue, "Air Quality and Climate Monitoring: Unverified
Hourly Air Quality and Meteorological Data"
(https://catalogue.data.gov.bc.ca/dataset/air-quality-and-climate-monitoring-unverified-hourly-air-quality-and-meteorological-data,
licence Open Government Licence - British Columbia, checked 28 Nov 2026),
resource "Unverified Raw Current Hour Air Quality Data":
https://envistaweb.env.gov.bc.ca/aqo/csv/bc_air_monitoring_stations.csv
One row per station, its newest hour (about 46 KB for every station in BC).
- DATE_PST: the end of the hour the values average, Pacific Standard Time all
  year ("2026-11-28 11:00" = 18:00 to 19:00 UTC, reported as 19:00 UTC).
  Checked 28 Nov 2026: matches ECCC's SWOB copy of the same stations, whose
  record time is the end of a 1-hour average, and lag tests on 2023 to 2026
  history (docs/research/NOW_STATIONS.md). The DATE text column is not used.
- TEMP (TEMP_UNIT "Deg.C"), HUMIDITY ("% RH"), WSPD_SCLR ("m/s", scalar mean
  wind), WDIR_VEC ("Deg."). Units are checked; a value with another unit is
  dropped.
- Updated 4 to 50 minutes after the hour (three checks, 28 Nov 2026: file
  Last-Modified 16:50, 19:49 and 20:04 UTC for the hours ending 16:00, 19:00
  and 20:00; at 20:16 one station still showed the hour before). So the
  hourly job at minute 10 sometimes has the hour just ended and sometimes
  the one before; a run at minute 55 has the hour just ended.

Saved each run, like the SWOB archive (backend/wxc/swob_archive.py):
data/store/<place>/bc_air/hourly-<YYYY-MM>.jsonl, one line per station and
hour, the station's meteorological columns as sent (air quality columns are
not kept). A row sent again with different content replaces the saved line.
The file holds only the newest hour, so a missed run leaves a gap.
Guards (to-do #57): a file whose header lacks a column we read is not used at
all (logged "malformed"), and a row cut short (a column of the header left
empty by the reader) is dropped, so neither replaces a saved line.

Credit (Open Government Licence - British Columbia, required statement):
"Contains information licensed under the Open Government Licence – British Columbia."
https://www2.gov.bc.ca/gov/content/data/policy-standards/open-data/open-government-licence-bc
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import math
import time
import urllib.error
import urllib.request
from pathlib import Path

from .obs import USER_AGENT
from .refresh import iso, refusal_logger

URL = "https://envistaweb.env.gov.bc.ca/aqo/csv/bc_air_monitoring_stations.csv"
SOURCE_ID = "bc_air"
TRIES = 3
FOLDER = "bc_air"
PST = dt.timezone(dt.timedelta(hours=-8))
# Meteorological columns kept from each row (as sent, strings).
KEEP = ("EMS_ID", "STATION_NAME", "DATE_PST", "TEMP", "TEMP_UNIT", "HUMIDITY", "HUMIDITY_UNIT",
        "WSPD_SCLR", "WSPD_UNIT", "WDIR_VEC", "WDIR_UNIT", "STATUS")
UNITS = {"TEMP": "Deg.C", "HUMIDITY": "% RH", "WSPD_SCLR": "m/s", "WDIR_VEC": "Deg."}

CREDIT = {"text": "Contains information licensed under the Open Government Licence – British Columbia.",
          "licence": "Open Government Licence – British Columbia",
          "url": "https://catalogue.data.gov.bc.ca/dataset/air-quality-and-climate-monitoring-unverified-hourly-air-quality-and-meteorological-data",
          "licence_url": "https://www2.gov.bc.ca/gov/content/data/policy-standards/open-data/open-government-licence-bc"}


def get_text(url: str = URL, tries: int = TRIES, log=print, sleep=time.sleep) -> str:
    """GET the file, with a meaningful User-Agent and retries. log(kind, detail)
    for each failed try ("limit" for 429 or 503, else "network")."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last = None
    for k in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            log("limit" if e.code in (429, 503) else "network", f"try {k + 1}/{tries}: {last}")
        except Exception as e:
            last = e
            log("network", f"try {k + 1}/{tries}: {e}")
        if k < tries - 1:
            sleep(5 * (k + 1))
    raise RuntimeError(f"no answer after {tries} tries: {last}")


def hour_end_utc(date_pst: str) -> dt.datetime | None:
    """'2026-11-28 11:00' (PST, end of the hour; '24:00' allowed) -> UTC datetime."""
    try:
        day, hm = date_pst.strip().split(" ")
        h, m = (int(x) for x in hm.split(":"))
        t = dt.datetime.fromisoformat(day).replace(tzinfo=PST) + dt.timedelta(hours=h, minutes=m)
        return t.astimezone(dt.timezone.utc)
    except Exception:
        return None


def number(row: dict, col: str):
    """A finite number in the expected unit, or None."""
    if row.get(f"{col}_UNIT", UNITS[col]) != UNITS[col]:
        return None
    try:
        v = float(row.get(col, ""))
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


# Columns every row must have: the id, the time and each value with its unit.
REQUIRED = ("EMS_ID", "DATE_PST", "TEMP", "TEMP_UNIT", "HUMIDITY", "HUMIDITY_UNIT",
            "WSPD_SCLR", "WSPD_UNIT", "WDIR_VEC", "WDIR_UNIT")


def file_problem(text) -> str | None:
    """Why the file cannot be used at all, or None."""
    if not isinstance(text, str):
        return "answer is not text"
    header = next(csv.reader(io.StringIO(text)), [])
    missing = [c for c in REQUIRED if c not in header]
    return f"header without {', '.join(missing)}" if missing else None


def parse(text: str, ids: list[str]) -> list[dict]:
    """The kept columns of the rows for the approved station ids, plus "t"
    (UTC end of the hour, ISO) for rows whose time can be read. A row with
    fewer fields than the header (cut short) is dropped."""
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        if row.get("EMS_ID") not in ids or any(v is None for v in row.values()):
            continue
        t = hour_end_utc(row.get("DATE_PST", ""))
        if t is None:
            continue
        out.append({"t": iso(int(t.timestamp())), **{k: row.get(k) for k in KEEP if k in row}})
    return out


def reading(rec: dict) -> dict:
    """Values from a saved line: temp (deg C), humidity (%), wind (km/h), wind_dir."""
    ws = number(rec, "WSPD_SCLR")
    return {"t": rec["t"], "id": rec.get("EMS_ID"), "temp": number(rec, "TEMP"),
            "humidity": number(rec, "HUMIDITY"), "wind_kmh": None if ws is None else ws * 3.6,
            "wind_dir_deg": number(rec, "WDIR_VEC")}


# --- the archive ---------------------------------------------------------------

def folder(store: Path, place_id: str) -> Path:
    return store / place_id / FOLDER


def month_file(store: Path, place_id: str, t: str) -> Path:
    return folder(store, place_id) / f"hourly-{t[:7]}.jsonl"


def read_month(path: Path) -> dict:
    """{(id, t): line dict} for one month file."""
    out = {}
    if path.exists():
        for x in path.read_text().splitlines():
            try:
                r = json.loads(x)
                out[(r["EMS_ID"], r["t"])] = r
            except Exception:
                continue
    return out


def save(store: Path, place_id: str, rows: list[dict]) -> dict:
    """Add rows to the month files. Returns {"added", "changed"}."""
    added = changed = 0
    by_month: dict[Path, list[dict]] = {}
    for r in rows:
        by_month.setdefault(month_file(store, place_id, r["t"]), []).append(r)
    for path, rs in by_month.items():
        have = read_month(path)
        before = dict(have)
        for r in rs:
            key = (r["EMS_ID"], r["t"])
            if key not in have:
                added += 1
            elif have[key] != r:
                changed += 1
            have[key] = r
        if have != before:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text("".join(json.dumps(have[k], separators=(",", ":"), ensure_ascii=False) + "\n"
                                   for k in sorted(have, key=lambda k: (k[1], k[0]))))
            tmp.replace(path)
    return {"added": added, "changed": changed}


def recent(store: Path, place_id: str, now: int, hours: int = 8) -> list[dict]:
    """Saved lines from the last `hours` hours (oldest first), from the month files."""
    t = dt.datetime.fromtimestamp(now, dt.timezone.utc)
    since = iso(now - hours * 3600)
    months = {(t - dt.timedelta(hours=hours)).strftime("%Y-%m"), t.strftime("%Y-%m")}
    out = []
    for m in sorted(months):
        out += [r for r in read_month(folder(store, place_id) / f"hourly-{m}.jsonl").values()
                if since <= r["t"] <= iso(now)]
    return sorted(out, key=lambda r: (r["t"], r["EMS_ID"]))


def fetch(place: dict, store: Path, now: int | None = None, get=get_text, echo=print) -> dict | None:
    """Fetch the Province's file once and save the approved stations' rows.
    None when the place has no nearby stations or the file could not be read
    (logged as source "bc_air"; the blend then falls back to the station alone)."""
    now = int(time.time() if now is None else now)
    near = place.get("nearby_stations") or {}
    ids = [s["id"] for s in near.get("stations", [])]
    if not ids:
        return None
    log = refusal_logger(store, place["id"], echo)
    try:
        text = get(log=lambda k, d: log(SOURCE_ID, k, d))
    except Exception as e:
        log(SOURCE_ID, "gave_up", e)
        return None
    problem = file_problem(text)
    if problem:
        log(SOURCE_ID, "malformed", problem)
        return None
    rows = parse(text, ids)
    missing = sorted(set(ids) - {r["EMS_ID"] for r in rows})
    if missing:
        log(SOURCE_ID, "obs", f"no row for {', '.join(missing)}")
    res = save(store, place["id"], rows)
    newest = max((r["t"] for r in rows), default=None)
    return {"rows": len(rows), "missing": missing, "newest": newest, **res}
