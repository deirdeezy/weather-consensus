# Sky word on days 1 to 3: rule S2

Files: `backend/scripts/sky_word2.py` (the rule), `tests/test_sky_word2.py` (15 tests), `backend/scripts/sky_word2_research.py` (every experiment below), `docs/research/sky_word2/results.json` and `results.md` (every number and table, written by the research script).

## Answer

1. **One rule is frozen, and it changes day 1 only.** It keeps the live word and, on day 1, lets fitted word chances move it one step within the same side of the 70% line (Sunny or Partly cloudy; Cloudy with sunny breaks or Cloudy). Replayed walk-forward on January 2025 to April 2026, dry days, 868 place-days in 62 weeks: exact word right 59.1% live, 63.1% new, **+4.0 points (95% interval +1.5 to +6.7)**. Every place gains (smallest +2.3). "Sunny breaks" right when said: 50.8% of 250, then 55.2% of 232. Two or more steps wrong: 20 days, then 19. On every day, dry or wet (1,912 place-days): +3.0 (+1.3 to +4.7).
2. **Days 2 and 3: nothing beats the live rule on all four of your checks, so the script returns the live word there.** Day 2 gains accuracy (+4.2 on 2025 dry days) but is badly wrong more often (16 days, then 19) and gained nothing on January to April 2026. Day 3 fails in every window. In your hidden test the day 2 and day 3 output is identical to live, so the gain there is exactly zero by design.
3. **The airports did not help the word at the four places.** The observer reports were mapped to the satellite scale at Terrace, and per-model calibration curves were learned from 7 airports. The curves are real and stable from one set of airports to another, but calibrated cloud, skill weights, and airport days used as extra truth were each no better than, or worse than, the same rule without them. The frozen rule does not read the airport file.
4. **Too little truth is no longer the limit.** With the rule's features, day-1 skill stops improving after about 12 months of satellite words (log loss 0.912 with 12 months, 0.917 with 18). What the earlier rule lacked was a guard on the decision, not more data: the gain and the safety both come from scoring bad misses and never crossing the 70% line.
5. **Ceiling.** On dry days, 61% of the live rule's day-1 misses (215 of 355) sit at a class border: the satellite's day cloud is within 10 points of the line that was crossed, or the miss is "sunny breaks" against "Cloudy", which a single hour at 90% decides. At Terrace the human observer agrees with our word in 49% of the day-1 misses that have an observer word (46 of 94), and the observer's own word matches the satellite on only 61.8% of dry days, against 56.7% for the live day-1 forecast on the same days. Day 1 is within about 5 points of what a trained person on site scores against this truth.

What to expect on the hidden months, said plainly: the choice of rule was made on 2025. On the months held for confirmation (January to April 2026, 184 dry place-days in 13 weeks) day 1 gained +3.3 points with an interval of -1.9 to +9.1, no place worse, breaks right more often, bad misses equal (13 and 13). The direction held; the window is too short for the interval to clear zero. The gain is also uneven through the year: about zero in January to June 2025, +6.1 in July to September, +16.3 in October to December (table below). A May to December test falls mostly in the part of the year where it gained.

My accuracy figures for the live rule are lower than yours (59.1% against your 68.5% on day 1). The years differ, and my "dry" is a stand-in (see Assumptions), so compare gains, not levels.

## The frozen rule

`predict(cloud_hourly, sky_truth, airport_cloud, coordinates)` returns `place, date, lead, word` with the tokens of `sky_truth.word` (`sunny, partly, breaks, cloudy`; `DISPLAY` maps them to the app's words). It runs in about 2.4 seconds on the whole hand-out.

1. Rebuild the live word exactly as `live/sky_habit.py` does: each model's daylit mean, the pooled 30-day habit fix against GOES-18 (pooling weight 10, at least 5 models), the plain mean, cut-offs 30 and 70, and the shipped breaks count for each place. When fewer than 5 models have a fix it falls back to the older shipped word, as the live code does.
2. Day 1 only. Every Monday, fit the chance of each of the four words (multinomial logistic regression, small ridge penalty) on every earlier place-day that has a satellite word. Eight inputs from that day's forecast: the live cloud index, its squared distance from 60, the share of models whose own daylit mean is 70% or less, the median model, the mean over models of each model's least cloudy daylit hour, the share of model-hours at 90% or less, the spread between models, and the cloudiest model.
3. Score each word as `chance(exactly right) - 2 x chance(two or more steps wrong)`. Show the better of the live word and its one neighbour on the same side of the 70% line. The live rule's over-70 decision is never changed.

Settings (all in `CFG`): refit every 7 days on Mondays, at least 1,000 earlier place-days or else the live word, ridge 0.001, bad-miss weight 2, no switching margin, day 1 only. This is not a proportional-odds model: the four chances are fitted freely and the order of the words enters in step 3. I did not run a proportional-odds fit: once the choice is limited to the live word and one neighbour, the step is a two-way decision and the ordering constraint has little left to add.

No look-ahead: a fit used for target days from Monday `s` on, at lead L, uses target days up to `s - L - 1` only, forecasts and satellite words alike. The habit fix uses days up to `D - L - 1`, as live.

## Before and after

All figures: walk-forward replay, new word against the live word rebuilt from `live/` on the same place-days, 95% interval from 10,000 bootstrap draws of whole calendar weeks (the four places of a week are drawn together). "Four checks" are your hidden-test conditions: interval above zero, no place more than 2 points worse, breaks right when said not lower, days two or more steps wrong not more.

### Whole replay, each day ahead, with the same rule switched on for all three days

The frozen script applies it on day 1 only. The day 2 and day 3 rows show what it would do if switched on, which is why it is not.

| Days scored | Place-days | Live right | New right | Gain, points (95% interval) | Worst place, points | Breaks right when said, live | Breaks right when said, new | Two or more steps wrong, live to new (days) | Four checks |
|---|---:|---:|---:|---|---:|---|---|---|---|
| Jan 2025-Apr 2026 dry, day 1 | 868 | 59.1% | 63.1% | +4.0 (+1.5 to +6.7) | +2.3 | 50.8% of 250 | 55.2% of 232 | 20 to 19 | pass |
| Jan 2025-Apr 2026 dry, day 2 | 868 | 54.6% | 57.9% | +3.3 (+0.7 to +6.2) | -0.9 | 52.1% of 213 | 53.7% of 227 | 32 to 32 | pass |
| Jan 2025-Apr 2026 dry, day 3 | 868 | 49.3% | 50.0% | +0.7 (-2.3 to +3.6) | -3.2 | 47.7% of 220 | 49.8% of 237 | 64 to 66 | fail: interval, place, bad misses |
| Jan 2025-Apr 2026 all, day 1 | 1,912 | 61.7% | 64.7% | +3.0 (+1.3 to +4.7) | +2.1 | 53.7% of 473 | 58.9% of 431 | 55 to 54 | pass |
| Jan 2025-Apr 2026 all, day 2 | 1,912 | 59.7% | 62.8% | +3.1 (+1.4 to +5.0) | +1.0 | 55.1% of 394 | 58.8% of 425 | 72 to 68 | pass |
| Jan 2025-Apr 2026 all, day 3 | 1,912 | 57.2% | 58.0% | +0.8 (-1.0 to +2.5) | -1.0 | 52.4% of 439 | 54.3% of 451 | 105 to 106 | fail: interval, bad misses |

### Day 1 in parts

| Days scored | Place-days | Live right | New right | Gain, points (95% interval) | Worst place, points | Breaks right when said, live | Breaks right when said, new | Two or more steps wrong, live to new (days) | Four checks |
|---|---:|---:|---:|---|---:|---|---|---|---|
| 2025 dry, day 1 | 684 | 59.8% | 64.0% | +4.2 (+1.4 to +7.3) | +2.3 | 55.1% of 196 | 59.7% of 181 | 7 to 6 | pass |
| May 1-Dec 3 2025 dry, day 1 | 428 | 57.5% | 64.5% | +7.0 (+4.0 to +11.1) | +3.7 | 50.9% of 116 | 58.3% of 108 | 2 to 2 | pass |
| Jan-Apr 2026 dry (confirmation), day 1 | 184 | 56.5% | 59.8% | +3.3 (-1.9 to +9.1) | +0.0 | 35.2% of 54 | 39.2% of 51 | 13 to 13 | fail: interval |
| Jan-Apr 2026 all (confirmation), day 1 | 480 | 59.4% | 62.7% | +3.3 (-0.6 to +7.3) | +1.7 | 43.4% of 113 | 49.5% of 101 | 19 to 18 | fail: interval |

"2025" is the year the rule was chosen on. "Confirmation" was scored once, after the settings were frozen. One caveat: before the final shape of the rule was chosen I had looked at September 2025 to April 2026 once, in a learning-curve run with an unrestricted model, so January to April 2026 is not perfectly untouched.

### Day 1 by place (January 2025 to April 2026)

| Place | Dry days, gain in points | All days, gain in points |
|---|---:|---:|
| Kitimat | +2.8 | +2.1 |
| Terrace | +5.1 | +3.1 |
| MK Bay Marina | +2.3 | +3.1 |
| Lakelse Lake | +6.0 | +3.6 |

### Day 1 by quarter, dry days

| Quarter (dry days, day 1) | Place-days | Live right | New right | Gain, points (95% interval) | Worst place, points | Breaks right when said, live | Breaks right when said, new | Two or more steps wrong, live to new (days) | Four checks |
|---|---:|---:|---:|---|---:|---|---|---|---|
| 2025 Q1 | 176 | 60.2% | 59.1% | -1.1 (-5.4 to +2.6) | -2.3 | 35.9% of 39 | 32.4% of 37 | 5 to 4 | fail: interval, place, breaks |
| 2025 Q2 | 176 | 72.2% | 72.2% | +0.0 (-6.0 to +3.8) | -2.3 | 73.7% of 76 | 74.0% of 73 | 0 to 0 | fail: interval, place |
| 2025 Q3 | 228 | 53.5% | 59.6% | +6.1 (+2.2 to +11.1) | +1.8 | 60.0% of 40 | 62.2% of 45 | 2 to 2 | pass |
| 2025 Q4 | 104 | 51.9% | 68.3% | +16.3 (+8.0 to +29.8) | +7.7 | 34.1% of 41 | 53.8% of 26 | 0 to 0 | pass |
| 2026 Q1 | 108 | 52.8% | 56.5% | +3.7 (+0.0 to +13.0) | +3.7 | 29.4% of 34 | 33.3% of 30 | 11 to 11 | fail: interval |
| 2026 April | 76 | 61.8% | 64.5% | +2.6 (-9.1 to +10.0) | -5.3 | 45.0% of 20 | 47.6% of 21 | 2 to 2 | fail: interval, place |

Small samples: 19 to 57 dry days per place in each row, so the place column moves in steps of 2 to 5 points.

### What the rule changes on day 1 (January 2025 to April 2026)

| Change on day 1 | Dry days changed | Right before | Right after | Two or more steps wrong, before | After | All days changed | Right before | Right after |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Partly cloudy to Sunny | 26 | 5 | 21 | 0 | 0 | 26 | 5 | 21 |
| Sunny to Partly cloudy | 2 | 2 | 0 | 0 | 0 | 2 | 2 | 0 |
| Cloudy with sunny breaks to Cloudy | 32 | 7 | 25 | 0 | 0 | 98 | 36 | 61 |
| Cloudy to Cloudy with sunny breaks | 14 | 5 | 8 | 1 | 0 | 56 | 18 | 36 |

It changes 74 of 868 dry place-days. Most of the gain is two moves: "Partly cloudy" to "Sunny" when the models agree on a clear day, and "Cloudy with sunny breaks" to "Cloudy" when few model-hours are below 90%.

Live word, dry days, day 1:

| Said (rows), seen (columns) | Sunny | Partly cloudy | Breaks | Cloudy |
|---|---:|---:|---:|---:|
| Sunny | 200 | 23 | 6 | 0 |
| Partly cloudy | 89 | 146 | 90 | 7 |
| Cloudy with sunny breaks | 6 | 38 | 127 | 79 |
| Cloudy | 0 | 1 | 16 | 40 |

New word, same days:

| Said (rows), seen (columns) | Sunny | Partly cloudy | Breaks | Cloudy |
|---|---:|---:|---:|---:|
| Sunny | 219 | 28 | 6 | 0 |
| Partly cloudy | 70 | 141 | 90 | 7 |
| Cloudy with sunny breaks | 6 | 39 | 128 | 59 |
| Cloudy | 0 | 0 | 15 | 60 |

### Days 2 and 3, the same rule if it were switched on

| Days scored | Place-days | Live right | New right | Gain, points (95% interval) | Worst place, points | Breaks right when said, live | Breaks right when said, new | Two or more steps wrong, live to new (days) | Four checks |
|---|---:|---:|---:|---|---:|---|---|---|---|
| 2025 dry, day 2 | 684 | 57.3% | 61.5% | +4.2 (+1.0 to +7.8) | -0.6 | 55.4% of 175 | 59.0% of 183 | 16 to 19 | fail: bad misses |
| 2025 dry, day 3 | 684 | 52.2% | 53.5% | +1.3 (-1.8 to +4.5) | -2.3 | 50.3% of 185 | 55.7% of 192 | 44 to 50 | fail: interval, place, bad misses |
| Jan-Apr 2026 dry (confirmation), day 2 | 184 | 44.6% | 44.6% | +0.0 (-3.9 to +3.8) | -2.2 | 36.8% of 38 | 31.8% of 44 | 16 to 13 | fail: interval, place, breaks |
| Jan-Apr 2026 dry (confirmation), day 3 | 184 | 38.6% | 37.0% | -1.6 (-10.7 to +4.4) | -6.5 | 34.3% of 35 | 24.4% of 45 | 20 to 16 | fail: interval, place, breaks |
| Jan 2025-Apr 2026 dry, day 2 | 868 | 54.6% | 57.9% | +3.3 (+0.7 to +6.2) | -0.9 | 52.1% of 213 | 53.7% of 227 | 32 to 32 | pass |
| Jan 2025-Apr 2026 dry, day 3 | 868 | 49.3% | 50.0% | +0.7 (-2.3 to +3.6) | -3.2 | 47.7% of 220 | 49.8% of 237 | 64 to 66 | fail: interval, place, bad misses |

Day 2 passes over the 16 months taken together but not in the year it would have been chosen on (bad misses 16, then 19), and in the confirmation months it gained 0.0 with breaks right less often. That is not a result to ship. Day 3 fails everywhere. At these leads the "breaks to Cloudy" move turns into bad misses when the day comes out partly cloudy (day 3, dry: 26 such changes, bad misses 2 before and 10 after).

### Sensitivity of the frozen rule

Dry stand-in tightened and loosened (no wet hour, or up to two, at Terrace airport), day 1:

| Days scored | Place-days | Live right | New right | Gain, points (95% interval) | Worst place, points | Breaks right when said, live | Breaks right when said, new | Two or more steps wrong, live to new (days) | Four checks |
|---|---:|---:|---:|---|---:|---|---|---|---|
| Jan 2025-Apr 2026 dry, proxy with at most 0 wet hours, day 1 | 760 | 60.4% | 64.2% | +3.8 (+1.0 to +6.7) | +1.6 | 53.0% of 215 | 56.5% of 200 | 18 to 17 | pass |
| Jan 2025-Apr 2026 dry, proxy with at most 2 wet hours, day 1 | 936 | 58.3% | 62.1% | +3.7 (+1.4 to +6.2) | +2.1 | 52.0% of 273 | 55.8% of 258 | 25 to 23 | pass |

Refit weekday (the rule refits on Mondays; this moves the weekly refit to each other weekday):

| Refit weekday | Day 1 gain, dry days Jan 2025 to Apr 2026 (95% interval) | Four checks | Day 2 gain | Four checks |
|---|---|---|---|---|
| Monday (frozen) | +4.0 (+1.5 to +6.7) | pass | +3.3 (+0.7 to +6.2) | pass |
| Tuesday | +4.3 (+1.7 to +6.9) | pass | +3.3 (+0.7 to +6.2) | pass |
| Wednesday | +4.1 (+1.6 to +6.8) | pass | +3.3 (+0.7 to +6.2) | pass |
| Thursday | +3.9 (+1.4 to +6.6) | pass | +3.5 (+0.8 to +6.3) | pass |
| Friday | +3.9 (+1.4 to +6.6) | pass | +3.5 (+0.8 to +6.3) | pass |
| Saturday | +4.0 (+1.6 to +6.7) | pass | +3.5 (+0.8 to +6.3) | pass |
| Sunday | +4.1 (+1.7 to +6.8) | pass | +3.3 (+0.7 to +6.2) | pass |

### Fit on some places, test on another

Each place in turn has its own satellite record withheld from everything, the live habit fix included, so it is treated as a new place. Day 1:

| Place whose own satellite record was withheld (day 1) | Place-days | Live right | New right | Gain, points (95% interval) | Worst place, points | Breaks right when said, live | Breaks right when said, new | Two or more steps wrong, live to new (days) | Four checks |
|---|---:|---:|---:|---|---:|---|---|---|---|
| Kitimat, 2025 dry | 171 | 61.4% | 65.5% | +4.1 (+0.0 to +8.6) | +4.1 | 58.0% of 50 | 61.7% of 47 | 1 to 1 | fail: interval |
| Kitimat, Jan 2025 to Apr 2026, every day | 478 | 62.8% | 64.6% | +1.9 (-0.6 to +4.3) | +1.9 | 57.4% of 108 | 59.0% of 105 | 14 to 13 | fail: interval |
| Terrace, 2025 dry | 171 | 55.6% | 62.0% | +6.4 (+2.2 to +11.2) | +6.4 | 50.0% of 50 | 58.1% of 43 | 3 to 3 | pass |
| Terrace, Jan 2025 to Apr 2026, every day | 478 | 59.6% | 63.4% | +3.8 (+0.4 to +7.0) | +3.8 | 53.5% of 157 | 61.2% of 116 | 17 to 18 | fail: bad misses |
| MK Bay Marina, 2025 dry | 171 | 58.5% | 62.6% | +4.1 (+0.0 to +8.9) | +4.1 | 53.1% of 49 | 57.4% of 47 | 1 to 1 | fail: interval |
| MK Bay Marina, Jan 2025 to Apr 2026, every day | 478 | 62.6% | 65.9% | +3.3 (+0.8 to +5.9) | +3.3 | 51.4% of 105 | 57.3% of 103 | 9 to 9 | pass |
| Lakelse Lake, 2025 dry | 171 | 60.8% | 63.7% | +2.9 (-1.2 to +7.1) | +2.9 | 56.8% of 44 | 57.4% of 47 | 2 to 1 | fail: interval |
| Lakelse Lake, Jan 2025 to Apr 2026, every day | 478 | 61.1% | 63.4% | +2.3 (+0.0 to +4.7) | +2.3 | 52.8% of 106 | 55.3% of 114 | 16 to 15 | fail: interval |

All eight gains are positive. With one place and 171 dry days the interval is wide, and it reaches zero in several rows.

## Step 1: the live rule rebuilt, and the airports on the satellite scale

The rebuild reproduces the repo's own figures for 2025 (`docs/research/thin_history/live_rule_check.md`) to the decimal, for both the older shipped word and the live word. A test asserts this.

| Place | Rows (place, day, lead) | Older shipped word, rebuilt | Live word, rebuilt | Repo's own figures (shipped, live) |
|---|---:|---:|---:|---|
| Kitimat | 1,074 | 60.1% | 61.5% | 60.1%, 61.5% |
| Terrace | 1,074 | 56.1% | 58.5% | 56.1%, 58.5% |
| MK Bay Marina | 1,074 | 59.5% | 61.2% | 59.5%, 61.2% |
| Lakelse Lake | 1,074 | 56.9% | 62.0% | 56.9%, 62.0% |
| All four | 4,296 | 58.2% | 60.8% | 58.2%, 60.8% |

Airport terms at Terrace (station 1068134 beside the Terrace place, 596 days with both a satellite day cloud and at least three daylit synoptic reports). Each day is the share of reports of each kind; the cloud percent for each kind is fitted by least squares, bounded to 0 to 100, with a week bootstrap for the interval.

| Observer report | Reports in the fit | Cloud % in wxc/sky.py | Fitted to the satellite (95% interval) |
|---|---:|---:|---|
| Clear | 149 | 0 | 0.5 (0.0 to 4.3) |
| Mainly Clear | 234 | 25 | 11.9 (5.5 to 21.7) |
| Mostly Cloudy | 628 | 70 | 83.8 (80.3 to 87.0) |
| Cloudy | 250 | 100 | 100.0 (100.0 to 100.0) |
| steady rain or snow | 513 | 100 | 95.2 (92.6 to 97.5) |
| showers only | 118 | 75 | 98.2 (92.7 to 100.0) |
| fog only | 110 | 100 | 81.1 (71.0 to 90.6) |

"Mainly Clear" sits much lower and "Mostly Cloudy" much higher on the satellite scale than the values in `wxc/sky.py`. The fitted values help:

| Mapping | Days | Day cloud miss, RMSE (points) | Bias | Three classes agree | Four words agree | Four words agree, dry days |
|---|---:|---:|---:|---:|---:|---|
| wxc/sky.py values, all days | 596 | 17.0 | -1.9 | 79.5% | 59.1% | 54.0% of 250 |
| Fitted values, same days (in sample) | 596 | 14.6 | -0.6 | 86.7% | 64.4% | 62.8% of 250 |
| wxc/sky.py values, second half only | 297 | 16.6 | -1.1 | 79.1% | 58.2% |  |
| Fitted on the first half, scored on the second | 297 | 14.3 | -1.5 | 86.5% | 63.6% |  |

Even with the fitted mapping the observer and the satellite give the same one of four words on 64% of days. Fitted mapping, all 596 days:

| Observer (rows), satellite (columns) | Sunny | Partly cloudy | Breaks | Cloudy |
|---|---:|---:|---:|---:|
| Sunny | 69 | 4 | 2 | 0 |
| Partly cloudy | 14 | 38 | 21 | 1 |
| Cloudy with sunny breaks | 3 | 21 | 117 | 81 |
| Cloudy | 3 | 10 | 52 | 160 |

The largest cell off the diagonal is the observer's "sunny breaks" against the satellite's "Cloudy" (81 days), then the reverse (52). That border is where the two truths disagree most.

## Step 2: what the airports teach, and the ladder

### Per-model calibration at the airports

Seven airports have enough sky reports (1068134, 1183001, 1026271, 1100031, 1108395, 1126146, 1163781). The table is the mean observed cloud (observer terms on the satellite scale) when a model says a given amount, day 1, all seasons. The file has 8 models (no CMA). "Day miss" is the calibrated model's daylit mean against the observers' day mean. "Skill" is the squared day error of the mean of all calibrated models divided by the model's own: above 1 beats the mean.

| Model | Airport hours | Model says 0-2.5% | Model says 10-20% | Model says 40-50% | Model says 70-80% | Model says 97.5-100% | Day miss, RMSE (points) | Skill against the plain mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ECMWF IFS | 4,240 | 23 | 39 | 56 | 70 | 88 | 19.8 | 0.82 |
| ECMWF AIFS | 10,954 | 7 | 16 | 41 | 74 | 93 | 17.4 | 1.02 |
| NOAA GFS | 14,161 | 22 | 45 | 58 | 63 | 82 | 22.2 | 0.66 |
| ECCC GEM | 14,161 | 37 | 75 | 81 | 86 | 91 | 20.5 | 0.78 |
| DWD ICON | 14,077 | 16 | 33 | 47 | 65 | 87 | 19.6 | 0.85 |
| UK Met Office | 10,804 | 23 | 48 | 59 | 70 | 88 | 20.0 | 0.82 |
| JMA | 13,773 | 20 | 42 | 66 | 84 | 89 | 20.9 | 0.74 |
| Météo-France | 14,070 | 17 | 34 | 57 | 74 | 90 | 20.2 | 0.8 |

- Every model is too clear when it says clear and too cloudy when it says overcast. ECMWF AIFS is the closest to honest at both ends and the only model that matches the plain mean of all models for the day (skill 1.02; 1.07 on day 3).
- ECCC GEM is the outlier: as soon as it shows 10 to 20% cloud the observers see 75%.
- NOAA GFS is the weakest (skill 0.66).
- The curves hold across stations. Fitted on four airports and on the other three:

| Model | Observed cloud when the model says 0, 50, 100%: airports 1068134, 1026271, 1108395, 1163781 | Airports 1183001, 1100031, 1126146 |
|---|---|---|
| ECMWF IFS | 20, 56, 88 | 26, 53, 88 |
| ECMWF AIFS | 6, 47, 93 | 6, 53, 93 |
| NOAA GFS | 20, 58, 83 | 24, 56, 81 |
| ECCC GEM | 36, 81, 91 | 39, 81, 91 |
| DWD ICON | 15, 48, 87 | 18, 53, 86 |
| UK Met Office | 22, 57, 88 | 24, 63, 88 |
| JMA | 18, 66, 89 | 21, 73, 93 |
| Météo-France | 16, 61, 90 | 18, 62, 89 |

- May to October against November to April, and day 3, are in `results.md` (E2_curve_l1_warm, E2_curve_l1_cold, E2_curve_l3). The shapes are the same; the clear end is cleaner in the warm half (AIFS 2 against 23 at "0 to 2.5%").

### Applied to the four places: no better

Each model's hourly cloud was passed through its airport curve (by lead and season, fitted on earlier days only), then averaged, with equal weights and with skill weights. How well each cloud number separates the satellite's words, 2025 dry days (area under the ROC curve; 1.0 is perfect):

| Day | Cloud number | Days | Sunny against the rest | Over 70% against not | Cloudy against the rest | Correlation with the satellite day cloud |
|---|---|---:|---:|---:|---:|---:|
| 1 | plain mean of the models (raw) | 684 | 0.946 | 0.939 | 0.919 | 0.874 |
| 1 | live index (habit-fixed mean) | 684 | 0.948 | 0.938 | 0.910 | 0.873 |
| 1 | airport-calibrated, equal weights | 684 | 0.942 | 0.933 | 0.912 | 0.861 |
| 1 | airport-calibrated, skill weights (power 2) | 684 | 0.942 | 0.933 | 0.912 | 0.861 |
| 2 | plain mean of the models (raw) | 684 | 0.932 | 0.920 | 0.895 | 0.847 |
| 2 | live index (habit-fixed mean) | 684 | 0.937 | 0.918 | 0.891 | 0.847 |
| 2 | airport-calibrated, equal weights | 684 | 0.925 | 0.907 | 0.888 | 0.825 |
| 2 | airport-calibrated, skill weights (power 2) | 684 | 0.924 | 0.907 | 0.890 | 0.824 |
| 3 | plain mean of the models (raw) | 684 | 0.896 | 0.872 | 0.850 | 0.779 |
| 3 | live index (habit-fixed mean) | 684 | 0.900 | 0.869 | 0.834 | 0.776 |
| 3 | airport-calibrated, equal weights | 684 | 0.887 | 0.861 | 0.835 | 0.757 |
| 3 | airport-calibrated, skill weights (power 2) | 684 | 0.887 | 0.861 | 0.833 | 0.756 |

With equal weights the calibrated number is lower than the live index in seven of the nine comparisons and at most 0.002 higher in the other two. Skill weights change nothing. A per-model curve re-labels each model's cloud but adds no information about which days are clearer: even the raw plain mean separates the words about as well as the live index. The level, which the curves do correct, is already set by the live 30-day habit fix, at the place itself and on the satellite's own scale.

### The ladder, day 1, 2025 dry days (684 place-days in 49 weeks)

Simplest first. All three leads for every row are in `results.md` (E3_dry).

| Method (2025, dry days, day 1) | Place-days | Live right | New right | Gain, points (95% interval) | Worst place, points | Breaks right when said, live | Breaks right when said, new | Two or more steps wrong, live to new (days) | Four checks |
|---|---:|---:|---:|---|---:|---|---|---|---|
| A three fitted cut-offs on the live index | 684 | 59.8% | 66.2% | +6.4 (+1.1 to +12.1) | +4.1 | 55.1% of 196 | 53.7% of 268 | 7 to 20 | fail: breaks, bad misses |
| B chances from the live index only (z, z2), free choice, lam 0 | 684 | 59.8% | 65.4% | +5.6 (+0.5 to +10.9) | +4.1 | 55.1% of 196 | 53.8% of 260 | 7 to 18 | fail: breaks, bad misses |
| C chances from eight features, free choice, lam 0 | 684 | 59.8% | 66.1% | +6.3 (+0.8 to +12.1) | +3.5 | 55.1% of 196 | 56.2% of 260 | 7 to 18 | fail: bad misses |
| D as C with the bad-miss weight (lam 2) | 684 | 59.8% | 64.5% | +4.7 (+0.8 to +8.8) | +2.3 | 55.1% of 196 | 55.8% of 258 | 7 to 10 | fail: bad misses |
| E as D, never across the 70% line (the rule, all three leads) | 684 | 59.8% | 64.0% | +4.2 (+1.4 to +7.3) | +2.3 | 55.1% of 196 | 59.7% of 181 | 7 to 6 | pass |
| E with lam 0 | 684 | 59.8% | 66.1% | +6.3 (+2.2 to +10.5) | +5.3 | 55.1% of 196 | 62.5% of 168 | 7 to 12 | fail: bad misses |
| E with lam 1 | 684 | 59.8% | 64.6% | +4.8 (+1.7 to +8.1) | +3.5 | 55.1% of 196 | 59.2% of 179 | 7 to 6 | pass |
| E with lam 4 | 684 | 59.8% | 63.2% | +3.4 (+0.8 to +6.1) | +0.6 | 55.1% of 196 | 58.8% of 187 | 7 to 6 | pass |
| E with lam 8 | 684 | 59.8% | 61.0% | +1.2 (-1.6 to +4.1) | -0.6 | 55.1% of 196 | 57.7% of 194 | 7 to 6 | fail: interval |
| E with margin 0.1 | 684 | 59.8% | 64.0% | +4.2 (+1.4 to +7.4) | +1.2 | 55.1% of 196 | 60.1% of 183 | 7 to 6 | pass |
| E with index features only (z, z2) | 684 | 59.8% | 63.5% | +3.7 (+0.7 to +6.7) | +2.3 | 55.1% of 196 | 57.0% of 179 | 7 to 6 | pass |
| F rule + airport-calibrated index as extra features (equal weights) | 684 | 59.8% | 63.9% | +4.1 (+1.1 to +7.3) | +3.5 | 55.1% of 196 | 59.2% of 184 | 7 to 6 | pass |
| G rule + airport-calibrated index as extra features (skill weights, power 2) | 684 | 59.8% | 64.0% | +4.2 (+1.2 to +7.5) | +4.1 | 55.1% of 196 | 59.9% of 182 | 7 to 6 | pass |
| H rule with the airport-calibrated index in place of the live index (skill weights, power 2) | 684 | 59.8% | 63.7% | +3.9 (+0.6 to +7.5) | +2.3 | 55.1% of 196 | 60.6% of 180 | 7 to 6 | pass |
| I rule + airport days as extra truth (mapped observer word) | 684 | 59.8% | 62.1% | +2.3 (-0.1 to +4.8) | -0.6 | 55.1% of 196 | 57.4% of 195 | 7 to 6 | fail: interval |
| J rule trained with dry days weighted 4 to 1 | 684 | 59.8% | 64.0% | +4.2 (+1.2 to +7.4) | +2.9 | 55.1% of 196 | 59.7% of 181 | 7 to 6 | pass |

Same ladder on every day of 2025, dry or wet (1,432 place-days):

| Method (2025, every day, day 1) | Place-days | Live right | New right | Gain, points (95% interval) | Worst place, points | Breaks right when said, live | Breaks right when said, new | Two or more steps wrong, live to new (days) | Four checks |
|---|---:|---:|---:|---|---:|---|---|---|---|
| A three fitted cut-offs on the live index | 1,432 | 62.5% | 66.8% | +4.3 (+1.1 to +7.6) | +2.2 | 56.9% of 360 | 57.3% of 431 | 36 to 46 | fail: bad misses |
| B chances from the live index only (z, z2), free choice, lam 0 | 1,432 | 62.5% | 66.6% | +4.1 (+1.2 to +7.2) | +2.5 | 56.9% of 360 | 57.9% of 430 | 36 to 45 | fail: bad misses |
| C chances from eight features, free choice, lam 0 | 1,432 | 62.5% | 67.7% | +5.2 (+2.0 to +8.5) | +3.9 | 56.9% of 360 | 61.8% of 403 | 36 to 49 | fail: bad misses |
| D as C with the bad-miss weight (lam 2) | 1,432 | 62.5% | 66.7% | +4.2 (+1.9 to +6.5) | +2.5 | 56.9% of 360 | 60.4% of 427 | 36 to 40 | fail: bad misses |
| E as D, never across the 70% line (the rule, all three leads) | 1,432 | 62.5% | 65.4% | +2.9 (+0.9 to +4.7) | +2.2 | 56.9% of 360 | 61.8% of 330 | 36 to 36 | pass |
| E with lam 0 | 1,432 | 62.5% | 66.6% | +4.1 (+1.5 to +6.7) | +3.1 | 56.9% of 360 | 65.5% of 290 | 36 to 44 | fail: bad misses |
| E with lam 1 | 1,432 | 62.5% | 65.9% | +3.4 (+1.4 to +5.5) | +2.8 | 56.9% of 360 | 62.7% of 316 | 36 to 37 | fail: bad misses |
| E with lam 4 | 1,432 | 62.5% | 65.1% | +2.6 (+0.8 to +4.3) | +2.0 | 56.9% of 360 | 60.9% of 353 | 36 to 36 | pass |
| E with lam 8 | 1,432 | 62.5% | 63.8% | +1.3 (-0.4 to +3.1) | +0.6 | 56.9% of 360 | 59.0% of 388 | 36 to 35 | fail: interval |
| E with margin 0.1 | 1,432 | 62.5% | 65.1% | +2.6 (+0.9 to +4.2) | +2.0 | 56.9% of 360 | 61.3% of 336 | 36 to 36 | pass |
| E with index features only (z, z2) | 1,432 | 62.5% | 64.2% | +1.7 (+0.1 to +3.4) | +1.1 | 56.9% of 360 | 57.6% of 347 | 36 to 33 | pass |
| F rule + airport-calibrated index as extra features (equal weights) | 1,432 | 62.5% | 65.2% | +2.7 (+0.7 to +4.6) | +1.4 | 56.9% of 360 | 61.3% of 331 | 36 to 37 | fail: bad misses |
| G rule + airport-calibrated index as extra features (skill weights, power 2) | 1,432 | 62.5% | 65.3% | +2.8 (+0.8 to +4.8) | +2.0 | 56.9% of 360 | 62.0% of 324 | 36 to 37 | fail: bad misses |
| H rule with the airport-calibrated index in place of the live index (skill weights, power 2) | 1,432 | 62.5% | 65.1% | +2.6 (+0.3 to +4.8) | +1.4 | 56.9% of 360 | 62.5% of 317 | 36 to 36 | pass |
| I rule + airport days as extra truth (mapped observer word) | 1,432 | 62.5% | 64.3% | +1.8 (+0.2 to +3.4) | +1.4 | 56.9% of 360 | 58.8% of 386 | 36 to 34 | pass |
| J rule trained with dry days weighted 4 to 1 | 1,432 | 62.5% | 65.9% | +3.4 (+1.2 to +5.4) | +2.8 | 56.9% of 360 | 63.2% of 323 | 36 to 37 | fail: bad misses |

## What failed

- **Better cut-offs (A).** Three cut-offs refitted weekly raise day-1 accuracy the most (+6.4) but say "sunny breaks" far more often and less correctly (53.7% of 268 against 55.1% of 196) and nearly triple the bad misses (7, then 20).
- **Word chances with a free choice (B, C).** Same pattern: +5.6 and +6.3, bad misses 7, then 18. This is very likely what the earlier rule ran into.
- **Bad-miss weight alone (D).** Helps (7, then 10) but not enough.
- **Crossing the 70% line.** Dropping it costs about 0.5 points of gain and removes the extra bad misses (E against D).
- **No bad-miss weight, same side (E with weight 0).** +6.3 but bad misses 7, then 12. Weights 1, 2 and 4 pass; 8 loses the gain. Weight 2 was kept; on every day of 2025, weight 1 has one more bad miss than live.
- **Airport-calibrated cloud as extra inputs (F, G) or in place of the live index (H).** +4.1, +4.2, +3.9 against +4.2 without. No gain, more moving parts, and on every day of 2025 F and G add one bad miss.
- **Skill weights from the airports (G, H).** No measurable effect.
- **Airport days as extra truth (I).** 4,081 airport station-days with a mapped observer word added to the fit: worse, +2.3 (-0.1 to +4.8). The observer's word is a different truth from the satellite's (64% agreement), so it teaches the wrong borders.
- **Dry days weighted 4 to 1 in the fit (J).** Same on day 1, does not repair days 2 and 3.
- **Days 2 and 3.** See above. No variant in the ladder passes all four checks at either lead on 2025 dry days.
- **More truth.** One fit, tested on September 2025 to April 2026, with growing satellite history:

| Day | Satellite history used for the fit | Fit rows | Test rows | Log loss (lower is better) | Gain on every test day, points | Gain on dry test days, points |
|---|---|---:|---:|---:|---|---|
| 1 | 3 months (Jun to Aug 2025) | 344 | 940 | 1.135 | +4.9 (+1.5 to +8.4), n 940 | +10.5 (+5.0 to +17.5), n 352 |
| 1 | 6 months (Mar to Aug 2025) | 712 | 940 | 1.053 | +4.0 (+0.7 to +7.5), n 940 | +9.9 (+4.4 to +16.3), n 352 |
| 1 | 12 months (Sep 2024 to Aug 2025) | 1,436 | 940 | 0.912 | +4.4 (+2.1 to +6.6), n 940 | +8.5 (+4.2 to +14.1), n 352 |
| 1 | 18 months (Mar 2024 to Aug 2025) | 2,172 | 940 | 0.917 | +3.9 (+1.6 to +6.2), n 940 | +8.2 (+4.0 to +13.7), n 352 |
| 2 | 3 months (Jun to Aug 2025) | 344 | 940 | 1.234 | +2.3 (-0.9 to +5.3), n 940 | +4.5 (-0.9 to +10.1), n 352 |
| 2 | 6 months (Mar to Aug 2025) | 712 | 940 | 1.165 | +2.1 (-1.2 to +5.4), n 940 | +3.4 (-2.7 to +9.5), n 352 |
| 2 | 12 months (Sep 2024 to Aug 2025) | 1,436 | 940 | 0.976 | +2.7 (+0.0 to +5.5), n 940 | +2.8 (-0.3 to +7.0), n 352 |
| 2 | 18 months (Mar 2024 to Aug 2025) | 2,172 | 940 | 0.969 | +2.7 (+0.3 to +5.2), n 940 | +2.6 (-0.6 to +6.6), n 352 |
| 3 | 3 months (Jun to Aug 2025) | 344 | 940 | 1.189 | -0.7 (-4.0 to +2.5), n 940 | +0.9 (-5.3 to +7.5), n 352 |
| 3 | 6 months (Mar to Aug 2025) | 712 | 940 | 1.140 | -1.0 (-4.0 to +2.2), n 940 | +0.3 (-5.3 to +6.0), n 352 |
| 3 | 12 months (Sep 2024 to Aug 2025) | 1,436 | 940 | 1.030 | -0.2 (-2.6 to +2.3), n 940 | -0.9 (-4.6 to +2.4), n 352 |
| 3 | 18 months (Mar 2024 to Aug 2025) | 2,172 | 940 | 1.025 | +0.1 (-2.3 to +2.5), n 940 | -0.3 (-4.3 to +3.3), n 352 |

Day-1 log loss is flat from 12 to 18 months. Days 2 and 3 improve by less than 0.01. More airport truth could not have fixed this even if the two truths agreed.

## Step 3: how much of the remaining error is truth noise

Four separate measurements, none of them a model.

**1. Where the misses are.** Live rule, dry days, January 2025 to April 2026:

| Day ahead | Dry place-days | Live misses | One step off | Satellite cloud within 10 points of the line crossed | Breaks against Cloudy | Either of the two | Terrace misses with an observer word | Observer's word is our word |
|---|---:|---:|---:|---:|---:|---|---:|---|
| 1 | 868 | 355 | 335 | 120 | 95 | 215 (61%) | 94 | 46 (49%) |
| 2 | 868 | 394 | 362 | 126 | 84 | 210 (53%) | 106 | 44 (42%) |
| 3 | 868 | 440 | 376 | 131 | 86 | 217 (49%) | 120 | 46 (38%) |

On day 1, 335 of 355 misses are one step off, 120 have the satellite's day cloud within 10 points of the line that was crossed, and 95 are "sunny breaks" against "Cloudy", where the day cloud is over 70 either way and one daylit hour at or below 90% decides. Together that is 61% of day-1 misses, 53% on day 2 and 49% on day 3. The share falls with lead because real forecast error grows while the border share stays the same size. Across all satellite days, 27.7% of dry place-days (of 1,012) and 15.7% of all place-days (of 3,376) have a day cloud within 10 points of 30 or 70.

**2. A second truth at the same place.** Terrace, days with both an observer word (fitted mapping) and a satellite word:

| Terrace, same days | Days | Live forecast word = satellite word | Observer's word = satellite word | Live forecast word = observer's word |
|---|---:|---:|---:|---:|
| Day 1, every day | 477 | 61.0% | 62.7% | 67.1% |
| Day 1, dry days | 217 | 56.7% | 61.8% | 65.0% |
| Day 2, every day | 477 | 57.4% | 62.7% | 61.8% |
| Day 2, dry days | 217 | 51.2% | 61.8% | 58.1% |
| Day 3, every day | 477 | 53.0% | 62.7% | 59.3% |
| Day 3, dry days | 217 | 44.7% | 61.8% | 54.8% |

On dry days the observer and the satellite agree on 61.8%. The live day-1 word agrees with the satellite on 56.7% and with the observer on 65.0%. So against the satellite, a person looking at the sky scores about 5 points above the day-1 forecast on dry days and 1.7 points above it on all days. The observer reports every third hour in four coarse terms, so this is not a clean upper limit either, but it shows the size of the disagreement between two honest readings of the same sky. By day 3 the gap is 17 points on dry days: that part is forecast error, not truth noise.

**3. The same truth a short distance away.**

| Pair of places | Apart (km) | Days | Same word | Dry days | Same word, dry days | Day cloud differs by (mean, points) |
|---|---:|---:|---:|---:|---:|---:|
| Kitimat and Terrace | 52 | 844 | 74.3% | 253 | 74.3% | 6.7 |
| Kitimat and MK Bay Marina | 8 | 844 | 89.8% | 253 | 92.5% | 2.4 |
| Kitimat and Lakelse Lake | 39 | 844 | 74.2% | 253 | 75.1% | 5.6 |
| Terrace and MK Bay Marina | 60 | 844 | 73.7% | 253 | 73.9% | 7.2 |
| Terrace and Lakelse Lake | 15 | 844 | 83.2% | 253 | 83.4% | 3.9 |
| MK Bay Marina and Lakelse Lake | 47 | 844 | 72.5% | 253 | 72.7% | 6.4 |

Kitimat and MK Bay Marina, 8 km apart, get the same satellite word on 92.5% of dry days; Terrace and Lakelse Lake, 15 km apart, on 83.4%. Some of that is real difference in sky, some is the satellite reading. In 42 of the 355 day-1 misses the nearest neighbour's satellite word is the word we said.

**4. A simulated perfect cloud forecast.** Take the satellite's dry-day clouds as the true sky, add reading noise, and score a perfect forecast of the true cloud on the three cloud classes only (the breaks split is not in this simulation, so the four-word figure would be lower):

| Noise in the satellite day cloud (standard deviation, points) | 2.5 | 5 | 7.5 | 10 | 15 |
|---|---:|---:|---:|---:|---:|
| Three cloud classes a perfect cloud forecast would get right | 97.0% | 94.4% | 91.6% | 88.8% | 82.6% |

**Reading these together.** Roughly half to three fifths of the remaining dry-day error on day 1 is at borders where two readings of the same sky disagree about as often as not. I cannot give one ceiling number without a second independent truth at all four places. The measured anchors are: a human observer at 62% on dry days against this truth, a neighbouring pixel 8 km away at 92.5%, and the day-1 forecast at 57% (live, Terrace) to 63% (new rule, four places). The room left on day 1 is a few points, most of it at the "sunny breaks" against "Cloudy" border; on days 2 and 3 the larger part of the error is still the forecast.

## Tests

`tests/test_sky_word2.py`, 15 tests, pass on Python 3.12 with numpy 2.5 and pandas 3.1, and with numpy 2.1 and pandas 2.2. Thirteen run on synthetic data; the other two need the hand-out and are skipped unless `SKY_WORD2_DATA` points at its folder.

- No look-ahead, the main test: for each lead, every forecast and every satellite word after a cut day is scrambled, and every word for target days up to the cut day plus the lead must be unchanged. Run on synthetic data and on the real hand-out.
- Cutting the inputs short gives the same earlier words.
- The fit's last target day equals the refit Monday minus lead minus 1.
- Days 2 and 3 equal the live word; day 1 differs somewhere.
- A place with no satellite record still gets words; fewer than 5 models in the feed gives no row rather than a guess.
- The airport file is not used; the kept-back station is dropped when airports are read for research.
- The rebuilt live rule reproduces the repo's 2025 figures.
- Solar elevation matches the live formula; observer-term categories; the chance fit; the choice step.

## Assumptions and things to check in the hand-out

1. **"Dry" is a stand-in.** `README.md` names `forecasts.csv.gz` and `truth.csv.gz` (the gauge), which are not in the attachment, so your dry days could not be rebuilt. Here a day is dry when the Terrace airport observer reported rain, snow or showers in at most one hour of 06 to 20 PST, and that one flag is used for all four places: 173 days in 2025, 46 in January to April 2026. Tightening or loosening it does not change the verdict (table above).
2. **Station 1098941 is in `airport_cloud.csv.gz`.** `ALGORITHM.md` lists it among the three stations kept back entirely for the one-off scoring. I did not read its rows anywhere. If you still intend to keep it back, remove it from future hand-outs.
3. **Station 1021830 has no sky reports at all** in the file, only weather reports, so it gives no calibration. Seven airports were used, not nine.
4. **The airport file starts 2024-09-01**, not November 2024, and has 8 model columns (no CMA).
5. **`cloud_hourly` has 105 NOAA GFS values of -1 or 101.** The live rebuild uses them as given, as `live/sky_habit.py` does (it clips only the final cloud); the eight inputs of the new step clip them to 0 to 100.
6. **`sky_truth.sun_dsr` is empty**, and November 2025 has 23 days of satellite truth for each place.
7. **The earlier rule (`sky_word.py`) is not in the public repo**, so it could not be rerun. The comparison with it rests on the figures in `ALGORITHM.md` only (+4.8 on day 1 with an interval touching zero, bad misses 1.8% then 2.5%).
8. **Pass the whole history to `predict`.** With fewer than 1,000 earlier place-days of satellite words it returns the live word. New places are handled: they use the default breaks count (2, 2, 2) and the coordinates you pass.
9. No weather service was called. No web source was used; every figure comes from the code in this folder, run on the hand-out.

## Reproduce

```
python -m pytest tests/test_sky_word2.py -q
SKY_WORD2_DATA=/path/to/hand-out python -m pytest tests/test_sky_word2.py -q
python backend/scripts/sky_word2_research.py --data /path/to/hand-out --out docs/research/sky_word2
python backend/scripts/sky_word2_research.py --out docs/research/sky_word2 --render
```

The third line takes a few minutes and writes `results.json`; the fourth writes `results.md` from it. The bootstrap seed is fixed, so the figures repeat exactly.
