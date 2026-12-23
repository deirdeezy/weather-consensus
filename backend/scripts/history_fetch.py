"""Every forecast value we publish, as each model forecast it 1, 2, 3 and 5 days ahead, and what the
station then measured. For testing track-record weights on wind, gusts, cloud, humidity, rain and snow.

    uv run python backend/scripts/history_fetch.py truth      # ECCC hourly and daily readings
    uv run python backend/scripts/history_fetch.py models     # Open-Meteo Previous Runs, days of work

Resumable: a file already there is skipped. Stays under Open-Meteo's free limits (600 a minute,
5,000 an hour, 10,000 a day; https://open-meteo.com/en/pricing) with room left for other jobs, and
waits for the next UTC day when the day's share is used.
"""
import datetime as dt
import gzip
import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(os.environ.get("WXC_ROOT", Path(__file__).resolve().parents[2]))
sys.path[:0] = [str(ROOT / "backend/scripts"), str(ROOT / "backend")]
import snow_depth as sd  # noqa: E402
from wxc import eccc, openmeteo as om  # noqa: E402

CACHE = Path(os.environ.get("WXC_HISTORY", ROOT / "data/cache/history"))
LEADS = (1, 2, 3, 5)
SPANS = [(dt.date(2025, 9, 1), dt.date(2026, 4, 30)), (dt.date(2024, 9, 1), dt.date(2025, 4, 30)),
         (dt.date(2026, 5, 1), dt.date(2026, 12, 20)), (dt.date(2025, 5, 1), dt.date(2025, 8, 31))]
GROUPS = {"air": ("wind_speed_10m", "relative_humidity_2m"),
          "sky": ("wind_gusts_10m", "cloud_cover"),
          "dir": ("wind_direction_10m",),
          "water": ("temperature_2m", "precipitation", "snowfall")}
BC = ["1068134", "1064324", "1026271", "1021830", "1018621", "1108395", "1100031", "1098941",
      "1126146", "1152105", "1163781", "1183001", "1192946"]
TOWN = "E300350"  # Terrace Skeena Middle School (BC Ministry of Environment), saved in bcenv/
TOWN_POINT = (54.52167, -128.6075, 81)
CANADA = ["1077498", "2101303", "3012206", "3031094", "4016566", "5023227", "6048262", "6158731",
          "6106001", "7025251", "8202251", "8403505", "2204101"]
DAY_SHARE, HOUR_SHARE = 8000.0, 4300.0
USAGE = CACHE / "usage.json"
WORKERS = 3  # Open-Meteo refuses more at once (429, "too many concurrent requests")
GATE = threading.Lock()


def points():
    path = CACHE / "stations.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(sd.eccc_get(f"{sd.ECCC}/climate-stations/items?f=json&limit=10000&skipGeometry=true")))
    meta = {f["properties"]["CLIMATE_IDENTIFIER"]: f["properties"] for f in json.loads(path.read_text())["features"]}
    return {TOWN: TOWN_POINT} | {c: sd.KITIMAT_POINT if c == sd.KITIMAT else sd.point_of(c, meta) for c in BC + CANADA}


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.write_bytes(gzip.compress(json.dumps(data).encode()))
    part.replace(path)


def wait_for(cost):
    while True:
        now = dt.datetime.now(dt.timezone.utc)
        spent = json.loads(USAGE.read_text()) if USAGE.exists() else {}
        hour, day = now.strftime("%Y-%m-%dT%H"), now.strftime("%Y-%m-%d")
        if sum(v for k, v in spent.items() if k.startswith(day)) + cost > DAY_SHARE:
            until = now.replace(hour=0, minute=2, second=0, microsecond=0) + dt.timedelta(days=1)
        elif spent.get(hour, 0) + cost > HOUR_SHARE:
            until = now.replace(minute=0, second=30, microsecond=0) + dt.timedelta(hours=1)
        else:
            spent[hour] = spent.get(hour, 0) + cost
            USAGE.write_text(json.dumps(spent))
            return
        print(f"share used, waiting until {until:%Y-%m-%d %H:%M} UTC", flush=True)
        while dt.datetime.now(dt.timezone.utc) < until:
            time.sleep(30)


def plan():
    for stations, groups in (([TOWN], ("air",)), (BC, ("air",)), ([TOWN], ("dir",)), (BC, ("dir",)), (BC, ("sky",)), (BC, ("water",)), (CANADA, ("air", "dir", "sky", "water"))):
        for c in stations:
            for g in groups:
                for span in SPANS:
                    for m in sd.POOL:
                        if g != "water" and m == "cma_grapes_global":
                            continue  # the archive has none of these for CMA
                        if fit := sd.model_span(m, span):
                            yield c, g, m, *fit, CACHE / "om" / c / f"{g}_{m}_{fit[0]}.json.gz"


def models():
    where, recent = points(), []
    todo = [p for p in plan() if not p[-1].exists()]
    cost = {p: sd.weighted_cost(len(GROUPS[p[1]]) * len(LEADS), p[3], p[4]) for p in todo}
    print(f"{len(todo)} calls, {sum(cost.values()):.0f} weighted", flush=True)

    def one(p):
        c, g, m, a, b, path = p
        with GATE:
            wait_for(cost[p])
            sd.throttle(recent, cost[p])
        url = om.previous_runs_url(*where[c], sd.DOCS_IDS.get(m, m), str(a), str(b), leads=LEADS, variables=GROUPS[g])
        for wait in (30, 60, 300, 900, 3600, None):
            try:
                with urllib.request.urlopen(url, timeout=240) as r:
                    data = json.load(r)
                break
            except Exception as e:  # refused or timed out: wait longer each time, then stop
                print(f"{path.name}: {e}; next try in {wait} s", flush=True)
                if wait is None:
                    raise
                time.sleep(wait)
        save(path, data)
        print(dt.datetime.now().strftime("%H:%M"), path.parent.name, path.name, flush=True)

    with ThreadPoolExecutor(WORKERS) as pool:
        for _ in pool.map(one, todo):
            pass
    print("done", flush=True)


def truth():
    points()
    first, last = min(a for a, _ in SPANS) - dt.timedelta(days=1), max(b for _, b in SPANS)
    fields = ("UTC_DATE", *sd.READING_FIELDS, "WEATHER_ENG_DESC")
    for c in BC + CANADA:
        path = CACHE / "eccc" / f"daily_{c}.json.gz"
        if not path.exists():
            save(path, sd.eccc_get(eccc.daily_url(c, str(first), str(last))))
        a = first
        while a < last:
            b = min(a + dt.timedelta(days=360), last)
            path = CACHE / "eccc" / f"hourly_{c}_{a}.json.gz"
            if not path.exists():
                q = {"f": "json", "CLIMATE_IDENTIFIER": c, "datetime": f"{a}T00:00:00/{b}T23:59:59", "limit": 10000,
                     "skipGeometry": "true", "sortby": "LOCAL_DATE", "properties": ",".join(fields)}
                d = sd.eccc_get(f"{sd.ECCC}/climate-hourly/items?" + urllib.parse.urlencode(q))
                save(path, d)
                print(c, a, len(d["features"]), d.get("numberMatched"), flush=True)
            a = b + dt.timedelta(days=1)
    print("done", flush=True)


if __name__ == "__main__":
    {"truth": truth, "models": models}[sys.argv[1]]()
