"""Fetch the list of ECCC British Columbia SWOB stations from MSC GeoMet.

Run from the repo root (once a night from backend/ci/nightly.sh):
    uv run python backend/scripts/stations.py

Keeps only British Columbia stations run by ECCC itself (`data_provider == "MSC"`,
excluding NAV CANADA and partner networks; owner decision, docs/research/NOW_STATIONS.md).
Writes data/store/stations/bc.json only when at least MIN_STATIONS (50) stations
come back; otherwise leaves any existing file untouched and exits non-zero.
"""
from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import obs  # noqa: E402
from wxc.refresh import _write_json, iso  # noqa: E402

URL = "https://api.weather.gc.ca/collections/swob-stations/items?f=json&limit=2000"
PROVINCE = "British Columbia"
SOURCE = "GeoMet swob-stations"
VERSION = 1
MIN_STATIONS = 50
DEFAULT_OUT = ROOT / "data" / "store" / "stations" / "bc.json"


def _finite_float(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    f = float(value)
    return f if math.isfinite(f) else None


def display_name(name: str) -> str:
    """GeoMet names are upper case ("SMITHERS AIRPORT AUTO"); show them as
    "Smithers Airport Auto". Known acronyms stay upper case."""
    keep = {"BC", "UBC", "UBCO", "CS", "RCS", "AUT", "(AUT)"}

    def part(p: str) -> str:
        return p if p in keep or not p.isupper() else p[:1] + p[1:].lower()

    return " ".join("-".join(part(p) for p in w.split("-")) for w in name.split())


def stations_from_geomet(reply: dict, now: int | None = None) -> dict:
    """Extract BC ECCC (MSC) stations from a GeoMet swob-stations FeatureCollection."""
    now_unix = int(time.time() if now is None else now)
    features = reply.get("features") if isinstance(reply, dict) else None
    if not isinstance(features, list):
        features = []

    by_id: dict[str, dict] = {}
    for feat in features:
        if not isinstance(feat, dict):
            continue
        props = feat.get("properties")
        geom = feat.get("geometry")
        if not isinstance(props, dict) or not isinstance(geom, dict):
            continue
        if props.get("province_territory") != PROVINCE:
            continue
        if props.get("data_provider") != obs.ECCC_PROVIDER:
            continue
        raw_id = props.get("msc_id")
        if raw_id is None:
            continue
        station_id = str(raw_id).strip()
        if not station_id:
            continue
        coords = geom.get("coordinates")
        if not isinstance(coords, list) or len(coords) < 2:
            continue
        lon = _finite_float(coords[0])
        lat = _finite_float(coords[1])
        if lat is None or lon is None:
            continue
        elevation_m = _finite_float(coords[2]) if len(coords) >= 3 else None
        name = props.get("name")
        if not isinstance(name, str) or not name:
            continue
        network = props.get("dataset_network")
        if network is not None and not isinstance(network, str):
            network = str(network)
        by_id[station_id] = {
            "id": station_id,
            "name": display_name(name),
            "lat": lat,
            "lon": lon,
            "elevation_m": elevation_m,
            "network": network,
        }

    stations = [by_id[k] for k in sorted(by_id)]
    return {
        "version": VERSION,
        "source": SOURCE,
        "fetched_at": iso(now_unix),
        "stations": stations,
    }


def main(
    argv: list[str] | None = None,
    *,
    get=obs.get_json,
    now: int | None = None,
    echo=print,
) -> int:
    ap = argparse.ArgumentParser(description="Fetch BC ECCC SWOB stations from MSC GeoMet.")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output JSON path.")
    args = ap.parse_args(argv)

    try:
        reply = get(URL)
    except Exception as exc:
        echo(f"stations.py: failed to fetch {URL}: {exc}")
        return 1

    doc = stations_from_geomet(reply, now=now)
    count = len(doc["stations"])
    if count < MIN_STATIONS:
        echo(f"stations.py: only {count} BC MSC stations (minimum {MIN_STATIONS}); keeping existing file")
        return 1

    _write_json(args.out, doc)
    echo(f"stations.py: wrote {count} BC MSC stations to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
