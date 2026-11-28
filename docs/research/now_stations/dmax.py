import pandas as pd, json, sys
W, D = sys.argv[1], sys.argv[2]
A = pd.read_pickle(f"{W}/obs.pkl")
d = pd.DataFrame([f["properties"] for f in json.load(open(f"{D}/forest/daily.json"))["features"]])
d["date"] = pd.to_datetime(d.LOCAL_DATE).dt.date
T = A[("forest", "T")]
# climate day 06 UTC to 06 UTC (as the repo scores); hourly instantaneous values
cd = (T.index - pd.Timedelta(hours=6)).date
g = T.groupby(cd).agg(["max", "min", "count"])
g = g[g["count"] >= 22]
m = d.set_index("date").join(g, how="inner").dropna()
print("days", len(m))
print("daily high: ECCC max minus max of hourly values, mean", round((m.MAX_TEMPERATURE - m["max"]).mean(), 2),
      "median", (m.MAX_TEMPERATURE - m["max"]).median(), "share > 1C", round(((m.MAX_TEMPERATURE - m["max"]) > 1).mean(), 3))
print("daily low: hourly min minus ECCC min, mean", round((m["min"] - m.MIN_TEMPERATURE).mean(), 2))
# AQ hourly means vs Forest instantaneous: smoothing check at Whitesail (1.5 km): mean diff of daily max
for s in ("whitesail", "riverlodge", "haisla"):
    Ts = A[(s, "T")]; gs = Ts.groupby((Ts.index - pd.Timedelta(hours=6)).date).agg(["max", "count"]); gs = gs[gs["count"] >= 22]
    j = m.join(gs, rsuffix="_s", how="inner")
    print(s, "ECCC Forest daily max minus station max of hourly means: mean", round((j.MAX_TEMPERATURE - j["max_s"]).mean(), 2), "days", len(j))
