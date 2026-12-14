# Why Kitimat said Snow on 14 December 2026

**Rain is the best call for the reported morning.** Snow accumulated overnight. The evidence then shifts towards liquid while Forest Ave stays close to freezing. A period of wet snow or a mix is plausible during the change. Neither the time of the last flake nor freezing on contact is established.

**The app measured precipitation and inferred Snow.** At 15:59 UTC the weighing gauge met the falling threshold. The station's minute wet-bulb was 0.1 °C. That alone settled the phase, even though the forecast said Rain. At 15:09 the rain bucket was the *only* reason the rule detected precipitation, yet the same branch still returned Snow.

**Test a narrow exception.** Keep the minute rule. Change Snow to Rain only with fresh evidence of falling, above-freezing station air, sustained liquid collection and unanimous liquid evidence among enough wet models. Keep missing or conflicting evidence on the existing path. A single tip and a majority vote each fail the December snow check. This is a proposal for testing, with no change to production.

## What happened at Forest Ave

All times are UTC. The reported 16:30 to 16:50 window is 09:30 to 09:50 in Kitimat under [B.C.'s UTC minus seven change](https://news.gov.bc.ca/releases/2026AG0013-000209), also recorded in the city's forecast as `utc_offset_h = -7`. I used the supplied UTC times. If the local clock reading was 08:30 to 08:50, that corresponds to 15:30 to 15:50 UTC. Both windows matter because the last saved issue is **15:59:02**. The later display is a local report, with no later payload in this snapshot.

### Hourly station record

Data Source: Environment and Climate Change Canada. Forest Ave 1064324, archived [SWOB](https://eccc-msc.github.io/open-data/msc-data/obs_station/readme_obs_insitu_en/). Day of month precedes T. Air and wet-bulb (Tw) in °C, RH in %, gauges in mm in the hour ending at the row time, depth in cm. A suffix c means calculated from air and RH with the shipped formula because the hourly Tw was absent. The approximation at 100% RH can be slightly below air temperature. The next table gives actual calls, which use a different window.

| UTC | Air | RH | Tw | Weigh | Bucket | Depth |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 14T04:00 | 0.0 | 100.0 | -0.1c | 3.1 | 0.0 | 4.0 |
| 14T05:00 | 0.0 | 100.0 | -0.1c | 2.6 | 0.2 | 5.0 |
| 14T06:00 | 0.0 | 100.0 | 0.0 | 3.1 | 0.0 | 6.0 |
| 14T07:00 | 0.0 | 100.0 | -0.1c | 2.7 | 0.0 | 7.0 |
| 14T08:00 | 0.0 | 100.0 | 0.0 | 4.1 | 0.0 | 8.0 |
| 14T09:00 | 0.0 | 100.0 | 0.0 | 4.3 | 1.4 | 8.0 |
| 14T10:00 | 0.0 | 100.0 | 0.0 | 3.9 | 3.2 | 7.0 |
| 14T11:00 | 0.0 | 100.0 | -0.1c | 3.9 | 2.6 | 8.0 |
| 14T12:00 | 0.0 | 100.0 | 0.0 | 3.3 | 2.2 | 8.0 |
| 14T13:00 | 0.0 | 100.0 | 0.0 | 3.3 | 2.2 | 8.0 |
| 14T14:00 | 0.0 | 100.0 | -0.1c | 1.6 | 2.4 | 8.0 |
| 14T15:00 | 0.0 | 100.0 | 0.0 | 0.5 | 1.2 | 8.0 |

* **04 to 08 inclusive.** The weighing gauge collected 15.6 mm, the bucket 0.2 mm. Depth rose from 4 to 8 cm. Strong evidence of snow even with one tip.
* **09 to 15 inclusive.** The weighing gauge collected 20.8 mm, the bucket 15.2 mm. Depth stayed at 7 to 8 cm. The air barely moved. The timing supports a change, possibly gradual, with rain increasingly likely. Depth alone cannot distinguish settling, melting and new snow.
* **Hours ending 14 and 15.** The bucket collected 3.6 mm against 2.1 mm on the weighing gauge. A tip records liquid through the instrument. Snow retained in the funnel can melt later and gauges can disagree. Even on 13 Dec at 06, 07, 08 and 09 the bucket recorded 0.6, 1.4, 1.2 and 0.8 mm while the weighing gauge recorded zero each hour. This rules out treating their ratio as a literal rain fraction. The [SWOB guide, §5.2.3](https://dd.weather.gc.ca/today/observations/doc/SWOB-ML_Product_User_Guide_v8.17_e.pdf) distinguishes the instruments. I could not verify the heater configuration at this site.

### What the app actually called

One row per distinct observation in the selected windows from `kitimat/now_log.jsonl`, first issue only. The two gauges here cover the **preceding ten minutes**. Air and RH are the station's own. Tw is the saved minute value except h for an hourly fallback. Raw is `precip_now.phase`, Shown is `condition.class`. Fallback applies today's next branch to the combined temperature and RH. This estimates what dropping the minute preference would do. The earlier storm is included for comparison.

| Observed | Issued | Air | RH | Tw | Weigh | Bucket | Raw | Shown | Fallback |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 12T22:55 | 22:56 | 0.6 | 100 | 1.3h | 0.4 | 0.0 | mixed | mixed | mixed |
| 12T23:16 | 23:17 | 0.2 | 100 | 0.2 | 0.4 | 0.2 | mixed | snow | snow |
| 12T23:22 | 23:23 | 0.2 | 100 | 0.2 | 0.6 | 0.0 | snow | snow | snow |
| 12T23:55 | 23:56 | 0.1 | 100 | -0.0 | 0.4 | 0.0 | snow | snow | snow |
| 13T00:20 | 00:22 | 0.0 | 100 | 0.0 | 0.7 | 0.0 | snow | snow | snow |
| 13T00:55 | 00:56 | 0.1 | 100 | 0.0 | 0.3 | 0.2 | mixed | snow | snow |
| 13T01:21 | 01:22 | 0.0 | 100 | 0.0 | 0.5 | 0.0 | snow | snow | snow |
| 14T03:56 | 03:57 | 0.0 | 100 | -0.1 | 0.5 | 0.0 | snow | snow | snow |
| 14T04:13 | 04:14 | 0.0 | 100 | -0.1 | 0.5 | 0.0 | snow | snow | snow |
| 14T04:54 | 04:56 | 0.0 | 100 | -0.1 | 0.4 | 0.2 | mixed | snow | snow |
| 14T06:18 | 06:18 | 0.0 | 100 | -0.1 | 0.5 | 0.0 | snow | snow | snow |
| 14T06:19 | 06:20 | 0.0 | 100 | -0.1 | 0.5 | 0.0 | snow | snow | snow |
| 14T06:54 | 06:56 | 0.0 | 100 | -0.1 | 0.6 | 0.0 | snow | snow | snow |
| 14T07:53 | 07:56 | 0.0 | 100 | 0.0 | 0.7 | 0.0 | snow | snow | snow |
| 14T08:01 | 08:02 | 0.0 | 100 | 0.0 | 0.7 | 0.0 | snow | snow | snow |
| 14T08:11 | 08:12 | 0.0 | 100 | 0.0 | 0.7 | 0.0 | snow | snow | snow |
| 14T08:55 | 08:56 | 0.0 | 100 | 0.0 | 0.7 | 0.6 | mixed | snow | snow |
| 14T10:19 | 10:20 | 0.0 | 100 | 0.0 | 0.8 | 0.4 | mixed | snow | snow |
| 14T10:54 | 10:56 | 0.1 | 100 | 0.0 | 0.7 | 0.4 | mixed | snow | snow |
| 14T11:10 | 11:12 | 0.0 | 100 | -0.1 | 0.6 | 0.2 | mixed | snow | snow |
| 14T11:52 | 11:56 | 0.0 | 100 | 0.0 | 0.5 | 0.4 | mixed | snow | snow |
| 14T12:55 | 12:56 | 0.1 | 100 | -0.0 | 0.3 | 0.4 | mixed | snow | snow |
| 14T13:13 | 13:14 | 0.0 | 100 | -0.1 | 0.2 | 0.6 | mixed | snow | snow |
| 14T13:53 | 13:56 | 0.0 | 100 | -0.1 | 0.3 | 0.4 | mixed | snow | snow |
| 14T14:10 | 14:11 | 0.0 | 100 | 0.0 | 0.1 | 0.2 | mixed | snow | snow |
| 14T14:55 | 14:56 | 0.1 | 100 | 0.1 | 0.1 | 0.2 | mixed | snow | snow |
| 14T15:09 | 15:10 | 0.1 | 100 | 0.1 | 0.0 | 0.2 | mixed | snow | snow |
| 14T15:58 | 15:59 | 0.2 | 100 | 0.1 | 0.1 | 0.0 | snow | snow | snow |

There are no continuous minute records here. For example, the 06:16, 10:03 and 15:55 issues reused 04:54, 08:55 and 15:09 observations respectively. The last two distinct bucket windows end 49 minutes apart. A zero at 15:58 cannot establish whether the prior 30 minutes were tip-free. A zero over ten minutes is also compatible with light rain below one tip.

### Nearby present weather and forecast context

The [GeoMet hourly climate collection](https://api.weather.gc.ca/collections/climate-hourly) did not return usable data here. The local `now_snow/recent.json` ends on 12 Dec at 06 UTC. These are **dated ECCC past-conditions observations** from the 14 Dec search snapshots, grouped by phase and converted from Pacific time. They are a substitute for the missing `WEATHER_ENG_DESC` extract. The linked pages roll forward. A question mark means coverage unavailable, including after the last dated row.

| UTC on 14 Dec | [Terrace Airport](https://weather.gc.ca/past_conditions/index_e.html?station=yxt&view=graph) | [Smithers Airport](https://weather.gc.ca/past_conditions/index_e.html?station=yyd&view=graph&wbdisable=true) | [Prince Rupert Airport](https://weather.gc.ca/past_conditions/index_e.html?station=ypr&view=graph) |
| :-: | :-: | :-: | :-: |
| 04 to 05 | light snow | light snow | ? |
| 06 to 07 | light snow | light snow | light rain |
| 08 | light snow | light snow | cloudy |
| 09 to 10 | light rain and snow | light snow | ? |
| 11 to 12 | rain | light snow | ? |
| 13 | light rain | light snow | ? |
| 14 | ? | light snow | ? |
| 15 to 16 | ? | ? | ? |

Terrace A (1068134) changed from mixed to rain at the same reported 0.2 °C between 10 and 11. Smithers stayed snowy. Neither airport establishes what fell in Kitimat. The [Forest Ave past-conditions page](https://weather.gc.ca/past_conditions/index_e.html?station=vkc) listed no weather type at 04 to 07 UTC. The local rain report carries the most weight for the reported period.

The [05:24 ECCC warning](https://ecalertme.weather.gc.ca/warning-latest_en.php?alert_code=SFW&alert_id=94199&m_id=462374&ualert_id=593) anticipated heavy snow, possible freezing rain and a morning change to rain. The Kitimat city file at `ba462562:kitimat/eccc_forecast.json` records the yellow warning. At `9cb52f51` it records the end at 12:55:16. The 12:45 forecast called for periods of rain with wet snow mixed in early. The saved 15:59 file has no active alerts.

A [warm layer above colder air](https://tc.canada.ca/sites/default/files/2026-03/aim-2026-1_air_en.pdf#page=35) can melt snow before it reaches the gauge. Surface Tw misses that history. This mechanism fits the evidence but no vertical profile was recovered. [Freezing rain requires freezing on impact](https://www.canada.ca/en/environment-climate-change/services/weather-manuals-documentation/manclim-climatological-observations/precipitation.html). A warning, near-zero air and a bucket tip cannot verify it.

## What the nine models said

Weather data by Open-Meteo.com (CC BY 4.0). Each cell is **precipitation mm / snowfall cm / weather_code**. Wet counts models at or above 0.2 mm [0.008 in] in the preceding hour. Zero snow counts wet models reporting exactly zero snowfall. The codes in this table mean drizzle (51, 53, 55), rain (61, 63, 65), rain showers (80, 81) or snow (71, 75). None shows freezing rain (66, 67) or freezing drizzle (56, 57). Codes and amounts from a model are related evidence, so count the model once. [Forecast API and code key](https://open-meteo.com/en/docs)

Model order follows `config/sources.json`. UK is the UK Met Office and MF is Météo-France. For 14 Dec, pair each main and extra pull with the same fetch time, using the newest available by the hour end, capped at 15:59:02. The 16 and 17 rows are forecasts available at that issue. The comparison rows use the 23:17:46, 23:56:24 and 00:56:19 issues respectively and their nearest forecast hours.

| End UTC | IFS | AIFS | GFS | GEM | ICON | UK | JMA | CMA | MF | Wet | Zero snow |
| :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 12T23:00 | 1.4/0/80 | 1.22/0/55 | 1.8/0/61 | 1.6/0.84/75 | 1.6/0/63 | 1.5/0/61 | 0.68/0/53 | 1.4/0.13/71 | 1.8/0/61 | 9 | 7 |
| 13T00:00 | 1.6/0/80 | 1.22/0/55 | 3.9/0/63 | 2.2/1.54/75 | 1.7/0/63 | 2.5/0/63 | 0.68/0/53 | 1.4/0.13/71 | 2.1/0/61 | 9 | 7 |
| 13T01:00 | 2.7/0/81 | 1.75/0/80 | 5.3/0/63 | 3/2.1/75 | 2.8/0/63 | 2.4/0/61 | 1.12/0/55 | 1.1/0.1/71 | 3.6/0/63 | 9 | 7 |
| 14T04:00 | 2.2/0/61 | 2.13/0/61 | 3/0/63 | 3.3/2.31/75 | 2.7/0/63 | 2.5/0/63 | 1.48/0/61 | 2.03/0.17/71 | 2/0/61 | 9 | 7 |
| 14T05:00 | 2.4/0/61 | 2.13/0/61 | 3.8/0/63 | 2.4/1.68/75 | 2.9/0/63 | 3/0/63 | 1.57/0/61 | 2.03/0.17/71 | 2.2/0/61 | 9 | 7 |
| 14T06:00 | 2.2/0/61 | 2.13/0/61 | 3.3/0/63 | 2.5/1.75/75 | 3.2/0/63 | 2.6/0/63 | 1.57/0/61 | 2.03/0.17/71 | 2.5/0/63 | 9 | 7 |
| 14T07:00 | 3/0/63 | 4.4/0/81 | 4.3/0/63 | 2.9/2.03/75 | 3.3/0/63 | 2.5/0/63 | 2.77/0/63 | 4.37/0/63 | 3/0/63 | 9 | 8 |
| 14T08:00 | 4.1/0/63 | 4.4/0/81 | 3.9/0/63 | 3.6/2.52/75 | 3.2/0/63 | 3.3/0/63 | 2.77/0/63 | 4.37/0/63 | 3.7/0/63 | 9 | 8 |
| 14T09:00 | 5.3/0/81 | 4.4/0/81 | 5.7/0/63 | 4.4/3.08/75 | 4.6/0/63 | 3.8/0/63 | 2.77/0/63 | 4.37/0/63 | 4/0/63 | 9 | 8 |
| 14T10:00 | 4.8/0/63 | 4.4/0/81 | 6.7/0/63 | 4.5/3.15/75 | 5.8/0/65 | 4.1/0/63 | 2.77/0/63 | 3.4/0/63 | 4.8/0/63 | 9 | 8 |
| 14T11:00 | 4.4/0/63 | 4.4/0/81 | 6.7/0/63 | 4.5/2.73/75 | 6.8/0/65 | 2.5/0/63 | 3.18/0/63 | 3.4/0/63 | 4.5/0/63 | 9 | 8 |
| 14T12:00 | 2.5/0/63 | 4.4/0/81 | 6.6/0/63 | 2.4/1.47/75 | 7.5/0/65 | 2.8/0/63 | 3.18/0/63 | 1.8/0/61 | 6.1/0/63 | 9 | 8 |
| 14T13:00 | 1.2/0/55 | 1.73/0/80 | 7.5/0/63 | 1.3/0/80 | 6.7/0/65 | 4.8/0/63 | 1.48/0/61 | 0.93/0/53 | 5.9/0/63 | 9 | 9 |
| 14T14:00 | 0.3/0/51 | 1.95/0/80 | 5/0/63 | 4/0/63 | 1.3/0/80 | 4.2/0/63 | 1.48/0/61 | 0.93/0/53 | 3.9/0/63 | 9 | 9 |
| 14T15:00 | 1.5/0/80 | 1.95/0/80 | 0.7/0/53 | 1.7/0/61 | 0.6/0/80 | 0.1/0/51 | 1.48/0/61 | 1.1/0/55 | 1.9/0/61 | 8 | 8 |
| 14T16:00 | 0.3/0/51 | 1.95/0/80 | 0.4/0/51 | 0.1/0/51 | 0.7/0/80 | 0.3/0/51 | 1.48/0/61 | 0.5/0/53 | 0.5/0/53 | 8 | 8 |
| 14T17:00 | 0.9/0/53 | 1.95/0/80 | 0.4/0/51 | 0.1/0/51 | 0.3/0/80 | 0.7/0/53 | 1.48/0/61 | 0.5/0/53 | 1.1/0/55 | 8 | 8 |

The same majority favoured liquid during accumulating snow at 04 to 08. GEM still predicted snow at 12, then joined the others at 13. At 16 all nine codes indicate drizzle, showers or rain. Eight models meet the wet cutoff and the ninth has 0.1 mm. The app's separate hourly strip at 15:59 shows Rain at 16 through 21, temperatures 0.2, 1.1, 1.6, 1.9, 2.1 and 2.3 °C.

**Source limits.** Shell DNS failed before connection and network approval requests failed. Public web access could read documentation and indexed station reports but could not retrieve the custom GeoMet queries or the one Forecast URL. No successful live Open-Meteo response or cost header. One web attempt, actual weighted charge unknown, no retry. Requested one point, nine deterministic models, `past_days=1`, `forecast_days=1`, GMT and seven fields. Even counting each model separately at one call this would be nine under the [published size rule](https://open-meteo.com/en/pricing). The table uses archived pulls, not a later reconstruction from the live API.

| Requested hourly field | Available for each model |
| :-: | :-: |
| precipitation, snowfall, weather_code | Yes, table above |
| rain, showers | No separate amounts stored. A code gives type only. |
| freezing_level_height, temperature_850hPa | Neither stored. No measured or modelled warm layer height claimed. |

## Why the saved file said Snow

Code at `3e5385ea`. The replay calls the production functions using archived inputs. It matches the saved condition and the falling, phase and condition basis fields.

1. `backend/wxc/obs.py:433–451, 307–315, 342–362`. Select the station's minute records and choose each field by quality. In `kitimat/now.json`, temperature 0.2 °C and RH 100% are from 15:58. Dew point 0.0 °C is **hourly** from 15:00. The combined display values 0.5 °C and 96% RH are separate.
2. `obs.py:249–268`. The 15:58 reading was fetched at 15:58:53, inside the 20 minute limit. The weighing field needs data flag 1. Its 0.1 mm [0.004 in] equals the cutoff. The bucket sum needs at least eight of ten minute values with QA 100. It was 0.0 mm, below one tip of 0.2 mm [0.008 in]. Either instrument can trigger falling, so falling is true.
3. `obs.py:269–290, 232–239`. First try the minute wet-bulb with flag 1, then compute from minute air and RH, then use hourly. Both minute routes store the same source label. The computed route gives 0.06977 °C, rounded to 0.1 °C. The saved label cannot distinguish the routes. At or below 0.5 °C [32.9 °F], raw phase is Snow without a tip and Mixed with one.
4. `publish.py:791–801` and `hourly.py:330–334`. Nine lead-one corrections are available. The publisher passes the combined station values and corrections to `with_condition` before applying the combined display values. `nowcast.py:334–351` chooses 16:00, the nearest hour. Its forecast is wet, P1 snow share 0, Rain.
5. `nowcast.py:292–304`. The measured falling flag wins. Corrections enable the station path. Minute Tw exists, so the first phase branch wins even when the raw phase says Mixed. `phase.py:9,24–27` maps Tw at or below 0.5 °C [32.9 °F] to 1, at or above 1.5 °C [34.7 °F] to 0 and between to 0.5. `nowcast.py:162–165` maps 1 to Snow.
6. `nowcast.py:305–331`. The combined station, forecast P1, raw phase and forecast phase alternatives are skipped. Class takes phase. All three basis fields say measured. There is no precipitation-type sensor here. The combined station fallback alone also yields Snow at this issue.

The regression test in `tests/test_nowcast.py` from `51689914` preserves the 12 Dec case with station Tw 0.3 °C against combined air 1.4 °C and RH 97%. Those are test inputs. The incident brief reports 0.3 to 0.5 mm per ten minutes. At 23:16 the saved pair was 0.4 mm and 0.2 °C. The test and that observation are distinct.

There is a direct reason to keep the minute calculation. At 22:55 on 12 Dec, [the saved observation](#evidence-trail) in `03372123:kitimat/now.json` had minute air 0.6 °C and RH 100%, yet used the 22:00 wet-bulb of 1.3 °C and showed Mixed. Recomputing with today's minute fallback gives 0.5 °C after rounding and restores Snow. The earlier storm shows why the local reading matters. The later storm shows why it cannot settle phase alone.

The [earlier phase test](../ALGORITHM.md#snow-or-rain-from-our-own-temperature-pre-registered-12-dec-2026-before-any-result) scored days. The [light snow test](now_snow/results.md) concerned missed precipitation. Neither validates this minute phase decision. In particular, `live_now.csv` cannot settle it. `nowcast.py:429–446` derives its observed phase from wet-bulb again.

## Options against both cases

| Option | Heavy snow on 12 Dec | Rain on 14 Dec | Decision |
| :-: | :-: | :-: | :-: |
| A. Any tip in 10 to 30 minutes | Incorrect liquid at 23:16 even with the shortest window. | Catches 15:09, misses 15:58 at ten minutes. Thirty minutes unknown. | Reject alone. A tip can lag snow. |
| B. Most wet models say liquid | Seven of nine favour liquid at 23. Would lose Snow. | Returns Rain at 16 but also during the overnight accumulation. | Reject majority alone. No profile data to score a separate warm-layer rule. One level above 0 °C [32 °F] cannot show the entire melting and refreezing path. |
| C. Mixed or freezing rain on disagreement near freezing | Would relabel the protected snow case. | Mixed could describe the transition but misstates later rain. Freezing rain lacks confirmation. | Reject either as an automatic label. No freezing codes in the table. |
| D. Prefer minute Tw only with model snow support | A majority requirement drops the protection. The original test's combined fallback gives Mixed. At 23:16 the logged combined fallback still gives Snow. | At 15:58 simply dropping the preference still gives Snow. Jumping straight to the model majority repeats B. | Keep the station default. |
| Proposed A plus B with stricter checks | GEM and CMA veto the change. Missing model evidence also leaves the original test at Snow. | At 15:09 and 15:58 both prior hours show liquid, air is positive and all wet models favour liquid. Both become Rain. Overnight snow remains protected. | Test first. It may react late and miss rain at exactly freezing. |

## Evidence trail

Run `uv run python backend/scripts/now_rain_phase.py` from the project root. It uses no network. The pinned `origin/data` snapshot is `0e8c2d725999c6d8ec68cedbf5ddf764666a0539`. Paths below are relative to `kitimat/` there.

* `swob/fields.json` and `swob/hourly-2026-12.jsonl`, expanded with `swob_archive.expand`. The requested [SWOB realtime](https://api.weather.gc.ca/collections/swob-realtime) filter was `msc_id-value=1064324`. Both that and `clim_id-value` match the archive.
* `now.json`, `now_log.jsonl`, `live_now.csv`, `state.json`, `scores.json`, dated pull folders and matching `hourly/` folders. The remote data branch matched the local Git blob IDs for the December SWOB file, now.json and now_log.jsonl at review. The last two hourly records were saved by `7c1b0825` and `f0dd2fdf`, before the final issue at `d50a1e01`. The 15:10:59 issue in `f0dd2fdf` already had the 15:00 observation. The archive step runs before publication (`backend/scripts/obs.py:74`, `backend/ci/hourly.sh:32–36`). The helper checks the 16:00 amounts against all nine logged model pairs and compares the saved `data/cache/kitimat-live-1559Z.json` when present.
* To close the gaps, recover SWOB minutes for both storms while retained, including the half hour before each window. Deduplicate by observation time, apply `obs.precip_now` to each rolling window and compare with the log. Recheck Terrace A, Smithers A (1077498) and Prince Rupert (1066482) by `UTC_DATE` when climate-hourly posts. Keep the original issue evidence separate from later downloads.

## Proposed pre-registration text

**Proposed for registration.** Freeze this text in the algorithm plan before scoring. The two storms above informed the design. They are regression checks and cannot count as independent validation.

**Question.** Among measured falling observations where the current minute rule says Snow, can we reduce false Snow during rain without losing true snow or calling freezing precipitation ordinary rain?

**Baseline and single challenger.** Use the current revision as baseline. Keep the falling decision, forecasts and dry cases unchanged. Only switch Snow to Rain if all of the following hold. The cutoffs are proposed design choices based on the existing gauge, freshness and wet-hour limits.

1. At issue time, the station's minute observation is at most 20 minutes old. Minute Tw selected Snow, QA-passed minute air exceeds 0 °C [32 °F] and measured falling is true under the existing ten-minute rule. Either gauge can trigger falling. Neither can change the phase alone.
2. In **each of the two immediately preceding completed UTC hours**, both gauges have QA 100. The bucket and weighing amounts each reach 0.2 mm [0.008 in]. Use only records already available at issue. A late or missing hour blocks the switch. Use the hourly SWOB archive or include the paired fields in the existing hourly read. The current minute query covers only 15 records.
3. At the same nearest hour as `now_forecast`, require valid precipitation for all nine deterministic sources and a strict majority wet at 0.2 mm [0.008 in] or more. Every wet model must report zero snowfall and a liquid code in 51, 53, 55, 61, 63, 65, 80, 81 or 82 from its matching pull. Any missing code, freezing code or snow code across the nine blocks the change. Preserve measured falling and identify the changed phase as forecast-assisted. Do not present it as measured precipitation type.

**Historical screens.** Run both before live evaluation. Report sample sizes, missing inputs and disagreements separately for each winter and station. No tuning on either screen.

* Replay Kitimat SWOB from collection start on 27 Nov 2026, including the October backfill separately. Match unique minute snapshots from the log beginning 28 Nov to the last pulls and gauge reports available at issue. Use only the first publication of each observation. Report when the challenger could fire, depth changes, bucket-only cases and delays. The earlier backfill has no corresponding minute log. Use it only to check the frequency of sustained tipping. Do not score hourly Tw, depth, model output or another town as Kitimat phase truth.
* Use Terrace A `WEATHER_ENG_DESC`, 1 Nov to 31 Mar in 2024–25 and 2025–26, as in `backend/scripts/now_snow.py`. Pair hourly station Tw computed from air and RH with lead-one Previous Runs precipitation and snowfall at the airport from the snow-depth cache. Use the same UTC hour ending convention. The [earlier replay](now_snow/results.md) counted 1,128 Terrace snow hours and excluded 2,046 unknown hours under its own definitions. Reclassify the original descriptions as below, separating pellets and freezing precipitation.
* For the **Terrace stress test only**, compare hourly Tw phase with a switch from Snow to Rain for positive air and unanimous zero snowfall among wet models. Omit the bucket, minute and code gates because these historical inputs are incomplete. Use at least five wet models with valid paired amounts and reject any missing snowfall on a known wet model. Report missing sources, including IFS before October 2025 (`snow_depth.py:259–263`), and show complete nine-model rows separately. Require more corrected rain hours than lost snow hours in each winter. A winter without evaluable cases is inconclusive. This checks the model signal under looser conditions. It cannot establish local performance.

**Independent release test.** Log both outputs privately in parallel through the next full November to March winter after registration. Use timestamped, independent local phase observations taken without seeing the predictions. Match the same station area and minute, retaining the first matched observation per UTC hour. Classify pure rain or drizzle, pure snow or flurries, mixed, freezing rain or freezing drizzle, pellets and unknown separately. Exclude missing and ambiguous truth from denominators and count it. Report all measured falling hours by class, both overall and for baseline Snow. Report the number of distinct storms and results by storm so one long event is visible.

**Pass only if all hold.**

* Preserve Snow in the original regression fixture and the 12 Dec 22:55 recalculation, 23:16, 23:22 and 23:55 cases. Preserve Snow through the 14 Dec accumulation at 04:13, 04:54, 06:18, 06:19, 06:54 and 07:53. Produce Rain for the fresh 15:09 bucket-only and 15:58 weighing-only observations. Do not switch on the stale 15:55 republication of 15:09, missing hourly records, a missing code or a freezing code.
* On independently labelled local rain hours, reduce the share called Snow. Require improvement in more than one storm. On true snow hours, lose no Snow calls. Add no plain Rain calls on freezing, mixed or pellet hours. No change to falling or dry decisions. Compare paired counts on identical hours, including all fallback cases.
* Require the historical screens and local checks to pass. Missing coverage of rain, snow or freezing events, no evaluable model pairs throughout a winter, or unresolved truth means insufficient evidence. Continue observation without shipping. Report A to D for comparison only. A different threshold or a new class requires a fresh registration and unseen events.
