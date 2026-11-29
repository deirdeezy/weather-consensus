# 30. Checked places

The named catalogue contains Kitimat, Terrace, Lakelse Lake and MK Bay Marina. Only Kitimat has an openly licensed daily reference with current local temperature and precipitation suitable for the existing scoring method. The other three publish the arithmetic mean of the available deterministic models for each field. Each day carries source counts and null Certainty and tier. The file says “local track record unavailable”.

## Forecast points and observations

| Place | Forecast point | Evidence and decision |
| --- | --- | --- |
| Kitimat | Existing Forest Ave point | Preserve ECCC MSC 1064324, its normal, scoring windows, backtest and files. |
| Terrace | 54.52167 N, 128.6075 W, 81 m | Use the town at Skeena Middle School. Its provincial air station E300350 supports an hourly-mean temperature comparison. The old configured point was the airport at 217 m. Its current station is NAV CANADA. Terrace PCC's last daily inventory record was 21 September 2026. |
| Lakelse Lake | 54.3958 N, 128.5236 W, 76 m | The ECCC lake station 1064497 closed in September 1999. The study found no current open local station suitable for this forecast. No station backtest. |
| MK Bay Marina | 53.9806 N, 128.6520 W | Use the specified marina point and a near-water forecast elevation of 2 m (7 ft). Haisla Village E282711, approximately 0.8 km away, supplies open hourly temperatures for comparison. Neither its hourly means nor those at the Terrace school supply daily extreme thermometers and a precipitation gauge for the full scoring method. |

The public ECCC station inventory was checked for the surrounding area on 29 November 2026. The model-only places do not borrow another station's scoring history. [Regional inventory](https://api.weather.gc.ca/collections/climate-stations/items?bbox=-128.77,53.89,-128.45,54.59&f=json&limit=100) · [ECCC licence](https://eccc-msc.github.io/open-data/licence/readme_en/) · [BC verified data](https://open.canada.ca/data/en/dataset/77eeadf4-0c19-48bf-a47a-fa9eef01f409) · [BC preliminary data](https://catalogue.data.gov.bc.ca/dataset/air-quality-and-climate-monitoring-unverified-hourly-air-quality-and-meteorological-data) · [Station study](../research/NOW_STATIONS.md)

## Reproduction

Run the following from the repository root. The archive script reserves quota before each serial request and reuses completed intervals. Its cache must also contain BC's verified 2024 TEMP_MEAN Parquet and preliminary station CSVs for E300350 and E282711. The verification script uses the existing research pyarrow environment. The archive covers nine configured deterministic models, hourly temperature for fixed leads 1 through 7 and precipitation at leads 1, 3 and 7. Earlier model vintages can contain nulls. The manifest records actual non-null coverage per model. [Open-Meteo Previous Runs](https://open-meteo.com/en/docs/previous-runs-api)

```sh
python docs/research/catalogue/archive.py --cache "$ARCHIVE"
python docs/research/catalogue/verify.py --cache "$ARCHIVE" --output config/catalogue-archive.json
python docs/research/catalogue/cost.py --store "$FROZEN_STORE"
```

## Measured results

The archive contains 324 validated intervals, 108 per place, from 1 January 2024 through 28 November 2026. The provider charged **2050.07 units**. The isolated preview used another **27.0**, nine per place, and all three forecast files passed the published schema. Total Step 2 usage was **2077.07 units**. No production job ran for this validation.

| Place | Day-one high mean absolute error | Day-one low mean absolute error | Matched days |
| --- | ---: | ---: | ---: |
| Kitimat, existing calibrated backtest | 1.004 °C [1.81 °F] | 1.008 °C [1.81 °F] | 285 |
| Terrace, raw model mean | 1.444 °C [2.60 °F] | 1.983 °C [3.57 °F] | 1054 |
| MK Bay Marina, raw model mean | 1.572 °C [2.83 °F] | 1.305 °C [2.35 °F] | 1027 |

The two raw comparisons use complete 24-hour station days and the daily extrema of the hourly means. The station timestamps are hour-ending in fixed PST. The archive uses the same 06 UTC climate day as the publisher. The 2024 provincial observations are quality-assured, and 2025 and 2026 are preliminary. These are retrospective fixed-lead model comparisons. They cannot establish a probability for the live forecast. All seven temperature leads, matched-day counts, model availability and archive digests are in the [archive manifest](../../config/catalogue-archive.json). The existing Kitimat backtest uses a different period and method.

The backend passed all 396 tests. Kitimat's four default files matched fetched main byte for byte. The five full-versus-warm outputs also matched with a simulated late station correction.

## Operations and capacity

All four command-line entry points select from the same configuration. Set `PLACE_CATALOGUE=1` to opt in. The three new points must match the completed archive manifest. A successful full or now-only publish writes the catalogue index after all place files. Hourly refreshes pull only new deterministic runs for plain forecasts. Nightly jobs skip station scoring there. Now-only jobs reuse the saved pulls.

Based on 41, 40 and 46 deterministic pulls on the three complete archived Kitimat days (26 to 28 November), estimate **40 to 46 weighted units per new place per day** (audit correction; the original used two days). The model update schedule is shared. Retries can raise this number. The isolated three-place refresh measured one unit per deterministic pull. Using the prior 395-unit upper estimate for Kitimat, replacing its 189-unit full night with the measured 21.6-unit warm night gives **227.6**. The four-place planning total is **365.6 units/day** at 46 pulls per new place (350.6 at 41). Under the daily free limit, this arithmetic fits 43 Kitimat-like warm places or one plus 238 plain places. At the project's 5,000-unit planning limit those counts are 21, or one plus 116. The 300,000-unit monthly limit in a 31-day month lowers those daily free-tier figures to 42 checked places, or one checked plus 230 plain. Bursts, shared IPs and refusals can bind earlier. [Capacity script](../research/catalogue/cost.py) · [Provider limits](https://open-meteo.com/en/pricing) · [Production costs](../HOSTING.md)

For owner activation after review, provide `PLACE_CATALOGUE=1` to the hourly, now and nightly job bodies, including retry jobs, and `FAST_NIGHTLY=1` to the nightly bodies. Explicit proposed workflow settings are job-level `env.PLACE_CATALOGUE: ${{ vars.PLACE_CATALOGUE }}` in refresh.yml, now.yml and nightly.yml for jobs running those bodies and `env.FAST_NIGHTLY: ${{ vars.FAST_NIGHTLY }}` in nightly.yml for score and retry. Populate the new points with an hourly refresh before the first now-only or nightly publication.

## Audit (Claude Code, 29 November 2026)

- Rebased onto main after step 14 merged (only the step 14 commits differed); no conflicts.
- Stations checked against the live ECCC inventory (bbox 53.85 to 54.65 N, 128.40 to 128.80 W) and the MSC Datamart SWOB feed:
  - Terrace A 1068134 is current, but its SWOB record says `data_pvdr` NAV CANADA, "All rights reserved". Excluded under the owner rule. (`docs/research/NOW_STATIONS.md` still says Terrace scoring "stays on ECCC's climate data for Terrace A"; that plan predates this check.)
  - Terrace PCC 1068131 (2.5 km from the town point) is ECCC climate data, but its last daily record is 21 September 2026: too late for a 60-day live window.
  - Lakelse Lake 1064497 closed in 1999; Terrace A is 8.8 km away and excluded.
  - MK Bay Marina: Haisla Village E282711 is 0.82 km away (OGL-BC, hourly-mean temperature and wind only, no daily extremes or rain gauge). The nearest current ECCC-operated station is Kitimat Forest Ave 1064324, 8.2 km inland. Neither is truth for the current method, so Certainty stays hidden.
- Kitimat: `hourly_diff.py --base 64e1950` reproduced the four hashes; 395 backend tests pass (2 skipped: optional h5py).
- `PLACE_CATALOGUE=1 refresh.py --dry-run` selected all four places, nine deterministic sources at each new place, no counted calls.
- The Terrace forecast point moved from the airport (217 m) to town (81 m). That answers the old open question in `config/places.json`; it is an owner decision, flagged in the merge report.

Weather data by Open-Meteo.com (CC BY 4.0). Contains information licensed under the Open Government Licence – British Columbia. Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. [Open-Meteo licence](https://open-meteo.com/en/licence) · [BC licence](https://www2.gov.bc.ca/gov/content/data/policy-standards/open-data/open-government-licence-bc)
