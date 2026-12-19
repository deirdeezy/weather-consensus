# Cold nights: easing the habit fix, rules fixed before the fresh result (19 Dec 2026)

## Why
When we forecast a cold low we go too cold. On places already scored (Kitimat, Terrace A, Squamish, Powell River, Victoria, Vancouver, Ottawa, Yuma; leads 1 to 5) nights we put at -2.0 C (28.4 F) or lower came in 0.74 C (1.33 F) warmer than forecast. The likely cause: the 30-day habit fix learns "the models run warm" on mild nights, then cools a freezing night by the same amount, when the models no longer run warm.

## The one rule tested
Per place and lead (1 to 5), with the shipped weights w unchanged:
- R = sum of w x raw model low. S = the shipped low (`wxc.consensus.temperature_consensus`). B = R - S, the cooling the habit fix applies.
- k = 1 at R of 0 C (32 F) or more, 0 at R of -5 C (23 F) or less, straight line between: k = clip((R + 5) / 5, 0, 1).
- If B > 0: new low = R - k x B. Otherwise the new low is S. The rule only ever removes cooling. Highs, rain, weights and days 6 to 14 do not change.
- Everything used is known at issue time.

This rule was picked from 12 variants (three temperature ranges, full or half easing, cooling only or both directions) on the places above, so its gain there is not evidence: 1.918 to 1.828 C (3.45 to 3.29 F) mean absolute miss on nights we put at -2.0 C or lower, 3,084 rows. There is no choice left to make.

## Fresh test, opened once
The 11 BC stations of `docs/research/rain_amount/PREREGISTRATION_V2.md` (`data/cache/snow_depth/`, all but Terrace A 1068134), winters 2024-25 and 2025-26, target dates 1 Nov to 31 Mar, leads 1 to 5, the same windows and warm-up. Their lows have never been scored here; their rain and snow depth have, and daily temperatures were used there only to sort days. Rows need a station low, S and R. A missing model drops out as it does in the shipped code.

**"Freezing rows" = R below 0 C.** Nothing else can change.

**Pass marks (all must hold; pooled = every station, lead and date row once):**
0. **Enough data:** 300 or more freezing rows with B > 0, on 40 or more dates, from 6 or more stations. Otherwise the verdict is TOO LITTLE DATA, which ships nothing.
1. **Closer:** on freezing rows, mean absolute miss at least 2% lower than shipped, and the whole 95% interval of the difference below 0 (fixed 7-day blocks from 1 Nov of each winter kept together across stations and leads, 1,000 draws with replacement, numpy default_rng(0), 2.5 and 97.5 percentiles, pooled mean per draw).
2. **Both winters:** lower on freezing rows in each.
3. **Less lopsided:** on rows with S at -2.0 C or lower, the mean signed miss is nearer to 0 than shipped.
4. **Truly cold nights** (station low -2.0 C or lower): mean absolute miss no worse than shipped.
5. **Frost still called:** of nights with a station low of 0 C or lower, the share we put at 0 C or lower falls by no more than 2 points.
6. **No station hurt:** none more than 3% worse on freezing rows, counting stations with 30 or more of them.
7. Root mean square miss on freezing rows no worse.

## Report only
Each station; each lead; nights of -10 C (14 F) or lower; how often the rule acts and by how much; the pooled figure on all rows; the seen places before and after, labelled as seen.

## After
FAIL or TOO LITTLE DATA ships nothing, and no variant is tried on these stations. A PASS still needs the owner's yes. The fresh data is winter only and in BC only.
