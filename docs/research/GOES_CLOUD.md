# Satellite cloud verification

> **Review (29 Nov 2026, merge audit).** Written by ChatGPT on `chatgpt/05-goes-cloud` (`bc0241d`), research only: no production code changed.
> - Rerun: rescored the committed NOAA point bundle against the frozen store with a freshly downloaded copy of the airport reports. All four seasons under both rules match the tables below, and so does the reference fingerprint (`400bfacf...`). 0 Open-Meteo calls.
> - Licence: the airport reports are NAV CANADA observations (CYXT, through the Iowa Environmental Mesonet). Under the owner rule they are internal validation only: `airport_cloud.py` saves them to the git-ignored `data/cache/private-airport`, and this repo holds only aggregates (as in `HOURLY_AND_CONDITIONS.md`). The point bundle is NOAA only.
> - Read with care: the strict samples are tiny (2, 12, 44 and 8 pairs) and biased (the quality filter kept 2 of 71 clear summer hours), so 65.9% describes those hours, not the satellite. The sensitivity rule treats an out-of-range code as overcast; that is a question for NOAA, not a settled fix. The frozen-log "8 of 8" covers 2 distinct hours: no evidence either way.

Keep GOES-18 cloud cover provisional. Good-quality, in-range pixels omit many overcast scenes and some clear scenes. **Summer agreement with Terrace airport was 65.9% on 44 strict pairs. Always predicting cloudy scored 79.5% on those same hours.** The filter retained only 2 of 71 clear summer hours. Treating the packed upper-bound code as overcast raised agreement to 92.0%, while the same-hour cloudy baseline reached 94.2%. The airport comparison uses private observations and reports only aggregates.

## Measured seasonal coverage

The public point series contains **640 scans** at both sites. **620** are from the 632 scheduled seasonal hours. The other 20 cover valid hours from the frozen forecast log through 2026-11-29 01:00 UTC. For the 12 missing seasonal hours, the NOAA archive returned an empty listing. All other seasonal downloads decoded. The seasonal comparison uses only the prespecified schedule. Quality counts below are hours per site. The over-range column counts the specific one-code boundary in DQF-0 pixels.

| Season | Planned | Scans | Kitimat strict | Kitimat over-range | Terrace strict | Terrace over-range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DJF | 72 | 65 | 6 | 32 | 2 | 36 |
| MAM | 80 | 78 | 13 | 47 | 12 | 47 |
| JJA | 384 | 381 | 62 | 207 | 44 | 234 |
| SON | 96 | 96 | 3 | 69 | 9 | 64 |

## Agreement with Terrace airport

Agreement is the percentage of hours with the same clear, partly cloudy or cloudy classification. Each baseline predicts cloudy on every eligible hour, using the same hours as GOES.

| Season | Strict pairs | Strict agreement | Strict baseline | Sensitivity pairs | Sensitivity agreement | Sensitivity baseline |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DJF | 2 | 0.0% | 0.0% | 38 | 86.8% | 86.8% |
| MAM | 12 | 25.0% | 50.0% | 58 | 79.3% | 84.5% |
| JJA | 44 | 65.9% | 79.5% | 274 | 92.0% | 94.2% |
| SON | 8 | 87.5% | 87.5% | 67 | 97.0% | 97.0% |

Summer reference coverage by reported sky class gives the selection effect directly. The counts compare all matched-hour airport reports to those with an eligible Terrace pixel.

| Summer airport class | Reported hours | Strict retained | Sensitivity retained |
| --- | ---: | ---: | ---: |
| clear | 71 | 2 | 3 |
| partly | 28 | 7 | 13 |
| cloudy | 277 | 35 | 258 |

With BKN excluded as the highest airport group, summer agreement was 6/13 strict and 122/136 in the sensitivity. Each seasonal result is conditional on hours passing the indicated satellite rule.

## Frozen Kitimat forecast log

Data revision `9621709` supplied 1,080 eligible source or blend forecasts across 23 distinct valid hours. Terrace has no saved forecast log at this revision. For each UTC issue hour, the earliest saved strip supplies its 1 through 6 hour forecasts. Several issues target the same observation. The cloud miss below is mean absolute percentage-point error. Each source is scored wherever its value and the satellite target both exist. The beta series begins after the earlier shadow median.

| Source | Strict forecasts / hours | Strict cloud miss | Sensitivity forecasts / hours | Sensitivity cloud miss |
| --- | ---: | ---: | ---: | ---: |
| cma_grapes_global | 9 / 2 | 15.223 | 94 / 17 | 18.181 |
| ecmwf_aifs025_single | 9 / 2 | 3.444 | 94 / 17 | 0.372 |
| ecmwf_ifs | 9 / 2 | 3.333 | 94 / 17 | 2.479 |
| gem_seamless | 9 / 2 | 3.999 | 94 / 17 | 3.745 |
| gfs_seamless | 9 / 2 | 3.999 | 94 / 17 | 0.383 |
| icon_seamless | 9 / 2 | 6.666 | 94 / 17 | 1.064 |
| jma_seamless | 9 / 2 | 15.001 | 94 / 17 | 16.415 |
| logged_median_v0 | 1 / 1 | 1.999 | 4 / 4 | 0.5 |
| logged_published_beta_v1 | 8 / 2 | 3.749 | 90 / 17 | 0.378 |
| meteofrance_seamless | 9 / 2 | 3.999 | 94 / 17 | 0.425 |
| ukmo_seamless | 9 / 2 | 3.999 | 94 / 17 | 0.383 |

The published beta condition matched on **8 of 8 forecast pairs across 2 distinct valid hours** under the strict rule, and **76 of 80 forecast pairs across 15 distinct valid hours** in the sensitivity. Wet conditions use the station’s precipitation and estimated phase alongside the satellite quality gate. The short forecast record and uneven sky coverage leave seasonal condition accuracy unverified. In a separate three-model replay, the strict summer median sky class was correct on 10 of 21 Kitimat hours and 3 of 11 Terrace hours. Always predicting cloudy scored 13 of 21 and 11 of 11, respectively. [Fixed-vintage seasonal model checks](GOES_CLOUD_MODELS.md).

Reference fingerprint for the seasonal UTC hours, including normalized sky category and BKN ambiguity flag, is `400bfacfec09796af8c2189c1181740c78d487d6a3b5c08d44dbc8767d5175e5`. The committed point bundle contains NOAA data only.

## Data and method

The seasonal plan requests 632 UTC scan hours from May 2023 through November 2026. It samples every third hour on the 18th of each month, plus the 4th, 11th and 25th in summer. This gives 72 winter, 80 spring, 384 summer and 96 autumn hours. Hours on the same day may share a weather system. Summer is oversampled and season results are reported separately.

For both configured place coordinates, the extractor reads NOAA's full-disk ABI-L2-CCLF scan, converts latitude and longitude to the file's fixed grid, and unpacks the nearest pixel's TCF. Only a valid fraction with DQF 0 enters scoring. A scan and an airport report are matched on the same nominal UTC hour. Their acquisition times can differ by several minutes. The file key preserves the satellite scan start, end and processing times. The pixel footprint is about 10 km [6.2 mi] at nadir and larger off-nadir. Cloud at one pixel and total sky seen from the ground have different spatial support. [NOAA product description](https://www.ncei.noaa.gov/metadata/geoportal/rest/metadata/item/gov.noaa.ncdc%3AC01573/html), [NOAA navigation](https://www.star.nesdis.noaa.gov/atmospheric-composition-training/satellite_data_goes_imager_projection.php), [NOAA data access and terms](https://registry.opendata.aws/noaa-goes/).

Cloud scores use mean absolute error in percentage points, clear/partly/cloudy agreement, class counts and matched sample size. Airport agreement uses its colocated Terrace pixel only. The cross-site sky comparison measures spatial differences. Kitimat's beta condition additionally requires the station's hourly precipitation and a wet-bulb phase estimate in wet hours. Only a recorded derived condition is scored. Early shadow medians and published beta forecasts have distinct series labels. Results remain separate by lead and meteorological season.

## Airport reference and packing sensitivity

Routine CYXT METAR reports come from the Iowa Environmental Mesonet archive. The comparison uses only reports exactly on the nominal UTC hour. It excludes missing or obscured sky. The highest reported cumulative layer group gives the total-sky category. The estimated amounts are CLR or SKC 0%, FEW 18.75%, SCT 43.75%, BKN 75% and OVC 100%. BKN spans 5 to 7 oktas, which crosses the app’s 70% boundary. The scorer also provides an agreement table excluding BKN as the highest group. Automated CLR may miss cloud above the sensor range. The percentages estimate sky coverage from reported categories. The source rows stay private. [IEM archive](https://mesonet.agron.iastate.edu/request/download.phtml?network=CA_BC_ASOS), [ECCC MANOBS sky reporting standard](https://www.canada.ca/en/environment-climate-change/services/weather-manuals-documentation/manobs-surface-observations.html).

The November 28, 2026 12 UTC full-disk file has a packed upper limit of 65530, with 65535 reserved for fill. Code 65531 decodes to 1.00000309. Among 691,797 DQF-0 pixels, 542,670 carry that one out-of-range code. All 73,399 zero-cloud pixels have DQF 2 in this file. This is one full disk. The seasonal outputs show how often each site had the same boundary case. The primary comparison honors the declared valid range and DQF. The separate sensitivity calculation treats only DQF 0, raw 65531, valid maximum 65530, non-fill and a decoded value between 1.0 and 1.00001 as 100%. The sensitivity requires review before any operational use. [NOAA product user guide](https://www.ospo.noaa.gov/resources/documents/PUG/GS%20Series%20416-R-PUG-L2%20Plus-0349%20Vol%205%20v3.0%20final.pdf).

## Reproduce

Extract the frozen store from a checkout with the data and topic refs. The published tables use the committed NOAA-only bundle `docs/research/goes_cloud/goes-cloud-points.jsonl.gz`. To score it directly, skip the sampler’s plan, fetch, pack and audit commands. To repeat the seasonal and operational sampling from NOAA, include the saved issue log and freeze its valid-hour cutoff. These commands make zero Open-Meteo requests. The sampler requires h5py. Up to four anonymous NOAA downloads run concurrently. It preserves completed point records on restart.

```sh
mkdir -p data/cache/cloud-inputs
git archive 9621709 kitimat | tar -x -C data/cache/cloud-inputs
store=data/cache/cloud-inputs
log="$store/kitimat/now_log.jsonl"
base=docs/research/goes_cloud
uv run --with h5py python "$base/goes_cloud.py" plan --end 2026-11-28 --log "$log" --last-valid 2026-11-29T01:00:00Z
uv run --with h5py python "$base/goes_cloud.py" fetch --workers 4 --end 2026-11-28 --log "$log" --last-valid 2026-11-29T01:00:00Z
uv run --with h5py python "$base/goes_cloud.py" pack --end 2026-11-28 --log "$log" --last-valid 2026-11-29T01:00:00Z --output data/cache/refetched-cloud-points.jsonl.gz
uv run --with h5py python "$base/goes_cloud.py" audit --audit-hour 2026-11-28T12:00:00Z
points=docs/research/goes_cloud/goes-cloud-points.jsonl.gz
uv run python "$base/airport_cloud.py" --start 2023-05-17 --stop 2026-11-29
uv run python "$base/score_goes_cloud.py" --cache "$points" --store "$store" --iem data/cache/private-airport --planned-only
uv run python "$base/score_goes_cloud.py" --cache "$points" --store "$store" --iem data/cache/private-airport --planned-only --rounded-full
uv run python "$base/score_goes_cloud.py" --cache "$points" --store "$store"
uv run python "$base/score_goes_cloud.py" --cache "$points" --store "$store" --rounded-full
uv run --with h5py pytest -q tests/test_goes_cloud.py
```

## Checks

The backend suite passed all **296 tests** with h5py and the restored nine-model historical pilot cache, including the two cases that skip in a cache-free checkout. The NOAA-only bundle has 640 unique UTC hours and SHA-256 `93eae7ac637673b7fb68ccb9e14e000528b0e88317942773b4890af8d78067d8`. Run `uv run --with h5py pytest -q` with the real pilot fixtures present to repeat the full suite.

## Default-output proof

We ran the production path from the review base and this branch with the same frozen publish inputs and seeded scores/backtest fixture. All four outputs matched byte for byte, including both backtest representations. The committed shared verifier reproduces the comparison.

```sh
mkdir -p data/cache
git show c1ca101:backend/scripts/hourly_diff.py > data/cache/compat.py
uv run python data/cache/compat.py --store data/cache/cloud-inputs
```

| File | Bytes | SHA-256, both sides |
| --- | ---: | --- |
| Published place JSON | 22,584 | 34b12995b3aa1163e123492bbba4ce953cf90ab766002a58a53bd773aa255322 |
| Published backtest | 13,045 | f9e8a90b62bbea8b4003d20a5d3fd6b2b26a53f5efb014c515b9464cc1e8131d |
| Generated scores | 19,332 | b833f8f772d6c87cdf4f0f1b28c07030cf347c2891b097573be5999a606919eb |
| Generated backtest | 24,125 | e56236849d2d959abbcb3482a0cf987733f4a56e24d0e745f742eb054d5cc86e |

## Decisions for the owner

Keep the beta label and retain the existing forecast weights. Seek NOAA clarification on the cloud fraction boundary and clear-sky quality flags before using this product to verify conditions. Reconsider when a reference covers clear and partly cloudy skies often enough to test against the airport benchmark. NOAA extraction, airport comparison and frozen forecast replay used 0 Open-Meteo weighted calls. The separate model experiment used 108 confirmed weighted units. Counting the interrupted attempts and probes gives a conservative task total of 114. Weather data by Open-Meteo.com (CC BY 4.0). Satellite data are from NOAA GOES-18.
