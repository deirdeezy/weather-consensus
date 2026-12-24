"""Publish isolated marine-v1 files. No land inputs, credentials or deployment."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import openmeteo as om
from wxc.obs import USER_AGENT
from wxc.marine.channel import AREA, CREDITS, FIELDS, MODELS, blend, combine, covers, loses_wind, model_grid, parse_buoy, parse_official
from wxc.marine import wind_adjust
from wxc.refresh import AVAILABLE_WAIT_S

WIND_FIX = ROOT / "config/marine/douglas-channel-wind-fix.json"


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        try:
            output.write(json.dumps(data, separators=(",", ":"), allow_nan=False).encode())
            output.close()
            os.replace(output.name, path)
        finally:
            Path(output.name).unlink(missing_ok=True)


def read(url):
    if url.startswith("https://api.weather.gc.ca/"):
        time.sleep(2)  # also separates the first request from the preceding land job
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=20) as response:
        if response.url != url:
            raise ValueError("Unexpected source redirect")
        return response.read().decode()


# ECCC's GeoMet OGC API answers from more than one server. The same bulletin can come back with lastUpdated a few
# seconds apart (data branch, 4 to 5 Dec 2026: 23:01:45 then 23:01:48, 17:39:16 then 17:39:17, 09:34:00 then
# 09:34:02 UTC). Stamps at most this far apart are copies of one bulletin: in the saved history (4 to 24 Dec 2026)
# no new bulletin came less than 511 seconds after the last. So neither copy clears a warning by leaving it out.
MIRROR_SKEW_S = 60
# Tries per hourly job, spaced out so a later try can reach another server. MSC open data usage policy
# (https://eccc-msc.github.io/open-data/usage-policy/readme_en/, read 5 Dec 2026): contact MSC at 86,400 requests
# a day or more. This is at most 3 an hour.
OFFICIAL_TRIES = 3
OFFICIAL_PAUSE_S = 10
FAILURES = (OSError, ValueError, RuntimeError, TypeError, IndexError, KeyError, AttributeError)


def same_bulletin(new, old):
    return all(new[k] == old.get(k) for k in ("site", "complete", "products", "events"))


def publish(state_dir, output, *, area=AREA, now=None, read_url=read, get=om.get_json, sleep=time.sleep):
    current = (lambda: int(time.time())) if now is None else (lambda: now)
    state = state_dir / area["id"]

    def update(name, obtain, clock=None):
        path = state / (name + ".json")
        old = None
        try:
            old = json.loads(path.read_bytes())
        except (FileNotFoundError, ValueError):
            pass
        try:
            value = obtain(old)
            if clock:
                fetched = current()
                if value[clock] > fetched + MIRROR_SKEW_S or old and value[clock] < old[clock]:
                    raise ValueError("Source clock regressed or is in the future")
        except FAILURES as exc:
            print(f"Marine {name} unavailable ({type(exc).__name__})", file=sys.stderr)
            return old, False
        if value != old:
            write(path, value)
        return value, True

    def official(old):
        url = "https://api.weather.gc.ca/collections/marineweather-realtime/items/" + area["site"] + "?f=json"
        readings = []  # this hour's readings that could not be trusted as the whole warning list
        for attempt in range(1, OFFICIAL_TRIES + 1):
            try:
                raw = read_url(url)
                fetched = current()
                value = parse_official(json.loads(raw), area, fetched, readings[-1] if readings else old)
                if value["updated"] > fetched + MIRROR_SKEW_S:
                    raise ValueError("Source clock is in the future")
                if old and value["updated"] < old["updated"]:
                    if old["updated"] - value["updated"] > MIRROR_SKEW_S or (
                            old["complete"] and not same_bulletin(value, old)):
                        raise ValueError("Source clock regressed")
                # Clears a warning only as a newer bulletin, or as a copy of the same one that accounts for it.
                if value["complete"] and all(
                        value["updated"] - r["updated"] > MIRROR_SKEW_S or
                        r["updated"] - value["updated"] <= MIRROR_SKEW_S and covers(value, r)
                        for r in readings + ([old] if old else [])):
                    if old:
                        value["updated"] = max(value["updated"], old["updated"])
                    return value
                readings.append(value)
                raise ValueError("No whole, up-to-date warning list")
            except FAILURES as exc:
                print(f"Marine official try {attempt}/{OFFICIAL_TRIES} failed ({type(exc).__name__}: {exc})",
                      file=sys.stderr)
                if attempt == OFFICIAL_TRIES:
                    if readings:
                        return combine(readings, old)
                    raise
                sleep(OFFICIAL_PAUSE_S)

    # After a failed check the last verified bulletin stays as it was, with its own `checked` time: the app
    # treats it as current for 90 minutes after that check (as the land alerts do), then says "not checked since".
    bulletin, _ = update("official", official)
    station = area["buoy"]
    buoy, _ = update("buoy-" + station, lambda _: parse_buoy(
        read_url(f"https://www.ndbc.noaa.gov/data/realtime2/{station}.txt"), station), clock="observed")

    def grid(model, old):
        meta = get(om.meta_url(MODELS[model]), tries=1)
        checked = current()
        run = int(meta["last_run_initialisation_time"])
        if old and old["run"] >= run:
            gaps = any(r["time"] + 3600 > checked and (r["wind"] is None or r["gust"] is None) for r in old["hours"])
            if old["run"] > run or not gaps:
                return old  # a run saved with gaps is asked for again: the missing hours may have arrived
        if checked - meta["last_run_availability_time"] < AVAILABLE_WAIT_S:
            if old and 0 <= checked - old["run"] <= 18 * 3600:
                return old
            raise ValueError("No fresh, available run")
        if not 0 <= checked - run <= 18 * 3600:
            raise ValueError("No fresh, available run")
        query = urlencode({"latitude": area["lat"], "longitude": area["lon"], "hourly": ",".join(FIELDS),
                           "models": model, "forecast_days": 4, "cell_selection": "nearest",
                           "elevation": "nan", "timeformat": "unixtime"})
        new = model_grid(get(f"{om.FORECAST}?{query}", tries=1), model, run, area)
        if loses_wind(new, old, checked):
            raise ValueError("Run is missing wind")  # keep the saved run and ask again next hour
        return new

    grids = [update(model, lambda old: grid(model, old))[0] for model in MODELS]
    fix = wind_adjust.load(WIND_FIX)
    adjusted_grids = [wind_adjust.adjust_grid(g, fix) for g in grids if g]
    published_at = current()
    model_block = blend(adjusted_grids, published_at)
    active_grids = model_block["grids"]
    model_block["wind_fix"] = {
        "adjusted": bool(active_grids) and all(bool(g.get("wind_adjusted")) for g in active_grids),
        "buoy": area["buoy"],
        "fit_end": fix.get("fit_end") if isinstance(fix, dict) and isinstance(fix.get("fit_end"), str) else None,
    }
    doc = {"version": 1, "area": area["id"], "published": published_at, "official": bulletin, "buoy": buoy,
           "model": model_block,
           "tides": {"station": area["tide_station"], "mode": "linkOnly", "datum": "Chart Datum"},
           "credits": [{"text": t, "url": u, "licence": lic} for t, u, lic in CREDITS]}
    write(state / "published.json", doc)
    write(output / (area["id"] + ".json"), doc)
    return doc


def restore(state_dir, output, area=AREA):
    """Other Pages jobs replace the whole site. Carry forward the exact source clocks."""
    snapshot = state_dir / area["id"] / "published.json"
    doc = json.loads(snapshot.read_bytes())
    if doc.get("area") != area["id"] or doc.get("version") != 1:
        raise ValueError("Wrong marine snapshot")
    write(output / (area["id"] + ".json"), doc)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, default=ROOT / "data/cache/marine")
    parser.add_argument("--output", type=Path, default=ROOT / "public/marine")
    parser.add_argument("--restore", action="store_true", help="republish the saved file without network access")
    args = parser.parse_args()
    if args.restore:
        try:
            restore(args.state_dir, args.output)
        except FileNotFoundError:
            sys.exit("No saved marine snapshot to restore")
    else:
        publish(args.state_dir, args.output)
    print(om.usage_summary())
