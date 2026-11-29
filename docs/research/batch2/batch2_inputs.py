"""Fetch only missing inputs for the fixed-vintage comparison, one request at a time.

The 00 UTC runs are already stored on the data branch. The matched Previous Runs
download requests only the temperature fields needed for the tested card.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import eccc, openmeteo as om
from wxc.refresh import api_id


def save_json(path, fetch):
    if path.is_file():
        # Parsing catches an interrupted transfer saved by a different client.
        json.loads(path.read_text())
        print("cached", path.name)
        return
    data = fetch()
    partial = path.with_suffix(".partial")
    partial.write_text(json.dumps(data, separators=(",", ":")))
    partial.replace(path)
    print("saved", path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    dest = args.destination
    dest.mkdir(parents=True, exist_ok=True)
    place = next(p for p in json.loads((ROOT / "config/places.json").read_text())["places"]
                 if p["id"] == "kitimat")
    cfg = json.loads((ROOT / "config/sources.json").read_text())
    fields = ("temperature_2m",)
    models = ",".join(api_id(cfg, m) for m in cfg["deterministic_pool"])
    def url(model, start, end, leads):
        return om.previous_runs_url(place["lat"], place["lon"], place["elevation_m"],
                                    model, start, end, leads, variables=fields)
    save_json(dest / "daily_1064324.json", lambda: eccc.fetch_daily(
        place["truth"]["climate_id"], "2026-04-01", "2026-11-27"))
    try:
        save_json(dest / "ifs_boundary.json", lambda: om.get_json(
            url("ecmwf_ifs", "2025-09-30", "2025-10-02", [1]), tries=1))
        save_json(dest / "previous_combined.json", lambda: om.get_json(
            url(models, "2026-04-01", "2026-10-31", range(1, 8)), tries=1))
    finally:
        print(om.usage_summary())


if __name__ == "__main__":
    main()
