"""How far the station we score at is from the town itself: BC's open air-quality stations (OGL-BC) beside the ECCC
truth station, daily high and low over the climate day (06 to 06 UTC), and our published day 1 forecast at both.

  uv run python backend/scripts/town_stations.py <TEMP_MEAN.csv.gz>   (in a clone that has origin/data)
"""
import io
import subprocess
import sys

import numpy as np
import pandas as pd

PAIRS = {"squamish": ["E304570"], "burnaby": ["E207418", "0310177"], "victoria": ["E231866"], "vancouver": ["E316370"],
         "kitimat": ["E223615", "E216670"], "terrace": ["E300350"], "mk-bay-marina": ["E282711"]}


def show(*a):
    return subprocess.run(["git", "show", *a], capture_output=True, text=True).stdout


def main() -> None:
    d = pd.read_csv(sys.argv[1], dtype={"EMS_ID": str}, low_memory=False)
    print(list(d.columns), len(d))
    want = {x for v in PAIRS.values() for x in v}
    d = d[d.EMS_ID.isin(want)]
    t = pd.to_datetime(d["DATE_PST"]) + pd.Timedelta(hours=8)          # hour-ending PST to UTC
    d = d.assign(day=(t - pd.Timedelta(hours=7)).dt.floor("D"), v=pd.to_numeric(d["REPORTED_VALUE"] if "REPORTED_VALUE" in d else d["RAW_VALUE"], errors="coerce"))
    g = d.dropna(subset=["v"]).groupby(["EMS_ID", "day"]).v.agg(["max", "min", "count"])
    g = g[g["count"] >= 22]
    import json
    for p, ids in PAIRS.items():
        place = json.loads(open("config/places.json").read())
        place = {x["id"]: x for x in place.get("places", place)}[p]
        cid = (place.get("truth") or {}).get("climate_id")
        live = pd.read_csv(io.StringIO(show(f"origin/data:{p}/live_consensus.csv")), parse_dates=["target_date"])
        live = live[live.lead == 1].drop_duplicates("target_date", keep="last").set_index("target_date")
        obs = pd.DataFrame()
        if cid:
            u = (f"https://api.weather.gc.ca/collections/climate-daily/items?f=json&limit=2000&CLIMATE_IDENTIFIER={cid}"
                 "&datetime=2024-09-01/2026-12-25&properties=LOCAL_DATE,MAX_TEMPERATURE,MIN_TEMPERATURE")
            f = [x["properties"] for x in json.loads(subprocess.run(["curl", "-s", "--compressed", u], capture_output=True).stdout)["features"]]
            obs = pd.DataFrame(f).assign(LOCAL_DATE=lambda x: pd.to_datetime(x.LOCAL_DATE)).drop_duplicates("LOCAL_DATE").set_index("LOCAL_DATE").astype(float)
        for i in ids:
            if i not in g.index.get_level_values(0):
                print(p, i, "no data"); continue
            s = g.loc[i]
            line = f"{p:14} {i} {s.index.min().date()} to {s.index.max().date()} {len(s)} days"
            for a, b, c, o in (("high", "max", "MAX_TEMPERATURE", "obs_high"), ("low", "min", "MIN_TEMPERATURE", "obs_low")):
                if len(obs):
                    z = (s[b] - obs[c]).dropna()
                    line += f" | {a}: town minus station {z.mean():+.2f}, usual gap {z.abs().mean():.2f} (n {len(z)})"
                e = (live[a] - s[b]).dropna()
                if len(e):
                    line += f", our day 1 at the town {e.abs().mean():.2f} lean {e.mean():+.2f} (n {len(e)})"
            print(line)


if __name__ == "__main__":
    main()
