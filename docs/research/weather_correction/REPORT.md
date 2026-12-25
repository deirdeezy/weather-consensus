# Rule T1: a faded habit fix and a weather-day correction for the daily high and low

Written 25 Dec 2026. Research only: nothing here changes the app. Script `backend/scripts/weather_correction.py` (`predict(forecasts, truth)`), tests `tests/test_weather_correction.py` (16 pass). Every number below comes from that script or from the experiment code run on the attached data (9 stations, 9 sources, days 1, 2, 3 and 5, Sep 2024 to Apr 2026). Intervals are 95%, from whole weeks (every station and lead in them) drawn again 10,000 times. 1 °C is 1.8 °F.

## Answer first

**Something is left, and one frozen rule takes it.** Rule T1 against the live method (30-day habit fix, rule R1 shares, rebuilt from `live/consensus.py`), all nine stations, 20,199 station-lead-days in 83 weeks:

| | Live | Rule T1 | Change (95%) | Stations better |
|---|---:|---:|---|---|
| Highs, average miss | 1.244 °C | 1.206 °C | -3.10% (-4.15 to -2.01) | 9 of 9 |
| Lows, average miss | 1.436 °C | 1.360 °C | -5.26% (-6.40 to -4.10) | 9 of 9 |
| Lows on days with a low below 0 °C (5,672 rows) | 1.880 °C | 1.773 °C | -0.107 °C (-0.138 to -0.074) | 9 of 9 |
| Highs on those days | 1.460 °C | 1.407 °C | -0.053 °C (-0.077 to -0.027) | 9 of 9 |
| Tomorrow's high (5,080 rows) | 1.033 °C | 0.993 °C | -0.040 °C (-0.056 to -0.024) | |
| Day 5 high (5,010 rows) | 1.583 °C | 1.550 °C | -0.034 °C (-0.052 to -0.015) | |
| Highs within 2 °C | 81.5% | 82.4% | +0.9 points (+0.4 to +1.5) | |

- **On rows that chose nothing.** Settings were chosen on six stations before 1 Nov 2025, then frozen in writing, then scored once. Held-back months (1 Nov 2025 to 30 Apr 2026, nine stations, 6,424 rows): highs -4.14% (-6.59 to -1.35), lows -5.58% (-7.46 to -3.60). Held-back stations (1064324, 1108395, 1183001, slopes pooled from the six others only, 6,673 rows): highs -3.65% (-5.18 to -2.06), lows -6.30% (-7.71 to -4.85). Both meet every mark of the hidden test.
- **How much sits in the weather of the day**, the one thing the live method cannot see: about 2% of the high's miss and 4% of the low's. Step B on top of step A, everything: highs -2.06% (-2.79 to -1.31), lows -4.37% (-5.50 to -3.26). It is mostly a low-temperature effect: on nights forecast clear (cloud under 30%) the live low runs 0.71 °C too warm (+0.48 to +0.92; 2,581 rows) and T1 brings that to +0.31 (+0.12 to +0.50).
- **The other half of the gain is the habit window, not the weather**: fading the habit by age (half-life 20 days) in place of a flat 30 days. Alone it gives highs -1.06% (-1.67 to -0.43) and lows -0.93% (-1.63 to -0.19) on everything, and alone it does **not** pass on the held-back months (lows +0.25%, -1.15 to +1.77). It earns its place only with step B.
- **What did not help** (details below): a longer flat window, a shrunk habit, carry-over of the latest day's miss, season terms, analog days, quantile mapping (far worse), and a plain regression on raw cloud and wind with a constant (worse for highs).
- **Weak spots, plainly.** Highs in April are worse in both Aprils in the data: +4.04% (+1.79 to +6.38; 1,056 rows) in 2025 and +4.80% (+0.10 to +11.02; 1,068 rows) in 2026. Step B needs each station's own record: with pooled slopes only, one held-back station's lows get 0.064 °C worse. I make no promise about the hidden test: the gain is clear here, but the hidden months are a different season mix, and one year of data holds one spring.

## The rule

The live shares are kept exactly. Two things change, every setting frozen (constants at the top of the script):

- **Step A, faded habit.** Each source's habit is the average of its misses already known at issue time, a day weighing 0.5^(age / 20 days), in place of the flat last 30 days. This is the decaying-average bias correction that NCEP has run on its ensembles since 2006 ([Cui and others, 2012, Weather and Forecasting](https://journals.ametsoc.org/view/journals/wefo/27/2/waf-d-11-00011_1.xml)).
- **Step B, weather-day correction.** Per variable and lead, a ridge regression of the step A consensus's own miss on six values known at issue time, in the spirit of model output statistics ([Glahn and Lowry, 1972](https://journals.ametsoc.org/view/journals/apme/11/8/1520-0450_1972_011_1203_tuomos_2_0_co_2.xml)):
  - cloud, wind, humidity and log(1 + rain): the median of the sources, **minus its own faded 20-day average** at that station and lead (today against the usual, so no constant term and no season term is needed: the habit fix already holds the average);
  - the forecast change from the last observed day (consensus minus the observation of day D - L - 1);
  - how far the sources disagree, minus its faded average.
- **Settings of step B.** Scales 30%, 4 km/h, 13%, 1, 4 °C, 1 °C; values clipped at 3 scaled units. All earlier days. One pooled set of slopes (penalty 300) plus each station's own offsets from them (penalty 300). Silent until 200 pooled station-days exist. The correction is limited to 1.5 °C (hit on 250 of 21,852 lows and 23 highs).
- **Size**: step B moves the high by 0.20 °C and the low by 0.31 °C on average (absolute).
- Where the live method has no value, T1 has none either. Gusts are not used (four sources only).

## Before and after

Marks as the hidden test: 1% or more closer for highs and lows with the interval below zero, three quarters of stations better, none worse by over 0.05 °C, days with a low below 0 °C not worse. All five tests below meet all of them.

| Test | Rows | Live, °C | Rule T1, °C | Change, °C (95%) | Change, % (95%) | Stations better | Worst station, °C | Days with a low below 0 °C: rows, change °C (95%) |
|---|---:|---:|---:|---|---|---|---:|---|
| Development: six stations, targets before 1 Nov 2025 (settings chosen here): **highs** | 9,234 | 1.219 | 1.193 | -0.026 (-0.040 to -0.012) | -2.13 (-3.19 to -1.00) | 6 of 6 | -0.006 | 1,801, -0.010 (-0.034 to +0.014) |
| Development: six stations, targets before 1 Nov 2025 (settings chosen here): **lows** | 9,234 | 1.410 | 1.347 | -0.063 (-0.088 to -0.037) | -4.44 (-6.17 to -2.69) | 6 of 6 | -0.006 | 1,801, -0.105 (-0.147 to -0.060) |
| Held-back months: nine stations, 1 Nov 2025 to 30 Apr 2026: **highs** | 6,424 | 1.301 | 1.247 | -0.054 (-0.088 to -0.017) | -4.14 (-6.59 to -1.35) | 9 of 9 | -0.015 | 2,656, -0.074 (-0.113 to -0.027) |
| Held-back months: nine stations, 1 Nov 2025 to 30 Apr 2026: **lows** | 6,424 | 1.557 | 1.470 | -0.087 (-0.117 to -0.055) | -5.58 (-7.46 to -3.60) | 8 of 9 | +0.001 | 2,656, -0.116 (-0.171 to -0.060) |
| Held-back stations (1064324, 1108395, 1183001), all days, pooled slopes from the six others only: **highs** | 6,673 | 1.267 | 1.221 | -0.046 (-0.067 to -0.026) | -3.65 (-5.18 to -2.06) | 3 of 3 | -0.021 | 2,331, -0.069 (-0.113 to -0.026) |
| Held-back stations (1064324, 1108395, 1183001), all days, pooled slopes from the six others only: **lows** | 6,673 | 1.420 | 1.331 | -0.090 (-0.111 to -0.068) | -6.30 (-7.71 to -4.85) | 3 of 3 | -0.014 | 2,331, -0.090 (-0.125 to -0.054) |
| Held-back stations in held-back months: **highs** | 2,132 | 1.377 | 1.312 | -0.065 (-0.115 to -0.012) | -4.73 (-8.03 to -0.92) | 3 of 3 | -0.030 | 1,116, -0.073 (-0.141 to -0.001) |
| Held-back stations in held-back months: **lows** | 2,132 | 1.640 | 1.522 | -0.118 (-0.155 to -0.081) | -7.19 (-9.48 to -4.99) | 3 of 3 | -0.010 | 1,116, -0.087 (-0.134 to -0.032) |
| Everything: nine stations, Oct 2024 to Apr 2026: **highs** | 20,199 | 1.244 | 1.206 | -0.039 (-0.052 to -0.025) | -3.10 (-4.15 to -2.01) | 9 of 9 | -0.016 | 5,672, -0.053 (-0.077 to -0.027) |
| Everything: nine stations, Oct 2024 to Apr 2026: **lows** | 20,199 | 1.436 | 1.360 | -0.075 (-0.093 to -0.058) | -5.26 (-6.40 to -4.10) | 9 of 9 | -0.005 | 5,672, -0.107 (-0.138 to -0.074) |

By day ahead (everything):

| Day ahead | Rows | High: live | High: T1 | High change, °C (95%) | Low: live | Low: T1 | Low change, °C (95%) |
|---|---:|---:|---:|---|---:|---:|---|
| 1 | 5,080 | 1.033 | 0.993 | -0.040 (-0.056 to -0.024) | 1.241 | 1.159 | -0.082 (-0.101 to -0.063) |
| 2 | 5,063 | 1.126 | 1.086 | -0.041 (-0.055 to -0.026) | 1.317 | 1.243 | -0.075 (-0.092 to -0.057) |
| 3 | 5,046 | 1.238 | 1.199 | -0.040 (-0.056 to -0.024) | 1.421 | 1.346 | -0.076 (-0.095 to -0.056) |
| 5 | 5,010 | 1.583 | 1.550 | -0.034 (-0.052 to -0.015) | 1.767 | 1.697 | -0.070 (-0.100 to -0.040) |

By station (everything). No station is worse on either; the intervals of three highs and two lows reach zero:

| Station | Rows | High: live | High: T1 | High change, °C (95%) | Low: live | Low: T1 | Low change, °C (95%) |
|---|---:|---:|---:|---|---:|---:|---|
| 1021830 | 2,282 | 0.977 | 0.944 | -0.034 (-0.061 to -0.008) | 1.115 | 1.110 | -0.005 (-0.027 to +0.017) |
| 1026271 | 2,266 | 0.903 | 0.871 | -0.032 (-0.056 to -0.010) | 1.280 | 1.213 | -0.067 (-0.100 to -0.034) |
| 1064324 (held back) | 2,229 | 1.212 | 1.187 | -0.025 (-0.055 to +0.006) | 1.265 | 1.149 | -0.116 (-0.162 to -0.071) |
| 1068134 | 2,200 | 1.263 | 1.247 | -0.016 (-0.042 to +0.010) | 1.282 | 1.220 | -0.062 (-0.094 to -0.032) |
| 1100031 | 2,250 | 1.047 | 1.030 | -0.017 (-0.035 to +0.002) | 1.027 | 1.005 | -0.022 (-0.044 to -0.001) |
| 1108395 (held back) | 2,162 | 0.947 | 0.926 | -0.021 (-0.040 to -0.003) | 1.198 | 1.052 | -0.146 (-0.185 to -0.105) |
| 1126146 | 2,270 | 1.531 | 1.469 | -0.062 (-0.102 to -0.022) | 2.143 | 2.004 | -0.139 (-0.208 to -0.071) |
| 1163781 | 2,258 | 1.677 | 1.641 | -0.035 (-0.063 to -0.007) | 1.805 | 1.696 | -0.109 (-0.160 to -0.061) |
| 1183001 (held back) | 2,282 | 1.625 | 1.523 | -0.102 (-0.153 to -0.052) | 1.784 | 1.767 | -0.016 (-0.044 to +0.011) |

### Cold nights

Days with an observed low below 0 °C, and two other cuts. Nothing is worse on average. For lows the interval reaches above zero at three stations (1021830, 1100031, 1183001), each still better on average.

| Rows | Station-lead-days | Low: live | Low: T1 | Low change, °C (95%) | High: live | High: T1 | High change, °C (95%) |
|---|---:|---:|---:|---|---:|---:|---|
| Observed low below 0 °C | 5,672 | 1.880 | 1.773 | -0.107 (-0.138 to -0.074) | 1.460 | 1.407 | -0.053 (-0.077 to -0.027) |
| Observed low below -10 °C | 1,108 | 2.397 | 2.314 | -0.083 (-0.131 to -0.025) | 1.969 | 1.872 | -0.096 (-0.164 to -0.044) |
| Live forecast low below 0 °C | 5,364 | 1.806 | 1.749 | -0.056 (-0.086 to -0.025) | 1.425 | 1.368 | -0.057 (-0.083 to -0.032) |
| Observed low below 0 °C, day 1 | 1,420 | 1.602 | 1.496 | -0.106 (-0.142 to -0.070) | 1.246 | 1.182 | -0.064 (-0.095 to -0.035) |
| Observed low below 0 °C, day 5 | 1,417 | 2.360 | 2.222 | -0.138 (-0.195 to -0.081) | 1.828 | 1.792 | -0.036 (-0.078 to +0.004) |
| Observed low below 0 °C, held-back months | 2,656 | 1.913 | 1.798 | -0.116 (-0.171 to -0.060) | 1.575 | 1.501 | -0.074 (-0.113 to -0.027) |
| Observed low below 0 °C, station 1021830 | 260 | 1.284 | 1.240 | -0.043 (-0.113 to +0.030) | 1.243 | 1.181 | -0.063 (-0.159 to +0.019) |
| Observed low below 0 °C, station 1026271 | 372 | 1.403 | 1.256 | -0.147 (-0.293 to -0.008) | 0.772 | 0.744 | -0.029 (-0.090 to +0.025) |
| Observed low below 0 °C, station 1064324 | 732 | 1.703 | 1.549 | -0.154 (-0.240 to -0.073) | 1.325 | 1.316 | -0.008 (-0.053 to +0.036) |
| Observed low below 0 °C, station 1068134 | 784 | 1.657 | 1.578 | -0.078 (-0.124 to -0.032) | 1.415 | 1.387 | -0.028 (-0.066 to +0.009) |
| Observed low below 0 °C, station 1100031 | 308 | 1.259 | 1.196 | -0.063 (-0.124 to +0.002) | 1.159 | 1.157 | -0.002 (-0.085 to +0.085) |
| Observed low below 0 °C, station 1108395 | 224 | 1.718 | 1.385 | -0.333 (-0.515 to -0.176) | 0.949 | 0.878 | -0.071 (-0.125 to -0.025) |
| Observed low below 0 °C, station 1126146 | 797 | 2.301 | 2.091 | -0.210 (-0.314 to -0.106) | 1.413 | 1.367 | -0.046 (-0.094 to +0.001) |
| Observed low below 0 °C, station 1163781 | 820 | 2.013 | 1.910 | -0.103 (-0.177 to -0.031) | 1.584 | 1.540 | -0.044 (-0.089 to +0.003) |
| Observed low below 0 °C, station 1183001 | 1,375 | 2.185 | 2.170 | -0.015 (-0.059 to +0.028) | 1.887 | 1.774 | -0.113 (-0.180 to -0.046) |

### Highs within 2 °C

| Rows | Station-days | Live | Rule T1 | Change, points (95%) |
|---|---:|---:|---:|---|
| All leads, everything | 20,199 | 81.5% | 82.4% | +0.9 (+0.4 to +1.5) |
| Day 1 | 5,080 | 87.9% | 88.7% | +0.8 (+0.1 to +1.5) |
| Day 2 | 5,063 | 84.8% | 86.0% | +1.2 (+0.5 to +1.9) |
| Day 3 | 5,046 | 81.5% | 82.5% | +1.0 (+0.3 to +1.7) |
| Day 5 | 5,010 | 71.6% | 72.3% | +0.7 (-0.1 to +1.5) |
| All leads, held-back months | 6,424 | 79.8% | 80.6% | +0.8 (-0.4 to +2.1) |
| All leads, days with a low below 0 °C | 5,672 | 74.9% | 76.4% | +1.5 (+0.5 to +2.5) |
| All leads, held-back stations | 6,673 | 81.3% | 82.7% | +1.4 (+0.6 to +2.3) |

The app's Certainty formula (sigma = 1.25 x the consensus's own 60-day miss, times disagreement^0.25, at most 99%) stays honest when fed T1's own miss. On the 19,381 station-lead-days where both have a Certainty (80 weeks): live says 81.4% and 81.4% come true; T1 says 82.6% and 82.4% come true (said minus true +0.2 points, -1.4 to +2.0). Brier score 0.1375 to 0.1332, change -0.0044 (-0.0074 to -0.0012).

## Where the remaining miss sits (step 1)

The live method, all nine stations, all four leads. "Average error" is forecast minus observed: where its interval leaves zero, a correction has something to take.

- **Highs**: the miss is largest in winter, inland (1.53 to 1.68 °C at the three interior stations, 1126146, 1163781 and 1183001, against 0.90 to 0.98 at 1021830, 1026271 and 1108395 by the sea), when the sources disagree (0.88 °C in the calmest quarter, 1.79 in the most split) and on big day-to-day changes. The part with a sign: calm days run +0.26 °C too warm and windy days -0.27 too cold.
- **Lows**: clear nights +0.71 °C too warm, dry days +0.38, wet days -0.17 to -0.27 too cold, windy days -0.30. The live low is 0.62 °C too warm on nights that turn out below 0 °C, though on nights it forecast below 0 °C it is not (-0.14, interval through zero): part of that 0.62 is sorting by the outcome.
- **By station the average error is zero everywhere**: the habit fix does its job on the average, which is why only the kind of day is left.

Highs:

| Kind of day | Rows | Average miss, °C (95%) | Average error, forecast minus observed, °C (95%) |
|---|---:|---|---|
| **All** | 20,199 | 1.24 (1.18 to 1.31) | -0.00 (-0.12 to +0.13) |
| Season: Dec to Feb | 6,388 | 1.33 (1.23 to 1.44) | -0.02 (-0.26 to +0.22) |
| Season: Mar to May | 5,424 | 1.12 (1.02 to 1.23) | -0.11 (-0.24 to +0.02) |
| Season: Jun to Aug | 3,248 | 1.25 (1.17 to 1.33) | +0.12 (-0.07 to +0.33) |
| Season: Sep to Nov | 5,139 | 1.27 (1.13 to 1.46) | +0.06 (-0.21 to +0.40) |
| Cloud forecast (24 h mean, median source): under 30% | 2,581 | 1.37 (1.16 to 1.62) | +0.18 (-0.16 to +0.57) |
| Cloud forecast (24 h mean, median source): 30 to 70% | 6,265 | 1.28 (1.19 to 1.37) | -0.14 (-0.30 to +0.01) |
| Cloud forecast (24 h mean, median source): 70 to 90% | 5,904 | 1.25 (1.18 to 1.31) | -0.07 (-0.18 to +0.05) |
| Cloud forecast (24 h mean, median source): 90% or more | 5,449 | 1.15 (1.07 to 1.22) | +0.14 (+0.01 to +0.27) |
| Wind forecast (median source): under 4 km/h | 4,514 | 1.37 (1.27 to 1.49) | +0.26 (+0.04 to +0.48) |
| Wind forecast (median source): 4 to 7 | 8,584 | 1.30 (1.22 to 1.39) | +0.04 (-0.09 to +0.20) |
| Wind forecast (median source): 7 to 11 | 4,645 | 1.15 (1.08 to 1.21) | -0.20 (-0.31 to -0.09) |
| Wind forecast (median source): 11 km/h or more | 2,456 | 1.00 (0.92 to 1.09) | -0.27 (-0.39 to -0.15) |
| Rain forecast (median source): under 0.1 mm | 7,934 | 1.32 (1.21 to 1.45) | +0.09 (-0.12 to +0.32) |
| Rain forecast (median source): 0.1 to 1 mm | 3,389 | 1.31 (1.23 to 1.39) | -0.09 (-0.21 to +0.03) |
| Rain forecast (median source): 1 to 5 mm | 4,222 | 1.28 (1.20 to 1.38) | -0.02 (-0.15 to +0.11) |
| Rain forecast (median source): 5 mm or more | 4,654 | 1.04 (0.98 to 1.10) | -0.08 (-0.20 to +0.04) |
| Forecast change from the last observed day: cooling by over 4 °C | 2,799 | 1.44 (1.34 to 1.56) | +0.06 (-0.12 to +0.24) |
| Forecast change from the last observed day: cooling 1.5 to 4 °C | 3,789 | 1.17 (1.11 to 1.23) | -0.08 (-0.21 to +0.05) |
| Forecast change from the last observed day: within 1.5 °C | 6,804 | 1.11 (1.04 to 1.18) | -0.01 (-0.13 to +0.13) |
| Forecast change from the last observed day: warming 1.5 to 4 °C | 3,639 | 1.21 (1.13 to 1.29) | +0.07 (-0.07 to +0.22) |
| Forecast change from the last observed day: warming by over 4 °C | 2,860 | 1.53 (1.39 to 1.67) | -0.02 (-0.24 to +0.21) |
| Sources disagree (weighted spread): lowest quarter (under 0.69 °C) | 5,041 | 0.88 (0.83 to 0.93) | -0.14 (-0.22 to -0.05) |
| Sources disagree (weighted spread): second quarter | 5,042 | 1.05 (1.00 to 1.09) | -0.10 (-0.19 to -0.00) |
| Sources disagree (weighted spread): third quarter | 5,052 | 1.26 (1.19 to 1.34) | +0.01 (-0.13 to +0.17) |
| Sources disagree (weighted spread): highest quarter (over 1.35 °C) | 5,064 | 1.79 (1.68 to 1.91) | +0.21 (-0.00 to +0.44) |
| Station: 1021830 | 2,282 | 0.98 (0.89 to 1.07) | -0.03 (-0.18 to +0.13) |
| Station: 1026271 | 2,266 | 0.90 (0.82 to 0.99) | +0.04 (-0.10 to +0.18) |
| Station: 1064324 | 2,229 | 1.21 (1.11 to 1.32) | -0.03 (-0.23 to +0.16) |
| Station: 1068134 | 2,200 | 1.26 (1.17 to 1.37) | -0.02 (-0.22 to +0.20) |
| Station: 1100031 | 2,250 | 1.05 (0.99 to 1.11) | -0.01 (-0.14 to +0.12) |
| Station: 1108395 | 2,162 | 0.95 (0.88 to 1.02) | +0.04 (-0.09 to +0.17) |
| Station: 1126146 | 2,270 | 1.53 (1.39 to 1.68) | -0.01 (-0.29 to +0.27) |
| Station: 1163781 | 2,258 | 1.68 (1.51 to 1.86) | -0.01 (-0.30 to +0.28) |
| Station: 1183001 | 2,282 | 1.62 (1.46 to 1.80) | +0.01 (-0.25 to +0.28) |
| Days with an observed low below 0 °C | 5,672 | 1.46 (1.34 to 1.59) | +0.21 (-0.01 to +0.44) |
| Days with a live forecast low below 0 °C | 5,364 | 1.43 (1.32 to 1.55) | +0.11 (-0.11 to +0.33) |

Lows:

| Kind of day | Rows | Average miss, °C (95%) | Average error, forecast minus observed, °C (95%) |
|---|---:|---|---|
| **All** | 20,199 | 1.44 (1.37 to 1.50) | +0.02 (-0.09 to +0.14) |
| Season: Dec to Feb | 6,388 | 1.65 (1.57 to 1.73) | +0.02 (-0.22 to +0.26) |
| Season: Mar to May | 5,424 | 1.34 (1.26 to 1.43) | +0.15 (-0.02 to +0.33) |
| Season: Jun to Aug | 3,248 | 1.11 (1.02 to 1.20) | +0.16 (-0.04 to +0.38) |
| Season: Sep to Nov | 5,139 | 1.48 (1.38 to 1.59) | -0.19 (-0.42 to +0.08) |
| Cloud forecast (24 h mean, median source): under 30% | 2,581 | 1.57 (1.43 to 1.70) | +0.71 (+0.48 to +0.92) |
| Cloud forecast (24 h mean, median source): 30 to 70% | 6,265 | 1.54 (1.46 to 1.63) | +0.07 (-0.08 to +0.21) |
| Cloud forecast (24 h mean, median source): 70 to 90% | 5,904 | 1.45 (1.36 to 1.53) | -0.14 (-0.26 to -0.01) |
| Cloud forecast (24 h mean, median source): 90% or more | 5,449 | 1.23 (1.15 to 1.32) | -0.18 (-0.32 to -0.03) |
| Wind forecast (median source): under 4 km/h | 4,514 | 1.53 (1.43 to 1.64) | +0.21 (+0.02 to +0.40) |
| Wind forecast (median source): 4 to 7 | 8,584 | 1.44 (1.37 to 1.52) | +0.06 (-0.07 to +0.19) |
| Wind forecast (median source): 7 to 11 | 4,645 | 1.41 (1.34 to 1.47) | -0.05 (-0.18 to +0.08) |
| Wind forecast (median source): 11 km/h or more | 2,456 | 1.29 (1.21 to 1.37) | -0.30 (-0.45 to -0.16) |
| Rain forecast (median source): under 0.1 mm | 7,934 | 1.59 (1.50 to 1.69) | +0.38 (+0.21 to +0.54) |
| Rain forecast (median source): 0.1 to 1 mm | 3,389 | 1.61 (1.52 to 1.70) | -0.19 (-0.35 to -0.02) |
| Rain forecast (median source): 1 to 5 mm | 4,222 | 1.38 (1.31 to 1.46) | -0.27 (-0.39 to -0.14) |
| Rain forecast (median source): 5 mm or more | 4,654 | 1.09 (1.02 to 1.16) | -0.17 (-0.28 to -0.05) |
| Forecast change from the last observed day: cooling by over 4 °C | 2,682 | 1.79 (1.66 to 1.93) | -0.26 (-0.50 to -0.01) |
| Forecast change from the last observed day: cooling 1.5 to 4 °C | 4,046 | 1.37 (1.31 to 1.44) | -0.09 (-0.20 to +0.02) |
| Forecast change from the last observed day: within 1.5 °C | 6,680 | 1.28 (1.22 to 1.34) | +0.03 (-0.08 to +0.15) |
| Forecast change from the last observed day: warming 1.5 to 4 °C | 3,615 | 1.39 (1.30 to 1.49) | +0.21 (+0.04 to +0.39) |
| Forecast change from the last observed day: warming by over 4 °C | 2,868 | 1.63 (1.52 to 1.74) | +0.21 (-0.01 to +0.46) |
| Sources disagree (weighted spread): lowest quarter (under 0.78 °C) | 5,008 | 1.12 (1.07 to 1.18) | +0.02 (-0.09 to +0.13) |
| Sources disagree (weighted spread): second quarter | 5,051 | 1.29 (1.23 to 1.35) | +0.04 (-0.09 to +0.17) |
| Sources disagree (weighted spread): third quarter | 5,067 | 1.45 (1.39 to 1.51) | +0.08 (-0.06 to +0.22) |
| Sources disagree (weighted spread): highest quarter (over 1.49 °C) | 5,073 | 1.88 (1.78 to 1.98) | -0.04 (-0.26 to +0.17) |
| Station: 1021830 | 2,282 | 1.12 (1.05 to 1.19) | +0.01 (-0.13 to +0.15) |
| Station: 1026271 | 2,266 | 1.28 (1.20 to 1.37) | +0.03 (-0.14 to +0.19) |
| Station: 1064324 | 2,229 | 1.26 (1.15 to 1.39) | +0.02 (-0.18 to +0.24) |
| Station: 1068134 | 2,200 | 1.28 (1.17 to 1.39) | +0.02 (-0.18 to +0.20) |
| Station: 1100031 | 2,250 | 1.03 (0.96 to 1.09) | +0.03 (-0.11 to +0.18) |
| Station: 1108395 | 2,162 | 1.20 (1.11 to 1.29) | +0.06 (-0.11 to +0.23) |
| Station: 1126146 | 2,270 | 2.14 (2.00 to 2.29) | +0.02 (-0.32 to +0.35) |
| Station: 1163781 | 2,258 | 1.81 (1.68 to 1.93) | +0.07 (-0.21 to +0.36) |
| Station: 1183001 | 2,282 | 1.78 (1.59 to 1.98) | -0.05 (-0.32 to +0.23) |
| Days with an observed low below 0 °C | 5,672 | 1.88 (1.76 to 2.02) | +0.62 (+0.38 to +0.88) |
| Days with a live forecast low below 0 °C | 5,364 | 1.81 (1.69 to 1.94) | -0.14 (-0.37 to +0.10) |

After T1 the same cuts read: lows on clear nights +0.31 °C (+0.12 to +0.50), miss 1.57 to 1.35; lows on dry days +0.19 (+0.05 to +0.32), miss 1.59 to 1.48; highs on windy days -0.01 (-0.13 to +0.10), miss 1.00 to 0.93; highs on calm days +0.20 (-0.01 to +0.41), miss 1.37 to 1.33. So about half of the clear-night error is still there.

## What was tried, one change at a time

Development rows only: six stations, targets before 1 Nov 2025, 9,234 station-lead-days per variable in 57 weeks. Each line is that one change against the live method.

Habit window (live shares kept):

| Change, alone, against the live method | Highs, % (95%) | Lows, % (95%) | Lows on days below 0 °C, °C (95%) | Stations better (highs and lows) | Worst station, °C |
|---|---|---|---|---|---:|
| Habit: flat 45 days | -0.82 (-1.94 to +0.25) | -0.89 (-1.78 to +0.09) | -0.053 (-0.091 to -0.021) | 4 and 4 of 6 | +0.011 |
| Habit: flat 60 days | -0.82 (-2.12 to +0.53) | -0.67 (-1.95 to +0.65) | -0.058 (-0.102 to -0.019) | 4 and 5 of 6 | +0.027 |
| Habit: flat 90 days | -0.40 (-2.15 to +1.41) | +0.43 (-1.41 to +2.44) | -0.027 (-0.081 to +0.033) | 3 and 4 of 6 | +0.107 |
| Habit: flat 180 days | +1.70 (-0.64 to +4.14) | +2.47 (-0.04 to +4.98) | -0.002 (-0.107 to +0.092) | 1 and 3 of 6 | +0.214 |
| Habit: faded, half-life 10 days | -0.95 (-1.81 to -0.01) | -1.05 (-1.94 to -0.20) | -0.018 (-0.045 to +0.010) | 5 and 4 of 6 | +0.006 |
| Habit: faded, half-life 15 days | -1.33 (-2.01 to -0.65) | -1.24 (-1.97 to -0.50) | -0.035 (-0.057 to -0.012) | 6 and 6 of 6 | -0.001 |
| Habit: faded, half-life 20 days | -1.41 (-2.33 to -0.50) | -1.20 (-2.13 to -0.27) | -0.043 (-0.070 to -0.014) | 6 and 5 of 6 | +0.002 |
| Habit: faded, half-life 25 days | -1.36 (-2.52 to -0.17) | -1.07 (-2.20 to +0.09) | -0.044 (-0.077 to -0.009) | 6 and 5 of 6 | +0.016 |
| Habit: faded, half-life 30 days | -1.21 (-2.56 to +0.16) | -0.89 (-2.19 to +0.44) | -0.043 (-0.082 to -0.002) | 5 and 5 of 6 | +0.030 |
| Habit: faded, half-life 40 days | -0.85 (-2.44 to +0.80) | -0.48 (-2.05 to +1.11) | -0.038 (-0.087 to +0.012) | 4 and 5 of 6 | +0.056 |
| Habit: half 30-day, half 90-day | -1.04 (-2.01 to -0.06) | -0.56 (-1.51 to +0.43) | -0.033 (-0.064 to -0.001) | 6 and 5 of 6 | +0.028 |
| Habit: 0.8 of the 30-day fix | +0.03 (-0.85 to +0.99) | -0.14 (-1.28 to +1.02) | +0.044 (+0.014 to +0.087) | 2 and 5 of 6 | +0.034 |
| Habit: 0.5 of the 30-day fix | +3.20 (+0.70 to +6.01) | +3.45 (+0.73 to +6.30) | +0.143 (+0.067 to +0.255) | 2 and 2 of 6 | +0.275 |
| Habit: faded 20 days, shares rebuilt from its own misses | -1.43 (-2.39 to -0.50) | -1.22 (-2.23 to -0.19) | -0.040 (-0.068 to -0.011) | 6 and 5 of 6 | +0.001 |

- A longer flat window does not help and 180 days hurts. The fix is not too strong either: keeping 0.8 of it is level and worse on freezing nights, keeping 0.5 is worse everywhere.
- Fading by age helps at half-lives of 15 to 25 days; 20 was taken. Rebuilding the shares from the faded misses adds nothing, so the live shares stay.

Corrections of the consensus's own miss, and the other ideas:

| Change, alone, against the live method | Highs, % (95%) | Lows, % (95%) | Lows on days below 0 °C, °C (95%) | Stations better (highs and lows) | Worst station, °C |
|---|---|---|---|---|---:|
| Raw cloud, constant, 90-day window, pooled and station | +1.96 (+1.03 to +2.95) | -0.58 (-2.25 to +1.08) | +0.019 (-0.041 to +0.066) | 0 and 3 of 6 | +0.048 |
| Raw cloud, constant, all days, pooled only | +0.64 (+0.21 to +1.12) | -1.02 (-2.33 to +0.32) | +0.013 (-0.026 to +0.048) | 1 and 4 of 6 | +0.017 |
| Raw cloud, wind, humidity, rain, change, constant, 90-day window | +2.29 (+0.94 to +3.80) | -1.09 (-3.12 to +0.97) | -0.014 (-0.087 to +0.056) | 1 and 4 of 6 | +0.042 |
| Raw cloud, wind, humidity, rain, change, constant, 365-day window | +1.18 (+0.03 to +2.46) | -2.12 (-4.37 to +0.07) | -0.015 (-0.088 to +0.054) | 1 and 4 of 6 | +0.025 |
| Season terms (cos, sin of the day of year), all days | +1.63 (+0.51 to +2.77) | +1.84 (+0.78 to +2.97) | +0.042 (-0.003 to +0.097) | 1 and 1 of 6 | +0.046 |
| Carry-over: latest known day 1 miss, all days, pooled | +0.00 (-0.71 to +0.68) | -0.01 (-0.64 to +0.66) | +0.033 (+0.008 to +0.060) | 2 and 3 of 6 | +0.011 |
| Carry-over: latest three known day 1 misses, all days, pooled | +0.28 (-0.70 to +1.28) | +0.06 (-0.69 to +0.82) | +0.033 (+0.006 to +0.064) | 3 and 3 of 6 | +0.019 |
| Quantile mapping of the consensus, last 90 days | +15.51 (+12.09 to +19.13) | +12.20 (+8.97 to +15.59) | +0.187 (+0.050 to +0.310) | 0 and 0 of 6 | +0.320 |
| Quantile mapping of the consensus, last 365 days | +9.50 (+6.54 to +12.63) | +9.20 (+6.25 to +12.27) | +0.252 (+0.129 to +0.371) | 0 and 0 of 6 | +0.252 |
| Analog days: the 20 most alike earlier days at the station | +0.61 (-0.67 to +1.90) | +0.30 (-1.71 to +2.21) | +0.061 (-0.019 to +0.120) | 2 and 3 of 6 | +0.035 |
| Analog days: the 50 most alike earlier days at the station | +0.12 (-0.52 to +0.79) | -0.98 (-2.05 to +0.05) | -0.021 (-0.052 to -0.002) | 2 and 3 of 6 | +0.017 |
| Script, step B on the live 30-day habit (no step A) | -0.67 (-1.33 to -0.00) | -3.33 (-4.84 to -1.81) | -0.057 (-0.100 to -0.011) | 3 and 6 of 6 | +0.010 |

- **Raw values with a constant fail for highs**: the slopes learned in one season are wrong in the next. Taking each value against its own recent average (step B's form) is what makes it safe.
- **Carry-over fails**: the latest known miss says nothing more once the habit is in. **Season terms, analog days and quantile mapping fail**; quantile mapping badly.
- Step B on the live 30-day habit, without step A, passes for lows but not for highs on these rows (3 of 6 stations).

Building the rule on the faded habit (experiment code; the script's own numbers in bold differ in the second decimal because it fades by age in days, not by count of known days):

| Change, alone, against the live method | Highs, % (95%) | Lows, % (95%) | Lows on days below 0 °C, °C (95%) | Stations better (highs and lows) | Worst station, °C |
|---|---|---|---|---|---:|
| Faded habit, then weather-day correction: cloud | -1.33 (-2.33 to -0.31) | -2.82 (-3.99 to -1.65) | -0.056 (-0.097 to -0.018) | 6 and 6 of 6 | -0.001 |
| Faded habit, then weather-day correction: cloud, wind | -1.61 (-2.65 to -0.57) | -2.97 (-4.17 to -1.78) | -0.060 (-0.103 to -0.022) | 6 and 5 of 6 | +0.001 |
| Faded habit, then weather-day correction: cloud, wind, rain | -1.56 (-2.62 to -0.49) | -3.18 (-4.39 to -1.99) | -0.055 (-0.096 to -0.018) | 6 and 6 of 6 | -0.004 |
| Faded habit, then weather-day correction: cloud, wind, humidity, rain, change | -1.79 (-2.94 to -0.60) | -4.73 (-6.41 to -3.03) | -0.101 (-0.146 to -0.051) | 6 and 6 of 6 | -0.000 |
| Faded habit, then weather-day correction: the six (cloud, wind, humidity, rain, change, disagreement) | -2.03 (-3.16 to -0.86) | -4.43 (-6.20 to -2.62) | -0.106 (-0.151 to -0.058) | 6 and 6 of 6 | -0.004 |
| Faded habit, then weather-day correction: the six plus the latest known day 1 miss | -2.15 (-3.24 to -1.02) | -4.28 (-6.10 to -2.46) | -0.098 (-0.145 to -0.050) | 6 and 6 of 6 | -0.004 |
| **Script, step A alone** | -1.47 (-2.29 to -0.65) | -1.26 (-2.14 to -0.36) | -0.043 (-0.070 to -0.017) | 6 and 6 of 6 | -0.001 |
| **Script, rule T1 (steps A and B)** | -2.13 (-3.19 to -1.00) | -4.44 (-6.17 to -2.69) | -0.105 (-0.147 to -0.060) | 6 and 6 of 6 | -0.006 |

The six values are the brief's own list (cloud, wind, humidity, rain, day-to-day change) plus the sources' disagreement. Adding the latest known miss on top changes nothing worth having, so it is left out.

One finding outside the brief, on a live extra that is not in the baseline:

| Change, alone, against the live method | Highs, % (95%) | Lows, % (95%) | Lows on days below 0 °C, °C (95%) | Stations better (highs and lows) | Worst station, °C |
|---|---|---|---|---|---:|
| Live extra: half the cooling on lows | +0.00 (+0.00 to +0.00) | +3.77 (+1.04 to +6.63) | +0.171 (+0.096 to +0.286) | 0 and 2 of 6 | +0.279 |

On all nine stations half the cooling makes lows 2.25% worse than the plain live rule (+0.44 to +4.11) and freezing nights 0.116 °C worse (+0.077 to +0.162); its own test compared it with the plain average (ALGORITHM.md, 20 Dec 2026), before rule R1 existed. Worth a new test.

## Tests

- **Same baseline as live.** The script's rebuild of the live method equals `live/consensus.py` (`temperature_consensus(..., joint=True)`) on all 41,038 values, largest difference 0.0 °C; a test repeats this against `wxc.consensus`. Tomorrow's high 1.033 °C and day 5 1.583 °C match the brief.
- **No look-ahead, proved.** For a forecast for day D at lead L the script uses target days up to D - L - 1 and, of day D, only its own forecasts. Tests: (1) every observation from the issue day on and every other forecast for the issue day or later is replaced by nonsense, and the forecast must not move; (2) cutting the data off after a day changes nothing before it; (3) the edge is tight: changing the observation of day D - L - 1 does move day D. On the real data, six issue days, 432 forecasts: largest change 0.0000000013 °C, which is rounding in the live guardrail loop.
- **Rolling origin.** Every target day is forecast from earlier days only. The blocks before Nov 2025 include the six development stations, whose rows chose the settings; the three from Nov 2025 on are held back:

| Target days | Rows | Highs, % (95%) | Lows, % (95%) | Stations better (highs, lows) |
|---|---:|---|---|---|
| Oct to Dec 2024 | 3,015 | -1.44 (-3.19 to +0.42) | -2.42 (-4.30 to -0.53) | 8 and 7 of 9 |
| Jan to Mar 2025 | 3,200 | -2.90 (-4.47 to -1.16) | -5.50 (-7.39 to -3.56) | 5 and 8 of 9 |
| Apr to Jun 2025 | 3,212 | -0.47 (-2.30 to +1.55) | -6.21 (-9.44 to -2.77) | 6 and 7 of 9 |
| Jul to Sep 2025 | 3,244 | -4.13 (-5.88 to -2.48) | -6.77 (-10.24 to -2.87) | 9 and 8 of 9 |
| Oct to Dec 2025 | 3,284 | -5.22 (-7.31 to -3.13) | -4.86 (-7.80 to -1.55) | 9 and 8 of 9 |
| Jan to Mar 2026 | 3,176 | -5.79 (-8.92 to -2.08) | -5.48 (-7.50 to -2.96) | 9 and 9 of 9 |
| Apr 2026 | 1,068 | +4.80 (+0.10 to +11.02) | -7.49 (-13.86 to -1.49) | 3 and 6 of 9 |
| Apr 2025 alone | 1,056 | +4.04 (+1.79 to +6.38) | -7.30 (-12.36 to -2.14) | 3 and 6 of 9 |
| May to Dec 2025 (the hidden months, a year earlier) | 8,684 | -4.15 (-5.32 to -2.99) | -5.65 (-7.71 to -3.50) | 9 and 9 of 9 |

May to Dec 2025 is shown because the hidden months are May to Dec; it is not held back.

- **Stations and other checks:**

| Check | Rows | Highs, % (95%) | Lows, % (95%) | Stations better (highs, lows) | Worst station, °C | Lows on days below 0 °C, °C (95%) |
|---|---:|---|---|---|---:|---|
| Stations 1021830, 1068134, 1126146 left out of the pooled slopes (development stations among them) | 6,752 | -2.93 (-4.49 to -1.39) | -4.02 (-5.66 to -2.34) | 3 and 3 of 3 | -0.004 | -0.119 (-0.168 to -0.073) |
| Stations 1026271, 1100031, 1163781 left out of the pooled slopes (development stations among them) | 6,774 | -2.37 (-3.43 to -1.24) | -4.68 (-6.20 to -3.19) | 3 and 3 of 3 | -0.018 | -0.102 (-0.152 to -0.053) |
| Stations 1064324, 1108395, 1183001 left out of the pooled slopes (the held-back three) | 6,673 | -3.65 (-5.18 to -2.06) | -6.30 (-7.71 to -4.85) | 3 and 3 of 3 | -0.014 | -0.090 (-0.125 to -0.054) |
| The three held-back stations given alone | 6,673 | -3.56 (-5.21 to -1.89) | -5.57 (-6.87 to -4.23) | 3 and 3 of 3 | -0.014 | -0.075 (-0.108 to -0.041) |
| Only data from 1 Aug 2025 given, nine stations, scored from 1 Nov 2025 | 6,424 | -3.49 (-5.89 to -0.74) | -4.05 (-5.90 to -2.15) | 9 and 8 of 9 | +0.043 | -0.089 (-0.147 to -0.032) |
| Not the rule: pooled slopes only, no station offsets, held-back stations | 6,673 | -1.25 (-2.32 to -0.15) | -2.94 (-4.29 to -1.55) | 3 and 2 of 3 | +0.064 | -0.041 (-0.080 to +0.001) |
| Not the rule: step B on the live 30-day habit (no step A), everything | 20,199 | -1.96 (-2.68 to -1.23) | -4.28 (-5.41 to -3.16) | 8 and 8 of 9 | +0.004 | -0.065 (-0.095 to -0.034) |
| Not the rule: step B without step A, held-back months | 6,424 | -3.23 (-4.78 to -1.41) | -5.27 (-7.17 to -3.35) | 9 and 7 of 9 | +0.012 | -0.075 (-0.132 to -0.021) |
| Step A alone, everything | 20,199 | -1.06 (-1.67 to -0.43) | -0.93 (-1.63 to -0.19) | 9 and 8 of 9 | +0.040 | -0.038 (-0.057 to -0.019) |
| Live extra, not in the baseline: half the cooling on lows, everything | 20,199 | +0.00 (+0.00 to +0.00) | +2.25 (+0.44 to +4.11) | 0 and 3 of 9 | +0.197 | +0.116 (+0.077 to +0.162) |
| Rule T1 against the live method with half the cooling on lows, everything | 20,199 | -3.10 (-4.15 to -2.01) | -7.34 (-9.48 to -5.21) | 9 and 9 of 9 | -0.007 | -0.223 (-0.281 to -0.170) |

- **Step A alone** against the live method, same five tests as the main table:

| Test | Highs, % (95%) | Lows, % (95%) | Stations better (highs, lows) | Worst station, °C | Lows on days below 0 °C, °C (95%) | All marks met |
|---|---|---|---|---:|---|---|
| Development: six stations, targets before 1 Nov 2025 (settings chosen here) | -1.47 (-2.29 to -0.65) | -1.26 (-2.14 to -0.36) | 6 and 6 of 6 | -0.001 | -0.043 (-0.070 to -0.017) | yes |
| Held-back months: nine stations, 1 Nov 2025 to 30 Apr 2026 | -0.83 (-2.14 to +0.46) | +0.25 (-1.15 to +1.77) | 6 and 7 of 9 | +0.128 | -0.033 (-0.065 to -0.003) | no |
| Held-back stations (1064324, 1108395, 1183001), all days, pooled slopes from the six others only | -0.52 (-1.38 to +0.35) | -1.64 (-2.61 to -0.67) | 3 and 3 of 3 | -0.000 | -0.044 (-0.070 to -0.016) | no |
| Held-back stations in held-back months | -0.42 (-2.11 to +1.32) | -0.76 (-2.29 to +0.84) | 1 and 2 of 3 | +0.010 | -0.045 (-0.079 to -0.004) | no |
| Everything: nine stations, Oct 2024 to Apr 2026 | -1.06 (-1.67 to -0.43) | -0.93 (-1.63 to -0.19) | 9 and 8 of 9 | +0.040 | -0.038 (-0.057 to -0.019) | no |

## Limits

- **April highs** are worse in both Aprils; Apr to Jun 2025 as a whole is level (-0.47%, -2.30 to +1.55). I did not try a fix: it would have been tuned on held-back rows. The hidden months start in May.
- **One year.** The data hold one summer and one full spring. The held-back months are a winter half-year, so the held-back proof is for winter; summer rests on rolling-origin rows that include development stations.
- **The split was not perfectly clean.** The step 1 tables were printed on all nine stations and all days before the split was used. The list of values in step B is the brief's, the settings came from development rows only.
- **Baseline.** As the brief says: `temperature_consensus` with `joint=True`. The valley easing at Kitimat and half the cooling are not in it. T1 was not tested with the valley easing, which compares the raw and the habit-fixed low; that needs its own test before T1 could be used there.
- **New stations.** Until a station has a record the output is the live method (10 known days for the faded habit, 200 pooled station-days for step B). Given alone, the three held-back stations still gain (table above).
- **Not wired in.** `score.py` and `publish.py` are untouched. Days 4, 6 and 7 are not in the attachment and are untested.
- **"Nights below 0 °C"** is read as days whose observed low is below 0 °C, scored for lows and for highs.

## Reproduce

```sh
uv run pytest -q tests/test_weather_correction.py
uv run python backend/scripts/weather_correction.py forecasts.csv.gz truth.csv.gz --report
uv run python backend/scripts/weather_correction.py forecasts.csv.gz truth.csv.gz --out predictions.csv
```

Python 3.12, numpy and pandas only, no network, about 8 seconds for the nine stations. No Open-Meteo, ECCC or NOAA call was made for this work.

## Appendix: the note written before any held-back row was scored

```text
Development rows used so far: stations 1021830, 1026271, 1068134, 1100031, 1126146, 1163781, targets before 1 Nov 2025.
Held back until the script is final: stations 1064324, 1108395, 1183001 (every third by id) and every target from 1 Nov 2025.
Honest limit: the step 1 diagnostic tables (where the miss sits) were printed on all nine stations and all days before the split was used.
Rule T1, two steps on top of the live method (30-day habit fix, rule R1 weights, 2% and 35% limits):
A. Faded habit: each source's habit is the average of its misses known at issue time, each day weighing 0.5^(age / 20 days), in place of the flat 30 days.
   The live weights are kept as they are.
B. Weather-day correction of what is left: per variable and lead, ridge of the step A consensus's miss on six values known at issue time:
   cloud, wind, humidity, log(1 + rain) (each the median of the sources, minus its own faded 20-day average at that station and lead),
   the forecast change from the last observed day, and the sources' disagreement minus its faded average.
   Scales 30 %, 4 km/h, 13 %, 1, 4 C, 1 C; clipped at 3 scaled units. No constant term. All earlier days. One pooled set of slopes
   (penalty 300) plus each station's own offsets from them (penalty 300). At least 200 pooled rows. Correction capped at 1.5 C.
Tests to run once: (1) targets from 1 Nov 2025, nine stations; (2) the three held-back stations, slopes pooled from the six others only;
(3) everything. Marks as the hidden test: 1% or more closer on highs and on lows with the 95% whole-week interval below zero,
three quarters of stations better, none worse by over 0.05 C, days with a low below 0 C not worse.
Fri Dec 25 16:55:00 UTC 2026
```

The experiment scripts behind the "what was tried" tables are in `weather_correction_experiments.tar.gz` (not part of the rule; they read the attachment from `../kin/`).
