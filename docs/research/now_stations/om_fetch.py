"""Open-Meteo Historical Forecast API: first-guess history at each station point.
Docs: https://open-meteo.com/en/docs/historical-forecast-api"""
import json, time, urllib.request, urllib.parse, sys, os
OUT=sys.argv[1]
PTS={"forest":(54.056434,-128.604077,106),"whitesail":(54.066909,-128.639131,94),
 "riverlodge":(54.05389,-128.671436,18),"industrial":(54.061,-128.688,21),
 "haulrd":(54.029194,-128.70269,11),"yachtclub":(54.0,-128.692,2),
 "haisla":(53.973228,-128.650768,5),"kitpark":(54.1696,-128.5759,55)}
MODELS=["ecmwf_ifs","gfs_seamless","gem_seamless","icon_seamless","ukmo_seamless"]
YRS=[("2023-01-01","2023-12-31"),("2024-01-01","2024-12-31"),("2025-01-01","2025-12-31"),("2026-01-01","2026-11-27")]
VARS="temperature_2m,dew_point_2m,precipitation,snowfall"
UA="weather-consensus-research/0.1"
for p,(la,lo,el) in PTS.items():
  for m in MODELS:
    for a,b in YRS:
      fn=f"{OUT}/{p}_{m}_{a[:4]}.json"
      if os.path.exists(fn): continue
      q=dict(latitude=la,longitude=lo,elevation=el,hourly=VARS,models=m,start_date=a,end_date=b,timezone="GMT")
      url="https://historical-forecast-api.open-meteo.com/v1/forecast?"+urllib.parse.urlencode(q)
      for k in range(5):
        try:
          r=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":UA}),timeout=120)
          d=json.load(r); open(fn,"w").write(json.dumps(d)); break
        except Exception as e:
          print("retry",p,m,a,e,flush=True); time.sleep(30*(k+1))
      time.sleep(2.5)
  print("done",p,flush=True)
