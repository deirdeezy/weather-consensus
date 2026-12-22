"""Archive of the approved station's real-time SWOB minute precipitation records.

Why: the "now" rain/snow replay (docs/research/NOW_REPLAY.md) cannot tell when
precipitation fell inside an hour from hourly SWOB totals alone. MSC GeoMet
keeps real-time SWOB minute records for about 30 days, so each hourly run saves
the precipitation, temperature, humidity and dew point fields as they arrive.

API and paging (checked live 22 Dec 2026):
- Collection: https://api.weather.gc.ca/collections/swob-realtime/items
- OpenAPI spec: https://api.weather.gc.ca/openapi?f=json
- OGC API Features Part 1 parameter schema referenced by the server:
  https://api.weather.gc.ca/schemas/ogcapi/features/part1/1.0/openapi/ogcapi-features-1.yaml
- Parameters verified on /collections/swob-realtime/items:
  - `limit`: integer, minimum 1, maximum 10,000, default 10.
  - `offset`: integer, minimum 0, default 0 (0-based index into result set).
  - `properties`: comma-separated list of property names to return.
  - `skipGeometry`: boolean (default false); set true to omit geometry.
  - `sortby`: `date_tm-value` (ascending) so paging with `offset` stays stable.
  - `datetime`: RFC 3339 open interval `<start>/..`.
  - `f`: `json` (GeoJSON).
- Usage policy: meaningful User-Agent (`obs.USER_AGENT`), request only needed
  properties, no no-cache headers, contact MSC above 86,400 requests/day.

Station rules match backend/wxc/obs.py and backend/wxc/swob_archive.py: only
places with an approved `obs_station` in config/places.json, only ECCC's own
network (`data_pvdr-value == "MSC"`), only matching `clim_id-value`, and only
minute records (`_is-minutely_obs-value is True`).

Storage layout:
- Active UTC day: `data/store/<place>/swob/minutes-<YYYY-MM-DD>.jsonl`
- Whole past UTC days: `data/store/<place>/swob/minutes-<YYYY-MM-DD>.jsonl.gz`
  (gzipped with mtime=0 for deterministic bytes because raw minute files run
  about 138.5 MB/year per place, over the 50 MB/year threshold; gzip brings
  them to about 3.2 MB/year per place; see docs/HOSTING.md).
- One compact JSON line per minute, sorted by UTC observation time `t`.
- A resent minute with different content replaces the saved line; identical
  reruns write nothing.
- Never fails the hourly run: any fetch or parse error logs one line and moves
  on, and a place whose newest saved minute is under FRESH_MIN minutes old is
  skipped.
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import os
import time
import urllib.parse
from pathlib import Path

from .obs import ECCC_PROVIDER, PRECIP_FIELDS, URL, _time, get_json, swob_problem
from .refresh import refusal_logger

SOURCE_ID = "eccc_swob_minutes"
LOOKBACK_MIN = 75   # minutes fetched each run (overlaps across hourly runs)
FRESH_MIN = 10      # skip a place whose newest saved minute is under 10 min old
PAGE = 100          # fits 75 minutes in one page; loops with offset if needed
MAX_PAGES = 10      # defensive cap on pagination
TRIES = 2           # use obs.get_json with 1 retry (5 s sleep) to stay under 30 s budget
BUDGET_S = 25.0     # wall-clock budget across all places in a single run
TIME_KEY = "date_tm-value"

TEMP_FIELDS = ("air_temp", "rel_hum", "dwpt_temp")
SAVE_FIELDS = tuple(PRECIP_FIELDS) + tuple(
    field for name in TEMP_FIELDS for field in (name, f"{name}-qa")
)
QUERY_FIELDS = (
    TIME_KEY,
    "clim_id-value",
    "data_pvdr-value",
    "_is-minutely_obs-value",
) + SAVE_FIELDS


def folder(store: Path, place_id: str) -> Path:
    return store / place_id / "swob"


def day_file(store: Path, place_id: str, day: dt.date) -> Path:
    return folder(store, place_id) / f"minutes-{day:%Y-%m-%d}.jsonl"


def day_gz_file(store: Path, place_id: str, day: dt.date) -> Path:
    return folder(store, place_id) / f"minutes-{day:%Y-%m-%d}.jsonl.gz"


def _iso_t(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_day_from_path(path: Path) -> dt.date | None:
    name = path.name
    if name.startswith("minutes-") and name.endswith(".jsonl.gz"):
        stem = name[len("minutes-"):-len(".jsonl.gz")]
    elif name.startswith("minutes-") and name.endswith(".jsonl"):
        stem = name[len("minutes-"):-len(".jsonl")]
    else:
        return None
    try:
        return dt.date.fromisoformat(stem)
    except ValueError:
        return None


def compact(props: dict) -> dict | None:
    """Compact one SWOB minute feature's properties to {"t", ...} keeping only
    non-null fields from SAVE_FIELDS. Returns None if timestamp is missing."""
    t = _time(props)
    if t is None:
        return None
    rec: dict = {"t": _iso_t(t)}
    for key in SAVE_FIELDS:
        val = props.get(key)
        if val is not None:
            rec[key] = val
    return rec


def to_swob_props(rec: dict) -> dict:
    """Convert a saved compact minute record back to SWOB properties for obs.precip_now."""
    out = {"date_tm-value": rec["t"]}
    for key, val in rec.items():
        if key != "t":
            out[key] = val
    return out


def _read_lines(path: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    if not path.exists():
        return out
    if path.name.endswith(".gz"):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            text = fh.read()
    else:
        text = path.read_text(encoding="utf-8")
    for line in text.splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        t = rec.get("t")
        if isinstance(t, str):
            out[t] = rec
    return out


def read_day(store: Path, place_id: str, day: dt.date) -> dict[str, dict]:
    """Read all saved minute records for one UTC day (plain .jsonl or .jsonl.gz)."""
    out: dict[str, dict] = {}
    gz = day_gz_file(store, place_id, day)
    plain = day_file(store, place_id, day)
    if gz.exists():
        out.update(_read_lines(gz))
    if plain.exists():
        out.update(_read_lines(plain))
    return out


def load_minutes(
    store: Path,
    place_id: str,
    since: dt.datetime | None = None,
    until: dt.datetime | None = None,
) -> dict[str, dict]:
    """Load saved minute records for a place, optionally bounded by UTC datetimes."""
    swob_dir = folder(store, place_id)
    if not swob_dir.exists():
        return {}
    since_day = (since.astimezone(dt.timezone.utc).date() - dt.timedelta(days=1)) if since else None
    until_day = (until.astimezone(dt.timezone.utc).date() + dt.timedelta(days=1)) if until else None
    since_iso = _iso_t(since) if since else None
    until_iso = _iso_t(until) if until else None

    days: set[dt.date] = set()
    for p in swob_dir.iterdir():
        d = _parse_day_from_path(p)
        if d is None:
            continue
        if since_day and d < since_day:
            continue
        if until_day and d > until_day:
            continue
        days.add(d)

    out: dict[str, dict] = {}
    for d in sorted(days):
        for t, rec in read_day(store, place_id, d).items():
            if since_iso and t < since_iso:
                continue
            if until_iso and t > until_iso:
                continue
            out[t] = rec
    return out


def latest_saved_time(store: Path, place_id: str) -> dt.datetime | None:
    """UTC timestamp of the newest saved minute record for `place_id`, or None."""
    swob_dir = folder(store, place_id)
    if not swob_dir.exists():
        return None
    days: set[dt.date] = set()
    for p in swob_dir.iterdir():
        d = _parse_day_from_path(p)
        if d is not None:
            days.add(d)
    for d in sorted(days, reverse=True):
        recs = read_day(store, place_id, d)
        if recs:
            newest = max(recs)
            return dt.datetime.strptime(newest, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    return None


def _serialize_lines(recs: dict[str, dict]) -> bytes:
    return "".join(
        json.dumps(recs[t], separators=(",", ":"), sort_keys=True) + "\n"
        for t in sorted(recs)
    ).encode("utf-8")


def _write_day(path: Path, recs: dict[str, dict], *, compress: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = _serialize_lines(recs)
    tmp = path.with_suffix(path.suffix + ".tmp")
    if compress:
        with tmp.open("wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
                gz.write(payload)
    else:
        tmp.write_bytes(payload)
    os.replace(tmp, path)


def compress_past_days(store: Path, place_id: str, today: dt.date) -> int:
    """Gzip any uncompressed whole past UTC day files (day < today)."""
    swob_dir = folder(store, place_id)
    if not swob_dir.exists():
        return 0
    compressed = 0
    for plain in sorted(swob_dir.glob("minutes-*.jsonl")):
        d = _parse_day_from_path(plain)
        if d is None or d >= today:
            continue
        recs = read_day(store, place_id, d)
        if recs:
            _write_day(day_gz_file(store, place_id, d), recs, compress=True)
        plain.unlink(missing_ok=True)
        compressed += 1
    return compressed


def save_records(
    store: Path,
    place_id: str,
    features: list[dict],
    *,
    today: dt.date | None = None,
) -> dict:
    """Merge minute features into UTC day files. Returns added/changed counts."""
    by_day: dict[dt.date, dict[str, dict]] = {}
    dirty: set[dt.date] = set()
    added = changed = 0
    for feat in features:
        props = feat.get("properties") if isinstance(feat, dict) else None
        if not isinstance(props, dict):
            continue
        rec = compact(props)
        if rec is None:
            continue
        day = dt.date.fromisoformat(rec["t"][:10])
        recs = by_day.setdefault(day, read_day(store, place_id, day))
        old = recs.get(rec["t"])
        if old == rec:
            continue
        added += old is None
        changed += old is not None
        recs[rec["t"]] = rec
        dirty.add(day)

    for day in sorted(dirty):
        recs = by_day[day]
        if today is not None and day < today:
            _write_day(day_gz_file(store, place_id, day), recs, compress=True)
            day_file(store, place_id, day).unlink(missing_ok=True)
        else:
            _write_day(day_file(store, place_id, day), recs, compress=False)

    compressed = compress_past_days(store, place_id, today) if today is not None else 0
    return {"added": added, "changed": changed, "compressed": compressed}


def query_url(climate_id: str, since: dt.datetime, offset: int = 0, limit: int = PAGE) -> str:
    """Minute records since `since`, oldest first, limited to requested fields."""
    q = {
        "f": "json",
        "clim_id-value": climate_id,
        "_is-minutely_obs-value": "true",
        "datetime": f"{since.astimezone(dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ}/..",
        "sortby": TIME_KEY,
        "limit": limit,
        "offset": offset,
        "skipGeometry": "true",
        "properties": ",".join(QUERY_FIELDS),
    }
    return URL + "?" + urllib.parse.urlencode(q)


def _default_get(url: str, log=print) -> dict:
    return get_json(url, tries=TRIES, log=log)


def archive(
    place: dict,
    store: Path,
    now: int | None = None,
    get=None,
    echo=print,
    deadline: float | None = None,
) -> dict | None:
    """Fetch and save the last 75 minutes of SWOB minute records for one place.

    Never raises: any error logs one line and returns None. Skips places with
    no approved station, places whose newest saved minute is under FRESH_MIN
    minutes old, or when `deadline` (time.monotonic) has passed.
    """
    station = place.get("obs_station")
    if not station:
        return None
    now = int(time.time() if now is None else now)
    pid = place["id"]
    today = dt.datetime.fromtimestamp(now, dt.timezone.utc).date()
    log = refusal_logger(store, pid, echo)
    fetcher = _default_get if get is None else get

    try:
        latest = latest_saved_time(store, pid)
        if latest is not None and (now - latest.timestamp()) < FRESH_MIN * 60:
            compressed = compress_past_days(store, pid, today)
            return {
                "skipped": True,
                "reason": "fresh",
                "latest": _iso_t(latest),
                "added": 0,
                "changed": 0,
                "received": 0,
                "kept": 0,
                "compressed": compressed,
            }

        if deadline is not None and time.monotonic() >= deadline:
            log(SOURCE_ID, "budget", "minute archive time budget reached; skipped")
            return {
                "skipped": True,
                "reason": "budget",
                "added": 0,
                "changed": 0,
                "received": 0,
                "kept": 0,
                "compressed": 0,
            }

        since = dt.datetime.fromtimestamp(now - LOOKBACK_MIN * 60, dt.timezone.utc)
        feats: list[dict] = []
        offset = 0
        for _ in range(MAX_PAGES):
            if deadline is not None and time.monotonic() >= deadline:
                break
            last_err: list[tuple[str, str]] = []
            try:
                payload = fetcher(
                    query_url(station["climate_id"], since, offset=offset, limit=PAGE),
                    log=lambda k, d: last_err.append((k, str(d))),
                )
            except Exception as e:
                kind = last_err[-1][0] if last_err else "gave_up"
                log(SOURCE_ID, kind, e)
                return None
            problem = swob_problem(payload)
            if problem:
                log(SOURCE_ID, "malformed", problem)
                return None
            page = [
                f for f in payload.get("features", []) or []
                if isinstance(f, dict) and isinstance(f.get("properties"), dict)
            ]
            feats.extend(page)
            if len(page) < PAGE:
                break
            offset += len(page)

        keep = [
            f for f in feats
            if str(f["properties"].get("clim_id-value")) == station["climate_id"]
            and f["properties"].get("_is-minutely_obs-value") is True
            and f["properties"].get("data_pvdr-value") == ECCC_PROVIDER
            and _time(f["properties"]) is not None
        ]
        counts = save_records(store, pid, keep, today=today)
        counts.update(
            skipped=False,
            asked_from=_iso_t(since),
            received=len(feats),
            kept=len(keep),
        )
        return counts
    except Exception as e:
        log(SOURCE_ID, "error", e)
        return None
