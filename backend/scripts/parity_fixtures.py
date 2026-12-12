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
from wxc import openmeteo as om  # noqa: E402
from wxc import publish  # noqa: E402
from wxc import refresh  # noqa: E402
from wxc import sky  # noqa: E402

PARITY_DIR = ROOT / "tests" / "fixtures" / "parity"
SOURCES_PATH = ROOT / "config" / "sources.json"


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


def build_request_expected(reply: dict, meta: dict, cfg: dict) -> dict:
    issue_date = dt.date.fromisoformat(meta["issue_date"])
    url = om.point_url(meta["lat"], meta["lon"], issue_date, om.point_models(cfg))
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


def build_daily_expected(reply: dict, cfg: dict) -> dict:
    sources = om.split_point_reply(reply, models_by_source(cfg))
    out: dict[str, dict] = {}
    for source_id, series in sources.items():
        time = series["time"]
        temp = series["temperature_2m"]
        precip = series.get("precipitation")
        default_df = dy.hourly_to_daily(time, temp, precip, hour_ending_rain=False)
        hour_ending_df = dy.hourly_to_daily(time, temp, precip, hour_ending_rain=True)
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
        "timezone": "America/Vancouver",
    })
    doc = publish.build(place, cfg, {}, pulls, None, now_unix)
    return {
        "days": doc["days"],
        "sources": doc["sources"],
        "newest_run_at": doc["newest_run_at"],
    }


def build_hourly_expected(reply: dict, meta: dict, cfg: dict) -> dict:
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
    b = hr.build(sources, hr.PLAIN, {}, now_unix, issue_date, None, days)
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
        "timezone": "America/Vancouver",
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
        n_brk, used = sky.breaks_count(sources, day, lat, lon, models)
        sky_rows.append({
            "day": d["day"],
            "date": d["date"],
            "daylit_hours": sky.daylit_hours(lat, lon, day),
            "local_day_hours": [nowcast.hour_key(t) for t in sky.local_day_times(lat, lon, day)],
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
        expected = build_daily_expected(reply, cfg)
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
    return 1


if __name__ == "__main__":
    sys.exit(main())
