#!/usr/bin/env python3
"""Build data/cache/web_preview/ for offline preview of the Weather Consensus web app.

Copies web/ into data/cache/web_preview/app/, renames the bundled PreviewContent
JSON fixtures to their published place names (kitimat.json, terrace.json,
lakelse-lake.json, plus backtest/kitimat.json), and writes a matching places.json.

Usage:
    uv run python backend/scripts/web_preview.py
    python3 -m http.server -d data/cache/web_preview 8000
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = ROOT / "web"
PREVIEW_DIR = ROOT / "ios" / "WeatherConsensus" / "PreviewContent"
OUT_DIR = ROOT / "data" / "cache" / "web_preview"

# Map published place id -> preferred fixture filename in PreviewContent/
PLACE_FIXTURES = [
    ("kitimat", "preview-normals-kitimat-2026-11-29T1616Z.json"),
    ("terrace", "preview-terrace-2026-11-29T1948Z.json"),
    ("lakelse-lake", "preview-lakelse-lake-2026-12-01T1505Z.json"),
]


def build_preview(out_dir: Path = OUT_DIR) -> dict:
    if not WEB_DIR.is_dir():
        raise FileNotFoundError(f"Missing web directory: {WEB_DIR}")
    if not PREVIEW_DIR.is_dir():
        raise FileNotFoundError(f"Missing PreviewContent directory: {PREVIEW_DIR}")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    shutil.copytree(WEB_DIR, out_dir / "app")

    catalogue_places = []
    for place_id, fixture_name in PLACE_FIXTURES:
        src = PREVIEW_DIR / fixture_name
        if not src.is_file():
            continue
        dst = out_dir / f"{place_id}.json"
        shutil.copy2(src, dst)
        data = json.loads(src.read_text(encoding="utf-8"))
        place = data.get("place", {})
        catalogue_places.append({
            "id": place.get("id", place_id),
            "name": place.get("name", place_id),
            "lat": place.get("lat"),
            "lon": place.get("lon"),
            "timezone": place.get("timezone", "America/Vancouver"),
            "station_checked": bool(place.get("truth_station")),
        })

    backtest_src = PREVIEW_DIR / "preview-backtest-kitimat.json"
    if backtest_src.is_file():
        (out_dir / "backtest").mkdir(parents=True, exist_ok=True)
        shutil.copy2(backtest_src, out_dir / "backtest" / "kitimat.json")

    places_doc = {"version": 1, "places": catalogue_places}
    (out_dir / "places.json").write_text(
        json.dumps(places_doc, indent=2) + "\n", encoding="utf-8"
    )
    return places_doc


def main() -> int:
    doc = build_preview()
    names = ", ".join(p["name"] for p in doc["places"])
    print(f"Built {OUT_DIR.relative_to(ROOT)} with app/ and {len(doc['places'])} places ({names}).")
    print(f"Preview: python3 -m http.server -d {OUT_DIR.relative_to(ROOT)} 8000")
    print("Open:    localhost:8000/app/?now=2026-11-29T16:30:00Z")
    return 0


if __name__ == "__main__":
    sys.exit(main())
