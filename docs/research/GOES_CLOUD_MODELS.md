# 5. Archived model cloud and hourly conditions

> **Review (29 Nov 2026, merge audit).** Written by ChatGPT on `chatgpt/05-goes-cloud` (`bc0241d`). Rerun in full: all 108 Single Runs downloaded again (108 weighted calls, header-confirmed). The sample fingerprint (`5fd8ff9d...`) and all three tables below are identical. The samples are small (23 and 15 strict hours over 17 dates; conditions 25 of 49): enough to keep the current weights and the beta label, not enough to rank the models or set weights.

## Findings

**Keep the current cloud weights and the beta condition label.** On the 17 dates with forecasts from all three models, the strict satellite filter retained 23 of 136 scheduled Kitimat hours and 15 of 136 Terrace hours. GFS had the smallest cloud error at Kitimat and IFS at Terrace. A forecast of cloudy every hour beat the three-model median at both sites in summer. The six strict rows across the two sites in spring and autumn provide little evidence about those seasons.

### Sky by season

“Dates” counts distinct dates with a strict satellite match. The sensitivity accepts the specific NOAA one-count upper-bound value as 100% cloud and scores the models and cloudy baseline on the resulting sample. Dashes indicate no eligible hours. The winter source is IFS. All other rows use the median of IFS, GFS and GEM.

| Site | Season | Source | Dates | Strict correct | Always cloudy | Cloud error (points) | Sensitivity correct | Sensitivity always cloudy |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kitimat | DJF | IFS | 0 | n/a | n/a | n/a | 9/9 | 9/9 |
| Kitimat | MAM | Three-model median | 0 | n/a | n/a | n/a | 13/13 | 13/13 |
| Kitimat | JJA | Three-model median | 10 | 10/21 | 13/21 | 31.6 | 55/76 | 68/76 |
| Kitimat | SON | Three-model median | 2 | 1/2 | 0/2 | 30.0 | 11/12 | 10/12 |
| Terrace | DJF | IFS | 1 | 0/2 | 1/2 | 56.5 | 8/10 | 9/10 |
| Terrace | MAM | Three-model median | 1 | 1/1 | 1/1 | 10.0 | 14/14 | 14/14 |
| Terrace | JJA | Three-model median | 6 | 3/11 | 11/11 | 43.5 | 52/81 | 81/81 |
| Terrace | SON | Three-model median | 2 | 1/3 | 1/3 | 31.3 | 8/10 | 8/10 |

### Individual models on the same hours

All four records at a site use identical valid hours from the April–November 2026 three-model sample. The cloud error is mean absolute error in percentage points.

| Site | Source | Matched hours | Mean cloud error (points) | Correct sky classes |
| --- | --- | ---: | ---: | ---: |
| Kitimat | IFS | 23 | 31.6 | 10/23 |
| Kitimat | GFS | 23 | 28.3 | 12/23 |
| Kitimat | GEM | 23 | 50.5 | 8/23 |
| Kitimat | Three-model median | 23 | 31.4 | 11/23 |
| Terrace | IFS | 15 | 28.4 | 7/15 |
| Terrace | GFS | 15 | 34.9 | 6/15 |
| Terrace | GEM | 15 | 64.9 | 3/15 |
| Terrace | Three-model median | 15 | 38.9 | 5/15 |

### Derived Kitimat conditions

The derived condition matched **25 of 49** strict cases across 17 dates. In 26 of those hours the station established wet weather and phase while the strict satellite cloud value was missing. This differs from the companion frozen-log comparison, which requires an eligible satellite pixel even for wet cases. Three-model spring, summer and autumn results and IFS-only winter results appear separately below.

| Kitimat season | Source | Derived correct | Station-only wet cases | Derived, paired | WMO code, paired | Observed classes |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| DJF | IFS | 0/6 | 6 | 0/6 | 1/6 | mixed 1, snow 5 |
| MAM | Three-model median | 2/4 | 4 | 2/4 | 3/4 | rain 4 |
| JJA | Three-model median | 14/29 | 8 | 11/23 | 11/23 | clear 2, cloudy 13, partly 6, rain 8 |
| SON | Three-model median | 9/10 | 8 | 8/8 | 8/8 | clear 1, partly 1, rain 8 |

The strict paired comparison gave **21/41** correct for the derived condition and **23/41** for the model weather-code vote. The rounded sensitivity gave **53/89** and **49/89**, respectively. It added mostly overcast comparisons and changed the ranking. Derived conditions identified 15 of 20 station-labeled rain hours, 0 of 5 snow hours and 0 of 1 mixed hour. All six winter precipitation cases occurred on one date. Broader independent clear, partly cloudy and winter-phase observations are needed before using this result to set production weights.

### Input checks

All 108 forecast responses passed the archive-endpoint, run, point, UTC time-axis, units and series-length checks. The four forecast variables were present at all 864 sampled model hours, and the station supplied 480 distinct UTC hours on 20 dates. The fingerprint over the normalized forecast samples and station properties was `5fd8ff9d5ee7af9cb8b8d89032c239536ba3fe09d22ddb6500964ef71e58fece`. Every successful response reported a one-unit cost. The local ledger reserved 112 units including retries and interrupted requests. Including two earlier connection probes gives a conservative allowance of 114 units. The five offline regression tests passed.

## Experiment

The replay scores archived forecasts at Kitimat and Terrace against NOAA satellite cloud cover. Kitimat Forest Ave also supplies independent station observations for precipitation and phase. Each comparison counts one forecast for one prespecified UTC hour and location.

- **Forecast date and lead.** Each model is initialized at 00 UTC on the day before the sampled date. The valid hours are 00, 03, 06, 09, 12, 15, 18 and 21 UTC, for leads of 24 to 45 hours. Each two-day response must have the exact expected 48-hour UTC axis and the requested metric units. The request records the model, forecast point and issue time. This is a retrospective test of model vintages. Production arrival times are unavailable.
- **Sample dates.** The common three-model comparison uses the 18th of each month from April to November 2026. June, July and August also include the 4th, 11th and 25th. IFS adds 18 December 2025, 18 January 2026 and 18 February 2026 for winter coverage. These 20 valid dates produce 108 one-location, one-model requests. The archive documents longer individual-run coverage for IFS than for GFS or GEM. [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api)
- **Cloud.** The strict GOES point filter and retrieval rules come from the companion study. Each matched comparison requires good model cloud values from IFS, GFS and GEM on the same hour. IFS also has a separate four-season series. Compare total cloud error in percentage points and the clear, partly cloudy or cloudy class at the project’s 30% and 70% boundaries. A sensitivity result additionally treats the flagged one-count overshoot above the encoded maximum as full cloud. [Satellite verification](GOES_CLOUD.md)
- **Kitimat conditions.** Below 0.2 mm (0.008 in) of measured precipitation in the hour, the label is the eligible GOES sky class. In a wet hour, independent ECCC observations can supply a phase estimate even when the satellite pixel is missing. The wet bulb lies between dew point and air temperature. Snow is assigned if air temperature is at most 0.5 °C (32.9 °F), rain if dew point is at least 2 °C (35.6 °F), and mixed if the entire interval lies strictly between those thresholds. Ambiguous or flagged measurements are omitted. This is a station-derived phase proxy. No observer measured phase in this test. The station query spans two local calendar dates and then selects records by their explicit UTC observation time. [ECCC climate-hourly observations](https://api.weather.gc.ca/collections/climate-hourly/schema?f=html)
- **Forecast conditions.** Use the same wet-source vote, water-equivalent snow share and median cloud thresholds as the hourly beta. A wet prediction without a usable snow share is omitted. The WMO weather-code comparator maps 0 and 1 to clear, 2 to partly cloudy, 3 to cloudy and supported precipitation codes to rain or snow. Unknown codes and tied votes are omitted from the paired comparison. Derived conditions and code votes are compared on exactly the same rows. Terrace verification uses satellite cloud only.
- **Scope.** Samples within a date are correlated. A high cloudy-day share and the satellite's uneven coverage of clear, partly cloudy and overcast skies can affect class accuracy. Validate the number of independent dates and minority-class cases before choosing a weight.

## Reproduce

Run from the repository root on this branch.

```sh
uv run python docs/research/goes_cloud/seasonal_model_cloud.py plan
uv run python docs/research/goes_cloud/seasonal_model_cloud.py stations
uv run python docs/research/goes_cloud/seasonal_model_cloud.py forecasts
uv run python docs/research/goes_cloud/seasonal_model_cloud.py inventory
uv run python docs/research/goes_cloud/seasonal_model_cloud.py tables
uv run python docs/research/goes_cloud/seasonal_model_cloud.py score
uv run python docs/research/goes_cloud/seasonal_model_cloud.py score --rounded-full
uv run pytest -q tests/test_seasonal_model_cloud.py
```

The scorer defaults to the frozen GOES point bundle. The forecast downloader runs serially by default. A second worker requires a second available project slot. The process records a budget reservation for each worker's request before starting a batch. It logs every attempt and skips previously saved successful responses. Keep a single downloader for this cache. Each score row identifies its sample size, distinct dates, truth-class counts, correct counts by class and wet hours scored solely from the station.

Weather data by Open-Meteo.com (CC BY 4.0). Station observations come from Environment and Climate Change Canada and the satellite point series from NOAA GOES-18.
