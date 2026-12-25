# first look at a learned correction, DEVELOPMENT rows only (nine stations, to 30 Apr 2026)
import sys; sys.path[:0]=['backend/scripts','backend']
import numpy as np,pandas as pd,weather_correction as wc
from sklearn.ensemble import HistGradientBoostingRegressor as G
f=pd.read_pickle('data/cache/daily_models.pkl'); t=pd.read_pickle('data/cache/daily_truth.pkl')
f['station']=f.station.astype(str); t['station']=t.station.astype(str); t['date']=pd.to_datetime(t.date) if 'date' in t else t.index
hid=['1018621','1098941','1152105']; cut=pd.Timestamp('2026-04-30')
f=f[~f.station.isin(hid)&(pd.to_datetime(f.date)<=cut)]; t=t[~t.station.isin(hid)&(t.date<=cut)]
r=wc.run(f,t); r['date']=pd.to_datetime(r.date); print(r.columns.tolist(),len(r))
f['date']=pd.to_datetime(f.date); k=['station','date','lead']
X=r[k+['high','low','high_live','low_live']].merge(t[['station','date','tmax','tmin']],on=k[:2])
for v in('tmax','tmin'):
    w=f.pivot_table(index=k,columns='model',values=v).add_prefix(v+'_'); X=X.merge(w.reset_index(),on=k,how='left')
g=f.groupby(k)[['cloud','rh','gust','wind','pcp']].agg(['mean','std']); g.columns=['_'.join(c) for c in g.columns]; X=X.merge(g.reset_index(),on=k,how='left')
doy=X.date.dt.dayofyear; X['s'],X['c']=np.sin(2*np.pi*doy/365.25),np.cos(2*np.pi*doy/365.25); X['st']=X.station.astype('category').cat.codes
for v,o in(('tmax','high'),('tmin','low')):
    for c in [c for c in X if c.startswith(v+'_')]: X[c]=X[c]-X[o]
    X['tgt_'+o]=X[v]-X[o]
    # last known miss at this station and lead
    e=X.set_index(['station','lead','date'])['tgt_'+o]; q=X.apply(lambda a:0,axis=1)
    key=list(zip(X.station,X.lead,X.date-pd.to_timedelta(X.lead+1,unit='D'))); X['last_'+o]=e.reindex(pd.MultiIndex.from_tuples(key)).to_numpy()
months=pd.period_range('2025-07','2026-04',freq='M'); out=[]
for o,v in(('high','tmax'),('low','tmin')):
    feats=[c for c in X if c.startswith((v+'_','cloud','rh_','gust','wind','pcp'))]+['s','c','st','lead','last_high','last_low',o]
    y=X['tgt_'+o]; p=pd.Series(np.nan,X.index)
    for m in months:
        a=m.start_time; tr=(X.date+pd.to_timedelta(0,unit='D')<=a-pd.Timedelta(days=7))&y.notna(); te=(X.date>=a)&(X.date<=m.end_time)
        p[te]=G(loss='absolute_error',max_iter=200,learning_rate=.03,max_leaf_nodes=12,min_samples_leaf=80,l2_regularization=20,random_state=0).fit(X.loc[tr,feats],y[tr]).predict(X.loc[te,feats])
    z=X[p.notna()&y.notna()].copy(); z['p']=p[z.index]; ob=z[v].to_numpy(); wk=wc.week_of(z.date)
    for nm,pr in(('T1',z[o]),('T1 + learned',z[o]+z.p),('T1 + half learned',z[o]+z.p/2)):
        c=wc.compare(pr.to_numpy(),z[o+'_live'].to_numpy(),ob,wk); print(o,nm,'vs live',{a:(np.round(b,3).tolist() if not isinstance(b,int) else b) for a,b in c.items()})
    c=wc.compare((z[o]+z.p).to_numpy(),z[o].to_numpy(),ob,wk); print(o,'learned vs T1',{a:(np.round(b,3).tolist() if not isinstance(b,int) else b) for a,b in c.items()})
