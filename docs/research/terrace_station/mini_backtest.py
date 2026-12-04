"""Preliminary day-1 backtest for to-do #71 (scratch, aggregates only)."""
import json,sys,pandas as pd
sys.path.insert(0,'backend')
from wxc.daily import hourly_to_daily
from wxc import consensus as cs, certainty as cert
D=sys.argv[1] if len(sys.argv) > 1 else "data/cache/terrace_station"
d=json.load(open(f'{D}/d3_1068134.json'))
A=pd.DataFrame([(pd.Timestamp(f['properties']['LOCAL_DATE'][:10]).date(),f['properties']['MAX_TEMPERATURE'],f['properties']['MIN_TEMPERATURE']) for f in d['features']],columns=['date','tmax','tmin']).set_index('date').astype(float)
e=pd.read_csv(f'{D}/E300350.csv',usecols=['DATE_PST','TEMP_MEAN'])
E=hourly_to_daily(pd.to_datetime(e.DATE_PST)+pd.Timedelta(hours=7),e.TEMP_MEAN)
h=json.load(open(f'{D}/om/terrace_town_day1.json'))['hourly']
models={k.replace('temperature_2m_previous_day1_',''):hourly_to_daily(h['time'],h[k]) for k in h if k.startswith('temperature_2m_previous_day1')}
dates=pd.Index(sorted(set(A.index)|set(E.index)|set().union(*[set(m.index) for m in models.values()])))
EVAL=pd.Timestamp('2026-01-20').date()
for tname,T in (('Terrace A',A),('E300350 hourly-mean proxy',E)):
  for var in ('tmax','tmin'):
    F=pd.DataFrame({m:x[var] for m,x in models.items()}).reindex(dates); o=T[var].reindex(dates)
    tc=cs.temperature_consensus(F,o,1)
    mae=cs.consensus_trailing_mae(tc.consensus,o,1)
    p=cert.certainty(mae,tc.spread,cs.spread_reference(tc.spread,1))
    ev=pd.DataFrame({'o':o,'c':tc.consensus,'eqw':F.mean(axis=1),'p':p}); ev=ev[ev.index>=EVAL].dropna()
    hit=((ev.c-ev.o).abs()<cert.TOLERANCE_C); hitq=((ev.eqw-ev.o).abs()<cert.TOLERANCE_C)
    print(f"{tname:26s} {var} n={len(ev)} plain mean MAE={(ev.eqw-ev.o).abs().mean():.2f} hit={hitq.mean():.0%} | consensus MAE={(ev.c-ev.o).abs().mean():.2f} hit={hit.mean():.0%} | certainty said {ev.p.mean():.0%}")
  # weights at end
  F=pd.DataFrame({m:x['tmax'] for m,x in models.items()}).reindex(dates); tc=cs.temperature_consensus(F,T['tmax'].reindex(dates),1)
  w=tc.filter(like='w_').dropna(how='all').iloc[-1].round(2); print('   last tmax weights:',dict(w))
