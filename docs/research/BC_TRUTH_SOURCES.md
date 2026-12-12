# Truth for the weather word at any BC point

Research only, 11 Dec 2026. No code or app change. Sources are numbered [Sn] and listed at the end with their URL. Every page marked "read" was opened on 11 Dec 2026. Pages that could not be opened are marked as such, and nothing from them is stated as fact.

## Answer first
- **Sky:** GOES-18 is the only open sky truth that covers all of BC every 10 minutes. It is free and anonymous, and the archive starts 11 May 2022 [S27]. It is a usable truth only once it is checked against BC's 33 sky-reporting stations, not just Terrace. Parallax and snow are its known weak points.
- **Rain or dry:** ECCC's HRDPA (2.5 km [1.6 mi], every 6 h) is the best open precipitation truth for any point [S5]. Datamart keeps only 30 days [S3], so we must archive it ourselves from day one. CaPA is known to be weakest in BC-type mountains [S43].
- **Snow, fog, feel:** snow on the ground comes from CaLDAS (2.5 km, 3-hourly) [S13] and IMS (1 km [0.6 mi], daily) [S34]. Fog has no open gridded truth: no low-cloud or fog product is in the GOES-18 bucket [S27], so fog can only be verified at observer stations. For feel, temperature, dew point and wind come from CaLDAS and from analyses via Open-Meteo [S40].
- **Methods:** to give places with no history a track record, borrow skill from similar places (partial pooling) and calibrate Certainty with a simple logistic fit before trying anything fancier.
- **Excluded by owner rule, unchanged:** BC Wildfire, BC highways (MoTI) and NAV CANADA data are never fetched, stored or published by the jobs (`docs/HOSTING.md`). This doc lists them for completeness only.

## Part 1. Truth sources for places with no station

### ECCC Datamart and GeoMet rules that apply to every ECCC source
- "For systematic data retrieval, the AMQPS service must be used". `wget` and `curl` are for ad hoc retrieval only. "Do not request directory listings to assess the availability of new data." [S1]
- Usage at "86,400 requests per day or higher (about 1 request per second)" means contacting MSC. Sustained use above that level may lead to limited or revoked access. MSC may block users and may change the policy. No SLA is stated. [S1]
- Retention: "a 30-day retention period is in effect" on the Datamart and on its HPFX mirror. Paths are `dd.weather.gc.ca/YYYYMMDD/WXO-DD/...`, with `/today` as a shortcut [S3]. For data older than 30 days there is no online service. Retrieval is cost recovered at $118 an hour, with a $118 minimum. Forecast data are kept 5 years. [S4]
- Licence: the ECCC Data Server End-use Licence allows any lawful use, commercial included. Credit as "Data Source: Environment and Climate Change Canada" and name any third-party contributor [S2].
- Archive started 12 Dec 2026 (owner approved): `backend/scripts/hrdpa_archive.py` saves the final 6 h (00, 06, 12, 18 UTC) and 24 h (06, 12 UTC) files whole, about 36 MB a day, into `data/archive/hrdpa/` (git-ignored), twice a day on the development Mac by a launchd job until the Mac mini takes over. First run saved 12 Nov to 11 Dec 2026 (180 files, about 1 GB).
- Check (ours, 11 Dec): the documented HRDPA path `.../today/model_hrdpa/2.5km/00/` returned 404. The dated path `.../20261211/WXO-DD/model_hrdpa/2.5km/00/` worked, with files of about 6 MB each. Confirm paths before coding, and use AMQP rather than listings.

### Sky: GOES-18 ABI on the NOAA open data bucket
- **Access:** bucket `noaa-goes18` (AWS us-east-1). Anonymous access, "No AWS account required". New files are added "as soon as it's available", with an SNS topic for each new object. NODD data "can be used as desired". Attribution is requested, and no NOAA endorsement may be implied. No cost is stated. [S26]
- **Archive (our bucket listing):** `ABI-L2-ACMF` (clear sky mask, full disk) and `ACMC` start on day 131 of 2022 (11 May 2022). `ABI-L2-CCLF` (cloud cover layers) starts on day 137 of 2023 (17 May 2023). Also present: cloud top height (`ACHAF`), phase (`ACTPF`), optical depth (`CODF`), downward shortwave radiation (`DSRF`) and snow cover fraction (`FSCF`). **No low-cloud and fog product is in the bucket.** [S27] GOES-18 became GOES-West on 4 Jan 2023. [S30]
- **Clear sky mask (ACM):** 2 km [1.2 mi] on the fixed grid. Full disk, CONUS and mesoscale sectors, day and night [S28]. Classes are clear, probably clear, probably cloudy and cloudy [S29]. File attributes (ours): good-quality output to a local zenith angle of 70°, degraded to 90°. DQF flags: good, bad, space, degraded. [S27]
- **Cadence and size (ours, 6 Dec 2026):** ACMF has 6 files an hour of about 24 MB [about 23 MiB] each. CCLF has 1 file an hour of about 2.4 MB. ACMC has 12 files an hour of about 4 MB, but its northern edge is 53.5°N, so it misses Kitimat and everything north [S27].
- **Reading a BC subset cheaply:** the ACM variable is gzip-compressed in 250 × 250 chunks (checked in a CONUS file). HTTP range reads of only the chunks over BC therefore avoid the full 24 MB file. Full-disk chunking is not yet checked. CCLF hourly (2.4 MB) is cheap enough to fetch whole. `docs/research/GOES_CLOUD.md` already reads CCLF this way.
- **Parallax (our geometry from the file's projection, sub-point 137.0°W):** viewing zenith angle is 57° at Victoria, 62° at Kitimat, 68° at Fort Nelson and 70° at 60°N 120°W. A cloud at height h appears displaced 1.5 to 2.7 times h away from the sub-point: a 1 km [3,300 ft] stratus deck shifts about 2 km at Kitimat, and a 10 km [33,000 ft] cirrus deck about 19 km [12 mi]. CIMSS confirms that displacement grows with height and viewing angle, and that the correction is a shift toward the sub-point [S31]. In mountains, this means valley cloud is often assigned to the next ridge.
- **Validation:** a CALIPSO assessment of GOES-16 ACM over CONUS is reported at about 86 to 91% overall, with clear-sky detection weaker than cloud detection. That figure comes from a search record only: the article page served a bot check [S32]. NOAA readmes on snow false cloud could not be opened (DNS failure) [S33]. No validation was found for coastal mountains. **Our own evidence:** GOES CCL agreed with the Terrace observer on about 3 days in 4. Strict DQF filtering kept only 2 of 71 clear summer hours (`docs/research/GOES_CLOUD.md`, `docs/research/sky_scoring/OWNER_SUMMARY.md`).

### Rain or dry: ECCC precipitation analyses (CaPA)
| | HRDPA | RDPA |
|---|---|---|
| Grid | 2.5 km [1.6 mi], from HRDPS trial field [S5] | 10 km [6.2 mi], plus a 15 km version; Canada, US, Mexico [S7] |
| Periods | 6 h at 00, 06, 12, 18 UTC; 24 h at 06 and 12 UTC [S5] | 6 h four times a day, 24 h twice [S7] |
| Latency | Prelim 1 h after valid time, final 7 h after [S5][S6] | Same: prelim about 1 h, revised 7 h later for late gauges [S7] |
| Format | GRIB2. Each file also holds a confidence index [S6] | GRIB2 plus confidence index; GeoMet WMS [S8] |
| Archive | Datamart 30 days [S3]; no long archive stated [S5] | GRIB2 archive 6 Apr 2011 to 23 Sep 2023, plus a 2002 to 2012 reanalysis, on `collaboration.cmc.ec.gc.ca` [S8] |
- **CaSPAr** (ECCC NWP and analysis archive, online since June 2017 per the BAMS paper) [S9]: the site refused connection on 11 Dec, so its product list, start dates and terms are **not verified**.
- **Mountains:** at about 100 stations in western Canada and the NW US, CaPA "performed worst" against GEM-LAM and GEM15. Models underestimated amounts overall but overestimated light categories [S43]. Treat HRDPA as truth for wet or dry first and for amount second. Use the confidence index to drop weak cells.
- **Radar:** the North American composite and surface precipitation type are on GeoMet at 1 km, every 6 minutes. Only "the last 3 hours of data is available" there [S10]. Datamart holds GIF images for 30 days [S11][S3]. ECCC has no online radar archive. Raw ODIM_H5 is cost recovered [S4]. Historical images sit in the National Climate Data archive [S12]. Radar beams are blocked by BC terrain: verify coverage maps before trusting a valley.

### Snow cover and snow on the ground
- **CaLDAS-NSRPS (ECCC):** 2.5 km, analyses every 3 h, launched 4 times a day [S13]. Files include SnowDepth, SnowWaterEquiv, AirTemp and Dewpoint at 1.5 m, and RadiativeTemp. Format NetCDF, at `dd.weather.gc.ca/today/model_nsrps-caldas/2.5km/{HH}/` [S13]. Datamart retention is 30 days [S3]. ECCC licence [S2].
- **NOAA IMS:** daily, at 1, 4 and 24 km. Coverage runs from 5 Feb 1997 (resolutions started at different dates, not stated on the page). HTTPS at `noaadata.apps.nsidc.org/NOAA/G02156/`, no login mentioned. Citing the data set is "a condition of using these data". NSIDC advises against operational reliance on its servers. [S34] IMS is analyst-made. IMS and MODIS disagree most in the melt season (Frei and Lee 2010, search record only) [S38].
- **MODIS MOD10A1:** 500 m [1,640 ft], daily from 24 Feb 2000, HDF-EOS2. Needs a free NASA Earthdata login. Cloud is "the biggest limitation". A newer version, 7, exists. [S35] **VIIRS VNP10A1:** 375 m [1,230 ft] from 19 Jan 2012, HDF-EOS5, same login [S36].
- **CMC daily snow depth:** 24 km [15 mi], 1 Aug 1998 to 31 Dec 2020 only, so it is history and not live [S37].

### Temperature and wind at points with no station (feel)
- **CaLDAS-NSRPS** 1.5 m air temperature and dew point at 2.5 km, every 3 h [S13]. Wind is not in the file list. Stations are assimilated, so do not score against those same stations.
- **ERA5-Land:** 0.1° (9 km [5.6 mi] native), hourly, January 1950 to present, updated daily. CC-BY licence, credit DOI 10.24381/cds.e2161bac [S39]. Via Open-Meteo it arrives with a "5 days delay". Open-Meteo also offers the ECMWF IFS analysis (long window) at 9 km, 6-hourly, from 2024 with 2 days delay [S40]. Open-Meteo data are CC BY 4.0, with "Weather data by Open-Meteo.com" next to the data. The server code is AGPLv3. The licence page says nothing about limits on a self-hosted copy [S41].
- **CaSR (ECCC surface reanalysis):** v3.2, public since November 2025, about 10 km, hourly, 1968 to 2024 [S42]. Licence not stated on the page. It is history only (ends 2024), which is useful for climatology and analogs.
- No BC validation of ERA5-Land 2 m temperature was found. Studies elsewhere blame station-to-grid elevation gaps (search records only; not cited as fact).

### Station and observer networks (validation of the gridded truth)
- **ECCC hourly climate observations:** Open Government Licence - Canada, from 1953, via OGC API and Datamart [S18]. Our query of `climate-hourly` for BC, 1 Dec 2026, 12 to 15 UTC [S19], returned 138 stations. **33 carried a sky or weather term** (Clear, Mainly Clear, Mostly Cloudy, Cloudy, Rain, Snow, Fog and others). Examples are Terrace A, Smithers, Prince Rupert, Sandspit, Fort Nelson A, Williams Lake A, Kamloops A, Castlegar A, Whistler A and Tofino A. These 33 are the honest ground truth for GOES and fog. Several are NAV CANADA staffed, so keep rows in the git-ignored cache and commit only scores, as `docs/ALGORITHM.md` already does for Terrace.
- **METAR remarks:** MANOBS 8th edition, Amendment 3, effective 9 Oct 2026, governs them. Remarks list cloud type and amount for each layer (example "SC1CI1"), and CB and TCU are always reported [S20]. METARs are NAV CANADA data: internal validation only (owner rule).
- **Partner SWOB networks on Datamart** [S14] (our count from the partner list): BC Ministry of Forests (wildfire) 259 stations, BC MoTI 185, BC ENV 115 + 59 + 2, BC Hydro 101, DND/Coast Guard 29, Metro Vancouver 28, Parks Canada 13, CRD 9, Rio Tinto 6. Every feed's attribution says "All rights reserved". The Open Canada records for the BC Forests network (254 stations, hourly) [S16] and the BC ENV air quality network [S17] say "Open Government Licence - Canada". **The licence is conflicting**: ask the provider before any use. BC Forests and MoTI stay excluded by owner rule. The air-quality network is already used for Kitimat "now" under OGL-BC (`docs/HOSTING.md`).
- **PCIC BC Station Data:** portal with NetCDF, CSV or Excel downloads. Data are "subject to the terms of use of each source organization", are unreviewed and preliminary [S21].

### Cameras
- **DriveBC HighwayCams:** the BC Data Catalogue record lists the camera locations under the Open Government Licence - British Columbia. The list is updated monthly, last on 1 Dec 2026, and holds 1,045 cameras. Images are at `www.drivebc.ca/images/{id}.jpg` [S22]. The HighwayCam terms and FAQ pages failed to load (DNS) [S23], so the image licence, archive and automated-retrieval rules are **not verified**. Search snippets suggest older pages require a licence agreement and keep only 24 h of images; this is unconfirmed. `www.drivebc.ca/robots.txt` disallows nothing [S25]. The OGL-BC API terms let the provider impose limits without notice [S24]. Excluded by owner rule in any case. No other open BC camera network was found.

## Part 2. Methods for places with little or no history
- **Partial pooling (hierarchical shrinkage):** Efron and Morris show that pulling each unit's noisy estimate toward a group mean beats raw per-unit estimates (JASA 70:311 to 319, 1975; search record) [S44]. Lerch and Baran's semi-local EMOS adds data from similar stations (by climate, forecast error, location). It beats regional models and matches or beats local ones [S45]. **Here:** estimate each model's weather-word hit rate per place as a weighted mix of the place's own record and a pool of similar places (terrain class, coast or interior, elevation band). The pool share shrinks as the place's own days grow.
- **Supplemental locations (NWS NBM):** Hamill (MWR 2017) fills each grid point's training sample with points of similar climate and terrain, because 60 days alone is too few. A later paper notes this blurs western-US terrain detail (search record) [S46]. **Here:** this is the pooling rule above, but terrain-matched pools must be tested against blur in BC valleys.
- **Model output statistics:** MOS fits predictands to model output (Glahn and Lowry 1972; MDL page, search record) [S47]. ECCC's UMOS updates its equations through model changes and needs about 300 cases for new data. Cloud amount was handled by discriminant analysis (Wilson and Vallée 2002, search record) [S48]. ECCC's current open GDPS statistical product post-processes only 1.5 m temperature [S49]. **Here:** MOS needs local truth. It becomes possible at any grid point once GOES and HRDPA truth exist.
- **Analog ensembles:** Delle Monache et al. (MWR 2013) build a probability forecast from past observations that followed the closest past forecasts (search record) [S50]. **Here:** this suits sky words at gridded truth points, using CaSR or our own archive as history. It needs a year or more of truth per point.
- **Regime-dependent weighting:** Allen, Ferro and Kwasniok (QJRMS 2019) condition post-processing on a few large-scale regimes. Gains are largest when the predictand's distribution shifts with the regime (search record) [S51]. **Here:** for the BC coast, onshore and outflow flow regimes may change which model wins on cloud. This is a later step, after pooling.
- **Calibration of categorical forecasts:** use reliability diagrams. Platt (logistic) scaling "is most effective for small sample sizes". Isotonic does as well or better only with "greater than ~ 1000 samples" and otherwise overfits [S52]. **Here:** calibrate Certainty for the weather word with a pooled logistic fit per region. Use isotonic only once a pool passes about 1,000 cases. This answers the reliability failure in `docs/research/word_certainty/`.
- **How national services verify sky and precipitation type:**
  - **NWS NBM:** v4.2 removed the sky-cover and ceiling consistency check and reworked precipitation-type inputs [S53]. Sky cover is calibrated to URMA. URMA assimilates METAR and GOES sky cover, has a night gap and had a snow false-cloud bug (VLab forum, search record) [S54].
  - **Met Office IMPROVER:** BAMS 104(3), 2023. Separate probabilistic chains for each variable, rain or snow from neighbourhood processing (search record; paper not opened) [S55].
  - **DWD MOSMIX:** about 5,400 points, about 2,800 with their own coefficients and 2,600 interpolated from neighbours. Hourly updates with the latest observations. Elements include precipitation type and sunshine duration [S56]. How DWD verifies cloud against satellite could not be read: the PDF report was not text-extractable.
  - **ECCC:** no public page on sky verification against satellite was found.
  - Common thread: analyses (URMA, CaPA) serve as truth on grids, and stations check the analyses.

## Part 3. Ranked steps for the weather word at any BC point

| # | Step | Cost | Effort | Test first |
|---|---|---|---|---|
| 1 | **Archive truth grids now:** HRDPA 6 h and 24 h, CaLDAS 3-hourly and radar precipitation type, cropped to BC, via AMQP into the `data` branch or the Mac mini. Lost days cannot be recovered after 30 days [S3][S4]. | $0 (HRDPA about 6 MB a file uncropped, 6 final files a day) | Small | That AMQP works from Actions or the Mac mini within [S1], and the storage growth limits in `docs/HOSTING.md` |
| 2 | **GOES-18 sky truth grid for BC:** CCLF hourly plus ACM chunk reads, with parallax shift from cloud top height and IMS snow mask to flag false cloud. Score every model's sky word at every cell. | $0 | Medium | Pre-registered agreement with the 33 BC observer stations [S19] by season, day or night, and snow or no snow, against an "always cloudy" baseline. Pass at least 3 interior and 3 coastal stations. Resolve the DQF boundary question in `GOES_CLOUD.md` first. |
| 3 | **Partial pooling of model skill:** shrink each place's word hit rates toward terrain-class pools [S44][S45][S46]. | $0 | Medium | Leave-one-station-out on the 33 stations: does a pooled weight from neighbours beat equal weight, and beat raw local weight at 30, 60 and 120 days? |
| 4 | **Calibrate Certainty for the word:** pooled logistic fit, isotonic past about 1,000 cases [S52]. | $0 | Small | Reliability on a held-out year meets the bar already set in `word_certainty/`. Report before and after with `backtest.py`. |
| 5 | **Rain or dry and snow from HRDPA plus radar type plus CaLDAS temperature:** a wet hour where the HRDPA confidence index is high; snow where radar type says snow or the CaLDAS temperature is under about 1 °C [34 °F]. | $0 | Medium | Wet-day hit rate and false alarms of HRDPA against ECCC stations that are not assimilated (if any can be shown), split coast, interior and mountain [S43]. Keep Terrace and Kitimat as checks. |

Not recommended now: cameras (licence unverified and excluded), partner SWOB networks (licence conflict), and analog or regime methods (need a year of the truth from steps 1 and 2 first). Fog stays verified at observer stations only.

## Could not be verified on 11 Dec 2026
- CaSPAr site (connection refused) [S9], so its product list and start dates are unknown. NOAA GOES-18 readmes on noaasis.noaa.gov (DNS failure) [S33]. The CALIPSO validation article (bot check) [S32].
- DriveBC HighwayCam terms and FAQ (DNS failure) [S23]. NBM versions page (403). DWD verification report (PDF not text-extractable).
- Full-disk ACM chunk layout. CaSR licence. Whether the ERA5-Land CDS download needs an account. IMS latency. HRDPA Datamart path (one 404, see above).
- Papers marked "search record" were not opened. Their one-line summaries come from search abstracts and must be read before any of them drives a decision.

## Sources (read 11 Dec 2026 unless marked)
- S1 ECCC usage policy, https://eccc-msc.github.io/open-data/usage-policy/readme_en/
- S2 ECCC end-use licence, https://eccc-msc.github.io/open-data/licence/readme_en/
- S3 MSC Datamart, https://eccc-msc.github.io/open-data/msc-datamart/readme_en/
- S4 MSC open data FAQ, https://eccc-msc.github.io/open-data/faq/readme_en
- S5 HRDPA, https://eccc-msc.github.io/open-data/msc-data/nwp_hrdpa/readme_hrdpa_en/
- S6 HRDPA on Datamart, https://eccc-msc.github.io/open-data/msc-data/nwp_hrdpa/readme_hrdpa-datamart_en/
- S7 RDPA, https://eccc-msc.github.io/open-data/msc-data/nwp_rdpa/readme_rdpa_en/
- S8 RDPA on Datamart, https://eccc-msc.github.io/open-data/msc-data/nwp_rdpa/readme_rdpa-datamart_en/
- S9 CaSPAr, https://caspar-data.ca/ (not reachable); Mai et al. 2020, BAMS, https://doi.org/10.1175/BAMS-D-19-0143.1 (search record)
- S10 Radar on GeoMet, https://eccc-msc.github.io/open-data/msc-data/obs_radar/readme_radar_geomet_en/
- S11 Radar overview, https://eccc-msc.github.io/open-data/msc-data/obs_radar/readme_radar_en/
- S12 ECCC radar about page, https://www.canada.ca/en/environment-climate-change/services/weather-general-tools-resources/radar-overview/about.html
- S13 CaLDAS-NSRPS, https://eccc-msc.github.io/open-data/msc-data/nwp_caldas-nsrps/readme_caldas-nsrps_en/ and https://eccc-msc.github.io/open-data/msc-data/nwp_caldas-nsrps/readme_caldas-nsrps-datamart_en/
- S14 SWOB on Datamart, https://eccc-msc.github.io/open-data/msc-data/obs_station/readme_obs_insitu_swobdatamart_en/ ; partner list, https://api.weather.gc.ca/collections/swob-partner-stations/items?f=json&limit=10000
- S16 BC Forests Fire Weather Network (Open Canada), https://open.canada.ca/data/en/dataset/9179b74a-bad3-436a-aa33-ffc5018cc519
- S17 BC ENV air quality and met network (Open Canada), https://open.canada.ca/data/en/dataset/542bff26-7f7f-4e79-a026-6cee8eed18a1
- S18 ECCC hourly climate observations (Open Canada), https://open.canada.ca/data/en/dataset/df2e6e1a-6057-4c4d-a509-94aa57705a8c
- S19 Our query, https://api.weather.gc.ca/collections/climate-hourly/items?f=json&PROVINCE_CODE=BC&datetime=2026-12-01T12:00:00Z/2026-12-01T15:00:00Z&limit=2000
- S20 MANOBS, https://www.canada.ca/en/environment-climate-change/services/weather-manuals-documentation/manobs-surface-observations.html
- S21 PCIC station data portal, https://www.uvic.ca/pcic/data-analysis-tools/data-portal/station-data/index.php
- S22 BC Data Catalogue, DriveBC HighwayCams, https://catalogue.data.gov.bc.ca/api/3/action/package_show?id=bc-highwaycams
- S23 DriveBC HighwayCam terms, https://images.drivebc.ca/bchighwaycam/pub/html/www/terms.html (not reachable)
- S24 OGL-BC API terms, https://www2.gov.bc.ca/gov/content/data/policy-standards/data-policies/open-data/api-terms-of-use-for-ogl-information
- S25 DriveBC robots.txt, https://www.drivebc.ca/robots.txt
- S26 NOAA GOES on AWS, https://registry.opendata.aws/noaa-goes/
- S27 Bucket listings and file attributes (ours), https://noaa-goes18.s3.amazonaws.com/?list-type=2&prefix=ABI-L2-ACMF/&delimiter=/ (same for other products)
- S28 ACM catalogue record, https://catalog.data.gov/dataset/noaa-goes-r-series-advanced-baseline-imager-abi-level-2-clear-sky-mask-acm
- S29 GOES-R products, https://www.nesdis.noaa.gov/our-satellites/currently-flying/goes-east-west/goes-r-series-data-products
- S30 GOES-18 now GOES West, https://www.nesdis.noaa.gov/news/earth-orbit-noaas-goes-18-now-goes-west
- S31 CIMSS parallax notes, https://cimss.ssec.wisc.edu/goes/webapps/parallax/notes_parallax.html
- S32 GOES-16 ACM vs CALIPSO, https://pmc.ncbi.nlm.nih.gov/articles/PMC8243760 (bot check; search record)
- S33 GOES-18 ACM readme, https://www.noaasis.noaa.gov/pdf/ps-pvr/goes18/ABI/Clear%20Sky%20Mask/Full/GOES-18_ABI_L2_Cloud_Mask_Full_ReadMe.pdf (not reachable)
- S34 IMS, https://nsidc.org/data/g02156/versions/1
- S35 MOD10A1, https://nsidc.org/data/mod10a1/versions/61
- S36 VNP10A1, https://nsidc.org/data/vnp10a1/versions/2
- S37 CMC snow depth, https://nsidc.org/data/nsidc-0447/versions/1
- S38 Frei and Lee 2010, https://www.cen.uni-hamburg.de/en/icdc/data/cryosphere/docs-cryo/freiandlee-rse-2010.pdf (search record)
- S39 ERA5-Land, https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land
- S40 Open-Meteo Historical API, https://open-meteo.com/en/docs/historical-weather-api
- S41 Open-Meteo licence, https://open-meteo.com/en/licence
- S42 CaSR, https://hpfx.collab.science.gc.ca/~scar700/rcas-casr/overview.html
- S43 Schirmer and Jamieson 2015, The Cryosphere 9:587, https://tc.copernicus.org/articles/9/587/2015/
- S44 Efron and Morris 1975, https://doi.org/10.1080/01621459.1975.10479864 (search record)
- S45 Lerch and Baran, https://arxiv.org/abs/1509.03521
- S46 Hamill 2017 NBM precipitation, https://repository.library.noaa.gov/view/noaa/28094 (search record)
- S47 MDL "What is MOS?", https://vlab.noaa.gov/web/mdl/mos (search record)
- S48 Wilson and Vallée 2002, https://doi.org/10.1175/1520-0434(2002)017%3C0206:TCUMOS%3E2.0.CO;2 (search record)
- S49 ECCC GDPS statistical post-processing, https://eccc-msc.github.io/open-data/msc-data/nwp_gdps/readme_gdps-statpostproc-datamart_en
- S50 Delle Monache et al. 2013, https://doi.org/10.1175/MWR-D-12-00281.1 (search record)
- S51 Allen, Ferro and Kwasniok 2019, https://doi.org/10.1002/qj.3638 (search record)
- S52 scikit-learn probability calibration, https://scikit-learn.org/stable/modules/calibration.html
- S53 NWS SCN 24-41, NBM v4.2, https://www.weather.gov/media/notification/pdf_2023_24/scn24-41_nbm_v4.2.pdf
- S54 NOAA VLab RTMA/URMA forum, https://vlab.noaa.gov/web/715073/home/-/message_boards/message/4717554 (search record)
- S55 IMPROVER, Roberts et al. 2023, https://impacts.ucar.edu/en/publications/improver-the-new-probabilistic-postprocessing-system-at-the-met-o/ (search record)
- S56 DWD MOSMIX, https://www.dwd.de/EN/ourservices/met_application_mosmix/met_application_mosmix.html
