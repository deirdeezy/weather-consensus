"""Check the offline station panel, production parity and issue cutoff. Freeze request costs separately."""
import argparse
import json
import numpy as np
import pandas as pd

from score import PANEL, VARS, matrices, params, predict, read, truth
from study import CACHE, END, HERE, LEADS, START, TEST, consensus


def account():
    ledger = pd.DataFrame([json.loads(s) for s in (CACHE/"usage.jsonl").read_text().splitlines()])
    rows = []
    for name,g in ledger.groupby("request",sort=False):
        bill = g[g.basis=="response"]
        if len(g[g.basis=="reservation"])!=1 or len(bill)!=1 or not np.isclose(g.units.sum(),bill.charge.iloc[0]):
            raise ValueError(f"incomplete charge or repeated attempt: {name}")
        rows.append(dict(request=name,utc=pd.to_datetime(g.time.iloc[0],unit="s",utc=True).isoformat(),
                         units=g.units.sum()))
    df = pd.DataFrame(rows)
    df.to_csv(HERE/"results/usage.csv",index=False,float_format="%.7f")
    print(len(df),"charged responses,",df.units.sum(),"units")


def decoder_checks():
    checks = pd.read_csv(CACHE/"decoder-checks.csv",names=["utc","field","product","sites"])
    if checks.duplicated(["utc","field","product"]).any() or set(checks.field)!={"pcp_01h","pcp_06h","TMAX","TMIN"}:
        raise AssertionError("incomplete or duplicated independent check")
    result = checks.groupby(["product","field"]).agg(first_utc=("utc","min"),last_utc=("utc","max"),
                                                     fields=("utc","count"),point_checks=("sites","sum"))
    result.to_csv(HERE/"results/decoder_checks.csv")
    print(result)


def validate():
    observations,model,analyses = (read(n) for n in ("observations","forecasts","analyses"))
    for df,keys in [(observations,["station","date","source"]),(model,["station","date","model","lead"]),
                    (analyses,["station","date","source"])]:
        if df.duplicated(keys).any():
            raise AssertionError("duplicate inputs")
    donors = pd.read_csv(HERE/"results/donors.csv",dtype={"station":str,"donor":str})
    groups = donors.groupby(["station","method"])
    if ((donors.station==donors.donor).any() or not groups.donor.nunique().eq(3).all()
            or set(donors.donor)-{s.id for s in PANEL} or len(groups)!=len(PANEL)*2):
        raise AssertionError("invalid spatial holdout")
    dates = pd.date_range(START,END)
    eligible = []
    worst = 0
    for s in PANEL:
        fcasts = matrices(model,s.id,dates)
        obs = truth(observations,s.id,"station",dates)
        for name in ["ERA5","URMA" if s.id.startswith("US") else "RDPA"]:
            proxy = truth(analyses,s.id,name,dates)
            variables = ["pcp"] if name=="RDPA" else VARS
            for var in variables:
                paired = pd.concat([proxy[var],obs[var]],axis=1).dropna()
                if len(paired)<20:
                    raise AssertionError(f"insufficient observed grid matches: {name} {s.id} {var}")
                corr = paired.iloc[:,0].corr(paired.iloc[:,1])
                if not np.isfinite(corr) or corr<=0:
                    raise AssertionError(f"check grid position or timing {s.id} {name} {var}")
        for lead in LEADS:
            for var in VARS:
                f,y = fcasts[lead,var],obs[var]
                ours,_ = predict(f,params(f,y,lead,var),var)
                prod = consensus.precip_consensus if var=="pcp" else consensus.temperature_consensus
                baseline = prod(f,y,lead).consensus
                use = ours.loc[TEST:].dropna().index
                if not len(use) or not baseline.loc[use].notna().all():
                    raise AssertionError(f"no parity cases: {s.id}/{lead}/{var}")
                gap = (ours.loc[use]-baseline.loc[use]).abs().max()
                if gap>1e-8:
                    raise AssertionError(f"production parity: {s.id} {lead} {var} {gap}")
                worst = max(worst,gap)
                date = use[-1]
                changed = y.mask(y.index>=date-pd.Timedelta(days=lead),99999)
                p1,p2 = params(f,y,lead,var),params(f,changed,lead,var)
                for a,b in zip(p1,p2):
                    pd.testing.assert_series_equal(a.loc[date],b.loc[date])
                eligible.append(dict(station=s.id,name=s.name,terrain=s.terrain,lead=lead,var=var,
                                     dates=len(use.intersection(y.dropna().index)),truth_days=y.loc[TEST:].count()))
    result = pd.DataFrame(eligible)
    if result.station.nunique()<20 or result.dates.min()<1:
        raise AssertionError("missing scored station/lead/variable")
    result.to_csv(HERE/"results/coverage.csv",index=False)
    print(f"{len(result)} station/lead/variable parity and cutoff checks; max absolute difference {worst:.3g}")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--account",action="store_true")
    ap.add_argument("--decoder-log",action="store_true")
    args=ap.parse_args()
    if args.account:
        account()
    elif args.decoder_log:
        decoder_checks()
    else:
        validate()
