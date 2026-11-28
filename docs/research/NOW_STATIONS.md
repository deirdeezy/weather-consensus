# Current weather ("now") from several stations: research

Research done 28 Nov 2026. Owner decisions the same day are in section 5; what was built is in `docs/BUILD_PLAN.md` (Stage 4). Every number below comes from the scripts in `docs/research/now_stations/` (run order in its README), run on 28 Nov 2026 against data downloaded that day, unless it is labelled **docs** (quoted from a cited source), **estimate** or **small sample**. Downloads were made from a development machine, not a GitHub runner. No downloaded data is in the repo: the scripts fetch it again. BC Wildfire and BC highways data were used for internal checks only; this report carries summary numbers from them, never their readings.

Units: temperature misses in °C with °F in brackets (a 1 °C miss is a 1.8 °F miss); distances in km (1 km = 0.62 mi).

## Answer first
- **Use the BC Ministry of Environment air stations in Kitimat (6 of them) with Forest Ave.** They report temperature and wind every hour (Whitesail and Industrial Ave also humidity), were up 96 to 98% of hours from Jan 2023 to Nov 2026, are under the Open Government Licence BC, and cost one 45 KB request an hour.
- **Temperature: the blend beats "Forest Ave only".** Hiding one station at a time (Jan 2024 to Nov 2026, about 25,000 hours per station), the blend missed by **0.67 °C (1.2 °F)** on average, within 2 °C (3.6 °F) 95% of hours. "Forest Ave only" missed the other spots by 0.93 °C (1.7 °F), a plain average 0.88 °C (1.6 °F), the nearest station 1.04 °C (1.9 °F), the model first guess alone 1.20 °C (2.2 °F).
- **Dew point: a tie.** Blend 0.68 °C, plain average 0.68 °C, Forest Ave only 0.71 °C on the spots it can be scored. Humidity derived from blended temperature and dew point was best at Forest Ave (miss 4.3 % points vs 5.3 to 6.1 for the alternatives).
- **Rain or snow now: Kitimat's own gauge stays the source.** If it were gone, the nearest other gauge (KITPARK, 13 km) caught 72% of wet hours (32% of its wet calls false), no better than the models (86% caught, 34% false). Only 2 gauges: **small network**.
- **Cheapest is also best: 0 extra Open-Meteo calls.** The first guess at every station can be the place's own forecast hour shifted for elevation. That beat per-station model pulls (0.67 vs 0.75 °C).
- **A second "now" run late in the hour** would use newer readings: 0.67 → 0.60 °C (1.1 °F) if every station's current hour were available at once. Correction (28 Nov 2026 evening, while building): the Province's file posts 4 to 50 minutes after the hour (three checks), so a run at minute 55 sees hourly means that ended about 55 minutes earlier; expect close to the real-latency figure, the gain being mainly a fresher Forest Ave reading (section 3f).
- **MK Bay Marina gets a truth station for temperature and wind:** Haisla Village is 0.9 km away (if the marina is at 53.981 N, 128.651 W). **Terrace and Lakelse Lake get none** that we can use in real time under an open licence; Terrace Skeena Middle School (6 km from Terrace) is the best open one.
- **Licences decide the rest:** BC Wildfire (KITPARK) data is "access only", BC highways (Onion Lake) has no licence we could find, NAV CANADA stays out. Internal checks only (owner decision, section 5).
- **Live configuration (open stations only, section 3f):** temperature blend miss **0.65 °C (1.2 °F)** vs 0.90 °C (1.6 °F) for Forest Ave only; within 2 °C on 96% of hours.

---

## 1. Stations within about 25 km

Found from ECCC's SWOB partner list (https://dd.weather.gc.ca/today/observations/doc/swob-xml_partner_station_list.csv, all partner networks), ECCC's own station list, ECCC climate stations active since 2023 (MSC GeoMet `climate-stations`), the BC air monitoring station list (BC Data Catalogue), the BC Wildfire Service station list (BCWS data mart) and PCIC's station portal. Rio Tinto (6 stations, all 60+ km east in the Nechako reservoir area), BC Hydro and BC snow pillow stations: none within 30 km.

### 1a. Distances (km)
MK Bay Marina at 53.981 N, 128.651 W (MarineLink port listing, https://ports.marinelink.com/ports/port/mk-bay); `config/places.json` still says CONFIRM.

| Station | Kitimat | Terrace | Lakelse Lake | MK Bay Marina |
|---|---|---|---|---|
| Kitimat Forest Ave (ECCC) | 2.0 | 45.9 | 38.1 | 8.9 |
| Whitesail Met (BC air) | 1.5 | 44.8 | 37.3 | 9.6 |
| Riverlodge (BC air) | 2.5 | 46.5 | 39.2 | 8.2 |
| Industrial Ave (BC air) | 3.6 | 45.9 | 38.7 | 9.2 |
| Haul Road Met (BC air) | 5.3 | 49.5 | 42.4 | 6.3 |
| Yacht Club (BC air) | 7.1 | 52.6 | 45.4 | 3.4 |
| Haisla Village (BC air) | 9.0 | 55.3 | 47.7 | **0.9** |
| KITPARK (BC Wildfire) | 13.4 | 33.2 | 25.4 | 21.5 |
| Terrace Skeena Middle School (BC air) | 52.1 | 6.2 | 15.0 | 60.2 |
| Terrace (BC Wildfire 3851) | 42.9 | 3.4 | 5.6 | 51.1 |
| Onion Lake (BC highways) | 28.3 | 18.7 | 10.4 | 36.4 |
| Shames (BC highways) | 52.3 | 24.5 | 29.7 | 59.4 |
| Terrace A (NAV CANADA, excluded) | 46.3 | 0.0 | 8.8 | 54.4 |

Kitimat's distance uses the place point in `config/places.json` (54.0536 N, 128.6336 W), which matches ECCC's climate station list for Forest Ave. ECCC's SWOB station list puts Forest Ave at 54.0564 N, 128.6041 W, 2.0 km east. Which is right matters only for how much weight Whitesail gets at the place point (section 4).

### 1b. What each station gives

| Station (owner) | Elevation | Measures (real time) | Interval, ready | History | Up, 2023 to 2026 |
|---|---|---|---|---|---|
| Kitimat Forest Ave, ECCC 1064324 (ECCC) | 106 m (348 ft) | temperature, dew point, humidity, wind 10 m, gust, pressure, weighing gauge and tipping bucket, snow depth | minute and hourly; hourly 0 to 6 min after the hour | climate-hourly from Mar 2020; SWOB 30 days | 99.7% |
| Whitesail Met (industry, BC air network) | 94 m (308 ft) | temperature, humidity, dew point, wind | hourly mean; about 30 min (Datamart), 4 to 50 min (Province file) | opened 1996; verified to 2024, unverified 2025 on | 97.7% |
| Riverlodge (industry) | 18 m (59 ft) | temperature, wind | hourly mean; about 30 min (Datamart), 4 to 50 min (Province file) | opened 1995 | 97.2% |
| Industrial Ave (industry) | 21 m (69 ft) | temperature (sensor at 10 m, "TEMP 10M"), humidity, wind 10 m | hourly mean; about 30 min (Datamart), 4 to 50 min (Province file) | opened 2020 | 96.0% |
| Haul Road Met (industry) | 11 m (36 ft) | temperature, wind | hourly mean; about 30 min (Datamart), 4 to 50 min (Province file) | opened 1996 | 97.8% |
| Yacht Club (industry) | 2 m (7 ft) | temperature, wind | hourly mean; about 30 min (Datamart), 4 to 50 min (Province file) | opened 2011 | 97.8% |
| Haisla Village (industry) | 5 m (16 ft) | temperature, wind (direction missing in parts) | hourly mean; about 30 min (Datamart), 4 to 50 min (Province file) | opened 2010 | 97.5% |
| KITPARK, BCWS 106 (BC Wildfire) | 55 m (180 ft; 75 m in ECCC's list) | temperature, humidity, rain gauge, wind about 10 m, gust, snow depth | hourly; 45 to 51 min after | BCWS data mart from 1987 folders; 2023 on downloaded | 99.2% |
| Terrace Skeena Middle School (BC ENV) | 81 m (266 ft) | temperature, humidity, dew point, wind 10.2 m | hourly mean; about 30 min (Datamart), 4 to 50 min (Province file) | opened 2014 | 97.8% |
| Terrace, BCWS 3851 (BC Wildfire) | 199 m (653 ft) | temperature, humidity, rain, wind | hourly, but **no real-time feed found** (not on ECCC's Datamart; BCWS data mart posts a day's file the next morning) | from mid-2024 | 60% of 2023 to 2026 (started mid-2024) |
| Onion Lake, MoTI 52093 (BC highways) | 220 m (722 ft) | temperature, humidity, dew point, pressure, 1 h precipitation, snowfall, precipitation detector, snow depth, wind 5.3 m | hourly; about 35 min after | PCIC from 2023 (UTC times); May 2025 almost empty | 93.0% |
| Shames, MoTI 52401 (BC highways) | 740 m (2,428 ft) | temperature, snow depth, wind; humidity and pressure missing on 28 Nov | hourly; about 35 min | PCIC | not tested |
| Terrace A, 1068134 (NAV CANADA) | 217 m (712 ft) | full aviation report | hourly | long | excluded (rights unconfirmed) |
| Terrace PCC, Kitimat 2, Kitimat Hatchery (ECCC volunteer) | 11 to 67 m | daily only | daily | Kitimat 2 ended Dec 2023, Hatchery Jul 2024 | not real time |

"Ready" = file time on ECCC's Datamart for the 16 UTC hour on 28 Nov 2026 (one day's check). The Province's own current-hour file (below, the one we use) varies: 4 to 50 minutes after the hour (three checks, 28 Nov 2026: Last-Modified 16:50, 19:49 and 20:04 UTC for the hours ending 16:00, 19:00 and 20:00; at 20:16 one station still showed the hour before).

Siting notes:
- Forest Ave is sheltered: calm (under 2 km/h, 1.2 mph) 37% of hours, mean wind 4.0 km/h (2.5 mph).
- Yacht Club is the most exposed: mean 16.1 km/h (10.0 mph), 20 km/h (12 mph) or more in 33% of hours. Haisla Village (9.8 km/h, 6.1 mph) and Whitesail (9.5 km/h, 5.9 mph) are open too.
- Industrial Ave measures temperature at 10 m (33 ft), not 2 m: its own steady offset matters (section 3a).
- The 6 Kitimat air stations are owned by industry and run in the Province's network (BC station list, `OWNER` = INDUSTRY). They are built for air quality; wind and temperature are support measurements.
- BC highways stations are kept mainly October to May (docs, MoTI historical download page, https://prdoas6.pub-apps.th.gov.bc.ca/saw-paws/weatherstation) and sit by the road.
- Air station values are hourly means; Forest Ave's are spot values on the hour. Hourly means smooth the daily high: at Forest Ave, the highest hourly value was 0.43 °C (0.8 °F) under ECCC's daily maximum on average (1,402 days); hourly means will smooth more (**estimate**: not separable from site differences in our data).

### 1c. Licences and how we would get each at $0

| Network | Licence, key clause | $0 route from GitHub Actions | Verdict |
|---|---|---|---|
| ECCC (Forest Ave) | ECCC Data Server End-use Licence v2.1.1 (https://eccc-msc.github.io/open-data/licence/readme_en/): "Attribute data to the originator, including sources outside Environment and Climate Change Canada." | MSC GeoMet `swob-realtime`, as now | In use |
| BC Ministry of Environment air network (all 7 BC air stations above) | BC Data Catalogue record "Air Quality and Climate Monitoring: Unverified Hourly Air Quality and Meteorological Data" (https://catalogue.data.gov.bc.ca/dataset/air-quality-and-climate-monitoring-unverified-hourly-air-quality-and-meteorological-data) is under the Open Government Licence BC (https://www2.gov.bc.ca/gov/content/data/policy-standards/open-data/open-government-licence-bc): you may "Copy, modify, publish, translate, adapt, distribute or otherwise use the Information". Credit: "Contains information licensed under the Open Government Licence – British Columbia." Exemption to note: the licence does not cover "third party rights the Information Provider is not authorized to licence" (the Kitimat stations are industry-owned). | One request an hour to the record's current-hour file, https://envistaweb.env.gov.bc.ca/aqo/csv/bc_air_monitoring_stations.csv (45 KB, every station's last hour, temperature, humidity, wind). History: the record's FTP folders (verified yearly Parquet files, per-station year-to-date CSV). | **Use**, with the OGL-BC credit; ask BC ENV in writing to confirm the industry-owned stations are covered |
| Same stations on ECCC's Datamart (bc-env-aq) | Each SWOB file carries "Observational data provided by the Government of British Columbia: Ministry of Environment (BC-ENV)." and ends "All rights reserved." ECCC's licence covers a partner's data only where it "agreed to grant end-use as well as redistribution rights" to ECCC (definition 8). | `https://dd.weather.gc.ca/today/observations/swob-ml/partners/bc-env-aq/{date}/{id}/`, 3.4 KB a file | Prefer the Province's own OGL-BC file |
| BC Wildfire Service (KITPARK, Terrace 3851) | BC Data Catalogue lists the BCWS weather data as "Access Only". BC's copyright page (https://www2.gov.bc.ca/gov/content?id=1AAACC9C65754E4D89A118B875E0FBDA): such materials are "“access only” and reproduction is not permitted without written permission". SWOB notice also "All rights reserved". | Datamart `bc-forestry/{date}/106/` (posted 45 to 51 min after the hour); history from https://www.for.gov.bc.ca/ftp/HPR/external/!publish/BCWS_DATA_MART/ | **Internal checks only**, like NAV CANADA, unless BC grants permission (Copyright Permission Request Form) |
| BC Ministry of Transportation (Onion Lake, Shames) | No licence found for the weather data. DriveBC's weather API page (https://drivebc.ca/api/weather) states none; only DriveBC road events (Open511) are named as OGL-BC. PCIC's portal (https://www.uvic.ca/pcic/data-analysis-tools/data-portal/station-data/index.php): "the data are subject to the terms of use of each source organization". SWOB notice "All rights reserved". | Datamart `bc-tran/{date}/52093/`; history from PCIC (`data.pacificclimate.org/data/pcds/dap/raw/MoTIe/52093.csv`, which limits concurrent downloads) | **Internal checks only** until MoTI confirms terms |
| NAV CANADA (Terrace A real time) | Rights unconfirmed (owner decision 27 Nov 2026) | not used | Excluded, as before |

## 2. Method: the blend

Built from how NOAA makes its hourly surface analysis (RTMA) and checks station data (MADIS), scaled down to a handful of stations.

### 2a. Quality checks (every station, every hour)
From MADIS surface QC (docs: https://madis.ncep.noaa.gov/madis_sfc_qc_notes.shtml), with our limits:
1. **Range** (MADIS level 1): temperature -45 to 42 °C (-49 to 108 °F); dew point -50 to 32 °C (-58 to 90 °F); humidity 0 to 105% (then clipped to 100); rain 0 to 60 mm (2.4 in) an hour. It caught one impossible temperature at Onion Lake.
2. **Internal consistency** (MADIS level 2): dew point not more than 0.5 °C (0.9 °F) above temperature; both values fail, as in MADIS.
3. **Step** (MADIS temporal check): more than 8 °C (14 °F) in an hour fails. MADIS allows 35 °F (19 °C); ours is tighter because these are hourly values on a mild coast.
4. **Stuck sensor**: the same value for 6 hours while the first guess moved more than 1.5 °C (2.7 °F).
5. **Buddy check** (MADIS level 3, optimal interpolation against neighbours): the station's departure from the first guess is compared with what the other stations say that hour. It fails if the gap is over 3 times the station's own trailing 30-day typical gap and at least 3 °C (5.4 °F).
6. **Drop stations that fail often** (MADIS level 2 statistical check, MADIS's own numbers): a station that failed 75% of its reported hours in the last 7 days is set aside until that falls below 25%.

### 2b. Blend (optimal interpolation, the RTMA idea)
- **First guess**: our blended forecast for the current hour at the place, shifted to each station's elevation (-6.5 °C per km for temperature, the standard atmosphere; -2 °C per km for dew point, **estimate**). Tested here with the mean of 5 models from Open-Meteo's historical forecast archive (ECMWF IFS, GFS, GEM, ICON, UKMO) at Forest Ave, a stand-in for our own blend, whose history does not reach back to 2023.
- **Departure** at each station: observation minus first guess there.
- **Weights**, solved jointly so two stations side by side do not count twice: correlation falls with distance (length scale L) and elevation difference (scale H); each station's error share grows with its 30-day buddy-check record (track record, 0.5 to 4 times the median) and with the age of its data (freshness, factor kappa per hour of age).
- **Answer** = first guess at the place + weighted departures. With no usable station it falls back to the first guess.
- **Learned steady offset per station**: tested two ways. (a) Each station's 30-day mean departure from the others, removed before blending, per 6-hour block of the day: worse at spots without a station (2023: 0.73 vs 0.67 °C; dew point 0.67 vs 0.64). (b) The hidden station's own offset added back ("station offline" case): better (temperature 0.63 vs 0.67 °C). So: offsets are kept for checking and for filling in a station that is down, not for the blend at a spot with no station.
- **Settings**, tuned on 2023 only, tested on Jan 2024 to Nov 2026: temperature L = 25 km (16 mi), dew point L = 50 km (31 mi); elevation scale H 500 m (1,640 ft) or more (larger made no difference: these stations span only 2 to 106 m; the elevation shift in the first guess does the work); freshness on (kappa 1).
- **Humidity** from blended temperature and dew point (Magnus formula, Alduchov and Eskridge 1996 constants).
- **Wind**: not averaged. Take it from the nearest well-exposed station that passed its checks. Exposure from each station's own record (section 1b siting notes): for Kitimat, Whitesail (1.5 km) rather than sheltered Forest Ave; for MK Bay Marina, Haisla Village.
- **Rain or snow now**: from a precipitation sensor at the place (Forest Ave's gauges, as now). Rules tested in 3c.

### 2c. Sources
- MADIS Meteorological Surface Quality Control (docs): https://madis.ncep.noaa.gov/madis_sfc_qc_notes.shtml. Levels 1 to 3, tolerance limits, the 75%/25% weekly rule, buddy check by optimal interpolation (Belousov et al. 1968).
- De Pondeca, M. S. F. V., and coauthors, 2011: The Real-Time Mesoscale Analysis at NOAA's National Centers for Environmental Prediction: Current Status and Development. Weather and Forecasting, 26, 593 to 612. https://doi.org/10.1175/WAF-D-10-05037.1 (model first guess corrected by surface observations every hour).
- NOAA EMC, RTMA and URMA: https://emc.ncep.noaa.gov/emc/pages/numerical_forecast_systems/rtma.php. URMA reruns 6 hours later to catch late reports, the same late-record problem our partner stations have.
- Open-Meteo Historical Forecast API (first guess history): https://open-meteo.com/en/docs/historical-forecast-api.

## 3. Test on history (Kitimat, hide a station)

Hourly, 2023 to 27 Nov 2026. Tuned on 2023, scored on Jan 2024 to Nov 2026: three winters (Dec to Feb) and three summers. Each of 8 stations is hidden in turn and estimated from the others; each method is scored on the same hours (about 25,000 per station). The hidden station's value must pass checks 1 to 4 to count as truth.

"Real latency" = what the hourly job would have (at minute 17 when this was written; the Worker starts it at minute 10): Forest Ave's current hour, every partner station's previous hour. "Current hour" = every station's current hour at once, an upper bound: no run gets it, because the Province's file posts 4 to 50 minutes after the hour and the values are means of the hour before.

Methods: **Forest Ave only** (today's method; scored only where Forest Ave is not the hidden one), **nearest** station, **plain average** of the others, **first guess** alone, **blend**.

### 3a. Temperature miss (mean absolute, °C)

| Hidden station | Forest Ave only | Nearest | Average | First guess | **Blend** | Blend + own offset |
|---|---|---|---|---|---|---|
| Forest Ave | | 0.96 | 0.96 | 0.95 | **0.57** | 0.55 |
| Whitesail | 0.54 | 0.81 | 0.58 | 1.06 | **0.52** | 0.47 |
| Riverlodge | 0.78 | 0.65 | 0.50 | 1.23 | **0.46** | 0.43 |
| Industrial Ave | 0.81 | 0.94 | 0.81 | 1.26 | **0.69** | 0.63 |
| Haul Road | 0.71 | 1.29 | 0.68 | 1.21 | 0.76 | 0.64 |
| Yacht Club | 1.33 | 1.17 | 1.04 | 1.33 | **0.76** | 0.73 |
| Haisla Village | 1.22 | 0.77 | 0.90 | 1.15 | **0.62** | 0.64 |
| KITPARK (13 km out) | 1.10 | 1.72 | 1.55 | 1.43 | **0.99** | 0.96 |
| **All 8** | | 1.04 | 0.88 | 1.20 | **0.67** | 0.63 |
| **7 where Forest Ave only can be scored** | 0.93 | 1.05 | 0.87 | 1.24 | **0.68** | 0.64 |

- Within 2 °C (3.6 °F): blend 95% of hours, Forest Ave only 92%, plain average 91%, first guess 81%.
- Current hour (upper bound, see above): blend 0.60 °C (1.1 °F) on all 8; Forest Ave hidden 0.48.
- With a first guess pulled from Open-Meteo at each station point instead (8 more locations every hour): blend 0.75 °C. Pulling each point adds noise between grid cells for points only 1 to 10 km apart.

By season (all 8 hidden, real latency):

| Season | Blend | Average | Nearest | First guess | Forest Ave only (7) | Blend (same 7) |
|---|---|---|---|---|---|---|
| Winter | 0.66 | 0.80 | 0.88 | 1.42 | 0.89 | 0.69 |
| Spring | 0.69 | 0.93 | 1.14 | 1.13 | 0.93 | 0.70 |
| Summer | 0.79 | 1.04 | 1.30 | 1.26 | 1.03 | 0.80 |
| Fall | 0.54 | 0.73 | 0.81 | 1.02 | 0.86 | 0.54 |

By time of day (Pacific Standard Time):

| Hours | Blend | Average | Nearest | First guess | Forest Ave only (7) | Blend (same 7) |
|---|---|---|---|---|---|---|
| Night 00 to 06 | 0.64 | 0.83 | 0.92 | 1.17 | 0.94 | 0.66 |
| Morning 06 to 12 | 0.64 | 0.88 | 1.06 | 1.30 | 0.83 | 0.64 |
| Afternoon 12 to 18 | 0.73 | 0.92 | 1.14 | 1.24 | 0.99 | 0.74 |
| Evening 18 to 24 | 0.67 | 0.89 | 1.04 | 1.09 | 0.95 | 0.69 |

Summer afternoons are hardest (likely sea breeze and sun making the waterfront and the upper town differ; not tested).

### 3b. Dew point and humidity
Only 4 stations measure humidity (Forest Ave, Whitesail, Industrial Ave, KITPARK), so 3 are left when one is hidden: **small network**.

| Hidden station | Forest Ave only | Nearest | Average | First guess | Blend | Blend + own offset |
|---|---|---|---|---|---|---|
| Forest Ave | | 0.62 | 0.60 | 0.96 | 0.62 | 0.55 |
| Whitesail | 0.52 | 0.52 | 0.54 | 0.91 | 0.49 | 0.46 |
| Industrial Ave | 0.84 | 0.79 | 0.76 | 1.19 | 0.85 | 0.60 |
| KITPARK | 0.76 | 0.97 | 0.83 | 1.12 | 0.78 | 0.71 |
| **All 4** | | 0.73 | 0.68 | 1.05 | 0.68 | 0.58 |
| **3 where Forest Ave only can be scored** | 0.71 | 0.76 | 0.71 | 1.07 | 0.71 | 0.59 |

- By season (all 4, blend / average): winter 0.72 / 0.69, spring 0.72 / 0.72, summer 0.75 / 0.76, fall 0.55 / 0.55. By time of day: night 0.59 / 0.56, morning 0.66 / 0.67, afternoon 0.77 / 0.78, evening 0.71 / 0.70.
- Humidity miss (% points) from blended temperature and dew point vs alternatives: Forest Ave hidden 4.3 (nearest 5.3, average 6.1, first guess 6.1); Whitesail 3.2 (Forest Ave only 3.8); Industrial Ave 4.6 (Forest Ave only 6.2); KITPARK 5.3 (Forest Ave only 4.9).
- Reading: for dew point the blend is no better than a plain average. Use the blend for one code path, but expect no gain; the gain comes from a station's own offset when it is the one being filled in.

### 3c. Rain or snow now (wet hour = 0.2 mm, 0.008 in, or more in the hour)
Only 2 gauges in the Kitimat test, 13 km apart: **small network**. Hourly gauge totals only (the live app uses Forest Ave's 10-minute gauge, already checked in `backend/wxc/obs.py`). No truth for rain vs snow (no present-weather sensor), so phase is not scored. Jan 2023 to Nov 2026, nothing tuned.

Hit = share of wet hours caught. False alarm = share of "wet" calls that were dry (false alarm ratio). In brackets: share of dry hours called wet.

| Target | Method | Wet hours | Hit | False alarm |
|---|---|---|---|---|
| Forest Ave | First guess (half the models wet) | 6,551 of 33,699 | 86% | 34% (11%) |
| Forest Ave | KITPARK gauge, real latency | | 72% | 32% (8%) |
| Forest Ave | KITPARK gauge, current hour | | 79% | 25% (6%) |
| Forest Ave | KITPARK or models | | 92% | 41% (15%) |
| Forest Ave | KITPARK and models | | 66% | 19% (4%) |
| KITPARK | First guess | 6,954 of 33,751 | 77% | 36% (11%) |
| KITPARK | Forest Ave gauge | | 75% | 21% (5%) |
| KITPARK | Forest Ave and models | | 66% | 17% (4%) |

- By season, Forest Ave from KITPARK (real latency): winter 70% hit / 31% false, spring 69 / 39, summer 67 / 39, fall 79 / 26. From the models: winter 90 / 27, spring 84 / 44, summer 78 / 50, fall 85 / 28.
- By time of day the rates barely move (KITPARK for Forest Ave: 72% hit at every time of day; false alarms 29% at night to 36% in the afternoon).
- Reading: a gauge 13 km away is no better than the models for "is it wet in town right now". "Any nearby sensor" works only for a sensor at the place. Kitimat has one; MK Bay Marina, Terrace and Lakelse Lake do not (Onion Lake is 10.4 km from Lakelse Lake and not open-licensed).

### 3d. How often each station fails the checks (temperature, Jan 2023 to Nov 2026)

| Station | Hours reported | Range | Step | Stuck | Buddy | Set aside (weekly rule) | Usable |
|---|---|---|---|---|---|---|---|
| Forest Ave | 34,152 | 0 | 0 | 4 | 13 | 0 | 99.95% |
| Whitesail | 33,442 | 0 | 0 | 1 | 28 | 0 | 99.91% |
| Riverlodge | 33,293 | 0 | 2 | 1 | 19 | 0 | 99.93% |
| Industrial Ave | 32,881 | 0 | 0 | 0 | 71 | 0 | 99.78% |
| Haul Road | 33,477 | 0 | 0 | 2 | 80 | 0 | 99.76% |
| Yacht Club | 33,495 | 0 | 1 | 1 | 196 | 0 | 99.41% |
| Haisla Village | 33,371 | 0 | 0 | 0 | 41 | 0 | 99.88% |
| KITPARK | 33,958 | 0 | 1 | 8 | 183 | 0 | 99.43% |
| Onion Lake (range and step only) | 31,832 | 1 | 0 | | | | |
| Terrace Skeena Middle School, Terrace 3851 (range and step only) | 33,501; 20,632 | 0 | 0 | | | | |

Out of 34,239 possible hours. Dew point: buddy failures 50 (Forest Ave), 17 (Whitesail), 126 (Industrial Ave), 179 (KITPARK); internal consistency 0.
Caveat: 2023 and 2024 BC air data are the Province's **verified** files (already cleaned); 2025 on is raw. Raw real-time data will fail more often than this table shows. No station tripped the weekly 75% rule.

### 3f. Live configuration: open stations only
Owner decision 28 Nov 2026 (section 5): only Forest Ave and the 6 BC air stations go into "now". The test rerun with those 7 (`open_only.py`), same first guess (place forecast shifted for height) and settings (L 25 km, freshness on, no per-station offset). Tuned value on 2023 0.649 °C (L 12, 25 and 50 km all within 0.02 °C). Test Jan 2024 to Nov 2026, real latency:

| Hidden station | Forest Ave only | Nearest | Average | First guess | **Blend** |
|---|---|---|---|---|---|
| Forest Ave | | 0.96 | 1.07 | 0.95 | **0.63** |
| Whitesail | 0.54 | 0.81 | 0.60 | 1.06 | **0.49** |
| Riverlodge | 0.78 | 0.65 | 0.57 | 1.23 | **0.47** |
| Industrial Ave | 0.81 | 0.94 | 0.93 | 1.26 | **0.73** |
| Haul Road | 0.71 | 1.29 | 0.77 | 1.21 | 0.75 |
| Yacht Club | 1.33 | 1.17 | 0.95 | 1.33 | **0.82** |
| Haisla Village | 1.22 | 0.77 | 0.85 | 1.15 | **0.68** |
| **All 7** | | 0.94 | 0.82 | 1.17 | **0.65** |
| **6 where Forest Ave only can be scored** | 0.90 | 0.94 | 0.78 | 1.21 | **0.66** |

- Within 2 °C (3.6 °F): blend 96%, Forest Ave only 93%.
- By season (blend / average): winter 0.66 / 0.78, spring 0.64 / 0.85, summer 0.78 / 0.94, fall 0.53 / 0.69. By time of day: night 0.64, morning 0.61, afternoon 0.70, evening 0.66.
- Every station's current hour (upper bound; no run gets it, see 3): blend 0.58 °C (1.0 °F); Forest Ave hidden 0.54. A run at minute 55 sees hourly means about 55 minutes old: expect close to 0.65.
- Dew point, plain average of the other two humidity stations: Forest Ave hidden 0.66 °C, Whitesail 0.49, Industrial Ave 0.75 (Forest Ave only: 0.52 and 0.84 at the last two). **Small network** (3 stations).
- Wind: Forest Ave kept. The place point is Forest Ave, so its wind is the measurement there; no wind test was run that could show a better choice (3e). Whitesail is better exposed if the owner later wants "town wind".

### 3e. What was not tested
- Terrace, Lakelse Lake and MK Bay Marina directly (no station at those points). The Haisla Village row is the nearest stand-in for MK Bay Marina; KITPARK (13 km from other stations) shows what to expect at a point 10 to 15 km from any station: about 1.0 °C (1.8 °F) with the blend, 1.4 °C (2.6 °F) with the models alone (**estimate** for Lakelse Lake).
- Our own forecast blend as first guess (its history does not reach 2023); the stand-in is a 5-model mean.
- Wind accuracy (no wind first guess was pulled); the wind rule rests on exposure only.
- Rain vs snow.

## 4. Recommendation (as decided 28 Nov 2026)

### Stations
- **Kitimat**: Forest Ave plus the 6 BC air stations (Whitesail, Riverlodge, Industrial Ave, Haul Road, Yacht Club, Haisla Village), from the Province's OGL-BC current-hour file.
- **MK Bay Marina** (later): Haisla Village as its own station for temperature and wind (0.9 km); the Kitimat network for the blend; rain now from the models (no open gauge near).
- **Terrace** (later): Terrace Skeena Middle School (6.2 km, OGL-BC) for the blend; forecast scoring stays on ECCC's climate data for Terrace A.
- **Lakelse Lake** (later): first guess nudged by Terrace Skeena Middle School (15 km); label "estimate".
- **Never stored in the repo or the `data` branch, never published**: KITPARK, Terrace 3851, Onion Lake, Shames (not openly licensed), Terrace A real time (NAV CANADA).

### Method (built for Kitimat, see `docs/ALGORITHM.md`)
1. Checks in 2a on every value, every hour.
2. First guess = our blend's current hour at the place, shifted for elevation.
3. Temperature: the blend (L 25 km, freshness on, no per-station offset). Dew point: plain average of the stations that pass. Humidity from the two.
4. Wind: Forest Ave (3f).
5. Rain or snow now: Forest Ave's gauge, as before.
6. At the place point Forest Ave carries about half the weight (49% at minute 10, 43% at minute 55; Whitesail 21 to 29%; the others 3 to 9% each), so the published value is a town reading leaning on Forest Ave, not Forest Ave's own. Corrected 28 Nov 2026 evening: an earlier draft said "most of the weight". Neighbours check Forest Ave every hour and fill in when it is missing or fails.
7. `now_log.jsonl` records the blend and the station values; the nightly adds a hide-a-station score.

### The "now" number to publish later
Recomputed nightly by hiding each station in turn over the last 30 days, never taken from this report. Research value for the live configuration: 0.65 °C (1.2 °F), within 2 °C on 96% of hours (3f). Nothing is shown in the app until the owner decides.

### Cost
- **Open-Meteo: 0 extra calls.** The first guess reuses the place's existing pull (pulling each station point instead would add 8 locations an hour, at least 192 weighted calls a day, **estimate**, and was less accurate).
- **Province file**: 1 request a run, about 45 KB.
- **Storage on the `data` branch**: about 1 KB an hour for the 6 stations' rows, about 0.7 to 1 MB a month unpacked (**estimate**).
- **Light run at minute 55**: no model pulls; $0 on a public repo, more commits on the `data` branch.

## 5. Owner decisions (28 Nov 2026)
1. **No permission requests.** Use only what is openly licensed and public, with the required attribution.
2. **BC air stations** (the 6 Kitimat stations and Terrace Skeena Middle School): used under the Open Government Licence – British Columbia with its standard attribution statement. No email to BC ENV.
3. **BC Wildfire (KITPARK, Terrace 3851) and BC highways (Onion Lake, Shames)**: not openly licensed, so never stored in the repo or the `data` branch and never published. Internal checks only.
4. **NAV CANADA** stays out.
5. **Build the blend into "now" for Kitimat** with a light "now only" run at about minute 50 (built for minute 55, when the Province's file has posted the hour; no model pulls). No accuracy claims in the app yet.
6. Still open: MK Bay Marina's coordinates and Haisla Village as its station (a daily-high test first: hourly means read low).

## Data used
| Source | Period | Notes |
|---|---|---|
| ECCC climate-hourly, Forest Ave | Jan 2023 to Nov 2026 | MSC GeoMet `climate-hourly`, UTC |
| ECCC climate-daily, Forest Ave | Jan 2023 to Nov 2026 | daily high check |
| BC air network, verified | 2023, 2024 | `ftp://ftp.env.gov.bc.ca/pub/outgoing/AIR/AnnualSummary/{year}/binary/` Parquet; `DATE_PST` hour-ending, Pacific Standard Time (checked by lag correlation with Forest Ave) |
| BC air network, unverified | Jan 2025 to Nov 2026 | `.../Hourly_Raw_Air_Data/Year_to_Date/STATION_DATA/{EMS id}.csv` |
| BCWS data mart | 2023 to Nov 2026 | yearly files 2023 to 2025, daily files 2026; `DATE_TIME` Pacific Standard Time (lag check) |
| PCIC, MoTI Onion Lake | Jan 2023 to Nov 2026 | `obs_time` is UTC (lag check: an 8-hour shift matched) |
| Open-Meteo historical forecast | Jan 2023 to Nov 2026 | 8 points x 5 models x 4 years: 160 requests, about 1,600 weighted calls, one-off, from a development machine |
