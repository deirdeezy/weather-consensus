# BC weather stations saved every day (from 19 Dec 2026)

**333 openly licensed stations, saved daily on the always-on Mac** to build and test the algorithm across BC. Nothing here is published or read by the app.

| Network | Stations with temperature | What is kept | Licence |
|---|---|---|---|
| Environment and Climate Change Canada | 92 | Daily high, low, rain and snow (all BC climate records, last 14 days each time) | [ECCC Data Server End-use Licence](https://eccc-msc.github.io/open-data/licence/readme_en/) |
| BC Ministry of Environment, air monitoring | 79 | Hourly temperature, rain, humidity, wind | [Open Government Licence BC](https://catalogue.data.gov.bc.ca/dataset/air-quality-and-climate-monitoring-unverified-hourly-air-quality-and-meteorological-data) |
| BC automated snow weather stations | 162 | Hourly temperature, rain, snow depth, snow water | [Open Government Licence BC](https://catalogue.data.gov.bc.ca/dataset/current-season-automated-snow-weather-station-data) |

**Left out, because no open licence was found (checked 19 Dec 2026):** NAV CANADA (owner decision), BC Wildfire ("Access Only" in the BC Data Catalogue), BC highways, BC Hydro's own feed, Metro Vancouver's own feed, Parks Canada, Rio Tinto and others on ECCC's partner list (809 BC partner stations in all). Many air and snow stations run by these owners are still in, through the Province's open files.

**Cautions before scoring:**
- Air and snow values are unverified and hourly, so a day's high and low from them can miss the true peak. Compare with ECCC stations nearby before using them as truth.
- Snow stations are mostly high in the mountains. Towns are not. Score them apart.
- Model runs for all stations are saved from our own Open-Meteo server by `replay_archive.py`. The server keeps about 91 days.

**Run:** `backend/scripts/bc_stations.py --out DIR`, then `replay_archive.py --stations DIR/stations.json`. A station is added when it first appears and never removed.
