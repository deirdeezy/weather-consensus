"""To-do #71, town blend: download the inputs once into the git-ignored
data/cache/terrace/. Run from the repo root:
    uv run python docs/research/terrace_station/town_fetch.py

- Open-Meteo Previous Runs at the Terrace town point (54.52167 N, 128.6075 W,
  81 m), temperature leads 1 to 7, 1 Nov 2025 to 2 Dec 2026: one call a model,
  paced by wxc.openmeteo (the airport-point copies come from
  `backend/scripts/backtest.py --place terrace --fetch`).
- ECCC Kitimat Forest Ave (1064324): climate-daily and climate-hourly (spot
  temperature on the hour) from 2022-09-01, and the last 30 days of
  swob-realtime hourly records (avg_air_temp_pst1hr: the hour's mean), to
  measure how far hourly values sit inside the true daily max and min.
- BC air E300350 (Terrace Skeena Middle School) year-to-date hourly CSV,
  Open Government Licence - British Columbia.
Files already present are not downloaded again.
"""
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from wxc import eccc  # noqa: E402
from wxc import openmeteo as om  # noqa: E402

D = ROOT / "data" / "cache" / "terrace"
TOWN = (54.52167, -128.6075, 81)
START, END = "2025-11-01", "2026-12-02"


def get(url):
    with urllib.request.urlopen(url, timeout=180) as r:
        return json.load(r)


def paged(url):
    feats = []
    while url:
        page = get(url)
        feats += page.get("features", [])
        url = next((l["href"] for l in page.get("links", []) if l.get("rel") == "next"), None)
    return {"type": "FeatureCollection", "features": feats}


def main():
    cfg = json.loads((ROOT / "config" / "sources.json").read_text())
    ids = cfg.get("docs_ids", {})
    (D / "prev_town").mkdir(parents=True, exist_ok=True)
    for m in cfg["deterministic_pool"]:
        path = D / "prev_town" / f"{m}.json"
        if not path.exists():
            url = om.previous_runs_url(*TOWN, ids.get(m, m), START, END, leads=range(1, 8),
                                       variables=("temperature_2m",))
            path.write_text(json.dumps(om.get_json(url)))
            print("saved", path.relative_to(ROOT))
    p = D / "forest_daily.json"
    if not p.exists():
        p.write_text(json.dumps(eccc.fetch_daily("1064324", "2022-09-01", "2026-12-03")))
    p = D / "forest_hourly.json"
    if not p.exists():
        q = {"f": "json", "CLIMATE_IDENTIFIER": "1064324", "datetime": "2022-09-01/2026-12-03T23:59:59",
             "limit": 10000, "properties": "UTC_DATE,LOCAL_DATE,TEMP"}
        p.write_text(json.dumps(paged(f"{eccc.BASE}/climate-hourly/items?" + urllib.parse.urlencode(q))))
    p = D / "forest_swob30.json"
    if not p.exists():
        q = {"f": "json", "clim_id-value": "1064324", "limit": 10000, "sortby": "date_tm-value",
             "properties": "date_tm-value,air_temp,avg_air_temp_pst1hr,max_air_temp_pst1hr,min_air_temp_pst1hr"}
        p.write_text(json.dumps(paged(f"{eccc.BASE}/swob-realtime/items?" + urllib.parse.urlencode(q))))
    p = D / "E300350.csv"
    if not p.exists():
        url = "ftp://ftp.env.gov.bc.ca/pub/outgoing/AIR/Hourly_Raw_Air_Data/Year_to_Date/STATION_DATA/E300350.csv"
        with urllib.request.urlopen(url, timeout=300) as r:
            p.write_bytes(r.read())
    print(om.usage_summary())


if __name__ == "__main__":
    main()
