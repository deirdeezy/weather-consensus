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
from wxc.marine.channel import AREA, CREDITS, FIELDS, MODELS, blend, model_grid, parse_buoy, parse_official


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


def publish(state_dir, output, *, area=AREA, now=None, read_url=read, get=om.get_json):
    now = int(time.time()) if now is None else now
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
            if clock and (value[clock] > now or old and value[clock] < old[clock]):
                raise ValueError("Source clock regressed or is in the future")
        except (OSError, ValueError, RuntimeError, TypeError, IndexError, KeyError, AttributeError) as exc:
            print(f"Marine {name} unavailable ({type(exc).__name__})", file=sys.stderr)
            return old, False
        if value != old:
            write(path, value)
        return value, True

    def official(_):
        url = "https://api.weather.gc.ca/collections/marineweather-realtime/items/" + area["site"] + "?f=json"
        return parse_official(json.loads(read_url(url)), area, now)

    bulletin, checked = update("official", official, clock="updated")
    if bulletin and not checked:
        bulletin = dict(bulletin, complete=False)
    station = area["buoy"]
    buoy, _ = update("buoy-" + station, lambda _: parse_buoy(
        read_url(f"https://www.ndbc.noaa.gov/data/realtime2/{station}.txt"), station), clock="observed")

    def grid(model, old):
        meta = get(om.meta_url(MODELS[model]), tries=1)
        run = int(meta["last_run_initialisation_time"])
        if old and old["run"] >= run:
            return old
        if not 0 <= now - run <= 18 * 3600 or meta["last_run_availability_time"] > now:
            raise ValueError("No fresh, available run")
        query = urlencode({"latitude": area["lat"], "longitude": area["lon"], "hourly": ",".join(FIELDS),
                           "models": model, "forecast_days": 4, "cell_selection": "nearest",
                           "elevation": "nan", "timeformat": "unixtime"})
        return model_grid(get(f"{om.FORECAST}?{query}", tries=1), model, run, area)

    grids = [update(model, lambda old: grid(model, old))[0] for model in MODELS]
    doc = {"version": 1, "area": area["id"], "published": now, "official": bulletin, "buoy": buoy,
           "model": blend([g for g in grids if g], now),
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
