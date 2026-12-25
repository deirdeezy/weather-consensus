"""How well Terrace stations stand in for the closed ECCC station LAKELSE LAKE (1064497, same spot as our forecast
point, daily highs and lows 1986 to 1999). Monthly fit, whole years left out. ECCC climate-daily, Open Government Licence.

  uv run python backend/scripts/lakelse_standin.py
"""
import json,subprocess,pandas as pd,numpy as np
from concurrent.futures import ThreadPoolExecutor
def get(c,off):
    u=f"https://api.weather.gc.ca/collections/climate-daily/items?f=json&limit=10000&offset={off}&CLIMATE_IDENTIFIER={c}&datetime=1967-11-01/1999-12-31&properties=LOCAL_DATE,MAX_TEMPERATURE,MIN_TEMPERATURE,TOTAL_PRECIPITATION"
    return [x['properties'] for x in json.loads(subprocess.run(['curl','-s','--compressed',u],capture_output=True).stdout)['features']]
C={'lake':'1064497','air':'1068130','pcc':'1068131','kit':'1064320'}
J=[(k,o) for k in C for o in (0,10000)]
R=dict(zip(J,ThreadPoolExecutor(4).map(lambda j:get(C[j[0]],j[1]),J)))
D={}
for k in C:
    x=pd.DataFrame(R[(k,0)]+R[(k,10000)]); x.index=pd.to_datetime(x.LOCAL_DATE); x=x[~x.index.duplicated()]
    D[k]=x[['MAX_TEMPERATURE','MIN_TEMPERATURE','TOTAL_PRECIPITATION']].astype(float).set_axis(['tmax','tmin','pcp'],axis=1); print(k,len(x),D[k].notna().sum().to_dict(),x.index.min().date(),x.index.max().date())
def cv(X,y):
    # per calendar month fit, leave whole years out
    d=pd.concat([X,y.rename('y')],axis=1).dropna(); e=[]
    for yr,t in d.groupby(d.index.year):
        tr=d[d.index.year!=yr]
        for m,q in t.groupby(t.index.month):
            w=tr[(abs(tr.index.month-m)%12).isin([0,1,11])] if False else tr[np.isin(tr.index.month,[(m-2)%12+1,m,m%12+1])]
            if len(w)<60: continue
            A=np.c_[np.ones(len(w)),w[X.columns]]; b=np.linalg.lstsq(A,w.y,rcond=None)[0]
            e.append(pd.Series(np.c_[np.ones(len(q)),q[X.columns]]@b-q.y,q.index))
    e=pd.concat(e); return len(e),round(e.abs().mean(),2),round(100*(e.abs()<=2).mean(),1)
for v in ('tmax','tmin'):
    y=D['lake'][v]
    for name,c in {'Terrace airport':['air'],'Terrace PCC':['pcc'],'both Terrace':['air','pcc'],'Terrace + Kitimat':['air','pcc','kit']}.items():
        X=pd.concat([D[k][v].rename(k+v) for k in c],axis=1); raw=(X.mean(axis=1,skipna=False)-y).dropna()
        print(v,name,'raw miss',round(raw.abs().mean(),2),'lean',round(raw.mean(),2),'| corrected (days, miss, within 2)',cv(X,y))
    X=pd.concat([D['air'][v].rename('v'),D['air'][['tmax','tmin']].rename(columns=lambda c:'a'+c),D['pcc'][['tmax','tmin']].rename(columns=lambda c:'p'+c)],axis=1).drop(columns='v'); print(v,'both Terrace, high and low',cv(X,y))
    print(v,'airport minus lake by month',(D['air'][v]-y).groupby(y.index.month).mean().round(1).to_dict())
p=pd.concat([D['lake'].pcp,D['air'].pcp,D['pcc'].pcp],axis=1,keys=['l','a','p']).dropna(); print('wet day same as airport',round(100*((p.l>=1)==(p.a>=1)).mean(),1),'pcc',round(100*((p.l>=1)==(p.p>=1)).mean(),1),'mean mm',p.mean().round(2).to_dict())
r=D['lake'].tmax.dropna(); print('lake highs per decade',r.groupby(r.index.year//10*10).size().to_dict())
