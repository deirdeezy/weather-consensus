# Satellite cloud verification

Keep GOES-18 cloud cover provisional. The frozen data revision `9621709` contains 1,080 eligible Kitimat cloud forecast rows across 23 distinct valid hours. Terrace has zero forecast rows. The initial offline run had zero paired satellite and airport hours, so it supplies no independent seasonal accuracy estimate.

## Data and method

The seasonal plan covers 632 UTC scan hours from May 2023 through November 2026. It samples every third hour on the 18th of each month, plus the 4th, 11th and 25th in summer. This gives 72 winter, 80 spring, 384 summer and 96 autumn hours. This is a sampling schedule. Achieved coverage and the number of good-quality pixels must be reported separately.

For both configured place coordinates, the extractor reads NOAA's full-disk ABI-L2-CCLF scan, converts latitude and longitude to the file's fixed grid, and unpacks the nearest pixel's TCF. Only a valid fraction with DQF 0 enters scoring. A scan has a nominal UTC hour. The file key preserves the scan start, end and processing times. The pixel footprint is about 10 km [6.2 mi] at nadir and larger off-nadir. Cloud at one pixel and total sky seen from the ground have different spatial support. [NOAA product description](https://www.ncei.noaa.gov/metadata/geoportal/rest/metadata/item/gov.noaa.ncdc%3AC01573/html), [NOAA navigation](https://www.star.nesdis.noaa.gov/atmospheric-composition-training/satellite_data_goes_imager_projection.php), [NOAA data access and terms](https://registry.opendata.aws/noaa-goes/).

Cloud scores use mean absolute error in percentage points, clear/partly/cloudy agreement, class counts and matched sample size. Airport agreement uses its colocated Terrace pixel only. The cross-site sky comparison measures spatial differences. Kitimat's beta condition additionally requires the station's hourly precipitation and a wet-bulb phase estimate in wet hours. Only a recorded derived condition is scored. Early shadow medians and published beta forecasts have distinct series labels. Results remain separate by lead and meteorological season.

## Reproduce

Extract the frozen store into an ignored local directory from a checkout with the data reference. The sampler requires h5py in addition to the project dependencies. NOAA downloads are sequential and anonymous. An interrupted fetch retains completed point files and retries unfilled hours on rerun.

```sh
mkdir -p data/cache/cloud-inputs
git archive 9621709 data/store | tar -x -C data/cache/cloud-inputs
uv run --with h5py python backend/research/goes_cloud.py plan --end 2026-11-28
uv run --with h5py python backend/research/goes_cloud.py fetch --end 2026-11-28
uv run --with h5py python backend/research/goes_cloud.py fetch --start 2026-11-28 --end 2026-11-29 --every-day
uv run python backend/research/score_goes_cloud.py --cache data/cache/goes --store data/cache/cloud-inputs/data/store
uv run --with h5py pytest -q tests/test_goes_cloud.py
```

For the private airport comparison, add `--airport` with a CSV path. The columns are `valid_utc` (UTC reporting hour) and `cloud_pct` (total sky amount as a percentage). Keep airport source observations and normalized records out of Git. Document the sky-amount conversion and missing/obscured-sky policy for each comparison. The scorer emits aggregates only. With the frozen archive, older Single Runs files contain temperature and precipitation only. Historical model cloud scores need matching archived fixed-run cloud fields.

## Default-output proof

The unchanged production path was executed against the review base using the same frozen publish inputs and seeded scores/backtest fixture. All four outputs matched byte for byte, including both backtest representations. To repeat the comparison with the committed shared verifier:

```sh
mkdir -p data/cache
git show c1ca101:backend/scripts/hourly_diff.py > data/cache/compat.py
uv run python data/cache/compat.py --store data/cache/cloud-inputs/data/store
```

| File | Bytes | SHA-256, both sides |
| --- | ---: | --- |
| Published place JSON | 22,584 | 34b12995b3aa1163e123492bbba4ce953cf90ab766002a58a53bd773aa255322 |
| Published backtest | 13,045 | f9e8a90b62bbea8b4003d20a5d3fd6b2b26a53f5efb014c515b9464cc1e8131d |
| Generated scores | 19,332 | b833f8f772d6c87cdf4f0f1b28c07030cf347c2891b097573be5999a606919eb |
| Generated backtest | 24,125 | e56236849d2d959abbcb3482a0cf987733f4a56e24d0e745f742eb054d5cc86e |

## Decisions for the owner

Keep the beta label. Reconsider after good-quality summer and winter hours cover clear, partly cloudy and overcast skies, with a matched airport benchmark and adequate samples by class. No threshold for promotion has been set. Open-Meteo weighted calls used by this task: 0. Weather data by Open-Meteo.com (CC BY 4.0). Satellite source: NOAA GOES-18.
