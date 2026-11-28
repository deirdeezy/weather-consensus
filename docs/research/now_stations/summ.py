import pandas as pd, sys
W=sys.argv[1]; P=sys.argv[2]
def wm(df,cols):
    return {c: round((df[c]*df.n).sum()/df.n.sum(),2) for c in cols if c in df}
for var in ("T","Td"):
  for lag in ("real","fresh"):
    a=pd.read_csv(f"{W}/{P}score_{var}_{lag}_all.csv"); b=pd.read_csv(f"{W}/{P}score_{var}_{lag}_all_nocurrent.csv")
    town=[s for s in b.station if s!="kitpark"]
    print(var,lag,"| all targets, no current:",wm(b,["nearest","average","fg","blend","blend_off"]), "w2:",wm(b,["nearest_w2","average_w2","fg_w2","blend_w2"]))
    print(var,lag,"| town targets (no kitpark), no current:",wm(b[b.station.isin(town)],["nearest","average","fg","blend","blend_off"]))
    print(var,lag,"| non-forest targets incl current:",wm(a[a.station!="forest"],["current","nearest","average","fg","blend","blend_off"]), wm(a[a.station!="forest"],["current_w2","blend_w2"]))
    print(var,lag,"| non-forest town targets incl current:",wm(a[(a.station!="forest")&(a.station!="kitpark")],["current","nearest","average","fg","blend","blend_off"]))
  for nm in ("season","tod"):
    b=pd.read_csv(f"{W}/{P}score_{var}_real_{nm}_nocurrent.csv")
    a=pd.read_csv(f"{W}/{P}score_{var}_real_{nm}.csv"); a=a[a.station!="forest"]
    rows=[]
    for g,d in b.groupby("group"):
        r={"group":g,"n":int(d.n.sum()),**wm(d,["nearest","average","fg","blend"])}
        da=a[a.group==g]; r["current(non-forest)"]=wm(da,["current"])["current"]; r["blend(non-forest)"]=wm(da,["blend"])["blend"]; r["n_nf"]=int(da.n.sum())
        rows.append(r)
    print(var,"real",nm); print(pd.DataFrame(rows).to_string(index=False))
