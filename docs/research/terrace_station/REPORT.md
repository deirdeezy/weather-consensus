# Terrace truth station: recheck (to-do #71)

Checked from scratch on 3 Dec 2026 (Pacific time; some calls fell just after 00 UTC on 4 Dec). Every source below was read on that date.

## Answer

- **Terrace A (ECCC climate id 1068134) is the only usable truth station for Terrace.** It gives the same product Kitimat uses (ECCC's daily high and low, next day), with 58 of the last 60 days complete.
- **The licence differs by channel, and the old note mixed them up.** "All rights reserved" comes from the **real-time** feed (SWOB). The **climate archive** (the channel we would score from) is published by ECCC under the Open Government Licence – Canada, with no NAV CANADA notice on any record we read.
- **One gap remains.** Both ECCC licences exclude "third party rights" that ECCC can't license, and no document we found says what NAV CANADA granted ECCC. Kitimat has no such gap because ECCC runs Forest Ave itself. **The owner decides** whether ECCC's open-licence listing is enough, or whether we ask ECCC's climate services office first.
- **Terrace PCC did not stop.** Its records run to 1 Dec 2026, but only 7 of the last 60 days have values. A truth station needs at least 20 days in a 60-day window, so PCC can't be one.
- **Terrace Skeena Middle School (BC air, E300350)** is openly licensed and sits on the town point. It reports hourly averages only. Its daily extremes read about 0.9 °C (1.6 °F) warmer on highs and 1.5 °C (2.7 °F) warmer on lows than the airport. Use it to check, not as truth.
- **Nothing else qualifies within 15 km (9 mi).** BC Wildfire 3851 is "Access Only" and 9.6 km out. The two BC highways stations are 23 to 25 km out. Every other ECCC station closed between 1953 and 2013.
- **The airport is not the town.** The airport sits 136 m (446 ft) higher and 6.2 km (3.9 mi) from the town point. Adopting Terrace A also means deciding which point we forecast for (section 4).

## 1. Terrace A: owner and licence, channel by channel

| Item | Finding | Source (read 3 Dec 2026) |
|---|---|---|
| Owner and operator | `ENG_STN_OPERATOR_NAME` "NAV Canada", `STATION_TYPE` "Aviation-Staffed", climate id 1068134, TC id YXT, WMO 71951. 54.4686 N, 128.5783 W, 217.3 m (713 ft). Daily from 17 Jan 2013 to 1 Dec 2026. | https://api.weather.gc.ca/collections/climate-stations/items?CLIMATE_IDENTIFIER=1068134 |
| Kitimat for contrast | Forest Ave's `ENG_STN_OPERATOR_NAME` is "Environment and Climate Change Canada - Meteorological Service of Canada", `STATION_TYPE` "Climate-Auto". Its SWOB `data_pvdr` is "MSC", with no attribution notice. | https://api.weather.gc.ca/collections/climate-stations/items?CLIMATE_IDENTIFIER=1064324 ; https://api.weather.gc.ca/collections/swob-realtime/items?clim_id-value=1064324 |
| ECCC on NAV CANADA sites | ECCC's climate archive notice answers "Who owns / runs these observing sites?" with "owned and operated by NAV CANADA in support of aviation needs". It adds that MSC works with NAV CANADA to make these reports available to the public through its weather and climate archive websites. | https://climate.weather.gc.ca/archived_messages_e.html |

### 1a. Real time: OGC `swob-realtime` and Datamart `swob-ml` (not needed for scoring)
- `swob-realtime`, latest Terrace record (02 UTC 4 Dec): `data_pvdr` "NAV CANADA", `data_attrib_not` "Observational data provided by NAV CANADA. All rights reserved." Source: https://api.weather.gc.ca/collections/swob-realtime/items?clim_id-value=1068134
- Datamart file `2026-12-04-0200-CYXT-MAN-swob.xml` carries the same two elements. Source: https://dd.weather.gc.ca/today/observations/swob-ml/20261204/CYXT/
- ECCC's station list names the provider "NAV CANADA", network "NC-HWOS". Source: https://dd.weather.gc.ca/today/observations/doc/swob-xml_station_list.csv
- Licence: ECCC Data Server End-use Licence v2.1.1 (August 2026). Section 4 gives no right to use "Third party rights that the Information Provider or the Third Party Information Contributor is not authorized to licence". Definition 8 limits a "Third Party Information Contributor" to one that "agreed to grant end-use as well as redistribution rights" to ECCC. A provider that marks its data "All rights reserved" has not made that grant openly. Source: https://eccc-msc.github.io/open-data/licence/readme_en/
- **Verdict: not usable without NAV CANADA's permission.** This matches the existing rule. We don't need it, because scoring uses the next day's high and low.

### 1b. Historical climate archive (what scoring would use)
- **OGC API `climate-daily` and `climate-hourly`:** each record has station, date and values only. No provider field, no attribution notice, no rights statement. Terrace A daily for 2 Dec 2026 (1.2 / −0.1 °C) was already there on 3 Dec. Collection metadata links to Climate Data Online as canonical. Sources: https://api.weather.gc.ca/collections/climate-daily?f=json ; https://api.weather.gc.ca/collections/climate-daily/items?CLIMATE_IDENTIFIER=1068134
- **Open Government Portal records:** ECCC publishes both collections under the **Open Government Licence – Canada**. "Daily Climate Observations" (record 5f963c2d) lists the OGC API `climate-daily` and the Datamart daily CSVs as its resources. "Hourly Climate Observations" (record df2e6e1a) lists `climate-hourly` and the Datamart hourly folder. Sources: https://open.canada.ca/data/en/dataset/5f963c2d-d4ed-5a79-8a31-c9c582ca5098 ; https://open.canada.ca/data/en/dataset/df2e6e1a-6057-4c4d-a509-94aa57705a8c
- **OGL – Canada terms:** "Copy, modify, publish, translate, adapt, distribute or otherwise use the Information in any medium, mode or format for any lawful purpose", with attribution. Exemptions: no right to use "third party rights the Information Provider is not authorized to license". Source: https://open.canada.ca/en/open-government-licence-canada
- **Datamart climate CSV:** `climate_daily_BC_1068134_2026_P1D.csv` has a plain header and data rows, with no notice. Source: https://dd.weather.gc.ca/today/climate/observations/daily/csv/BC/
- **climate.weather.gc.ca:** the Terrace A daily page shows no NAV CANADA or rights notice (searched the page text). Its FAQ treats NAVCAN as an ordinary station operator. Sources: https://climate.weather.gc.ca/climate_data/daily_data_e.html?StationID=51037&timeframe=2&Year=2026&Month=11 ; https://climate.weather.gc.ca/FAQ_e.html
- **Older ECCC data licence:** the site still shows "Licence Agreement for Use of Environment and Climate Change Canada Data" (page modified 22 Oct 2026). It allows redistribution with no fee for the data and the credit "based on Environment and Climate Change Canada data". The open.canada records above name OGL – Canada for the same collections, and that is the newer and wider licence. Source: https://climate.weather.gc.ca/prods_servs/attachment1_e.html
- **NAV CANADA's own terms** cover its website ("Copyright © NAV CANADA. All rights reserved.", no copying of the Site's "content, data or underlying database"). They are not terms for ECCC's archive, and we found no NAV CANADA statement about the climate archive. Source: https://www.navcanada.ca/en/terms-of-use.aspx

**Reading.** ECCC publishes Terrace A's daily high and low under OGL – Canada, with no reservation in any archive channel. ECCC says it makes these reports available to the public through its climate archive in cooperation with NAV CANADA. What we could not find is a statement of the rights NAV CANADA granted ECCC. The archive's openness rests on ECCC's own listing, and the third-party exemption leaves a gap. This is an owner decision (section 5), not a clear yes.

## 2. Every station within about 15 km (9 mi) of Terrace town (54.52167 N, 128.6075 W, 81 m)

Distances are great-circle distances from the town point. "Daily max/min" means a true daily maximum and minimum, the same kind of value as Forest Ave.

| Station | Runs it | Reporting now? | Values | Licence | Distance, elevation vs town |
|---|---|---|---|---|---|
| Terrace Skeena Middle School, BC air E300350 | BC Ministry of Environment (`STATION_OWNER` ENV, opened 8 Dec 2014) | Yes: 18:00 PST 3 Dec in the current-hour file; 60 of the last 60 days | Hourly means only (`TEMP_MEAN`); no daily max/min | OGL – British Columbia (BC Data Catalogue record). The ECCC Datamart copy says "All rights reserved", so use the Province's file | 0.0 km (the town point), 81 m (same) |
| Terrace PCC, ECCC 1068131 | ECCC Co-operative Climate Network (volunteer), "Climate-Staffed" | Intermittent. Not stopped: values on 25 Nov to 1 Dec 2026. Only 7 of the last 60 days; 0 in Oct; 42 days since 1 May | Daily max/min (one reading a day, 0.5 °C steps) | ECCC climate archive, OGL – Canada; ECCC is the operator | 2.5 km, 67 m (14 m lower) |
| Terrace A, ECCC 1068134 | NAV CANADA | Yes, daily to 2 Dec 2026; 58 of the last 60 days | Daily max/min and hourly | Section 1 | 6.2 km, 217.3 m (136 m higher) |
| BC Wildfire 3851 "TERRACE" | BC Wildfire Service (installed 11 Jul 2024) | Yes (BCWS data mart daily files to 3 Dec 2026) | Hourly values; no daily max/min field | BC Data Catalogue: "Access Only" for both BCWS station records | 9.6 km (54.4380 N, 128.5714 W), 199 m (118 m higher) |
| Terrace, ECCC 1068100 | historical | Closed 1953 | Daily | archive | 1.7 km |
| Terrace A, ECCC 1068130 | historical (replaced by 1068134) | Closed 16 Jan 2013 | Daily, hourly | archive | 6.4 km, 217.3 m |
| Terrace Gossan Creek, ECCC 106H130 | historical | Closed 1986 | Daily | archive | 13.2 km, 107 m |
| Lakelse Lake, ECCC 1064497 | historical | Closed 30 Sep 1999 | Daily | archive | 15.0 km, 76 m |
| BC MoTI Shames 52401, Onion Lake 52093 | BC Ministry of Transportation and Infrastructure | Yes (on ECCC's partner list) | Hourly | No open licence found (`docs/research/NOW_STATIONS.md`); ECCC partner notice "All rights reserved" | About 23 km (740 m) and 25 km (220 m): outside 15 km |

Sources:
- ECCC climate stations within the box 54.38 to 54.66 N, 128.85 to 128.37 W: https://api.weather.gc.ca/collections/climate-stations/items?bbox=-128.85,54.38,-128.37,54.66
- ECCC automatic and NAV CANADA real-time stations: https://dd.weather.gc.ca/today/observations/doc/swob-xml_station_list.csv. Only CYXT lies within 20 km; ECCC runs no automatic station in Terrace.
- ECCC partner stations: https://dd.weather.gc.ca/today/observations/doc/swob-xml_partner_station_list.csv. Within 20 km there is only E300350; no Rio Tinto, BC snow or BC Hydro station.
- `swob-realtime`, 2 to 3 Dec, same box: only Terrace A reported.
- PCC records: https://api.weather.gc.ca/collections/climate-daily/items?CLIMATE_IDENTIFIER=1068131&sortby=-LOCAL_DATE
- BC air current hour: https://envistaweb.env.gov.bc.ca/aqo/csv/bc_air_monitoring_stations.csv
- BC air history: ftp://ftp.env.gov.bc.ca/pub/outgoing/AIR/Hourly_Raw_Air_Data/Year_to_Date/STATION_DATA/E300350.csv
- BC air licence (Open Government Licence – British Columbia, record modified 31 Oct 2026): https://catalogue.data.gov.bc.ca/dataset/air-quality-and-climate-monitoring-unverified-hourly-air-quality-and-meteorological-data
- BCWS station location (WFS layer `PROT_WEATHER_STATIONS_SP`): https://openmaps.gov.bc.ca/geo/pub/wfs. Its licence ("Access Only"): https://catalogue.data.gov.bc.ca/dataset/bc-wildfire-active-weather-stations and https://catalogue.data.gov.bc.ca/dataset/bc-wildfire-service-weather-stations
- BCWS data mart: https://www.for.gov.bc.ca/ftp/HPR/external/!publish/BCWS_DATA_MART/
- PCIC BC Station Data portal: not available on 3 Dec 2026. `https://services.pacificclimate.org/met-data-portal-pcds/api/networks` returned HTTP 503, and `https://data.pacificclimate.org/portal/pcds/map/` redirected to a notice page that returned 404. PCIC's terms still say "the data are subject to the terms of use of each source organization": https://www.uvic.ca/pcic/data-analysis-tools/data-portal/station-data/index.php. PCIC holds copies of other networks, so it can't add a licence the source network doesn't give. The networks it would show near Terrace (ECCC, BC ENV, BCWS, MoTI) are covered above.

Correction to the record. The 30-places audit (`docs/handoff/30-places.md`) said PCC's last daily record was 21 Sep 2026. Records for 25 Nov to 1 Dec have appeared since, so the station reports in batches. It is intermittent, not stopped. The audit's other point stands: there are far too few days for a 60-day window.

The BC Wildfire distance in `docs/research/NOW_STATIONS.md` (3.4 km) was measured from the old airport point. From the town point it is 9.6 km.

## 3. Fit for our method

Truth must be a station's daily high and low on the ECCC climate day, the same as Kitimat Forest Ave. All numbers below come from scratch scripts run on 3 Dec 2026 (section 6). They are internal aggregates only. No NAV CANADA value is in this repo.

### 3a. Day-to-day agreement (difference = first minus second, °C)

| Pair | Window | Highs: n, bias, SD | Lows: n, bias, SD |
|---|---|---|---|
| E300350 hourly-mean extremes − Terrace A | 1 Jan 2025 to 1 Dec 2026 | 685, +0.90, 0.79 | 685, +1.53, 0.95 |
| same | last 60 days | 59, +1.27, 0.69 | 59, +1.47, 1.01 |
| Terrace PCC − Terrace A | 2025 to 2026 | 314, +1.29, 1.26 | 314, +0.82, 1.43 |
| Model mean, day 1, town point − Terrace A | 20 Nov 2025 to 1 Dec 2026 | 300, +0.26, 1.37 | 300, +0.28, 1.70 |
| same | last 60 days | 59, +0.73, 1.26 | 59, +0.26, 1.67 |
| Model mean, day 1, town point − E300350 proxy | 20 Nov 2025 to 1 Dec 2026 | 311, −0.69, 1.32 | 311, −1.23, 1.77 |
| Model mean, day 1 − Terrace PCC | same | 106, −0.97, 1.61 | 106, −0.55, 2.22 |

In °F: +0.90 °C is +1.6 °F and +1.53 °C is +2.8 °F. A spread of 0.79 °C is 1.4 °F.

What this shows:
- **The town is warmer than the airport, by more than the hourly averages show for highs.** Hourly averages read below the true daily high: at Forest Ave the highest hourly value was 0.43 °C (0.8 °F) under ECCC's maximum, over 1,402 days (`docs/research/NOW_STATIONS.md`). The town's true high is likely 1.0 to 1.5 °C (1.8 to 2.7 °F) above the airport's. Hourly averages read above the true daily low, so the 1.5 °C gap on lows is an upper bound. That fits a valley floor against a bench 136 m higher.
- **E300350 tracks Terrace A closely from day to day** (spread 0.8 °C on highs), but with a steady offset. An hourly-average series can't stand in for a daily high and low unless that offset is calibrated against a real max/min station. The only such station here is Terrace A itself. This is the Haisla Village problem again; see also `docs/handoff/37-40-no-station.md`.
- **PCC's day matches Terrace A's day** (shifting it by one day doubles the spread). It is warmer on highs, as a low valley site should be, but too sparse to use.

### 3b. Preliminary day-1 backtest (scratch, same functions as `backend/scripts/backtest.py`)

`wxc.consensus.temperature_consensus` and `wxc.certainty` were run on the nine deterministic models at the town point (Previous Runs, day 1). Scored 20 Jan to 1 Dec 2026; 20 Nov 2025 to 19 Jan 2026 warmed up the windows. Day 1 only, one window, so this is not the full backtest.

| Truth | Variable | Plain average: MAE, within 2 °C | Consensus: MAE, within 2 °C | Certainty said |
|---|---|---|---|---|
| Terrace A | high | 1.08, 88% | 0.93, 90% | 89% |
| Terrace A | low | 1.20, 84% | 1.03, 85% | 88% |
| E300350 proxy | high | 1.24, 82% | 0.92, 91% | 91% |
| E300350 proxy | low | 1.46, 73% | 1.11, 85% | 84% |

(MAE 1.08 °C = 1.9 °F; 0.93 °C = 1.7 °F.)

- With Terrace A as truth, the consensus beats the plain average by 0.15 °C (0.27 °F) on highs and 0.17 °C (0.31 °F) on lows. Certainty is close on highs (89% said, 90% came true) and a little high on lows (88% said, 85% came true).
- The weights barely change with the truth station. On 1 Dec the high weights from either truth were within 0.03 of each other for every model (ICON 0.19 and 0.18, UKMO 0.16 and 0.16, GEM 0.14 and 0.14). Model skill ranks the same at the airport and in town.

## 4. Recommendation (plan only; nothing changed in scoring or publishing)

**Best truth station: Terrace A (1068134), from the ECCC climate archive only.** It is the only station within 15 km with a complete daily high and low. It gives the same product as Forest Ave, arrives the next day, and is published by ECCC under OGL – Canada. It is usable **if the owner accepts the archive licence** (section 5). If the owner does not, there is no truth station for Terrace. The exact reason: the only daily max/min station is NAV CANADA-owned, and ECCC's licences exclude third-party rights they are not authorized to license.

If approved, the plan:

1. **Decide the forecast point.** By our schema (`docs/JSON_SCHEMA.md`, `lat`/`lon`), the forecast point is the truth station's location, as at Kitimat, where Forest Ave is 2.0 km from the town point. Two options:
   - **Option A (cleaner, recommended): forecast and Certainty for Terrace A's point**, 54.4686 N, 128.5783 W, 217 m. Name it in the app as Terrace with the station named "Terrace A (airport)". The method is exactly Kitimat's. The cost is honesty about place: town highs likely run 1 to 1.5 °C warmer than what we show.
   - **Option B: keep the town point, with weights and Certainty from Terrace A.** The habit fix would pull the town forecast toward airport temperatures, about 1 °C too cold. This is only acceptable with a separate town offset, which needs its own pre-registered test. Not recommended now.
2. **Config change (Option A), not applied:**
   ```json
   "truth": {"network": "ECCC", "climate_id": "1068134", "station": "Terrace A"},
   "lat": 54.4686, "lon": -128.5783, "elevation_m": 217,
   "comparison_station": {"id": "E300350", "name": "Terrace Skeena Middle School"}
   ```
   - Leave `obs_station` empty. Real-time Terrace A is NAV CANADA "All rights reserved", and the `now` block needs an approved station.
   - Normal: add only after checking which station ECCC lists with 1991 to 2020 normals. PCC has `HAS_NORMALS_DATA` Y.
   - Remove Terrace from the app decoder's no-station list (`DisplayTruthTests`), coordinated with to-do #70.
3. **History needed.** The method needs 60 days of scored history for weights (minimum 20 in the window), 30 days for the habit fix (minimum 10), and the 60-day Certainty window. Terrace A has daily records from 2013. A Previous Runs backfill at the new point gives a full window on day one:
   - 9 models × 1 variable over about 380 days is about 25 weighted Open-Meteo calls (measured today: 24.3 for 9 models × 1 variable × 378 days).
   - The full backtest variables (temperature and precipitation, leads 1 to 7) are 14 variables × 9 models a call. Expect about 300 to 400 weighted calls in total, spread over several minutes with the existing pacing (2 in flight, 0.5 s gap). That is well inside the 5,000 an hour and 10,000 a day limits.
4. **Backtest before shipping** (CLAUDE.md rule):
   - Add a `--place terrace` mode to `backend/scripts/backtest.py`, reading `daily_1068134.json` and the new point's Previous Runs cache.
   - Report before (plain average, as Terrace publishes today) and after (consensus) MAE and within-2 °C for highs and lows, leads 1 to 7. Include the Certainty reliability table and per-source rows.
   - Pass rule: consensus no worse than the plain average at any lead, and the Certainty reliability bins within the tolerance Kitimat uses.
   - Day 1 preview from section 3b: highs 1.08 → 0.93, lows 1.20 → 1.03.
5. **Data handling.** Nightly scoring writes truth values to the public `data` branch (`data/store/<place>/`), so Terrace A's daily high and low would be republished there.
   - Credit: "Data Source: Environment and Climate Change Canada", plus "Contains information licensed under the Open Government Licence – Canada".
   - Do not add a NAV CANADA credit unless NAV CANADA asks for one; naming them could suggest an endorsement.
   - Keep `data/cache/` git-ignored as now.

## 5. Owner decisions

1. **Accept ECCC's open-licence archive for Terrace A's daily high and low?** Pick one:
   - **(a) Accept now.** ECCC lists it under OGL – Canada with no reservation.
   - **(b) Ask first.** One email to ECCC National Climate Services (climate.services@ec.gc.ca) asking whether OGL – Canada covers redistribution of NAV CANADA-operated stations' daily climate data. This conflicts with the 28 Nov "no permission requests" decision, so only the owner can choose it.
   - **(c) Keep Terrace without a truth station.**

   All three cost nothing. A paid NAV CANADA licence is out under the free-sources rule (section 5a).

   My read: (a) is defensible on the published terms, and (b) removes the remaining doubt.
2. **If accepted: Option A (airport point) or Option B (town point with a separate offset test)?**
3. **BC Wildfire 3851: no reason to revisit.** It is still "Access Only" on BC's catalogue. It is 9.6 km from town, 118 m higher, gives hourly values without a daily max/min, and has records only from July 2024. Even with permission it would be a worse truth station than Terrace A.

## 5a. Free sources only (owner rule, 3 Dec 2026)

Data sources must be free. A paid NAV CANADA licence is not an option. It could come up only if the app ever earns money.

### 1. Is ECCC's archive copy of Terrace A under the Open Government Licence?
**Yes, as ECCC publishes it.**
- The Open Government Portal records for "Daily Climate Observations" and "Hourly Climate Observations" give the licence as "Open Government Licence - Canada". Their resources are the OGC API `climate-daily` and `climate-hourly` collections and the Datamart climate CSVs.
- No record in those channels carries a NAV CANADA notice (section 1b).
- The licence text says: "You are free to: Copy, modify, publish, translate, adapt, distribute or otherwise use the Information in any medium, mode or format for any lawful purpose."
- The one limit: "This licence does not grant you any right to use: ... third party rights the Information Provider is not authorized to license". No public document we found says whether NAV CANADA's grant to ECCC covers the archive.

Sources: https://open.canada.ca/data/en/dataset/5f963c2d-d4ed-5a79-8a31-c9c582ca5098 ; https://open.canada.ca/data/en/dataset/df2e6e1a-6057-4c4d-a509-94aa57705a8c ; https://open.canada.ca/en/open-government-licence-canada

### 2. Free, open stations near Terrace
| Station | Free and open? | Usable as truth? |
|---|---|---|
| Terrace A 1068134, ECCC archive only | Yes, as listed (OGL – Canada), with the third-party gap above | **Yes.** Daily max/min, next day, 58 of 60 days complete |
| Terrace Skeena Middle School E300350, Province's own file | Yes: Open Government Licence – British Columbia, "Copy, modify, publish, translate, adapt, distribute or otherwise use the Information" | **No.** Hourly averages only, which are steadily offset from a true high and low (section 3a). Good as a check |
| Terrace PCC 1068131 | Yes: OGL – Canada, and ECCC itself operates the Co-operative Climate Network | **No.** 7 of the last 60 days |
| BC Wildfire 3851, BC highways Shames and Onion Lake | No: "Access Only", or no licence found | No |

OGL-BC source: https://www2.gov.bc.ca/gov/content?id=A519A56BC2BF44E4A008B33FCF527F61

### 3. Restricted readings used only inside nightly scoring, with only weights and Certainty published
**The stated terms do not allow it. None of them has an exception for internal use or for derived results.** Exact text, by source:

- **Terrace A real-time (SWOB, Datamart and OGC):**
  - Each record says: "Observational data provided by NAV CANADA. All rights reserved."
  - The ECCC Data Server End-use Licence grants its rights only for "Information" offered under it. Section 4 says: "This licence does not grant you any right to use: ... Third party rights that the Information Provider or the Third Party Information Contributor is not authorized to licence".
  - A Third Party Information Contributor is one "which agreed to grant end-use as well as redistribution rights to its Information to ECCC" (definition 8).
  - So for this feed, the licence grants no right to *use* the data at all. "Use" includes private scoring, not only redistribution.
  - Source: https://eccc-msc.github.io/open-data/licence/readme_en/
- **BC Wildfire and other "Access Only" BC Data Catalogue records:** "the materials are "access only" and reproduction is not permitted without written permission." Downloading readings into a nightly job and keeping them for 60-day windows is reproduction. Permission is free to ask for (Copyright Permission Request Form), but asking conflicts with the 28 Nov "no permission requests" decision. Source: https://www2.gov.bc.ca/gov/content?id=1AAACC9C65754E4D89A118B875E0FBDA
- **NAV CANADA's own website terms** (these cover its site, not ECCC's feeds): "It is strictly prohibited: (a) to copy or reproduce the Site or its content, data or underlying database, in whole or in part, directly or indirectly in any way and for any purpose ... unless express prior authorization has been granted by NAV CANADA". Source: https://www.navcanada.ca/en/terms-of-use.aspx

What this means for Terrace:
- **We don't need a restricted feed.** The archive copy of Terrace A is the same daily high and low, and it is listed as open.
- **Internal-only use only shrinks the third-party question; it doesn't settle it.** If the owner wants the smallest exposure while relying on the archive, the nightly job could score Terrace A without committing its daily values to the public `data` branch. It would keep them in the git-ignored cache and republish them from ECCC each night (about 3 requests), then publish only weights, habit fixes, misses and Certainty.
  - That is a design choice to keep exposure small, not something any licence asks for.
  - Under OGL – Canada, republishing the values is allowed anyway.
- **Not a legal opinion.** Whether bare temperature readings are protected by copyright at all is a legal question this report does not answer.

## 6. How the numbers were made (reproducible; nothing downloaded is committed)

Scripts in this folder, run from the repo root:
- `sh docs/research/terrace_station/fetch.sh` downloads the inputs to the git-ignored `data/cache/terrace_station/`.
- `uv run python docs/research/terrace_station/compare.py` gives section 3a; its output is saved in `compare_output.txt`.
- `uv run python docs/research/terrace_station/mini_backtest.py` gives section 3b; its output is saved in `mini_backtest_output.txt`.

Both outputs hold aggregates only. What the scripts read:
- **ECCC:** `climate-daily` for 1068134 and 1068131, 2024-01-01 to 2026-12-03, one request each, plus station and SWOB lookups.
- **BC air:** E300350 year-to-date CSV (13.3 MB, 1 Jan 2025 to 3 Dec 2026). Hour-ending PST was converted to hour-start UTC, then grouped with `wxc.daily.hourly_to_daily` (−6 h climate day, 22 of 24 hours needed).
- **Open-Meteo:** one Previous Runs call, nine models, `temperature_2m_previous_day1`, town point at 81 m, 20 Nov 2025 to 2 Dec 2026. Headers: cost 24.3, remaining 575.7 of 600 per minute. Paced through `wxc.openmeteo.get_json`.
- **Scoring:** `wxc.consensus.temperature_consensus` and `wxc.certainty.certainty`, lead 1, scored from 2026-01-20.
- NAV CANADA-operated values were used only for the internal comparison above. This report holds aggregates only, as `docs/research/GOES_CLOUD.md` did.

Weather data by Open-Meteo.com (CC BY 4.0). Contains information licensed under the Open Government Licence – British Columbia. Data Source: Environment and Climate Change Canada.

## 7. Full backtest at Terrace A's point (owner approval and Option A, 3 Dec 2026)

**Result: FAIL under the pre-set rule, so nothing was shipped.** Scoring, publishing, config and the app are unchanged.
- Accuracy passes clearly: the Consensus beats the plain average at every lead 1 to 7, for highs and lows.
- Certainty reliability misses in two low-temperature bins. One is just past the limit in the overconfident direction; the other is underconfident.

The rule was written into `backend/scripts/backtest.py` (`pass_rule()`) before Terrace was run:
1. The Consensus misses no more than the plain average at every lead 1 to 7, highs and lows.
2. Every Certainty bin with 100 or more days comes true within 0.063 of what it said. 0.063 is the largest such gap in Kitimat's own backtest (lows, 0.7 to 0.8 bin).

How it was run:
- Command: `uv run python backend/scripts/backtest.py --place terrace`. Full output in `backtest_terrace_output.txt`.
- Scored 1 Jan to 1 Dec 2026, warm-up from 1 Nov 2025, the same method as Kitimat.
- Inputs: Previous Runs at 54.4686 N, 128.5783 W, 217 m, and ECCC climate-daily 1068134 from the climate archive. The real-time NAV CANADA feed was never used.

### Before (plain average) and after (Consensus): average miss, °C

| Lead | High: plain | High: Consensus | Low: plain | Low: Consensus | Days |
|---|---|---|---|---|---|
| 1 | 1.364 | **0.957** | 1.166 | **1.019** | 308 |
| 2 | 1.401 | **1.087** | 1.264 | **1.074** | 307 |
| 3 | 1.449 | **1.187** | 1.267 | **1.149** | 306 |
| 4 | 1.588 | **1.334** | 1.521 | **1.290** | 323 |
| 5 | 1.732 | **1.500** | 1.543 | **1.397** | 299 |
| 6 | 1.863 | **1.703** | 1.726 | **1.512** | 293 |
| 7 | 2.185 | **2.063** | 2.127 | **1.760** | 312 |

- Day 1 high: 1.364 → 0.957 °C (2.46 → 1.72 °F), 30% less miss.
- Kitimat's day 1 high is 1.004 °C on its own (different) period.
- For every source at every lead, the Consensus missed less than that source alone, for highs and lows ("Consensus not closer: none").

### Certainty reliability (leads 1 to 7)

| Bin | High: days, said, came true | Low: days, said, came true |
|---|---|---|
| 0.5 to 0.6 | 211, 0.559, 0.588 | 157, 0.559, **0.669 (+0.109, outside)** |
| 0.6 to 0.7 | 486, 0.654, 0.698 | 353, 0.655, 0.680 |
| 0.7 to 0.8 | 571, 0.751, 0.765 | 561, 0.754, 0.765 |
| 0.8 to 0.9 | 528, 0.846, 0.847 | 700, 0.853, 0.830 |
| 0.9 to 1.0 | 274, 0.943, 0.920 | 348, 0.925, **0.859 (−0.066, outside)** |

- **Highs:** every bin passes.
- **Lows, 0.9 to 1.0:** overconfident by 0.066, against a tolerance of 0.063. This is the bin that matters: a "High" day said 92.5% and came true 85.9%.
- **Lows, 0.5 to 0.6:** underconfident (said less than happened), which is the safe direction.

### For comparison: Kitimat under the same rule
Kitimat **fails rule 1**: at day 7 its Consensus is worse than the plain average (high 2.154 vs 2.099, low 1.613 vs 1.597). It passes rule 2, because the tolerance was taken from Kitimat's own record. Terrace does better than Kitimat on accuracy, and worse on the top bin for lows.

### Options (lead or owner decides; the rule says stop)
1. **Keep the rule and wait.** Rerun after more days, for example monthly. Today's input files stay in the git-ignored cache (`data/cache/terrace/`); the run needs a fresh `--fetch` for newer days.
2. **Ship with a Certainty ceiling for lows at Terrace.** Cap the shown low Certainty (for example at 85%) until the 0.9 to 1.0 bin passes. This is an algorithm change: it needs its own pre-registered test on this backtest and on Kitimat.
3. **Ship as is.** The miss is 0.003 past the tolerance in one bin. This means changing the rule after seeing the result, which our backtest rule exists to prevent. Not recommended.

### Open-Meteo use for this step
- 9 Previous Runs calls, one per model: temperature and precipitation, leads 1 to 7, 1 Nov 2025 to 2 Dec 2026.
- **357.3 weighted** (39.7 each), confirmed by response headers. The lowest remaining was 361.8 of 600 per minute.
- Together with the earlier 24.3 for section 3, this task used 381.6 weighted calls on 3 Dec 2026, from this computer's address (not GitHub's).

### What shipping would need, when the backtest passes (not done)
1. **`config/places.json`, Terrace:**
   - `truth` {ECCC, 1068134, "Terrace A (airport)"}.
   - `lat` 54.4686, `lon` -128.5783, `elevation_m` 217.
   - Keep `comparison_station` E300350. No `obs_station`.
   - Add a `normal` (see the normal item below).
2. **`config/catalogue-archive.json`:** `places.selected()` refuses a catalogue place whose point does not match its verified archive. That error would stop every job with `PLACE_CATALOGUE=1`. Either:
   - rerun `docs/research/catalogue/archive.py` and `verify.py` for the new point (2024 to now; about 680 weighted calls, from the 30-places run), or
   - change the gate so a place with a truth station needs a passing backtest file at its point instead. This is the cheaper option.
3. **Normal:**
   - ECCC's GeoMet normals list Terrace A under the old id 1068130 (and Terrace PCC 1068131). The new 1068134 has none. Those normals are 1981 to 2010 (Kitimat Townsite's normal record says `PERIOD_BEGIN` 1981, `PERIOD_END` 2010).
   - Our normal is built from 1991 to 2020 daily records (`wxc.horizon.fetch_normal_records`, one climate id). At the airport those records are split: 1068130 to 16 Jan 2013, then 1068134.
   - Needs a small change: allow a list of ids for one normal, for example `"normal": {"climate_id": "1068130", "continued_by": "1068134", "station": "Terrace A", "period": "1991-2020"}`. Test it so Kitimat is byte-identical.
   - Source: https://api.weather.gc.ca/collections/climate-normals/items?CLIMATE_IDENTIFIER=1068130
4. **Credit:** no new wording needed.
   - Scoring already adds `wxc.eccc.CREDIT` ("Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.") for any truth station, exactly as for Kitimat. The app's credit line is "Data Source: Environment and Climate Change Canada" (`ios/ForecastShared/Data/EcccAlerts.swift`).
   - Neither place uses "based on Environment and Climate Change Canada data". That phrase is from ECCC's older licence agreement page, so Kitimat's wording is kept.
5. **First nightly cost:** days 8 to 14 need Single Runs at the new point.
   - `fetch_long` asks for every missing 00 UTC run since 2 Apr 2026 (`SINGLE_RUNS_FROM`), within 200 days: about 200 days × 9 models, about 1,800 calls on the first night.
   - At about 1.1 to 1.2 weighted each, that is roughly 2,000 weighted (**estimate**, not measured). It fits inside 5,000 an hour and 10,000 a day with the existing 0.25 s pacing, but the first night after switching will be much heavier than usual.
6. **Data branch:** nightly scoring saves `eccc_daily_1068134.json` and the normal records under `data/store/terrace/history/`, which is public (OGL – Canada, section 5a).
7. **App (owner rule: the #70 session owns this area). Exact Swift changes for the lead to coordinate:**
   - `ios/ForecastShared/Data/PlaceForecast.swift:321`: `noStationIDs` becomes `["lakelse-lake", "mk-bay-marina"]`.
   - `ios/WeatherConsensus/Data/PlaceSelection.swift:253`: the Terrace choice moves to `latitude: 54.4686, longitude: -128.5783`.
   - `ios/WeatherConsensusTests/WidgetTests.swift:83` and `DisplayTruthTests`: drop "terrace" from the no-station lists, and add a case that Terrace shows Certainty when its file has `truth_station`.

### Other free uses of the same data (plan only)
- **E300350 as a check at Terrace A:**
  - Over 685 days, its hourly-average extremes ran +0.90 °C on highs and +1.53 °C on lows against Terrace A, with spreads of 0.79 and 0.95 (section 3a).
  - A nightly check could flag Terrace A days that break that pattern by more than 3 spreads, as a sign of a bad archive value.
  - It could also give the app a "town is usually about 1 °C warmer" note. Both need their own test before use.
- **Terrace A as a sanity check for Lakelse Lake:**
  - Terrace A is 8.8 km (5.5 mi) from the Lakelse Lake point and 141 m (463 ft) higher. It sits on a bench, while the lake is on a valley floor by water. Lows will differ most, on calm, clear nights.
  - Only as a check on the plain average (bias and spread over 60 days, like section 3a). It must never be shown as a Lakelse Lake Certainty, which would need a station at the lake.

## 8. Town-point smart blend (owner, 3 Dec 2026): pre-registration

Owner's direction: keep Terrace's forecast at the town point (54.52167 N, 128.6075 W, 81 m), where people live, and use Terrace A behind the scenes. **Option A is cancelled.** Config lat, lon and elevation do not change.

The rules below were written and committed **before any town candidate was scored**. The inputs were already downloaded (`town_fetch.py`, section 8.6). No town scoring numbers had been computed when this section was committed.

### 8.1 Inputs
- `F_air`: Previous Runs at Terrace A's point (54.4686 N, 128.5783 W, 217 m), temperature, leads 1 to 7, from `backtest.py --place terrace --fetch`.
- `F_town`: Previous Runs at the town point, temperature, leads 1 to 7, 1 Nov 2025 to 2 Dec 2026, from `town_fetch.py`.
- `A`: Terrace A (1068134) daily max and min, ECCC climate archive.
- `E`: E300350 hourly means, as daily max and min of the hourly means on our 06 UTC climate day (`wxc.daily.hourly_to_daily`, 22 of 24 hours needed). The file's hour-ending PST stamp becomes hour-start UTC.
- The model daily values use `wxc.daily.previous_runs_daily`, as the backtest does.

### 8.2 Town truth series `T` (E corrected to true extremes)
- **Spot gap by calendar month**, measured at Kitimat Forest Ave (1064324, ECCC climate-daily and climate-hourly, Sep 2022 to Nov 2026, complete days only, same 06 UTC day):
  - `gs_max[m]`: mean of (ECCC daily max minus the highest on-the-hour temperature).
  - `gs_min[m]`: mean of (ECCC daily min minus the lowest on-the-hour temperature), which is negative.
- **Extra smoothing of hourly means over spot hours**, from Forest Ave's last 30 days of `swob-realtime` hourly records (complete days only):
  - `dx_max`: mean of (highest spot `air_temp` on the hour minus highest `avg_air_temp_pst1hr`).
  - `dx_min`: mean of (lowest `avg_air_temp_pst1hr` minus lowest spot).
  - Both are constants, because only 30 days exist; they are winter-only and labelled as such.
- **The series:** `T_max = E_max + gs_max[m] + dx_max` and `T_min = E_min + gs_min[m] - dx_min`.
- A month with fewer than 20 complete Forest Ave days uses the all-month mean.

### 8.3 Candidates
All use past data only, lagged by lead + 1 like `consensus._trailing`, with the same windows as `wxc.consensus`: habit 30 days (at least 10), error 60 days (at least 20), guardrails 2% floor and 35% cap.
- **P (today):** plain average of `F_town`.
- **OA (reference only, Option A):** `temperature_consensus(F_air, A)`, scored against `A`.
- **Weights `W`:** the `w_` columns of `temperature_consensus(F_air, A)`, for each date, lead and variable.
- **(a) No habit fix:** `sum W * F_town`, renormalised over models present in both.
- **(b) Airport consensus plus a rolling offset:** `OA + off`, where `off` is the trailing 30-day mean of `(T - A)`, lagged lead + 1, with at least 10 days.
  - This reads "airport habit fix plus a town minus airport offset" as: the habit-fixed airport forecast, moved to town by the measured offset. Applying airport habits to town-point model values would count the models' own elevation adjustment twice.
- **(c) Town habit fix:** `sum W * (F_town - b_town)`, where `b_town` is the trailing 30-day mean of `(F_town - T)` for each model, lagged lead + 1, with at least 10 days.

### 8.4 Scoring and the selection rule
- **Scoring:** 1 Jan to 1 Dec 2026, leads 1 to 7, highs and lows. Each (lead, variable) cell is scored on the days where P, (a), (b), (c) and `T` all have values.
- **Reported:** MAE and the within-2 °C rate against `T`. MAE against `A` is reported as a sanity check, where the town candidates are expected to read warm.
- **Selection rule:**
  1. A town candidate is **eligible** only if its MAE against `T` is no more than P's at every lead 1 to 7, for highs and for lows.
  2. Among eligible candidates, the one with the lowest mean MAE over the 14 cells is chosen. If another eligible candidate is within 0.02 °C of it, the simpler one wins, in the order (a), (c), (b).
  3. If no candidate is eligible, Terrace keeps the plain average.

### 8.5 Certainty at town
- For the chosen candidate, compute `wxc.certainty.certainty(trailing MAE of the candidate against T, spread, spread_reference)`, the same call as `backtest.py`.
- **Spread:** the W-weighted spread of the values that were blended. For (a) that is `F_town`, for (c) `F_town - b_town`, and for (b) the OA spread.
- **Pass:** every Certainty bin with 100 or more days, leads 1 to 7, comes true against `T` within 0.063 of what it said. This is the same rule 2 as section 7. Reliability against `A` is reported as a sanity check only.
- **If it fails:** town Certainty is not shown. Certainty "verified at Terrace A (airport)" is not a fallback either, because the airport-point backtest already failed its own reliability rule on lows (section 7).
- **Limit stated in advance:** `T` is a constructed series. Its level rests on the Forest Ave correction measured 46 km (29 mi) away, so a pass is evidence, not proof, at the town itself.

### 8.6 Inputs downloaded (before this section)
- `uv run python docs/research/terrace_station/town_fetch.py`.
- Open-Meteo: 9 Previous Runs calls at the town point, temperature only, 19.85 weighted each, **178.7 weighted** (headers).
- ECCC and BC files are free. All go to the git-ignored `data/cache/terrace/`.

## 9. Town-point blend: results (run after section 8 was committed)

`uv run python docs/research/terrace_station/town_blend.py`. Full output in `town_blend_output.txt`. Scored 1 Jan to 1 Dec 2026, 335 days in each cell.

**Result: candidate (c) passes and is chosen.**
- **Weights:** learned from the airport (Terrace A, ECCC archive).
- **Habit fix:** learned against the town series (E300350 corrected to true extremes).
- **Accuracy:** (c) beats today's plain average at every lead, for highs and lows.
- **Town Certainty:** passes the reliability rule against the town series.

### 9.1 The town correction (section 8.2, measured)
- **Spot gap at Forest Ave:** 1,530 complete days. The true daily high runs 0.24 to 0.60 °C (0.4 to 1.1 °F) above the highest on-the-hour reading: least in December, most in July. The true low runs 0.19 to 0.27 °C below the lowest reading.
- **Extra smoothing of hourly means over spot hours:** 29 winter days. 0.003 °C on highs and −0.014 °C on lows. That is negligible, so the correction is almost all spot gap. It is winter-only and should be rechecked in summer.

### 9.2 Average miss against the town series, °C (bias: forecast minus town)

| Lead | High: P (today) | High: (a) | High: (b) | **High: (c)** | Low: P | Low: (a) | Low: (b) | **Low: (c)** |
|---|---|---|---|---|---|---|---|---|
| 1 | 1.538 | 1.579 | 0.961 | **0.943** | 1.414 | 1.233 | 1.129 | **1.155** |
| 2 | 1.544 | 1.592 | 1.078 | **1.066** | 1.457 | 1.264 | 1.151 | **1.178** |
| 3 | 1.654 | 1.724 | 1.194 | **1.176** | 1.506 | 1.325 | 1.230 | **1.242** |
| 4 | 1.817 | 1.875 | 1.352 | **1.343** | 1.812 | 1.606 | 1.346 | **1.370** |
| 5 | 1.928 | 2.014 | 1.544 | **1.531** | 1.795 | 1.690 | 1.481 | **1.467** |
| 6 | 2.066 | 2.105 | 1.716 | **1.715** | 2.017 | 1.915 | 1.675 | **1.663** |
| 7 | 2.366 | 2.466 | 2.034 | **2.019** | 2.373 | 2.212 | 1.891 | **1.862** |

- **Within 2 °C (3.6 °F), day 1:** highs P 70% → (c) 90%; lows P 75% → (c) 83%.
- **Today's plain average reads cold at town:** day 1 bias −1.20 °C on highs and −0.88 °C on lows. That is the gap people feel.
- **Bias after each candidate:**
  - (c): within ±0.10 °C at every cell.
  - (b): within ±0.15 °C.
  - (a): still −0.6 to −1.9 °C. It has no habit fix, so it keeps the models' cold habit. That is why it fails on highs.
- **Option A, for reference** (airport consensus against Terrace A): day 1 high 0.958 and low 1.021. (c) gives town about the same skill that Option A gives the airport.
- **Selection:**
  - (a) is not eligible: worse than P on highs at all 7 leads.
  - (b) and (c) are both eligible: mean MAE 1.413 and 1.409.
  - (c) wins on mean MAE, and is also the simpler of the two under the 0.02 °C tie rule.

### 9.3 Certainty at town for (c): PASS
Every bin with 100+ days came true within 0.063 of what it said against the town series:

| Bin | Highs | Lows |
|---|---|---|
| 0.5 to 0.6 | +0.051 | +0.035 |
| 0.6 to 0.7 | +0.037 | +0.030 |
| 0.7 to 0.8 | −0.005 | −0.008 |
| 0.8 to 0.9 | +0.002 | −0.043 |
| 0.9 to 1.0 | −0.014 | −0.013 |

- **Top bin for lows** (the one that failed at the airport): said 0.916, came true 0.903.
- **Sanity check against Terrace A:** fails. This is expected and not a fault of (c). (c) forecasts town values about 1 °C warmer than the airport, so its trailing miss against the airport is inflated and its hits there are fewer.
- **Honest limit (stated before the run):**
  - The town series is E300350 hourly averages moved to true extremes by a correction measured at Forest Ave, 46 km (29 mi) away. If that correction is off by a constant, (c)'s habit fix copies the error, and both the forecast level and the hit rate move with it.
  - The Forest Ave spot gap is stable month to month (0.24 to 0.60 °C on highs), so a constant error of more than a few tenths is unlikely, but not proven.
  - Wording for the app: "Certainty checked against Terrace's air station, corrected for hourly averaging". It must not say "measured at a weather station in town".

### 9.4 What shipping (c) needs (not done: needs the lead's go-ahead on scope)
The pass covers **highs and lows, leads 1 to 7**. Nightly scoring and publishing also produce days 8 to 14 and precipitation for every scored place. `why_unusable()` rejects scores without them, and the pre-registration did not cover them. Shipping safely therefore needs one of these:
1. **Hybrid (recommended, smallest).**
   - Terrace publishes (c) for highs and lows on days 1 to 7, with town Certainty.
   - Days 8 to 14 and all precipitation stay on today's plain average, with no Certainty, until each has its own pre-registered test.
   - Needs a per-lead, per-variable "scored" switch in `wxc.score` and `wxc.publish`. Kitimat must be byte-identical. This is a builder task.
2. **Full method.** Extend (c) to days 8 to 14 (Single Runs at town and at the airport, and the normal) and to precipitation (Terrace A daily precipitation, ECCC archive), each pre-registered.
   - Measured cost: none yet. **Estimate** for the first night: about 2 × 1,800 Single Runs calls (both points), about 4,000 weighted. That fits the daily limit but is heavy.

Either way the nightly needs these inputs:
- Previous Runs at the airport point, 200 days (9 calls a night, as Kitimat does).
- Previous Runs at the town point. This exists: the town point is Terrace's configured point.
- Terrace A archive daily, under OGL – Canada.
- E300350 hourly history for 30+ days. The repo saves Kitimat's BC air hours (`kitimat/bc_air/hourly-*.jsonl`). Terrace would add E300350, or read the Province's year-to-date CSV (13 MB) each night.
- The Forest Ave correction: the 12 monthly constants plus `dx`, committed as measured numbers with this script as their source, and rechecked yearly.
- **If E300350 goes quiet:** (c)'s habit fix needs 10 of 30 days. With fewer, fall back to (b) (airport consensus plus the last good offset). If neither is possible, fall back to the plain average and hide Certainty.
- **Config, plan:** add to Terrace `"weights_station": {"network": "ECCC", "climate_id": "1068134", "station": "Terrace A (airport)", "lat": 54.4686, "lon": -128.5783, "elevation_m": 217}` and `"town_truth": {"network": "BC-ENV-AQ", "id": "E300350", "correction": "forest_ave_spot_gap_v1"}`. Keep `truth` null until publish can show what Certainty is checked against. Lat, lon and elevation are unchanged.
- **App (#70 area, lead to coordinate):** when Terrace's file carries town Certainty, `PlaceForecast.swift:321` `noStationIDs` drops "terrace". `PlaceSelection.swift:253` keeps the town coordinates. Data and credits adds "Weights: Terrace A (airport), ECCC climate archive" and "Town check: Terrace Skeena Middle School, BC Ministry of Environment (OGL-BC)".

### 9.5 Other uses of hourly-average stations (plan only; to-do #73 point 1 is covered by 9.1)
- **Gap fill when the truth station is missing:**
  - The rolling (T − A) offset is steady (day-to-day spread 0.8 °C on highs, section 3a).
  - When Terrace A misses a day, the corrected E300350 value minus the 30-day offset can stand in for scoring. It must be labelled as filled and capped at, for example, 3 days in any 30.
  - The same trick at Kitimat: Whitesail or Riverlodge corrected values for Forest Ave gaps. This needs its own test of how often filled days change a weight.
- **Kitimat cross-check:** each night, compare Forest Ave's daily high and low with the corrected Whitesail series. Flag a day more than 3 spreads off as a possible station fault before it trains weights. This is detection only, never a replacement.
- **Lakelse Lake:** no hourly-average station within 10 km (8.8 km to Terrace A, 15 km to E300350). Keep the plain average.

### 9.6 Precipitation and "what people see and feel" (plan only, cheap wins)
- **Airport precipitation as a weight source:** Terrace A's archive daily total precipitation (OGL – Canada, same channel as above) could score the models' precipitation the way Forest Ave does at Kitimat. Rain falls more evenly across 6 km than temperature changes, so weighting town rain from the airport is likelier to transfer than temperature. It needs a pre-registered test like section 8.
- **Wet or dry verification from radar:** ECCC radar (OGL – Canada, MSC GeoMet) at the town pixel can check "did it rain in town this hour or day". ECCC's 6-hour gauge-and-radar precipitation analysis (CaPA/RDPA, already cited in `docs/handoff/41-overall-weather.md`) gives a gridded daily total. Both are free, and they cover Terrace, Lakelse Lake and MK Bay Marina, places with no gauge.
- **Sky and condition:** the GOES study (`docs/research/GOES_CLOUD.md`) found satellite cloud too patchy to verify clear skies. Nothing cheap there yet.
- **Rain or snow at town:** E300350 has temperature and humidity (no gauge), so a wet-bulb phase check of the forecast's rain and snow word is possible from open data. It needs a test like the Forest Ave phase work.

### 9.7 Open-Meteo use, whole task (3 and 4 Dec 2026, this computer's address, header-confirmed)
| Step | Calls | Weighted |
|---|---|---|
| Section 3 preview, town point, day 1 | 1 | 24.3 |
| Section 7, airport point, temperature and precipitation, leads 1 to 7 | 9 | 357.3 |
| Section 8, town point, temperature, leads 1 to 7 | 9 | 178.7 |
| **Total** | **19** | **560.3** |

All paced through `wxc.openmeteo.get_json`: 2 in flight, 0.5 s gap. Lowest remaining: 361.8 of 600 per minute.

## 10. The shipped blend against the research run (4 Dec 2026)

Owner decision (4 Dec): ship candidate (c) for highs and lows on days 1 to 7. Days 8 to 14 and precipitation stay a plain average, with no Certainty. Code: `backend/wxc/townblend.py`, wired into `backend/wxc/score.py` and `backend/wxc/publish.py`.

The shipped code differs from section 9's script in two ways, both on purpose:
- The town series uses the rounded constants `SPOT_GAP` and `MEAN_SMOOTHING` instead of recomputing them. The largest difference from section 9's series is 0.001 deg C (0.002 deg F) on 701 days.
- The guardrails (2% floor, 35% cap) are applied after masking to the sources present at the town point, as publish's `consensus.blend` does. Section 9 applied them at the airport, before masking.

Result (`town_blend_shipped.py`, output in `town_blend_shipped_output.txt`, same days 1 Jan to 1 Dec 2026, no new downloads):
- Mean miss over the 14 cells: shipped 1.410 deg C, section 9's (c) 1.409, plain average 1.806 (2.538, 2.536 and 3.251 deg F).
- Only day 4 changes: high 1.343 to 1.347, low 1.370 to 1.375. All other cells are identical to 3 decimals.
- No cell is worse than the plain average. Certainty reliability: PASS, every bin of 100 or more days within 0.063.

Nightly cost: one more set of Previous Runs (the airport point, the same 9 deterministic sources) and, on most nights, one Province file of about 6 MB. Terrace has no Single Runs and no normal, so it skips those calls.
