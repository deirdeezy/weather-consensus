# 5. Archived model cloud and hourly conditions

## Experiment

Score fixed model runs against the two GOES validation pixels and Kitimat Forest Ave station observations. The unit of analysis is one forecast valid at a prespecified three-hourly sampling time.

- **Forecast date and lead.** Each model is initialized at 00 UTC on the day before the sampled date. The valid hours are 00, 03, 06, 09, 12, 15, 18 and 21 UTC, for leads of 24 to 45 hours. Each two-day response must have the exact expected 48-hour UTC axis and the requested metric units. The request records the model, forecast point and issue time. This is a retrospective test of model vintages. Production arrival times are unavailable.
- **Sample dates.** The common three-model comparison uses the 18th of each month from April to November 2026. June, July and August also include the 4th, 11th and 25th. IFS adds 18 December 2025, 18 January 2026 and 18 February 2026 for winter coverage. These 20 valid dates produce 108 one-location, one-model requests. The archive documents longer individual-run coverage for IFS than for GFS or GEM. [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api)
- **Cloud.** The strict GOES point filter and retrieval rules come from the companion study. Each matched comparison requires good model cloud values from IFS, GFS and GEM on the same hour. IFS also has a separate four-season series. Compare total cloud error in percentage points and the clear, partly cloudy or cloudy class at the project's 30% and 70% boundaries. A sensitivity result additionally treats the flagged one-count overshoot above the encoded maximum as full cloud. [Satellite verification](05-goes-cloud.md)
- **Kitimat conditions.** Below 0.2 mm (0.008 in) of measured precipitation in the hour, the label is the eligible GOES sky class. In a wet hour, independent ECCC observations can supply a phase estimate even when the satellite pixel is missing. The wet bulb lies between dew point and air temperature. Snow is assigned if air temperature is at most 0.5 °C (32.9 °F), rain if dew point is at least 2 °C (35.6 °F), and mixed if the entire interval lies strictly between those thresholds. Ambiguous or flagged measurements are omitted. This is a station-derived phase proxy. No observer measured phase in this test. The station query spans two local calendar dates and then selects records by their explicit UTC observation time. [ECCC climate-hourly observations](https://api.weather.gc.ca/collections/climate-hourly/schema?f=html)
- **Forecast conditions.** Use the same wet-source vote, water-equivalent snow share and median cloud thresholds as the hourly beta. A wet prediction without a usable snow share is omitted. The WMO weather-code comparator maps 0 and 1 to clear, 2 to partly cloudy, 3 to cloudy and supported precipitation codes to rain or snow. Unknown codes and tied votes are omitted from the paired comparison. Derived conditions and code votes are compared on exactly the same rows. Terrace verification uses satellite cloud only.
- **Scope.** Samples within a date are correlated. A high cloudy-day share and a quality filter that varies by sky class can inflate class accuracy. Validate the number of independent dates and minority-class cases before choosing a weight.

## Reproduce

From this branch:

```sh
uv run python backend/research/seasonal_model_cloud.py plan
uv run python backend/research/seasonal_model_cloud.py stations
uv run python backend/research/seasonal_model_cloud.py forecasts
uv run python backend/research/seasonal_model_cloud.py score
uv run python backend/research/seasonal_model_cloud.py score --rounded-full
uv run pytest -q tests/test_seasonal_model_cloud.py
```

The scorer defaults to the frozen GOES point bundle. The forecast downloader runs serially by default. A second worker requires a second available project slot. A single process reserves its entire batch before making requests. It logs every attempt and skips previously saved successful responses. Keep a single downloader for this cache. Each score row identifies its sample size, distinct dates, truth-class counts, correct counts by class and wet hours scored solely from the station.
