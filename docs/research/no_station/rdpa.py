"""Extract final CaPA/RDPA 24 h to 06 UTC, at the nearest grid cell in each Canadian site."""
import csv
from datetime import timedelta
import math
import re
import time
from urllib import parse, request

import pandas as pd
from study import CACHE, START, END, STATIONS

LAYER = "RDPA.24F_PR"


def main():
    path = CACHE / "rdpa.csv"
    done = set()
    if path.exists():
        with path.open() as src:
            done = {(r["station"],r["date"]) for r in csv.DictReader(src)}
    with path.open("a") as out:
        writer = csv.writer(out)
        if not done:
            writer.writerow(["station","date","pcp","grid_lon","grid_lat"])
        for s in STATIONS:
            if s.id.startswith("US"):
                continue
            for day in pd.date_range(START, END):
                date = str(day.date())
                if (s.id,date) in done:
                    continue
                end = str((day + timedelta(days=1)).date())+"T06:00:00Z"
                bbox = f"{s.lat-.01},{s.lon-.01},{s.lat+.01},{s.lon+.01}"
                params = dict(service="WMS", version="1.3.0", request="GetFeatureInfo", layers=LAYER,
                              query_layers=LAYER, crs="EPSG:4326", bbox=bbox, width=3, height=3, i=1, j=1,
                              info_format="text/plain", time=end, styles="", format="image/png")
                url = "https://geo.weather.gc.ca/geomet?"+parse.urlencode(params)
                for attempt in range(4):
                    try:
                        with request.urlopen(url,timeout=30) as r:
                            data = dict(re.findall(r"^\s*(x|y|value_0) = '([^']+)'",r.read().decode(),re.M))
                        value,lon,lat = (float(data[k]) for k in ("value_0","x","y"))
                        if not (math.isfinite(value) and 0<=value and abs(lon-s.lon)<.2 and abs(lat-s.lat)<.1):
                            raise ValueError(f"RDPA value or location outside grid cell at {s.id} {date}")
                        break
                    except (OSError,KeyError):
                        if attempt==3:
                            raise
                        time.sleep(2**attempt)
                writer.writerow([s.id,date,value,lon,lat])
                out.flush()
            print(s.id, flush=True)


if __name__ == "__main__":
    main()
