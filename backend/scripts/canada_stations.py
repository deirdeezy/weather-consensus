"""Save every Canadian ECCC (MSC) station outside BC and its daily climate records.

    uv run python backend/scripts/canada_stations.py --out DIR            # daily (last 14 days)
    uv run python backend/scripts/canada_stations.py --out DIR --history  # once: past year + daily

British Columbia stays in backend/scripts/bc_stations.py. Files are kept as sent, gzipped,
one file per province or territory per day:
- daily/<today>/eccc/<PROV>/<YYYY-MM-DD>.json.gz: last 14 days (late values fill in over time)
- history/eccc/<PROV>/<YYYY-MM-DD>.json.gz: one-off backfill (skips files already saved)

Only stations with data_provider == "MSC" are kept (no NAV CANADA, no partner networks).
DIR/stations.json lists every non-BC MSC station once seen (added, never removed).
DIR/points-ca-v1.json merges stations within 1 km into one point in the format replay_archive.py
reads; it is written once and kept fixed so the v1 replay archive's point list never shifts.
Never published, never read by the app.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import math
import os
import subprocess
import sys
import time
import unicodedata
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
USER_AGENT = "WeatherConsensus-research/1.0 (station archive)"
ECCC = "https://api.weather.gc.ca/collections/climate-daily/items?"
ECCC_STATIONS = "https://api.weather.gc.ca/collections/swob-stations/items?f=json&limit=2000"
PROVINCES = ("AB", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT")
DAILY_DAYS = 14
HISTORY_DAYS = 365
PAGE_LIMIT = 10000
REQUEST_DELAY = 0.5
MERGE_KM = 1.0
MAX_PAGES = 200

_PROVINCE_MAP = {
    "ab": "AB", "alberta": "AB",
    "bc": "BC", "british columbia": "BC", "colombie-britannique": "BC",
    "mb": "MB", "manitoba": "MB",
    "nb": "NB", "new brunswick": "NB", "nouveau-brunswick": "NB",
    "nl": "NL", "nf": "NL", "nfld": "NL",
    "newfoundland and labrador": "NL", "newfoundland": "NL", "terre-neuve-et-labrador": "NL",
    "ns": "NS", "nova scotia": "NS", "nouvelle-ecosse": "NS",
    "nt": "NT", "nwt": "NT", "northwest territories": "NT", "territoires du nord-ouest": "NT",
    "nu": "NU", "nunavut": "NU",
    "on": "ON", "ontario": "ON",
    "pe": "PE", "pei": "PE", "prince edward island": "PE", "ile-du-prince-edouard": "PE",
    "qc": "QC", "quebec": "QC",
    "sk": "SK", "saskatchewan": "SK",
    "yt": "YT", "yk": "YT", "yukon": "YT", "yukon territory": "YT",
}


def normalize_province(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    ascii_key = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().strip().lower()
    return _PROVINCE_MAP.get(ascii_key)


def fetch(url: str, tries: int = 3, sleep=time.sleep) -> bytes:
    """GET with system curl, matching bc_stations.py (user agent, 3 tries)."""
    for k in range(tries):
        r = subprocess.run(["/usr/bin/curl", "--fail", "--silent", "--show-error", "--location",
                            "--proto", "=https", "--max-time", "900", "--user-agent", USER_AGENT, url],
                           capture_output=True)
        if r.returncode == 0:
            return r.stdout
        if k < tries - 1:
            sleep(20 * (k + 1))
    raise OSError(r.stderr.decode(errors="replace").strip())


class Paced:
    """One request at a time, at least delay seconds apart."""

    def __init__(self, get, delay: float = REQUEST_DELAY, sleep=time.sleep, clock=time.monotonic):
        self.get = get
        self.delay = delay
        self.sleep = sleep
        self.clock = clock
        self.last_end: float | None = None

    def __call__(self, url: str) -> bytes:
        if self.last_end is not None and self.delay > 0:
            wait = self.delay - (self.clock() - self.last_end)
            if wait > 0:
                self.sleep(wait)
        try:
            return self.get(url)
        finally:
            self.last_end = self.clock()


def save(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    tmp.write_bytes(payload)
    os.replace(tmp, path)


def eccc_url(province: str, day: dt.date, limit: int = PAGE_LIMIT, offset: int | None = None) -> str:
    if province not in PROVINCES:
        raise ValueError(f"unsupported province: {province}")
    q: dict[str, object] = {
        "f": "json",
        "PROVINCE_CODE": province,
        "limit": limit,
        "datetime": f"{day}/{day}",
    }
    if offset is not None:
        q["offset"] = offset
    return ECCC + urllib.parse.urlencode(q)


def _with_offset(url: str, offset: int) -> str:
    parts = urllib.parse.urlsplit(url)
    params = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True) if k != "offset"]
    params.append(("offset", str(offset)))
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path,
                                    urllib.parse.urlencode(params), parts.fragment))


def _url_limit(url: str) -> int | None:
    qs = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    raw = qs.get("limit")
    if not raw:
        return None
    try:
        val = int(raw[0])
        return val if val > 0 else None
    except ValueError:
        return None


def _parse_page(raw: bytes) -> dict:
    doc = json.loads(raw)
    if not isinstance(doc, dict) or not isinstance(doc.get("features"), list):
        raise ValueError("not a GeoJSON FeatureCollection")
    returned = doc.get("numberReturned")
    if isinstance(returned, int) and returned != len(doc["features"]):
        raise ValueError(f"incomplete page: {len(doc['features'])} of {returned}")
    return doc


def fetch_pages(url: str, get) -> tuple[dict, bytes]:
    """Fetch all pages via rel='next' links and limit/offset fallback.

    Single-page replies return the exact bytes received. Multi-page replies combine
    every feature in order into one GeoJSON FeatureCollection.
    """
    cur_url = url
    page_limit = _url_limit(url)
    raw = get(cur_url)
    first_doc = _parse_page(raw)
    first_matched = first_doc.get("numberMatched")
    if not isinstance(first_matched, int):
        first_matched = None

    features = list(first_doc["features"])
    all_features = list(features)
    pages = [raw]
    seen = {cur_url}
    used_next = False
    doc = first_doc

    for _ in range(MAX_PAGES):
        links = doc.get("links") or []
        next_href = next(
            (lnk["href"] for lnk in links if isinstance(lnk, dict) and lnk.get("rel") == "next" and lnk.get("href")),
            None,
        )
        if next_href:
            next_url = urllib.parse.urljoin(cur_url, next_href)
            used_next = True
        elif used_next:
            break
        else:
            need_more = bool(features) and (
                (first_matched is not None and len(all_features) < first_matched)
                or (first_matched is None and page_limit is not None and len(features) >= page_limit)
            )
            if not need_more:
                break
            next_url = _with_offset(url, len(all_features))

        if next_url in seen:
            raise ValueError(f"pagination loop at {next_url}")
        seen.add(next_url)

        raw = get(next_url)
        doc = _parse_page(raw)
        pages.append(raw)
        features = list(doc["features"])
        if not features:
            if not used_next and first_matched is not None and len(all_features) < first_matched:
                raise ValueError(f"incomplete answer: {len(all_features)} of {first_matched}")
            break
        all_features.extend(features)
        cur_url = next_url
    else:
        raise ValueError(f"exceeded {MAX_PAGES} pages")

    if len(pages) == 1:
        if first_matched is not None and len(all_features) < first_matched:
            raise ValueError(f"incomplete answer: {len(all_features)} of {first_matched}")
        return first_doc, pages[0]

    merged = dict(first_doc)
    merged["type"] = "FeatureCollection"
    merged["features"] = all_features
    merged["numberReturned"] = len(all_features)
    if "links" in merged and isinstance(merged["links"], list):
        merged["links"] = [lnk for lnk in merged["links"]
                           if not (isinstance(lnk, dict) and lnk.get("rel") in ("next", "prev"))]
    return merged, json.dumps(merged, separators=(",", ":")).encode()


def _station_row(key, name, province, lat, lon, elevation):
    if key is None:
        raise ValueError("no id")
    station_id = str(key).strip()
    if not station_id:
        raise ValueError("no id")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("no name")
    lat, lon = float(lat), float(lon)
    if not (math.isfinite(lat) and math.isfinite(lon) and 41.0 <= lat <= 84.0 and -142.0 <= lon <= -52.0):
        raise ValueError("outside Canada")
    try:
        elevation = float(elevation)
        elevation = elevation if math.isfinite(elevation) else None
    except (TypeError, ValueError):
        elevation = None
    return {
        "id": f"eccc-{station_id}",
        "network": "eccc",
        "name": name.strip(),
        "province": province,
        "lat": lat,
        "lon": lon,
        "elevation_m": elevation,
    }


def station_rows(eccc: dict) -> tuple[dict[str, dict], int]:
    """Canadian ECCC (MSC) stations outside BC. Bad rows are skipped and counted."""
    rows: dict[str, dict] = {}
    bad: set[object] = set()
    for f in eccc.get("features", []):
        if not isinstance(f, dict):
            continue
        p = f.get("properties") or {}
        if p.get("data_provider") != "MSC":
            continue
        province = normalize_province(p.get("province_territory"))
        if province == "BC":
            continue
        xy = (f.get("geometry") or {}).get("coordinates") or [None] * 3
        try:
            if province not in PROVINCES:
                raise ValueError("unknown province")
            if len(xy) < 2:
                raise ValueError("missing coordinates")
            row = _station_row(p.get("msc_id"), p.get("name"), province,
                               xy[1], xy[0], xy[2] if len(xy) > 2 else None)
            rows.setdefault(row["id"], row)
        except (TypeError, ValueError):
            bad.add((p.get("msc_id"), p.get("province_territory")))
    return rows, len(bad)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km (mean Earth radius 6371 km)."""
    r1, r2 = math.radians(lat1), math.radians(lat2)
    dlat = r2 - r1
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(r1) * math.cos(r2) * math.sin(dlon / 2) ** 2
    return 2.0 * 6371.0 * math.asin(math.sqrt(min(1.0, a)))


def merge_points(stations, km: float = MERGE_KM) -> list[dict]:
    """Merge stations within km of each other into one replay point, sorted by id."""
    clusters: list[dict] = []
    for st in sorted(stations, key=lambda s: s["id"]):
        best = None
        best_dist = math.inf
        for cl in clusters:
            d = haversine_km(cl["lat"], cl["lon"], st["lat"], st["lon"])
            if d <= km and d < best_dist:
                best = cl
                best_dist = d
        if best is not None:
            best["station_ids"].append(st["id"])
        else:
            clusters.append({
                "id": st["id"],
                "name": st["name"],
                "province": st["province"],
                "lat": st["lat"],
                "lon": st["lon"],
                "elevation_m": st["elevation_m"],
                "station_ids": [st["id"]],
            })
    for cl in clusters:
        cl["station_ids"].sort()
    return clusters


def run(
    out: Path,
    today: dt.date,
    get=fetch,
    history: bool = False,
    history_days: int = HISTORY_DAYS,
    sleep=time.sleep,
    clock=time.monotonic,
    log=print,
) -> int:
    paced = Paced(get, delay=REQUEST_DELAY, sleep=sleep, clock=clock)
    failed: list[str] = []

    # Stations first so points-ca-v1.json is on disk immediately for replay_archive.py.
    stations_path = out / "stations.json"
    points_path = out / "points-ca-v1.json"
    known = {s["id"]: s for s in json.loads(stations_path.read_text())["stations"]} if stations_path.exists() else {}
    try:
        swob_doc, _ = fetch_pages(ECCC_STATIONS, paced)
        rows, bad = station_rows(swob_doc)
        new = {k: v for k, v in rows.items() if k not in known}
        known |= new
        save(stations_path, json.dumps({"version": 1, "stations": [known[k] for k in sorted(known)]}, indent=1).encode())
        if known and not points_path.exists():
            merged = merge_points(known.values(), km=MERGE_KM)
            save(points_path, json.dumps({"version": 1, "merge_km": MERGE_KM, "stations": merged}, indent=1).encode())
        by_prov = ", ".join(f"{p} {sum(s['province'] == p for s in known.values())}" for p in PROVINCES)
        log(f"{today} stations: {len(known)} ({len(new)} new, {bad} skipped) {by_prov}")
    except Exception as e:
        failed.append(f"stations: {e!r}")

    fetched_today: dict[tuple[str, dt.date], bytes] = {}
    history_saved = 0
    if history:
        for back in range(history_days, 0, -1):
            day = today - dt.timedelta(days=back)
            for prov in PROVINCES:
                path = out / "history" / "eccc" / prov / f"{day}.json.gz"
                if path.is_file() and path.stat().st_size:
                    continue
                try:
                    _, body = fetch_pages(eccc_url(prov, day), paced)
                    save(path, gzip.compress(body, mtime=0))
                    history_saved += 1
                    if back <= DAILY_DAYS:
                        fetched_today[(prov, day)] = body
                except Exception as e:
                    failed.append(f"history/{prov}/{day}: {e}")

    daily_saved = 0
    for back in range(DAILY_DAYS, 0, -1):
        day = today - dt.timedelta(days=back)
        for prov in PROVINCES:
            path = out / "daily" / str(today) / "eccc" / prov / f"{day}.json.gz"
            try:
                body = fetched_today.get((prov, day))
                if body is None:
                    _, body = fetch_pages(eccc_url(prov, day), paced)
                save(path, gzip.compress(body, mtime=0))
                daily_saved += 1
            except Exception as e:
                failed.append(f"daily/{prov}/{day}: {e}")

    expected_daily = DAILY_DAYS * len(PROVINCES)
    extra = f"; history saved: {history_saved}" if history else ""
    log(f"{today} daily saved: {daily_saved} of {expected_daily}{extra}; failed: {'; '.join(failed) or 'none'}")
    return 1 if failed else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--history", action="store_true")
    ap.add_argument("--history-days", type=int, default=HISTORY_DAYS)
    args = ap.parse_args(argv)
    if args.history_days < 1:
        ap.error("history-days must be at least 1")
    return run(args.out, dt.datetime.now(dt.timezone.utc).date(),
               history=args.history, history_days=args.history_days)


if __name__ == "__main__":
    sys.exit(main())
