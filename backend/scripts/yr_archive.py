"""Saves Yr's forecast (MET Norway Locationforecast 2.0, CC BY 4.0) for our places once a day, for the accuracy scoreboard.
"Data from MET Norway". Terms: https://docs.api.met.no/doc/TermsOfService (name the app in the User-Agent, at most 4 decimals,
no repeat before Expires). One request at a time.

  uv run python backend/scripts/yr_archive.py --out <folder> --agent "<app name/version contact page>"
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
URL = "https://api.met.no/weatherapi/locationforecast/2.0/complete?lat={lat:.4f}&lon={lon:.4f}&altitude={alt}"


def url(place: dict) -> str:
    return URL.format(lat=place["lat"], lon=place["lon"], alt=round(place.get("elevation_m") or 0))


def get(address: str, agent: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": agent}), timeout=30) as r:
        return r.read()


def save(places: list[dict], out: Path, agent: str, now: dt.datetime, fetch=get, pause: float = 1.0) -> dict:
    """One file a place and UTC day; a day already saved is not asked for again. A failure never stops the others."""
    if not agent.strip():
        raise ValueError("Yr's terms ask for the app's name in the User-Agent")
    done = {"saved": 0, "there": 0, "failed": 0}
    for p in places:
        path = out / p["id"] / f"{now:%Y%m%d}.json.gz"
        if path.exists():
            done["there"] += 1
            continue
        try:
            body = fetch(url(p), agent)
            if not json.loads(body)["properties"]["timeseries"]:
                raise ValueError("empty forecast")
        except Exception as e:
            done["failed"] += 1
            print(p["id"], str(e)[:120], flush=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            part = path.with_suffix(".part")
            part.write_bytes(gzip.compress(body))
            part.rename(path)
            done["saved"] += 1
        time.sleep(pause)
    return done


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--agent", required=True)
    a = ap.parse_args()
    places = json.loads((ROOT / "config" / "places.json").read_text())["places"]
    done = save(places, a.out, a.agent, dt.datetime.now(dt.timezone.utc))
    print(done)
    raise SystemExit(1 if done["failed"] else 0)


if __name__ == "__main__":
    main()
