"""Named forecast points used by all three scheduled jobs."""
import json
import os
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[2] / "config"
UNVERIFIED = "local track record unavailable"


def plain(place):
    return place.get("status") == "catalogue" and not place.get("truth")


def refresh_plain(place):
    """Refreshed like a plain place (deterministic sources only, no ensembles
    and no shadow hourly variables): a plain place, or a town blend, whose
    only scored values are the daily highs and lows of days 1 to 7 (to-do #71)."""
    return plain(place) or bool(place.get("town_blend"))


def selected(requested=None, *, config=CONFIG):
    places = json.loads((config / "places.json").read_text())["places"]
    enabled = os.environ.get("PLACE_CATALOGUE") == "1"
    archives = json.loads((config / "catalogue-archive.json").read_text()) if enabled else {}
    result = []
    for place in places:
        if requested and place["id"] != requested:
            continue
        if place.get("status") == "catalogue":
            if not enabled:
                continue
            record = archives.get(place["id"], {})
            point = [place[k] for k in ("lat", "lon", "elevation_m")]
            if record.get("start") != "2024-01-01" or record.get("point") != point:
                raise ValueError(f"{place['id']} needs a verified archive for its forecast point")
        elif not requested and place.get("status") != "stage1":
            continue
        result.append(place)
    if not result:
        raise ValueError(f"unknown or disabled place: {requested}")
    return result


def catalogue(places):
    return {"version": 1, "places": [
        {**{k: p[k] for k in ("id", "name", "lat", "lon", "timezone")},
         "station_checked": bool(p.get("truth"))} for p in places]}
