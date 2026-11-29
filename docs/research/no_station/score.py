"""Offline leave-one-station-out and walk-forward replay. No production imports this file."""
import argparse
import warnings

import numpy as np
import pandas as pd
from study import AIR, END, HERE, LEADS, MODELS, START, STATIONS, TEST, consensus, distance
from wxc import certainty
from transfer import train, donor_at_issue

PANEL = [s for s in STATIONS if s.id!="11790J1"]  # insufficient pre-July truth at Yoho
VARS = ("tmax","tmin","pcp")
AIR_TEST = "2026-02-01"
BLOCK, REPS, SEED = 7, 2000, 3740
LOCAL = "local"
RAW = "mean"


def read(name):
    return pd.read_csv(HERE/(name+".csv.gz"),dtype={"station":str},parse_dates=["date"])


def matrices(df,site,dates):
    rows = df[df.station==site]
    return {(lead,v):rows[rows.lead==lead].pivot(index="date",columns="model",values=v).reindex(
        index=dates,columns=MODELS) for lead in LEADS for v in VARS}


def truth(df,site,source,dates):
    return df[(df.station==site)&(df.source==source)].set_index("date").reindex(dates)


def params(f,y,lead,var,lag=0):
    if var!="pcp":
        return train(f,y,lead+lag)
    mae = consensus._trailing(f.sub(y,axis=0).abs(),lead+lag,consensus.WEIGHT_DAYS,20)
    return f*0, mae


def predict(f, stats, var):
    bias,err = stats
    present = f.notna()
    use = present & bias.notna() & err.gt(0) & np.isfinite(err)
    # Keep identical model rosters, and drop days on which the method cannot train all available sources.
    ok = (use==present).all(axis=1) & (use.sum(axis=1)>=3)
    w = (1/err).where(use)
    w = w.div(w.sum(axis=1),axis=0)
    if var!="pcp":
        w = consensus.apply_guardrails(w)
    corrected = f-bias
    estimate = (corrected*w).sum(axis=1).where(ok)
    spread = ((corrected.sub(estimate,axis=0)**2*w).sum(axis=1)**.5).where(ok)
    return estimate,spread


def terrain(s):
    if "coast" in s.terrain:
        return "coast"
    if "mountain" in s.terrain:
        return "mountain"
    return "plains"


def neighbours(forecasts):
    # Percentiles of the pre-test forecasts only. End before the earliest held-out issue.
    features = {}
    for s in PANEL:
        metrics = []
        for v in VARS:
            raw = forecasts[s.id][1,v].loc[:"2026-06-20"].mean(axis=1)
            metrics.extend(raw.quantile([.1,.5,.9]))
        features[s.id] = metrics
    features = pd.DataFrame(features).T
    selected = {}
    for s in PANEL:
        others = [d for d in PANEL if d!=s]
        def terrain_distance(d):
            return np.hypot(distance(s,d),.3*abs(s.height-d.height)) + 180*(terrain(s)!=terrain(d))
        scales = features.drop(index=s.id).std().replace(0,1)
        scores = ((features-features.loc[s.id])/scales).pow(2).sum(axis=1)
        selected[s.id] = {"terrain":sorted(others,key=terrain_distance)[:3],
                          "analogue":sorted(others,key=lambda d:scores[d.id])[:3]}
    return selected


def pooled(stats, donors, target):
    pairs = [donor_at_issue(stats[d.id],d,target) for d in donors]
    # At least two donors must support each parameter. Pool each model's bias and error separately.
    result = []
    for group in zip(*pairs):
        cube = np.stack([frame.to_numpy() for frame in group])
        count = np.isfinite(cube).sum(axis=0)
        mean = np.nansum(cube,axis=0)/np.where(count>=2,count,np.nan)
        result.append(pd.DataFrame(mean,index=group[0].index,columns=group[0].columns))
    return tuple(result)


def score_panel(model,obs,grid):
    dates = pd.date_range(START,END)
    fcasts = {s.id:matrices(model,s.id,dates) for s in PANEL}
    targets = {s.id:truth(obs,s.id,"station",dates) for s in PANEL}
    choices = neighbours(fcasts)
    scores,diagnostics,donors = [],[],[]
    for s in PANEL:
        for method,sites in choices[s.id].items():
            for d in sites:
                donors.append(dict(station=s.id,method=method,donor=d.id,km=distance(s,d),height_difference_m=d.height-s.height))
    for lead in LEADS:
        for var in VARS:
            trained = {s.id:params(fcasts[s.id][lead,var],targets[s.id][var],lead,var) for s in PANEL}
            for s in PANEL:
                f,y = fcasts[s.id][lead,var],targets[s.id][var]
                raw = f.mean(axis=1).where(f.count(axis=1)>=3)
                predictions = {RAW:raw,LOCAL:predict(f,trained[s.id],var)[0]}
                for kind,sites in choices[s.id].items():
                    pooled_stats = pooled(trained,sites,s)
                    pred,_ = predict(f,pooled_stats,var)
                    predictions[kind] = pred
                    if kind=="terrain":
                        predictions["half_terrain"] = (raw+pred)/2
                        if var!="pcp":
                            predictions["terrain_weights"] = predict(f,(f*0,pooled_stats[1]),var)[0]
                family = {"ERA5":"ecmwf_ifs","URMA":"gfs_seamless","RDPA":"gem_seamless"}
                analyses = ["ERA5"] + (["URMA"] if s.id.startswith("US") else ["RDPA"] if var=="pcp" else [])
                for name in analyses:
                    proxy = truth(grid,s.id,name,dates)[var]
                    lag = 5 if name=="ERA5" else 1
                    predictions[name] = predict(f,params(f,proxy,lead,var,lag),var)[0]
                    parent = family[name]
                    def advantage(reference):
                        errors = f.sub(reference,axis=0).abs()
                        return errors.drop(columns=parent).mean(axis=1)-errors[parent]
                    available = predictions[name].notna() & predictions[LOCAL].notna()
                    effect = (advantage(proxy)-advantage(y)).where(available)
                    diag = pd.DataFrame({"value":effect}).loc[TEST:].dropna().rename_axis("date").reset_index()
                    diagnostics.append(diag.assign(station=s.id,lead=lead,var=var,method=name))
                    if name=="URMA" and var!="pcp":
                        background = truth(grid,s.id,"URMA background",dates)[var]
                        # Change in the first guess's advantage over the raw forecast members.
                        def bg_advantage(reference):
                            return f.sub(reference,axis=0).abs().mean(axis=1)-(background-reference).abs()
                        diff = (bg_advantage(proxy)-bg_advantage(y)).where(available).loc[TEST:].dropna()
                        diagnostics.append(diff.rename("value").rename_axis("date").reset_index().assign(
                            station=s.id,lead=lead,var=var,method="URMA background"))
                frame = pd.DataFrame(predictions).sub(y,axis=0).abs()
                frame["models"] = f.count(axis=1)
                if var=="pcp":
                    prob = f.ge(consensus.WET_MM).sum(axis=1)/f.count(axis=1)
                    frame["wet_brier"] = (prob-y.ge(consensus.WET_MM))**2
                scores.append(frame.loc[TEST:].rename_axis("date").reset_index().assign(station=s.id,lead=lead,var=var))
        print("scored lead",lead,flush=True)
    return pd.concat(scores),pd.concat(diagnostics),pd.DataFrame(donors)


def score_air(model,obs):
    dates = pd.date_range("2025-11-01","2026-10-30")
    rows,calibration,bias_rows = [],[],[]
    for site in ["1064324","terrace","mk-bay-marina"]:
        panel = site=="1064324"
        proxies = list(AIR) if panel else ["E300350" if site=="terrace" else "E282711"]
        refs = {p:truth(obs,site,p,dates) for p in proxies}
        if panel:
            stacked = pd.concat(refs.values(),keys=refs.keys(),names=["source","date"])
            median = stacked[list(VARS)[:2]].groupby(level="date").median()
            refs["air_median"] = median.where(stacked[list(VARS)[:2]].groupby(level="date").count()>=4)
            refs["forest_hourly"] = truth(obs,site,"forest_hourly",dates)
            refs[LOCAL] = truth(obs,site,"station",dates)
        check = refs[LOCAL] if panel else refs[proxies[0]]
        fs = matrices(model,site,dates)
        for var in VARS[:2]:
            for name,ref in refs.items():
                if panel and name!=LOCAL:
                    b = (ref[var]-check[var]).loc[AIR_TEST:].dropna()
                    bias_rows.extend(dict(station=site,date=d,var=var,method=name,value=v) for d,v in b.items())
            for lead in LEADS:
                f = fs[lead,var]
                pred = {RAW:f.mean(axis=1).where(f.count(axis=1)>=3)}
                for name,ref in refs.items():
                    pred[name],spread = predict(f,params(f,ref[var],lead,var),var)
                    if var=="tmax":
                        mae = consensus.consensus_trailing_mae(pred[name],ref[var],lead)
                        prob = certainty.certainty(mae,spread,consensus.spread_reference(spread,lead))
                        miss = (pred[name]-check[var]).abs()
                        c = pd.DataFrame({"p":prob, "hit":(miss<=certainty.TOLERANCE_C).where(miss.notna())}).dropna()
                        c["hit"] = c.hit.astype(float)
                        calibration.append(c.loc[AIR_TEST:].rename_axis("date").reset_index().assign(
                            station=site,lead=lead,method=name))
                err = pd.DataFrame(pred).sub(check[var],axis=0).abs()
                rows.append(err.loc[AIR_TEST:].rename_axis("date").reset_index().assign(station=site,var=var,lead=lead))
    return pd.concat(rows),pd.concat(calibration),pd.DataFrame(bias_rows)


def interval(rows,key,spatial=False):
    """Fixed-panel, equal-station statistic. Jointly resample the same calendar blocks at every site/lead."""
    a = rows.groupby(["date","station"])[key].mean().unstack()
    a = a.reindex(pd.date_range(a.index.min(),a.index.max())).to_numpy()
    rng = np.random.default_rng(SEED)
    n = len(a)
    starts = rng.integers(0,n,size=(REPS,(n+BLOCK-1)//BLOCK))
    indexes = ((starts[:,:,None]+np.arange(BLOCK))%n).reshape(REPS,-1)[:,:n]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore",category=RuntimeWarning)  # resampled time block can miss one station
        site_means = np.nanmean(a[indexes],axis=1)
        if spatial and a.shape[1]>1:
            sites = rng.integers(0,a.shape[1],size=site_means.shape)
            site_means = np.take_along_axis(site_means,sites,axis=1)
        reps = np.nanmean(site_means,axis=1)
    return float(np.nanmean(np.nanmean(a,axis=0))), *np.nanquantile(reps,[.025,.975])


def metric_row(f, method, reference, **keys):
    cols = list(dict.fromkeys([method,reference,RAW]))
    sub = f.dropna(subset=cols).copy()
    if sub.empty:
        return None
    sub["gain"] = sub[reference]-sub[method]
    val,lo,hi = interval(sub,"gain",spatial=True)
    mae,mae_lo,mae_hi = interval(sub,method,spatial=True)
    ref_mae,ref_lo,ref_hi = interval(sub,reference,spatial=True)
    return dict(**keys,method=method,reference=reference,sites=sub.station.nunique(),cases=len(sub),
                mae=mae,mae_lo=mae_lo,mae_hi=mae_hi,ref_mae=ref_mae,ref_lo=ref_lo,ref_hi=ref_hi,gain=val,lo=lo,hi=hi)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("part",choices=["air","panel"])
    args = ap.parse_args()
    model,obs = read("forecasts"),read("observations")
    results = HERE/"results"
    results.mkdir(exist_ok=True)
    def write(df,name):
        df.to_csv(results/(name+".csv"),index=False,float_format="%.7f")
    if args.part=="panel":
        scores,diag,donors = score_panel(model,obs,read("analyses"))
        write(donors,"donors")
        outputs,per_site,parents,wet,site_totals,comparisons = [],[],[],[],[],[]
        for var,s in scores.groupby("var"):
            for lead,f in [("all",s),*s.groupby("lead")]:
                for method in [LOCAL,"terrain","half_terrain","analogue","ERA5","URMA","RDPA"] + (["terrain_weights"] if var!="pcp" else []):
                    for reference in ([RAW] if method==LOCAL else [RAW,LOCAL]):
                        row = metric_row(f.dropna(subset=[LOCAL]),method,reference,lead=lead,var=var)
                        if row:
                            outputs.append(row)
                geographic = "terrain" if var=="pcp" else "half_terrain"
                contenders = ["RDPA","URMA","ERA5","analogue"] + (["terrain"] if var!="pcp" else [])
                for method in contenders:
                    row = metric_row(f.dropna(subset=[LOCAL]),method,geographic,lead=lead,var=var)
                    if row:
                        comparisons.append(row)
                if var=="pcp":
                    p = f.dropna(subset=[LOCAL,"wet_brier"])
                    wet.append(dict(lead=lead,cases=len(p),brier=interval(p,"wet_brier")[0]))
            for site,f in s.groupby("station"):
                for method in [LOCAL,"terrain","half_terrain","analogue","ERA5","URMA","RDPA"]:
                    q = f.dropna(subset=[LOCAL,method,RAW])
                    if not q.empty:
                        by_date = q.groupby("date")[[method,RAW]].mean()
                        gain = (by_date[RAW]-by_date[method]).mean()
                        site_totals.append(dict(station=site,var=var,method=method,gain=gain))
            for (site,lead),f in s.groupby(["station","lead"]):
                for method in [LOCAL,"terrain","half_terrain","analogue","ERA5","URMA","RDPA"] + (["terrain_weights"] if var!="pcp" else []):
                    q = f.dropna(subset=[LOCAL,method,RAW])
                    if len(q):
                        per_site.append(dict(station=site,lead=lead,var=var,method=method,cases=len(q),
                            mae=q[method].mean(),mean_mae=q[RAW].mean(),local_mae=q[LOCAL].mean(),
                            min_models=q.models.min(),max_models=q.models.max()))
        for (method,var),f in diag.groupby(["method","var"]):
            val,lo,hi=interval(f,"value",spatial=True)
            parents.append(dict(method=method,var=var,sites=f.station.nunique(),cases=len(f),relative_advantage=val,lo=lo,hi=hi))
        write(pd.DataFrame(outputs),"panel")
        write(pd.DataFrame(per_site),"station_leads")
        write(pd.DataFrame(site_totals),"station_gains")
        write(pd.DataFrame(comparisons),"paired_fallbacks")
        write(pd.DataFrame(parents),"parent")
        write(pd.DataFrame(wet),"wet")
    else:
        scores,cert,bias = score_air(model,obs)
        output,cal,offsets = [],[],[]
        for (site,var),s in scores.groupby(["station","var"]):
            for lead,f in [("all",s),*s.groupby("lead")]:
                if site=="1064324":
                    f = f.dropna(subset=[LOCAL])
                for method in [LOCAL,"forest_hourly",*AIR,"E300350","air_median"]:
                    if method not in f:
                        continue
                    for ref in ([RAW,LOCAL] if site=="1064324" and method!=LOCAL else [RAW]):
                        row = metric_row(f,method,ref,station=site,var=var,lead=lead)
                        if row:
                            output.append(row)
        for (site,method),f in cert.groupby(["station","method"]):
            for group,c in [("all",f),*f.groupby("lead"),*f.groupby(pd.cut(f.p,[0,.5,.75,1],labels=["low","medium","high"]),observed=True)]:
                c=c.assign(gap=c.p-c.hit,brier=(c.p-c.hit)**2)
                val,lo,hi = interval(c,"gap")
                cal.append(dict(station=site,method=method,group=group,cases=len(c),said=interval(c,"p")[0],hit=interval(c,"hit")[0],
                                brier=interval(c,"brier")[0],gap=val,lo=lo,hi=hi))
        for (method,var),f in bias.groupby(["method","var"]):
            val,lo,hi=interval(f,"value")
            offsets.append(dict(method=method,var=var,days=len(f),proxy_minus_true=val,lo=lo,hi=hi))
        write(pd.DataFrame(output),"air")
        write(pd.DataFrame(cal),"certainty")
        write(pd.DataFrame(offsets),"proxy_bias")


if __name__=="__main__":
    main()
