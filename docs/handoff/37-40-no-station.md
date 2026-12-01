# Forecasts without a daily station

## Decision

**Trial a half-strength temperature correction from terrain-matched neighbours. Use the plain model mean wherever comparable donors are unavailable.** Across the summer holdout, removing local calibration increased the average high error by **0.16 °C [0.29 °F]** and the low error by **0.61 °C [1.09 °F]**. The low-temperature advantage remained positive at every lead. For highs, the intervals included zero from day five onward.

For precipitation amount, local calibration saved **0.05 mm** on average. Canadian RDPA and US URMA are candidates for a rain-weight trial. Keep Certainty hidden at Terrace and MK Bay Marina. Their hourly air stations can verify a forecast of hourly-average extremes, but the Forest Ave check found that this target can overstate the chance of hitting the actual daily high.

## What local calibration buys

The comparison hides the local station from the fallback and uses its measured daily high, low and precipitation for verification. The local benchmark gets that station's past observations as it would in service. Both forecasts use the same available deterministic models at the station coordinates. Local temperature calibration subtracts each model's trailing bias and applies its inverse squared-error weight. Local precipitation calibration changes only the amount weights, using inverse absolute error. The gap estimates the value of a station record **at the sampled sites**. There is no direct observation of error at an unmonitored ridge, lake or shoreline.

MAE is mean absolute error. A positive gain means the method reduced MAE relative to the arithmetic model mean. Temperature **errors and differences** are in °C with °F in brackets, using the temperature-difference conversion. Rain is accumulated liquid-equivalent precipitation in mm. The detailed tables retain the denominators, absolute MAE intervals and paired comparisons. [Panel results](../research/no_station/results/panel.csv) · [Every station and lead](../research/no_station/results/station_leads.csv)

<!-- start gap -->
**High (°C [°F]).**

| Lead | Pairs | Plain mean MAE | Local MAE | Gain from local | 95% interval for gain |
| --- | --- | --- | --- | --- | --- |
| 1 | 1099 | 1.19 [2.14] | 0.93 [1.68] | 0.26 [0.46] | 0.11 to 0.43 [0.20 to 0.78] |
| 2 | 1099 | 1.31 [2.35] | 1.12 [2.01] | 0.19 [0.34] | 0.04 to 0.37 [0.07 to 0.67] |
| 3 | 1099 | 1.46 [2.63] | 1.28 [2.30] | 0.18 [0.33] | 0.04 to 0.36 [0.08 to 0.64] |
| 4 | 1094 | 1.62 [2.92] | 1.46 [2.62] | 0.16 [0.29] | 0.02 to 0.35 [0.03 to 0.62] |
| 5 | 756 | 1.74 [3.13] | 1.62 [2.91] | 0.12 [0.22] | -0.03 to 0.30 [-0.06 to 0.55] |
| 6 | 1099 | 2.11 [3.80] | 2.02 [3.64] | 0.09 [0.16] | -0.03 to 0.22 [-0.05 to 0.40] |
| 7 | 1099 | 2.39 [4.30] | 2.30 [4.14] | 0.09 [0.15] | -0.05 to 0.23 [-0.09 to 0.42] |
| all | 7345 | 1.69 [3.04] | 1.53 [2.76] | 0.16 [0.29] | 0.04 to 0.31 [0.06 to 0.56] |

**Low (°C [°F]).**

| Lead | Pairs | Plain mean MAE | Local MAE | Gain from local | 95% interval for gain |
| --- | --- | --- | --- | --- | --- |
| 1 | 1099 | 1.93 [3.47] | 1.11 [1.99] | 0.82 [1.48] | 0.50 to 1.19 [0.90 to 2.15] |
| 2 | 1099 | 2.02 [3.64] | 1.21 [2.17] | 0.82 [1.47] | 0.50 to 1.19 [0.89 to 2.14] |
| 3 | 1099 | 2.10 [3.78] | 1.28 [2.30] | 0.82 [1.48] | 0.49 to 1.22 [0.88 to 2.19] |
| 4 | 1095 | 1.93 [3.47] | 1.33 [2.40] | 0.59 [1.07] | 0.33 to 0.90 [0.59 to 1.62] |
| 5 | 756 | 1.93 [3.48] | 1.42 [2.55] | 0.51 [0.93] | 0.23 to 0.87 [0.41 to 1.57] |
| 6 | 1099 | 1.87 [3.36] | 1.51 [2.72] | 0.36 [0.64] | 0.15 to 0.61 [0.27 to 1.09] |
| 7 | 1099 | 2.03 [3.66] | 1.71 [3.07] | 0.33 [0.59] | 0.12 to 0.56 [0.22 to 1.00] |
| all | 7346 | 1.97 [3.55] | 1.36 [2.45] | 0.61 [1.09] | 0.36 to 0.91 [0.64 to 1.64] |

**Rain (mm).**

| Lead | Pairs | Plain mean MAE | Local MAE | Gain from local | 95% interval for gain |
| --- | --- | --- | --- | --- | --- |
| 1 | 1099 | 1.00 | 0.95 | 0.05 | 0.01 to 0.12 |
| 2 | 1099 | 1.09 | 1.05 | 0.04 | -0.0003 to 0.09 |
| 3 | 1099 | 1.20 | 1.18 | 0.03 | -0.004 to 0.07 |
| 4 | 1099 | 1.21 | 1.17 | 0.05 | 0.01 to 0.10 |
| 5 | 1099 | 1.33 | 1.28 | 0.05 | 0.01 to 0.13 |
| 6 | 1099 | 1.42 | 1.35 | 0.07 | 0.03 to 0.13 |
| 7 | 1099 | 1.52 | 1.45 | 0.08 | 0.01 to 0.18 |
| all | 7693 | 1.25 | 1.20 | 0.05 | 0.02 to 0.10 |

The plain mean’s all-lead 95% MAE intervals were high 1.51 to 1.89 [2.71 to 3.41], low 1.56 to 2.44 [2.81 to 4.39], rain 0.81 to 1.77, in °C [°F] for temperature and mm for rain.

The shared wet-day vote had a Brier score of 0.120 across leads, from 0.088 at day one to 0.148 at day seven. Lower is better. [Wet-day results](../research/no_station/results/wet.csv)

The scored source counts were 9 at day one and 5 at day seven.
<!-- end gap -->

## Which fallback helps

<!-- start fallback -->
| Training method | Target | Sites | Pairs | MAE | Gain over plain mean | 95% interval for gain |
| --- | --- | --- | --- | --- | --- | --- |
| Geography and terrain | Rain | 20 | 7693 | 1.23 | 0.02 | 0.009 to 0.04 |
| Half terrain adjustment | Rain | 20 | 7693 | 1.24 | 0.01 | 0.005 to 0.02 |
| Forecast analogues | Rain | 20 | 7693 | 1.24 | 0.02 | 0.007 to 0.03 |
| ERA5 | Rain | 20 | 7693 | 1.23 | 0.03 | -0.003 to 0.08 |
| URMA, US | Rain | 12 | 4620 | 0.82 | 0.04 | 0.008 to 0.10 |
| CaPA/RDPA, Canada | Rain | 8 | 3073 | 1.79 | 0.05 | 0.02 to 0.10 |
| Geography and terrain | High | 20 | 7341 | 1.58 [2.84] | 0.11 [0.20] | 0.0006 to 0.24 [0.001 to 0.43] |
| Half terrain adjustment | High | 20 | 7341 | 1.61 [2.90] | 0.08 [0.15] | 0.02 to 0.15 [0.04 to 0.28] |
| Forecast analogues | High | 20 | 7338 | 1.60 [2.88] | 0.09 [0.16] | -0.02 to 0.23 [-0.04 to 0.41] |
| ERA5 | High | 20 | 6953 | 1.91 [3.44] | -0.22 [-0.39] | -0.41 to -0.06 [-0.74 to -0.11] |
| URMA, US | High | 12 | 4368 | 1.57 [2.82] | -0.01 [-0.02] | -0.14 to 0.13 [-0.25 to 0.24] |
| Terrain weights only | High | 20 | 7341 | 1.71 [3.07] | -0.01 [-0.02] | -0.05 to 0.02 [-0.08 to 0.03] |
| Geography and terrain | Low | 20 | 7342 | 1.65 [2.97] | 0.32 [0.58] | 0.009 to 0.66 [0.02 to 1.19] |
| Half terrain adjustment | Low | 20 | 7342 | 1.71 [3.07] | 0.26 [0.47] | 0.09 to 0.44 [0.17 to 0.80] |
| Forecast analogues | Low | 20 | 7339 | 1.63 [2.94] | 0.34 [0.61] | 0.06 to 0.62 [0.11 to 1.11] |
| ERA5 | Low | 20 | 6953 | 2.02 [3.64] | -0.04 [-0.07] | -0.37 to 0.25 [-0.67 to 0.46] |
| URMA, US | Low | 12 | 4368 | 1.28 [2.31] | 0.37 [0.66] | 0.12 to 0.66 [0.21 to 1.19] |
| Terrain weights only | Low | 20 | 7342 | 1.93 [3.47] | 0.04 [0.07] | 0.02 to 0.07 [0.03 to 0.12] |

Transfer performance varied by site. Negative gains are increases in error.

| Target | Geographic fallback | Sites improved | Worst site gain | Best site gain |
| --- | --- | --- | --- | --- |
| High | Half terrain adjustment | 16 / 20 | -0.06 [-0.10] | 0.41 [0.74] |
| Low | Half terrain adjustment | 14 / 20 | -0.46 [-0.82] | 0.99 [1.77] |
| Rain | Geography and terrain | 19 / 20 | -0.0006 | 0.14 |

Head-to-head, on identical sites, dates, leads and model rosters, positive values favour the analysis.

| Analysis | Target | Geographic comparator | Analysis gain | 95% interval |
| --- | --- | --- | --- | --- |
| CaPA/RDPA, Canada | Rain | Geography and terrain | 0.03 | 0.005 to 0.08 |
| URMA, US | Rain | Geography and terrain | 0.02 | -0.001 to 0.05 |
| URMA, US | High | Half terrain adjustment | -0.03 [-0.06] | -0.14 to 0.07 [-0.25 to 0.13] |
| URMA, US | Low | Half terrain adjustment | 0.21 [0.38] | 0.03 to 0.38 [0.06 to 0.69] |
<!-- end fallback -->

Full terrain corrections produced larger average temperature gains than half-strength corrections, with wider intervals. The half-strength result improved both temperature variables across the panel and had less downside from transferring a model bias to an unlike site. It still increased low-temperature error at some stations. Forecast analogues showed promise for lows. ERA5 temperature tuning increased high-temperature error, and US URMA improved lows while its high-temperature interval covered both improvement and degradation. On matched US lows, URMA also beat the half-strength geographic correction. Canadian RDPA rain weights beat geographic weights on the Canadian cases. The US rain interval included zero in that head-to-head test. [Matched fallback comparisons](../research/no_station/results/paired_fallbacks.csv)

**Geographic pooling.** Each target borrows the mean per-model bias and error estimates of three other sites. The distance score combines great-circle distance with height difference, then penalizes crossing coast, mountain or plains classes. At least two donors must contribute each model statistic. A later-closing donor climate day costs one extra day of history. The two variants halve the transferred adjustment or transfer only temperature weights. Precipitation already uses weights alone. The coefficients and donor counts were fixed before scoring. [Donor identities and distances](../research/no_station/results/donors.csv) · [Implementation](../research/no_station/score.py)

**Forecast analogues.** A second donor pool uses similarity of the raw forecasts. It ranks other sites using low, median and high quantiles of lead-one highs, lows and precipitation during the warm-up. No target station observations enter the ranking or the transferred fit. This adapts published forecast-feature interpolation to the existing Consensus, which predicts point values. Terrain-based interpolation of precipitation postprocessing parameters is also supported in the literature. [Clustering-Based Spatial Interpolation of Parametric Postprocessing Models](https://doi.org/10.1175/WAF-D-24-0016.1) · [Area-covering postprocessing using topographical and seasonal conditions](https://arxiv.org/abs/1912.11827)

**Analysis timing and independence.** Canadian RDPA is the final accumulation ending at 06 UTC the following day. US URMA uses its published daytime maximum and nighttime minimum, dated to the local day they describe. These synoptic windows can miss a late maximum or an evening cold front. URMA rain combines six-hour fields with the hourly adjustments needed for midnight local standard time. Inconsistent negative totals or missing components are omitted. ERA5 hourly temperatures and hour-ending precipitation are aggregated to each station's day. Open-Meteo was queried at the station coordinates and elevation, so the ERA5 results apply to that point-extraction service. The replay adds five days of availability delay for ERA5 and one for each regional analysis. Archived revisions are used. Actual as-issued analysis arrival times and earlier ERA5T vintages are unavailable here. [RDPA product and timing](https://eccc-msc.github.io/open-data/msc-data/nwp_rdpa/readme_rdpa_en/) · [NOAA URMA product](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC01581) · [Copernicus ERA5](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels)

The study withholds the target station from our fallback fitting. An operational analysis may already incorporate that station or a neighbouring gauge. These are estimates of performance with the published grid available. The effect of removing an assimilated observation from the grid itself would require rerunning the provider's analysis or independent reference instruments. The geographic and analogue pools do exclude all target station observations.

### Does an analysis favour its parent?

For each target date, compare the raw family member's MAE advantage over the other available models when the reference switches from the station to the analysis. A positive change means the analysis makes that member look better relative to its peers. This paired diagnostic can detect relative agreement. It cannot identify the cause or establish that an assimilated observation came from this station.

<!-- start parent -->
| Analysis | Target | Change in family advantage | 95% interval |
| --- | --- | --- | --- |
| ERA5 | Rain | 0.13 | -0.006 to 0.30 |
| ERA5 | High | -0.006 [-0.01] | -0.15 to 0.13 [-0.28 to 0.23] |
| ERA5 | Low | 0.009 [0.02] | -0.18 to 0.19 [-0.33 to 0.34] |
| CaPA/RDPA, Canada | Rain | -0.02 | -0.08 to 0.03 |
| URMA, US | Rain | -0.03 | -0.08 to 0.002 |
| URMA, US | High | -0.08 [-0.15] | -0.26 to 0.10 [-0.46 to 0.19] |
| URMA, US | Low | -0.07 [-0.13] | -0.22 to 0.07 [-0.39 to 0.12] |
| URMA, actual first guess | High | 0.21 [0.38] | 0.07 to 0.39 [0.12 to 0.70] |
| URMA, actual first guess | Low | 0.38 [0.69] | 0.25 to 0.53 [0.46 to 0.95] |
<!-- end parent -->

The actual URMA first guess gained a measurable advantage when judged against its own analysis for both highs and lows. The intervals for ECMWF IFS against ERA5, GEM against RDPA and NOAA seamless against URMA included zero. This is one reason to retain station verification when selecting a fallback.

ERA5 uses ECMWF's IFS, and RDPA uses Canadian regional model guidance. Their archived forecast family members are ECMWF IFS and GEM seamless. NOAA describes the URMA atmospheric background as regional high-resolution guidance. NOAA GFS seamless is a same-agency comparator whose actual component varies with lead. The additional URMA first-guess row uses NOAA's archived background extrema against the available forecast members on the same dates. These fields directly test dependence on the background. They do not represent an extra multi-day forecast source. URMA precipitation uses separate precipitation analyses. [ERA5 system](https://www.ecmwf.int/en/forecasts/dataset/ecmwf-reanalysis-v5) · [RDPA technical documentation](https://eccc-msc.github.io/open-data/msc-data/nwp_rdpa/readme_rdpa_en/) · [NOAA RTMA and URMA](https://www.emc.ncep.noaa.gov/emc/pages/numerical_forecast_systems/rtma.php)

## Can BC hourly averages replace daily extrema?

Each Kitimat proxy supplies its own maximum and minimum of complete hourly means. The forecasts stay at the Forest Ave point. Each proxy-trained forecast is then verified against **Forest Ave's measured daily extrema**. A same-site control tunes on extrema of Forest Ave's hourly spot readings to isolate the effect of hourly sampling there. The network proxy is the daily median of the station maxima and minima, requiring four complete stations. Each contributing station must have all 24 hours. Differences include coastal exposure, elevation and station separation as well as smoothing within an hour. [BC station inventory and earlier hourly study](../research/NOW_STATIONS.md) · [BC preliminary observations](https://catalogue.data.gov.bc.ca/dataset/air-quality-and-climate-monitoring-unverified-hourly-air-quality-and-meteorological-data)

<!-- start air -->
| Training reference | High MAE | 95% interval for high gain over mean | Low MAE | 95% interval for low gain over mean |
| --- | --- | --- | --- | --- |
| Local Consensus | 1.46 [2.64] | -0.05 to 0.20 [-0.09 to 0.36] | 1.23 [2.21] | 0.003 to 0.20 [0.006 to 0.35] |
| Forest Ave hourly spots | 1.52 [2.73] | -0.07 to 0.11 [-0.13 to 0.20] | 1.25 [2.24] | -0.002 to 0.18 [-0.004 to 0.32] |
| Whitesail | 1.68 [3.02] | -0.22 to -0.05 [-0.40 to -0.09] | 1.28 [2.31] | -0.04 to 0.14 [-0.07 to 0.25] |
| Riverlodge | 1.51 [2.72] | -0.07 to 0.12 [-0.12 to 0.22] | 1.37 [2.47] | -0.17 to 0.07 [-0.30 to 0.13] |
| Industrial Ave | 1.48 [2.66] | -0.06 to 0.19 [-0.12 to 0.33] | 1.30 [2.35] | -0.09 to 0.14 [-0.17 to 0.25] |
| Haul Road | 1.48 [2.66] | -0.05 to 0.17 [-0.09 to 0.30] | 1.34 [2.41] | -0.08 to 0.08 [-0.14 to 0.14] |
| Yacht Club | 2.03 [3.65] | -0.70 to -0.29 [-1.26 to -0.52] | 1.93 [3.47] | -0.79 to -0.39 [-1.41 to -0.71] |
| Haisla Village | 1.77 [3.19] | -0.38 to -0.09 [-0.69 to -0.15] | 1.81 [3.26] | -0.65 to -0.30 [-1.17 to -0.54] |
| Network median | 1.55 [2.79] | -0.08 to 0.07 [-0.15 to 0.12] | 1.39 [2.50] | -0.16 to 0.05 [-0.29 to 0.10] |

At Forest Ave itself, hourly spot readings put the high 0.47 [0.84] below the daily maximum and the low 0.22 [0.40] above the daily minimum on average. The network median's corresponding offsets were 0.53 [0.96] below and 0.79 [1.42] above, in °C [°F].

Certainty is the probability of a high within 2 °C [3.6 °F]. Positive gaps mean overconfidence.

| Training reference | Predicted hit rate | Forest Ave hit rate | 95% interval for predicted minus observed (points) | Brier |
| --- | --- | --- | --- | --- |
| Local Consensus | 73.7% | 74.4% | -4.9 to 3.4 | 0.173 |
| Network median | 76.7% | 70.3% | 1.2 to 11.7 | 0.204 |
| Haisla Village | 74.2% | 63.1% | 4.4 to 18.0 | 0.239 |
<!-- end air -->

The files give the matched comparisons against Forest Ave tuning for each lead, the direction of the observed proxy errors, and the calibration of Certainty by lead and confidence tier. BC temperature records supply no precipitation verification in this experiment. [Proxy results](../research/no_station/results/air.csv) · [Observed proxy bias](../research/no_station/results/proxy_bias.csv) · [Certainty reliability and Brier score](../research/no_station/results/certainty.csv)

### Terrace and MK Bay Marina

<!-- start sites -->
| Place | Proxy target | Plain mean MAE | Proxy-tuned MAE | 95% interval for gain |
| --- | --- | --- | --- | --- |
| MK Bay Marina | High | 1.71 [3.07] | 1.48 [2.66] | 0.09 to 0.37 [0.16 to 0.67] |
| MK Bay Marina | Low | 1.20 [2.15] | 1.06 [1.91] | 0.03 to 0.25 [0.05 to 0.45] |
| Terrace | High | 1.58 [2.85] | 1.39 [2.50] | 0.10 to 0.29 [0.19 to 0.53] |
| Terrace | Low | 1.70 [3.06] | 1.31 [2.36] | 0.19 to 0.59 [0.33 to 1.06] |

Against its own hourly proxy, Terrace predicted 76.2% within tolerance and recorded 77.0%. MK Bay Marina predicted 74.3% and recorded 72.7%. Neither place has an independent daily-extreme hit rate in this replay.
<!-- end sites -->

These last comparisons use the forecast coordinates published for each place. Skeena Middle School and Haisla Village can verify how well we forecast the **extremes of their hourly means**. A resident experiences a point in town or at the marina, and Certainty promises a hit on the **actual daily high**. The Kitimat experiment is the independent check on substituting those targets. Keep local Certainty hidden at both places until daily extrema from an independent instrument verify the advertised tolerance there. [Catalogue locations and station comparison](30-places.md)

## Study design and replay

<!-- start design -->
The panel has **20 stations** (8 Canadian and 12 US). Forecasts start 2026-04-01. The held-out dates run from 2026-07-01 through 2026-08-24 (55 calendar days). The scorer tested 9 configured models at leads 1 to 7. Each station, variable and lead contributed 36 to 55 verified dates. Yoho Park lacked sufficient pre-test history and was excluded. The longer BC replay uses a 2026-02-01 to 2026-10-30 holdout. The intervals use 2,000 bootstrap draws, 7-day blocks and seed 3740. The full study used **2,484.3 weighted Open-Meteo units**, confirmed on 95 responses. [Coverage](../research/no_station/results/coverage.csv) · [Charges](../research/no_station/results/usage.csv)
<!-- end design -->

- The roster covers Pacific coastal stations, mountain valleys, prairie and high-plains stations, and cities in Canada and the US. The Canadian sites have MSC-operated daily climate records. US WBAN sites use quality-screened NOAA daily maxima, minima and precipitation. Nonmatching observation hours and failed quality flags are excluded. Trace precipitation counts as zero measurable accumulation. Station metadata and the daily input rows are included for inspection. [Station roster](../research/no_station/study.py) · [ECCC inventory](https://api.weather.gc.ca/collections/climate-stations) · [GHCN-Daily v3 field and source flags](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt) · [GHCN-Daily DOI](https://doi.org/10.7289/V5D21VHZ)
- Archived Previous Runs specify the age of each forecast hour. A daily maximum can therefore include more than one model initialization. Canadian aggregation uses the project's 06 UTC boundary and US aggregation uses midnight local standard time. The forecast precipitation-hour convention matches the shipped algorithm. Observation arrival timestamps were unavailable, so the local benchmark uses the project's usual daily cutoff. [Forecast archive](https://open-meteo.com/en/docs/previous-runs-api) · [Canadian observing day](https://climate.weather.gc.ca/doc/Technical_Documentation.pdf) · [US ASOS reporting](https://www.weather.gov/asos/InformationReporting.html) · [Algorithm](../ALGORITHM.md)
- Rolling bias and error windows exclude the issue date and later observations. The local benchmark gets its own station's past. Each donor transfer uses only the other stations' history. The minimum is three available forecasts. If any available forecast lacks a usable fitted statistic, that method skips the case. Each comparison uses identical target rows and source rosters. The local blend and raw model mean use the same unweighted wet-model vote for rain chance, so a change in amount weights cannot change that vote.
- Station/date errors are averaged across leads for the pooled result, dates are averaged within station, and stations receive equal weight. Intervals jointly resample contiguous calendar blocks across sites and leads, then resample sites for panel comparisons. Kitimat intervals resample time alone. Individual site and lead rows are descriptive. The sample is concentrated in western and central North America and includes nearby stations exposed to the same systems. Intervals are conditional on this study design and do not establish a national error bound. The many lead and method comparisons are exploratory.
- Reproduce from the repository root with `uv run python docs/research/no_station/score.py panel` and `uv run python docs/research/no_station/score.py air`. The daily inputs are committed and the replay is offline. Run `uv run python docs/research/no_station/tables.py --check` to compare the report tables to the replay. Raw extraction details, source credits and the measured request ledger are in the [research directory](../research/no_station/README.md).

## Decisions for the owner

1. **Temperature.** Approve a shadow comparison of the plain model mean and a halfway adjustment toward the terrain-pooled forecast. Keep the mean for places without comparable donors. Include URMA as a challenger for US lows. Repeat with fixed issue runs in winter and in another region before enabling the correction. The current panel does not establish a service radius.
2. **Precipitation.** Prioritize CaPA/RDPA weights in Canada. In the US, keep both URMA and terrain-pooled weights in the trial against the raw mean. Give independent gauges priority for verification because the regional analyses can ingest station measurements. Retain the same wet-day vote.
3. **Terrace and MK Bay Marina.** Keep the public temperature forecast on the existing fallback and leave local Certainty hidden. An owner-approved independent daily-extrema logger at each forecast point would directly test both temperature error and the promised hit rate.
