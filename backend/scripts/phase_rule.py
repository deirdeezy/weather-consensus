"""Lead-one hourly precipitation type. Offline; numpy and pandas only."""
import warnings
import numpy as np
import pandas as pd

AGES = (1, 2, 3, 6, 12)


def wet(t, r):
    return (t*np.arctan(.151977*np.sqrt(r+8.313659)) + np.arctan(t+r)
            - np.arctan(r-1.676331) + .00391838*r**1.5*np.arctan(.023101*r)-4.686035)


def call(x, lo=.5, hi=1.5):
    return np.where(x <= lo, 1., np.where(x >= hi, 0., .5))


def times(d):
    return pd.to_datetime(d.hour_utc, utc=True).dt.tz_localize(None)


def day(t):
    return (t-pd.Timedelta(hours=6)).dt.floor('D')


def history(s, cols, end):
    # Climate days, never the previous row in a sparse series.
    parts = []
    for st, g in s.groupby('id'):
        a = g.groupby('day')[cols+['obs_temp']]
        enough = a.count() >= 22
        b, m = [], []
        for extreme in (a.max(), a.min()):
            z = extreme.where(enough).reindex(pd.date_range(enough.index.min(),
                                                        max(end,enough.index.max())))
            e = z[cols].sub(z.obs_temp, axis=0)
            bias = e.shift(2).rolling(30, min_periods=10).mean()
            mse = (e-bias).pow(2).shift(2).rolling(60, min_periods=20).mean()
            b.append(bias)
            m.append(mse.where(mse > 0))
        def avg(pair):
            x, y = pair
            return ((x+y)/2).fillna(x).fillna(y)
        part = pd.concat([avg(b), avg(m)], axis=1, keys=['b','m'])
        part.index = pd.MultiIndex.from_product([part.index,[st]])
        parts.append(part)
    return pd.concat(parts)


def temp(raw, b, m):
    t = raw-b
    e = np.where(np.isfinite(t), m, np.nan)
    w = np.where(e <= 2*np.nanmedian(e, axis=1)[:, None], 1/e, np.nan)
    w /= np.nansum(w, axis=1)[:, None]
    for _ in range(50):
        v = np.clip(w, .02, .35)
        v /= np.nansum(v, axis=1)[:, None]
        diff = np.nanmax(abs(v-w), initial=0)
        w = v
        if diff < 1e-9:
            break
    return np.where(np.isfinite(w).any(1), np.nansum(t*w, axis=1),
                    np.nanmean(t, axis=1))


def features(p, s, ages):
    p, s = p.reset_index(drop=True), s.reset_index(drop=True)
    cols = [c for c in p if c.startswith('t_')]
    t, ts = times(p), times(s)
    ids = p.station.astype(str)
    s = s.assign(id=s.station.astype(str), day=day(ts), time=ts)
    s = s.reindex(columns=list(dict.fromkeys([*s.columns, *cols, 'obs_rh'])))
    keys = pd.MultiIndex.from_arrays([day(t), ids])
    if len(s):
        h = history(s, cols, day(t).max()).reindex(keys)
    else:
        h = pd.DataFrame(index=keys, columns=pd.MultiIndex.from_product([['b','m'],cols]))
    b, m = h.b.to_numpy(float), h.m.to_numpy(float)
    lookup = s.set_index(['time','id'])
    raw = p[cols].to_numpy(float)
    def field(prefix):
        return p.reindex(columns=[prefix+c[2:] for c in cols]).to_numpy(float)
    with warnings.catch_warnings(), np.errstate(invalid='ignore', divide='ignore'):
        warnings.simplefilter('ignore', RuntimeWarning)
        base = temp(raw, b, m)
        cold = ~np.isfinite(base)
        base = np.where(cold,np.nanmean(raw,axis=1),base)
        r = np.nanmedian(field('rh_'), axis=1)
        mm = field('p_')
        snow = np.clip(field('s_')/(.7*mm), 0, 1)
        vote = np.nanmean(np.where(mm >= .1, snow, np.nan), axis=1)
        f = pd.DataFrame(dict(id=ids, time=t, day=day(t), base=base, rh=r,
            tw=wet(base, r), mm=np.nanmedian(mm, axis=1), vote=vote,
            spread=np.nanstd(raw, axis=1), raw=np.nanmean(raw, axis=1),
            y=p.get('snow_share', np.nan)))
        out = []
        for age in ages:
            prev = lookup.reindex(pd.MultiIndex.from_arrays([t-pd.to_timedelta(age, unit='h'), ids]))
            old = prev[cols].to_numpy(float)
            ref = np.where(cold,np.nanmean(old,axis=1),temp(old, b, m))
            obs = prev.obs_temp.to_numpy(float)
            delta = obs-ref
            nt = base+np.where(np.isfinite(delta) & (abs(obs)<=60), delta, 0)*np.exp(-age/6)
            out.append(f.assign(age=age, obs=obs, orh=prev.obs_rh.to_numpy(float),
                                delta=delta, nt=nt, nw=wet(nt,r)))
    return pd.concat(out, ignore_index=True)


def anchor(f):
    # Persistence of the last measured wet bulb, not another temperature residual.
    w = wet(f.obs, f.orh)
    ok = f.orh.between(5,100) & f.obs.between(-60,50)
    return f.nw+(w-f.nw).where(ok,0)*np.exp(-f.age/6)


def frozen(f):
    v = f.vote.fillna(.5)-.5
    a = anchor(f)
    q = call(a, v, 1.25+.4*v+.25*np.minimum(f.age/12,1))
    return np.where(np.isfinite(a), q, call(-v,-.3,.3))


def predict(phase_hours, station_hours, hours_since_reading):
    """Input dataframes, scalar positive age in hours (or one per row).
    No report required. Retain original station/time types and input order.
    Pass the preceding station history, not just the hours with precipitation.
    """
    out = phase_hours[['station','hour_utc']].copy()
    if not len(out):
        return out.assign(share=np.nan)
    age = np.broadcast_to(np.asarray(hours_since_reading,float),(len(out),))
    if not np.isfinite(age).all() or (age<=0).any():
        raise ValueError('Reading must precede target')
    f = features(phase_hours.drop(columns=['snow_share','report'],errors='ignore'),
                 station_hours, [age])
    return out.assign(share=frozen(f))


def design(f, spread):
    v = [np.ones(len(f)), f.nw.clip(-6,6), f.nt.clip(-7,7),
         np.log1p(f.mm.fillna(0).clip(0,10)), f.vote.fillna(.5)-.5]
    if spread:
        v.append(f.spread.clip(0,5))
    return np.column_stack(v)


def logistic(x, y):
    b = np.zeros(x.shape[1])
    for _ in range(16):
        p = 1/(1+np.exp(-np.clip(x@b,-30,30)))
        step = np.linalg.solve((x.T*(p*(1-p)))@x+10*np.eye(len(b)), x.T@(y-p)-10*b)
        b += step
        if np.max(abs(step)) < 1e-6:
            break
    return b


def experiments(f, held=()):
    # Refit on the first climate day of each month. Pool ages equally per report.
    test = f.id.isin(held).to_numpy() if held else np.ones(len(f),bool)
    train = ~test if held else test
    month = f.day.dt.to_period('M').dt.start_time
    scores = pd.DataFrame(index=f.index)
    scores['Live'] = call(f.tw)
    scores['Nudge'] = call(f.nw)
    scores['Global'] = call(f.nw,0,1.25)
    scores['Local'] = scores.Global
    scores['Logit'] = scores.Global
    scores['Spread'] = scores.Global
    scores['Gated'] = call(f.nw.where(f.delta.abs() <= 3, f.tw),0,1.25)
    scores['Anchor'] = call(anchor(f),0,1.25)
    scores['Frozen'] = frozen(f)
    scores['Pooled'] = scores.Global
    grid = np.arange(-1,1.01,.1)
    x = design(f,True)
    y = f.y.to_numpy()
    for date in month[test].unique():
        past = train & (f.day < date-pd.Timedelta(days=1)).to_numpy() & np.isfinite(y)
        now = test & (month == date).to_numpy()
        if not now.any() or y[past].sum() < 150:
            continue
        for name, z in [('Logit', x[:,:-1]), ('Spread', x)]:
            b = logistic(z[past],y[past])
            prob = 1/(1+np.exp(-np.clip(z[now]@b,-30,30)))
            scores.loc[now,name] = call(-prob,-.55,-.1)
        a = f.nw.to_numpy()[past,None]-grid
        pooled = grid[np.argmin(abs(call(a,0,1.25)-y[past,None]).sum(0))]
        scores.loc[now,'Pooled'] = call(f.nw[now]-pooled,0,1.25)
        scores.loc[now,'Local'] = scores.loc[now,'Pooled']
        for st in f.id[now].unique():
            match = (f.id == st).to_numpy()
            mask = past & match
            if mask.any():
                a = f.nw.to_numpy()[mask,None]-grid
                loss = abs(call(a,0,1.25)-y[mask,None]).sum(0)/len(AGES)
                offset = grid[np.argmin(loss+15*(grid-pooled)**2)]
                scores.loc[now & match,'Local'] = call(f.nw[now & match]-offset,0,1.25)
    return scores.loc[test]


def test(p,s):
    assert np.array_equal(call(np.array([.5,.51,1.49,1.5])),[1,.5,.5,0])
    # Poison issue day through end of file, retaining only explicit reading
    # inputs. Also remove all historical phase labels and truncate station data.
    d = pd.Timestamp('2026-01-10')
    t = times(s)
    target = p[day(times(p)).eq(d)].copy()
    assert len(target)
    ages = np.resize(AGES,len(target))
    original = features(target,s,[ages])
    assert original.base.notna().all()
    changed = s.copy()
    bad = day(t) >= d-pd.Timedelta(days=1)
    changed.loc[bad,['obs_temp','obs_rh']] = [49,8]
    cols = list(s.filter(regex='^t_'))
    changed.loc[bad,cols] = 44.
    for age in AGES:
        keep = t.isin(times(target[ages==age])-pd.Timedelta(hours=age))
        changed.loc[keep,cols+['obs_temp','obs_rh']] = s.loc[keep,cols+['obs_temp','obs_rh']]
    unlabeled = target.drop(columns=['report','snow_share'])
    alt = features(unlabeled,changed,[ages])
    pd.testing.assert_frame_equal(original.drop(columns='y'),alt.drop(columns='y'))
    result = predict(unlabeled,s,ages)
    np.testing.assert_array_equal(result.share,frozen(original))
    # Synthetic forecast-time truncation: no target observation is needed.
    one = target.iloc[:1]
    at = times(one).iat[0]-pd.Timedelta(hours=3)
    pd.testing.assert_frame_equal(predict(one,s,3),predict(one,s[t<=at],3))
    assert predict(one,s.iloc[:0],1).share.isin([0,.5,1]).all()
    # Verify actual D-2 inclusion and D-1 exclusion in the rolling fit.
    g = s.assign(id=s.station.astype(str),day=day(t))
    g = g[g.id==str(one.station.iat[0])].copy()
    a = history(g,cols,d).loc[d]
    g.loc[g.day==d-pd.Timedelta(days=2),'obs_temp'] += 10
    assert not a.equals(history(g,cols,d).loc[d])
    # Force a refit at a month boundary, then poison labels from issue onward.
    start = pd.Timestamp('2026-01-01')
    ff = features(p,s,AGES)
    ff = ff[(ff.day>=start-pd.Timedelta(days=30)) & (ff.day<=start)].reset_index(drop=True)
    assert ff[ff.day<start-pd.Timedelta(days=1)].y.sum()>=150
    before = experiments(ff)
    ff.loc[ff.day>=start-pd.Timedelta(days=1),'y'] = 1.
    pd.testing.assert_frame_equal(before,experiments(ff))
    print('Boundary, cutoff, missing record, truncation and label isolation tests passed.')


def parity(p,s):
    """Optional independent spot check using unpacked live/ from working directory."""
    import sys
    sys.path.insert(0,'.')
    from live import phase, consensus
    sample = p.groupby('station').sample(4,random_state=79).reset_index(drop=True)
    cols = list(s.filter(regex='^t_'))
    actual = features(sample,s,[1])
    for i,r in sample.iterrows():
        g = s[s.station==r.station]
        group = g.groupby(day(times(g)).dt.date)[cols+['obs_temp']]
        fixes, errors = [], []
        for ext in [group.max(),group.min()]:
            z = ext.where(group.count()>=22)
            issue = (actual.day.iat[i]-pd.Timedelta(days=1)).date()
            stats = consensus.temperature_stats(z[cols],z.obs_temp,1,issue)
            fixes.append(stats['habit_fix'])
            errors.append(stats['mse'].where(stats['mse']>0))
        b,m = [pd.concat(pair,axis=1).mean(axis=1) for pair in [fixes,errors]]
        def val(c):
            return {} if pd.isna(r.get(c)) else {0:r[c]}
        sources = {c:{'temp':val(c),'rh':val('rh_'+c[2:]),'precip':val('p_'+c[2:])}
                   for c in cols}
        fix = {c:(b[c],m[c]) for c in b.dropna().index}
        q,mm,w = phase.forecast_hour(sources,0,fix)
        np.testing.assert_allclose([q,mm,w],[call(actual.tw[i]),actual.mm[i],actual.tw[i]],
                                   atol=1e-7,rtol=0)
    print('Live parity passed:',len(sample))


def tables(f):
    f = f.reset_index(drop=True)
    scores = experiments(f)
    ids = sorted(f.id.unique())
    cv = pd.concat([experiments(f,ids[k::3]) for k in range(3)]).sort_index()
    np.testing.assert_array_equal(cv.Frozen,scores.Frozen)
    week, labels = pd.factorize(f.time.dt.to_period('W-SUN'))
    n = len(labels)
    draws = np.random.default_rng(79).multinomial(n,np.ones(n)/n,10000).astype(float)
    def row(label,mask,values):
        mask = np.asarray(mask,bool)
        counts = np.bincount(week[mask],minlength=n)
        totals = np.stack([np.bincount(week[mask],np.asarray(v)[mask],minlength=n)
                           for v in values],axis=1)
        denom = draws@counts
        ok = denom>0
        ci = np.percentile(100*(draws@totals)[ok]/denom[ok,None],[2.5,97.5],axis=0)
        def fmt(a):
            return ('%.2f'%a).replace('-0.00','0.00')
        cells = [f'{fmt(v)} [{fmt(l)}, {fmt(h)}]' for v,l,h in
                 zip(100*totals.sum(0)/counts.sum(),*ci)]
        print('|',label,'|',int(mask.sum()),'|',' | '.join(cells),'|')
    err = scores.sub(f.y,axis=0).abs()
    all_rows = f.y.notna()
    def group(name,mask):
        row(name,mask,[err.Live,err.Nudge,err.Frozen,err.Frozen-err.Live])
    def header(what):
        print('\n| '+what+' | Cases | Live | Nudge | Frozen | Frozen minus live |')
        print('|---|---:|---:|---:|---:|---:|')
    header('Sample')
    group('All',all_rows)
    for y,pred,label in [(1,0,'Snow called rain'),(0,1,'Rain called snow')]:
        a,b,c = [(scores[k]==pred).astype(float) for k in ['Live','Nudge','Frozen']]
        row(label,f.y==y,[a,b,c,c-a])
    for y,label in [(1,'Snow'),(.5,'Mixed'),(0,'Rain')]:
        group(label+' loss',f.y==y)
    header('Station / pure snow hours')
    for st in ids:
        mask = f.id==st
        group(st+' / '+str(int((mask & f.y.eq(1)).sum()//len(AGES))),mask)
    header('Terrace extremes')
    for y,pred,label in [(1,0,'Snow called rain'),(0,1,'Rain called snow')]:
        a,b,c = [(scores[k]==pred).astype(float) for k in ['Live','Nudge','Frozen']]
        row(label,(f.id=='1068134') & (f.y==y),[a,b,c,c-a])
    header('Reading age')
    for age in AGES:
        group(str(age)+' h',f.age==age)
    header('Live wet bulb, RH or intensity')
    for v,cuts,names in [
        (f.tw,[-1,.5,1.5,3],['Tw < -1','-1 to <0.5','0.5 to <1.5','1.5 to <3','Tw ≥3']),
        (f.rh,[80,90,95],['RH <80','80 to <90','90 to <95','RH ≥95']),
        (f.mm,[.1,.5,2],['mm/h <0.1','0.1 to <0.5','0.5 to <2','mm/h ≥2'])]:
        for j,label in enumerate(names):
            group(label,np.digitize(v,cuts)==j)
    header('Target period (UTC)')
    for year in sorted(f.time.dt.year.unique()):
        group(str(year),f.time.dt.year==year)
    print('\n| Method | Cases | Loss | Change vs live |\n|---|---:|---:|---:|')
    for k in scores:
        row(k,all_rows,[err[k],err[k]-err.Live])
    for k in ['Pooled','Logit','Spread','Frozen']:
        e = abs(cv[k]-f.y)
        row('Cross-fit '+k,all_rows,[e,e-err.Live])
    print('\n| Method | Pure snow cases | Called rain (%) | Change vs live (points) |\n|---|---:|---:|---:|')
    for k in scores:
        miss = scores[k].eq(0).astype(float)
        row(k,f.y==1,[miss,miss-scores.Live.eq(0).astype(float)])
    header('Cross-fit test stations')
    for k in range(3):
        group(', '.join(ids[k::3]),f.id.isin(ids[k::3]))


if __name__ == '__main__':
    import argparse
    from pathlib import Path
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('mode',choices=['test','parity','tables'])
    cli.add_argument('directory',type=Path,nargs='?',default=Path('.'))
    args = cli.parse_args()
    p = pd.read_csv(args.directory/'phase_hours.csv.gz')
    s = pd.read_csv(args.directory/'station_hours.csv.gz')
    p = p[times(p).between('2024-11-01','2026-04-30 23:00')].reset_index(drop=True)
    if args.mode=='test':
        test(p,s)
    elif args.mode=='parity':
        parity(p,s)
    else:
        f = features(p,s,AGES)
        assert f[['tw','nw','mm','y']].notna().all().all()
        tables(f)
