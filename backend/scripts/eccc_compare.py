"""Our published forecast against ECCC's official city forecast, same issue times, days and station (morning issues,
from the data branch's <place>/eccc_shadow.csv; module wxc/eccc_shadow.py explains the pairing). An early look, not a verdict.

  uv run python backend/scripts/eccc_compare.py   (run in a clone that has origin/data)
"""
import subprocess,io,pandas as pd,numpy as np
P="kitimat terrace victoria powell-river squamish burnaby vancouver".split()
X=[]
for p in P:
    t=subprocess.run(['git','show',f'origin/data:{p}/eccc_shadow.csv'],capture_output=True,text=True).stdout
    X.append(pd.read_csv(io.StringIO(t)).assign(place=p))
d=pd.concat(X); print(d.slot.value_counts().to_dict(),d.ledger.value_counts().to_dict())
d=d[d.slot=='morning'].drop_duplicates(['place','lead','target_date'],keep='last')
def ci(a,b,day):
    g=pd.DataFrame({'c':a-b,'d':day}).groupby('d').c.agg(['sum','size']).to_numpy(); r=np.random.default_rng(1).integers(0,len(g),(5000,len(g)))
    return np.percentile(g[r,0].sum(1)/g[r,1].sum(1),[2.5,97.5]).round(2)
def row(n,q):
    o=[n]
    for v in('high','low'):
        z=q.dropna(subset=[f'ours_{v}',f'eccc_{v}',f'obs_{v}'])
        if len(z)<5: o.append(f'{v}: {len(z)} days'); continue
        a,b=(z[f'ours_{v}']-z[f'obs_{v}']).abs(),(z[f'eccc_{v}']-z[f'obs_{v}']).abs()
        r=(z[f'ours_{v}'].round()-z[f'obs_{v}']).abs()
        o.append(f"{v}: n{len(z)} ours {a.mean():.2f} (rounded {r.mean():.2f}) ECCC {b.mean():.2f} diff {ci(a,b,z.target_date)} in2 {100*(a<=2).mean():.0f}/{100*(b<=2).mean():.0f}%")
    z=q.dropna(subset=['ours_chance','eccc_chance','obs_precip']); 
    if len(z)>=5:
        w=z.obs_precip>=1; o.append(f"wet/dry n{len(z)} ours {100*((z.ours_chance>=50)==w).mean():.0f}% ECCC {100*((z.eccc_chance>=50)==w).mean():.0f}% (stated {int(z.eccc_chance_stated.sum())})")
    print(' | '.join(o))
for L in (1,2,3,5): row(f'ALL d{L}',d[d.lead==L])
for p in P: row(f'{p} d1',d[(d.lead==1)&(d.place==p)])
