"""To-do #71: one Open-Meteo Previous Runs call (9 models, day 1, Terrace town point). Run from the repo root."""
import json,sys,urllib.parse
sys.path.insert(0,'backend')
from wxc import openmeteo as om
models=["ecmwf_ifs","ecmwf_aifs025_single","ncep_gfs_seamless","cmc_gem_seamless","dwd_icon_seamless","ukmo_seamless","jma_seamless","cma_grapes_global","meteofrance_seamless"]
q=dict(latitude=54.52167,longitude=-128.6075,elevation=81,hourly="temperature_2m_previous_day1",models=",".join(models),start_date="2025-11-20",end_date="2026-12-02",timezone="GMT")
url=om.PREVIOUS_RUNS+"?"+urllib.parse.urlencode(q)
d=om.get_json(url)
json.dump(d,open(sys.argv[1],'w'))
print(om.usage_summary())
