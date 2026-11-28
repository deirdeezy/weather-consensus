import csv,sys,math
P={"kitimat":(54.0536,-128.6336),"terrace":(54.4686,-128.5783),"lakelse":(54.3958,-128.5236),"mkbay":(54.004,-128.652)}
def hav(a,b,c,d):
    r=math.radians;R=6371
    x=math.sin(r(c-a)/2)**2+math.cos(r(a))*math.cos(r(c))*math.sin(r(d-b)/2)**2
    return 2*R*math.asin(math.sqrt(x))
for fn in sys.argv[1:]:
    rows=list(csv.DictReader(open(fn,encoding='utf-8-sig',errors='replace')))
    keys=rows[0].keys()
    lat=[k for k in keys if 'lat' in k.lower()][0]; lon=[k for k in keys if 'lon' in k.lower()][0]
    for r in rows:
        try: la=float(r[lat]); lo=float(r[lon])
        except: continue
        if lo>0: lo=-lo
        ds={k:hav(v[0],v[1],la,lo) for k,v in P.items()}
        if min(ds.values())<=30:
            print(fn.split('_')[1], {k:round(v,1) for k,v in ds.items()}, r)
