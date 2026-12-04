#!/bin/sh
# To-do #71 inputs. Run from the repo root: sh docs/research/terrace_station/fetch.sh
# Writes to the git-ignored data/cache/terrace_station/. Terrace A (1068134) is a
# NAV CANADA-operated station: its values are for internal comparison only, never committed.
set -e
D=data/cache/terrace_station; mkdir -p "$D/om"
for id in 1068131 1068134; do
  curl -s "https://api.weather.gc.ca/collections/climate-daily/items?f=json&CLIMATE_IDENTIFIER=$id&datetime=2024-01-01/2026-12-03&limit=2000&properties=LOCAL_DATE,MAX_TEMPERATURE,MIN_TEMPERATURE,MAX_TEMPERATURE_FLAG,MIN_TEMPERATURE_FLAG" -o "$D/d3_$id.json"
done
curl -s "ftp://ftp.env.gov.bc.ca/pub/outgoing/AIR/Hourly_Raw_Air_Data/Year_to_Date/STATION_DATA/E300350.csv" -o "$D/E300350.csv"
uv run python docs/research/terrace_station/fetch_om.py "$D/om/terrace_town_day1.json"   # 1 Open-Meteo call, about 24 weighted
