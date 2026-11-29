"""Build compact daily replay inputs from the public archives. No network access."""
import argparse
import gzip
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import numpy as np
import pandas as pd
from fetch import FIELDS
from study import (AIR, CACHE, CONFIG, END, HERE, LEADS, MODELS, PAD, PILOT, PILOT_CACHE,
                   ROOT, START, TEST, STATIONS, TRANSFER, api_id, daily)

VARIABLES = ("tmax","tmin","pcp")
ANNUAL = "2025-11-01"
LAST = "2026-10-30"
CAT = ROOT / "data/cache/catalogue-20261129"


def save(frame, name):
    # Timestamp-independent compression makes the daily evidence byte-reproducible.
    with (HERE / (name+".csv.gz")).open("wb") as raw:
        with gzip.GzipFile(filename="",fileobj=raw,mode="wb",mtime=0) as stream:
            stream.write(frame.to_csv(index=False,float_format="%.8g",lineterminator="\n").encode())


def model_days(s):
    columns = {}
    def absorb(h, model, suffix=""):
        for k in FIELDS:
            if k+suffix in h:
                if (model,k) in columns:
                    raise ValueError(f"duplicate {s.id} {model} {k}")
                columns[model,k] = pd.Series(h[k+suffix],index=pd.to_datetime(h["time"]),dtype=float)
    old = TRANSFER / f"models_{s.id}.json"
    if s==PILOT[0]:
        for m in MODELS:
            absorb(json.loads((PILOT_CACHE / "prev" / (m+".json")).read_bytes())["hourly"],m)
    else:
        if old.exists():
            h = json.loads(old.read_bytes())["hourly"]
            for m in MODELS:
                absorb(h,m,"_"+api_id(CONFIG,m))
        for path in sorted(CACHE.glob(s.id+"-*.json.gz")):
            with gzip.open(path,"rt") as f:
                record = json.load(f)
            if "previous-runs-api." not in record["url"]:
                continue
            models = parse_qs(urlsplit(record["url"]).query)["models"][0].split(",")
            for m in MODELS:
                key = api_id(CONFIG,m)
                if key in models:
                    absorb(record["data"]["hourly"],m,"_"+key if len(models)>1 else "")
    start,end = (ANNUAL,"2026-10-31") if s==PILOT[0] else (START,PAD)
    idx = pd.date_range(start,end+" 23:00",freq="h")
    rows = []
    for m in MODELS:
        for lead in LEADS:
            t,p = [columns[m,f"{var}_previous_day{lead}"].loc[idx] for var in ("temperature_2m","precipitation")]
            # Preserve the shipped convention for precipitation-hour stamps.
            frame = daily.hourly_to_daily(idx,t.tolist(),p.tolist(),-s.start_utc)
            rows.append(frame.rename_axis("date").reset_index().assign(station=s.id,model=m,lead=lead))
    return pd.concat(rows,ignore_index=True)


def canadian(payload,station_id):
    if any(link.get("rel")=="next" for link in payload.get("links",[])):
        raise ValueError("incomplete ECCC response")
    rows = []
    for f in payload["features"]:
        p = f["properties"]
        if p.get("CLIMATE_IDENTIFIER")!=station_id:
            raise ValueError("incorrect ECCC station ID")
        obs = []
        for k in ("MAX_TEMPERATURE","MIN_TEMPERATURE","TOTAL_PRECIPITATION"):
            flag = (p.get(k+"_FLAG") or "").strip()
            obs.append(0 if k=="TOTAL_PRECIPITATION" and flag=="T" else p[k] if not flag else None)
        rows.append([p["LOCAL_DATE"][:10],*obs])
    return pd.DataFrame(rows,columns=["date",*VARIABLES])


def station(s):
    path = TRANSFER / f"truth_{s.id}.json"
    if path.exists():
        return canadian(json.loads(path.read_bytes()),s.id)
    with gzip.open(CACHE / (s.id+"-obs.json.gz"),"rt") as f:
        data = json.load(f)["data"]
    if not s.id.startswith("US"):
        return canadian(data,s.id)
    rows = {r["DATE"][:10]:r for r in data}
    old = TRANSFER / "truth_us.json"
    if old.exists():
        for r in json.loads(old.read_bytes()):
            if r["STATION"]==s.id and r["DATE"][:10] in rows:
                rows[r["DATE"][:10]].update(r)
    def value(row,k):
        flags = row.get(k+"_ATTRIBUTES","").split(",")
        if (len(flags)<3 or flags[1] or flags[2] not in {"1","d"}
                or (len(flags)>3 and flags[3] not in {"","0000","2400"})):
            return None
        return row.get(k)
    if any(r["STATION"]!=s.id for r in rows.values()):
        raise ValueError("incorrect US station")
    return pd.DataFrame([[d,*[value(r,k) for k in ("TMAX","TMIN","PRCP")]] for d,r in rows.items()],
                        columns=["date",*VARIABLES])


def air_days(directory, station_id):
    cols = ["DATE_PST","EMS_ID","TEMP_MEAN","TEMP_MEAN_UNITS"]
    df = pd.read_csv(directory / (station_id+".csv"),usecols=cols,low_memory=False)
    if set(df.EMS_ID)!={station_id} or set(df.TEMP_MEAN_UNITS.dropna())!={"°C"}:
        raise ValueError("unrecognised BC observation")
    stamp = df.DATE_PST.astype(str)
    hours = pd.to_numeric(stamp.str[11:13])
    if not hours.between(0,24).all():
        raise ValueError("invalid PST hour-ending stamp")
    utc = pd.to_datetime(stamp.str[:10])+pd.to_timedelta(hours+7,unit="h")
    frame = pd.DataFrame({"time":utc,"T":pd.to_numeric(df.TEMP_MEAN,errors="coerce")}).drop_duplicates()
    if frame.time.duplicated().any():
        raise ValueError("conflicting hourly proxy values")
    frame = frame.dropna(subset=["T"])
    # Require every hour, avoiding artificially narrow daily ranges from outages.
    result = daily.hourly_to_daily(frame.time.tolist(),frame["T"].where(frame["T"].between(-55,50)).tolist(),min_hours=24)
    return result.rename_axis("date").reset_index().assign(source=station_id)


def catalogue_models(place):
    rows = []
    for m in MODELS:
        h = {"time":[], **{k:[] for k in FIELDS[:7]}}
        for path in sorted((CAT/place/m).glob("*.json.gz")):
            with gzip.open(path,"rt") as f:
                raw = json.load(f)["response"]["hourly"]
            for k in h:
                h[k].extend(raw[k])
        for lead,df in daily.previous_runs_daily({"hourly":h}).items():
            rows.append(df.loc[ANNUAL_DATE:LAST_DATE].rename_axis("date").reset_index().assign(station=place,model=m,lead=lead))
    return pd.concat(rows)


ANNUAL_DATE,LAST_DATE = pd.Timestamp(ANNUAL).date(),pd.Timestamp(LAST).date()


def forest_hourly(directory):
    stamps,temps = [],[]
    for year in (2025,2026):
        payload = json.loads((directory/f"fa_{year}.json").read_bytes())
        if any(link.get("rel")=="next" for link in payload["links"]):
            raise ValueError("partial Forest Ave hourly response")
        for item in payload["features"]:
            if not item["id"].startswith(PILOT[0].id+"."):
                raise ValueError("wrong hourly station")
            row = item["properties"]
            stamps.append(row["UTC_DATE"])
            temps.append(None if (row["TEMP_FLAG"] or "").strip() else row["TEMP"])
    if len(set(stamps))!=len(stamps):
        raise ValueError("duplicate Forest Ave hour")
    return daily.hourly_to_daily(stamps,temps,min_hours=24).rename_axis("date").reset_index()


def prepare(air_dir, forest, hourly_dir):
    forecasts, truth = [],[]
    for s in STATIONS:
        obs = station(s)
        if s==PILOT[0]:
            obs = canadian(json.loads(forest.read_bytes()),s.id)
        obs = obs.set_index("date").sort_index().loc[ANNUAL if s==PILOT[0] else START:LAST if s==PILOT[0] else END]
        if not obs.index.is_unique:
            raise ValueError("duplicate truth")
        truth.append(obs.reset_index().assign(station=s.id,source="station"))
        forecasts.append(model_days(s))
        print(s.id,flush=True)
    for place,proxy in [("terrace","E300350"),("mk-bay-marina","E282711")]:
        forecasts.append(catalogue_models(place))
        truth.append(air_days(air_dir,proxy).assign(station=place))
    truth.append(forest_hourly(hourly_dir).assign(station=PILOT[0].id,source="forest_hourly"))
    for proxy in AIR:
        truth.append(air_days(air_dir,proxy).assign(station=PILOT[0].id))
    target = pd.concat(truth,ignore_index=True)
    target.date = target.date.astype(str)
    save(target[target.date.between(ANNUAL,LAST)],"observations")
    df = pd.concat(forecasts,ignore_index=True)
    df.date = df.date.astype(str)
    save(df[df.date.between(ANNUAL,LAST) & df[list(VARIABLES)].notna().any(axis=1)],"forecasts")


def analyses():
    frames = []
    for s in STATIONS:
        with gzip.open(CACHE / (s.id+"-era5-temperature_2m.json.gz"),"rt") as f:
            h = json.load(f)["data"]["hourly"]
        df = daily.hourly_to_daily(h["time"],h["temperature_2m"],h["precipitation"],-s.start_utc,hour_ending_rain=True)
        frames.append(df.rename_axis("date").reset_index().assign(station=s.id,source="ERA5"))
    rdpa = pd.read_csv(CACHE/"rdpa.csv",dtype={"station":str})
    expected = len(pd.date_range(START,END))
    if len(rdpa)!=expected*sum(not s.id.startswith("US") for s in STATIONS) or rdpa.duplicated(["station","date"]).any():
        raise ValueError("incomplete RDPA archive")
    frames.append(rdpa[["station","date","pcp"]].assign(source="RDPA"))
    raw = pd.read_csv(CACHE/"urma-fields.csv",parse_dates=["utc"])
    if raw.duplicated(["utc","field"]).any() or len(raw)!=(expected+1)*8:
        raise ValueError("incomplete URMA extraction")
    background = pd.read_csv(CACHE/"urma-background.csv",parse_dates=["utc"])
    if background.duplicated(["utc","field"]).any() or len(background)!=2*(len(pd.date_range(TEST,END))+1):
        raise ValueError("incomplete URMA first-guess extraction")
    for s in STATIONS:
        if not s.id.startswith("US"):
            continue
        prior = background.pivot(index="utc",columns="field",values=s.id)
        rows = [[d.date(),prior.at[d+pd.Timedelta(hours=32),"TMAX"],prior.at[d+pd.Timedelta(hours=20),"TMIN"]]
                for d in pd.date_range(TEST,END)]
        frames.append(pd.DataFrame(rows,columns=["date","tmax","tmin"]).assign(station=s.id,source="URMA background"))
        a = raw.pivot(index="utc",columns="field",values=s.id)
        rows = []
        for d in pd.date_range(START,END):
            def at(hour,k):
                return a.at[d+pd.Timedelta(hours=hour),k]
            p = sum(at(h,"pcp_06h") for h in (12,18,24,30))
            p += sum(at(h+24,"pcp_01h")-at(h,"pcp_01h") for h in range(7,s.start_utc+1))
            rows.append([d.date(),at(32,"TMAX"),at(20,"TMIN"),p if np.isfinite(p) and p>=0 else None])
        frames.append(pd.DataFrame(rows,columns=["date",*VARIABLES]).assign(station=s.id,source="URMA"))
    df = pd.concat(frames,ignore_index=True)
    df.date = df.date.astype(str)
    save(df[df.date.between(START,END)],"analyses")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--air-dir",type=Path)
    ap.add_argument("--forest",type=Path)
    ap.add_argument("--forest-hourly-dir",type=Path)
    ap.add_argument("--analyses",action="store_true")
    args = ap.parse_args()
    if args.analyses:
        analyses()
    else:
        prepare(args.air_dir,args.forest,args.forest_hourly_dir)
