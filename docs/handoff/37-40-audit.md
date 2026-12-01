# Audit: forecasts without a daily station (steps 37 to 40)

Read-only review of `chatgpt/37-40-no-station` at `22b0a04` ([report](37-40-no-station.md)) and `chatgpt/handoff` at `e2ce38e` (`STATUS.md`). Nothing on main, the data branch, workflows or live jobs was changed. No Open-Meteo calls were made. All checks are offline and reproducible with one script: [audit_checks.py](../research/no_station/audit/audit_checks.py).

## Verdicts

| Item | Verdict | One line |
| --- | --- | --- |
| 1. Reproduce | **Confirmed** | Replay is byte-identical, every table matches, 393 tests pass. |
| 2. Leakage | **Corrected** | No date leakage in the code. But 8 of the 20 stations and all 55 holdout dates were already scored in the step 29 pilot that shaped this design, and "fixed before scoring" cannot be verified. The main conclusions still hold on the 12 unseen stations. |
| 3. Independence | **Can't verify** | Neither NOAA nor ECCC publishes which stations went into each analysis. No subset of stations can be shown to be outside the analyses. Treat every analysis-trained result as an upper bound. |
| 4. Winter | **Run: primary NOT SHOWN (fail for adoption)** | Half terrain gained on winter highs (+0.16 °C, interval +0.05 to +0.28) but not lows (+0.01, interval −0.08 to +0.09). 18 stations, 2,886.3 units charged. See `docs/research/no_station/winter/REPORT.md`. |
| 5. Intervals | **Confirmed, with caveats** | Coverage 93 to 95% in simulation. Site resampling sets the width, not the block length. Clustered sites and many comparisons make the intervals somewhat optimistic. |
| 6. Licence | **Corrected** | The Data and credits page does not say the data are changed. Wording to add is below. |

## Errors and omissions in the ChatGPT report

1. **The holdout was not fresh for 8 stations.** The step 29 transfer pilot ([PLACES_LOCATION.md](../research/PLACES_LOCATION.md)) scored Kitimat Forest Ave, Banff, Winnipeg, Seattle Tacoma, Boeing Field, Olympia, Denver and Fargo from 1 July to 31 October 2026. That covers every date in this holdout (1 July to 24 August). Its findings (single-donor transfer hurt lows, weights travel better than bias) are what pooling, half strength and the weights-only variant respond to. The report does not mention the overlap.
2. **"The coefficients and donor counts were fixed before scoring" cannot be checked.** The study is one squashed commit (`22b0a04`, 14:54). The only earlier record is a tracker note at 14:37 saying scoring was already "in progress". No plan with the constants (0.3 km per metre of height, 180 km class penalty, 3 donors, 2-donor minimum, half strength) predates the results.
3. **The half-strength pick was made on the holdout.** Six fallbacks were scored on the same dates and the decision picks one. The report calls the comparisons "exploratory" but the Decision section reads as confirmatory.
4. **"Improved both temperature variables across the panel" hides a split.** The panel result is real, but it comes from Canada. For US highs the half-strength gain is 0.02 °C [0.04 °F], interval −0.02 to 0.08 [−0.04 to 0.14]. See the table in item 2.
5. **Analysis results are ranked as if independent.** The report says the analyses "can ingest station measurements", then recommends URMA over half strength for US lows and RDPA for Canadian rain on those same numbers. Both are scored against stations that are probably inside the analysis (item 3).
6. **The "URMA, actual first guess" row is not shown to be pre-assimilation.** The study README calls these rows "the actual pre-assimilation extrema". The NOAA pages cited do not say how the max/min background is built. Against the station, this background's highs are off by 0.33 to 1.01 °C [0.59 to 1.82 °F] on average. That is about as close as the analysis itself (0.36 to 1.17 °C) and far closer than the day-one model mean (1.19 °C [2.14 °F]). So the background probably already carries observation information. Treat the row as unverified.
7. **The day 5 sample is a different set of dates.** Day 5 has 36 to 38 dates per station against 55 for the other leads. UK Met Office day 5 forecasts are missing for 53 warm-up days through 14 June. So its 60-day error window lacks 20 valid days until mid July, and the method skips those cases. The report gives the 36 to 55 range but not the reason. "Intervals included zero from day five onward" partly reflects this change of dates, not only lead.
8. **Kitimat's "terrain-matched" donors are far away.** They are Smithers (127 km [79 mi], 420 m [1,378 ft] higher, inland across the Coast Mountains), Bellingham (720 km [447 mi]) and Seattle Boeing Field (848 km [527 mi]). Kitimat is the closest analogue to our own no-station places, and this result does not show that a nearby donor helps there.

The STATUS.md summary (0.16 °C, 0.61 °C, 0.05 mm; tables reproduced) is accurate.

## 1. Reproduce: confirmed

- Ran `score.py panel`, `score.py air`, `audit.py` and `tables.py --check` in a clean detached checkout of `22b0a04`. Panel replay took 27 s.
- All 13 result CSVs are **byte-identical** to the committed ones. `tables.py --check`: "All handoff tables match the results." `audit.py`: 420 parity and cutoff checks, max difference 7.1e-15 against production `consensus.py`.
- `tables.py` only checks the marked blocks. I checked the prose numbers outside them by hand (Decision paragraph, fallback discussion, parent discussion). All match the CSVs.
- Request ledger: 95 responses, **2,484.3 units**, matching the report. Every charge follows (fields × models / 10) × (days / 14). For example, 3 models × 14 fields × 147 days = 44.1.
- Full test suite on the branch: **393 passed, 4 skipped** (`uv run pytest -q`, 90 s).

## 2. Leakage: corrected

**What is clean (confirmed by test).**
- I perturbed every station observation on or after a cutoff date by +17. I also perturbed each analysis on or after the cutoff minus its stated delay (5 days for ERA5, 1 for RDPA and URMA). Then I reran every method at every station, lead and variable. This was done for cutoffs 8 July, 29 July and 15 August.
- Every prediction issued on or before the cutoff was unchanged: about 240,500 checked values, worst change 9e-10 (rounding). The test has power: predictions issued the next day changed in 79 to 100% of series. Donor pooling, the later-closing-donor shift, analogue ranking and analysis delays all respect the issue time. [leakage.csv](../research/no_station/audit/leakage.csv)
- Analogue ranking uses forecasts only, through 20 June. No observations are used.
- Half strength is a fixed (mean + pooled) / 2. Nothing is fitted.

**What is not clean.** See errors 1 to 3 above. This is design leakage, not date leakage.

**Does the result survive?** Yes. Rerunning the same interval method on the 12 stations not in the step 29 pilot (gain over plain mean, all leads):

| Stations | Method | High °C [°F] | Low °C [°F] | Rain mm |
| --- | --- | --- | --- | --- |
| 12 unseen | Local | 0.20 [0.35], 0.01 to 0.44 | 0.72 [1.29], 0.36 to 1.17 | 0.034, 0.018 to 0.055 |
| 12 unseen | Half terrain | 0.09 [0.17], 0.01 to 0.19 | 0.37 [0.66], 0.16 to 0.58 | 0.008, 0.004 to 0.012 |
| 12 unseen | Geography and terrain | 0.13 [0.23], −0.02 to 0.31 | 0.51 [0.91], 0.10 to 0.94 | 0.016, 0.009 to 0.024 |
| 8 pilot | Half terrain | 0.07 [0.12], 0.002 to 0.16 | 0.11 [0.20], −0.15 to 0.38 | 0.014, 0.001 to 0.038 |
| Canada (8) | Half terrain | 0.17 [0.31], 0.07 to 0.30 | 0.42 [0.75], 0.08 to 0.75 | 0.009, 0.004 to 0.015 |
| US (12) | Half terrain | 0.02 [0.04], −0.02 to 0.08 | 0.16 [0.29], 0.003 to 0.33 | 0.011, 0.003 to 0.026 |

Intervals are 95%. The previously seen stations are the *weaker* half, so the overlap did not inflate the headline. [subsets.csv](../research/no_station/audit/subsets.csv)

## 3. Independence: can't verify per station

**What the providers publish.**
- **URMA:** NOAA says it uses "conventional and satellite-derived observations". It does not name the networks, publish use or reject lists, or say how the max/min analyses are built. Precipitation comes from NCEP Stage IV, which is built from River Forecast Center estimates. The AWS bucket holds no observation files. ([EMC RTMA/URMA](https://www.emc.ncep.noaa.gov/emc/pages/numerical_forecast_systems/rtma.php), [NCEI record](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC01581), [AWS registry](https://registry.opendata.aws/noaa-rtma/))
- **CaPA/RDPA:** ECCC says it uses gauges, radar, satellite and model guidance. The changelog names synoptic gauges, CoCoRaHS, several provincial networks and US METAR (as 0 mm pseudo-observations). It does not say whether ECCC climate stations are used, does not publish a per-analysis station list, and does not describe a withheld verification set. ([RDPA readme](https://eccc-msc.github.io/open-data/msc-data/nwp_rdpa/readme_rdpa_en/), [changelog](https://eccc-msc.github.io/open-data/msc-data/nwp_rdpa/changelog_rdpa_en/))

**What the data suggest.** [independence.csv](../research/no_station/audit/independence.csv)
- All 12 US stations are first-order ASOS airport sites (USW WBAN). These are the core surface network an analysis like URMA is built on, so assume all 12 are assimilated.
- RDPA rain sits far closer to the Canadian gauges than ERA5 does. Mean daily difference is 0.19 to 0.91 mm for RDPA against 1.30 to 2.50 mm for ERA5. At Smithers Airport Auto, RDPA is within 0.2 mm on 79% of days. This fits gauge assimilation but does not prove it: radar alone could do it in summer.
- URMA's temperature windows (daytime max, overnight min) differ from the station's calendar day, so closeness cannot separate assimilation from timing.

**Plain answer.** It can't be determined which stations are independent. No station in the panel can be cleared. These results stand regardless, because they never train on an analysis:
- local against plain mean
- geography and terrain, half terrain, weights only, analogues
- the wet-day vote and all BC hourly-proxy results

These results must be treated as **upper bounds** (possibly circular):
- URMA for highs, lows and rain
- RDPA for rain
- both head-to-head analysis rows
- the URMA rows of the parent diagnostic

ERA5 was not in scope. It is a model reanalysis and its rain is not a gauge analysis, but I did not check how it uses screen-level temperatures.

To get a clean answer, verify against gauges that are known to be outside the analysis. Candidates are research or agency networks that do not report in real time; confirm each with NOAA/ECCC before use. Or ask NCEP and ECCC for the station lists used on the study dates.

## 4. Winter 2025-26: feasible, cost estimate only (not run)

**Update:** the winter replay has since been pre-registered and run. Results are in `docs/research/no_station/winter/REPORT.md`. The cost notes below are the estimate made before it ran.

**Archive availability.**
- Open-Meteo Previous Runs: "most models are archived from January 2024" ([docs](https://open-meteo.com/en/docs/previous-runs-api)). The step 31 to 32 backfill already pulled all nine models from January 2024 at three places, and the committed Kitimat inputs already run from 1 November 2025.
- RDPA 24 h final is on GeoMet from 2012-10-03 to today ([GeoMet RDPA](https://eccc-msc.github.io/open-data/msc-data/nwp_rdpa/readme_rdpa-geomet_en/)).
- URMA is on AWS back to 2014 (NCEI) or 2019 (AWS page). The two sources conflict, but both cover this winter.

**Same rules as summer.** 91-day warm-up from 1 September 2025, test 1 December 2025 to 28 February 2026 (90 days), pad 1 March. That is 182 days, a 13.0 day factor.

| Pull | Requests | Weighted units |
| --- | --- | --- |
| 20 stations other than Kitimat, 9 models × 14 fields, 3 models per request | 60 | 3,276.0 |
| Kitimat, 1 Sep to 31 Oct 2025 only (Nov to Feb is already committed) | 3 | 54.9 |
| ERA5, 2 fields, 21 stations | 21 | 54.6 |
| **Total** | **84** | **about 3,386** |

- Dropping Yoho (excluded from summer scoring) saves 166.4, giving about 3,219.
- Largest single request is 54.6 units. `fetch.py` is serial (1 in flight), well inside 600 a minute and 5,000 an hour.
- `fetch.py` has a built-in 2,550 rolling-day guard, so run it over two days. Day 1 is Canada, Kitimat and ERA5 (about 1,420). Day 2 is the US (about 1,966). Both stay under 5,000 even with production's 350.6 a day if it shares the address.
- Nothing is re-downloaded: the winter dates do not overlap the summer pulls (April to August 2026), and Kitimat's November to February inputs are reused.
- Free extra pulls: ECCC and NOAA daily records, about 1,640 RDPA point requests, and URMA byte-range reads.

**Cheaper variant.** Start 1 November (30-day warm-up): 121 days, about **2,214 units** in one day. December weights would then rest on 20 to 30 days instead of 60. That breaks "same rules", so use it only if quota is tight.

**Winter cautions.**
- Automatic gauges (ECCC auto stations, ASOS heated buckets) undercatch snow. Winter rain scores will be weaker evidence than temperature.
- With radar weak in snow, RDPA leans more on gauges, so the circularity in item 3 gets worse.
- Check the winter daily records for each station (free) before spending Open-Meteo units.
- Commit the constants and the primary comparison (half terrain against plain mean, temperature, 12 unseen stations) **before** the fetch, to fix error 2.

## 5. Intervals: confirmed, with caveats

- **Method.** Equal-weight stations. Errors are averaged across leads within each station and date. Then 7-day circular blocks of dates are resampled jointly across all sites, followed by resampling 20 sites with replacement. 2,000 draws, percentile interval. This is a sound two-way design for correlated days and sites.
- **Sensitivity.** [interval_sensitivity.csv](../research/no_station/audit/interval_sensitivity.csv)
  - Block length 1, 3, 7, 14 or 21 days moves the full interval ends by 0.03 °C [0.05 °F] or less.
  - Site resampling is what sets the width. Time-only intervals are 2 to 5 times narrower.
  - A plain t interval on the 20 per-site mean gains gives nearly the same answer. Example: local highs 0.03 to 0.29 against 0.04 to 0.31.
- **Coverage.** I simulated null panels with the observed day-to-day autocorrelation (0.16 to 0.40), cross-site correlation (0.03 to 0.09) and site spread. Nominal 95% intervals covered the truth 93.0 to 95.0% of the time. [coverage_sim.csv](../research/no_station/audit/coverage_sim.csv)
- **Caveats.**
  - The simulation treats sites as independent draws, but six stations are within about 250 km [155 mi] of Puget Sound and three are in the Canadian Rockies. The effective number of sites is below 20, so the real coverage is somewhat lower, worse for the 8-site Canada and 12-site US subsets.
  - About 30 lead × method × variable comparisons are reported without adjustment. Expect one or two nominal false positives.
  - The intervals describe these sites in this summer only, as the report says.

## 6. Licence: corrected

- Open-Meteo's licence page: "You must give appropriate credit, provide a link to the licence, and indicate if changes were made" ([licence](https://open-meteo.com/en/licence)).
- **Data and credits page** (menu, Licences and credits; `CreditsScreen` in `ios/WeatherConsensus/Screens/AboutScreen.swift` on main):
  - "Delivered by" says "Open-Meteo, under CC BY 4.0", with links.
  - "Licence statements" shows the published JSON credit "Weather data by Open-Meteo.com" (`OPEN_METEO` in `backend/wxc/publish.py`).
  - **Neither says the data are blended or corrected.**
- The separate Acknowledgements screen (`AcknowledgementText.openMeteo`) does say "each source is corrected and weighted", but that is not the Data and credits page and not in the JSON.
- Places without a station still change the data (they average the models), so the notice applies everywhere.

**Wording to add** (not changed here):
- Data and credits, "Delivered by" row, after "Open-Meteo, under CC BY 4.0": *"Changes made: we combine the forecasts into one. Where a station's record allows, each forecast is first corrected for its local habit and weighted by its track record."*
- Published JSON `OPEN_METEO.text`: *"Weather data by Open-Meteo.com. Changed: forecasts are blended, and corrected and weighted where station records allow."*

Also worth checking: Open-Meteo's licence page lists UK Met Office data under CC BY-SA 4.0 (share-alike), and `ukmo_seamless` is in our pool. I did not assess what share-alike requires of a blend.

## Recommended next step for no-station places

1. **Keep what ships now.** Places without a station show the plain model mean with Certainty hidden. Nothing in this study justifies a public change yet.
2. **Pre-register, then run winter.** Commit the constants and one primary comparison (half terrain against plain mean, highs and lows, scored on the 12 unseen stations) before fetching. Then spend about 3,390 units over two days on the winter replay. Owner approval is needed for the quota use.
3. **Shadow the half-strength correction near home.** In the nightly job, log a half-terrain forecast for Lakelse Lake using our own nearby stations as donors (Kitimat Forest Ave, Terrace, Smithers). Score it leave-one-out where a station exists. Public stays on the mean.
4. **Park URMA and RDPA** as challengers only, until they are verified against gauges known to be outside the analysis.
5. **Add the change notice** in item 6 at the next app and publisher update.

## How to rerun this audit

From the repository root on this branch:

```sh
uv run python docs/research/no_station/score.py panel
uv run python docs/research/no_station/score.py air
uv run python docs/research/no_station/audit.py
uv run python docs/research/no_station/tables.py --check
uv run python docs/research/no_station/audit/audit_checks.py leak subsets intervals sim indep
uv run pytest -q
```

The audit script is offline. It writes the CSVs in `docs/research/no_station/audit/`, and its numbers come from those files. External facts were read on 29 November 2026 from the pages linked above.
