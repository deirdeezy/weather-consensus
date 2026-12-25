import sys; sys.path[:0]=['backend/scripts','backend']
import numpy as np,pandas as pd,weather_correction as wc
from wxc import consensus as cs
from concurrent.futures import ProcessPoolExecutor
f=pd.read_pickle('data/cache/daily_models.pkl'); t=pd.read_pickle('data/cache/daily_truth.pkl')
f['station']=f.station.astype(str); ST=sorted(f.station.unique()); D=pd.Index(sorted(set(f.date)|set(t.date)))
def walk(y,X,lead,win):
    ok=np.isfinite(y)&np.isfinite(X).all(2); Xz=np.where(ok[:,:,None],X,0.); yz=np.where(ok,y,0.)
    G=np.cumsum(np.einsum('tsp,tsq->tspq',Xz,Xz),0); h=np.cumsum(Xz*yz[:,:,None],0); n=np.cumsum(ok,0); out=np.full(y.shape,np.nan)
    for i in range(lead+1,len(y)):
        e=i-lead-1; b=e-win if win else -1
        g,q,m=(G[e],h[e],n[e]) if b<0 else (G[e]-G[b],h[e]-h[b],n[e]-n[b])
        s=cs.pooled_slopes(g,q,m)
        if s is not None: out[i]=(np.nan_to_num(X[i])*s[1]).sum(1); out[i,~np.isfinite(X[i]).all(1)]=np.nan
    return out
def one(a):
    lead,var=a; Y=[];X=[];K=[]
    for s in ST:
        q=f[(f.station==s)&(f.lead==lead)]; F=q.pivot_table(index='date',columns='model',values=var).reindex(D); o=t[t.station==s].set_index('date')[var].reindex(D)
        sky=pd.DataFrame({k:q.groupby('date')[k].median() for k in('cloud','wind','rh')}); sky['rain']=np.log1p(q.groupby('date').pcp.median().clip(lower=0))
        tc=cs.temperature_consensus(F,o,lead,joint=True); w=cs.weather_frame(F,o,lead,tc,sky)
        raw=(F*tc.filter(regex='^w_').rename(columns=lambda c:c[2:])).sum(axis=1,min_count=1)
        Y.append(w['a']-o.to_numpy(float)); X.append(w['X']); K.append(pd.DataFrame({'station':s,'date':D,'o':o.to_numpy(float),'live':tc.consensus.to_numpy(),'a':w['a'],'raw':raw.to_numpy()}))
    y,x=np.array(Y).T,np.array(X).transpose(1,0,2); r=pd.concat(K)
    for nm,win in(('all',0),('w200',200-lead)):
        z=walk(y,x,lead,win); r['off_'+nm]=np.clip(np.nan_to_num(z.T.reshape(-1)),-1.5,1.5)
    return r.assign(lead=lead,var=var)
if __name__=='__main__':
    with ProcessPoolExecutor(6) as ex: r=pd.concat(ex.map(one,[(l,v) for v in('tmax','tmin') for l in(1,2,3,5)]))
    r=r.dropna(subset=['o','live','a']); r=r[r.date>=pd.Timestamp('2025-06-01').date()]
    def show(nm,x,new,old):
        for v,g in x.groupby('var'):
            c=wc.compare(new[g.index].to_numpy(),old[g.index].to_numpy(),g.o.to_numpy(),wc.week_of(g.date)); print(nm,v,c['n'],f"{c['before']:.3f} to {c['after']:.3f} {c['pct']:+.2f}% ({c['pct_low95']:+.2f} to {c['pct_high95']:+.2f})")
    r=r.reset_index(drop=True); A,B=r.a-r.off_all,r.a-r.off_w200
    show('T1 all history v live',r,A,r.live); show('T1 200 days v live',r,B,r.live); show('faded alone v live',r,r.a,r.live)
    k=r[(r.station=='1064324')&(r['var']=='tmin')]
    e0=k.raw.combine(k.live,cs.ease_low); e1=k.raw.combine(k.a,cs.ease_low)-k.off_w200
    show('Kitimat T1 no easing v live no easing',k,B,r.live); show('Kitimat eased: T1 v live',k,e1,e0); cold=k[k.o<0]; show('  days below 0',cold,e1,e0); w=k[k.raw<0]; show('  forecast below 0',w,e1,e0); print('Kitimat T1 eased v T1 not eased'); show('  ',w,e1,B)
