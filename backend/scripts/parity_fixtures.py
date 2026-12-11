"""Generate parity test fixtures and expected outputs for Python and Swift.

Run from the repo root:
    uv run python backend/scripts/parity_fixtures.py request --make-variants
    uv run python backend/scripts/parity_fixtures.py request
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import openmeteo as om  # noqa: E402
from wxc import refresh  # noqa: E402

PARITY_DIR = ROOT / "tests" / "fixtures" / "parity"
SOURCES_PATH = ROOT / "config" / "sources.json"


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


def build_request_expected(reply: dict, meta: dict, cfg: dict) -> dict:
    issue_date = dt.date.fromisoformat(meta["issue_date"])
    url = om.point_url(meta["lat"], meta["lon"], issue_date, om.point_models(cfg))
    sources = om.split_point_reply(reply, models_by_source(cfg))
    return {"url": url, "sources": sources}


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
        out_path.write_text(json.dumps(expected, indent=2) + "\n")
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

    args = ap.parse_args(argv)
    if args.command == "request":
        written = run_request(make_variants=args.make_variants)
        for p in written:
            print(f"wrote {p.relative_to(ROOT)}")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
