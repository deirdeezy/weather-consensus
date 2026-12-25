# Rule C1: a small trained correction on top of rule T1

25 Dec 2026. Development data only: nine BC stations, nine sources, days 1, 2, 3 and 5, target days 1 Sep 2024 to 30 Apr 2026. Research only, nothing here changes the app. Every accuracy figure below was printed by a script in this work, with its row count and a 95% interval from whole weeks drawn again (10,000 draws in the main tables, 1,000 to 4,000 in the comparison tables, as marked). No weather service was called.

## Answer first

**One rule is frozen: C1.** It adds to rule T1 the average of two small learners that forecast T1's leftover miss: scikit-learn boosted trees and a 16-unit neural network written in numpy. 52 inputs, the same for every station, no station identity. The correction is limited to 1.0 °C. Both learners are refitted at each month end on days already past (walk-forward snapshots). Libraries: numpy, pandas, scikit-learn. LightGBM and PyTorch are not needed.

| Test on the nine stations, target days 1 Jul 2025 to 30 Apr 2026, 10,772 station-lead-days, 44 weeks | Highs: T1 to C1, °C | Change against T1 (95%) | Lows: T1 to C1, °C | Change against T1 (95%) | Stations better (highs, lows) | Worst station (highs, lows), °C |
|---|---|---|---|---|---|---|
| A. Rolling monthly retraining, the station's own past days in training | 1.282 to 1.223 | -4.53% (-6.01 to -3.09) | 1.363 to 1.321 | -3.10% (-4.25 to -1.86) | 9 of 9, 9 of 9 | -0.019, -0.006 |
| C. Station kept out of `fit()`, then handed to `predict()` (how the hidden test would run it) | 1.288 to 1.226 | -4.84% (-6.35 to -3.38) | 1.368 to 1.319 | -3.57% (-4.81 to -2.27) | 9 of 9, 9 of 9 | -0.029, -0.011 |
| E. Station left out for good: snapshots never see any of its days | 1.282 to 1.245 | -2.88% (-4.52 to -1.34) | 1.363 to 1.337 | -1.91% (-3.05 to -0.76) | 8 of 9, 8 of 9 | +0.008, +0.014 |

Against the live method on the same rows, test A: highs 1.337 to 1.223 °C, -8.50% (-10.98 to -6.10); lows 1.447 to 1.321 °C, -8.72% (-10.97 to -6.28). Days with a low below 0 °C (2,824 rows), against T1: highs -0.081 (-0.126 to -0.036) °C, lows -0.068 (-0.093 to -0.041) °C.

The pass marks of the hidden test, applied to these development runs (each cell: highs, lows):

| Run | Rows | 2% or more below T1 | Interval below zero | Better at 3 of 4 stations or more | No station worse by over 0.05 °C | Days with a low below 0 °C not worse, °C | All marks |
|---|---:|---|---|---|---|---|---|
| A, days from 1 Jul 2025 | 10,772 | -4.53%, -3.10%: yes, yes | yes, yes | 9 and 9 of 9: yes | -0.019, -0.006: yes | -0.081, -0.068: yes | all met |
| A, every day with a T1 forecast | 20,199 | -2.80%, -1.42%: yes, **no** | yes, yes | 9 and 9 of 9: yes | -0.012, -0.003: yes | -0.040, -0.034: yes | not all |
| C, days from 1 Jul 2025 | 10,772 | -4.84%, -3.57%: yes, yes | yes, yes | 9 and 9 of 9: yes | -0.029, -0.011: yes | -0.084, -0.076: yes | all met |
| C, every day with a T1 forecast | 20,199 | -2.95%, -1.72%: yes, **no** | yes, yes | 9 and 9 of 9: yes | -0.015, -0.006: yes | -0.042, -0.038: yes | not all |
| E, days from 1 Jul 2025 | 10,772 | -2.88%, -1.91%: yes, **no** | yes, yes | 8 and 8 of 9: yes | +0.008, +0.014: yes | -0.070, -0.046: yes | not all |

What this means, plainly:

1. **With the monthly retraining the app would run anyway, C1 meets every pass mark on the development days from July 2025** (runs A and C in the table of marks).
2. **A station nobody has seen gains less from day one** (run E: highs -2.88%, lows -1.91%, intervals both below zero). The rest comes once its own days enter the monthly retraining. Run E misses the 2% mark for lows, so C1 is not safe on that mark if a station is never allowed into the retraining.
3. **C1 does nothing until a snapshot exists.** A snapshot needs 6,000 rows over 210 days, so on these data the first one is dated 30 Apr 2025 and every forecast before early May 2025 is exactly T1. Scored on every day with a T1 forecast (20,199 rows, 83 weeks) the same runs give highs -2.80% (-3.81 to -1.84) and lows -1.42% (-2.22 to -0.66) for A, and highs -2.95% (-3.99 to -1.95) and lows -1.72% (-2.57 to -0.91) for C. **Lows then miss the 2% mark.** If the hidden test scores unseen stations from September 2024 and stops in April 2026, expect the same; if it runs to December 2026 the T1-only months weigh less, but that was not measured here.
4. **Every setting was chosen on these same days**, after about 70 scored variants. The intervals do not allow for that choice. The hidden test is the only clean number.
5. **More history buys more.** With the last 6 months only, the gain was 2.6% and 1.5%; with 12 months 4.4% and 2.7%; no levelling off is visible (section 5).
6. **One defect was found and fixed late.** The look-ahead test on real stations failed on its first run: 358 of 4,581 forecasts issued before the cut-off moved, by up to 0.034 °C (three stations, the small learners the tests use). The inputs had moved by less than 1e-7 °C: the live method's weight limits in `weather_correction.py` repeat until the whole table has settled to 1e-9, and the trees turned that dust into a different split. Inputs are now rounded to six decimals and the test passes. Runs A, C and E, the spread tables, the timings and section 7 were run again on the fixed script. **Sections 2 and 5, the learning curves and the table of things that did not help were run before the fix and not repeated**; on run A the fix moved highs from -4.53% to -4.53% and lows from -3.19% to -3.10%.

## 1. first_look.py checked

Run unchanged except for loading the two csv files (`work/first_look_audit.py`). It reproduces its own figures exactly: 10,772 values, highs 1.282 to 1.242 °C, -3.05% (-4.52 to -1.44); lows 1.363 to 1.333 °C, -2.23% (-3.58 to -0.74) against T1.

**Look-ahead: none found.** Test: every observation from 10 Oct 2025 on was changed (noise of 5 °C) and every forecast issued after that day was shifted, then the whole script was run again. Of 3,771 forecasts issued on or before that day, 0 moved (largest difference 1.5e-10 °C), for highs and for lows. The training cut (target days up to 7 days before the month starts) is one day more cautious than needed for lead 5.

Mistakes and weak points, none of which changes its headline much:

1. **Station identity goes in as an ordinal number** (`st`, the category code). The codes follow the sorted list of whatever stations are loaded, so on other stations they mean something else. Dropping it changes nothing measurable: highs -2.98% (-4.42 to -1.46), lows -2.40% (-3.71 to -1.00).
2. **Each source enters as raw value minus T1.** That carries each source's local lean, which is station identity by the back door. C1 uses each source after its own faded habit instead. The effect of this alone was not measured.
3. **It cannot forecast a day that has no observation yet.** Rows are built by an inner join with the truth table, so a future day has no row. Fine for scoring, a blocker for use.
4. **A silent hold-out.** scikit-learn's `early_stopping="auto"` switches on above 10,000 training rows and sets a random 10% aside. All 200 rounds were used in every month, so nothing stopped early, but from the second month on (10,307 rows) the model trained on 90% of its rows. C1 sets `early_stopping=False`.
5. **No limit on the correction.** Largest: 1.67 °C for a high, 1.70 °C for a low.
6. **Season (sine and cosine of the day of year) on 20 months of data** cannot be told from a trend. Without station code and season: highs -3.06% (-4.15 to -1.99), lows -3.31% (-4.55 to -2.02). Also without the T1 value itself: -3.29% (-4.59 to -2.03) and -1.95% (-3.14 to -0.71). All within each other's intervals.
7. **The T1 temperature itself is an input.** Trees cannot go beyond the range they saw, so a much colder place would get the correction of the coldest BC days.
8. One dead line (`q=X.apply(lambda a:0,axis=1)`) that only costs time.
9. "One untuned setting" is fair: 200 rounds, and more rounds or leaves change the result by less than its interval (section 2).

## 2. Designs compared

Run before the rounding fix (see the answer, point 6), except the last line. All on T1's leftover miss, the same inputs (66 at this stage), the same monthly snapshots, the same 10,772 rows. "Own days in" = all nine stations in each snapshot (days already past). "Three left out" = three groups of three stations, each predicted from the other six, none of its own days. Change against T1 in %, 95% interval, 1,000 draws of whole weeks.

| Design | Highs, own days in | Lows, own days in | Highs, three left out | Lows, three left out |
|---|---|---|---|---|
| Boosted trees, scikit-learn, absolute error, 200 rounds (first_look's setting) | -3.55 (-4.87 to -2.17) | -2.39 (-3.58 to -1.22) | -2.45 (-3.87 to -1.02) | -1.19 (-2.27 to -0.18) |
| Boosted trees, scikit-learn, 400 rounds | -3.89 (-5.37 to -2.30) | -2.80 (-4.18 to -1.38) | not run (one left out: -2.00, -1.10) | |
| Boosted trees, LightGBM, absolute error, 200 rounds | -3.73 (-5.05 to -2.31) | -2.52 (-3.63 to -1.40) | not run | not run |
| Boosted trees, LightGBM, Huber, 400 rounds | -4.29 (-5.72 to -2.69) | -2.80 (-4.08 to -1.55) | not run | not run |
| Linear: ridge per lead, penalty 3,000 | -3.03 (-4.24 to -1.81) | -1.16 (-1.90 to -0.31) | -2.34 (-3.41 to -1.26) | -0.60 (-1.36 to +0.30) |
| Linear: ridge per lead, penalty 100 | -2.27 (-4.20 to -0.30) | -0.34 (-1.64 to +1.12) | +0.87 (-1.15 to +2.94) | +3.35 (+1.45 to +5.41) |
| Neural network, 16 units, CRPS loss, weight decay 0.03, 5 members, no station input | -4.29 (-5.81 to -2.74) | -2.19 (-3.33 to -0.96) | -2.75 (-4.49 to -0.90) | -1.02 (-2.26 to +0.25) |
| The same with a learned 2-number station vector (Rasp and Lerch's design) | -4.29 (-5.81 to -2.72) | -2.27 (-3.40 to -1.04) | -2.70 (-4.43 to -0.83) | -1.01 (-2.26 to +0.25) |
| Neural network, 32 units, weight decay 0.001, 30 epochs | not run | not run | +10.24 (+7.42 to +13.00) | +9.30 (+6.37 to +12.34) |
| Average of trees (400 rounds) and network, limit 1.0 °C | -4.61 (-6.09 to -3.24) | -3.14 (-4.29 to -1.94) | one left out: -3.02 (-4.61 to -1.46) | one left out: -1.74 (-2.84 to -0.67) |
| **C1 as frozen: the same average on 52 inputs (after the rounding fix, 10,000 draws)** | **-4.53 (-6.01 to -3.09)** | **-3.10 (-4.25 to -1.86)** | one left out: **-2.88 (-4.52 to -1.34)** | one left out: **-1.91 (-3.05 to -0.76)** |

What the table says:

- **Trees and the network find different things** (their corrections correlate 0.71 for highs and 0.59 for lows) and the average beats both. That is why C1 is the average.
- **LightGBM is not clearly better than scikit-learn**: 0.18 points on highs and 0.13 on lows at the same setting, far inside the intervals. The Huber variant is 0.40 points better on highs and equal on lows at 400 rounds, still inside the intervals. C1 stays on scikit-learn.
- **PyTorch is not needed**: the network is 16 units and trains in numpy in about a second per snapshot and variable.
- **A station vector adds nothing** here, at trained stations or left-out ones (where it is zero by construction).
- **The linear model matches the trees on highs and does little for lows.**
- **The network is touchy.** With weak regularisation it is 10% worse than T1 at left-out stations. The frozen setting sits where both tests agree, and the limit of 1.0 °C and the average with the trees guard the rest.
- Tree settings barely matter: 200, 400 or 800 rounds, 6, 12 or 24 leaves, leaf size 30, 80 or 200, squared or absolute loss all land between -3.5% and -4.2% for highs and -2.1% and -2.9% for lows (own days in).

Which inputs carry the gain (trees, three left out): without the sources' own distances from the consensus, highs fall to -1.27% (-2.48 to +0.12); without the forecast weather, to -1.08% (-2.62 to +0.55) and lows to -0.72% (-1.66 to +0.21). T1's own recent misses add nothing for the trees but do for the network (without them its highs are 0.009 °C worse, 0.003 to 0.017), so they stay in.

## 3. Stations never seen

No design uses station identity. The inputs are only what a new station has from its first weeks: its forecasts, and T1's and each source's recent record there.

**Three tests, each stricter about time than about place** (a snapshot never sees a day after D - L - 1, at any station):

| Test, 1 Jul 2025 to 30 Apr 2026, against T1 | Rows | Highs, °C | Highs, % (95%) | Lows, °C | Lows, % (95%) | Better (highs, lows) | Worst (highs, lows), °C | Cold days (highs, lows), °C |
|---|---:|---|---|---|---|---|---|---|
| E. One station left out for good, eight teach | 10,772 | 1.282 to 1.245 | -2.88 (-4.52 to -1.34) | 1.363 to 1.337 | -1.91 (-3.05 to -0.76) | 8 of 9, 8 of 9 | +0.008, +0.014 | -0.070 (-0.113 to -0.027), -0.046 (-0.071 to -0.020) |
| Three stations left out for good, six teach (run before the rounding fix, 2,000 draws) | 10,673 | 1.280 to 1.239 | -3.20 (-4.86 to -1.66) | 1.366 to 1.338 | -2.10 (-3.17 to -0.98) | 8 of 9, 8 of 9 | +0.012, +0.010 | -0.067 (-0.112 to -0.024), -0.042 (-0.068 to -0.016) |
| C. Station kept out of `fit()`, then handed to `predict()`: its own past days join the monthly snapshots | 10,772 | 1.288 to 1.226 | -4.84 (-6.35 to -3.38) | 1.368 to 1.319 | -3.57 (-4.81 to -2.27) | 9 of 9, 9 of 9 | -0.029, -0.011 | -0.084 (-0.131 to -0.037), -0.076 (-0.102 to -0.047) |

Against the live method, test E: highs 1.337 to 1.245 °C, -6.91% (-9.49 to -4.46); lows 1.447 to 1.337 °C, -7.60% (-9.84 to -5.19). Test C: -8.32% (-10.72 to -5.97) and -8.87% (-11.00 to -6.50).

In test C the base is T1 rebuilt for that one station alone, which is why its "before" differs slightly from test E (1.288 against 1.282).

**How a new station's gain grows with its own record.** Three groups of three stations; the other six teach with all their past days, and the station adds only its own last m months (`work/curve_own.py`, 10,673 rows, 2,000 draws):

| Own months in training | Rows | Highs, % (95%) | Lows, % (95%) | Stations better (highs, lows) | Worst station (highs, lows), °C |
|---|---:|---|---|---|---|
| 0 | 10,673 | -3.20 (-4.86 to -1.66) | -2.10 (-3.17 to -0.98) | 8, 8 | +0.012, +0.010 |
| 1 | 10,673 | -3.87 (-5.31 to -2.48) | -2.32 (-3.44 to -1.17) | 8, 8 | +0.007, +0.001 |
| 3 | 10,772 | -3.90 (-5.34 to -2.54) | -2.60 (-3.71 to -1.52) | 9, 9 | -0.001, -0.010 |
| 6 | 10,772 | -3.84 (-5.24 to -2.49) | -2.51 (-3.63 to -1.44) | 9, 9 | -0.003, -0.017 |
| all of them | not finished | | | | |

Run before the rounding fix. With six teaching stations the first snapshot (31 May 2025) has too few rows unless the station's own days add to them, which is why the first two lines have 99 rows fewer. The line with all of the station's own months was stopped for time; test C is the nearest finished figure. One month of its own days already lifts highs from 3.2% to 3.9%; lows climb more slowly.

**Elevation, latitude, distance to the coast.** `predict(model, forecasts, truth)` is not handed a station table, so C1 cannot use them as delivered. To see whether they would help, the three were added as inputs (distance to the sea computed offline from the Natural Earth 1:50m coastline: 0.7 km for Vancouver airport to 553 km for Fort St John) and the two main tests repeated (`work/static.py`):

**Not finished.** The run was stopped to free the machine for the reruns after the look-ahead fix, before it printed a result. Nothing is claimed either way. With nine stations, three fixed numbers per station can also act as station identity, so a real answer needs many more stations than these.


## 4. Size, speed, fall-back, limit

Measured on a 2-core cloud machine, one thread, with another job running beside it (`work/full.py`). **Not measured on an Apple M4**, so no figure is claimed for that machine.

| What | Measured |
|---|---|
| `fit()` on nine stations, 607 days (T1, inputs, one snapshot) | 17.1 s |
| `predict()` walk-forward on the same data (T1, inputs, every monthly snapshot refitted) | 74.1 s |
| One held-out station: `fit()` on eight, then `predict()` | 14 to 21 s, then 66 to 94 s |
| Applying a stored snapshot to one day (nine stations, four leads, 36 rows) | 9.6 ms |
| One station, 250 days of history, `predict(..., refit=False)` end to end, T1 rebuilt | 0.87 s |
| `predict(..., refit=False)` on all nine stations and 607 days | 9.6 s |
| One snapshot, pickled | 1.41 MB |
| The model with its training rows, pickled | 15.45 MB |
| Peak memory | 316 MB |

So training is far under 10 minutes and a forecast from a stored snapshot is under a second. That second is almost all rule T1 rebuilding its own history; with T1's state kept from the nightly job only the milliseconds of the snapshot remain.

**Fall-back to T1**, row by row, written into `predict()` and tested:

1. No model, or an object that is not a C1 model: T1 for every row.
2. No snapshot dated on or before D - L - 1 (the first months of an archive): T1.
3. Fewer than 3 sources that day: T1.
4. Any input more than 25% of its training range outside that range: T1. Inside that margin the input is held at the edge of what was seen. In the test window this sent 15 of 10,944 highs and 18 of 10,944 lows back to T1.
5. A learner returns a value that is not finite: T1.
6. Where T1 itself has no value, C1 has none.

When a row falls back, high and low are exactly T1's and the spread comes from the live Certainty rule on the forecast's own record.

**Limit:** the learned correction is held to +/- 1.0 °C (T1's own weather step is held to 1.5 °C). On an earlier variant of the same average the limit cost 0.1 point on highs and nothing on lows (-4.72% without, -4.61% with; lows -3.17% and -3.14%); a limit of 0.5 °C cost 0.7 and 0.4 points. Without a limit the largest correction was 2.54 °C for a high and 1.57 °C for a low; 99% were under 1.21 and 1.00 °C.

## 5. Learning curves: what more data would buy

All of this section was run before the rounding fix and not repeated.

**By months of history** (all nine stations; each monthly snapshot sees only the last m months before its date; same 10,772 test rows; second pair of columns is the 5,360 rows from December 2025 on, where a full 12 months exist behind every snapshot; `work/curve_months.py`, 2,000 draws):

| History | Training rows per snapshot | Highs, % | Lows, % | Stations better (highs, lows) | Highs, Dec to Apr, % | Lows, Dec to Apr, % |
|---|---|---|---|---|---|---|
| 1 month | 1,088 to 1,116 | -0.37 (-2.16 to +1.76) | +1.50 (-0.23 to +3.20) | 5, 1 | +0.04 (-2.86 to +3.20) | +1.73 (-0.17 to +3.72) |
| 2 months | 2,088 to 2,204 | -0.77 (-3.02 to +1.59) | +0.80 (-0.74 to +2.34) | 6, 2 | -0.06 (-3.66 to +3.96) | +1.17 (-0.34 to +2.68) |
| 3 months | 3,176 to 3,284 | -1.71 (-3.41 to -0.13) | -0.47 (-1.85 to +0.82) | 6, 6 | -1.17 (-3.67 to +1.20) | +0.35 (-1.13 to +1.81) |
| 6 months | 6,408 to 6,528 | -2.55 (-4.21 to -0.88) | -1.53 (-2.86 to -0.30) | 9, 7 | -2.28 (-5.05 to +0.61) | -0.89 (-2.34 to +0.48) |
| 9 months | 8,371 to 9,772 | -2.66 (-4.14 to -1.33) | -2.21 (-3.41 to -1.05) | 9, 9 | -2.62 (-4.93 to -0.29) | -2.19 (-3.46 to -0.82) |
| 12 months | 8,371 to 12,940 | -4.41 (-5.94 to -2.88) | -2.72 (-3.78 to -1.62) | 9, 9 | -5.42 (-7.75 to -3.06) | -3.04 (-4.09 to -1.98) |
| All (7 to 18 months) | 8,371 to 19,131 | -4.53 (-6.00 to -3.05) | -3.19 (-4.28 to -2.05) | 9, 9 | -5.59 (-7.79 to -3.46) | -3.86 (-4.99 to -2.76) |

**By stations** (the predicted station gives none of its days; n of the other eight teach, chosen evenly round the list, with all their past days; `work/curve_stations.py`, 2,000 draws; the 8-station line is test E, 4,000 draws):

| Stations teaching | Highs, % | Lows, % | Stations better (highs, lows) | Worst station (highs, lows), °C |
|---|---|---|---|---|
| 1 | -0.10 (-1.33 to +1.16) | +2.43 (+0.88 to +3.95) | 5, 1 | +0.081, +0.091 |
| 2 | -1.34 (-2.81 to +0.08) | +0.21 (-1.09 to +1.48) | 5, 6 | +0.026, +0.076 |
| 4 | -2.55 (-4.12 to -1.08) | -1.31 (-2.51 to -0.15) | 8, 7 | +0.010, +0.031 |
| 6 | -2.83 (-4.51 to -1.24) | -1.96 (-3.13 to -0.78) | 8, 8 | +0.020, +0.009 |
| 8 | -2.94 (-4.52 to -1.39) | -1.90 (-3.03 to -0.78) | 8, 8 | +0.011, +0.012 |

What the curves say:

1. **Months matter more than stations.** From 4 to 8 teaching stations the gain at an unseen station moves from 2.6% to 2.9% (highs) and 1.3% to 1.9% (lows) and is flat from 6. From 6 to 12 months of history it moves from 2.6% to 4.4% and from 1.5% to 2.7%, and the full record is better again, most of all in winter (December to April: 5.6% and 3.9%).
2. **The jump between 9 and 12 months** is what a first full year of seasons buys. The archive holds one winter and a half; a second full year is the cheapest thing that would help, and the curve gives no sign of having flattened. How much it would add cannot be read off these data and is not guessed here.
3. **Below about six months, or with one or two teaching stations, the correction is not worth using**: lows get worse (one teaching station: +2.4%, interval above zero). This is why a snapshot needs 6,000 rows over 210 days.
4. **Snapshots fitted on less than that were also scored directly** (`work/early.py`, monthly snapshots from October 2024 with no minimum): on target days January to June 2025 (6,412 rows, 27 weeks) highs -2.50% (-4.13 to -0.79) but lows +0.47% (-0.88 to +1.87), 4 of 9 stations better and one 0.113 °C worse. Highs could start earlier than lows; C1 keeps one threshold for both to stay simple.

## 6. Spread, CRPS and the "within 2 °C" chance

The network gives a spread with its mean. `predict()` returns that spread scaled by the station's own recent record of the final forecast, so the chance of landing within 2 °C is `2 * Phi(2 / sd) - 1` (`chance_within`). Against the live Certainty rule (1.25 x the forecast's own 60-day average miss x (disagreement / usual) ^ 0.25), same rows, 1 Jul 2025 to 30 Apr 2026, all nine stations in training, 44 weeks:

| Forecast and spread | Rows | CRPS, °C | Brier, within 2 °C | Said | Came true | 80% interval holds |
|---|---:|---:|---:|---:|---:|---:|
| Highs: live method, live Certainty rule | 10,757 | 0.9640 | 0.1517 | 78.7% | 79.1% | 80.1% |
| Highs: T1, live Certainty rule | 10,757 | 0.9271 | 0.1468 | 80.5% | 80.3% | 79.7% |
| Highs: C1, live Certainty rule | 10,757 | 0.8873 | 0.1397 | 82.2% | 81.7% | 79.8% |
| Highs: C1, the network's spread unscaled | 10,757 | 0.8848 | 0.1374 | 87.0% | 81.7% | 76.0% |
| Highs: **C1, its own spread (what the script returns)** | 10,757 | 0.8816 | 0.1343 | 80.8% | 81.7% | 81.9% |
| Lows: live method, live Certainty rule | 10,754 | 1.0201 | 0.1696 | 76.6% | 74.6% | 77.7% |
| Lows: T1, live Certainty rule | 10,754 | 0.9631 | 0.1573 | 78.9% | 77.2% | 78.0% |
| Lows: C1, live Certainty rule | 10,754 | 0.9363 | 0.1503 | 80.0% | 78.6% | 78.7% |
| Lows: C1, the network's spread unscaled | 10,754 | 0.9388 | 0.1529 | 81.8% | 78.6% | 77.3% |
| Lows: **C1, its own spread (what the script returns)** | 10,754 | 0.9325 | 0.1480 | 79.9% | 78.6% | 78.8% |

- C1 with its own spread against T1 with the rule: CRPS for highs -0.0455 (-0.0608 to -0.0312) °C, -4.90%; for lows -0.0306 (-0.0427 to -0.0185) °C, -3.18%. Brier -0.0125 (-0.0178 to -0.0072) and -0.0094 (-0.0140 to -0.0048).
- **Most of that is the better forecast, not the better spread.** The spread itself, against the live rule on the same C1 forecast: CRPS -0.0057 (-0.0102 to -0.0014) °C for highs and -0.0037 (-0.0062 to -0.0013) °C for lows; Brier -0.0055 (-0.0090 to -0.0021) and -0.0023 (-0.0041 to -0.0004). Real, and small.
- **The network's spread alone, for highs, says 87.0% and comes true 81.7%.** The scaling by the station's own record is what makes it honest; without it the live rule is the better choice.
- With a station kept out of `fit()` and then predicted (10,772 rows): highs CRPS 0.9336 (T1, rule) to 0.8869, -5.00% (-0.0624 to -0.0322 °C); lows 0.9713 to 0.9365, -3.59% (-0.0480 to -0.0219 °C); said 80.8% and 79.9%, came true 81.5% and 78.3%.

How honest the chance is, by what was said (days, mean said, came true), all nine stations in training:

| Said | Highs, T1 with the rule | Highs, C1 own spread | Lows, T1 with the rule | Lows, C1 own spread |
|---|---|---|---|---|
| under 50% | 292: 45%, 53% | 465: 43%, 49% | 548: 45%, 47% | 452: 44%, 50% |
| 50 to 60% | 791: 56%, 59% | 683: 55%, 60% | 940: 56%, 55% | 890: 56%, 52% |
| 60 to 70% | 1,355: 65%, 69% | 1,203: 65%, 68% | 1,416: 65%, 64% | 1,385: 65%, 63% |
| 70 to 80% | 1,990: 75%, 76% | 1,995: 75%, 78% | 1,947: 75%, 72% | 1,855: 75%, 74% |
| 80 to 90% | 3,088: 85%, 84% | 2,723: 85%, 85% | 2,736: 85%, 86% | 2,597: 85%, 85% |
| 90% and more | 3,241: 95%, 92% | 3,688: 95%, 94% | 3,167: 95%, 91% | 3,575: 95%, 92% |

Largest gap between said and came true in any band: C1's own spread 6 points for highs and 6 for lows; T1 with the rule 8 and 4.

## 7. Before and after, in full

From the frozen script after the rounding fix, 10,000 draws of whole weeks. Stations: 1021830 Comox, 1026271 Port Hardy, 1064324 Kitimat, 1068134 Terrace airport, 1100031 Abbotsford, 1108395 Vancouver airport, 1126146 Penticton, 1163781 Kamloops, 1183001 Fort St John.

**A. Rolling test, all nine stations in the monthly retraining, target days 1 Jul 2025 to 30 Apr 2026**

| Rows | Station-lead-days | Before, °C | C1, °C | Change, °C (95%) | Change, % (95%) |
|---|---:|---:|---:|---|---|
| **Highs against rule T1** | 10,772 | 1.282 | 1.223 | -0.058 (-0.079 to -0.039) | -4.53% (-6.01 to -3.09) |
| High, day 1 | 2,693 | 1.046 | 0.973 | -0.072 (-0.093 to -0.053) | -6.92% (-8.61 to -5.17) |
| High, day 2 | 2,693 | 1.155 | 1.088 | -0.067 (-0.090 to -0.045) | -5.80% (-7.57 to -3.94) |
| High, day 3 | 2,693 | 1.284 | 1.226 | -0.058 (-0.081 to -0.036) | -4.51% (-6.21 to -2.87) |
| High, day 5 | 2,693 | 1.642 | 1.607 | -0.035 (-0.066 to -0.006) | -2.13% (-3.95 to -0.35) |
| Highs on days with a low below 0 °C, against rule T1 | 2,824 | 1.502 | 1.422 | -0.081 (-0.126 to -0.036) | -5.38% (-7.89 to -2.54) |
| **Lows against rule T1** | 10,772 | 1.363 | 1.321 | -0.042 (-0.059 to -0.025) | -3.10% (-4.25 to -1.86) |
| Low, day 1 | 2,693 | 1.139 | 1.110 | -0.029 (-0.048 to -0.011) | -2.59% (-4.11 to -1.01) |
| Low, day 2 | 2,693 | 1.248 | 1.210 | -0.037 (-0.058 to -0.016) | -3.00% (-4.57 to -1.36) |
| Low, day 3 | 2,693 | 1.360 | 1.314 | -0.047 (-0.069 to -0.025) | -3.45% (-4.90 to -1.92) |
| Low, day 5 | 2,693 | 1.705 | 1.650 | -0.055 (-0.075 to -0.035) | -3.22% (-4.30 to -2.12) |
| Lows on days with a low below 0 °C, against rule T1 | 2,824 | 1.817 | 1.749 | -0.068 (-0.093 to -0.041) | -3.73% (-5.02 to -2.28) |
| **Highs against the live method** | 10,772 | 1.337 | 1.223 | -0.114 (-0.150 to -0.079) | -8.50% (-10.98 to -6.10) |
| Highs on days with a low below 0 °C, against the live method | 2,824 | 1.578 | 1.422 | -0.157 (-0.227 to -0.080) | -9.94% (-13.54 to -5.34) |
| **Lows against the live method** | 10,772 | 1.447 | 1.321 | -0.126 (-0.163 to -0.088) | -8.72% (-10.97 to -6.28) |
| Lows on days with a low below 0 °C, against the live method | 2,824 | 1.922 | 1.749 | -0.173 (-0.241 to -0.102) | -9.01% (-11.88 to -5.59) |

| Station | Rows | High: T1 | C1 | Change | Low: T1 | C1 | Change |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1021830 | 1,216 | 1.040 | 0.992 | -0.048 | 1.109 | 1.079 | -0.030 |
| 1026271 | 1,200 | 0.955 | 0.909 | -0.046 | 1.172 | 1.166 | -0.006 |
| 1064324 | 1,204 | 1.259 | 1.191 | -0.068 | 1.120 | 1.025 | -0.095 |
| 1068134 | 1,180 | 1.278 | 1.210 | -0.068 | 1.236 | 1.185 | -0.051 |
| 1100031 | 1,204 | 1.046 | 1.015 | -0.031 | 1.012 | 0.982 | -0.030 |
| 1108395 | 1,140 | 0.957 | 0.938 | -0.019 | 1.059 | 1.011 | -0.048 |
| 1126146 | 1,208 | 1.571 | 1.464 | -0.106 | 2.043 | 2.006 | -0.037 |
| 1163781 | 1,204 | 1.823 | 1.730 | -0.093 | 1.749 | 1.701 | -0.048 |
| 1183001 | 1,216 | 1.585 | 1.544 | -0.042 | 1.745 | 1.710 | -0.035 |

Stations better: highs 9 of 9, lows 9 of 9. Worst station: highs -0.019 °C, lows -0.006 °C. 44 weeks.

**B. The same run, every day that has a T1 forecast (C1 equals T1 until the first snapshot, 30 Apr 2025)**

| Rows | Station-lead-days | Before, °C | C1, °C | Change, °C (95%) | Change, % (95%) |
|---|---:|---:|---:|---|---|
| **Highs against rule T1** | 20,199 | 1.206 | 1.172 | -0.034 (-0.047 to -0.022) | -2.80% (-3.81 to -1.84) |
| High, day 1 | 5,080 | 0.993 | 0.950 | -0.043 (-0.057 to -0.030) | -4.32% (-5.58 to -3.12) |
| High, day 2 | 5,063 | 1.086 | 1.048 | -0.038 (-0.053 to -0.024) | -3.50% (-4.77 to -2.23) |
| High, day 3 | 5,046 | 1.199 | 1.168 | -0.031 (-0.046 to -0.017) | -2.59% (-3.75 to -1.47) |
| High, day 5 | 5,010 | 1.550 | 1.527 | -0.023 (-0.041 to -0.006) | -1.49% (-2.59 to -0.37) |
| Highs on days with a low below 0 °C, against rule T1 | 5,672 | 1.407 | 1.366 | -0.040 (-0.068 to -0.016) | -2.87% (-4.69 to -1.15) |
| **Lows against rule T1** | 20,199 | 1.360 | 1.341 | -0.019 (-0.031 to -0.009) | -1.42% (-2.22 to -0.66) |
| Low, day 1 | 5,080 | 1.159 | 1.145 | -0.014 (-0.025 to -0.004) | -1.21% (-2.15 to -0.32) |
| Low, day 2 | 5,063 | 1.243 | 1.225 | -0.018 (-0.030 to -0.006) | -1.43% (-2.42 to -0.46) |
| Low, day 3 | 5,046 | 1.346 | 1.325 | -0.021 (-0.035 to -0.008) | -1.56% (-2.54 to -0.58) |
| Low, day 5 | 5,010 | 1.697 | 1.672 | -0.025 (-0.038 to -0.012) | -1.45% (-2.22 to -0.72) |
| Lows on days with a low below 0 °C, against rule T1 | 5,672 | 1.773 | 1.739 | -0.034 (-0.051 to -0.018) | -1.93% (-2.87 to -1.00) |
| **Highs against the live method** | 20,199 | 1.244 | 1.172 | -0.072 (-0.095 to -0.051) | -5.82% (-7.47 to -4.21) |
| Highs on days with a low below 0 °C, against the live method | 5,672 | 1.460 | 1.366 | -0.093 (-0.138 to -0.050) | -6.39% (-9.06 to -3.56) |
| **Lows against the live method** | 20,199 | 1.436 | 1.341 | -0.095 (-0.119 to -0.071) | -6.60% (-8.16 to -5.02) |
| Lows on days with a low below 0 °C, against the live method | 5,672 | 1.880 | 1.739 | -0.141 (-0.181 to -0.102) | -7.51% (-9.33 to -5.56) |

| Station | Rows | High: T1 | C1 | Change | Low: T1 | C1 | Change |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1021830 | 2,282 | 0.944 | 0.919 | -0.024 | 1.110 | 1.101 | -0.009 |
| 1026271 | 2,266 | 0.871 | 0.843 | -0.028 | 1.213 | 1.204 | -0.009 |
| 1064324 | 2,229 | 1.187 | 1.149 | -0.039 | 1.149 | 1.093 | -0.056 |
| 1068134 | 2,200 | 1.247 | 1.202 | -0.045 | 1.220 | 1.193 | -0.027 |
| 1100031 | 2,250 | 1.030 | 1.012 | -0.018 | 1.005 | 1.002 | -0.003 |
| 1108395 | 2,162 | 0.926 | 0.914 | -0.012 | 1.052 | 1.034 | -0.018 |
| 1126146 | 2,270 | 1.469 | 1.412 | -0.057 | 2.004 | 1.990 | -0.014 |
| 1163781 | 2,258 | 1.641 | 1.583 | -0.058 | 1.696 | 1.676 | -0.020 |
| 1183001 | 2,282 | 1.523 | 1.498 | -0.024 | 1.767 | 1.749 | -0.018 |

Stations better: highs 9 of 9, lows 9 of 9. Worst station: highs -0.012 °C, lows -0.003 °C. 83 weeks.

**C. Station kept out of fit() and then given to predict(), target days 1 Jul 2025 to 30 Apr 2026**

| Rows | Station-lead-days | Before, °C | C1, °C | Change, °C (95%) | Change, % (95%) |
|---|---:|---:|---:|---|---|
| **Highs against rule T1** | 10,772 | 1.288 | 1.226 | -0.062 (-0.084 to -0.043) | -4.84% (-6.35 to -3.38) |
| High, day 1 | 2,693 | 1.054 | 0.977 | -0.078 (-0.098 to -0.057) | -7.35% (-9.10 to -5.59) |
| High, day 2 | 2,693 | 1.161 | 1.090 | -0.071 (-0.094 to -0.049) | -6.14% (-7.88 to -4.36) |
| High, day 3 | 2,693 | 1.290 | 1.227 | -0.062 (-0.086 to -0.040) | -4.84% (-6.59 to -3.19) |
| High, day 5 | 2,693 | 1.647 | 1.609 | -0.038 (-0.070 to -0.008) | -2.31% (-4.13 to -0.49) |
| Highs on days with a low below 0 °C, against rule T1 | 2,824 | 1.510 | 1.426 | -0.084 (-0.131 to -0.037) | -5.54% (-8.17 to -2.57) |
| **Lows against rule T1** | 10,772 | 1.368 | 1.319 | -0.049 (-0.067 to -0.030) | -3.57% (-4.81 to -2.27) |
| Low, day 1 | 2,693 | 1.145 | 1.108 | -0.036 (-0.054 to -0.018) | -3.16% (-4.70 to -1.58) |
| Low, day 2 | 2,693 | 1.250 | 1.206 | -0.045 (-0.067 to -0.022) | -3.58% (-5.24 to -1.83) |
| Low, day 3 | 2,693 | 1.366 | 1.312 | -0.054 (-0.078 to -0.031) | -3.96% (-5.54 to -2.34) |
| Low, day 5 | 2,693 | 1.710 | 1.649 | -0.060 (-0.082 to -0.039) | -3.52% (-4.69 to -2.33) |
| Lows on days with a low below 0 °C, against rule T1 | 2,824 | 1.814 | 1.739 | -0.076 (-0.102 to -0.047) | -4.17% (-5.59 to -2.60) |
| **Highs against the live method** | 10,772 | 1.337 | 1.226 | -0.111 (-0.146 to -0.078) | -8.32% (-10.72 to -5.97) |
| Highs on days with a low below 0 °C, against the live method | 2,824 | 1.578 | 1.426 | -0.152 (-0.221 to -0.076) | -9.65% (-13.21 to -5.14) |
| **Lows against the live method** | 10,772 | 1.447 | 1.319 | -0.128 (-0.164 to -0.091) | -8.87% (-11.00 to -6.50) |
| Lows on days with a low below 0 °C, against the live method | 2,824 | 1.922 | 1.739 | -0.183 (-0.250 to -0.114) | -9.55% (-12.29 to -6.27) |

| Station | Rows | High: T1 | C1 | Change | Low: T1 | C1 | Change |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1021830 | 1,216 | 1.045 | 0.987 | -0.058 | 1.104 | 1.078 | -0.026 |
| 1026271 | 1,200 | 0.959 | 0.911 | -0.048 | 1.182 | 1.171 | -0.011 |
| 1064324 | 1,204 | 1.269 | 1.197 | -0.072 | 1.138 | 1.029 | -0.109 |
| 1068134 | 1,180 | 1.283 | 1.206 | -0.076 | 1.252 | 1.192 | -0.059 |
| 1100031 | 1,204 | 1.056 | 1.019 | -0.037 | 1.005 | 0.976 | -0.029 |
| 1108395 | 1,140 | 0.972 | 0.943 | -0.029 | 1.068 | 1.012 | -0.056 |
| 1126146 | 1,208 | 1.578 | 1.469 | -0.108 | 2.047 | 2.006 | -0.041 |
| 1163781 | 1,204 | 1.834 | 1.733 | -0.102 | 1.760 | 1.699 | -0.060 |
| 1183001 | 1,216 | 1.581 | 1.550 | -0.031 | 1.731 | 1.682 | -0.049 |

Stations better: highs 9 of 9, lows 9 of 9. Worst station: highs -0.029 °C, lows -0.011 °C. 44 weeks.

**D. The same run, every day that has a T1 forecast**

| Rows | Station-lead-days | Before, °C | C1, °C | Change, °C (95%) | Change, % (95%) |
|---|---:|---:|---:|---|---|
| **Highs against rule T1** | 20,199 | 1.213 | 1.178 | -0.036 (-0.049 to -0.023) | -2.95% (-3.99 to -1.95) |
| High, day 1 | 5,080 | 1.005 | 0.959 | -0.045 (-0.060 to -0.032) | -4.52% (-5.82 to -3.28) |
| High, day 2 | 5,063 | 1.095 | 1.055 | -0.040 (-0.055 to -0.026) | -3.66% (-4.94 to -2.40) |
| High, day 3 | 5,046 | 1.208 | 1.175 | -0.033 (-0.048 to -0.019) | -2.76% (-3.94 to -1.63) |
| High, day 5 | 5,010 | 1.550 | 1.526 | -0.024 (-0.042 to -0.006) | -1.56% (-2.70 to -0.40) |
| Highs on days with a low below 0 °C, against rule T1 | 5,672 | 1.421 | 1.380 | -0.042 (-0.071 to -0.016) | -2.94% (-4.81 to -1.14) |
| **Lows against rule T1** | 20,199 | 1.381 | 1.358 | -0.024 (-0.036 to -0.012) | -1.72% (-2.57 to -0.91) |
| Low, day 1 | 5,080 | 1.186 | 1.168 | -0.017 (-0.029 to -0.006) | -1.47% (-2.43 to -0.55) |
| Low, day 2 | 5,063 | 1.261 | 1.238 | -0.023 (-0.036 to -0.010) | -1.84% (-2.88 to -0.84) |
| Low, day 3 | 5,046 | 1.364 | 1.337 | -0.027 (-0.042 to -0.013) | -1.99% (-3.01 to -0.99) |
| Low, day 5 | 5,010 | 1.719 | 1.691 | -0.028 (-0.042 to -0.014) | -1.61% (-2.43 to -0.83) |
| Lows on days with a low below 0 °C, against rule T1 | 5,672 | 1.805 | 1.767 | -0.038 (-0.057 to -0.020) | -2.11% (-3.14 to -1.12) |
| **Highs against the live method** | 20,199 | 1.244 | 1.178 | -0.066 (-0.089 to -0.046) | -5.34% (-7.00 to -3.73) |
| Highs on days with a low below 0 °C, against the live method | 5,672 | 1.460 | 1.380 | -0.080 (-0.125 to -0.037) | -5.47% (-8.18 to -2.66) |
| **Lows against the live method** | 20,199 | 1.436 | 1.358 | -0.078 (-0.103 to -0.054) | -5.44% (-7.06 to -3.84) |
| Lows on days with a low below 0 °C, against the live method | 5,672 | 1.880 | 1.767 | -0.113 (-0.155 to -0.073) | -6.02% (-8.00 to -3.95) |

| Station | Rows | High: T1 | C1 | Change | Low: T1 | C1 | Change |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1021830 | 2,282 | 0.945 | 0.916 | -0.029 | 1.109 | 1.103 | -0.006 |
| 1026271 | 2,266 | 0.872 | 0.842 | -0.030 | 1.233 | 1.222 | -0.011 |
| 1064324 | 2,229 | 1.198 | 1.156 | -0.042 | 1.176 | 1.111 | -0.065 |
| 1068134 | 2,200 | 1.248 | 1.197 | -0.051 | 1.244 | 1.212 | -0.032 |
| 1100031 | 2,250 | 1.029 | 1.008 | -0.022 | 1.002 | 0.997 | -0.006 |
| 1108395 | 2,162 | 0.936 | 0.920 | -0.015 | 1.098 | 1.068 | -0.030 |
| 1126146 | 2,270 | 1.470 | 1.415 | -0.055 | 2.060 | 2.047 | -0.013 |
| 1163781 | 2,258 | 1.647 | 1.589 | -0.058 | 1.725 | 1.699 | -0.026 |
| 1183001 | 2,282 | 1.563 | 1.543 | -0.019 | 1.760 | 1.734 | -0.026 |

Stations better: highs 9 of 9, lows 9 of 9. Worst station: highs -0.015 °C, lows -0.006 °C. 83 weeks.

## 8. What did not help (say it plainly)

| Tried | Result against T1 (own days in, then three left out, unless said) | Verdict |
|---|---|---|
| T1's recent misses alone (trees) | highs +0.29% (-0.86 to +1.53), lows +0.59% (-0.17 to +1.43); left out +0.40%, +0.87% (+0.20 to +1.59) | Worse than T1. T1's habit already holds what the record knows. |
| T1's recent misses alone (ridge) | highs -0.43% (-1.45 to +0.54), lows -0.17% (-0.94 to +0.71) | Nothing |
| Season (sine and cosine of the day of year) added | highs -3.22%, lows -2.32% (base -3.55%, -2.39%); left out -2.33%, -1.05% (base -2.45%, -1.19%) | Nothing, left out |
| The T1 temperature itself added | highs -3.65%, lows -2.70%; left out -2.35%, -1.45% | Inside the noise, and unsafe outside the range seen. Left out |
| Dew point gap (from humidity and the forecast mean) | highs -3.71%, lows -2.49%; left out -2.62%, -1.22% | Nothing |
| The day before and after from runs already issued | highs -3.60%, lows -2.60%; left out -2.43%, -1.27% | Nothing |
| Recent forecast snow and rain | highs -3.68%, lows -2.22%; left out -2.36%, -1.25% | Nothing |
| Recent observed temperature (20-day mean, 5-day lows) | highs -3.64%, lows -2.55%; left out -2.41%, -1.41% | Nothing |
| Later-lead T1 for the same day (forecast revisions) | without them: highs -3.65%, lows -2.53%; left out -2.45%, -1.08% | Nothing. Left out |
| Station fingerprints (usual wind, humidity, daily range, T1's usual miss) | without them: highs -3.58%, lows -2.61%; left out -2.17%, -1.49% | Nothing. Left out, which also keeps station identity out by the back door |
| A learned station vector in the network | highs -4.29% with and without; lows -2.27% and -2.19% | Nothing |
| LightGBM in place of scikit-learn | 0.18 and 0.13 points at the same setting | Not clearly better |
| A weakly regularised network | +10.24% and +9.30% at left-out stations | Harmful |
| Ridge with a light penalty (100) | +0.87% and +3.35% at left-out stations | Harmful |
| The network's spread without the station's own scaling | highs: says 87.0%, comes true 81.6% | Too confident |
| Elevation, latitude, distance to the coast | see section 3 | Not finished, no result |
| One or two teaching stations, or under six months of history | section 5 | Not worth using |

All tree figures in this table are the 200-round setting on the 66-input stage, 1,000 draws; the intervals of the single lines are about +/- 1.3 points, so "nothing" means no difference that could be told from noise.

## 9. How to run it, and how the hidden test should call it

```python
import pandas as pd, sys
sys.path.insert(0, "backend/scripts")
from trained_correction import fit, predict, chance_within

model = fit(dev_forecasts, dev_truth, until="2026-04-30")      # the nine known stations
out = predict(model, hidden_forecasts, hidden_truth)           # station, date, lead, high, low, sd_high, sd_low
out["within_2C"] = chance_within(out["sd_high"])
```

- `predict()` rebuilds T1 and the live method for the stations it is given with `weather_correction.run`, the same call the scorer uses, and refits the monthly snapshots walk-forward from the training rows kept in `model` plus the given stations' own days already past. Nothing is read from disk and nothing from the network.
- For the app: run `fit()` once a month on everything, keep the model, and call `predict(model, forecasts, truth, refit=False)`, which applies the stored snapshot. It gives the same numbers as the walk-forward run for the days that snapshot serves (tested).
- Tests: `uv run pytest tests/test_trained_correction.py`. 16 tests: last full run printed "16 passed in 113.88s (0:01:53)".

**The look-ahead proof** (`test_no_look_ahead_made_up_data`, `test_no_look_ahead_real_stations`): every observation from a day K on is changed, every forecast issued after K is changed, and the model is fitted again on the changed data. No high, low or spread issued on or before K may move by 1e-5 °C. They do not, while later rows move by more than 0.1 °C. `test_the_test_can_fail` shows the same check catching a real leak. `test_snapshot_is_never_newer_than_the_issue_eve` records which snapshot serves which rows. The tolerance is not zero because the live method's own weight limits repeat until the whole table has settled to 1e-9, so later rows can shift T1 at earlier ones by about that much; that is in `weather_correction.py` and was left alone. C1 rounds its inputs to six decimals so that its learners cannot turn that dust into a different answer (the defect described in the answer, point 6).

## 10. Limits, and what was not done

- **Chosen on the test days.** Inputs, the two learners, their settings, the limit and the snapshot threshold were all picked on the same July 2025 to April 2026 rows. No part of the development data was kept back from that choice.
- **One winter and a half, nine stations, all in BC.** Nothing here says how C1 behaves in a prairie cold snap or at a station far from these nine. The range check sends such rows to T1, which protects against harm but not against no gain.
- **The early months.** Before the first snapshot C1 is T1. Scored from the first T1 day, lows gain 1.4% to 1.7% on these data, under the 2% mark.
- **Not measured on an Apple M4.** Times are from a 2-core cloud machine.
- **Not run:** leave-one-station-out for LightGBM, for the linear model and for the tree settings (three-left-out or own-days-in only); PyTorch (the numpy network made it unnecessary); a spread from the trees (quantile loss); per-lead models; the learning curve of a new station's own months with eight teaching stations (run with six); any test on the hidden stations or on days after 30 Apr 2026. **Started and not finished:** the test of elevation, latitude and distance to the coast as inputs, and the last line of the new station's own-months curve. **Not repeated after the rounding fix:** sections 2, 5 and 8.
- **Against the live extras.** The live method here is the one `weather_correction.py` rebuilds (habit fix, record weights, rule R1, limits). Valley easing and half cooling of lows are per-place switches and are not in it.
- The 15 MB model is mostly the stored training rows, kept so that `predict()` can refit walk-forward. A snapshot alone is 1.4 MB.

## Sources

- Rasp, S. and Lerch, S. (2018), Neural networks for postprocessing ensemble weather forecasts, Monthly Weather Review 146: https://doi.org/10.1175/MWR-D-18-0187.1 (the network design: mean and spread trained on the CRPS, station vectors). No figure from the paper is used here.
- Gneiting, T., Raftery, A. E., Westveld, A. H. and Goldman, T. (2005), Calibrated probabilistic forecasting using ensemble model output statistics and minimum CRPS estimation, Monthly Weather Review 133: https://doi.org/10.1175/MWR2904.1 (the closed-form CRPS of a normal forecast).
- scikit-learn, HistGradientBoostingRegressor (the `early_stopping="auto"` rule): https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingRegressor.html
- Natural Earth 1:50m coastline, public domain map data, used only for the distance-to-coast test: https://www.naturalearthdata.com/downloads/50m-physical-vectors/50m-coastline/
- Forecast data in the attached files: Open-Meteo.com (CC BY 4.0), Previous Runs API. Observations: Environment and Climate Change Canada. Both read from the files given, not fetched.
