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
    and no shadow hourly variables): every catalogue place, a town blend, or a
    place marked light. Only stage1 places pull ensembles and shadow hourly."""
    return place.get("status") == "catalogue" or bool(place.get("town_blend")) or bool(place.get("light"))


def selected(requested=None, *, config=CONFIG):
    places = json.loads((config / "places.json").read_text())["places"]
    enabled = os.environ.get("PLACE_CATALOGUE") == "1"
    archive_path = config / "catalogue-archive.json"
    archives = json.loads(archive_path.read_text()) if enabled and archive_path.exists() else {}
    result = []
    for place in places:
        if requested and place["id"] != requested:
            continue
        if place.get("status") == "catalogue":
            if not enabled:
                continue
            if plain(place) and place.get("archive") != "pending":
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
