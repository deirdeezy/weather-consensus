# Rain amount correction, version two: rules fixed before any result (18 Dec 2026)

Version one (`results.md`) cut the average miss by 14% but FAILED: it shrank heavy and cold days. Version two trims ordinary rain days only. **This is the last attempt on this idea.** If it fails, it is closed until a new winter of data exists.

## Method
Shipped amount A (`wxc.consensus.precip_consensus`), leads 1 to 5. New amount = A x g, where g = 1 - (1 - f) x r x c.
- **f, trim only:** (sum of gauge + 30 mm) / (sum of forecast + 30 mm) over the trailing 120 days at the same lead, gauge days known at issue time only, held between 0.5 and 1.0, and 1 under 20 paired days. It never raises an amount.
- **r, heavy taper on our own forecast:** 1 at A of LO or less, 0 at HI or more, straight line between.
- **c, cold taper on our own forecast:** T = median over the sources of (forecast high + forecast low) / 2, raw, for that day and lead. c = 0 at T of 1.0 C (33.8 F) or less, 1 at 3.0 C (37.4 F) or more, straight line between. Missing T: c = 0.
- Nothing seen on the target day is used. The chance of precipitation and days 6 to 14 do not change.

Six candidates: (LO, HI) of (5, 15), (10, 20) or (15, 30) mm, each with f summed over **all** paired days, or over **ordinary** paired days only (forecast A under HI and T above 1.0 C on that day).

## Development (data already seen in version one)
Kitimat, Terrace, Squamish, Powell River, Victoria, Vancouver (the main six), Ottawa and Yuma, every scored row version one had, both its development and holdout dates, leads 1 to 5. A candidate qualifies only if, on these rows: Kitimat and Terrace are each no worse in mean absolute miss; heavy days (gauge 20 mm, 0.8 in, or more, main six pooled) have a mean absolute miss no more than 2% worse and a share forecast under half no more than 2 points higher; cold days (station mean 1.0 C or lower, main six pooled) have a miss no more than 2% worse and a total ratio of 0.90 or more; no place is more than 2% worse. The lowest pooled main six mean absolute miss among those that qualify is chosen. None qualifies: FAIL, stop, the fresh data stays closed.

## Fresh test, opened once
`data/cache/snow_depth/`: the BC stations there **except Terrace A (1068134)**, 11 in all, whose gauge day matches our 06 to 06 UTC day. Winters 2024-25 and 2025-26, target dates 1 Nov to 31 Mar, leads 1 to 5, the day before counted as each file holds it. Earlier dates in each winter's files only warm up the windows, and each winter starts its own windows. Rows need a gauge total and a shipped amount; a day is left out when the gauge total is missing.

Honest limits, stated now: the snow depth study already printed each model's precipitation totals at these stations, so a too-wet habit there is known in general, but no correction has ever been tried on them. Two or three are near a version one place and share its weather. They are winter only.

**Pass marks (all must hold, pooled = every station, lead and date row once):**
1. **Closer:** mean absolute miss at least 2% lower than shipped, and the whole 95% interval of the difference below 0 (fixed 7-day blocks from 1 Nov of each winter kept together across stations and leads, 1,000 draws with replacement, numpy default_rng(0), 2.5 and 97.5 percentiles, pooled mean per draw).
2. **Both winters:** mean absolute miss lower than shipped in each.
3. **Total:** pooled forecast over gauge nearer to 1 than shipped, and at 7 or more of the 11 stations.
4. **Heavy days** (gauge 20 mm or more): mean absolute miss no more than 2% worse; share forecast under half no more than 2 points higher.
5. **Cold days** (station mean 1.0 C or lower): mean absolute miss no more than 2% worse; total ratio 0.90 or more unless shipped was already lower.
6. **No station hurt:** none more than 3% worse, counting stations with 10 or more scored dates of 1 mm (0.04 in) or more.
7. Pooled root mean square miss no worse.

## Report only
Each station and lead; days of 40 mm (1.6 in) or more; the other candidates, marked not eligible; version one's T120 on the same rows; how often g is under 1 and its average; the Kitimat development rows before and after. Gauges catch too little in wind and snow: say so.

A PASS still needs the owner's yes before any number in the app changes.

## Clarification (18 Dec 2026, before the fresh data was opened)
The builder paused after development: 349 of 26,355 shipped development amounts are slightly below zero, from negative hourly values in some archived source data (mostly JMA and CMA). g = 1 for any A of 0 or less, so the method never raises an amount. Both readings chose the same candidate on development. Negative shipped amounts stay in the scoring unchanged, for both methods.
