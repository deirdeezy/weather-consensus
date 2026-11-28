"""Build one hourly table (UTC, hour-ending as published) per BC AQ station."""
import pyarrow.parquet as pq, pandas as pd, sys, os
D, OUT = sys.argv[1], sys.argv[2]
EMS = {"E282711":"haisla","E223616":"haulrd","E320051":"industrial","E216670":"riverlodge",
       "E223615":"whitesail","E286269":"yachtclub","E300350":"terrace_sms"}
PAR = {"TEMP_MEAN":"T","HUMIDITY":"RH","PRECIP":"P","WSPD_SCLR":"WS","WDIR_VECT":"WD"}
frames=[]
for y in ("2023","2024"):
    for f,c in PAR.items():
        t=pq.read_table(f"{D}/p{y}/{f}.parquet",columns=["DATE_PST","EMS_ID","ROUNDED_VALUE","INSTRUMENT"])
        df=t.to_pandas()
        df=df[df.EMS_ID.isin(EMS)]
        if f=="TEMP_MEAN": print(y, df.groupby("EMS_ID").INSTRUMENT.unique().to_dict())
        df["var"]=c; frames.append(df[["DATE_PST","EMS_ID","ROUNDED_VALUE","var"]])
v=pd.concat(frames)
w=v.pivot_table(index=["EMS_ID","DATE_PST"],columns="var",values="ROUNDED_VALUE",aggfunc="first").reset_index()
w["src"]="verified"
ytd=[]
for e in EMS:
    y=pd.read_csv(f"{D}/ytd/{e}.csv",encoding="latin-1",low_memory=False)
    cols={k:v for k,v in {"TEMP_MEAN":"T","HUMIDITY":"RH","PRECIP":"P","WSPD_SCLR":"WS","WDIR_VECT":"WD"}.items() if k in y.columns}
    print(e, "ytd cols", list(cols), y.DATE_PST.min(), y.DATE_PST.max(), len(y))
    y=y[["DATE_PST","EMS_ID"]+list(cols)].rename(columns=cols).drop_duplicates("DATE_PST")
    y["src"]="unverified"; ytd.append(y)
a=pd.concat([w]+ytd,ignore_index=True)
# DATE_PST "YYYY-MM-DD HH:MM", HH may be 24
a["DATE_PST"]=a.DATE_PST.astype(str)
print("odd",a.DATE_PST[a.DATE_PST.str.len()!=16].head().tolist())
a=a[a.DATE_PST.str.len()>=13]
d=a.DATE_PST.str.slice(0,10); h=a.DATE_PST.str.slice(11,13).astype(int)
a["utc"]=pd.to_datetime(d)+pd.to_timedelta(h,unit="h")+pd.Timedelta(hours=8)
a=a.sort_values(["EMS_ID","utc","src"]).drop_duplicates(["EMS_ID","utc"],keep="first")
a["stn"]=a.EMS_ID.map(EMS)
for c in ["T","RH","P","WS","WD"]:
    if c not in a: a[c]=float("nan")
a[["stn","utc","src","T","RH","P","WS","WD"]].to_parquet(OUT)
print(a.groupby("stn")[["T","RH","P","WS","WD"]].count())
print(a.groupby("stn").utc.agg(["min","max"]))
