"""All station obs into one hourly UTC table. Td from T and RH (Magnus, Alduchov and Eskridge 1996)."""
import pandas as pd, numpy as np, json, glob, sys
D=sys.argv[1]; OUT=sys.argv[2]; SHIFT=json.loads(sys.argv[3]) if len(sys.argv)>3 else {}
def td(T,RH):
    RH=np.clip(RH,1,100); a,b=17.625,243.04
    g=np.log(RH/100)+a*T/(b+T); return b*g/(a-g)
fr={}
# Forest Ave
rows=[]
for f in sorted(glob.glob(f"{D}/forest/fa_*.json")):
    rows+= [x["properties"] for x in json.load(open(f))["features"]]
fa=pd.DataFrame(rows); fa["utc"]=pd.to_datetime(fa.UTC_DATE)
fa=fa.set_index("utc")
fr["forest"]=pd.DataFrame({"T":fa.TEMP,"Td":fa.DEW_POINT_TEMP,"P":fa.PRECIP_AMOUNT,"WS":fa.WIND_SPEED})
# BC AQ (hour-ending PST already +8h -> UTC hour-ending)
aq=pd.read_parquet(f"{D}/../work/aq.parquet")
for s,g in aq.groupby("stn"):
    g=g.set_index("utc").sort_index()
    T=g["T"]; RH=g["RH"]
    RH=RH.where((RH>=0)&(RH<=105))
    fr[s]=pd.DataFrame({"T":T,"Td":td(T,RH) if RH.notna().any() else np.nan,"P":np.nan,"WS":g["WS"]*3.6})
# BCWS (DATE_TIME YYYYMMDDHH, assumed PST)
import csv
hdr=["STATION_CODE","STATION_NAME","DATE_TIME","HOURLY_PRECIPITATION","HOURLY_TEMPERATURE","HOURLY_RELATIVE_HUMIDITY","HOURLY_WIND_SPEED"]
rows=[]
for f in sorted(glob.glob(f"{D}/bcws/obs_*.csv")):
    for r in csv.reader(open(f,encoding="utf-8-sig")):
        if r and r[0] in ("106","3851"): rows.append(r[:7])
bw=pd.DataFrame(rows,columns=hdr)
bw["utc"]=pd.to_datetime(bw.DATE_TIME,format="%Y%m%d%H")+pd.Timedelta(hours=8)
for code,name in (("106","kitpark"),("3851","terrace_bcws")):
    g=bw[bw.STATION_CODE==code].drop_duplicates("utc").set_index("utc").sort_index()
    T=pd.to_numeric(g.HOURLY_TEMPERATURE,errors="coerce"); RH=pd.to_numeric(g.HOURLY_RELATIVE_HUMIDITY,errors="coerce")
    fr[name]=pd.DataFrame({"T":T,"Td":td(T,RH.where((RH>0)&(RH<=105))),"P":pd.to_numeric(g.HOURLY_PRECIPITATION,errors="coerce"),"WS":pd.to_numeric(g.HOURLY_WIND_SPEED,errors="coerce")})
# Onion Lake MoTI via PCIC
o=pd.read_csv(f"{D}/moti/onion.csv"); o["utc"]=pd.to_datetime(o.obs_time)  # PCIC obs_time is UTC (lag test)
o=o.drop_duplicates("utc").set_index("utc").sort_index()
fr["onion"]=pd.DataFrame({"T":o.air_temp,"Td":o.dwpt_temp,"P":o.pcpn_amt_pst1hr,"WS":o.avg_wnd_spd_10m_pst10mts})
idx=pd.date_range("2023-01-01 09:00","2026-11-27 23:00",freq="h")
out=[]
for s,f in fr.items():
    f=f[~f.index.duplicated()].reindex(idx)
    if s in SHIFT: f=f.shift(SHIFT[s])
    f.columns=pd.MultiIndex.from_product([[s],f.columns]); out.append(f)
A=pd.concat(out,axis=1); A.index.name="utc"
A.to_pickle(OUT)
print(A.xs("T",axis=1,level=1).count())
