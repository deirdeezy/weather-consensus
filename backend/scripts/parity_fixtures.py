"""Generate parity test fixtures and expected outputs for Python and Swift.

Run from the repo root:
    uv run python backend/scripts/parity_fixtures.py request --make-variants
    uv run python backend/scripts/parity_fixtures.py request
    uv run python backend/scripts/parity_fixtures.py daily --make-variants
    uv run python backend/scripts/parity_fixtures.py daily
    uv run python backend/scripts/parity_fixtures.py days
    uv run python backend/scripts/parity_fixtures.py hourly
    uv run python backend/scripts/parity_fixtures.py conditions
    uv run python backend/scripts/parity_fixtures.py document
    uv run python backend/scripts/parity_fixtures.py now
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import daily as dy  # noqa: E402
from wxc import hourly as hr  # noqa: E402
from wxc import nowcast  # noqa: E402
from wxc import obs  # noqa: E402
from wxc import openmeteo as om  # noqa: E402
from wxc import placeday  # noqa: E402
from wxc import publish  # noqa: E402
from wxc import refresh  # noqa: E402
from wxc.region import is_us  # noqa: E402
from wxc import sky  # noqa: E402

import stations as stations_script  # noqa: E402

PARITY_DIR = ROOT / "tests" / "fixtures" / "parity"
STATIONS_DIR = ROOT / "tests" / "fixtures" / "stations"
SOURCES_PATH = ROOT / "config" / "sources.json"

NOW_FIXTURE_TIME = "2026-12-12T00:00:00Z"
NOW_FIXTURES: list[dict] = [
    {
        "tag": "smithers",
        "climate_id": "1077501",
        "name": "SMITHERS AIRPORT AUTO",
        "lat": 54.78,
        "lon": -127.17,
        "forecast_reply": "smithers-2026-12-11.json",
    },
    {
        "tag": "kitimat",
        "climate_id": "1064324",
        "name": "KITIMAT FOREST AVE",
        "lat": 54.05,
        "lon": -128.63,
        "forecast_reply": None,
    },
]

BC_TEST_POINTS: list[dict] = [
    {"name": "Smithers", "lat": 54.78, "lon": -127.17},
    {"name": "Kitimat", "lat": 54.05, "lon": -128.63},
    {"name": "Terrace", "lat": 54.52, "lon": -128.61},
    {"name": "Lakelse Lake", "lat": 54.40, "lon": -128.52},
    {"name": "Prince Rupert", "lat": 54.31, "lon": -130.32},
    {"name": "Prince George", "lat": 53.92, "lon": -122.75},
    {"name": "Vancouver", "lat": 49.28, "lon": -123.12},
    {"name": "Victoria", "lat": 48.43, "lon": -123.37},
    {"name": "Kelowna", "lat": 49.89, "lon": -119.50},
    {"name": "Kamloops", "lat": 50.67, "lon": -120.33},
    {"name": "Whistler", "lat": 50.12, "lon": -122.95},
    {"name": "Tofino", "lat": 49.15, "lon": -125.91},
    {"name": "Nanaimo", "lat": 49.17, "lon": -123.94},
    {"name": "Campbell River", "lat": 50.02, "lon": -125.24},
    {"name": "Fort St. John", "lat": 56.25, "lon": -120.85},
    {"name": "Dawson Creek", "lat": 55.76, "lon": -120.24},
    {"name": "Fort Nelson", "lat": 58.81, "lon": -122.70},
    {"name": "Cranbrook", "lat": 49.51, "lon": -115.77},
    {"name": "Nelson", "lat": 49.49, "lon": -117.29},
    {"name": "Williams Lake", "lat": 52.14, "lon": -122.14},
]


def _dump_compact(obj) -> str:
    return json.dumps(obj, separators=(",", ":")) + "\n"


def load_sources_config() -> dict:
    return json.loads(SOURCES_PATH.read_text())


def models_by_source(cfg: dict) -> dict[str, str]:
    return {m: refresh.api_id(cfg, m) for m in cfg["deterministic_pool"]}


def reply_files(directory: Path = PARITY_DIR) -> list[Path]:
    return sorted(
        p for p in directory.glob("*.json")
        if not p.name.endswith(".meta.json") and not p.name.endswith(".expected.json")
    )


def meta_path_for(reply_path: Path) -> Path:
    return reply_path.with_name(f"{reply_path.stem}.meta.json")


def request_expected_path_for(reply_path: Path) -> Path:
    return reply_path.with_name(f"{reply_path.stem}.request.expected.json")


def daily_expected_path_for(reply_path: Path) -> Path:
    return reply_path.with_name(f"{reply_path.stem}.daily.expected.json")


def days_expected_path_for(reply_path: Path) -> Path:
    return reply_path.with_name(f"{reply_path.stem}.days.expected.json")


def hourly_expected_path_for(reply_path: Path) -> Path:
    return reply_path.with_name(f"{reply_path.stem}.hourly.expected.json")


def conditions_expected_path_for(reply_path: Path) -> Path:
    return reply_path.with_name(f"{reply_path.stem}.conditions.expected.json")


def document_expected_path_for(reply_path: Path) -> Path:
    return reply_path.with_name(f"{reply_path.stem}.document.expected.json")


def make_missing_model_variant(directory: Path = PARITY_DIR) -> Path:
    base_reply_path = directory / "smithers-2026-12-11.json"
    base_meta_path = meta_path_for(base_reply_path)

    reply = copy.deepcopy(json.loads(base_reply_path.read_text()))
    hourly = reply.get("hourly", {})
    for key in list(hourly.keys()):
        if key.endswith("_ukmo_seamless"):
            del hourly[key]
        elif key.endswith("_jma_seamless"):
            hourly[key] = [None] * len(hourly[key])

    hourly_units = reply.get("hourly_units")
    if isinstance(hourly_units, dict):
        for key in list(hourly_units.keys()):
            if key.endswith("_ukmo_seamless"):
                del hourly_units[key]

    out_reply = directory / "smithers-missing-model.json"
    out_meta = meta_path_for(out_reply)
    out_reply.write_text(json.dumps(reply, indent=2) + "\n")
    out_meta.write_text(base_meta_path.read_text())
    return out_reply


def make_gappy_variant(directory: Path = PARITY_DIR) -> Path:
    base_reply_path = directory / "smithers-2026-12-11.json"
    base_meta_path = meta_path_for(base_reply_path)

    reply = copy.deepcopy(json.loads(base_reply_path.read_text()))
    hourly = reply.get("hourly", {})
    null_indices = (30, 31, 32, 54, 55)
    for key, values in hourly.items():
        if key.endswith("_ecmwf_ifs") and isinstance(values, list):
            for idx in null_indices:
                values[idx] = None

    out_reply = directory / "smithers-gappy.json"
    out_meta = meta_path_for(out_reply)
    out_reply.write_text(_dump_compact(reply))
    out_meta.write_text(base_meta_path.read_text())
    return out_reply


# Sample documents for places outside BC: the Smithers reply with its hours relabelled to start at the
# place's own day. The numbers are not a forecast for either city; they test the day and the US rules.
ABROAD = {
    "sample-new-york-spring": {"name": "New York (sample)", "lat": "40.71", "lon": "-74.01",
                               "timezone": "America/New_York", "issued_at": "2026-03-06T15:00:00Z"},
    "sample-london-autumn": {"name": "London (sample)", "lat": "51.51", "lon": "-0.13",
                             "timezone": "Europe/London", "issued_at": "2026-10-23T09:00:00Z"},
}


def zone_from(meta: dict) -> str | None:
    return placeday.zone_of({"id": "point", "timezone": meta.get("timezone", "America/Vancouver")})


def make_abroad_variants(directory: Path = PARITY_DIR) -> list[Path]:
    base = json.loads((directory / "smithers-2026-12-11.json").read_text())
    runs = json.loads((directory / "smithers-2026-12-11.meta.json").read_text())["runs"]
    out = []
    for stem, place in ABROAD.items():
        issued = dt.datetime.fromisoformat(place["issued_at"]).replace(tzinfo=None)
        issue = placeday.date_at(issued, place["timezone"])
        start = placeday.start_of(issue, place["timezone"])
        end = placeday.start_of(issue + dt.timedelta(days=15), place["timezone"])
        n = (end - start) // placeday.HOUR + 1
        old = base["hourly"]["time"]
        hourly = {k: [v[i % len(old)] for i in range(n)] for k, v in base["hourly"].items() if k != "time"}
        times = [(start + i * placeday.HOUR).strftime("%Y-%m-%dT%H:%M") for i in range(n)]
        reply = {**base, "latitude": float(place["lat"]), "longitude": float(place["lon"]),
                 "hourly": {"time": times, **hourly}}
        run = int(issued.replace(hour=0, tzinfo=dt.timezone.utc).timestamp())
        path = directory / f"{stem}.json"
        path.write_text(_dump_compact(reply))
        meta = {**place, "issue_date": issue.isoformat(), "runs": {m: run for m in runs},
                "sky_breaks_k": {"1": 2, "2": 2, "3": 2}}
        meta_path_for(path).write_text(json.dumps(meta, indent=2) + "\n")
        out.append(path)
    return out


def build_request_expected(reply: dict, meta: dict, cfg: dict) -> dict:
    issue_date = dt.date.fromisoformat(meta["issue_date"])
    url = om.point_url(meta["lat"], meta["lon"], issue_date, om.point_models(cfg), zone_from(meta))
    sources = om.split_point_reply(reply, models_by_source(cfg))
    return {"url": url, "sources": sources}


def _num_or_none(v) -> float | None:
    return None if pd.isna(v) else float(v)


def _daily_rows(df: pd.DataFrame) -> list[dict]:
    rows: list[dict] = []
    for date_key, row in df.sort_index().iterrows():
        rows.append({
            "date": date_key.isoformat(),
            "tmax": _num_or_none(row["tmax"]),
            "tmin": _num_or_none(row["tmin"]),
            "pcp": _num_or_none(row["pcp"]),
        })
    return rows


def build_daily_expected(reply: dict, cfg: dict, zone: str | None = None) -> dict:
    sources = om.split_point_reply(reply, models_by_source(cfg))
    out: dict[str, dict] = {}
    for source_id, series in sources.items():
        time = series["time"]
        temp = series["temperature_2m"]
        precip = series.get("precipitation")
        default_df = dy.hourly_to_daily(time, temp, precip, hour_ending_rain=False, zone=zone)
        hour_ending_df = dy.hourly_to_daily(time, temp, precip, hour_ending_rain=True, zone=zone)
        out[source_id] = {
            "default": _daily_rows(default_df),
            "hour_ending": _daily_rows(hour_ending_df),
        }
    return out


def build_days_expected(reply: dict, meta: dict, cfg: dict) -> dict:
    issued_at = dt.datetime.fromisoformat(meta["issued_at"])
    now_unix = int(issued_at.timestamp())
    runs = meta.get("runs") or {}
    sources = om.split_point_reply(reply, models_by_source(cfg))
    pulls: dict[str, dict] = {}
    for source_id, series in sources.items():
        daily_df = dy.hourly_to_daily(
            series["time"],
            series["temperature_2m"],
            series.get("precipitation"),
            hour_ending_rain=False,
            zone=zone_from(meta),
        )
        pulls[source_id] = {
            "daily": daily_df,
            "run_unix": int(runs.get(source_id, now_unix)),
            "fetched_unix": now_unix,
        }
    place = publish.as_plain({
        "id": "point",
        "name": meta.get("name", "Smithers"),
        "lat": float(meta["lat"]),
        "lon": float(meta["lon"]),
        "elevation_m": reply.get("elevation"),
        "timezone": meta.get("timezone", "America/Vancouver"),
    })
    doc = publish.build(place, cfg, {}, pulls, None, now_unix)
    return {
        "days": doc["days"],
        "sources": doc["sources"],
        "newest_run_at": doc["newest_run_at"],
    }


def build_hourly_expected(reply: dict, meta: dict, cfg: dict, now_block: dict | None = None) -> dict:
    issued_at = dt.datetime.fromisoformat(meta["issued_at"])
    now_unix = int(issued_at.timestamp())
    issue_date = dt.date.fromisoformat(meta["issue_date"])
    runs = meta.get("runs") or {}
    split = om.split_point_reply(reply, models_by_source(cfg))

    out: dict[str, dict] = {}
    for source_id, series in split.items():
        src = {
            "run_unix": int(runs.get(source_id, now_unix)),
            "temp": nowcast._series(series, "temperature_2m"),
            "precip": nowcast._series(series, "precipitation"),
        }
        for key, var in nowcast.EXTRA_SERIES.items():
            src[key] = nowcast._series(series, var)
        out[source_id] = src

    newest = max((s["run_unix"] for s in out.values()), default=None)
    sources = {
        m: s for m, s in out.items()
        if newest is not None and newest - s["run_unix"] <= nowcast.LATE_RUN_H * 3600
    }

    days = build_days_expected(reply, meta, cfg)["days"]
    b = hr.build(sources, hr.PLAIN, {}, now_unix, issue_date, now_block, days,
                 us=is_us(meta.get("timezone")), zone=zone_from(meta))
    meta_fields = {"method": hr.PLAIN_METHOD, "verified": False}
    expected: dict = {
        "hourly": {"from": b["hourly"][0]["time"], "step_h": 1, **meta_fields, **hr._columns(b["hourly"])},
    }
    if b["blocks"]:
        expected["blocks"] = {
            "from": b["blocks"][0]["time"],
            "step_h": hr.BLOCK_H,
            **meta_fields,
            **hr._columns(b["blocks"]),
        }
    expected["today"] = b["today"]
    return expected


def _build_pulls(reply: dict, meta: dict, cfg: dict) -> tuple[int, dict[str, dict]]:
    issued_at = dt.datetime.fromisoformat(meta["issued_at"])
    now_unix = int(issued_at.timestamp())
    runs = meta.get("runs") or {}
    sources = om.split_point_reply(reply, models_by_source(cfg))
    pulls: dict[str, dict] = {}
    for source_id, series in sources.items():
        daily_df = dy.hourly_to_daily(
            series["time"],
            series["temperature_2m"],
            series.get("precipitation"),
            hour_ending_rain=False,
            zone=zone_from(meta),
        )
        pulls[source_id] = {
            "daily": daily_df,
            "run_unix": int(runs.get(source_id, now_unix)),
            "fetched_unix": now_unix,
        }
    return now_unix, pulls


def _build_hourly_sources(reply: dict, meta: dict, cfg: dict, now_unix: int) -> dict[str, dict]:
    runs = meta.get("runs") or {}
    split = om.split_point_reply(reply, models_by_source(cfg))
    out: dict[str, dict] = {}
    for source_id, series in split.items():
        src = {
            "run_unix": int(runs.get(source_id, now_unix)),
            "temp": nowcast._series(series, "temperature_2m"),
            "precip": nowcast._series(series, "precipitation"),
        }
        for key, var in nowcast.EXTRA_SERIES.items():
            src[key] = nowcast._series(series, var)
        out[source_id] = src
    newest = max((s["run_unix"] for s in out.values()), default=None)
    return {
        m: s for m, s in out.items()
        if newest is not None and newest - s["run_unix"] <= nowcast.LATE_RUN_H * 3600
    }


def _day_condition_summary(day: dict) -> dict:
    return {
        k: day[k]
        for k in ("day", "date", "condition", "snow_share", "sky_breaks")
        if k in day
    }


def build_conditions_expected(reply: dict, meta: dict, cfg: dict) -> dict:
    now_unix, pulls = _build_pulls(reply, meta, cfg)
    sources = _build_hourly_sources(reply, meta, cfg, now_unix)
    lat = float(meta["lat"])
    lon = float(meta["lon"])
    base_place = {
        "id": "point",
        "name": meta.get("name", "Smithers"),
        "lat": lat,
        "lon": lon,
        "elevation_m": reply.get("elevation"),
        "timezone": meta.get("timezone", "America/Vancouver"),
    }
    place_with_k = publish.as_plain(
        {**base_place, **({"sky_breaks_k": meta["sky_breaks_k"]} if meta.get("sky_breaks_k") else {})}
    )
    place_without_k = publish.as_plain(base_place)

    hourly_inputs = {"sources": sources, "hourly_scores": {}}
    doc = publish.build(place_with_k, cfg, {}, pulls, None, now_unix, hourly_inputs=hourly_inputs)
    doc_no_k = publish.build(place_without_k, cfg, {}, pulls, None, now_unix, hourly_inputs=hourly_inputs)

    models = cfg.get("deterministic_pool") or []
    sky_rows = []
    for d in doc["days"]:
        day = dt.date.fromisoformat(d["date"])
        n_brk, used = sky.breaks_count(sources, day, lat, lon, models, zone_from(meta))
        sky_rows.append({
            "day": d["day"],
            "date": d["date"],
            "daylit_hours": sky.daylit_hours(lat, lon, day),
            "local_day_hours": [nowcast.hour_key(t) for t in sky.local_day_times(lat, lon, day, zone=zone_from(meta))],
            "breaks_n": n_brk,
            "breaks_used": used,
        })

    return {
        "hourly": doc["hourly"]["condition"],
        "blocks": doc["blocks"]["condition"] if "blocks" in doc else None,
        "today": doc["today"]["condition"],
        "days": [_day_condition_summary(d) for d in doc["days"]],
        "days_without_k": [_day_condition_summary(d) for d in doc_no_k["days"]],
        "sky": sky_rows,
    }


def build_document_expected(reply: dict, meta: dict, cfg: dict) -> dict:
    now_unix, pulls = _build_pulls(reply, meta, cfg)
    sources = _build_hourly_sources(reply, meta, cfg, now_unix)
    place_in = {
        "id": "point",
        "name": meta.get("name", "Smithers"),
        "lat": float(meta["lat"]),
        "lon": float(meta["lon"]),
        "elevation_m": reply.get("elevation"),
        "timezone": meta.get("timezone", "America/Vancouver"),
    }
    if meta.get("sky_breaks_k"):
        place_in["sky_breaks_k"] = meta["sky_breaks_k"]
    place = publish.as_plain(place_in)
    hourly_inputs = {"sources": sources, "hourly_scores": {}}
    return publish.build(place, cfg, {}, pulls, None, now_unix, hourly_inputs=hourly_inputs)


def run_request(make_variants: bool = False, directory: Path = PARITY_DIR) -> list[Path]:
    if make_variants:
        make_missing_model_variant(directory)
        make_abroad_variants(directory)

    cfg = load_sources_config()
    written: list[Path] = []
    for reply_path in reply_files(directory):
        meta_path = meta_path_for(reply_path)
        reply = json.loads(reply_path.read_text())
        meta = json.loads(meta_path.read_text())
        expected = build_request_expected(reply, meta, cfg)
        out_path = request_expected_path_for(reply_path)
        out_path.write_text(_dump_compact(expected))
        written.append(out_path)
    return written


def run_daily(make_variants: bool = False, directory: Path = PARITY_DIR) -> list[Path]:
    if make_variants:
        make_gappy_variant(directory)

    cfg = load_sources_config()
    written: list[Path] = []
    for reply_path in reply_files(directory):
        reply = json.loads(reply_path.read_text())
        meta = json.loads(meta_path_for(reply_path).read_text())
        expected = build_daily_expected(reply, cfg, zone_from(meta))
        out_path = daily_expected_path_for(reply_path)
        out_path.write_text(_dump_compact(expected))
        written.append(out_path)
    return written


def run_days(directory: Path = PARITY_DIR) -> list[Path]:
    cfg = load_sources_config()
    written: list[Path] = []
    for reply_path in reply_files(directory):
        meta = json.loads(meta_path_for(reply_path).read_text())
        reply = json.loads(reply_path.read_text())
        expected = build_days_expected(reply, meta, cfg)
        out_path = days_expected_path_for(reply_path)
        out_path.write_text(_dump_compact(expected))
        written.append(out_path)
    return written


def run_hourly(directory: Path = PARITY_DIR) -> list[Path]:
    cfg = load_sources_config()
    written: list[Path] = []
    for reply_path in reply_files(directory):
        meta = json.loads(meta_path_for(reply_path).read_text())
        reply = json.loads(reply_path.read_text())
        expected = build_hourly_expected(reply, meta, cfg)
        out_path = hourly_expected_path_for(reply_path)
        out_path.write_text(_dump_compact(expected))
        written.append(out_path)
    return written


def run_conditions(directory: Path = PARITY_DIR) -> list[Path]:
    cfg = load_sources_config()
    written: list[Path] = []
    for reply_path in reply_files(directory):
        meta = json.loads(meta_path_for(reply_path).read_text())
        reply = json.loads(reply_path.read_text())
        expected = build_conditions_expected(reply, meta, cfg)
        out_path = conditions_expected_path_for(reply_path)
        out_path.write_text(_dump_compact(expected))
        written.append(out_path)
    return written


def run_document(directory: Path = PARITY_DIR) -> list[Path]:
    cfg = load_sources_config()
    written: list[Path] = []
    for reply_path in reply_files(directory):
        meta = json.loads(meta_path_for(reply_path).read_text())
        reply = json.loads(reply_path.read_text())
        expected = build_document_expected(reply, meta, cfg)
        out_path = document_expected_path_for(reply_path)
        out_path.write_text(_dump_compact(expected))
        written.append(out_path)
    return written


def build_now_expected(
    spec: dict,
    stations_dir: Path = STATIONS_DIR,
    parity_dir: Path = PARITY_DIR,
) -> dict:
    tag = spec["tag"]
    cid = spec["climate_id"]
    now_dt = dt.datetime.fromisoformat(NOW_FIXTURE_TIME.replace("Z", "+00:00"))
    now_unix = int(now_dt.timestamp())

    hourly_payload = json.loads((stations_dir / f"swob-{tag}-hourly.json").read_text())
    minute_payload = json.loads((stations_dir / f"swob-{tag}-minute.json").read_text())

    feats = [
        f for f in hourly_payload.get("features", []) or []
        if isinstance(f, dict) and isinstance(f.get("properties"), dict)
    ]
    feats = [
        f for f in feats
        if str(f["properties"].get("clim_id-value")) == cid
        and f["properties"].get("_is-minutely_obs-value") is not True
    ]
    newest = max(feats, key=lambda f: str(f["properties"].get("date_tm-value")))
    geometry = newest.get("geometry")

    mrecs = [
        f["properties"] for f in minute_payload.get("features", []) or []
        if isinstance(f, dict) and isinstance(f.get("properties"), dict)
    ]
    mrecs = [
        p for p in mrecs
        if str(p.get("clim_id-value")) == cid
        and p.get("_is-minutely_obs-value") is True
        and p.get("data_pvdr-value") == obs.ECCC_PROVIDER
        and obs._time(p) is not None
    ]
    minute = max(mrecs, key=obs._time) if mrecs else None

    place = {"lat": spec["lat"], "lon": spec["lon"]}
    station = {"network": "ECCC", "climate_id": cid, "name": spec["name"]}
    block = obs.build_now(
        [f["properties"] for f in feats],
        geometry,
        place,
        station,
        now_unix,
        minute,
        mrecs,
    )
    assert block is not None, f"build_now returned None for {tag}"

    sources: dict = {}
    if spec.get("forecast_reply"):
        cfg = load_sources_config()
        reply_path = parity_dir / spec["forecast_reply"]
        reply = json.loads(reply_path.read_text())
        meta = json.loads(meta_path_for(reply_path).read_text())
        sources = _build_hourly_sources(reply, meta, cfg, now_unix)

    return nowcast.with_condition(block, sources, now_unix)


def build_nearest_expected(stations_dir: Path = STATIONS_DIR) -> dict:
    raw = json.loads((stations_dir / "swob-stations-west.json").read_text())
    now_dt = dt.datetime.fromisoformat(NOW_FIXTURE_TIME.replace("Z", "+00:00"))
    doc = stations_script.stations_from_geomet(raw, now=int(now_dt.timestamp()))
    rows = doc["stations"]
    points: list[dict] = []
    for pt in BC_TEST_POINTS:
        best_station = None
        best_km = None
        for row in rows:
            km = obs.distance_km(pt["lat"], pt["lon"], row["lat"], row["lon"])
            if best_km is None or km < best_km or (km == best_km and row["id"] < best_station["id"]):
                best_station = row
                best_km = km
        assert best_station is not None and best_km is not None
        points.append({
            "name": pt["name"],
            "lat": pt["lat"],
            "lon": pt["lon"],
            "station_id": best_station["id"],
            "station_name": best_station["name"],
            "distance_km": round(best_km, 3),
            "within_max_km": best_km <= obs.MAX_KM,
        })
    return {
        "max_km": obs.MAX_KM,
        "station_count": len(rows),
        "points": points,
    }


def run_now(stations_dir: Path = STATIONS_DIR, parity_dir: Path = PARITY_DIR) -> list[Path]:
    written: list[Path] = []
    for spec in NOW_FIXTURES:
        expected = build_now_expected(spec, stations_dir=stations_dir, parity_dir=parity_dir)
        out_path = stations_dir / f"{spec['tag']}.now.expected.json"
        out_path.write_text(_dump_compact(expected))
        written.append(out_path)
        if spec.get("forecast_reply"):  # today with that station: its rain so far plus the hours after it
            reply_path = parity_dir / spec["forecast_reply"]
            meta = json.loads(meta_path_for(reply_path).read_text())
            reply = json.loads(reply_path.read_text())
            for key, values in reply["hourly"].items():
                if key.startswith("precipitation"):  # SAMPLE rain, a different amount every hour (that day was dry)
                    reply["hourly"][key] = [(i % 24 + 1) / 5 for i in range(len(values))]
            today = build_hourly_expected(reply, {**meta, "issued_at": NOW_FIXTURE_TIME},
                                          load_sources_config(), expected)["today"]
            out_path = stations_dir / f"{spec['tag']}.today.expected.json"
            out_path.write_text(_dump_compact(today))
            written.append(out_path)

    nearest_expected = build_nearest_expected(stations_dir=stations_dir)
    nearest_path = stations_dir / "stations.nearest.expected.json"
    nearest_path.write_text(_dump_compact(nearest_expected))
    written.append(nearest_path)
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate parity fixtures and expected outputs.")
    sub = ap.add_subparsers(dest="command", required=True)

    req = sub.add_parser("request", help="Generate .request.expected.json for parity replies.")
    req.add_argument(
        "--make-variants",
        action="store_true",
        help="Also generate derived reply variants (e.g. smithers-missing-model.json).",
    )

    daily = sub.add_parser("daily", help="Generate .daily.expected.json for parity replies.")
    daily.add_argument(
        "--make-variants",
        action="store_true",
        help="Also generate derived reply variants (e.g. smithers-gappy.json).",
    )

    sub.add_parser("days", help="Generate .days.expected.json for parity replies.")
    sub.add_parser("hourly", help="Generate .hourly.expected.json for parity replies.")
    sub.add_parser("conditions", help="Generate .conditions.expected.json for parity replies.")
    sub.add_parser("document", help="Generate .document.expected.json for parity replies.")
    sub.add_parser("now", help="Generate .now.expected.json and stations.nearest.expected.json.")

    args = ap.parse_args(argv)
    if args.command == "request":
        written = run_request(make_variants=args.make_variants)
        for p in written:
            print(f"wrote {p.relative_to(ROOT)}")
        return 0
    if args.command == "daily":
        written = run_daily(make_variants=args.make_variants)
        for p in written:
            print(f"wrote {p.relative_to(ROOT)}")
        return 0
    if args.command == "days":
        written = run_days()
        for p in written:
            print(f"wrote {p.relative_to(ROOT)}")
        return 0
    if args.command == "hourly":
        written = run_hourly()
        for p in written:
            print(f"wrote {p.relative_to(ROOT)}")
        return 0
    if args.command == "conditions":
        written = run_conditions()
        for p in written:
            print(f"wrote {p.relative_to(ROOT)}")
        return 0
    if args.command == "document":
        written = run_document()
        for p in written:
            print(f"wrote {p.relative_to(ROOT)}")
        return 0
    if args.command == "now":
        written = run_now()
        for p in written:
            print(f"wrote {p.relative_to(ROOT)}")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
