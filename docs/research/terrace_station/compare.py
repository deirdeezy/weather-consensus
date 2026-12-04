"""Internal comparison for to-do #71. Prints aggregates only; reads scratch files."""
import json,sys,numpy as np,pandas as pd
sys.path.insert(0,'backend')
from wxc.daily import hourly_to_daily
D=sys.argv[1] if len(sys.argv) > 1 else "data/cache/terrace_station"
def eccc(id):
    d=json.load(open(f'{D}/d3_{id}.json'))
    r=[(f['properties']['LOCAL_DATE'][:10],f['properties']['MAX_TEMPERATURE'],f['properties']['MIN_TEMPERATURE']) for f in d['features']]
    df=pd.DataFrame(r,columns=['date','tmax','tmin']);df['date']=pd.to_datetime(df.date).dt.date
    return df.set_index('date').astype(float).dropna()
A=eccc('1068134'); P=eccc('1068131')
# E300350 hourly means, DATE_PST is hour ending in PST
e=pd.read_csv(f'{D}/E300350.csv',usecols=['DATE_PST','TEMP_MEAN'])
e['start_utc']=pd.to_datetime(e.DATE_PST)+pd.Timedelta(hours=8)-pd.Timedelta(hours=1)
E=hourly_to_daily(e.start_utc,e.TEMP_MEAN).dropna()
# model mean day 1
om=json.load(open(f'{D}/om/terrace_town_day1.json'))
h=om['hourly'];keys=[k for k in h if k.startswith('temperature_2m_previous_day1')]
per={}
for k in keys:
    dd=hourly_to_daily(h['time'],h[k]); per[k]=dd
M=pd.DataFrame({'tmax':pd.concat([per[k].tmax for k in keys],axis=1).mean(axis=1,skipna=False),
                'tmin':pd.concat([per[k].tmin for k in keys],axis=1).mean(axis=1,skipna=False)}).dropna()
def cmp(x,y,label,lo=None,hi=None):
    out=[]
    for v in ('tmax','tmin'):
        j=pd.concat([x[v].rename('x'),y[v].rename('y')],axis=1).dropna()
        j=j[[ (lo is None or pd.Timestamp(i)>=pd.Timestamp(lo)) and (hi is None or pd.Timestamp(i)<=pd.Timestamp(hi)) for i in j.index]]
        dif=j.x-j.y
        out.append(f"{v}: n={len(j)} bias={dif.mean():+.2f} sd={dif.std():.2f} mae={dif.abs().mean():.2f} within2={100*(dif.abs()<=2).mean():.0f}%")
    print(f"{label:48s}", ' | '.join(out))
print('E300350 days',len(E),E.index.min(),E.index.max()); print('Model days',len(M),M.index.min(),M.index.max())
for lo,hi,tag in (('2025-01-01','2026-12-01','all overlap'),('2026-09-01','2026-12-01','last ~90 d'),('2026-10-02','2026-12-01','last 60 d')):
    print('---',tag)
    cmp(E,A,'E300350 hourly-mean extremes minus Terrace A',lo,hi)
    cmp(P,A,'Terrace PCC minus Terrace A',lo,hi)
    cmp(M,A,'Model mean day1 (town pt) minus Terrace A',lo,hi)
    cmp(M,E,'Model mean day1 (town pt) minus E300350 proxy',lo,hi)
    cmp(M,P,'Model mean day1 minus Terrace PCC',lo,hi)
# PCC alignment check: does PCC match A same day or shifted a day?
for s in (-1,0,1):
    Ps=P.copy();Ps.index=[i+pd.Timedelta(days=s) for i in Ps.index]
    cmp(Ps,A,f'PCC shifted {s:+d} d minus A (2024-2026)','2024-01-01','2026-12-01')
# last-60-day completeness
idx=pd.date_range('2026-10-03','2026-12-01').date
for n,X in (('Terrace A',A),('E300350',E),('PCC',P)):
    print(n,'days with max&min in 60 d to 1 Dec:',sum(1 for i in idx if i in X.index))
