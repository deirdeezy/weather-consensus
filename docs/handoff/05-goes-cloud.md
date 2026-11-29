# Satellite cloud verification

Keep GOES-18 cloud cover provisional. Good-quality, in-range pixels omit many overcast scenes and some clear scenes. The preliminary archive evaluation uses a prespecified seasonal sample plus a separate replay on the frozen forecast log. The airport comparison uses private observations and reports only aggregates.

## Data and method

The seasonal plan requests 632 UTC scan hours from May 2023 through November 2026. It samples every third hour on the 18th of each month, plus the 4th, 11th and 25th in summer. This gives 72 winter, 80 spring, 384 summer and 96 autumn hours. Hours on the same day may share a weather system. Summer is oversampled and season results are reported separately.

For both configured place coordinates, the extractor reads NOAA's full-disk ABI-L2-CCLF scan, converts latitude and longitude to the file's fixed grid, and unpacks the nearest pixel's TCF. Only a valid fraction with DQF 0 enters scoring. A scan and an airport report are matched on the same nominal UTC hour. Their acquisition times can differ by several minutes. The file key preserves the satellite scan start, end and processing times. The pixel footprint is about 10 km [6.2 mi] at nadir and larger off-nadir. Cloud at one pixel and total sky seen from the ground have different spatial support. [NOAA product description](https://www.ncei.noaa.gov/metadata/geoportal/rest/metadata/item/gov.noaa.ncdc%3AC01573/html), [NOAA navigation](https://www.star.nesdis.noaa.gov/atmospheric-composition-training/satellite_data_goes_imager_projection.php), [NOAA data access and terms](https://registry.opendata.aws/noaa-goes/).

Cloud scores use mean absolute error in percentage points, clear/partly/cloudy agreement, class counts and matched sample size. Airport agreement uses its colocated Terrace pixel only. The cross-site sky comparison measures spatial differences. Kitimat's beta condition additionally requires the station's hourly precipitation and a wet-bulb phase estimate in wet hours. Only a recorded derived condition is scored. Early shadow medians and published beta forecasts have distinct series labels. Results remain separate by lead and meteorological season.

## Airport reference and packing sensitivity

Routine CYXT METAR reports come from the Iowa Environmental Mesonet archive. The comparison uses only reports exactly on the nominal UTC hour. It excludes missing or obscured sky. The highest reported cumulative layer group gives the total-sky category. The estimated amounts are CLR or SKC 0%, FEW 18.75%, SCT 43.75%, BKN 75% and OVC 100%. BKN spans 5 to 7 oktas, which crosses the app’s 70% boundary. The scorer also provides an agreement table excluding BKN as the highest group. Automated CLR may miss cloud above the sensor range. The percentages estimate sky coverage from reported categories. The source rows stay private. [IEM archive](https://mesonet.agron.iastate.edu/request/download.phtml?network=CA_BC_ASOS), [ECCC MANOBS sky reporting standard](https://www.canada.ca/en/environment-climate-change/services/weather-manuals-documentation/manobs-surface-observations.html).

The November 28, 2026 12 UTC full-disk file has a packed upper limit of 65530, with 65535 reserved for fill. Code 65531 decodes to 1.00000309. Among 691,797 DQF-0 pixels, 542,670 carry that one out-of-range code. All 73,399 zero-cloud pixels have DQF 2 in this file. This is one full disk. The seasonal outputs show how often each site had the same boundary case. The primary comparison honors the declared valid range and DQF. The separate sensitivity calculation treats only DQF 0, raw 65531, valid maximum 65530, non-fill and a decoded value between 1.0 and 1.00001 as 100%. The sensitivity requires review before any operational use. [NOAA product user guide](https://www.ospo.noaa.gov/resources/documents/PUG/GS%20Series%20416-R-PUG-L2%20Plus-0349%20Vol%205%20v3.0%20final.pdf).

## Reproduce

Extract the frozen store from a checkout with the data and topic refs. To repeat the seasonal and operational sampling from NOAA, include the saved issue log and freeze its valid-hour cutoff. These commands make zero Open-Meteo requests. The sampler requires h5py. Up to four anonymous NOAA downloads run concurrently. It preserves completed point records on restart.

```sh
mkdir -p data/cache/cloud-inputs
git archive 9621709 kitimat | tar -x -C data/cache/cloud-inputs
store=data/cache/cloud-inputs
log="$store/kitimat/now_log.jsonl"
base=backend/research
uv run --with h5py python "$base/goes_cloud.py" plan --end 2026-11-28 --log "$log" --last-valid 2026-11-29T01:00:00Z
uv run --with h5py python "$base/goes_cloud.py" fetch --workers 4 --end 2026-11-28 --log "$log" --last-valid 2026-11-29T01:00:00Z
uv run --with h5py python "$base/goes_cloud.py" audit --audit-hour 2026-11-28T12:00:00Z
uv run python "$base/airport_cloud.py" --start 2023-05-17 --stop 2026-11-29
uv run python "$base/score_goes_cloud.py" --cache data/cache/goes --store "$store" --iem data/cache/private-airport --planned-only
uv run python "$base/score_goes_cloud.py" --cache data/cache/goes --store "$store" --iem data/cache/private-airport --planned-only --rounded-full
uv run python "$base/score_goes_cloud.py" --cache data/cache/goes --store "$store"
uv run python "$base/score_goes_cloud.py" --cache data/cache/goes --store "$store" --rounded-full
uv run --with h5py pytest -q tests/test_goes_cloud.py
```

## Default-output proof

The unchanged production path was executed against the review base using the same frozen publish inputs and seeded scores/backtest fixture. All four outputs matched byte for byte, including both backtest representations. To repeat the comparison with the committed shared verifier:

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

Keep the beta label. Reconsider after good-quality summer and winter hours cover clear, partly cloudy and overcast skies, with a matched airport benchmark and adequate samples by class. No threshold for promotion has been set. NOAA extraction, airport comparison and frozen forecast replay used 0 Open-Meteo weighted calls. Weather data by Open-Meteo.com (CC BY 4.0). Satellite source: NOAA GOES-18.
