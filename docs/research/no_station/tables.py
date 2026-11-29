"""Render or verify the numeric tables embedded in the owner handoff."""
import argparse
import re

import pandas as pd
from score import AIR_TEST, BLOCK, PANEL, REPS, SEED
from study import AIR, END, HERE, LEADS, MODELS, ROOT, START, TEST

REPORT = ROOT / "docs/handoff/37-40-no-station.md"
NAMES = {"mean":"Plain model mean","local":"Local Consensus","terrain":"Geography and terrain",
         "half_terrain":"Half terrain adjustment","terrain_weights":"Terrain weights only",
         "analogue":"Forecast analogues","ERA5":"ERA5","URMA":"URMA, US","RDPA":"CaPA/RDPA, Canada",
         "URMA background":"URMA, actual first guess","forest_hourly":"Forest Ave hourly spots","air_median":"Network median",**AIR}
LABEL = {"tmax":"High","tmin":"Low","pcp":"Rain"}


def result(name):
    return pd.read_csv(HERE/"results"/(name+".csv"),dtype={"lead":str,"station":str})


def num(x):
    if 0<abs(x)<.001:
        return f"{x:.4f}"
    return f"{x:.3f}" if 0<abs(x)<.01 else f"{x:.2f}"


def unit(x,var):
    return num(x) if var=="pcp" else f"{num(x)} [{num(x*1.8)}]"


def bounds(lo,hi,var):
    c=f"{num(lo)} to {num(hi)}"
    return c if var=="pcp" else f"{c} [{num(lo*1.8)} to {num(hi*1.8)}]"


def table(headers,rows):
    def line(row):
        return "| "+" | ".join(str(x) for x in row)+" |"
    return "\n".join([line(headers),line(["---"]*len(headers)),*[line(r) for r in rows]])


def blocks():
    p,a,cert = result("panel"),result("air"),result("certainty")
    gap = p[(p.method=="local")&(p.reference=="mean")].set_index(["var","lead"])
    tables = []
    for var in LABEL:
        rows = []
        for lead in [*map(str,LEADS),"all"]:
            r = gap.loc[var,lead]
            rows.append([lead,int(r.cases),unit(r.ref_mae,var),unit(r.mae,var),unit(r.gain,var),bounds(r.lo,r.hi,var)])
        tables.append("**"+LABEL[var]+(" (mm).**" if var=="pcp" else " (°C [°F]).**")+"\n\n"+
                      table(["Lead","Pairs","Plain mean MAE","Local MAE","Gain from local","95% interval for gain"],rows))
    amounts = []
    for var in LABEL:
        r = gap.loc[var,"all"]
        amounts.append(f"{LABEL[var].lower()} {bounds(r.ref_lo,r.ref_hi,var)}")
    tables.append("The plain mean’s all-lead 95% MAE intervals were " + ", ".join(amounts) +
                  ", in °C [°F] for temperature and mm for rain.")
    wet = result("wet").set_index("lead")
    tables.append(f"The shared wet-day vote had a Brier score of {wet.loc['all','brier']:.3f} across leads, "
                  f"from {wet.loc['1','brier']:.3f} at day one to {wet.loc['7','brier']:.3f} at day seven. "
                  "Lower is better. [Wet-day results](../research/no_station/results/wet.csv)")
    local_sites = result("station_leads")
    local_sites = local_sites[local_sites.method=="local"]
    def roster(lead):
        rows = local_sites[local_sites.lead==str(lead)]
        lower,upper = int(rows.min_models.min()),int(rows.max_models.max())
        return str(lower) if lower==upper else f"{lower} to {upper}"
    tables.append(f"The scored source counts were {roster(1)} at day one and {roster(7)} at day seven.")
    out = {"gap":"\n\n".join(tables)}
    rows = []
    for r in p[(p.lead=="all")&(p.reference=="mean")&(p.method!="local")].itertuples():
        rows.append([NAMES[r.method],LABEL[r.var],int(r.sites),int(r.cases),unit(r.mae,r.var),unit(r.gain,r.var),bounds(r.lo,r.hi,r.var)])
    out["fallback"] = table(["Training method","Target","Sites","Pairs","MAE","Gain over plain mean","95% interval for gain"],rows)
    site_gains = result("station_gains")
    rows = []
    for var,method in [("tmax","half_terrain"),("tmin","half_terrain"),("pcp","terrain")]:
        gain = site_gains[(site_gains.method==method)&(site_gains["var"]==var)]
        rows.append([LABEL[var],NAMES[method],f"{(gain.gain>0).sum()} / {len(gain)}",
                     unit(gain.gain.min(),var),unit(gain.gain.max(),var)])
    out["fallback"] += "\n\nTransfer performance varied by site. Negative gains are increases in error.\n\n"+table(
        ["Target","Geographic fallback","Sites improved","Worst site gain","Best site gain"],rows)
    official = result("paired_fallbacks")
    rows = [[NAMES[r.method],LABEL[r.var],NAMES[r.reference],unit(r.gain,r.var),bounds(r.lo,r.hi,r.var)]
            for r in official[(official.lead=="all") & official.method.isin(["URMA","RDPA"])].itertuples()]
    out["fallback"] += "\n\nHead-to-head, on identical sites, dates, leads and model rosters, positive values favour the analysis.\n\n"+table(
        ["Analysis","Target","Geographic comparator","Analysis gain","95% interval"],rows)
    out["parent"] = table(["Analysis","Target","Change in family advantage","95% interval"],[
        [NAMES[r.method],LABEL[r.var],unit(r.relative_advantage,r.var),bounds(r.lo,r.hi,r.var)]
        for r in result("parent").itertuples()])
    a = a[a.lead=="all"]
    kit = a[(a.station=="1064324")&(a.reference=="mean")].set_index(["method","var"])
    rows=[]
    for method in ["local","forest_hourly",*AIR,"air_median"]:
        h,l = (kit.loc[method,v] for v in ["tmax","tmin"])
        rows.append([NAMES[method],unit(h.mae,"tmax"),bounds(h.lo,h.hi,"tmax"),unit(l.mae,"tmin"),bounds(l.lo,l.hi,"tmin")])
    out["air"]=table(["Training reference","High MAE","95% interval for high gain over mean",
                      "Low MAE","95% interval for low gain over mean"],rows)
    bias = result("proxy_bias").set_index(["method","var"])
    spot_h,spot_l = (bias.loc["forest_hourly",v].proxy_minus_true for v in ("tmax","tmin"))
    air_h,air_l = (bias.loc["air_median",v].proxy_minus_true for v in ("tmax","tmin"))
    out["air"] += (f"\n\nAt Forest Ave itself, hourly spot readings put the high {unit(abs(spot_h),'tmax')} "
                   f"below the daily maximum and the low {unit(spot_l,'tmin')} above the daily minimum on average. "
                   f"The network median's corresponding offsets were {unit(abs(air_h),'tmax')} below and "
                   f"{unit(air_l,'tmin')} above, in °C [°F].")
    c = cert[(cert.station=="1064324")&(cert.group=="all")].set_index("method")
    def pct(x):
        return f"{100*x:.1f}%"
    rows=[]
    for method in ["local","air_median","E282711"]:
        r = c.loc[method]
        rows.append([NAMES[method],pct(r.said),pct(r.hit),f"{100*r.lo:.1f} to {100*r.hi:.1f}",f"{r.brier:.3f}"])
    out["air"] += "\n\nCertainty is the probability of a high within 2 °C [3.6 °F]. Positive gaps mean overconfidence.\n\n" + table(
        ["Training reference","Predicted hit rate","Forest Ave hit rate","95% interval for predicted minus observed (points)","Brier"],rows)
    rows=[]
    for r in a[(a.station!="1064324")&(a.reference=="mean")].itertuples():
        rows.append(["Terrace" if r.station=="terrace" else "MK Bay Marina",LABEL[r.var],unit(r.ref_mae,r.var),
                     unit(r.mae,r.var),bounds(r.lo,r.hi,r.var)])
    out["sites"]=table(["Place","Proxy target","Plain mean MAE","Proxy-tuned MAE","95% interval for gain"],rows)
    places = cert[(cert.station!="1064324")&(cert.group=="all")].set_index("station")
    terrace,marina = (places.loc[site] for site in ("terrace","mk-bay-marina"))
    out["sites"] += (f"\n\nAgainst its own hourly proxy, Terrace predicted {pct(terrace.said)} within tolerance "
                     f"and recorded {pct(terrace.hit)}. MK Bay Marina predicted {pct(marina.said)} and recorded "
                     f"{pct(marina.hit)}. Neither place has an independent daily-extreme hit rate in this replay.")
    usage = result("usage")
    eligible = result("coverage")
    canada = sum(not s.id.startswith("US") for s in PANEL)
    out["design"] = (f"The panel has **{len(PANEL)} stations** ({canada} Canadian and {len(PANEL)-canada} US). "
        f"Forecasts start {START}. The held-out dates run from {TEST} through {END} "
        f"({len(pd.date_range(TEST,END))} calendar days). The scorer tested {len(MODELS)} configured models at leads "
        f"{min(LEADS)} to {max(LEADS)}. Each station, variable and lead contributed "
        f"{eligible.dates.min()} to {eligible.dates.max()} verified dates. Yoho Park lacked sufficient pre-test history and was excluded. "
        f"The longer BC replay uses a {AIR_TEST} to 2026-10-30 holdout. The intervals use {REPS:,} "
        f"bootstrap draws, {BLOCK}-day blocks and seed {SEED}. The full study used **{usage.units.sum():,.1f} "
        f"weighted Open-Meteo units**, confirmed on {len(usage)} responses. "
        "[Coverage](../research/no_station/results/coverage.csv) · [Charges](../research/no_station/results/usage.csv)")
    return out


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--check",action="store_true")
    check=ap.parse_args().check
    original=REPORT.read_text()
    new=original
    for key,value in blocks().items():
        begin,end=f"<!-- start {key} -->",f"<!-- end {key} -->"
        pattern=f"{begin}.*?{end}"
        new,count=re.subn(pattern,lambda _:f"{begin}\n{value}\n{end}",new,flags=re.S)
        if count!=1:
            raise ValueError(f"missing or duplicate table {key}")
    if check:
        if original!=new:
            raise SystemExit("handoff tables differ from the measured results")
        print("All handoff tables match the results.")
    else:
        REPORT.write_text(new)


if __name__=="__main__":
    main()
